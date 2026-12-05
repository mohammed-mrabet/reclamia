# Feuille de route

## v0.1 — Prototype complet (fait)
- [x] Graphe LangGraph à 7 nœuds avec boucle critique → réécriture
- [x] Tri par LLM (sortie structurée) avec repli par règles
- [x] Outils CRM, RAG des politiques avec citations
- [x] Moteur de règles traçable et validation humaine
- [x] Masquage des données personnelles
- [x] API REST, interface web (5 onglets), copilote ReAct
- [x] 66 tests, CI, Docker, évaluation (développement + held-out)

## v0.2 — Mesurer et améliorer la compréhension
- [x] Évaluation complète en mode LLM (Groq) et comparaison avec les règles : held-out 20 % → 93 %, 0 décision à risque
- [ ] Darija : glossaire et exemples dans le prompt de tri (seule erreur du LLM : H10, double paiement en darija)
- [ ] Réduire la latence (~7-10 s) : tri et rédaction avec un modèle plus petit, appels en parallèle
- [ ] Agrandir le jeu de test held-out (≥ 100 réclamations, dont 30 % en darija)
- [ ] Juge LLM pour noter la qualité des réponses (empathie, clarté, exactitude)
- [ ] Analyse des erreurs et amélioration du prompt de tri

## v0.3 — Passage à l'échelle
- [ ] Recherche sémantique (embeddings multilingues) en complément du TF-IDF
- [ ] Pièces jointes : photo d'un colis endommagé (modèle vision)
- [ ] Observabilité : LangSmith ou Langfuse (coût, latence, erreurs par agent)
- [ ] Authentification et rôles (conseiller, superviseur), journal d'audit

## v0.4 — Intégration
- [ ] Connecteurs : boîte e-mail (IMAP), WhatsApp Business, webhook CRM
- [ ] Démo en ligne : Render (Docker, déploiement automatique)
- [ ] Déploiement de l'API (conteneur séparé)
- [ ] Apprentissage à partir des corrections des superviseurs
