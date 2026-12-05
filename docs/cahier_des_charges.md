# Cahier des charges — ReclamIA

**Projet** : Agent intelligent de gestion des réclamations et litiges clients (sujet n°12)
**Module** : Automatisation et IA Agentique — Master M2I : Automation & Agentic AI
**Binôme** : MRABET Mohammed, BOUBECHRI Rida

## 1. Contexte
NovaMarket (entreprise fictive) est un site e-commerce marocain. Son service client reçoit des réclamations par e-mail, chat, formulaire et WhatsApp, en français, en anglais et en darija. Le traitement manuel est lent (délais de réponse), hétérogène (deux conseillers ne décident pas de la même façon) et coûteux.

## 2. Objectif
Concevoir un **système multi-agents** qui :
1. analyse une réclamation reçue par n'importe quel canal ;
2. identifie sa nature, son urgence et la commande concernée ;
3. consulte les historiques (client, commande, paiements, réclamations) ;
4. propose une solution **conforme aux règles de l'entreprise** ;
5. rédige la réponse au client ;
6. fait valider par un humain les décisions sensibles.

## 3. Exigences fonctionnelles
| ID | Exigence | Réalisation |
|---|---|---|
| F1 | Multicanal : e-mail, chat, formulaire, WhatsApp | champ `channel` (API, interface) |
| F2 | Multilingue : français, anglais, darija | détection de langue, réponse dans la langue du client |
| F3 | Classification en 8 catégories + urgence + sentiment | agent de tri (LLM / règles) |
| F4 | Consultation du CRM et des historiques | 7 outils métier |
| F5 | Décision conforme aux politiques, avec justification | moteur de règles + citations `DOC#section` |
| F6 | Réponse rédigée automatiquement | agent rédacteur |
| F7 | Contrôle qualité avant envoi | agent critique + réécriture |
| F8 | Validation humaine des cas sensibles | file de validation (interface, API) |
| F9 | Suivi de l'activité | tableau de bord (KPI) |
| F10 | Assistance aux conseillers | copilote ReAct multi-outils |

## 4. Exigences non fonctionnelles
- **Sûreté** : aucune compensation annoncée avant validation lorsqu'elle est requise ; montants vérifiés.
- **Confidentialité** (loi 09-08) : données personnelles masquées avant envoi au LLM ; aucune information sur la commande d'un autre client.
- **Traçabilité** : chaque étape (agent, mode, durée, outils, politiques) est journalisée dans le ticket.
- **Robustesse** : repli automatique sur les règles si le LLM échoue ; fonctionnement complet hors ligne.
- **Qualité logicielle** : tests automatisés, CI, Docker, évaluation reproductible.

## 5. Règles métier (résumé)
Voir `data/policies/`. Seuils paramétrables dans `src/reclamia/config.py`.

| Situation | Décision |
|---|---|
| Retard > 3 jours | bon d'achat 10 % (20 à 150 MAD) |
| Transit > 10 jours après la date promise, ou colis perdu | remboursement intégral |
| Colis endommagé signalé sous 48 h | remplacement |
| Produit défectueux ≤ 24 mois | remplacement (choix du remboursement ≤ 7 jours) |
| Retour ≤ 14 jours (hors beauté) | retour accepté, remboursement à réception |
| Double prélèvement confirmé | remboursement du doublon |
| Montant > 2 000 MAD, ≥ 3 remboursements / 90 j, menace juridique, insultes, données personnelles, hors politique | **validation humaine** |

## 6. Livrables
Dépôt GitHub (code, tests, CI, Docker, documentation), notebook de démonstration, rapport d'évaluation, démonstration de l'interface.
