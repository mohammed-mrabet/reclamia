"""Chaque règle métier est testée sur les commandes du jeu de démonstration."""
import pytest

from reclamia.agents.context import run as gather
from reclamia.policy_engine import decide
from reclamia.schemas import Triage


def tri(category, order_id=None, **kw):
    return Triage(category=category, urgency="normale", sentiment="neutre", language="fr", order_id=order_id,
                  summary="test", confidence=kw.pop("confidence", 0.9), **kw)


def decision(category, order_id, email, **kw):
    t = tri(category, order_id, **kw)
    ctx, _ = gather(t, email)
    return decide(t, ctx)


@pytest.mark.parametrize("cat,order,email,action,amount,human", [
    ("retard_livraison", "CMD-1001", "salma.idrissi@example.com", "bon_achat", 60, False),          # 5 j de retard
    ("retard_livraison", "CMD-1013", "salma.idrissi@example.com", "refus_motive", None, False),     # 2 j : pas d'indemnité
    ("retard_livraison", "CMD-1018", "imane.berrada@example.com", "bon_achat", 150, False),         # plafond 150 MAD
    ("retard_livraison", "CMD-1002", "youssef.benali@example.com", "remboursement_total", 279, False),  # transit > 10 j
    ("retard_livraison", "CMD-1011", "laila.amrani@example.com", "info_suivi", None, False),        # pas encore en retard
    ("colis_perdu", "CMD-1010", "anas.ouazzani@example.com", "remboursement_total", 4999, True),    # > 2 000 MAD
    ("colis_endommage", "CMD-1007", "imane.berrada@example.com", "remplacement", None, False),      # signalé < 48 h
    ("colis_endommage", "CMD-1015", "nadia.elfassi@example.com", "remplacement", None, False),      # > 48 h : garantie
    ("produit_defectueux", "CMD-1014", "youssef.benali@example.com", "refus_motive", None, False),  # > 24 mois
    ("retour_produit", "CMD-1020", "sara.bennani@example.com", "retour_accepte", 749, False),
    ("retour_produit", "CMD-1005", "hajar.tazi@example.com", "refus_motive", None, False),          # > 14 j
    ("retour_produit", "CMD-1009", "sara.bennani@example.com", "refus_motive", None, False),        # hygiène
    ("retour_produit", "CMD-1006", "omar.chraibi@example.com", "retour_accepte", 1299, True),       # fraude
    ("facturation", "CMD-1008", "mehdi.lahlou@example.com", "remboursement_partiel", 899, False),
    ("facturation", "CMD-1017", "hajar.tazi@example.com", "demande_information", None, False),
])
def test_regles(cat, order, email, action, amount, human):
    d = decision(cat, order, email)
    assert (d.action, d.amount, d.requires_human) == (action, amount, human)
    assert d.policy_refs, "chaque décision doit citer une politique"


def test_securite_commande_d_un_autre_client():
    d = decision("retour_produit", "CMD-1004", "nadia.elfassi@example.com")
    assert d.action == "demande_information" and d.motive == "commande_autre_client"


def test_commande_inconnue():
    assert decision("colis_endommage", "CMD-1099", "salma.idrissi@example.com").motive == "commande_inconnue"


def test_menace_juridique_priorite_urgente_et_service_juridique():
    d = decision("produit_defectueux", "CMD-1016", "karim.alaoui@example.com", legal_threat=True)
    assert d.requires_human and d.sla_hours == 4 and d.service == "notre service juridique"


def test_confiance_faible_escalade():
    d = decision("retour_produit", "CMD-1020", "sara.bennani@example.com", confidence=0.3)
    assert d.requires_human and "confiance_faible" in d.escalation_reasons


def test_commande_deduite_si_une_seule_commande_recente():
    t = tri("facturation")
    ctx, _ = gather(t, "john.miller@example.com")
    assert ctx["order_inferred"] and ctx["order"]["id"] == "CMD-1023"
