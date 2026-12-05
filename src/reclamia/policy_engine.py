"""Moteur de décision déterministe.

Principe de conception : **le LLM comprend, les règles décident**. Les décisions qui engagent de l'argent ou la
responsabilité de l'entreprise sont prises par des règles explicites, testées et traçables (chaque décision cite les
sections de politique appliquées). Le LLM sert à comprendre la réclamation et à rédiger la réponse.
"""
from __future__ import annotations

from datetime import date

from .config import settings
from .schemas import MONETARY_ACTIONS, Decision, Triage

SERVICES = {
    "montant": "l'équipe des superviseurs",
    "fraude": "l'équipe de contrôle",
    "juridique": "notre service juridique",
    "abus": "un conseiller dédié",
    "donnees_personnelles": "notre délégué à la protection des données",
    "hors_politique": "un conseiller dédié",
    "confiance_faible": "un conseiller dédié",
}


PRIORITY = ["juridique", "donnees_personnelles", "fraude", "abus", "montant", "hors_politique", "confiance_faible"]


def _d(x: str | None) -> date | None:
    return date.fromisoformat(x) if x else None


def _voucher(total: float) -> float:
    return float(round(min(max(total * settings.voucher_rate, settings.voucher_min), settings.voucher_max)))


def _delivery(order: dict, today: date) -> tuple[str, int, list[str], str | None, dict]:
    """Règles de livraison communes aux catégories retard / colis perdu."""
    promised, delivered = _d(order["promised_at"]), _d(order["delivered_at"])
    if order["status"] == "perdue":
        return "remboursement_total", order["total"], ["POL-LIVRAISON#colis-perdu"], None, {"statut": "perdue"}
    if order["status"] == "en_transit":
        late = (today - promised).days
        if late > settings.lost_after_days:
            return ("remboursement_total", order["total"], ["POL-LIVRAISON#colis-perdu"], None,
                    {"retard_jours": late, "statut": "en_transit"})
        if late > settings.minor_delay_days:
            return ("bon_achat", _voucher(order["total"]), ["POL-LIVRAISON#retard"], None,
                    {"retard_jours": late, "statut": "en_transit"})
        motive = "en_transit_a_l_heure" if late <= 0 else "en_transit_retard_leger"
        return "info_suivi", None, ["POL-LIVRAISON#retard"], motive, {"retard_jours": max(late, 0),
                                                                      "date_promise": promised.isoformat()}
    late = (delivered - promised).days if delivered and promised else 0
    if late > settings.minor_delay_days:
        return "bon_achat", _voucher(order["total"]), ["POL-LIVRAISON#retard"], None, {"retard_jours": late}
    return "refus_motive", None, ["POL-LIVRAISON#retard"], "retard_mineur", {"retard_jours": max(late, 0)}


def decide(triage: Triage, ctx: dict) -> Decision:
    """Applique les politiques à la réclamation triée et aux faits récupérés par les outils."""
    today = settings.today()
    cat, order, customer = triage.category, ctx.get("order"), ctx.get("customer")
    action, amount, refs, motive, details = "escalade_humaine", None, [], None, {}
    reasons: list[str] = []

    # 1. Cas qui ne nécessitent pas de commande
    if cat == "donnees_personnelles":
        reasons.append("donnees_personnelles")
        refs = ["POL-ESCALADE#validation"]
    elif cat == "autre":
        reasons.append("hors_politique")
        refs = ["POL-ESCALADE#validation"]
    # 2. Sécurité : la commande doit exister et appartenir au client (POL-ESCALADE#securite)
    elif ctx.get("order_problem"):
        action, motive, refs = "demande_information", ctx["order_problem"], ["POL-ESCALADE#securite"]
    else:
        delivered = _d(order["delivered_at"])
        age = (today - delivered).days if delivered else None
        details["produit"] = order["product_name"]
        if cat in ("retard_livraison", "colis_perdu"):
            action, amount, refs, motive, extra = _delivery(order, today)
            details.update(extra)
        elif cat == "facturation":
            n = len(ctx.get("payments", []))
            if n > 1:
                action, amount, refs = "remboursement_partiel", order["total"] * (n - 1), ["POL-FACTURATION#double-debit"]
                details["nb_paiements"] = n
            else:
                action, motive, refs = "demande_information", "double_non_confirme", ["POL-FACTURATION#non-confirme"]
        elif cat == "colis_endommage" and age is not None and age <= settings.damage_report_days:
            action, refs = "remplacement", ["POL-LIVRAISON#colis-endommage"]
            details["type"] = "transport"
        elif cat in ("produit_defectueux", "colis_endommage"):
            if age is None:
                action, motive, refs = "info_suivi", "en_transit_a_l_heure", ["POL-LIVRAISON#retard"]
            elif age <= settings.warranty_days:
                action, refs = "remplacement", ["POL-GARANTIE#defaut"]
                if cat == "colis_endommage":
                    refs.insert(0, "POL-LIVRAISON#colis-endommage")
                details.update(type="garantie", choix_remboursement=age <= settings.defect_choice_days)
            else:
                action, motive, refs = "refus_motive", "hors_garantie", ["POL-GARANTIE#hors-garantie"]
        elif cat == "retour_produit":
            if age is None:
                action, motive, refs = "info_suivi", "en_transit_a_l_heure", ["POL-LIVRAISON#retard"]
            elif order["product_category"] == "beaute":
                action, motive, refs = "refus_motive", "exclusion_hygiene", ["POL-RETOURS#exclusions"]
            elif age <= settings.return_window_days:
                action, amount, refs = "retour_accepte", order["total"], ["POL-RETOURS#delai"]
            else:
                action, motive, refs = "refus_motive", "hors_delai_retour", ["POL-RETOURS#hors-delai"]
                details["jours_depuis_livraison"] = age

    # 3. Règles de validation humaine (POL-ESCALADE#validation), appliquées à toute proposition
    if action in MONETARY_ACTIONS and amount and amount > settings.refund_approval_threshold:
        reasons.append("montant")
    if action in MONETARY_ACTIONS and customer and ctx.get("refunds_90d", 0) >= settings.fraud_refunds_90d:
        reasons.append("fraude")
    if triage.legal_threat:
        reasons.append("juridique")
    if triage.abusive:
        reasons.append("abus")
    if triage.confidence < settings.min_confidence and action != "demande_information":
        reasons.append("confiance_faible")
    requires_human = bool(reasons)
    if requires_human and "POL-ESCALADE#validation" not in refs:
        refs.append("POL-ESCALADE#validation")

    urgency = "urgente" if "juridique" in reasons else triage.urgency
    rationale = _rationale(action, amount, motive, details, reasons)
    return Decision(action=action, amount=amount, rationale=rationale, motive=motive, details=details,
                    policy_refs=refs, requires_human=requires_human, escalation_reasons=reasons,
                    service=SERVICES[min(reasons, key=PRIORITY.index)] if reasons else None, sla_hours=settings.sla_hours[urgency])


def _rationale(action, amount, motive, details, reasons) -> str:
    txt = {
        "bon_achat": f"Retard de {details.get('retard_jours')} jours (> {settings.minor_delay_days}) : bon d'achat de 10 % plafonné.",
        "remboursement_total": "Colis perdu (statut transporteur ou transit > 10 jours après la date promise) : remboursement intégral.",
        "remboursement_partiel": f"{details.get('nb_paiements')} paiements enregistrés pour une commande : remboursement du doublon.",
        "remplacement": "Produit endommagé ou défectueux couvert : remplacement sans frais.",
        "retour_accepte": f"Retour dans le délai de {settings.return_window_days} jours : retour accepté, remboursement à réception.",
        "info_suivi": "Commande en transit sans retard indemnisable : information de suivi.",
        "refus_motive": f"Demande hors politique ({motive}).",
        "demande_information": f"Information manquante ou incohérente ({motive}).",
        "escalade_humaine": "Demande hors du périmètre des décisions automatiques.",
    }[action]
    if amount:
        txt += f" Montant : {amount:g} MAD."
    if reasons:
        txt += f" Validation humaine requise : {', '.join(reasons)}."
    return txt
