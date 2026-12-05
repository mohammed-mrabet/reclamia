"""Accès au LLM (Groq). Si aucune clé n'est disponible, le système fonctionne en mode « hors ligne » :
chaque agent utilise alors sa version déterministe (règles et modèles de réponse)."""
from __future__ import annotations

import os
from functools import lru_cache

from .config import settings

PREFERRED = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "qwen/qwen3-32b", "openai/gpt-oss-20b"]
EXCLUDED = ("whisper", "guard", "orpheus", "tts", "safeguard")


def llm_available() -> bool:
    return not settings.offline and os.getenv("GROQ_API_KEY", "").startswith("gsk_")


@lru_cache(maxsize=1)
def model_name() -> str:
    if settings.model != "auto":
        return settings.model
    try:
        from groq import Groq
        ids = sorted(m.id for m in Groq().models.list().data)
        return next((m for m in PREFERRED if m in ids), None) or next(m for m in ids if not any(x in m for x in EXCLUDED))
    except Exception:
        return PREFERRED[0]


@lru_cache(maxsize=4)
def get_chat(temperature: float = 0.0):
    from langchain_core.rate_limiters import InMemoryRateLimiter
    from langchain_groq import ChatGroq
    name = model_name()
    options = dict(model=name, temperature=temperature, max_tokens=1500, timeout=60, max_retries=4,
                   rate_limiter=InMemoryRateLimiter(requests_per_second=0.5, check_every_n_seconds=0.1, max_bucket_size=2))
    if name.startswith("openai/gpt-oss"):
        options["reasoning_effort"] = "low"
    return ChatGroq(**options)
