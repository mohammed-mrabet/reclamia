"""Indicateurs du tableau de bord, calculés à partir des tickets."""
from __future__ import annotations

from . import db


def kpis() -> dict:
    t = db.list_tickets(limit=10_000)
    n = len(t)
    auto = sum(x["status"] == "resolu_auto" for x in t)
    pending = sum(x["status"] == "en_attente_validation" for x in t)
    money = sum(x["amount"] or 0 for x in t if x["status"] in ("resolu_auto", "valide")
                and x["action"] in ("bon_achat", "remboursement_total", "remboursement_partiel", "retour_accepte"))
    cats, status = {}, {}
    for x in t:
        cats[x["category"]] = cats.get(x["category"], 0) + 1
        status[x["status"]] = status.get(x["status"], 0) + 1
    return {"tickets": n, "resolus_automatiquement": auto, "taux_resolution_auto": auto / n if n else 0.0,
            "en_attente_validation": pending, "demandes_information": status.get("demande_info", 0),
            "montant_engage_mad": money,
            "temps_moyen_ms": round(sum(x["processing_ms"] or 0 for x in t) / n, 1) if n else 0.0,
            "par_categorie": cats, "par_statut": status}
