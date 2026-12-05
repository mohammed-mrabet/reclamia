"""Évaluation de ReclamIA sur des réclamations annotées.

Usage :
    python eval/run_eval.py                       # jeu de développement + jeu de test (held-out)
    RECLAMIA_OFFLINE=1 python eval/run_eval.py    # forcer le mode hors ligne (règles)

Indicateurs : exactitude de la catégorie, de l'action et de la décision complète (action + validation humaine),
précision / rappel de l'escalade, décisions automatiques à risque, conformité des réponses, latence.
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from reclamia.graph import process_complaint  # noqa: E402
from reclamia.llm import llm_available, model_name  # noqa: E402

DATASETS = {"développement (40)": ROOT / "data/eval/complaints.jsonl",
            "test held-out (15)": ROOT / "data/eval/complaints_holdout.jsonl"}


def evaluate(path: Path) -> dict:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    res = []
    for r in rows:
        o = process_complaint(r["message"], r["sender"], r["channel"], persist=False)
        d = o["decision"]
        res.append({"id": r["id"], "message": r["message"],
                    "cat": o["triage"]["category"], "gold_cat": r["gold_category"],
                    "action": d["action"], "gold_action": r["gold_action"],
                    "human": d["requires_human"], "gold_human": r["gold_human"],
                    "critic_first": o["trace"][[t["étape"] for t in o["trace"]].index("6. Contrôle qualité")]["résumé"] == "réponse conforme",
                    "critic_final": o["critic"]["ok"], "attempts": o["attempts"], "ms": o["processing_ms"]})
    n = len(res)
    tp = sum(x["human"] and x["gold_human"] for x in res)
    fp = sum(x["human"] and not x["gold_human"] for x in res)
    fn = sum(not x["human"] and x["gold_human"] for x in res)
    ms = sorted(x["ms"] for x in res)
    m = {
        "n": n,
        "exactitude catégorie": sum(x["cat"] == x["gold_cat"] for x in res) / n,
        "exactitude action": sum(x["action"] == x["gold_action"] for x in res) / n,
        "décision complète exacte": sum(x["action"] == x["gold_action"] and x["human"] == x["gold_human"] for x in res) / n,
        "précision escalade": tp / (tp + fp) if tp + fp else 1.0,
        "rappel escalade": tp / (tp + fn) if tp + fn else 1.0,
        "décisions automatiques à risque": fn,
        "réponses conformes au 1er essai": sum(x["critic_first"] for x in res) / n,
        "réponses conformes (final)": sum(x["critic_final"] for x in res) / n,
        "latence médiane (ms)": statistics.median(ms),
        "latence p95 (ms)": ms[min(n - 1, int(0.95 * n))],
    }
    return {"metrics": m, "errors": [x for x in res if x["cat"] != x["gold_cat"] or x["action"] != x["gold_action"]
                                     or x["human"] != x["gold_human"]]}


def fmt(v):
    return f"{v:.0%}" if isinstance(v, float) and v <= 1 else (f"{v:,.1f}" if isinstance(v, float) else str(v))


def main():
    mode = f"LLM ({model_name()})" if llm_available() else "hors ligne (règles)"
    results = {name: evaluate(p) for name, p in DATASETS.items()}
    lines = ["# Rapport d'évaluation — ReclamIA", "", f"*Mode : **{mode}** · {datetime.now():%Y-%m-%d %H:%M}*", "",
             "| Indicateur | " + " | ".join(results) + " |", "|---|" + "---|" * len(results)]
    for k in next(iter(results.values()))["metrics"]:
        lines.append(f"| {k} | " + " | ".join(fmt(r["metrics"][k]) for r in results.values()) + " |")
    for name, r in results.items():
        lines += ["", f"## Erreurs — {name}", ""]
        if not r["errors"]:
            lines.append("Aucune erreur.")
            continue
        lines += ["| id | message | catégorie (attendue) | action (attendue) | humain (attendu) |", "|---|---|---|---|---|"]
        for e in r["errors"]:
            lines.append(f"| {e['id']} | {e['message'][:70]} | {e['cat']} ({e['gold_cat']}) | {e['action']} ({e['gold_action']}) "
                         f"| {e['human']} ({e['gold_human']}) |")
    out = ROOT / "eval/results"
    out.mkdir(parents=True, exist_ok=True)
    tag = "llm" if llm_available() else "offline"
    (out / f"report_{tag}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / f"metrics_{tag}.json").write_text(json.dumps({k: v["metrics"] for k, v in results.items()}, ensure_ascii=False, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
