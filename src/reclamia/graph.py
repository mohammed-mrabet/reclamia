"""Orchestration multi-agents avec LangGraph.

    ┌────────┐  ┌────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────┐
    │ ingest │→ │ triage │→ │ context  │→ │ decide   │→ │ write    │→ │ critic   │→ │ finalize  │
    │ (PII)  │  │ (LLM)  │  │ (outils) │  │ (règles) │  │ (LLM)    │  │ (contrôle│  │ (ticket)  │
    └────────┘  └────────┘  └──────────┘  └──────────┘  └────▲─────┘  └────┬─────┘  └───────────┘
                                                              └── réécrire ─┘ (max 2 fois)
"""
from __future__ import annotations

import json
import operator
import time
from typing import Annotated, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from . import db
from .agents import context as context_agent
from .agents import critic as critic_agent
from .agents import triage as triage_agent
from .agents import writer as writer_agent
from .config import settings
from .llm import llm_available
from .policy_engine import decide
from .privacy import mask_pii
from .schemas import Decision, Triage


class State(TypedDict, total=False):
    message: str
    sender: str
    channel: str
    masked_message: str
    pii: dict
    triage: dict
    context: dict
    tool_calls: list
    decision: dict
    reply: str
    critic: dict
    attempts: int
    writer_mode: str
    status: str
    ticket_id: Optional[str]
    trace: Annotated[list, operator.add]


def _step(name: str, start: float, mode: str, summary: str) -> list[dict]:
    return [{"étape": name, "durée_ms": round((time.perf_counter() - start) * 1000, 1), "mode": mode, "résumé": summary}]


def node_ingest(s: State) -> State:
    t0 = time.perf_counter()
    masked, pii = mask_pii(s["message"])
    summary = f"canal {s.get('channel', 'email')} ; données personnelles masquées : {pii or 'aucune'}"
    return {"masked_message": masked, "pii": pii, "attempts": 0, "trace": _step("1. Réception", t0, "code", summary)}


def node_triage(s: State) -> State:
    t0 = time.perf_counter()
    tri, mode = triage_agent.run(s["masked_message"])
    summary = (f"{tri.category} · urgence {tri.urgency} · langue {tri.language} · commande {tri.order_id or '—'}"
               f"{' · menace juridique' if tri.legal_threat else ''}{' · propos injurieux' if tri.abusive else ''}"
               f" · confiance {tri.confidence:.2f}")
    return {"triage": tri.model_dump(), "trace": _step("2. Tri", t0, mode, summary)}


def node_context(s: State) -> State:
    t0 = time.perf_counter()
    ctx, calls = context_agent.run(Triage(**s["triage"]), s.get("sender", ""))
    c, o = ctx.get("customer"), ctx.get("order")
    summary = (f"client {c['id'] if c else 'inconnu'} · commande {o['id'] if o else '—'}"
               f"{' (déduite)' if ctx.get('order_inferred') else ''}"
               f"{' · problème : ' + ctx['order_problem'] if ctx.get('order_problem') else ''}"
               f" · {len(calls)} appel(s) d'outils : {', '.join(x['outil'] for x in calls)}")
    return {"context": ctx, "tool_calls": calls, "trace": _step("3. Contexte", t0, "outils", summary)}


def node_decide(s: State) -> State:
    t0 = time.perf_counter()
    d = decide(Triage(**s["triage"]), s["context"])
    summary = (f"{d.action}{f' · {d.amount:g} MAD' if d.amount else ''} · {', '.join(d.policy_refs)}"
               f"{' · VALIDATION HUMAINE : ' + ', '.join(d.escalation_reasons) if d.requires_human else ''}")
    return {"decision": d.model_dump(), "trace": _step("4. Décision", t0, "règles", summary)}


def node_write(s: State) -> State:
    t0 = time.perf_counter()
    tri, dec, ctx = Triage(**s["triage"]), Decision(**s["decision"]), s["context"]
    attempts = s.get("attempts", 0)
    last_try = attempts >= settings.max_rewrites
    if llm_available() and not last_try:
        try:
            feedback = "; ".join(s["critic"]["problems"]) if s.get("critic") and not s["critic"]["ok"] else None
            reply, mode = writer_agent.llm_reply(tri, dec, ctx, feedback), "llm"
        except Exception as e:
            reply, mode = writer_agent.template_reply(tri, dec, ctx), f"modèle (repli : {type(e).__name__})"
    else:
        reply, mode = writer_agent.template_reply(tri, dec, ctx), "modèle validé"
    return {"reply": reply, "attempts": attempts + 1, "writer_mode": mode,
            "trace": _step(f"5. Rédaction (essai {attempts + 1})", t0, mode, f"{len(reply)} caractères")}


def node_critic(s: State) -> State:
    t0 = time.perf_counter()
    r = critic_agent.review(s["reply"], Triage(**s["triage"]), Decision(**s["decision"]), s["context"])
    summary = "réponse conforme" if r["ok"] else "à corriger : " + " ; ".join(r["problems"])
    return {"critic": r, "trace": _step("6. Contrôle qualité", t0, "code", summary)}


def route_after_critic(s: State) -> str:
    if s["critic"]["ok"] or not llm_available() or s["attempts"] > settings.max_rewrites:
        return "finalize"   # le modèle validé (hors ligne / dernier essai) est conforme par construction
    return "write"          # nouvelle rédaction ; au dernier essai, le modèle validé est utilisé (toujours conforme)


def node_finalize(s: State) -> State:
    t0 = time.perf_counter()
    d = s["decision"]
    status = ("en_attente_validation" if d["requires_human"] else
              "demande_info" if d["action"] == "demande_information" else "resolu_auto")
    return {"status": status, "trace": _step("7. Clôture", t0, "code", f"statut : {status}")}


def build_graph():
    g = StateGraph(State)
    for name, fn in [("ingest", node_ingest), ("triage", node_triage), ("context", node_context),
                     ("decide", node_decide), ("write", node_write), ("critic", node_critic),
                     ("finalize", node_finalize)]:
        g.add_node(name, fn)
    g.add_edge(START, "ingest")
    g.add_edge("ingest", "triage")
    g.add_edge("triage", "context")
    g.add_edge("context", "decide")
    g.add_edge("decide", "write")
    g.add_edge("write", "critic")
    g.add_conditional_edges("critic", route_after_critic, {"write": "write", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g.compile()


_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def process_complaint(message: str, sender: str, channel: str = "email", persist: bool = True) -> dict:
    """Point d'entrée unique (API, interface, évaluation) : traite une réclamation de bout en bout."""
    db.init_db()
    t0 = time.perf_counter()
    out = dict(get_graph().invoke({"message": message, "sender": sender, "channel": channel, "trace": []}))
    out["processing_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    out["llm_mode"] = llm_available()
    if persist:
        tri, dec, ctx = out["triage"], out["decision"], out["context"]
        out["ticket_id"] = db.save_ticket({
            "channel": channel, "sender": sender, "customer_id": (ctx.get("customer") or {}).get("id"),
            "order_id": (ctx.get("order") or {}).get("id") or ctx.get("order_id_cited"), "message": message,
            "category": tri["category"], "urgency": tri["urgency"], "action": dec["action"], "amount": dec["amount"],
            "requires_human": int(dec["requires_human"]), "escalation_reasons": ", ".join(dec["escalation_reasons"]),
            "status": out["status"], "reply": out["reply"], "processing_ms": out["processing_ms"],
            "mode": "llm" if out["llm_mode"] else "hors ligne",
            "result": json.dumps({**{k: out[k] for k in ("triage", "decision", "trace", "tool_calls", "critic")},
                                  "context_min": {k: ctx.get(k) for k in ("customer", "order", "order_id_cited")}},
                                 ensure_ascii=False, default=str)})
    return out


def reply_after_approval(ticket: dict) -> str:
    """Après validation par le superviseur : réponse annonçant la décision (et non plus le message d'attente)."""
    r = json.loads(ticket["result"])
    dec = Decision(**{**r["decision"], "requires_human": False, "escalation_reasons": []})
    if dec.action == "escalade_humaine":
        return ticket["reply"]          # pas de décision automatique à annoncer : le conseiller rédige lui-même
    return writer_agent.template_reply(Triage(**r["triage"]), dec, r["context_min"])
