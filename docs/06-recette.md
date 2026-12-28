# 6. Recette

## 6.1 Principe

Chaque critère d'acceptation du backlog a au moins un cas de test. Les cas sont dans [recette/cas-de-test.csv](../recette/cas-de-test.csv) ; ils sont rejoués par [recette/executer_recette.py](../recette/executer_recette.py) à chaque lancement de `python executer.py`, et le résultat est écrit dans [rapport/recette.md](../rapport/recette.md).

Dernier résultat : **28 cas réussis sur 28**. Le tableau de bord a ses propres cas, comptés à part : voir 6.7.

## 6.2 D'où viennent les résultats attendus

Le jeu de données est fabriqué situation par situation : le générateur crée par exemple six paiements partiels, cinq doublons, sept références fausses. Au moment où il crée une situation, il note le résultat que le moteur devra donner, dans [recette/attendus/](../recette/attendus/).

Le moteur ne lit jamais ces fichiers. La recette compare après coup ce que le moteur a trouvé à ce qui était attendu. Le résultat attendu est donc fixé avant le traitement, par quelqu'un qui connaît la situation : c'est ce que fait un testeur quand il prépare ses données.

## 6.3 Situations couvertes

| Situation | Écritures | Résultat attendu |
| --- | ---: | --- |
| Référence structurée et montant exacts | 190 | RG-01 |
| Numéro de facture dans le libellé | 50 | RG-02 |
| Paiement groupé, somme exacte | 8 | RG-03 |
| Paiement groupé, somme différente | 1 | A08 |
| Sans référence, compte du tiers, montant d'une seule facture | 12 | RG-04 |
| Paiement partiel (dont 3 soldés ensuite par un second paiement) | 9 | A01 |
| Trop-perçu | 4 | A02 |
| Doublon | 5 | A03 |
| Référence fausse (4 dans le libellé, 2 RF inconnues, 1 RF à la clé fausse) | 7 | A04 |
| Ni référence ni compte connu | 5 | A07 |
| Compte d'un tiers, aucune facture de ce montant | 3 | A07B |
| Écritures au débit | 9 | HORS |
| **Total** | **303** | |

Signalements, en plus du résultat : 12 paiements venus d'un autre compte (A05), 10 paiements de tiers au KYC expiré ou bloqué (A06).

Défauts injectés dans le référentiel : 2 IBAN invalides (Q01), 1 tiers en double, soit 2 fiches (Q02), 4 revues dépassées (Q03), 2 BIC manquants (Q04).

## 6.4 Traçabilité

| User story | Règles | Cas de test |
| --- | --- | --- |
| US-01 Charger le relevé | HORS | CT-01, CT-02 |
| US-02 Refuser un relevé douteux | CR-01 à CR-04 | CT-03, CT-04, CT-05, CT-06 |
| US-03 Référence structurée | RG-01 | CT-07, CT-08 |
| US-04 Numéro dans le libellé | RG-02 | CT-09 |
| US-05 Paiement groupé | RG-03, A08 | CT-10, CT-11 |
| US-06 Proposition sans référence | RG-04, A07B | CT-12, CT-28 |
| US-07 Partiel et trop-perçu | A01, A02 | CT-13, CT-14, CT-15 |
| US-08 Doublon | A03 | CT-16 |
| US-09 Référence fausse | A04 | CT-17, CT-18 |
| US-10 Non identifié | A07, A07B | CT-19, CT-20 |
| US-11 Autre compte | A05 | CT-21 |
| US-12 Tiers à risque | A06 | CT-22 |
| US-13 Qualité du référentiel | Q01 à Q04 | CT-23 |
| US-14 Indicateurs et bouclage | | CT-24 |
| US-15 Balance âgée | | CT-25 |
| US-16 API du référentiel | | CT-26 |
| Toutes | Toutes | CT-27 (non-régression sur les 303 écritures) |

Un cas, CT-28, porte sur une situation absente du jeu de données (deux factures du même montant pour un même tiers) : la recette l'ajoute dans une base d'essai avant de relancer les règles.

## 6.5 La recette peut-elle échouer ?

Oui, et c'est vérifié. Trois règles ont été cassées exprès, l'une après l'autre, puis rétablies :

| Modification volontaire | Cas passés en échec |
| --- | --- |
| Doublon reconnu seulement si le reçu dépasse le montant facturé (`>` au lieu de `>=`) | CT-16, CT-27 |
| Signalement A06 limité au statut « bloque » | CT-22, CT-27 |
| Proposition RG-04 faite même quand plusieurs factures correspondent | CT-28 |

## 6.6 Recette utilisateur (UAT)

La recette automatisée prouve que les règles font ce qui est écrit. Elle ne dit pas si ce qui est écrit convient aux utilisateurs. Déroulement proposé de la recette utilisateur :

| Étape | Qui | Durée | Contenu |
| --- | --- | --- | --- |
| Préparation | Business Analyst | 2 jours | Un mois de relevés réels rejoué ; file de travail imprimée |
| Session 1 | 2 gestionnaires | Une demi-journée | Ils traitent 30 lignes de la file et notent : motif compris ? action claire ? facture probable juste ? |
| Session 2 | Conformité | 2 heures | Revue des paiements retenus (A06) et des revues dépassées (Q03) |
| Session 3 | Responsable financier | 1 heure | Lecture de la synthèse ; les chiffres retombent-ils sur la comptabilité ? |
| Bilan | Product Owner | 1 heure | Chaque remarque devient une anomalie, une évolution ou un refus motivé |

Critère de sortie : aucun lettrage automatique contesté, et aucune ligne de la file dont le gestionnaire ne sait pas quoi faire.

## 6.7 Recette du tableau de bord

La recette du moteur juge le rapprochement. Celle-ci juge ce que la page en dit. Ses 19 cas sont dans [recette/cas-tableau-de-bord.csv](../recette/cas-tableau-de-bord.csv) ; ils sont rejoués à chaque lancement de `python executer.py`, et le résultat est écrit dans [rapport/recette-tableau-de-bord.md](../rapport/recette-tableau-de-bord.md).

Dernier résultat : **19 cas réussis sur 19**.

| Ce qui est vérifié | Règles | Cas de test | User stories |
| --- | --- | --- | --- |
| Nom et IBAN, compte inconnu, aucune fausse alerte | CC-01, CC-02 | CTB-01 à CTB-05, CTB-18 | US-11 |
| Fiches en double, dossiers KYC | Q02, A06 | CTB-06 | US-12, US-13 |
| Écart, clos, ancien, sans explication | A01, A07, A07B | CTB-07 à CTB-10 | US-07, US-10, US-14 |
| La consigne donnée à chaque équipe | A01, A05, A06 | CTB-19 | US-07, US-11, US-12 |
| La page suit les relevés, et eux seuls | CR-03 | CTB-11 à CTB-15 | US-01, US-02, US-14 |
| La page dit la même chose que les rapports, et s'ouvre sans réseau | | CTB-16, CTB-17 | US-14 |

Les deux recettes rejouent toujours les trois relevés de référence. Déposer un quatrième relevé ne les fait donc pas échouer.

Cette recette peut échouer, elle aussi. Huit modifications volontaires, chacune dans une copie du dépôt :

| Modification volontaire | Cas passés en échec |
| --- | --- |
| Un écart est ancien dès 30 jours (`>=` au lieu de `>`) | CTB-09, CTB-11 |
| Un paiement partiel soldé ensuite reste ouvert | CTB-08, CTB-19 |
| Le compte d'un autre tiers n'est plus reconnu | CTB-18 |
| Les noms sont comparés sans retirer les accents ni la ponctuation | CTB-03 |
| La facture probable ne compte plus comme une explication | CTB-10 |
| La page affiche un écart ancien de trop | CTB-11, CTB-13, CTB-14, CTB-15, CTB-16 |
| La consigne de la file ignore les signalements et les soldes déjà reçus | CTB-19 |
| Les relevés sont lus dans l'ordre des noms de fichiers | CTB-13, CTB-14 |

Le rejeu relevé par relevé, avec la vraie commande, est dans [rapport/rejeu.md](../rapport/rejeu.md) ; il se refait par `python rejouer.py`.
