"""Masquage des données personnelles avant tout envoi à un LLM (principe de minimisation, loi 09-08)."""
from __future__ import annotations

import re

PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("IBAN_RIB", re.compile(r"\b(?:MA\d{2}[ ]?)?\d(?:[ ]?\d){19,23}\b")),
    ("CARTE", re.compile(r"\b\d(?:[ -]?\d){12,15}\b")),
    ("TELEPHONE", re.compile(r"(?:\+212[ .-]?|\b0)[5-7](?:[ .-]?\d){8}\b")),
    ("CIN", re.compile(r"\b[A-Z]{1,2}\d{5,6}\b")),
]


def mask_pii(text: str) -> tuple[str, dict]:
    """Remplace e-mails, téléphones, cartes, RIB et CIN par des balises. Renvoie (texte masqué, comptage)."""
    found: dict[str, int] = {}
    masked = text
    for label, pattern in PATTERNS:
        masked, n = pattern.subn(f"[{label}]", masked)
        if n:
            found[label] = found.get(label, 0) + n
    return masked, found
