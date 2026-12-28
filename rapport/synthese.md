# Synthèse du rapprochement au 2026-11-30

> Fichier produit par `python executer.py`. Données synthétiques : sociétés, IBAN et montants sont inventés.

## 1. Ce qui a été chargé

- Référentiel : **60 tiers**
- Factures émises : **400**
- Relevés bancaires : **3** fichiers camt.053, **303 écritures** (294 encaissements pour 1 143 113,61 EUR, 9 débits hors périmètre)

| Relevé | Identifiant | Du | Au | Écritures | Solde d'ouverture | Solde de clôture |
| --- | --- | --- | --- | ---: | ---: | ---: |
| camt053-2026-09.xml | FICT-STMT-202609 | 2026-09-01 | 2026-09-30 | 30 | 125 000,00 | 203 017,55 |
| camt053-2026-10.xml | FICT-STMT-202610 | 2026-10-01 | 2026-10-31 | 127 | 203 017,55 | 656 861,36 |
| camt053-2026-11.xml | FICT-STMT-202611 | 2026-11-01 | 2026-11-30 | 146 | 656 861,36 | 1 267 940,51 |

Journal du chargement :

- `camt053-2026-09.xml` : chargé, 30 écritures, soldes cohérents
- `camt053-2026-10.xml` : chargé, 127 écritures, soldes cohérents
- `camt053-2026-11.xml` : chargé, 146 écritures, soldes cohérents

## 2. Résultat sur les encaissements

| Famille | Écritures | Part | Montant (EUR) |
| --- | ---: | ---: | ---: |
| Rapprochement automatique | 248 | 84,4 % | 992 496,05 |
| Proposition | 12 | 4,1 % | 57 445,95 |
| Anomalie | 34 | 11,6 % | 93 171,61 |

Détail par règle ou par motif :

| Code | Règle ou motif | Écritures | Part | Montant (EUR) | Part du montant |
| --- | --- | ---: | ---: | ---: | ---: |
| RG-01 | Référence structurée et montant exacts | 190 | 64,6 % | 753 215,56 | 65,9 % |
| RG-02 | Numéro de facture lu dans le libellé et montant exact | 50 | 17,0 % | 175 361,16 | 15,3 % |
| RG-03 | Paiement groupé : somme des factures citées | 8 | 2,7 % | 63 919,33 | 5,6 % |
| RG-04 | Sans référence : IBAN du tiers et montant d'une seule facture ouverte | 12 | 4,1 % | 57 445,95 | 5,0 % |
| A01 | Paiement partiel | 9 | 3,1 % | 18 938,66 | 1,7 % |
| A02 | Trop-perçu | 4 | 1,4 % | 7 384,87 | 0,6 % |
| A03 | Doublon : facture déjà soldée | 5 | 1,7 % | 15 180,98 | 1,3 % |
| A04 | Référence inconnue ou invalide | 7 | 2,4 % | 19 360,61 | 1,7 % |
| A07 | Paiement non identifié | 5 | 1,7 % | 6 015,28 | 0,5 % |
| A07B | Tiers identifié, facture non identifiée | 3 | 1,0 % | 10 000,00 | 0,9 % |
| A08 | Paiement groupé : montant différent de la somme des factures | 1 | 0,3 % | 16 291,21 | 1,4 % |

Signalements, qui s'ajoutent au résultat (une écriture peut être rapprochée et signalée) :

| Code | Signalement | Écritures | Montant (EUR) |
| --- | --- | ---: | ---: |
| A05 | IBAN du payeur différent de celui du référentiel | 12 | 42 031,91 |
| A06 | Tiers au statut KYC expiré ou bloqué | 10 | 49 199,48 |

## 3. File de travail

Toute écriture qui demande une action humaine : anomalie, proposition à valider ou signalement. Le détail est dans `file-de-travail.csv`.

| Équipe | Écritures | Montant (EUR) |
| --- | ---: | ---: |
| Comptabilité clients | 56 | 184 514,96 |
| Conformité | 10 | 49 199,48 |

## 4. Bouclage

Chaque euro encaissé est soit lettré, soit proposé à un gestionnaire, soit retenu par la conformité, soit en attente (anomalie non résolue, trop-perçu, doublon). La somme doit retomber sur le total encaissé.

| Encaissé | Lettré automatiquement | Proposé (à valider) | Retenu par la conformité | En attente | Écart |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 143 113,61 | 976 493,52 | 57 445,95 | 41 761,94 | 67 412,20 | 0,00 |

## 5. État des factures

| État | Factures | Montant facturé (EUR) | Reste dû (EUR) |
| --- | ---: | ---: | ---: |
| soldée | 254 | 963 440,89 | 0,00 |
| ouverte | 140 | 512 830,85 | 512 830,85 |
| partiellement payée | 6 | 22 684,11 | 9 631,48 |

Balance âgée du reste dû (détail dans `factures-ouvertes.csv`) :

| Retard | Factures | Reste dû (EUR) | Dont couvert par une proposition (EUR) | Dont retenu par la conformité (EUR) |
| --- | ---: | ---: | ---: | ---: |
| non échue | 87 | 285 635,83 | 10 652,80 | 2 087,44 |
| 1 à 30 jours | 31 | 141 879,10 | 33 751,34 | 27 455,29 |
| 31 à 60 jours | 28 | 94 947,40 | 13 041,81 | 12 219,21 |

## 6. Qualité du référentiel tiers

| Code | Défaut | Tiers | Fiches concernées |
| --- | --- | ---: | --- |
| Q01 | IBAN invalide (clé de contrôle) | 2 | T0005, T0015 |
| Q02 | Doublon : même IBAN sur plusieurs tiers | 2 | T0031, T0060 |
| Q03 | Revue KYC dépassée, statut encore « valide » | 4 | T0025, T0028, T0029, T0032 |
| Q04 | BIC manquant | 2 | T0006, T0007 |

Le détail est dans `qualite-referentiel.csv`.
