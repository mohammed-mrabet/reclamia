"""Agent de contexte : rassemble les faits nécessaires à la décision en appelant les outils métier.

Ordre des appels : client (par l'e-mail de l'expéditeur) → commande (citée, sinon déduite) → contrôle d'appartenance
→ paiements → historique → passages de politique pertinents. Chaque appel est journalisé dans la trace.
"""
from __future__ import annotations

from datetime import timedelta

from .. import tools
from ..config import settings
from ..schemas import Triage

NEEDS_ORDER = {"retard_livraison", "colis_perdu", "colis_endommage", "produit_defectueux", "retour_produit", "facturation"}

QUERIES = {
    "retard_livraison": "retard de livraison indemnisation bon d'achat",
    "colis_perdu": "colis perdu remboursement intégral réexpédition",
    "colis_endommage": "colis endommagé 48 heures remplacement",
    "produit_defectueux": "produit défectueux garantie remplacement",
    "retour_produit": "retour produit délai 14 jours remboursement exclusions",
    "facturation": "double prélèvement remboursement facturation",
    "donnees_personnelles": "données personnelles délégué protection",
    "autre": "demande hors politique escalade conseiller",
}


def run(triage: Triage, sender: str) -> tuple[dict, list[dict]]:
    calls: list[dict] = []

    def call(fn, *args):
        res = fn(*args)
        calls.append({"outil": fn.__name__, "arguments": list(args), "ok": res.get("ok")})
        return res

    ctx: dict = {"customer": None, "order": None, "payments": [], "history": [], "refunds_90d": 0,
                 "order_inferred": False, "order_problem": None}
    r = call(tools.find_customer, sender)
    customer = r.get("customer")
    ctx["customer"] = customer

    if triage.category in NEEDS_ORDER:
        order_id = triage.order_id
        if not customer:
            ctx["order_problem"] = "client_inconnu"
        else:
            if not order_id:  # déduction prudente : une seule commande récente
                recent = call(tools.list_customer_orders, customer["id"]).get("orders", [])
                since = (settings.today() - timedelta(days=settings.inference_window_days)).isoformat()
                recent = [o for o in recent if o["ordered_at"] >= since]
                if len(recent) == 1:
                    order_id, ctx["order_inferred"] = recent[0]["id"], True
                else:
                    ctx["order_problem"] = "commande_absente"
                    ctx["recent_orders"] = [o["id"] for o in recent]
            if order_id:
                r = call(tools.get_order, order_id)
                order = r.get("order")
                if not order:
                    ctx["order_problem"] = "commande_inconnue"
                elif order["customer_id"] != customer["id"]:
                    ctx["order_problem"] = "commande_autre_client"   # on ne révèle rien de cette commande
                else:
                    ctx["order"] = order
                    ctx["payments"] = call(tools.get_payments, order_id).get("payments", [])
        ctx["order_id_cited"] = order_id
    if customer:
        h = call(tools.get_customer_history, customer["id"])
        ctx["history"], ctx["refunds_90d"] = h.get("history", []), h.get("refunds_90d", 0)
    ctx["passages"] = call(tools.search_policies, QUERIES[triage.category] + " " + triage.summary).get("passages", [])
    return ctx, calls
