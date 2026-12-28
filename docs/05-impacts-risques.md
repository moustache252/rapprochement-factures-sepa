# 5. Analyse d'impact, risques et dépendances

## 5.1 Analyse d'impact

Ce que le processus cible change, domaine par domaine.

| Domaine | Ce qui change | Qui est touché | Ampleur |
| --- | --- | --- | --- |
| Facturation | La référence RF doit figurer sur chaque facture, lisible et facile à recopier | Facturation, clients | Faible : la référence existe déjà dans les données |
| Paiements | Le relevé n'est plus téléchargé ni envoyé par e-mail ; il est déposé et contrôlé | Trésorerie | Moyenne : une habitude quotidienne disparaît |
| Paiements | Le lettrage courant n'est plus fait à la main | Gestionnaires | Forte : le travail passe de la saisie au traitement des exceptions |
| Référentiel tiers | Le référentiel devient une source lue chaque jour ; ses défauts deviennent visibles | Responsable du référentiel | Forte : dix fiches à corriger dès le premier traitement |
| Conformité | Les paiements des tiers au KYC expiré ou bloqué arrivent dans une file dédiée | Conformité | Moyenne : nouvelle tâche, volume faible |
| Pilotage | Indicateurs, bouclage et balance âgée produits à chaque traitement | Responsable financier | Faible : un document en plus, aucun en moins |
| Système d'information | Trois interfaces en lecture : relevé XML, factures CSV, API du référentiel | Équipe de développement, exploitation | Moyenne |

Impacts transverses à surveiller :

- **Facturation vers paiements.** Le taux de rapprochement automatique dépend de l'usage de la référence par les clients. Un modèle de facture qui la met en avant est le levier le moins cher.
- **Référentiel vers paiements.** Un IBAN faux dans le référentiel (Q01) fait échouer la règle RG-04 et déclenche un signalement A05 sur chaque paiement du tiers. Corriger le référentiel réduit la file de travail.
- **Conformité vers paiements.** Une revue KYC en retard (Q03) finit en statut expiré, donc en paiements retenus (A06). Traiter Q03 à temps évite de retenir des paiements.

## 5.2 Risques

Probabilité et gravité notées de 1 (faible) à 3 (forte).

| N° | Risque | Prob. | Grav. | Réponse |
| --- | --- | :---: | :---: | --- |
| R1 | Un paiement est lettré sur la mauvaise facture | 1 | 3 | Lettrage automatique seulement sur référence et montant exacts ; RG-04 reste une proposition ; cas de test CT-07 à CT-12 |
| R2 | Un relevé est chargé deux fois, ou un relevé manque | 2 | 3 | Contrôles CR-02 et CR-04 ; cas de test CT-03 et CT-06 |
| R3 | La file de travail grossit plus vite qu'elle n'est traitée | 2 | 2 | Indicateur du nombre de lignes en attente ; action attendue écrite sur chaque ligne ; point hebdomadaire les deux premiers mois |
| R4 | Les gestionnaires continuent à tenir le fichier Excel en parallèle | 2 | 2 | Formation sur leurs propres dossiers ; date d'arrêt du fichier annoncée ; un mois de double tenue, pas plus |
| R5 | La conformité retient des paiements trop longtemps | 2 | 2 | Délai de décision convenu avec la conformité ; ancienneté affichée dans la file |
| R6 | L'API du référentiel est indisponible le matin du traitement | 1 | 2 | Le moteur accepte aussi un fichier de la veille ; le traitement est rejouable |
| R7 | Le format du relevé change (nouvelle version du camt.053) | 1 | 2 | Contrôle CR-01 : un format inattendu est rejeté, pas mal lu |

## 5.3 Dépendances

| N° | Dépendance | Dépend de | Bloque |
| --- | --- | --- | --- |
| D1 | Mise à disposition quotidienne du relevé camt.053 par la banque | Trésorerie, banque | US-01 |
| D2 | API du référentiel tiers en lecture | Responsable du référentiel | US-16, puis US-11 à US-13 |
| D3 | Export des factures émises avec la référence RF | Outil de facturation | US-03 |
| D4 | Validation des règles A06 et Q03 | Conformité | US-12, US-13 |
| D5 | Délai de décision de la conformité sur un paiement retenu | Conformité | Mise en service |

Dépendances entre stories : voir la ligne « Dépend de » de chaque story dans le [backlog](04-backlog.md).

## 5.4 Ordre de livraison proposé

| Sprint | Contenu | Ce que l'utilisateur obtient |
| --- | --- | --- |
| 1 | US-01, US-02, US-03, US-16 | Les relevés sont contrôlés ; les paiements à référence structurée sont rapprochés |
| 2 | US-04, US-07, US-08, US-10, US-14 | Le libellé est lu ; partiels, trop-perçus, doublons et non identifiés ont un motif ; premiers indicateurs |
| 3 | US-05, US-06, US-09, US-11, US-12 | Paiements groupés, propositions, facture probable, signalements |
| 4 | US-13, US-15, recette utilisateur | Qualité du référentiel, balance âgée, recette complète |
