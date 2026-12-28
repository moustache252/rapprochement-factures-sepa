# 1. Cadrage du besoin

> Étude de cas personnelle. La société, ses équipes et ses chiffres sont inventés. Les formats, eux, sont les vrais : relevé ISO 20022 camt.053, référence structurée ISO 11649, IBAN ISO 13616.

## 1.1 Contexte

Fictilux Services S.A. est une société de services installée au Luxembourg. Elle facture une soixantaine de clients professionnels, au Luxembourg, en France, en Belgique et en Allemagne. Les clients paient par virement SEPA sur un compte bancaire unique.

Trois équipes interviennent sur un encaissement :

| Équipe | Rôle dans l'encaissement |
| --- | --- |
| Trésorerie | Récupère le relevé de la banque chaque matin |
| Comptabilité clients | Retrouve la facture payée et la lettre dans l'outil de facturation |
| Conformité | Tient le dossier KYC de chaque tiers et le revoit à échéance |

## 1.2 Situation de départ

Voici ce que l'atelier de cadrage fait ressortir (processus actuel détaillé dans [02-processus.md](02-processus.md)) :

| N° | Constat | Conséquence |
| --- | --- | --- |
| C1 | Chaque ligne du relevé est recopiée à la main dans un fichier Excel, puis cherchée dans l'outil de facturation | Le lettrage prend du retard en fin de mois ; les erreurs de saisie ne se voient pas |
| C2 | Un paiement sans numéro de facture reste dans un onglet « à identifier », sans motif ni responsable | Des clients qui ont payé sont relancés ; d'autres ne le sont jamais |
| C3 | Paiement partiel, trop-perçu, doublon : rien ne les distingue d'un paiement normal | Ils sont découverts à la clôture, ou par le client |
| C4 | Le statut KYC du tiers n'est pas regardé à l'encaissement | Un paiement d'un tiers au dossier expiré ou bloqué est lettré comme les autres |
| C5 | Le référentiel tiers n'est contrôlé par personne : IBAN faux, fiches en double, revues en retard | Les rapprochements par le compte du payeur échouent ; la conformité travaille sur des données fausses |
| C6 | Aucun indicateur : personne ne sait dire combien de paiements attendent, ni depuis quand | Pas de pilotage, pas de priorité |

## 1.3 Objectifs

| N° | Objectif | Mesure | Cible |
| --- | --- | --- | --- |
| O1 | Rapprocher sans intervention les paiements qui portent une référence juste | Part des encaissements rapprochés automatiquement | 80 % au moins |
| O2 | Donner un motif et une action à chaque paiement non rapproché | Part des paiements en attente sans motif | 0 % |
| O3 | Ne lettrer aucun paiement d'un tiers au KYC expiré ou bloqué sans décision de la conformité | Nombre de lettrages de ce type | 0 |
| O4 | Mesurer la qualité du référentiel tiers à chaque traitement | Liste des défauts, par fiche | Produite à chaque traitement |
| O5 | Garantir qu'aucun euro encaissé ne se perd entre le relevé et le lettrage | Écart de bouclage | 0,00 EUR |

Les résultats obtenus sur le jeu de données sont dans [rapport/synthese.md](../rapport/synthese.md).

## 1.4 Périmètre

**Dans le périmètre**

- Les encaissements par virement SEPA reçus sur le compte de Fictilux Services, lus dans le relevé camt.053
- Le rapprochement avec les factures émises, en euros
- Le contrôle du tiers au moment de l'encaissement (statut KYC, compte du payeur)
- Le contrôle de la qualité du référentiel tiers
- Les indicateurs de pilotage et la balance âgée

**Hors périmètre de cette version**

- Les paiements émis (fournisseurs, salaires) et les prélèvements SEPA
- Les autres devises que l'euro
- Les avis intrajournaliers (camt.052, camt.054) : seul le relevé de fin de journée est lu
- L'écran de traitement de la file de travail : la version 1 livre la file sous forme de fichier
- La mise à jour du référentiel tiers et de l'outil de facturation : le moteur les lit, il n'y écrit pas

## 1.5 Parties prenantes

| Partie prenante | Attente principale | Rôle dans le projet |
| --- | --- | --- |
| Responsable administratif et financier | Clôturer plus vite, savoir ce qui reste à encaisser | Sponsor, arbitre les priorités |
| Responsable de la comptabilité clients | Moins de saisie, une file de travail claire | Product Owner |
| Gestionnaires de la comptabilité clients (2) | Savoir quoi faire de chaque ligne | Utilisateurs clés, recette |
| Responsable de la conformité | Voir passer tout paiement d'un tiers à risque | Valide les règles A06 et Q03 |
| Trésorier | Ne plus envoyer le relevé par e-mail | Fournit les relevés, valide les contrôles du relevé |
| Responsable du référentiel tiers (données) | Une liste de défauts à corriger, par fiche | Fournit l'API, corrige les fiches |
| Équipe de développement | Des règles sans ambiguïté et des cas de test | Réalise |

Qui fait quoi (R = réalise, A = décide, C = consulté, I = informé) :

| Activité | Business Analyst | Product Owner | Conformité | Trésorerie | Développement |
| --- | --- | --- | --- | --- | --- |
| Recueil du besoin, processus actuel et cible | R | A | C | C | I |
| Règles de gestion | R | A | C | C | C |
| User stories et critères d'acceptation | R | A | C | I | C |
| Développement | C | I | I | I | R |
| Cas de test et recette | R | A | C | C | C |
| Formation et accompagnement | R | A | I | I | I |

## 1.6 Hypothèses et contraintes

- Chaque facture porte une référence structurée (RF) imprimée sur la facture ; le client est libre de l'utiliser ou non.
- La banque fournit un relevé camt.053 par période, avec un solde d'ouverture et un solde de clôture.
- Le référentiel tiers est accessible par une API REST en lecture ([contrat OpenAPI](../api/referentiel-tiers.openapi.yaml)).
- La fréquence de revue KYC dépend du niveau de risque du tiers : 12, 24 ou 36 mois. C'est une hypothèse de l'étude, pas une règle réglementaire.
- Aucune donnée réelle : tout le jeu de données est produit par [donnees/generer.py](../donnees/generer.py).

## 1.7 Glossaire

| Terme | Définition |
| --- | --- |
| Virement SEPA (SCT) | Virement en euros dans la zone SEPA |
| camt.053 | Message ISO 20022 « Bank to Customer Statement » : le relevé de compte de fin de journée, en XML |
| Écriture | Une ligne du relevé (balise `Ntry`) : un montant, un sens (crédit ou débit), une date |
| Référence structurée (RF) | Référence du créancier, norme ISO 11649 : `RF` + 2 chiffres de contrôle + la référence. Le payeur la saisit dans une zone prévue pour, la banque la restitue telle quelle |
| Libellé libre | Texte de 140 caractères au plus, saisi par le payeur |
| Lettrage | Rattachement d'un paiement à la facture qu'il règle |
| Rapprochement | Recherche de la facture réglée par un paiement |
| Référentiel tiers | La base qui décrit chaque client : identité, compte bancaire, statut KYC |
| KYC | « Know Your Customer » : le dossier de connaissance du client, revu à échéance |
| Balance âgée | Les sommes restant dues, classées par ancienneté du retard |
| Bouclage | Contrôle que le total encaissé est égal à la somme de ce qui a été lettré, proposé, retenu et mis en attente |
