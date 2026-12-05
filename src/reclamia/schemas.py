"""Schémas de données (Pydantic) échangés entre les agents."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Category = Literal["retard_livraison", "colis_perdu", "colis_endommage", "produit_defectueux",
                   "retour_produit", "facturation", "donnees_personnelles", "autre"]
Urgency = Literal["urgente", "haute", "normale"]
Action = Literal["bon_achat", "remboursement_total", "remboursement_partiel", "remplacement", "retour_accepte",
                 "info_suivi", "refus_motive", "demande_information", "escalade_humaine"]

CATEGORIES = list(Category.__args__)
ACTIONS = list(Action.__args__)
MONETARY_ACTIONS = {"bon_achat", "remboursement_total", "remboursement_partiel", "retour_accepte"}


class Triage(BaseModel):
    """Sortie de l'agent de tri : ce que dit la réclamation (et non ce que décide l'entreprise)."""
    category: Category = Field(description="Catégorie principale de la réclamation")
    urgency: Urgency = Field(description="urgente si menace juridique ; haute si client très mécontent, colis perdu ou litige de paiement")
    sentiment: Literal["positif", "neutre", "negatif"]
    language: Literal["fr", "en", "darija", "ar", "autre"] = Field(description="Langue du message client")
    order_id: Optional[str] = Field(default=None, description="Numéro de commande au format CMD-XXXX s'il est cité, sinon null")
    legal_threat: bool = Field(default=False, description="Le client menace d'une action en justice ou cite un avocat")
    abusive: bool = Field(default=False, description="Le message contient des insultes")
    summary: str = Field(description="Résumé neutre de la demande en une phrase")
    confidence: float = Field(ge=0, le=1, description="Confiance dans la catégorie (0 à 1)")


class Decision(BaseModel):
    """Sortie du moteur de décision : ce que l'entreprise accepte de faire, avec ses justifications."""
    action: Action
    amount: Optional[float] = None
    rationale: str
    motive: Optional[str] = None                  # code utilisé pour rédiger la réponse (ex. hors_delai_retour)
    details: dict = Field(default_factory=dict)
    policy_refs: list[str] = Field(default_factory=list)
    requires_human: bool = False
    escalation_reasons: list[str] = Field(default_factory=list)
    service: Optional[str] = None                 # service destinataire en cas d'escalade
    sla_hours: int = 72
