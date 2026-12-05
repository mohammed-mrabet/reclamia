"""Agent critique (contrôle qualité) : vérifie la réponse AVANT envoi. Contrôles déterministes, donc fiables :
montants, promesses interdites, numéro de commande, données personnelles, langue, longueur."""
from __future__ import annotations

import re

from ..privacy import mask_pii
from ..schemas import Decision, Triage
from ..utils import normalize

AMOUNT_RE = re.compile(r"(\d[\d\s.,]*)\s*(?:mad|dh|dhs|dirhams?)\b", re.I)
PROMISES = ["nous procedons", "nous vous remboursons", "vous sera rembourse", "rembourse integralement", "bon d achat de", "nous vous offrons",
            "we will refund", "we are issuing", "voucher of", "has been approved", "est acceptee", "is accepted"]
FR_WORDS = [" nous ", " votre ", " vous ", " commande "]
EN_WORDS = [" we ", " your ", " you ", " order "]


def _num(s: str) -> float:
    s = s.replace(" ", "").replace(" ", "")
    s = s.replace(",", ".") if s.count(",") == 1 and len(s.split(",")[1]) <= 2 else s.replace(",", "")
    try:
        return float(s.rstrip("."))
    except ValueError:
        return -1


def review(reply: str, triage: Triage, decision: Decision, ctx: dict) -> dict:
    problems = []
    allowed = {float(decision.amount)} if decision.amount and not decision.requires_human else set()
    found = {_num(m) for m in AMOUNT_RE.findall(reply)}
    if found - allowed:
        problems.append(f"montant(s) non autorisé(s) : {sorted(found - allowed)} (autorisé : {sorted(allowed) or 'aucun'})")
    n = f" {normalize(reply)} "
    if decision.requires_human:
        bad = [p for p in PROMISES if p in n]
        if bad:
            problems.append(f"promesse interdite avant validation humaine : {bad}")
    order = ctx.get("order")
    if order and order["id"] not in reply:
        problems.append(f"numéro de commande {order['id']} absent")
    _, pii = mask_pii(reply)
    if pii:
        problems.append(f"données personnelles dans la réponse : {pii}")
    en = triage.language == "en"
    if sum(w in n for w in (FR_WORDS if en else EN_WORDS)) >= 3:
        problems.append("réponse dans la mauvaise langue")
    if len(reply) > 1500:
        problems.append("réponse trop longue")
    return {"ok": not problems, "problems": problems}
