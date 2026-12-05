"""Outils métier de l'agent. Chaque outil renvoie un dictionnaire {ok: bool, ...} et ne lève jamais d'exception
(même principe que le TP 8) : l'agent peut toujours lire le résultat et décider de la suite."""
from __future__ import annotations

from . import db
from .retrieval import get_index


def _safe(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as e:  # pragma: no cover - filet de sécurité
            return {"ok": False, "erreur": f"{type(e).__name__}: {e}"}
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper


@_safe
def find_customer(email: str) -> dict:
    """Retrouve un client à partir de son adresse e-mail."""
    c = db.get_customer_by_email(email)
    return {"ok": True, "customer": c} if c else {"ok": False, "erreur": "Client inconnu pour cet e-mail."}


@_safe
def get_order(order_id: str) -> dict:
    """Détail d'une commande (produit, montant, statut, dates promise et de livraison)."""
    o = db.get_order(order_id)
    return {"ok": True, "order": o} if o else {"ok": False, "erreur": f"Commande {order_id} introuvable."}


@_safe
def list_customer_orders(customer_id: str) -> dict:
    """Liste des commandes d'un client, de la plus récente à la plus ancienne."""
    return {"ok": True, "orders": db.list_orders(customer_id)}


@_safe
def get_payments(order_id: str) -> dict:
    """Paiements enregistrés pour une commande (permet de vérifier un double prélèvement)."""
    p = db.get_payments(order_id)
    return {"ok": True, "payments": p, "nb_paiements": len(p)}


@_safe
def get_customer_history(customer_id: str) -> dict:
    """Historique du client (remboursements, bons d'achat, réclamations) et nombre de remboursements sur 90 jours."""
    return {"ok": True, "history": db.get_history(customer_id), "refunds_90d": db.count_refunds(customer_id, 90)}


@_safe
def search_policies(query: str, k: int = 3) -> dict:
    """Recherche les passages des politiques de l'entreprise les plus pertinents pour une question."""
    return {"ok": True, "passages": get_index().search(query, k)}


@_safe
def pending_tickets() -> dict:
    """Tickets en attente de validation par un superviseur."""
    t = db.list_tickets("en_attente_validation")
    return {"ok": True, "tickets": [{k: x[k] for k in ("id", "category", "action", "amount", "escalation_reasons",
                                                       "order_id", "created_at")} for x in t]}


TOOLS = [find_customer, get_order, list_customer_orders, get_payments, get_customer_history, search_policies,
         pending_tickets]
