"""Copilote du conseiller : agent ReAct multi-outils (LLM + function calling) qui répond aux questions d'un
conseiller ou d'un superviseur (« Quel est l'historique du client C006 ? », « Pourquoi CMD-1010 est-il escaladé ? »).

Le LLM choisit les outils ; l'application les exécute (outils en lecture seule) et limite le nombre d'itérations.
"""
from __future__ import annotations

import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool

from .. import tools
from ..llm import get_chat, llm_available

SYSTEM = """Tu es le copilote des conseillers du service client de NovaMarket (entreprise fictive).
Tu réponds aux questions des conseillers en utilisant UNIQUEMENT les outils (CRM, commandes, paiements, historique,
politiques, tickets en attente). N'invente aucune donnée. Cite les identifiants (client, commande, section de politique).
Réponds en français, de façon concise et structurée."""

LC_TOOLS = [StructuredTool.from_function(fn) for fn in tools.TOOLS]
BY_NAME = {t.name: fn for t, fn in zip(LC_TOOLS, tools.TOOLS, strict=True)}


def ask(question: str, history: list | None = None, max_iterations: int = 6) -> dict:
    if not llm_available():
        return {"answer": "Le copilote nécessite un LLM : ajoutez une clé GROQ_API_KEY.", "steps": []}
    llm = get_chat().bind_tools(LC_TOOLS)
    msgs = [SystemMessage(SYSTEM)] + list(history or []) + [HumanMessage(question)]
    steps = []
    for _ in range(max_iterations):
        ai: AIMessage = llm.invoke(msgs)
        msgs.append(ai)
        if not ai.tool_calls:
            return {"answer": ai.text.strip(), "steps": steps}
        for call in ai.tool_calls:
            fn = BY_NAME.get(call["name"])
            res = fn(**call["args"]) if fn else {"ok": False, "erreur": f"Outil inconnu : {call['name']}"}
            steps.append({"outil": call["name"], "arguments": call["args"], "ok": res.get("ok")})
            msgs.append(ToolMessage(json.dumps(res, ensure_ascii=False, default=str)[:6000], tool_call_id=call["id"]))
    return {"answer": f"Arrêt après {max_iterations} itérations sans réponse finale.", "steps": steps}
