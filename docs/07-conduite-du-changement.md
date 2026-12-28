# 7. Conduite du changement

## 7.1 Ce qui change pour chacun

| Qui | Avant | Après | Ce qu'il peut craindre |
| --- | --- | --- | --- |
| Gestionnaires (2) | Recopient et lettrent chaque ligne | Traitent une file de lignes à décision | « La machine va se tromper et ce sera ma faute » ; « mon poste disparaît » |
| Trésorier | Télécharge et envoie le relevé | Dépose le relevé ; est alerté s'il est rejeté | Être dérangé pour un rejet qu'il ne comprend pas |
| Conformité | Ne voit pas les paiements | Reçoit les paiements des tiers à risque | Une charge en plus, sans délai convenu |
| Responsable du référentiel | Corrige quand on lui signale | Reçoit la liste des défauts à chaque traitement | Voir ses données jugées |
| Responsable financier | Découvre les écarts à la clôture | Lit les indicateurs à chaque traitement | Des chiffres qu'il ne sait pas relier à la comptabilité |

## 7.2 Messages clés

- Le moteur ne lettre que ce qui est certain : une référence juste et un montant exact. Tout le reste passe par un gestionnaire.
- Sur le jeu de données, 294 lignes étaient traitées à la main ; il en reste 66 qui demandent une décision, chacune avec son motif et son action.
- Chaque ligne de la file dit pourquoi elle est là. Personne n'a à deviner.
- Un paiement retenu par la conformité n'est pas un paiement perdu : il est relié à sa facture et attend une décision.

## 7.3 Plan de communication

| Quand | Pour qui | Quoi | Par qui | Support |
| --- | --- | --- | --- | --- |
| Lancement | Toutes les équipes | Pourquoi ce projet, ce qui change, le calendrier | Responsable financier | Réunion de 30 minutes |
| Fin de chaque sprint | Utilisateurs clés | Démonstration sur des relevés réels | Business Analyst | Démonstration de 30 minutes |
| Deux semaines avant la mise en service | Gestionnaires, conformité | Formation | Business Analyst | Atelier, voir 7.4 |
| Mise en service | Toutes les équipes | Date d'arrêt du fichier Excel ; à qui s'adresser | Product Owner | Note d'une page |
| Chaque semaine, deux mois | Sponsor, Product Owner | Avancement, voir 7.6 | Business Analyst | Tableau d'une page |

## 7.4 Formation

Deux ateliers, sur les dossiers des participants, pas sur des exemples inventés.

| Atelier | Public | Durée | Objectif | Exercice |
| --- | --- | --- | --- | --- |
| Traiter la file de travail | Gestionnaires | 2 heures | Savoir quoi faire de chaque motif | 20 lignes réelles : un partiel, un trop-perçu, un doublon, une référence fausse, un non identifié, une proposition |
| Paiements retenus et revues en retard | Conformité | 1 heure | Lire la file, décider, faire lever la retenue | Les paiements A06 et les fiches Q03 du mois |

Support remis aux gestionnaires : la fiche réflexe ci-dessous.

## 7.5 Fiche réflexe du gestionnaire

Une ligne de la file = un motif = une action.

| Motif | Ce que cela veut dire | Ce que je fais |
| --- | --- | --- |
| RG-04 Proposition | Pas de référence, mais le compte et le montant désignent une seule facture | Je vérifie le tiers et le montant ; je valide ou je refuse |
| A01 Paiement partiel | Le client a payé moins que le reste dû | Je relance pour le solde ; la facture reste ouverte. Si la ligne dit « Aucune », le solde est déjà arrivé |
| A02 Trop-perçu | Le client a payé plus que le reste dû | Je propose au client un remboursement ou une imputation sur une autre facture |
| A03 Doublon | La facture était déjà soldée | Je fais rembourser le second paiement |
| A04 Référence fausse | La référence ne mène à aucune facture | Je regarde la facture probable ; si elle est évidente, je lettre ; sinon j'écris au client |
| A07 Non identifié | Ni référence, ni compte connu | Je cherche le payeur ; sans réponse sous le délai convenu, compte d'attente |
| A07B Tiers identifié | Je sais qui paie, pas quoi | Je demande au tiers ce que règle ce paiement (souvent un acompte) |
| A08 Groupé, mauvaise somme | Plusieurs factures citées, le total ne tombe pas | Je répartis avec le tiers |
| + A05 Autre compte | Le paiement vient d'un compte inconnu pour ce tiers | Je fais confirmer le compte ; je demande la mise à jour du référentiel |
| + A06 Conformité | Le KYC du tiers est expiré ou bloqué | Je ne fais rien : la ligne est dans la file de la conformité |

## 7.6 Reporting d'avancement

Un tableau d'une page, chaque semaine, pour le sponsor et le Product Owner.

| Rubrique | Contenu |
| --- | --- |
| Avancement | Stories terminées sur stories prévues dans le sprint ; points livrés |
| Recette | Cas réussis sur cas prévus ; anomalies ouvertes, par gravité |
| Risques | Les risques dont la note a changé ([analyse des risques](05-impacts-risques.md)) |
| Décisions attendues | Ce qui bloque, qui doit trancher, pour quand |
| Après la mise en service | Part rapprochée automatiquement ; lignes en attente et ancienneté de la plus vieille ; paiements retenus par la conformité ; défauts du référentiel restant à corriger |

## 7.7 Mesurer l'adoption

| Indicateur | Source | Signal d'alerte |
| --- | --- | --- |
| Lignes de la file traitées dans la semaine | File de travail | La file grossit deux semaines de suite |
| Ancienneté de la plus vieille ligne | File de travail | Plus de 15 jours |
| Fichier Excel encore tenu | Question directe aux gestionnaires | Oui, un mois après la mise en service |
| Défauts du référentiel corrigés | Contrôles Q01 à Q04 | Le nombre ne baisse pas |
| Lettrages automatiques contestés | Comptabilité clients | Un seul suffit à rouvrir la règle concernée |
