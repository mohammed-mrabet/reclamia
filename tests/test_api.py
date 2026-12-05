from fastapi.testclient import TestClient

from reclamia.api import app

client = TestClient(app)


def test_cycle_complet_avec_validation_humaine():
    r = client.post("/complaints", json={"message": "Je veux retourner l'ordinateur CMD-1004, il ne me convient pas.",
                                         "sender": "karim.alaoui@example.com", "channel": "formulaire"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "en_attente_validation" and body["decision"]["amount"] == 6999
    tid = body["ticket_id"]
    assert any(t["id"] == tid for t in client.get("/tickets", params={"status": "en_attente_validation"}).json())
    r = client.post(f"/tickets/{tid}/review", json={"approve": True, "reviewer": "Superviseur A"})
    assert r.json()["status"] == "valide" and "6 999 MAD" in r.json()["reply"]   # réponse finale annonçant la décision
    assert client.post(f"/tickets/{tid}/review", json={"approve": True, "reviewer": "Superviseur B"}).status_code == 409
    assert client.get("/kpis").json()["tickets"] >= 1


def test_validation_des_entrees():
    assert client.post("/complaints", json={"message": "", "sender": "x"}).status_code == 422
    assert client.get("/tickets/INCONNU").status_code == 404
