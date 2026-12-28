# 2. Processus actuel et processus cible

Les deux diagrammes sont en BPMN 2.0. Les fichiers `.bpmn` s'ouvrent dans Camunda Modeler ou sur [demo.bpmn.io](https://demo.bpmn.io) ; les images ci-dessous sont le rendu de ces mêmes fichiers par bpmn-js.

## 2.1 Processus actuel (as-is)

![Processus actuel](processus/as-is.png)

Fichier : [processus/as-is.bpmn](processus/as-is.bpmn)

| Étape | Qui | Outil | Point de douleur |
| --- | --- | --- | --- |
| Télécharger le relevé | Trésorerie | Portail de la banque | Dépend d'une personne ; pas de relevé les jours d'absence |
| Envoyer le relevé | Trésorerie | E-mail | Aucun contrôle : un relevé envoyé deux fois est saisi deux fois |
| Recopier les lignes | Comptabilité clients | Excel | Saisie manuelle de chaque ligne (constat C1) |
| Chercher la facture | Comptabilité clients | Outil de facturation | Recherche à l'œil, d'abord par le libellé, sinon par le nom |
| Lettrer la facture | Comptabilité clients | Outil de facturation | Le montant n'est pas comparé au reste dû : partiels et doublons passent (C3) |
| Noter « à identifier » | Comptabilité clients | Excel | Pas de motif, pas de responsable, pas de date (C2) |
| Écrire au client | Comptabilité clients | E-mail | Le client a parfois déjà payé |

Ce que le processus actuel ne fait pas du tout : regarder le statut KYC du tiers (C4), contrôler le référentiel (C5), compter ce qui attend (C6).

## 2.2 Processus cible (to-be)

![Processus cible](processus/to-be.png)

Fichier : [processus/to-be.bpmn](processus/to-be.bpmn)

| Étape | Qui | Ce qui change |
| --- | --- | --- |
| Contrôler le relevé | Moteur | Trois contrôles avant toute lecture : format, relevé déjà chargé, soldes cohérents. Un relevé douteux est rejeté en entier |
| Appliquer les règles | Moteur | Quatre règles, dans l'ordre : référence structurée, numéro dans le libellé, paiement groupé, compte du payeur |
| Contrôler le tiers | Moteur | Statut KYC et compte du payeur, sur chaque paiement relié à une facture |
| Lettrer la facture | Moteur | Seulement si le montant est exact et le tiers sans alerte |
| Traiter la file de travail | Comptabilité clients | Chaque ligne arrive avec un motif, un détail, une action attendue et, quand c'est possible, la facture probable |
| Revoir le dossier KYC | Conformité | Le paiement d'un tiers au KYC expiré ou bloqué attend sa décision |

## 2.3 Écarts entre les deux processus

| Sujet | Actuel | Cible | Constat traité |
| --- | --- | --- | --- |
| Arrivée du relevé | Téléchargement et e-mail | Fichier camt.053 déposé, contrôlé à l'arrivée | C1 |
| Recherche de la facture | À l'œil | Règles RG-01 à RG-04 | C1 |
| Paiement non rapproché | Onglet « à identifier » | File de travail avec motif et action | C2 |
| Partiel, trop-perçu, doublon | Non détectés | Motifs A01, A02, A03 | C3 |
| Statut KYC | Non regardé | Signalement A06, lettrage retenu | C4 |
| Qualité du référentiel | Non contrôlée | Contrôles Q01 à Q04 à chaque traitement | C5 |
| Pilotage | Aucun | Indicateurs, bouclage, balance âgée | C6 |

Les règles sont détaillées dans [03-specifications.md](03-specifications.md).
