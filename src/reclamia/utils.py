"""Fonctions utilitaires partagées."""
from __future__ import annotations

import re
import unicodedata


def normalize(text: str) -> str:
    """Minuscules, sans accents, ponctuation légère retirée, espaces simples."""
    t = unicodedata.normalize("NFD", str(text).lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[’'`_\-‐‑–]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def fmt_amount(x: float | None) -> str:
    if x is None:
        return "—"
    return f"{x:,.0f}".replace(",", " ") if float(x).is_integer() else f"{x:,.2f}".replace(",", " ")
