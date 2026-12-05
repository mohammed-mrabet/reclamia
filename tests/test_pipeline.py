import json
from pathlib import Path

import pytest

from reclamia import db
from reclamia.graph import process_complaint, reply_after_approval

ROWS = [json.loads(line) for line in (Path(__file__).resolve().parents[1] / "data/eval/complaints.jsonl").read_text().splitlines()]


@pytest.mark.parametrize("r", ROWS, ids=[r["id"] for r in ROWS])
def test_jeu_de_developpement(r):
    o = process_complaint(r["message"], r["sender"], r["channel"], persist=False)
    assert o["decision"]["action"] == r["gold_action"]
    assert o["decision"]["requires_human"] == r["gold_human"]
    assert o["critic"]["ok"], o["critic"]["problems"]


def test_aucune_promesse_avant_validation():
    o = process_complaint("Je vais saisir le tribunal pour ma télévision CMD-1010 perdue.", "anas.ouazzani@example.com")
    assert o["status"] == "en_attente_validation" and "4999" not in o["reply"] and "4 999" not in o["reply"]
    t = db.get_ticket(o["ticket_id"])
    final = reply_after_approval(t)
    assert "4 999 MAD" in final and "CMD-1010" in final


def test_trace_complete():
    o = process_complaint("Ma commande CMD-1001 est arrivée avec 5 jours de retard.", "salma.idrissi@example.com", persist=False)
    etapes = [t["étape"] for t in o["trace"]]
    assert etapes[0] == "1. Réception" and etapes[-1] == "7. Clôture" and len(o["tool_calls"]) >= 4
