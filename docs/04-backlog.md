# 4. Backlog

Seize user stories livrées dans la version 1, deux reportées. Priorité selon MoSCoW (Must, Should, Could, Won't). L'estimation est en points, sur la suite 1, 2, 3, 5, 8.

Le même backlog existe en CSV, une ligne par story, pour un import dans un outil de suivi : [backlog/backlog.csv](../backlog/backlog.csv).

| Epic | Stories | Points |
| --- | --- | ---: |
| A. Intégrer les relevés bancaires | US-01, US-02 | 8 |
| B. Rapprocher automatiquement | US-03 à US-06 | 16 |
| C. Traiter les anomalies | US-07 à US-10 | 13 |
| D. Référentiel tiers et conformité | US-11 à US-13, US-16 | 13 |
| E. Piloter | US-14, US-15 | 5 |

## Epic A. Intégrer les relevés bancaires

### US-01 Charger le relevé de la banque

- **Priorité** : Must
- **Points** : 3
- **Règles** : HORS
- **Cas de test** : CT-01, CT-02
- **Dépend de** : aucune

En tant que trésorier, je veux déposer le relevé camt.053 tel que la banque le fournit, afin de ne plus l'envoyer par e-mail ni le faire recopier.

Critères d'acceptation :

```gherkin
Étant donné un relevé camt.053 valide
Quand il est chargé
Alors chaque écriture est enregistrée avec son montant, son sens, sa date, le nom et le compte du payeur, sa référence structurée et son libellé

Étant donné une écriture au débit
Quand le relevé est traité
Alors elle reçoit le résultat HORS et n'est affectée à aucune facture
```

### US-02 Refuser un relevé douteux

- **Priorité** : Must
- **Points** : 5
- **Règles** : CR-01, CR-02, CR-03, CR-04
- **Cas de test** : CT-03, CT-04, CT-05, CT-06
- **Dépend de** : US-01

En tant que trésorier, je veux qu'un relevé incomplet, modifié ou déjà chargé soit refusé en entier, afin qu'aucun paiement ne soit compté deux fois ni oublié.

Critères d'acceptation :

```gherkin
Étant donné un relevé déjà chargé
Quand il est présenté une seconde fois
Alors il est rejeté et aucune écriture n'est ajoutée

Étant donné un relevé dont le solde d'ouverture, plus les crédits, moins les débits, ne donne pas le solde de clôture
Quand il est présenté
Alors il est rejeté et aucune de ses écritures n'est chargée

Étant donné un relevé dont le solde d'ouverture ne reprend pas la clôture du relevé précédent
Quand il est présenté
Alors il est rejeté avec le motif « rupture de chaîne »

Étant donné un fichier XML qui n'est pas un camt.053
Quand il est présenté
Alors il est rejeté avec le motif « format inattendu »
```

## Epic B. Rapprocher automatiquement

### US-03 Rapprocher par la référence structurée

- **Priorité** : Must
- **Points** : 3
- **Règles** : RG-01
- **Cas de test** : CT-07, CT-08
- **Dépend de** : US-01

En tant que gestionnaire de la comptabilité clients, je veux qu'un paiement qui porte la référence RF d'une facture et son montant exact soit lettré sans moi, afin de garder mon temps pour les cas qui demandent une décision.

Critères d'acceptation :

```gherkin
Étant donné une facture ouverte de 1 250,00 EUR dont la référence est RF21FAC202600001
Quand un paiement de 1 250,00 EUR arrive avec cette référence structurée
Alors la facture est soldée et le paiement reçoit le résultat RG-01

Étant donné une référence structurée dont la clé de contrôle est fausse
Quand le paiement est traité
Alors la référence n'est pas utilisée pour chercher une facture
```

### US-04 Rapprocher par le numéro de facture écrit dans le libellé

- **Priorité** : Must
- **Points** : 3
- **Règles** : RG-02
- **Cas de test** : CT-09
- **Dépend de** : US-01

En tant que gestionnaire, je veux que le numéro de facture soit reconnu dans le libellé libre, quelle que soit la façon dont le client l'a écrit, afin de rapprocher aussi les clients qui n'utilisent pas la référence structurée.

Critères d'acceptation :

```gherkin
Étant donné une facture ouverte FAC-2026-00123
Quand un paiement du montant exact arrive avec le libellé « fact. n° fac 2026 00123 merci »
Alors la facture est soldée et le paiement reçoit le résultat RG-02

Étant donné les écritures « FAC-2026-00123 », « FAC202600123 » et « FAC/2026/00123 »
Quand le libellé est lu
Alors les trois donnent le numéro FAC-2026-00123
```

### US-05 Rapprocher un paiement groupé

- **Priorité** : Should
- **Points** : 5
- **Règles** : RG-03, A08
- **Cas de test** : CT-10, CT-11
- **Dépend de** : US-04

En tant que gestionnaire, je veux qu'un virement qui règle plusieurs factures soit réparti entre elles, afin de ne plus le faire à la main.

Critères d'acceptation :

```gherkin
Étant donné deux factures ouvertes de 800,00 EUR et 1 200,00 EUR
Quand un paiement de 2 000,00 EUR arrive et cite les deux numéros
Alors les deux factures sont soldées et le paiement reçoit le résultat RG-03

Étant donné les deux mêmes factures
Quand un paiement de 1 850,00 EUR arrive et cite les deux numéros
Alors rien n'est affecté et le paiement reçoit l'anomalie A08
```

### US-06 Proposer une facture quand le paiement n'a pas de référence

- **Priorité** : Should
- **Points** : 5
- **Règles** : RG-04, A07B
- **Cas de test** : CT-12, CT-28
- **Dépend de** : US-03, US-04

En tant que gestionnaire, je veux que le moteur me propose la facture quand le compte du payeur et le montant ne laissent qu'une possibilité, afin de valider d'un geste au lieu de chercher.

Critères d'acceptation :

```gherkin
Étant donné un paiement sans référence, venu du compte connu d'un tiers
Et une seule facture ouverte de ce tiers a ce montant restant dû
Quand le paiement est traité
Alors il reçoit le résultat RG-04 et la facture est proposée
Et la facture reste ouverte tant que la proposition n'est pas validée

Étant donné un paiement sans référence, venu du compte connu d'un tiers
Et deux factures ouvertes de ce tiers ont ce montant
Quand le paiement est traité
Alors aucune facture n'est proposée et le paiement reçoit l'anomalie A07B
```

## Epic C. Traiter les anomalies

### US-07 Distinguer le paiement partiel et le trop-perçu

- **Priorité** : Must
- **Points** : 5
- **Règles** : A01, A02
- **Cas de test** : CT-13, CT-14, CT-15
- **Dépend de** : US-03

En tant que gestionnaire, je veux savoir tout de suite qu'un client a payé moins ou plus que ce qu'il devait, afin de le relancer pour le solde ou de lui rendre le surplus.

Critères d'acceptation :

```gherkin
Étant donné une facture ouverte de 1 000,00 EUR
Quand un paiement de 600,00 EUR la cite
Alors 600,00 EUR sont affectés, la facture est partiellement payée et le paiement reçoit l'anomalie A01

Étant donné cette facture sur laquelle 600,00 EUR ont été reçus
Quand un second paiement de 400,00 EUR la cite
Alors la facture est soldée et le second paiement est rapproché normalement

Étant donné une facture ouverte de 1 000,00 EUR
Quand un paiement de 1 080,00 EUR la cite
Alors 1 000,00 EUR sont affectés, la facture est soldée et le paiement reçoit l'anomalie A02
```

### US-08 Repérer une facture payée deux fois

- **Priorité** : Must
- **Points** : 2
- **Règles** : A03
- **Cas de test** : CT-16
- **Dépend de** : US-03

En tant que gestionnaire, je veux qu'un second paiement sur une facture déjà soldée soit mis de côté, afin de le rembourser avant que le client ne le réclame.

Critères d'acceptation :

```gherkin
Étant donné une facture soldée par un premier paiement
Quand un second paiement la cite
Alors rien n'est affecté et le second paiement reçoit l'anomalie A03
```

### US-09 Traiter une référence fausse, avec la facture probable

- **Priorité** : Should
- **Points** : 3
- **Règles** : A04
- **Cas de test** : CT-17, CT-18
- **Dépend de** : US-03, US-04

En tant que gestionnaire, je veux que le moteur me dise pourquoi une référence est rejetée et quelle facture le client a sans doute voulu payer, afin de corriger sans appeler le client quand c'est évident.

Critères d'acceptation :

```gherkin
Étant donné un paiement qui cite un numéro de facture inexistant
Quand il est traité
Alors il reçoit l'anomalie A04 et le détail indique « facture inconnue »

Étant donné un paiement dont la référence RF a une clé de contrôle fausse
Quand il est traité
Alors il reçoit l'anomalie A04 et le détail indique « clé de contrôle RF fausse »

Étant donné un paiement en anomalie A04 venu du compte connu d'un tiers
Et une facture de ce tiers a ce montant restant dû
Quand la file de travail est produite
Alors le détail nomme cette facture comme facture probable
```

### US-10 Isoler les paiements non identifiés

- **Priorité** : Must
- **Points** : 3
- **Règles** : A07, A07B
- **Cas de test** : CT-19, CT-20
- **Dépend de** : US-06

En tant que gestionnaire, je veux séparer le paiement dont je connais le tiers de celui dont je ne sais rien, afin de savoir à qui poser la question.

Critères d'acceptation :

```gherkin
Étant donné un paiement sans référence dont le compte n'est pas dans le référentiel
Quand il est traité
Alors il reçoit l'anomalie A07

Étant donné un paiement sans référence, venu du compte d'un tiers connu, d'un montant qui ne correspond à aucune facture ouverte
Quand il est traité
Alors il reçoit l'anomalie A07B et le détail nomme le tiers
```

## Epic D. Référentiel tiers et conformité

### US-11 Signaler un paiement venu d'un autre compte

- **Priorité** : Should
- **Points** : 2
- **Règles** : A05
- **Cas de test** : CT-21
- **Dépend de** : US-03, US-16

En tant que gestionnaire, je veux savoir qu'un client a payé depuis un compte que nous ne connaissons pas, afin de le faire confirmer et de mettre le référentiel à jour.

Critères d'acceptation :

```gherkin
Étant donné un paiement qui cite une facture et son montant exact
Et le compte du payeur diffère du compte connu du tiers
Quand il est traité
Alors la facture est lettrée et le paiement porte le signalement A05
```

### US-12 Soumettre à la conformité le paiement d'un tiers à risque

- **Priorité** : Must
- **Points** : 3
- **Règles** : A06
- **Cas de test** : CT-22
- **Dépend de** : US-03, US-16

En tant que responsable de la conformité, je veux voir tout paiement d'un tiers dont le KYC est expiré ou bloqué avant qu'il soit lettré, afin de décider en connaissance de cause.

Critères d'acceptation :

```gherkin
Étant donné un tiers au statut KYC « expire » ou « bloque »
Quand un paiement est relié à l'une de ses factures
Alors le paiement porte le signalement A06 et figure dans la file de la conformité
Et la facture n'est pas lettrée tant que la conformité n'a pas validé

Étant donné un tiers au statut KYC « en_revue »
Quand un paiement est relié à l'une de ses factures
Alors le paiement n'est pas signalé
```

### US-13 Contrôler la qualité du référentiel tiers

- **Priorité** : Should
- **Points** : 5
- **Règles** : Q01, Q02, Q03, Q04
- **Cas de test** : CT-23
- **Dépend de** : US-16

En tant que responsable du référentiel tiers, je veux la liste des fiches en défaut à chaque traitement, afin de corriger les données avant qu'elles ne faussent un rapprochement ou une revue.

Critères d'acceptation :

```gherkin
Étant donné une fiche dont l'IBAN a une clé de contrôle fausse
Quand le référentiel est contrôlé
Alors la fiche est listée avec le défaut Q01

Étant donné deux fiches qui portent le même IBAN
Quand le référentiel est contrôlé
Alors les deux fiches sont listées avec le défaut Q02, chacune nommant l'autre

Étant donné une fiche au statut « valide » dont la date de prochaine revue est passée
Quand le référentiel est contrôlé
Alors la fiche est listée avec le défaut Q03 et le nombre de jours de retard
```

### US-16 Lire le référentiel tiers par son API

- **Priorité** : Should
- **Points** : 3
- **Règles** : aucune
- **Cas de test** : CT-26
- **Dépend de** : aucune

En tant que responsable du référentiel tiers, je veux que le moteur lise les fiches par l'API plutôt que dans une copie, afin qu'il travaille toujours sur les données du jour.

Critères d'acceptation :

```gherkin
Étant donné l'API du référentiel en service
Quand le moteur est lancé avec son adresse
Alors il charge les tiers par GET /tiers
Et les résultats sont les mêmes qu'avec le fichier
```

## Epic E. Piloter

### US-14 Suivre les indicateurs et le bouclage

- **Priorité** : Must
- **Points** : 3
- **Règles** : aucune
- **Cas de test** : CT-24
- **Dépend de** : US-03 à US-10

En tant que responsable administratif et financier, je veux la part des paiements rapprochés, proposés et en anomalie, et la preuve que le total retombe, afin de piloter l'encaissement et de signer la clôture.

Critères d'acceptation :

```gherkin
Étant donné un traitement terminé
Quand la synthèse est produite
Alors elle donne le nombre et le montant des encaissements par règle et par motif
Et le total encaissé est égal à la somme du lettré, du proposé, du retenu par la conformité et de l'en-attente, au centime
```

### US-15 Suivre la balance âgée

- **Priorité** : Should
- **Points** : 2
- **Règles** : aucune
- **Cas de test** : CT-25
- **Dépend de** : US-14

En tant que responsable de la comptabilité clients, je veux le reste dû classé par ancienneté du retard, afin de relancer d'abord les factures les plus anciennes.

Critères d'acceptation :

```gherkin
Étant donné une date d'arrêté
Quand la balance âgée est produite
Alors chaque facture non soldée est dans une tranche : non échue, 1 à 30 jours, 31 à 60 jours, plus de 60 jours
Et le total des tranches est égal au reste dû
```

## Reporté après la version 1

### US-17 Valider ou refuser une proposition depuis un écran

- **Priorité** : Won't (version 1)
- **Points** : 8
- **Règles** : RG-04
- **Cas de test** : à écrire
- **Dépend de** : US-06

En tant que gestionnaire, je veux valider ou refuser une proposition depuis un écran, afin de ne plus passer par un fichier.

### US-18 Écrire les lettrages dans l'outil de facturation

- **Priorité** : Won't (version 1)
- **Points** : 8
- **Règles** : RG-01, RG-02, RG-03
- **Cas de test** : à écrire
- **Dépend de** : US-03, US-04, US-05

En tant que gestionnaire, je veux que les lettrages automatiques soient écrits dans l'outil de facturation, afin de supprimer la dernière saisie manuelle.
