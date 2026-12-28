# Rapprochement des factures et des paiements SEPA

**Étude de cas Business Analyst : facturation, paiements, référentiel tiers, conformité.**

Une société encaisse ses factures par virement SEPA. Deux gestionnaires recopient chaque ligne du relevé bancaire dans Excel et cherchent la facture à la main. Les paiements partiels, les doublons et les paiements de clients au dossier KYC expiré passent sans être vus.

Ce dépôt contient le travail d'analyse complet sur ce problème, du cadrage à la recette, et un moteur de rapprochement en SQL qui prouve que les règles écrites fonctionnent.

> Étude de cas personnelle. La société, les tiers, les IBAN et les montants sont inventés : tout le jeu de données est produit par un script. Les formats sont les vrais : relevé ISO 20022 camt.053, référence structurée ISO 11649, IBAN ISO 13616.

## Le tableau de bord des écarts

[![Le haut du tableau de bord, au 30 novembre 2026](docs/images/tableau-de-bord.png)](rapport/tableau-de-bord.html)

**[rapport/tableau-de-bord.html](rapport/tableau-de-bord.html)** est un seul fichier. Il s'ouvre d'un double-clic, sans réseau et sans rien installer. GitHub n'en montre que le code : il faut télécharger le fichier pour lire la page.

Il répond aux questions que tout le monde se pose :

- Chaque euro encaissé est-il retrouvé ?
- Combien d'encaissements se rapprochent sans intervention, relevé après relevé ?
- D'où viennent les écarts, en nombre et en euros ?
- Quels tiers ont des données qui ne concordent pas entre la facture, le relevé et le référentiel ?
- Quels écarts traînent depuis plus de 30 jours, et qui doit agir ?
- Quelles factures ne sont toujours pas rapprochées ? Quel tiers concentre le plus d'écarts ? Combien d'écarts restent sans explication ce mois-ci ?

**Il se met à jour seul.** Déposer le nouveau relevé dans `donnees/releves/`, à côté des anciens, puis relancer `python executer.py` : les rapports, la page et les contrôles sont refaits. Les factures du mois se lisent dans `donnees/factures.csv`. Un relevé refusé est annoncé en haut de la page.

La preuve, relevé après relevé, avec la vraie commande (`python rejouer.py`, détail dans [rapport/rejeu.md](rapport/rejeu.md)) :

| Dernier relevé déposé | Encaissements | Rapprochés seuls | Taux | Écarts ouverts | Depuis plus de 30 jours |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Septembre 2026](rapport/rejeu/apres-camt053-2026-09/tableau-de-bord.html) | 27 | 23 | 85,2 % | 9 | 0 |
| [Octobre 2026](rapport/rejeu/apres-camt053-2026-10/tableau-de-bord.html) | 151 | 124 | 82,1 % | 35 | 9 |
| [Novembre 2026](rapport/tableau-de-bord.html) | 294 | 248 | 84,4 % | 63 | 34 |
| Relancé sans rien de neuf | | | | | aucun fichier ne change |

Les tables derrière la page ([écarts](rapport/ecarts.csv), [tiers à vérifier](rapport/tiers-a-verifier.csv), [taux par relevé](rapport/taux-par-releve.csv), [factures ouvertes](rapport/factures-ouvertes.csv)) sont des CSV simples : elles pourraient alimenter un rapport Power BI, ce qui n'a pas été fait ici.

## Ce que contient l'étude

| Étape | Livrable | Fichier |
| --- | --- | --- |
| Cadrage | Constats, objectifs mesurables, périmètre, parties prenantes, glossaire | [docs/01-cadrage.md](docs/01-cadrage.md) |
| Processus | Processus actuel et processus cible en BPMN 2.0, écarts | [docs/02-processus.md](docs/02-processus.md) |
| Spécifications | Interfaces, modèle de données, 4 règles de rapprochement, 10 motifs d'anomalie et de signalement, 4 contrôles du référentiel, 2 contrôles de concordance, suivi des écarts | [docs/03-specifications.md](docs/03-specifications.md) |
| Backlog | 18 user stories avec critères d'acceptation, priorités, estimations, dépendances | [docs/04-backlog.md](docs/04-backlog.md) |
| Impacts et risques | Analyse d'impact par domaine, risques, dépendances, ordre de livraison | [docs/05-impacts-risques.md](docs/05-impacts-risques.md) |
| Recette | 28 cas de test reliés aux stories, rejoués automatiquement ; 19 cas de plus pour le tableau de bord ; plan de recette utilisateur | [docs/06-recette.md](docs/06-recette.md) |
| Conduite du changement | Communication, formation, fiche réflexe du gestionnaire, reporting d'avancement | [docs/07-conduite-du-changement.md](docs/07-conduite-du-changement.md) |

## Le processus cible

![Processus cible en BPMN](docs/processus/to-be.png)

Le moteur lettre seul ce qui est certain : une référence juste et un montant exact. Tout le reste arrive dans une file de travail, avec un motif et une action attendue. Le paiement d'un tiers au KYC expiré ou bloqué attend la décision de la conformité.

## Résultats sur le jeu de données

60 tiers, 400 factures, 3 relevés camt.053, 303 écritures dont 294 encaissements pour 1 143 113,61 EUR.

| Résultat | Écritures | Part |
| --- | ---: | ---: |
| Rapprochées automatiquement | 248 | 84,4 % |
| Proposées à un gestionnaire | 12 | 4,1 % |
| En anomalie, avec un motif | 34 | 11,6 % |

- **66 écritures demandent une action humaine**, au lieu de 294 traitées à la main : 56 pour la comptabilité clients, 10 pour la conformité. 3 d'entre elles ont été réglées depuis par un second paiement : le tableau de bord en montre donc 63.
- **10 paiements de tiers au KYC expiré ou bloqué** sont retenus avant lettrage.
- **12 paiements venus d'un compte inconnu** sont signalés.
- **10 défauts trouvés dans le référentiel tiers** : IBAN invalides, fiche en double, revues KYC dépassées, BIC manquants.
- **Écart de bouclage : 0,00 EUR.** Chaque euro encaissé est lettré, proposé, retenu ou en attente.
- **Recette : 28 cas réussis sur 28**, plus 19 sur 19 pour le tableau de bord.

Détail : [rapport/synthese.md](rapport/synthese.md), [rapport/recette.md](rapport/recette.md), [rapport/file-de-travail.csv](rapport/file-de-travail.csv).

Ces chiffres décrivent un jeu de données fabriqué pour l'étude. Ils montrent que les règles se comportent comme elles sont écrites ; ils ne disent rien du taux qu'on obtiendrait chez un client réel.

## Lancer l'étude

Python 3.10 ou plus. Aucune bibliothèque à installer.

```bash
python executer.py
```

La commande charge le référentiel, les factures et les relevés, applique les règles, écrit les rapports et le tableau de bord dans `rapport/`, compare la page aux rapports et rejoue la recette.

Pour rejouer les relevés un par un et voir la page changer :

```bash
python rejouer.py
```

Pour lire le référentiel tiers par son API REST plutôt que dans le fichier :

```bash
python api/serveur_mock.py
python executer.py --api http://localhost:8080/tiers
```

Pour refabriquer le jeu de données (la graine est fixe, le résultat est identique) :

```bash
python donnees/generer.py
```

## Organisation du dépôt

```
docs/        les sept documents de l'étude ; docs/processus/ : les deux diagrammes BPMN ; docs/images/ : la capture ci-dessus
backlog/     le backlog en CSV, une ligne par story
api/         le contrat OpenAPI du référentiel tiers et son serveur d'essai
donnees/     référentiel (JSON), factures (CSV), relevés bancaires (XML camt.053), générateur
sql/         schéma, règles de rapprochement, contrôles du référentiel, vues de pilotage, concordance, vues du tableau de bord
src/         chargement des trois sources, contrôles de clé (IBAN, référence RF), rapports, page du tableau de bord
recette/     cas de test, résultats attendus, exécution des deux recettes, contrôle de la page contre les rapports
rapport/     les sorties du dernier traitement ; rapport/rejeu/ : la page après septembre, puis après octobre
executer.py  toute la chaîne ; rejouer.py : les relevés un par un
outils/      génération des diagrammes BPMN et du CSV du backlog
```

## Compétences mises en œuvre

| Domaine | Dans ce dépôt |
| --- | --- |
| Analyse fonctionnelle | Cadrage, processus actuel et cible, règles de gestion, analyse d'impact |
| Modélisation | BPMN 2.0 (deux diagrammes), modèle de données, diagramme de séquence |
| Agile | Backlog, user stories, critères d'acceptation en Gherkin, priorités MoSCoW, découpage en sprints |
| Données | SQL (CTE, fonctions de fenêtre, vues), contrôles de qualité, investigation d'anomalies |
| Intégration | API REST et contrat OpenAPI, JSON, XML ISO 20022, CSV |
| Métier | Facturation, virements SEPA, rapprochement et lettrage, référentiel tiers, KYC |
| Recette | Cas de test tracés aux stories, recette automatisée, plan de recette utilisateur |
| Changement | Plan de communication, formation, fiche réflexe, reporting d'avancement |

## Ce qui est vérifié, ce qui ne l'est pas

**Vérifié**

- Chaque chiffre de la page est comparé aux fichiers de `rapport/` à chaque passage. Le contrôle a été testé sur une page faussée exprès : il voit les 70 chiffres et les 9 tableaux faussés.
- La page change à chaque relevé, et un passage sans rien de neuf ne change aucun fichier, à l'octet près.
- Un quatrième relevé, fabriqué pour l'essai, met la page à jour ; un relevé aux soldes faux est refusé et annoncé.
- Huit règles ont été cassées exprès, une par une : la recette du tableau de bord le voit à chaque fois ([docs/06-recette.md](docs/06-recette.md)).
- L'affichage a été mesuré dans Chrome à cinq largeurs, de 320 à 1 440 pixels, listes dépliées : aucun tableau à faire défiler sur le côté, aucun mot coupé.

**Pas vérifié**

- Aucun vrai relevé ni vraie facture n'est passé dans le moteur : tout le jeu de données est inventé.
- Les relevés n'ont pas été validés contre le schéma XSD officiel du camt.053.001.02.
- La page n'a été ouverte ni dans Firefox, ni dans Safari, ni sur un vrai téléphone : la largeur d'un téléphone a été simulée.
- Aucun gestionnaire ni responsable ne l'a utilisée : la recette utilisateur est décrite, pas réalisée.
- Aucun rapport Power BI n'a été construit.
- Le rejeu se sert du référentiel d'aujourd'hui pour les trois mois, car l'étude n'en a qu'une version.

## Limites

- La version 1 lit les trois sources et produit des fichiers ; elle n'écrit ni dans l'outil de facturation ni dans le référentiel. Un écart réglé hors du moteur reste donc ouvert sur la page.
- Les autres limites fonctionnelles sont listées dans les [spécifications](docs/03-specifications.md#311-limites-connues-de-la-version-1).

## Auteur

Mustapha Mohamed Yusuf, Business Analyst.
