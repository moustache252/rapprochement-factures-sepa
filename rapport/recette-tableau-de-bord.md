# Recette du tableau de bord

> Fichier produit par `python executer.py`. Chaque ligne est un cas de `recette/cas-tableau-de-bord.csv`, rejoué sur les trois relevés de référence. La recette du moteur est dans `recette.md`.

**19 cas réussis sur 19.**

| Cas | User story | Règle | Situation | Résultat attendu | Résultat obtenu | Statut |
| --- | --- | --- | --- | --- | --- | --- |
| CTB-01 | US-11 | CC-01 | Le nom du payeur est celui du tiers, le compte n'est pas celui de sa fiche | Signalé CC-01, le lettrage ne change pas | 5 paiements signalés sur 5, chez les 2 tiers dont la fiche porte un IBAN faux | Réussi |
| CTB-02 | US-11 | CC-02 | Ni le nom ni le compte du payeur ne sont dans le référentiel | Signalé CC-02, avec ou sans facture reliée | 12 paiements signalés sur 12, dont 5 sans aucun tiers | Réussi |
| CTB-03 | US-11 | CC-01, CC-02 | Le nom du relevé est en majuscules, celui du référentiel non, avec accents et formes juridiques | Aucun autre encaissement signalé | 277 encaissements concordants, 0 signalé à tort ; 3 comparaisons de noms justes sur 3 | Réussi |
| CTB-04 | US-11 | CC-01 | Le compte est celui d'un tiers, le nom du payeur est un autre | Signalé CC-01 sur ce tiers | résultat CC-01 sur le tiers T0001, nom différent, compte juste | Réussi |
| CTB-05 | US-11 | CC-01 | Ni référence ni compte connu, mais le nom est celui d'un tiers | Rattaché au tiers par son nom, signalé CC-01 | résultat CC-01, rattaché au tiers T0002 par son nom | Réussi |
| CTB-06 | US-12, US-13 | Q02, A06 | Fiches en double et dossiers KYC expirés ou bloqués | Les mêmes tiers que dans le référentiel, y compris ceux qui n'ont rien payé | 2 fiches en double, 4 dossiers expirés ou bloqués, dont 1 sans paiement | Réussi |
| CTB-07 | US-14 | - | Chaque ligne de la file de travail est un écart, une seule fois | Mêmes paiements, et la part sans facture est égale à « en attente » | 66 écarts pour 66 attendus, 67 412,20 EUR sans facture en face | Réussi |
| CTB-08 | US-07 | A01 | Un paiement partiel dont le solde est arrivé ensuite | Écart clos, tous les autres restent ouverts | 3 écarts clos sur 3, 0 en trop | Réussi |
| CTB-09 | US-14 | - | Un écart de 30 jours, puis de 31 jours | Pas encore ancien à 30 jours, ancien à 31 | à 30 jours : pas encore ancien ; à 31 jours : ancien | Réussi |
| CTB-10 | US-10 | A07, A07B | Écarts sans explication : aucune facture certaine ni probable | Les anomalies A07 et A07B, et elles seules | 8 écarts sans explication sur 8, 0 en trop | Réussi |
| CTB-11 | US-14 | - | Les relevés arrivent un par un | La page change à chaque relevé et reste égale aux rapports | 3 pages différentes (30 septembre 2026, 31 octobre 2026, 30 novembre 2026), 0 désaccord avec les rapports | Réussi |
| CTB-12 | US-14 | - | Le traitement est relancé sans rien de neuf | Aucun fichier ne change, à l'octet près | 8 fichiers comparés, 0 changé | Réussi |
| CTB-13 | US-01 | - | Un quatrième relevé est déposé, avec un nom de fichier qui passe avant les autres | La page passe à la nouvelle date, les résultats des trois premiers mois ne changent pas | 4 relevés, page au 31 décembre 2026, 0 désaccord ; 0 résultat modifié sur 303 | Réussi |
| CTB-14 | US-01 | - | Le relevé déposé ne donne pas sa période, un champ facultatif du camt.053 | La page prend la dernière date comptable du relevé | 4 relevés, page au 11 décembre 2026, 0 désaccord | Réussi |
| CTB-15 | US-02 | CR-03 | Un relevé refusé se trouve dans le dossier | La page le dit en tête, ses autres chiffres ne bougent pas | 1 relevé refusé annoncé en tête, 0 autre chiffre modifié | Réussi |
| CTB-16 | US-14 | - | Chaque chiffre de la page est faussé exprès | Le contrôle les signale tous, et signale un chiffre ajouté sans marque | 70 chiffres faussés vus sur 70, 9 tableaux faussés vus sur 9, 1 chiffre sans marque vu | Réussi |
| CTB-17 | US-14 | - | La page est ouverte sans réseau | Un seul fichier, ni script, ni image, ni adresse extérieure | 126 Ko, 0 dépendance extérieure | Réussi |
| CTB-18 | US-11 | CC-01 | La facture d'un tiers est payée par un autre tiers connu | Facture lettrée comme avant, paiement signalé CC-01 avec le numéro de l'autre fiche | facture du tiers T0039 réglée (RG-02), signalée CC-01 : compte du tiers T0001 | Réussi |
| CTB-19 | US-07, US-11, US-12 | A01, A05, A06 | La consigne écrite sur chaque ligne de la file de travail | Pas de relance si le solde est arrivé, la conformité d'abord si le KYC est en cause, le compte à faire confirmer s'il diffère | 3 lignes sans rien à faire, 6 relances, 10 pour la conformité, 12 comptes à faire confirmer | Réussi |
