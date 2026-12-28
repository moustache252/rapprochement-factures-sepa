# Synthèse du rapprochement au 2026-10-31

> Fichier produit par `python executer.py`. Données synthétiques : sociétés, IBAN et montants sont inventés.

## 1. Ce qui a été chargé

- Référentiel : **60 tiers**
- Factures émises : **290**
- Relevés bancaires : **2** fichiers camt.053, **157 écritures** (151 encaissements pour 531 976,76 EUR, 6 débits hors périmètre)

| Relevé | Identifiant | Du | Au | Écritures | Solde d'ouverture | Solde de clôture |
| --- | --- | --- | --- | ---: | ---: | ---: |
| camt053-2026-09.xml | FICT-STMT-202609 | 2026-09-01 | 2026-09-30 | 30 | 125 000,00 | 203 017,55 |
| camt053-2026-10.xml | FICT-STMT-202610 | 2026-10-01 | 2026-10-31 | 127 | 203 017,55 | 656 861,36 |

Journal du chargement :

- `camt053-2026-09.xml` : chargé, 30 écritures, soldes cohérents
- `camt053-2026-10.xml` : chargé, 127 écritures, soldes cohérents

## 2. Résultat sur les encaissements

| Famille | Écritures | Part | Montant (EUR) |
| --- | ---: | ---: | ---: |
| Rapprochement automatique | 124 | 82,1 % | 448 782,34 |
| Proposition | 6 | 4,0 % | 39 336,82 |
| Anomalie | 21 | 13,9 % | 43 857,60 |

Détail par règle ou par motif :

| Code | Règle ou motif | Écritures | Part | Montant (EUR) | Part du montant |
| --- | --- | ---: | ---: | ---: | ---: |
| RG-01 | Référence structurée et montant exacts | 96 | 63,6 % | 344 341,89 | 64,7 % |
| RG-02 | Numéro de facture lu dans le libellé et montant exact | 27 | 17,9 % | 99 230,56 | 18,7 % |
| RG-03 | Paiement groupé : somme des factures citées | 1 | 0,7 % | 5 209,89 | 1,0 % |
| RG-04 | Sans référence : IBAN du tiers et montant d'une seule facture ouverte | 6 | 4,0 % | 39 336,82 | 7,4 % |
| A01 | Paiement partiel | 8 | 5,3 % | 17 734,44 | 3,3 % |
| A02 | Trop-perçu | 1 | 0,7 % | 570,96 | 0,1 % |
| A03 | Doublon : facture déjà soldée | 3 | 2,0 % | 4 833,73 | 0,9 % |
| A04 | Référence inconnue ou invalide | 2 | 1,3 % | 7 203,19 | 1,4 % |
| A07 | Paiement non identifié | 5 | 3,3 % | 6 015,28 | 1,1 % |
| A07B | Tiers identifié, facture non identifiée | 2 | 1,3 % | 7 500,00 | 1,4 % |

Signalements, qui s'ajoutent au résultat (une écriture peut être rapprochée et signalée) :

| Code | Signalement | Écritures | Montant (EUR) |
| --- | --- | ---: | ---: |
| A05 | IBAN du payeur différent de celui du référentiel | 7 | 19 689,60 |
| A06 | Tiers au statut KYC expiré ou bloqué | 4 | 12 219,21 |

## 3. File de travail

Toute écriture qui demande une action humaine : anomalie, proposition à valider ou signalement. Le détail est dans `file-de-travail.csv`.

| Équipe | Écritures | Montant (EUR) |
| --- | ---: | ---: |
| Comptabilité clients | 33 | 102 187,05 |
| Conformité | 4 | 12 219,21 |

## 4. Bouclage

Chaque euro encaissé est soit lettré, soit proposé à un gestionnaire, soit retenu par la conformité, soit en attente (anomalie non résolue, trop-perçu, doublon). La somme doit retomber sur le total encaissé.

| Encaissé | Lettré automatiquement | Proposé (à valider) | Retenu par la conformité | En attente | Écart |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 531 976,76 | 454 724,55 | 39 336,82 | 12 219,21 | 25 696,18 | 0,00 |

## 5. État des factures

| État | Factures | Montant facturé (EUR) | Reste dû (EUR) |
| --- | ---: | ---: | ---: |
| ouverte | 162 | 648 464,72 | 648 464,72 |
| soldée | 122 | 441 746,05 | 0,00 |
| partiellement payée | 6 | 22 206,82 | 9 228,32 |

Balance âgée du reste dû (détail dans `factures-ouvertes.csv`) :

| Retard | Factures | Reste dû (EUR) | Dont couvert par une proposition (EUR) | Dont retenu par la conformité (EUR) |
| --- | ---: | ---: | ---: | ---: |
| non échue | 119 | 453 496,14 | 26 295,01 | 0,00 |
| 1 à 30 jours | 49 | 204 196,90 | 13 041,81 | 12 219,21 |

## 6. Qualité du référentiel tiers

| Code | Défaut | Tiers | Fiches concernées |
| --- | --- | ---: | --- |
| Q01 | IBAN invalide (clé de contrôle) | 2 | T0005, T0015 |
| Q02 | Doublon : même IBAN sur plusieurs tiers | 2 | T0031, T0060 |
| Q03 | Revue KYC dépassée, statut encore « valide » | 4 | T0025, T0028, T0029, T0032 |
| Q04 | BIC manquant | 2 | T0006, T0007 |

Le détail est dans `qualite-referentiel.csv`.
