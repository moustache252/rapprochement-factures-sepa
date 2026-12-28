# 3. Spécifications fonctionnelles

## 3.1 Vue d'ensemble

```mermaid
sequenceDiagram
    participant B as Banque
    participant M as Moteur de rapprochement
    participant R as Référentiel tiers (API REST)
    participant F as Outil de facturation
    participant C as Comptabilité clients
    participant K as Conformité

    R->>M: GET /tiers (JSON)
    F->>M: Factures émises (CSV)
    B->>M: Relevé camt.053 (XML)
    M->>M: Contrôle du relevé
    M->>M: Règles RG-01 à RG-04
    M->>M: Contrôle du tiers (KYC, compte du payeur)
    M-->>F: Lettrages automatiques
    M-->>C: File de travail (anomalies, propositions, signalement A05)
    M-->>K: File de travail (signalement A06)
    M-->>R: Défauts du référentiel (Q01 à Q04)
    M-->>C: Tableau de bord des écarts (page HTML)
```

Les flèches pleines sont les entrées du moteur. Les flèches en pointillés sont ses sorties : dans cette version, ce sont des fichiers ([rapport/](../rapport/)), pas des écritures dans les outils.

## 3.2 Interfaces d'entrée

| Source | Format | Fichier ou adresse | Champs utilisés |
| --- | --- | --- | --- |
| Référentiel tiers | JSON, API REST | `GET /tiers` ([contrat OpenAPI](../api/referentiel-tiers.openapi.yaml)) | identifiant, raison sociale, pays, IBAN, BIC, statut KYC, niveau de risque, dates de revue |
| Factures émises | CSV, séparateur `;` | [donnees/factures.csv](../donnees/factures.csv) | numéro, tiers, dates d'émission et d'échéance, montant, devise, référence RF |
| Relevé bancaire | XML ISO 20022, camt.053.001.02 | [donnees/releves/](../donnees/releves/) | voir ci-dessous |

Lecture du relevé camt.053, balise par balise :

| Donnée | Chemin dans le message | Colonne en base |
| --- | --- | --- |
| Identifiant du relevé | `GrpHdr/MsgId` | `releve.msg_id` |
| Période du relevé | `Stmt/FrToDt`, facultatif ; à défaut, la première et la dernière date comptable | `releve.date_debut`, `date_fin` |
| Soldes d'ouverture et de clôture | `Stmt/Bal` avec `Tp/CdOrPrtry/Cd` = `OPBD` ou `CLBD` | `releve.solde_ouverture_cents`, `solde_cloture_cents` |
| Référence de l'écriture donnée par la banque | `Ntry/AcctSvcrRef` | `paiement.paiement_id` |
| Montant et devise | `Ntry/Amt` et son attribut `Ccy` | `paiement.montant_cents`, `devise` |
| Sens | `Ntry/CdtDbtInd` (`CRDT` ou `DBIT`) | `paiement.sens` |
| Date comptable | `Ntry/BookgDt/Dt` | `paiement.date_comptable` |
| Nom et compte du payeur | `TxDtls/RltdPties/Dbtr/Nm`, `DbtrAcct/Id/IBAN` | `paiement.payeur_nom`, `payeur_iban` |
| Référence structurée | `TxDtls/RmtInf/Strd/CdtrRefInf/Ref` | `paiement.reference_structuree` |
| Libellé libre | `TxDtls/RmtInf/Ustrd` | `paiement.libelle` |

## 3.3 Modèle de données

```mermaid
erDiagram
    TIERS ||--o{ FACTURE : "est facturé"
    RELEVE ||--|{ PAIEMENT : contient
    PAIEMENT ||--o{ PAIEMENT_REFERENCE : "porte"
    PAIEMENT ||--|| RESULTAT : "reçoit"
    PAIEMENT ||--o{ RAPPROCHEMENT : "est affecté par"
    FACTURE ||--o{ RAPPROCHEMENT : "est réglée par"
    PAIEMENT ||--o{ SIGNALEMENT : "peut être signalé"
    TIERS ||--o{ QUALITE_REFERENTIEL : "peut présenter"
    MOTIF ||--o{ RESULTAT : qualifie
    PAIEMENT ||--o| RATTACHEMENT : "est rattaché par"
    TIERS ||--o{ RATTACHEMENT : "reçoit"
    PAIEMENT ||--o| CONCORDANCE : "peut ne pas concorder"

    TIERS {
        text tiers_id PK
        text raison_sociale
        text iban
        text statut_kyc
        text date_prochaine_revue
        int iban_valide
    }
    FACTURE {
        text facture_id PK
        text tiers_id FK
        text date_echeance
        int montant_cents
        text reference_rf
    }
    RELEVE {
        text msg_id PK
        int solde_ouverture_cents
        int solde_cloture_cents
    }
    PAIEMENT {
        text paiement_id PK
        text msg_id FK
        text date_comptable
        int montant_cents
        text sens
        text payeur_iban
        text reference_structuree
        text libelle
    }
    PAIEMENT_REFERENCE {
        text paiement_id FK
        text reference_lue
        text source
        int cle_valide
    }
    RESULTAT {
        text paiement_id PK
        text code FK
        text detail
    }
    RAPPROCHEMENT {
        text paiement_id FK
        text facture_id FK
        int montant_affecte_cents
        text mode
    }
    SIGNALEMENT {
        text paiement_id FK
        text code FK
    }
    QUALITE_REFERENTIEL {
        text tiers_id FK
        text code FK
    }
    RATTACHEMENT {
        text paiement_id PK
        text tiers_id FK
        text par
    }
    CONCORDANCE {
        text paiement_id PK
        text tiers_id FK
        text code FK
        int nom_concorde
        int compte_concorde
    }
    MOTIF {
        text code PK
        text famille
        text libelle
        text action
    }
```

Le schéma complet, avec ses contraintes, est dans [sql/01_schema.sql](../sql/01_schema.sql). Deux choix à connaître :

- **Les montants sont en centimes, en nombres entiers.** Une égalité entre deux montants est donc exacte, sans arrondi.
- **Une écriture reçoit un seul résultat** (table `resultat`). Les signalements s'y ajoutent sans le remplacer : un paiement peut être rapproché et signalé.

## 3.4 Contrôles du relevé

Les relevés sont lus dans l'ordre de leur période, quel que soit le nom du fichier. Un relevé qui échoue à un contrôle est rejeté en entier : aucune de ses écritures n'entre en base, et le tableau de bord le dit en tête.

| Code | Contrôle | Raison |
| --- | --- | --- |
| CR-01 | Le fichier est un XML lisible dont la racine est un `Document` camt.053.001.02 | Ne pas lire un autre message par erreur |
| CR-02 | L'identifiant `MsgId` n'a jamais été chargé | Ne pas compter deux fois le même relevé |
| CR-03 | Solde d'ouverture + crédits - débits = solde de clôture | Détecter un fichier tronqué ou modifié |
| CR-04 | Le solde d'ouverture reprend le solde de clôture du relevé précédent | Détecter un relevé manquant dans la série |

## 3.5 Règles de rapprochement

Les règles s'appliquent dans cet ordre. Dès qu'une écriture a un résultat, les règles suivantes ne la regardent plus. Code : [sql/02_rapprochement.sql](../sql/02_rapprochement.sql).

**Avant les règles : lire les références.** Pour chaque encaissement, le moteur relève la référence structurée, dont il vérifie la clé de contrôle, et tous les numéros de facture écrits dans le libellé. Les formes `FAC-2026-00123`, `fac 2026 00123`, `FAC202600123` et `FAC/2026/00123` sont reconnues.

| Ordre | Code | Condition | Résultat |
| --- | --- | --- | --- |
| 0 | HORS | Écriture au débit | Hors périmètre |
| 1 | RG-03 | Au moins deux factures citées, et montant = somme des factures | Chaque facture est lettrée |
| 1 | A08 | Au moins deux factures citées, et montant différent de la somme | Anomalie, rien n'est affecté |
| 2 | RG-01 | Une facture citée par la référence structurée, montant = reste dû | Facture lettrée |
| 2 | RG-02 | Une facture citée dans le libellé, montant = reste dû | Facture lettrée |
| 2 | A01 | Une facture citée, montant inférieur au reste dû | Anomalie ; le paiement est affecté, la facture reste partiellement payée |
| 2 | A02 | Une facture citée, montant supérieur au reste dû | Anomalie ; seul le reste dû est affecté |
| 2 | A03 | Une facture citée, déjà soldée | Anomalie, rien n'est affecté |
| 3 | A04 | Une référence est lue, mais elle ne mène à aucune facture (numéro inexistant, ou clé RF fausse) | Anomalie ; le détail donne la facture probable |
| 4 | RG-04 | Aucune référence ; le compte du payeur est celui d'un tiers ; une seule facture de ce tiers a ce montant restant dû | Proposition, à valider par un gestionnaire |
| 4 | A07B | Aucune référence ; compte d'un tiers connu ; aucune facture, ou plusieurs, de ce montant | Anomalie |
| 4 | A07 | Aucune référence ; compte absent du référentiel | Anomalie |

Précisions :

- **Reste dû au moment du paiement.** Le reste dû d'une facture tient compte des paiements plus anciens, dans l'ordre des dates comptables. Deux paiements partiels qui se complètent donnent A01 pour le premier, RG-01 ou RG-02 pour le second.
- **Facture probable (A04).** Le moteur cherche une facture dont le tiers a le compte du payeur et dont le reste dû est égal au montant reçu. C'est une aide au gestionnaire, jamais un lettrage.
- **RG-04 ne lettre jamais seule.** Un compte et un montant ne prouvent pas ce que le client a voulu payer : la proposition attend une validation.

## 3.6 Signalements

Ils portent sur toute écriture reliée à une facture, quel que soit son résultat.

| Code | Condition | Effet | Équipe |
| --- | --- | --- | --- |
| A05 | Le compte du payeur n'est pas celui du référentiel pour ce tiers | Le lettrage est maintenu ; le compte est à faire confirmer, puis le référentiel à mettre à jour | Comptabilité clients |
| A06 | Le tiers de la facture a un statut KYC `expire` ou `bloque` | L'affectation est retenue (`retenu_conformite`) : la facture n'est pas lettrée avant la décision | Conformité |

A05 ne s'applique pas à RG-04, qui part justement du compte du payeur.

## 3.7 Contrôles de qualité du référentiel

Code : [sql/03_qualite_referentiel.sql](../sql/03_qualite_referentiel.sql).

| Code | Contrôle | Action attendue |
| --- | --- | --- |
| Q01 | La clé de contrôle de l'IBAN est fausse (modulo 97) | Corriger l'IBAN à partir d'un RIB du tiers |
| Q02 | Le même IBAN figure sur plusieurs fiches | Fusionner les fiches |
| Q03 | La date de prochaine revue KYC est passée et le statut est resté `valide` | Lancer la revue, passer le statut à `en_revue` |
| Q04 | Le BIC est vide | Compléter la fiche |

## 3.8 Contrôles de concordance

Ils répondent à une question : le payeur lu sur le relevé est-il bien le tiers que décrivent la facture et le référentiel ? Ils portent sur tous les encaissements, y compris ceux que le moteur a rapprochés. Ils signalent seulement : ni le résultat ni le lettrage d'une écriture ne changent. Code : [sql/05_concordance.sql](../sql/05_concordance.sql).

**D'abord, rattacher l'encaissement à un tiers** : par la facture reliée, sinon par le compte du payeur, sinon par son nom. Ce rattachement ne lettre rien.

| Code | Condition | Action attendue |
| --- | --- | --- |
| CC-01 | Nom et IBAN qui ne vont pas ensemble : un seul des deux est celui de la fiche, ou le compte est celui d'un autre tiers | Faire confirmer le compte par le tiers, puis corriger la fiche |
| CC-02 | Compte inconnu du référentiel : ni le nom ni le compte ne sont ceux de la fiche, et ce compte n'est à personne | Demander au tiers qui paie pour lui ; si le payeur n'est pas identifié, le rechercher |

Précisions :

- **Comparer deux noms.** La banque écrit en majuscules, le référentiel non. Les accents, la ponctuation, les espaces et les majuscules sont retirés avant de comparer ; ensuite, la comparaison est exacte.
- **Donnée absente.** Un nom ou un compte absent du relevé ne compte pas comme un désaccord.
- **Différence avec A05.** A05 ne regarde que le compte, et seulement quand une facture est reliée. Dans le jeu de données, les 12 paiements signalés A05 se partagent en 5 CC-01 (le nom est le bon, c'est la fiche qui porte un IBAN faux) et 7 CC-02 (une autre société paie à la place du tiers). Les 5 paiements non identifiés s'ajoutent en CC-02.

La vue `v_tiers_a_verifier` réunit ces deux contrôles, les fiches en double (Q02) et les dossiers KYC expirés ou bloqués (A06), à raison d'une ligne par tiers et par problème.

## 3.9 Suivi des écarts

Le [tableau de bord](../rapport/tableau-de-bord.html) relit le résultat du moteur, il n'y change rien. Code : [sql/06_tableau_de_bord.sql](../sql/06_tableau_de_bord.sql).

| Mot | Définition |
| --- | --- |
| Écart | Une ligne de la file de travail : une anomalie, une proposition, ou un paiement rapproché mais signalé |
| Cause | Le motif de l'anomalie ou de la proposition ; pour un paiement rapproché mais signalé, le signalement (A06 avant A05) |
| Clos | Un paiement partiel (A01), sans signalement, dont la facture a été soldée depuis par un autre paiement |
| Ouvert | Tous les autres écarts |
| Ancien | Un écart ouvert depuis plus de 30 jours à la date d'arrêté (paramètre `seuil_anciennete_jours`) |
| Sans explication | Le moteur ne sait nommer aucune facture, ni certaine ni probable |
| Date d'arrêté | Le dernier jour du dernier relevé chargé, et non la date du jour : deux passages sur les mêmes fichiers donnent la même page |
| Taux de rapprochement automatique | Encaissements en RG-01, RG-02 ou RG-03, divisés par les encaissements ; donné par relevé, et en cumul depuis le premier. L'objectif de 80 % est l'objectif O1 du [cadrage](01-cadrage.md) (paramètre `objectif_taux_auto`) |

Précisions :

- **Une facture émise après la date d'arrêté est laissée de côté.** Elle n'existait pas encore : la compter fausserait le nombre de factures non soldées.
- **La file de travail garde les écarts clos.** Elle a 66 lignes ; la page en montre 63 à traiter et dit que 3 sont réglées. Leur consigne est « Aucune : facture soldée depuis par un autre paiement ».
- **Équipe et consigne.** Quand la conformité doit décider (A06), sa consigne passe en premier ; vient ensuite celle de l'anomalie ou de la proposition, puis celle du compte à faire confirmer (A05). La règle est écrite une seule fois, dans la vue `v_file_de_travail` : la file, `ecarts.csv` et la page donnent la même consigne.
- **Chaque chiffre de la page est contrôlé.** Il porte une marque, et [recette/verifier_page.py](../recette/verifier_page.py) le recalcule à partir des fichiers de `rapport/` à chaque passage. Un chiffre faux, ou un chiffre sans marque, fait échouer la commande.

## 3.10 Sorties

| Fichier | Pour qui | Contenu |
| --- | --- | --- |
| [rapport/synthese.md](../rapport/synthese.md) | Responsable financier | Indicateurs, bouclage, état des factures, balance âgée, qualité du référentiel |
| [rapport/file-de-travail.csv](../rapport/file-de-travail.csv) | Gestionnaires, conformité | Une ligne par écriture à traiter : motif, détail, signalements, équipe, action |
| [rapport/factures-ouvertes.csv](../rapport/factures-ouvertes.csv) | Comptabilité clients | Factures non soldées, reste dû, retard |
| [rapport/qualite-referentiel.csv](../rapport/qualite-referentiel.csv) | Responsable du référentiel | Défauts par fiche, avec l'action |
| [rapport/tableau-de-bord.html](../rapport/tableau-de-bord.html) | Tous | La page des écarts : état, taux, causes, tiers à vérifier, écarts anciens, trois questions |
| [rapport/ecarts.csv](../rapport/ecarts.csv) | Comptabilité clients, conformité | Un écart par ligne : âge, cause, statut, facture nommée ou non, équipe, action |
| [rapport/tiers-a-verifier.csv](../rapport/tiers-a-verifier.csv) | Comptabilité clients, conformité, responsable du référentiel | Une ligne par tiers et par problème de concordance |
| [rapport/taux-par-releve.csv](../rapport/taux-par-releve.csv) | Responsable financier | Taux de rapprochement automatique, relevé par relevé et en cumul |
| [rapport/recette.md](../rapport/recette.md) | Product Owner | Résultat de chaque cas de test du moteur |
| [rapport/recette-tableau-de-bord.md](../rapport/recette-tableau-de-bord.md) | Product Owner | Résultat de chaque cas de test du tableau de bord |

Vues SQL derrière ces fichiers : [sql/04_pilotage.sql](../sql/04_pilotage.sql) et [sql/06_tableau_de_bord.sql](../sql/06_tableau_de_bord.sql).

## 3.11 Limites connues de la version 1

- Une écriture du relevé = une transaction. Les écritures regroupées par la banque (plusieurs `TxDtls` sous un même `Ntry`) ne sont pas éclatées.
- Un paiement groupé dont le montant ne correspond pas à la somme (A08) n'est pas réparti : il part entier dans la file.
- Deux paiements sans référence peuvent proposer la même facture (RG-04). Le gestionnaire le voit dans la file ; le moteur ne tranche pas.
- Aucun rapprochement approché sur le nom du payeur. Pour la même raison, un nom abrégé ou coupé par la banque est signalé en CC-01 alors qu'il est juste.
- Un écart réglé hors du moteur (remboursement, proposition validée, décision de la conformité) reste ouvert sur la page : cette version ne reçoit pas ces retours.
- Chaque passage relit tous les relevés du dossier. Il faut donc y laisser les anciens quand on en dépose un nouveau.
- Les relevés du jeu de données suivent la structure du camt.053.001.02 ; ils n'ont pas été validés contre le schéma XSD officiel.
