# Rapport d'évaluation — ReclamIA

*Mode : **hors ligne (règles)** · 2026-12-01 15:30*

| Indicateur | développement (40) | test held-out (15) |
|---|---|---|
| n | 40 | 15 |
| exactitude catégorie | 100% | 20% |
| exactitude action | 100% | 27% |
| décision complète exacte | 100% | 27% |
| précision escalade | 100% | 43% |
| rappel escalade | 100% | 100% |
| décisions automatiques à risque | 0 | 0 |
| réponses conformes au 1er essai | 100% | 100% |
| réponses conformes (final) | 100% | 100% |
| latence médiane (ms) | 4.9 | 3.3 |
| latence p95 (ms) | 6.9 | 4.8 |

## Erreurs — développement (40)

Aucune erreur.

## Erreurs — test held-out (15)

| id | message | catégorie (attendue) | action (attendue) | humain (attendu) |
|---|---|---|---|---|
| H01 | Bonjour, j'attends ma commande CMD-1001 depuis une semaine de plus que | autre (retard_livraison) | escalade_humaine (bon_achat) | True (False) |
| H02 | Mon téléphone CMD-1003 chauffe énormément et s'éteint tout seul. | autre (produit_defectueux) | escalade_humaine (remplacement) | True (False) |
| H03 | J'aimerais renvoyer le PC portable CMD-1004, finalement je n'en ai pas | autre (retour_produit) | escalade_humaine (retour_accepte) | True (True) |
| H05 | Le blender CMD-1007 m'a été livré avec le couvercle brisé, l'emballage | autre (colis_endommage) | escalade_humaine (remplacement) | True (False) |
| H06 | Le livreur affirme avoir égaré ma télévision CMD-1010. Que comptez-vou | autre (colis_perdu) | escalade_humaine (remboursement_total) | True (True) |
| H07 | Hi, the shoes from order CMD-1023 still haven't shown up. | autre (retard_livraison) | escalade_humaine (bon_achat) | True (False) |
| H08 | Est-il possible de renvoyer le parfum CMD-1009 ? Je ne l'ai pas ouvert | autre (retour_produit) | escalade_humaine (refus_motive) | True (False) |
| H10 | Salam, l bouilloire CMD-1017 khlsatni jouj d lmerrat. | autre (facturation) | escalade_humaine (demande_information) | True (False) |
| H12 | J'exige la suppression de mon compte et de toutes les informations me  | autre (donnees_personnelles) | escalade_humaine (escalade_humaine) | True (True) |
| H13 | La montre CMD-1006 ne se connecte plus à mon téléphone, je veux être r | retour_produit (produit_defectueux) | retour_accepte (remplacement) | True (False) |
| H14 | Les baskets CMD-1020 ont un défaut de fabrication. | autre (produit_defectueux) | escalade_humaine (demande_information) | True (False) |
| H15 | Si la veste CMD-1016 n'est pas remplacée, je saisis la justice. | autre (produit_defectueux) | escalade_humaine (remplacement) | True (True) |
