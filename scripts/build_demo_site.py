"""Construit la démo web statique (GitHub Pages) : chaque réclamation annotée est traitée par le VRAI pipeline,
et les résultats (trace, décision, politiques, réponse) sont intégrés dans une page HTML autonome.

Usage : python scripts/build_demo_site.py _site        (mode LLM si GROQ_API_KEY est défini, sinon mode règles)
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from reclamia import db  # noqa: E402
from reclamia.agents.writer import template_reply  # noqa: E402
from reclamia.graph import process_complaint  # noqa: E402
from reclamia.llm import llm_available, model_name  # noqa: E402
from reclamia.retrieval import get_index  # noqa: E402
from reclamia.schemas import Decision, Triage  # noqa: E402

ORDER_FIELDS = ("id", "product_name", "total", "status", "ordered_at", "promised_at", "delivered_at")


def run(row: dict, split: str) -> dict:
    o = process_complaint(row["message"], row["sender"], row["channel"], persist=False)
    tri, dec, ctx = o["triage"], o["decision"], o["context"]
    after = None
    if dec["requires_human"] and dec["action"] != "escalade_humaine":
        after = template_reply(Triage(**tri), Decision(**{**dec, "requires_human": False, "escalation_reasons": []}), ctx)
    idx = get_index()
    return {
        "id": row["id"], "split": split, "channel": row["channel"], "sender": row["sender"],
        "customer": {k: ctx["customer"][k] for k in ("id", "name", "segment", "city")} if ctx.get("customer") else None,
        "message": row["message"], "masked": o["masked_message"], "pii": o["pii"],
        "triage": tri,
        "order": {k: ctx["order"][k] for k in ORDER_FIELDS} if ctx.get("order") else None,
        "order_problem": ctx.get("order_problem"), "order_inferred": ctx.get("order_inferred"),
        "refunds_90d": ctx.get("refunds_90d", 0),
        "tools": [{"outil": c["outil"], "arguments": c["arguments"], "ok": c["ok"]} for c in o["tool_calls"]],
        "decision": {**dec, "policies": [{"id": r, "titre": idx.get(r)["titre"], "texte": idx.get(r)["texte"]}
                                         for r in dec["policy_refs"] if idx.get(r)]},
        "reply": o["reply"], "reply_after_validation": after, "critic": o["critic"], "attempts": o["attempts"],
        "trace": o["trace"], "status": o["status"], "processing_ms": o["processing_ms"],
        "gold": {"category": row["gold_category"], "action": row["gold_action"], "human": row["gold_human"]},
    }


def main(out: Path):
    db.init_db(reset=True)
    rows = []
    for name, split in (("complaints.jsonl", "dev"), ("complaints_holdout.jsonl", "test")):
        for line in (ROOT / "data/eval" / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(run(json.loads(line), split))
    meta = {"mode": f"LLM ({model_name()})" if llm_available() else "règles (hors ligne)",
            "llm": llm_available(), "built": date.today().isoformat(), "n": len(rows)}
    payload = json.dumps({"meta": meta, "items": rows}, ensure_ascii=False, default=str).replace("</", "<\\/")
    html = (ROOT / "site/template.html").read_text(encoding="utf-8").replace("__DATA__", payload)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    shutil.copy(ROOT / "assets/architecture.png", out / "architecture.png")
    print(f"{out / 'index.html'} — {len(rows)} réclamations, mode {meta['mode']}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "_site"))
