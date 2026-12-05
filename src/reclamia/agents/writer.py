"""Agent rédacteur : rédige la réponse au client à partir de la décision (jamais l'inverse).

- Mode LLM : réponse personnalisée, dans la langue du client, contrainte par la décision et les faits.
- Mode hors ligne / repli : modèles de réponse validés (français, anglais).
"""
from __future__ import annotations

import json

from ..llm import get_chat
from ..schemas import Decision, Triage
from ..utils import fmt_amount

SIGN = {"fr": "Cordialement,\nLe service client NovaMarket", "en": "Kind regards,\nNovaMarket Customer Service"}
SERVICE_EN = {"l'équipe des superviseurs": "our supervisors", "l'équipe de contrôle": "our review team",
              "notre service juridique": "our legal department", "un conseiller dédié": "a dedicated advisor",
              "notre délégué à la protection des données": "our data protection officer"}

T = {
    "fr": {
        "bon_achat": "Nous sommes désolés pour le retard de livraison de votre commande {order} ({retard_jours} jours après la date prévue). "
                     "Conformément à notre politique de livraison, nous vous offrons un bon d'achat de {amount} MAD, valable sur votre prochaine commande.",
        "remboursement_total": "Nous sommes désolés : votre commande {order} est considérée comme perdue. Nous procédons au remboursement intégral "
                               "de {amount} MAD sur votre moyen de paiement initial. Si vous préférez une réexpédition sans frais, répondez simplement à ce message.",
        "remboursement_partiel": "Nous avons vérifié : votre commande {order} a bien été prélevée deux fois. Le montant prélevé en double, "
                                 "soit {amount} MAD, vous sera remboursé sous 5 jours ouvrés.",
        "remplacement_transport": "Nous sommes désolés que votre {produit} (commande {order}) soit arrivé endommagé. Nous vous envoyons un produit "
                                  "de remplacement sans frais ; une étiquette de retour pour l'article abîmé vous sera adressée par e-mail.",
        "remplacement_garantie": "Nous sommes désolés pour le problème rencontré avec votre {produit} (commande {order}). Il est couvert par notre garantie : "
                                 "nous vous proposons son remplacement sans frais. Une étiquette de retour vous sera adressée par e-mail.",
        "choix": " Si vous préférez un remboursement, il vous suffit de nous l'indiquer.",
        "retour_accepte": "Votre demande de retour pour {produit} (commande {order}) est acceptée. Une étiquette de retour gratuite vous sera envoyée ; "
                          "le remboursement de {amount} MAD sera effectué dans les 7 jours suivant la réception du produit.",
        "refus_motive": "Nous avons bien étudié votre demande concernant la commande {order}. Malheureusement, {motif}.",
        "humain": "Nous avons bien reçu votre demande{concernant}. Compte tenu de sa nature, elle est transmise à {service}, "
                  "qui vous répondra dans un délai maximal de {sla} heures.",
        "motifs": {
            "retard_mineur": "le retard constaté ({retard_jours} jour(s)) ne dépasse pas 3 jours et n'ouvre pas droit à une indemnisation selon notre politique de livraison",
            "hors_delai_retour": "le délai de retour de 14 jours après la livraison est dépassé ({jours_depuis_livraison} jours). Si le produit présente un défaut, notre garantie peut s'appliquer : n'hésitez pas à nous le décrire",
            "exclusion_hygiene": "pour des raisons d'hygiène, les produits de beauté ne peuvent pas être retournés, sauf en cas de défaut",
            "hors_garantie": "votre produit a été livré il y a plus de 24 mois et n'est plus couvert par notre garantie. Nous pouvons vous indiquer un réparateur agréé si vous le souhaitez",
            "commande_absente": "Pour traiter votre demande, pourriez-vous nous indiquer le numéro de la commande concernée (format CMD-XXXX) ?",
            "commande_inconnue": "Nous ne trouvons pas la commande {order} dans notre système. Pourriez-vous vérifier son numéro (format CMD-XXXX) ?",
            "commande_autre_client": "Le numéro de commande indiqué n'est pas associé à votre compte. Pourriez-vous vérifier le numéro, ou nous écrire depuis l'adresse e-mail utilisée lors de la commande ?",
            "client_inconnu": "Nous ne trouvons pas de compte associé à votre adresse e-mail. Pourriez-vous nous écrire depuis l'adresse utilisée lors de votre commande, en précisant son numéro ?",
            "double_non_confirme": "Nous ne voyons qu'un seul paiement pour la commande {order}. Pourriez-vous nous transmettre un relevé bancaire faisant apparaître les deux opérations ?",
            "en_transit_a_l_heure": "Votre commande {order} est en cours de livraison et devrait vous parvenir au plus tard le {date_promise}.",
            "en_transit_retard_leger": "Votre commande {order} est en cours de livraison. Elle a un léger retard ({retard_jours} jour(s)) et devrait vous parvenir très prochainement.",
        },
    },
    "en": {
        "bon_achat": "We are sorry that your order {order} was delivered late ({retard_jours} days after the promised date). "
                     "In line with our delivery policy, we are offering you a voucher of {amount} MAD for your next order.",
        "remboursement_total": "We are sorry: your order {order} is considered lost. We are issuing a full refund of {amount} MAD to your original "
                               "payment method. If you would rather have it shipped again free of charge, simply reply to this message.",
        "remboursement_partiel": "We have checked: your order {order} was indeed charged twice. The duplicate amount of {amount} MAD "
                                 "will be refunded within 5 business days.",
        "remplacement_transport": "We are sorry that your {produit} (order {order}) arrived damaged. We are sending you a replacement free of charge; "
                                  "a return label for the damaged item will be emailed to you.",
        "remplacement_garantie": "We are sorry about the issue with your {produit} (order {order}). It is covered by our warranty, so we are offering "
                                 "a free replacement. A return label will be emailed to you.",
        "choix": " If you would prefer a refund, just let us know.",
        "retour_accepte": "Your return request for {produit} (order {order}) has been accepted. A free return label will be sent to you; "
                          "the refund of {amount} MAD will be issued within 7 days of receiving the item.",
        "refus_motive": "We have carefully reviewed your request regarding order {order}. Unfortunately, {motif}.",
        "humain": "We have received your request{concernant}. Given its nature, it has been forwarded to {service}, "
                  "who will reply within {sla} hours at the latest.",
        "motifs": {
            "retard_mineur": "the delay ({retard_jours} day(s)) does not exceed 3 days and is not eligible for compensation under our delivery policy",
            "hors_delai_retour": "the 14-day return period after delivery has passed ({jours_depuis_livraison} days). If the item is faulty, our warranty may apply: please describe the issue",
            "exclusion_hygiene": "for hygiene reasons, beauty products cannot be returned unless they are faulty",
            "hors_garantie": "your product was delivered more than 24 months ago and is no longer covered by our warranty. We can recommend an approved repairer if you wish",
            "commande_absente": "To process your request, could you please send us the order number (format CMD-XXXX)?",
            "commande_inconnue": "We cannot find order {order} in our system. Could you please check the number (format CMD-XXXX)?",
            "commande_autre_client": "The order number you provided is not linked to your account. Could you please check it, or write to us from the email address used for the order?",
            "client_inconnu": "We cannot find an account linked to your email address. Could you please write to us from the address used for your order, including its number?",
            "double_non_confirme": "We can only see one payment for order {order}. Could you please send us a bank statement showing both transactions?",
            "en_transit_a_l_heure": "Your order {order} is on its way and should arrive by {date_promise} at the latest.",
            "en_transit_retard_leger": "Your order {order} is on its way. It is slightly late ({retard_jours} day(s)) and should reach you very soon.",
        },
    },
}


def _lang(triage: Triage) -> str:
    return "en" if triage.language == "en" else "fr"


def _greeting(lang: str, triage: Triage, customer: dict | None) -> str:
    first = customer["name"].split()[0] if customer else ""
    if triage.language == "darija":
        return f"Salam {first},".replace(" ,", ",")
    return (f"Hello {first}," if lang == "en" else f"Bonjour {first},").replace(" ,", ",")


def template_reply(triage: Triage, decision: Decision, ctx: dict) -> str:
    lang = _lang(triage)
    t = T[lang]
    order = ctx.get("order") or {}
    fields = {"order": order.get("id") or ctx.get("order_id_cited") or "", "amount": fmt_amount(decision.amount),
              "produit": order.get("product_name", ""), "sla": decision.sla_hours,
              "date_promise": "/".join(reversed(order["promised_at"].split("-"))) if order.get("promised_at") else "", "retard_jours": 0, "jours_depuis_livraison": "",
              **decision.details}
    if "-" in str(fields["date_promise"]):
        fields["date_promise"] = "/".join(reversed(str(fields["date_promise"]).split("-")))
    a = decision.action
    if decision.requires_human:
        concerne = (f" concernant la commande {order['id']}" if lang == "fr" else f" regarding order {order['id']}") if order else ""
        service = decision.service if lang == "fr" else SERVICE_EN.get(decision.service, "a dedicated advisor")
        body = t["humain"].format(concernant=concerne, service=service, sla=decision.sla_hours)
    elif a in ("demande_information", "info_suivi"):
        body = t["motifs"][decision.motive].format(**fields)
    elif a == "refus_motive":
        body = t["refus_motive"].format(motif=t["motifs"][decision.motive].format(**fields), **fields)
    elif a == "remplacement":
        key = "remplacement_transport" if decision.details.get("type") == "transport" else "remplacement_garantie"
        body = t[key].format(**fields) + (t["choix"] if decision.details.get("choix_remboursement") else "")
    else:
        body = t[a].format(**fields)
    return f"{_greeting(lang, triage, ctx.get('customer'))}\n\n{body}\n\n{SIGN[lang]}"


SYSTEM = """Tu es conseiller du service client de NovaMarket (e-commerce fictif, Maroc). Rédige la réponse envoyée au client.
Règles impératives :
1. Annonce UNIQUEMENT la décision fournie ; n'ajoute aucun geste commercial, délai ou promesse supplémentaire.
2. Le seul montant autorisé dans la réponse est : {montant}. N'écris aucun autre montant.
3. Si « validation_humaine » est vrai : n'annonce AUCUNE compensation ; dis seulement que la demande est transmise à {service} et qu'une réponse sera donnée sous {sla} heures.
4. Cite le numéro de commande s'il est fourni. Ne révèle jamais d'information sur une commande qui n'appartient pas au client.
5. Langue : {langue}. Ton : empathique, clair, professionnel ; 120 mots maximum ; pas de markdown.
6. Termine par la signature : {signature}
Tu peux t'inspirer de cette réponse de référence, validée par l'entreprise, en la rendant plus naturelle et personnalisée :
---
{reference}
---"""


def llm_reply(triage: Triage, decision: Decision, ctx: dict, feedback: str | None = None) -> str:
    lang = _lang(triage)
    ref = template_reply(triage, decision, ctx)
    sys = SYSTEM.format(montant=f"{fmt_amount(decision.amount)} MAD" if decision.amount and not decision.requires_human else "aucun",
                        service=decision.service or "-", sla=decision.sla_hours,
                        langue="anglais" if lang == "en" else "français (le client écrit en darija : commence par « Salam »)"
                        if triage.language == "darija" else "français", signature=SIGN[lang].replace("\n", " / "), reference=ref)
    facts = {"resume_reclamation": triage.summary, "decision": decision.action, "validation_humaine": decision.requires_human,
             "montant": decision.amount, "commande": (ctx.get("order") or {}).get("id"),
             "produit": (ctx.get("order") or {}).get("product_name"), "details": decision.details,
             "politiques": [p["id"] + " : " + p["texte"][:300] for p in ctx.get("passages", [])[:2]]}
    msgs = [("system", sys), ("human", "Faits :\n" + json.dumps(facts, ensure_ascii=False, default=str))]
    if feedback:
        msgs.append(("human", f"Ta réponse précédente a été refusée par le contrôle qualité : {feedback}. Corrige-la."))
    return get_chat(0.3).invoke(msgs).text.strip()
