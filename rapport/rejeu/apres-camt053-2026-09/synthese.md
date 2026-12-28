# Synthèse du rapprochement au 2026-09-30

> Fichier produit par `python executer.py`. Données synthétiques : sociétés, IBAN et montants sont inventés.

## 1. Ce qui a été chargé

- Référentiel : **60 tiers**
- Factures émises : **155**
- Relevés bancaires : **1** fichiers camt.053, **30 écritures** (27 encaissements pour 78 075,25 EUR, 3 débits hors périmètre)

| Relevé | Identifiant | Du | Au | Écritures | Solde d'ouverture | Solde de clôture |
| --- | --- | --- | --- | ---: | ---: | ---: |
| camt053-2026-09.xml | FICT-STMT-202609 | 2026-09-01 | 2026-09-30 | 30 | 125 000,00 | 203 017,55 |

Journal du chargement :

- `camt053-2026-09.xml` : chargé, 30 écritures, soldes cohérents

## 2. Résultat sur les encaissements

| Famille | Écritures | Part | Montant (EUR) |
| --- | ---: | ---: | ---: |
| Rapprochement automatique | 23 | 85,2 % | 71 418,52 |
| Anomalie | 4 | 14,8 % | 6 656,73 |

Détail par règle ou par motif :

| Code | Règle ou motif | Écritures | Part | Montant (EUR) | Part du montant |
| --- | --- | ---: | ---: | ---: | ---: |
| RG-01 | Référence structurée et montant exacts | 19 | 70,4 % | 46 894,47 | 60,1 % |
| RG-02 | Numéro de facture lu dans le libellé et montant exact | 4 | 14,8 % | 24 524,05 | 31,4 % |
| A01 | Paiement partiel | 1 | 3,7 % | 116,34 | 0,1 % |
| A07 | Paiement non identifié | 2 | 7,4 % | 4 040,39 | 5,2 % |
| A07B | Tiers identifié, facture non identifiée | 1 | 3,7 % | 2 500,00 | 3,2 % |

Signalements, qui s'ajoutent au résultat (une écriture peut être rapprochée et signalée) :

| Code | Signalement | Écritures | Montant (EUR) |
| --- | --- | ---: | ---: |
| A05 | IBAN du payeur différent de celui du référentiel | 3 | 4 082,68 |
| A06 | Tiers au statut KYC expiré ou bloqué | 2 | 8 700,31 |

## 3. File de travail

Toute écriture qui demande une action humaine : anomalie, proposition à valider ou signalement. Le détail est dans `file-de-travail.csv`.

| Équipe | Écritures | Montant (EUR) |
| --- | ---: | ---: |
| Comptabilité clients | 7 | 10 739,41 |
| Conformité | 2 | 8 700,31 |

## 4. Bouclage

Chaque euro encaissé est soit lettré, soit proposé à un gestionnaire, soit retenu par la conformité, soit en attente (anomalie non résolue, trop-perçu, doublon). La somme doit retomber sur le total encaissé.

| Encaissé | Lettré automatiquement | Proposé (à valider) | Retenu par la conformité | En attente | Écart |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 78 075,25 | 62 834,55 | 0,00 | 8 700,31 | 6 540,39 | 0,00 |

## 5. État des factures

| État | Factures | Montant facturé (EUR) | Reste dû (EUR) |
| --- | ---: | ---: | ---: |
| ouverte | 133 | 510 080,15 | 510 080,15 |
| soldée | 21 | 62 718,21 | 0,00 |
| partiellement payée | 1 | 252,89 | 136,55 |

Balance âgée du reste dû (détail dans `factures-ouvertes.csv`) :

| Retard | Factures | Reste dû (EUR) | Dont couvert par une proposition (EUR) | Dont retenu par la conformité (EUR) |
| --- | ---: | ---: | ---: | ---: |
| non échue | 134 | 510 216,70 | 0,00 | 8 700,31 |

## 6. Qualité du référentiel tiers

| Code | Défaut | Tiers | Fiches concernées |
| --- | --- | ---: | --- |
| Q01 | IBAN invalide (clé de contrôle) | 2 | T0005, T0015 |
| Q02 | Doublon : même IBAN sur plusieurs tiers | 2 | T0031, T0060 |
| Q03 | Revue KYC dépassée, statut encore « valide » | 2 | T0028, T0032 |
| Q04 | BIC manquant | 2 | T0006, T0007 |

Le détail est dans `qualite-referentiel.csv`.
