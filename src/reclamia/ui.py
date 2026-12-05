"""Interface web (Gradio) : traitement des réclamations, validation humaine, tableau de bord, copilote, politiques.

Lancer :  python -m reclamia.ui            (ou :  reclamia-ui)
          RECLAMIA_SHARE=1 python -m reclamia.ui   → lien public temporaire *.gradio.live
"""
from __future__ import annotations

import json
import os

import gradio as gr
import pandas as pd

from . import db
from .agents import copilot
from .analytics import kpis
from .config import settings
from .graph import process_complaint, reply_after_approval
from .llm import llm_available, model_name
from .retrieval import get_index
from .utils import fmt_amount

STATUS_LABEL = {"resolu_auto": "✅ Résolu automatiquement", "en_attente_validation": "🧑‍💼 En attente de validation humaine",
                "demande_info": "❓ Information demandée au client", "valide": "✅ Validé par un superviseur",
                "rejete": "⛔ Rejeté par un superviseur"}
URGENCY = {"urgente": "🔴 urgente", "haute": "🟠 haute", "normale": "🟢 normale"}


def _examples():
    rows = [json.loads(line) for line in (settings.data_dir / "eval/complaints.jsonl").read_text(encoding="utf-8").splitlines()]
    keep = ["R01", "R02", "R03", "R04", "R08", "R16", "R26", "R12", "R31", "R32", "R05", "R34"]
    return [[r["channel"], r["sender"], r["message"]] for r in rows if r["id"] in keep]


def _customers():
    db.init_db()
    with db.connection() as con:
        return [r[0] for r in con.execute("SELECT email FROM customers ORDER BY id")]


def traiter(channel, sender, message):
    if not message or not message.strip():
        return "Écrivez une réclamation.", "", "", None, None, ""
    try:
        o = process_complaint(message, sender or "", channel)
    except Exception as e:
        return f"⚠️ Erreur : {type(e).__name__} : {e}", "", "", None, None, ""
    t, d, c = o["triage"], o["decision"], o["context"]
    cust, order = c.get("customer"), c.get("order")
    carte = (f"### {STATUS_LABEL[o['status']]}\n"
             f"**Ticket** `{o['ticket_id']}` · **traité en** {o['processing_ms']:.0f} ms · "
             f"**mode** {'LLM ' + model_name() if o['llm_mode'] else 'hors ligne (règles)'}\n\n"
             f"| Tri | |\n|---|---|\n| Catégorie | **{t['category']}** (confiance {t['confidence']:.2f}) |\n"
             f"| Urgence · sentiment · langue | {URGENCY[t['urgency']]} · {t['sentiment']} · {t['language']} |\n"
             f"| Client | {cust['name'] + ' (' + cust['id'] + ', ' + cust['segment'] + ')' if cust else 'inconnu'} |\n"
             f"| Commande | {order['id'] + ' — ' + order['product_name'] + ' — ' + fmt_amount(order['total']) + ' MAD — ' + order['status'] if order else (c.get('order_problem') or '—')} |\n"
             f"| Signaux | {'⚖️ menace juridique ' if t['legal_threat'] else ''}{'🤬 propos injurieux ' if t['abusive'] else ''}"
             f"{'🔁 ' + str(c.get('refunds_90d')) + ' remboursements / 90 j' if c.get('refunds_90d') else ''} |")
    decision = (f"**Décision : `{d['action']}`**" + (f" — **{fmt_amount(d['amount'])} MAD**" if d["amount"] else "") +
                f" · délai de réponse : {d['sla_hours']} h\n\n{d['rationale']}\n\n" +
                (f"🧑‍💼 **Validation humaine requise** : {', '.join(d['escalation_reasons'])} → {d['service']}\n\n" if d["requires_human"] else "") +
                "**Politiques appliquées :**\n" + "\n".join(f"- `{r}` — {get_index().get(r)['texte'].replace(chr(10), ' ')[:180]}…" for r in d["policy_refs"] if get_index().get(r)))
    trace = pd.DataFrame(o["trace"])
    outils = pd.DataFrame([{**x, "arguments": ", ".join(map(str, x["arguments"]))} for x in o["tool_calls"]])
    return carte, o["reply"], decision, trace, outils, o["masked_message"]


def file_validation():
    t = db.list_tickets("en_attente_validation")
    df = pd.DataFrame([{"ticket": x["id"], "catégorie": x["category"], "action proposée": x["action"],
                        "montant (MAD)": x["amount"], "motifs": x["escalation_reasons"], "commande": x["order_id"],
                        "reçu le": x["created_at"]} for x in t])
    return df, gr.update(choices=[x["id"] for x in t], value=t[0]["id"] if t else None)


def detail_ticket(tid):
    t = db.get_ticket(tid) if tid else None
    if not t:
        return "Aucun ticket sélectionné.", ""
    r = json.loads(t["result"])
    d = r["decision"]
    md = (f"**{t['id']}** · {t['channel']} · {t['sender']}\n\n> {t['message']}\n\n"
          f"**Proposition de l'agent : `{d['action']}`**" + (f" — {fmt_amount(d['amount'])} MAD" if d["amount"] else "") +
          f"\n\n{d['rationale']}\n\n**Motifs d'escalade :** {', '.join(d['escalation_reasons'])}")
    return md, reply_after_approval(t)


def valider(tid, reviewer, note, reply, approve):
    if not tid:
        return "Sélectionnez un ticket.", *file_validation()
    if not reviewer or len(reviewer.strip()) < 2:
        return "Indiquez le nom du superviseur.", *file_validation()
    t = db.review_ticket(tid, approve, reviewer.strip(), note or "", reply if approve else None)
    msg = f"{'✅ Validé' if approve else '⛔ Rejeté'} : {t['id']} par {t['reviewer']}."
    return msg, *file_validation()


def tableau_de_bord():
    k = kpis()
    md = (f"| Tickets | Résolus automatiquement | En attente de validation | Informations demandées | Montant engagé | Temps moyen |\n"
          f"|---|---|---|---|---|---|\n| **{k['tickets']}** | **{k['resolus_automatiquement']}** ({k['taux_resolution_auto']:.0%}) | "
          f"**{k['en_attente_validation']}** | **{k['demandes_information']}** | **{fmt_amount(k['montant_engage_mad'])} MAD** | "
          f"**{k['temps_moyen_ms']:.0f} ms** |")
    cats = pd.DataFrame({"catégorie": list(k["par_categorie"]), "tickets": list(k["par_categorie"].values())})
    stat = pd.DataFrame({"statut": list(k["par_statut"]), "tickets": list(k["par_statut"].values())})
    recents = pd.DataFrame(db.list_tickets(limit=15))
    if not recents.empty:
        recents = recents[["id", "created_at", "channel", "category", "action", "amount", "status", "mode"]]
        recents.columns = ["ticket", "reçu le", "canal", "catégorie", "action", "montant (MAD)", "statut", "mode"]
    ylim = lambda df: [0, max(1, int(df["tickets"].max() if not df.empty else 1)) + 1]
    return (md, gr.update(value=cats, y_lim=ylim(cats)), gr.update(value=stat, y_lim=ylim(stat)), recents)


def copilote(message, historique):
    res = copilot.ask(message)
    outils = "\n".join(f"- `{s['outil']}({s['arguments']})`" for s in res["steps"])
    reponse = res["answer"] + (f"\n\n<details><summary>Outils utilisés ({len(res['steps'])})</summary>\n\n{outils}\n</details>" if outils else "")
    return historique + [{"role": "user", "content": message}, {"role": "assistant", "content": reponse}], ""


def build_ui() -> gr.Blocks:
    db.init_db()
    idx = get_index()
    docs = sorted({c["doc"] for c in idx.chunks})
    mode = f"🟢 LLM actif : `{model_name()}`" if llm_available() else "🟡 Mode hors ligne (règles + modèles de réponse) — ajoutez GROQ_API_KEY pour activer le LLM"
    with gr.Blocks(title="ReclamIA — Réclamations clients") as ui:
        gr.Markdown(f"# 🛎️ ReclamIA — Agent intelligent de gestion des réclamations et litiges clients\n"
                    f"Entreprise de démonstration **NovaMarket** (fictive) · {mode}")
        if os.getenv("RECLAMIA_DEMO") == "1":
            gr.Markdown("> 🧪 **Démo publique** — toutes les données sont fictives et la base est réinitialisée à chaque redémarrage. "
                        "Les tickets saisis sont visibles par les autres visiteurs : **n'écrivez aucune donnée personnelle réelle.** "
                        "Code source : [github.com/mohammed-mrabet/reclamia](https://github.com/mohammed-mrabet/reclamia)")
        with gr.Tab("📨 Traiter une réclamation"):
            with gr.Row():
                with gr.Column(scale=3):
                    with gr.Row():
                        channel = gr.Dropdown(["email", "chat", "formulaire", "whatsapp"], value="email", label="Canal")
                        sender = gr.Dropdown(_customers(), value="salma.idrissi@example.com", allow_custom_value=True,
                                             label="E-mail du client")
                    message = gr.Textbox(lines=4, label="Réclamation", placeholder="Ex. : Ma commande CMD-1001 est arrivée avec 5 jours de retard…")
                    btn = gr.Button("Traiter la réclamation", variant="primary")
                    gr.Examples(_examples(), inputs=[channel, sender, message], label="Exemples (français, anglais, darija)")
                with gr.Column(scale=3):
                    carte = gr.Markdown()
                    reponse = gr.Textbox(lines=9, label="Réponse proposée au client", buttons=["copy"])
            with gr.Accordion("⚖️ Décision et politiques appliquées", open=True):
                decision = gr.Markdown()
            with gr.Accordion("🧭 Trace des agents (LangGraph)", open=True):
                trace = gr.Dataframe(wrap=True)
            with gr.Accordion("🧰 Appels d'outils", open=False):
                outils = gr.Dataframe(wrap=True)
            with gr.Accordion("🔒 Message transmis au LLM (données personnelles masquées)", open=False):
                masque = gr.Textbox(lines=3, show_label=False)
            btn.click(traiter, [channel, sender, message], [carte, reponse, decision, trace, outils, masque])
        with gr.Tab("🧑‍💼 Validation humaine"):
            gr.Markdown("Les décisions sensibles (montant > 2 000 MAD, suspicion de fraude, menace juridique, propos injurieux, "
                        "données personnelles, demande hors politique) **ne sont jamais appliquées sans un superviseur**.")
            file_df = gr.Dataframe(wrap=True, label="Tickets en attente")
            with gr.Row():
                tid = gr.Dropdown(label="Ticket", choices=[])
                rafraichir = gr.Button("🔄 Actualiser")
            with gr.Row():
                with gr.Column():
                    detail = gr.Markdown()
                with gr.Column():
                    reply_final = gr.Textbox(lines=8, label="Réponse envoyée au client si la proposition est validée (modifiable)")
                    reviewer = gr.Textbox(label="Superviseur", placeholder="Nom")
                    note = gr.Textbox(label="Note interne")
                    with gr.Row():
                        ok_btn = gr.Button("✅ Valider la proposition", variant="primary")
                        ko_btn = gr.Button("⛔ Rejeter", variant="stop")
                    resultat = gr.Markdown()
            rafraichir.click(file_validation, None, [file_df, tid])
            tid.change(detail_ticket, tid, [detail, reply_final])
            ok_btn.click(lambda *a: valider(*a, True), [tid, reviewer, note, reply_final], [resultat, file_df, tid])
            ko_btn.click(lambda *a: valider(*a, False), [tid, reviewer, note, reply_final], [resultat, file_df, tid])
        with gr.Tab("📊 Tableau de bord"):
            maj = gr.Button("🔄 Actualiser")
            kpi = gr.Markdown()
            with gr.Row():
                bar_cat = gr.BarPlot(x="catégorie", y="tickets", title="Tickets par catégorie", x_label_angle=-30)
                bar_stat = gr.BarPlot(x="statut", y="tickets", title="Tickets par statut")
            recents = gr.Dataframe(label="Derniers tickets", wrap=True)
            maj.click(tableau_de_bord, None, [kpi, bar_cat, bar_stat, recents])
        with gr.Tab("🤖 Copilote conseiller"):
            gr.Markdown("Agent **ReAct multi-outils** : le LLM choisit lui-même les outils (CRM, commandes, paiements, historique, "
                        "politiques, tickets en attente). Exemples : *« Quel est l'historique du client C006 ? »*, "
                        "*« La commande CMD-1008 a-t-elle été payée deux fois ? »*, *« Que dit la politique sur les colis perdus ? »*")
            chat = gr.Chatbot(height=380, label="Copilote")
            q = gr.Textbox(label="Question", placeholder="Posez une question au copilote…")
            q.submit(copilote, [q, chat], [chat, q])
        with gr.Tab("📚 Politiques et données"):
            doc = gr.Dropdown(docs, value=docs[0], label="Politique")
            contenu = gr.Markdown((settings.data_dir / "policies" / f"{docs[0]}.md").read_text(encoding="utf-8").split("---", 2)[2])
            doc.change(lambda d: (settings.data_dir / "policies" / f"{d}.md").read_text(encoding="utf-8").split("---", 2)[2], doc, contenu)
            with db.connection() as con:
                gr.Dataframe(pd.read_sql("SELECT * FROM customers", con), label="Clients (fictifs)")
                gr.Dataframe(pd.read_sql("""SELECT o.id, o.customer_id, p.name AS produit, o.total, o.status, o.ordered_at,
                                            o.promised_at, o.delivered_at FROM orders o JOIN products p ON p.sku=o.sku""", con),
                             label="Commandes")
        ui.load(tableau_de_bord, None, [kpi, bar_cat, bar_stat, recents])
        ui.load(file_validation, None, [file_df, tid])
    return ui


def main():
    build_ui().queue().launch(share=os.getenv("RECLAMIA_SHARE", "0") == "1", theme=gr.themes.Soft(),
                              server_name=os.getenv("RECLAMIA_HOST", "127.0.0.1"),
                              server_port=int(os.getenv("RECLAMIA_PORT", "7860")))


if __name__ == "__main__":
    main()
