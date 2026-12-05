"""API REST (FastAPI) : intégration de l'agent dans un CRM, un formulaire web ou un webhook WhatsApp/e-mail.

Lancer : uvicorn reclamia.api:app --reload   → documentation interactive sur http://127.0.0.1:8000/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from . import __version__, db
from .analytics import kpis
from .graph import process_complaint, reply_after_approval
from .llm import llm_available


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="ReclamIA API", version=__version__, lifespan=lifespan,
              description="Agent intelligent de gestion des réclamations et litiges clients (projet académique).")


class ComplaintIn(BaseModel):
    message: str = Field(min_length=3, max_length=5000)
    sender: str = Field(description="E-mail du client")
    channel: Literal["email", "chat", "formulaire", "whatsapp"] = "email"


class ReviewIn(BaseModel):
    approve: bool
    reviewer: str = Field(min_length=2)
    note: str = ""
    reply: Optional[str] = Field(default=None, description="Réponse modifiée par le superviseur (facultatif)")


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "mode": "llm" if llm_available() else "hors ligne"}


@app.post("/complaints")
def create_complaint(c: ComplaintIn):
    out = process_complaint(c.message, c.sender, c.channel)
    return {"ticket_id": out["ticket_id"], "status": out["status"], "triage": out["triage"], "decision": out["decision"],
            "reply": out["reply"], "trace": out["trace"], "processing_ms": out["processing_ms"]}


@app.get("/tickets")
def tickets(status: Optional[str] = None):
    return db.list_tickets(status)


@app.get("/tickets/{ticket_id}")
def ticket(ticket_id: str):
    t = db.get_ticket(ticket_id)
    if not t:
        raise HTTPException(404, "Ticket introuvable")
    return t


@app.post("/tickets/{ticket_id}/review")
def review(ticket_id: str, r: ReviewIn):
    t = db.get_ticket(ticket_id)
    if not t:
        raise HTTPException(404, "Ticket introuvable")
    if t["status"] != "en_attente_validation":
        raise HTTPException(409, f"Ticket non concerné par une validation (statut : {t['status']})")
    reply = r.reply or (reply_after_approval(t) if r.approve else None)
    return db.review_ticket(ticket_id, r.approve, r.reviewer, r.note, reply)


@app.get("/kpis")
def get_kpis():
    return kpis()
