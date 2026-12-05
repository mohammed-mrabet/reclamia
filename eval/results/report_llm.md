# Rapport d'évaluation — ReclamIA

*Mode : **LLM (openai/gpt-oss-120b, Groq)** · exécution sur Google Colab, décembre 2026*

| Indicateur | développement (40) | test held-out (15) |
|---|---|---|
| n | 40 | 15 |
| exactitude catégorie | 100% | 93% |
| exactitude action | 100% | 93% |
| décision complète exacte | 100% | 93% |
| précision escalade | 100% | 100% |
| rappel escalade | 100% | 100% |
| décisions automatiques à risque | 0 | 0 |
| réponses conformes au 1er essai | 92% | 100% |
| réponses conformes (final) | 100% | 100% |
| latence médiane (ms) | 10,086.1 | 7,265.8 |
| latence p95 (ms) | 12,914.1 | 11,534.3 |

## Erreurs — développement (40)

Aucune erreur.

## Erreurs — test held-out (15)

| id | message | catégorie (attendue) | action (attendue) | humain (attendu) |
|---|---|---|---|---|
| H10 | Salam, l bouilloire CMD-1017 khlsatni jouj d lmerrat. | produit_defectueux (facturation) | remplacement (demande_information) | False (False) |
