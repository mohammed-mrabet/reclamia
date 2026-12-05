"""Agent de tri : catégorie, urgence, sentiment, langue, numéro de commande, signaux d'escalade.

- Mode LLM : sortie structurée validée par Pydantic (schéma Triage).
- Mode hors ligne (ou en cas d'erreur du LLM) : règles à mots-clés en français, anglais et darija.
"""
from __future__ import annotations

import re

from ..llm import get_chat, llm_available
from ..schemas import Triage
from ..utils import normalize

RULES = [  # ordre de priorité : la première catégorie reconnue l'emporte
    ("donnees_personnelles", ["donnees personnelles", "informations personnelles", "mes donnees", "loi 09 08", "rgpd",
                              "personal data", "supprimer mon compte"]),
    ("facturation", ["deux fois", "debite", "preleve", "double prelevement", "double paiement", "charged twice",
                     "facture deux", "facturee deux", "jouj merrat", "khlesst jouj"]),
    ("colis_endommage", ["carton", "colis etait abime", "colis abime", "ecrase", "arrive casse", "arrivee cassee",
                         "arrive cassee", "trempe", "endommage", "damaged", "arrived broken"]),
    ("produit_defectueux", ["ne s allume", "ne fonctionne", "ne marche", "ne charge", "redemarre", "en panne",
                            "defectueu", "dechire", "fissure", "stopped working", "not working", "doesn t work",
                            "broken", "ma khdamch", "ma khdamach", "khasr", "kayt7bes", "tay7bes"]),
    ("colis_perdu", ["jamais arrive", "jamais recu", "perdu", "never received", "never arrived", "lost", "dey3"]),
    ("retard_livraison", ["retard", "pas encore arrive", "toujours pas", "toujours rien", "devait arriver",
                          "late", "not arrived", "hasn t arrived", "mazal ma", "ma wslat", "ma wsl", "pas recu",
                          "ou en est"]),
    ("retour_produit", ["retourner", "retour", "rembourse", "ne me convient", "refund", "return", "nrj3", "nrje3",
                        "nraja3", "ma 3jbonich"]),
]
LEGAL = ["avocat", "tribunal", "justice", "plainte", "lawyer", "court", "mahkama", "association de consommateurs"]
ABUSIVE = ["incompetents", "voleurs", "escrocs", "idiots", "imbeciles", "bande d", "arnaqueurs"]
NEGATIVE = ["inadmissible", "inacceptable", "scandale", "furieux", "pas normal", "toujours rien", "unacceptable", "!"]
DARIJA = ["dyali", "dyal", "mazal", "bghit", "salam", "wach", "kantsna", "ma 3jb", "khoya", "chi "]
ENGLISH = [" the ", " my ", " is ", " it ", " i ", " was ", " please ", "hello", " order "]


def extract_order_id(text: str) -> str | None:
    m = re.search(r"\bcmd[\s-]?(\d{4})\b", text, flags=re.I)
    return f"CMD-{m.group(1)}" if m else None


def triage_rules(message: str) -> Triage:
    t = normalize(message)
    padded = f" {t} "
    category, hits = "autre", []
    for cat, keys in RULES:
        hits = [k for k in keys if k in t]
        if hits:
            category = cat
            break
    legal = any(k in t for k in LEGAL)
    abusive = any(k in t for k in ABUSIVE)
    negative = any(k in t or k in message for k in NEGATIVE) or abusive or legal
    language = ("darija" if sum(k in padded for k in DARIJA) >= 2 else
                "en" if sum(k in padded for k in ENGLISH) >= 2 else "fr")
    urgency = ("urgente" if legal else
               "haute" if negative or category in ("colis_perdu", "facturation") else "normale")
    summary = f"Réclamation « {category.replace('_', ' ')} »" + (f" ({', '.join(hits[:2])})" if hits else "")
    return Triage(category=category, urgency=urgency, sentiment="negatif" if negative else "neutre",
                  language=language, order_id=extract_order_id(message), legal_threat=legal, abusive=abusive,
                  summary=summary, confidence=0.85 if hits else 0.4)


SYSTEM = """Tu es l'agent de tri du service client de NovaMarket (e-commerce, Maroc).
Analyse la réclamation (français, anglais ou darija marocaine) et remplis le schéma demandé.
Catégories :
- retard_livraison : commande pas encore reçue ou reçue après la date promise ;
- colis_perdu : le client affirme que le colis est perdu ou ne sera jamais livré ;
- colis_endommage : colis ou produit abîmé pendant le transport (carton écrasé, arrivé cassé) ;
- produit_defectueux : le produit ne fonctionne pas ou présente un défaut de fabrication ;
- retour_produit : le client veut renvoyer un produit qui lui convient pas (sans défaut) ;
- facturation : double prélèvement, erreur de montant ;
- donnees_personnelles : accès, copie, suppression de ses données ;
- autre : tout le reste.
order_id : uniquement un numéro cité sous la forme CMD-XXXX (ne l'invente jamais).
Les données personnelles ont été masquées ([EMAIL], [TELEPHONE]…) : c'est normal."""


def triage_llm(masked_message: str) -> Triage:
    llm = get_chat().with_structured_output(Triage)
    result = llm.invoke([("system", SYSTEM), ("human", masked_message)])
    if result.order_id:  # garde-fou : le numéro doit réellement figurer dans le message
        result.order_id = extract_order_id(result.order_id)
        if result.order_id and result.order_id.split("-")[1] not in masked_message:
            result.order_id = None
    if not result.order_id:
        result.order_id = extract_order_id(masked_message)
    return result


def run(masked_message: str) -> tuple[Triage, str]:
    """Renvoie (triage, mode utilisé)."""
    if llm_available():
        try:
            return triage_llm(masked_message), "llm"
        except Exception as e:  # repli sûr si le LLM échoue (quota, format…)
            return triage_rules(masked_message), f"règles (repli : {type(e).__name__})"
    return triage_rules(masked_message), "règles"
