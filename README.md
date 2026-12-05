# 🛎️ ReclamIA — Agent intelligent de gestion des réclamations et litiges clients

![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-1C3C3C) ![Groq](https://img.shields.io/badge/LLM-Groq-orange) ![Tests](https://img.shields.io/badge/tests-66%20passed-brightgreen) ![License](https://img.shields.io/badge/license-MIT-green)

> **EN** — Multi-agent system (LangGraph) that triages customer complaints from any channel (French, English, Moroccan Darija), gathers facts with tools (CRM, orders, payments, policy RAG), applies **auditable business rules**, drafts a policy-compliant reply checked by a **critic agent**, and routes sensitive decisions to a **human supervisor**. Runs fully offline (rules) or with an LLM (Groq).

### 👉 [Voir la démo en ligne](https://mohammed-mrabet.github.io/reclamia/) — s'ouvre instantanément, aucun compte requis
55 réclamations traitées par le vrai pipeline : trace des agents, décision, politiques citées, réponse au client.
Pour tester vos propres messages : [![Ouvrir dans Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mohammed-mrabet/reclamia/blob/main/notebooks/ReclamIA_demo.ipynb)

![Démonstration : une réclamation traitée, escaladée puis validée par un superviseur](assets/demo.gif)

Projet du module **Automatisation et IA Agentique** — Master M2I : Automation & Agentic AI (sujet n°12).
Réalisé par **MRABET Mohammed** et **BOUBECHRI Rida**.

---

## Le problème
Un service client e-commerce reçoit des centaines de réclamations par jour, par e-mail, chat, formulaire ou WhatsApp, en français, en anglais ou en darija. Les traiter demande de **comprendre** la demande, **vérifier** les faits (commande, paiements, historique), **appliquer** les politiques de l'entreprise et **répondre** vite, sans promettre ce que l'entreprise n'a pas décidé.

## La solution : un système multi-agents… qui ne laisse pas le LLM décider seul
![Architecture](assets/architecture.png)

| Étape | Agent | Rôle | Technique |
|---|---|---|---|
| 1 | Réception | masque e-mails, téléphones, cartes, RIB, CIN **avant** tout envoi au LLM | regex (loi 09-08 : minimisation) |
| 2 | Tri | catégorie, urgence, sentiment, langue, n° de commande, menace juridique, insultes | LLM + **sortie structurée Pydantic** (repli : règles) |
| 3 | Contexte | client, commande (citée ou **déduite**), contrôle d'appartenance, paiements, historique, politiques | **outils** + **RAG** (TF-IDF par section citable) |
| 4 | Décision | applique les politiques ; chaque décision **cite les sections** utilisées | **moteur de règles déterministe** |
| 5 | Rédaction | réponse personnalisée dans la langue du client | LLM **contraint** par la décision |
| 6 | Critique | montants autorisés, aucune promesse avant validation, n° de commande, données perso, langue | contrôles déterministes, **boucle de réécriture** (max 2) |
| 7 | Clôture | ticket, statut, trace complète | SQLite |
| — | **Validation humaine** | montant > 2 000 MAD, fraude, menace juridique, insultes, données personnelles, hors politique | **Human-in-the-Loop** |
| — | **Copilote conseiller** | répond aux questions des conseillers (« historique du client C006 ? ») | agent **ReAct multi-outils** (function calling) |

**Principe de conception : le LLM comprend et rédige, les règles décident.** Une décision qui engage de l'argent doit être explicable, reproductible et testable. Le LLM n'a jamais le dernier mot sur un remboursement.

## Démonstration
| Traitement d'une réclamation | Validation humaine | Tableau de bord |
|---|---|---|
| ![](assets/ui_traitement.png) | ![](assets/ui_validation.png) | ![](assets/ui_dashboard.png) |

## Démarrage rapide
```bash
git clone https://github.com/mohammed-mrabet/reclamia.git && cd reclamia
pip install -e ".[dev]"
cp .env.example .env            # facultatif : ajoutez votre clé Groq gratuite (https://console.groq.com/keys)

python -m reclamia.ui           # interface web → http://127.0.0.1:7860
uvicorn reclamia.api:app        # API REST     → http://127.0.0.1:8000/docs
python -m reclamia "Ma commande CMD-1001 est arrivée avec 5 jours de retard" --sender salma.idrissi@example.com
make test                       # 66 tests
make eval                       # rapport d'évaluation → eval/results/
```
Sans clé, tout fonctionne en **mode hors ligne** (tri par règles, réponses à partir de modèles validés) : pratique pour les tests, la CI et les démonstrations. Avec Docker : `make docker`.

## Déploiement
- **Démo web** ([GitHub Pages](https://mohammed-mrabet.github.io/reclamia/)) : à chaque push, le workflow [`pages.yml`](.github/workflows/pages.yml) fait passer les réclamations annotées par le pipeline réel et publie les résultats dans une page statique ([`scripts/build_demo_site.py`](scripts/build_demo_site.py)). Mode LLM si le secret `GROQ_API_KEY` est défini dans le dépôt.
- **Interface complète** : le [notebook](notebooks/ReclamIA_demo.ipynb) clone le dépôt dans Google Colab et lance l'interface Gradio avec un lien public temporaire.
- **Conteneur** : le [`Dockerfile`](Dockerfile) lance l'interface (`docker build -t reclamia . && docker run -p 7860:7860 reclamia`) ; [`render.yaml`](render.yaml) permet un déploiement sur Render.

## Évaluation
55 réclamations annotées (catégorie, action attendue, validation humaine attendue) : un jeu de **développement** (40) et un jeu de **test held-out** (15 reformulations jamais vues pendant la conception des règles).

| Indicateur | Règles — dév. (40) | Règles — held-out (15) | **LLM — dév. (40)** | **LLM — held-out (15)** |
|---|---|---|---|---|
| Exactitude de la catégorie | 100 % | 20 % | 100 % | **93 %** |
| Décision complète exacte (action + validation) | 100 % | 27 % | 100 % | **93 %** |
| Précision de l'escalade humaine | 100 % | 43 % | 100 % | **100 %** |
| Rappel de l'escalade humaine | 100 % | 100 % | 100 % | 100 % |
| **Décisions automatiques à risque** | **0** | **0** | **0** | **0** |
| Réponses conformes au 1er essai | 100 % | 100 % | 92 % | 100 % |
| Réponses conformes après contrôle qualité | 100 % | 100 % | 100 % | 100 % |
| Latence médiane | ~6 ms | ~6 ms | ~10 s | ~7 s |

*LLM : `openai/gpt-oss-120b` via Groq. Rapports : [règles](eval/results/report_offline.md) · [LLM](eval/results/report_llm.md).*

**Ce que montrent ces chiffres.**
- **Les règles ne généralisent pas** : 100 % sur les exemples qui ont servi à les écrire, 20 % sur des reformulations nouvelles. Elles restent sûres (tout ce qui n'est pas compris part en validation humaine), mais au prix d'humains mobilisés pour des cas simples (précision de l'escalade : 43 %).
- **Le LLM apporte la compréhension** : 93 % sur le jeu held-out (+73 points), et l'escalade redevient précise (100 %) : les superviseurs ne reçoivent plus que les cas qui le méritent.
- **La sûreté ne dépend pas du LLM** : 0 décision automatique à risque dans les deux modes, car ce sont les règles qui décident.
- **Le critique est utile** : 8 % des réponses rédigées par le LLM sur le jeu de développement ont été bloquées au premier essai (montant ou promesse non autorisés) puis corrigées automatiquement ; 100 % des réponses envoyées sont conformes.
- **Seule erreur du LLM** (H10, darija) : « l bouilloire CMD-1017 khlsatni jouj d lmerrat » (*on m'a fait payer la bouilloire deux fois*) est classée « produit défectueux » au lieu de « facturation ». La darija reste le point faible (voir la feuille de route).
- **Coût** : environ 7 à 10 s par réclamation en mode LLM (offre gratuite Groq, avec limiteur de débit), contre quelques millisecondes en mode règles.

## Ce que montre ce projet
- **Orchestration multi-agents** avec LangGraph : état typé, routage conditionnel, boucle critique → réécriture.
- **Sorties structurées** et validées (Pydantic), avec repli sûr si le LLM échoue (quota, format).
- **Outils et RAG** avec citations de sources (`POL-LIVRAISON#retard`), contrôle d'accès aux données (une commande n'est jamais décrite à un autre client).
- **IA responsable** : masquage des données personnelles, validation humaine, traçabilité de chaque étape, aucune promesse avant validation.
- **Ingénierie logicielle** : package Python, API REST, interface web, 66 tests, CI GitHub Actions, Docker, évaluation chiffrée et reproductible.

## Structure
```
src/reclamia/
  graph.py            orchestration LangGraph (7 nœuds + boucle critique)
  agents/             triage · context · writer · critic · copilot
  policy_engine.py    règles métier (décisions traçables)
  tools.py · db.py    outils CRM (SQLite)          retrieval.py   RAG des politiques
  privacy.py          masquage des données personnelles
  api.py · ui.py      API FastAPI · interface Gradio
data/                 politiques, données fictives, jeux d'évaluation
eval/                 script et rapports d'évaluation
tests/                66 tests (règles, pipeline, API, confidentialité)
notebooks/            notebook de démonstration (Colab)
docs/                 cahier des charges, architecture, feuille de route
```

## Limites et suite
Voir la [feuille de route](docs/roadmap.md) : évaluation complète en mode LLM, recherche sémantique (embeddings), meilleure prise en charge de la darija, observabilité (LangSmith / Langfuse), authentification des superviseurs, connecteurs e-mail / WhatsApp.

> ⚠️ NovaMarket, ses clients, commandes et politiques sont **entièrement fictifs** et créés pour ce projet académique.
