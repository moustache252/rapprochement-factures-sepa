# Rapport de recette

> Fichier produit par `python executer.py`. Chaque ligne est un cas de `recette/cas-de-test.csv`, rejoué sur le jeu de données.

**28 cas réussis sur 28.**

| Cas | User story | Règle | Situation | Résultat attendu | Résultat obtenu | Statut |
| --- | --- | --- | --- | --- | --- | --- |
| CT-01 | US-01 | - | Les trois relevés du trimestre sont chargés | 3 relevés, toutes les écritures présentes | 3 relevés, 303 écritures sur 303 | Réussi |
| CT-02 | US-01 | HORS | Les écritures au débit (frais bancaires) sortent du périmètre | Résultat HORS, aucune affectation | 9 sur 9 en HORS | Réussi |
| CT-03 | US-02 | - | Le même relevé est présenté une seconde fois | Relevé rejeté, aucune écriture en double | second passage : REJETÉ, relevé FICT-STMT-202609 déjà chargé ; 30 écritures en base | Réussi |
| CT-04 | US-02 | - | Un relevé dont le solde de clôture ne retombe pas | Relevé rejeté, aucune de ses écritures chargée | REJETÉ, soldes incohérents : ouverture + mouvements = 203017.55, clôture annoncée = 1.00 ; 0 écriture en base | Réussi |
| CT-05 | US-02 | - | Un fichier XML qui n'est pas un camt.053 | Fichier rejeté | REJETÉ, format inattendu : le fichier n'est pas un camt.053.001.02 | Réussi |
| CT-06 | US-02 | - | Un relevé manque dans la série (octobre absent) | Le relevé suivant est rejeté : rupture de chaîne | REJETÉ, rupture de chaîne : le solde d'ouverture ne reprend pas la clôture du relevé FICT-STMT-202609 | Réussi |
| CT-07 | US-03 | RG-01 | Référence structurée et montant exacts | Facture soldée automatiquement | 190 sur 190 en RG-01 | Réussi |
| CT-08 | US-03 | - | Clés de contrôle : IBAN et référence RF d'exemples publics | Les exemples justes passent, les exemples faux échouent | exemples justes acceptés : oui ; exemples faux refusés : oui ; deux numéros lus dans un libellé : oui | Réussi |
| CT-09 | US-04 | RG-02 | Numéro de facture écrit dans le libellé, sous six formes | Facture soldée automatiquement | 50 sur 50 en RG-02 | Réussi |
| CT-10 | US-05 | RG-03 | Un virement règle plusieurs factures, somme exacte | Toutes les factures citées sont soldées | 8 sur 8 en RG-03 | Réussi |
| CT-11 | US-05 | A08 | Un virement cite plusieurs factures, somme différente | Anomalie A08, rien n'est affecté | 1 sur 1 en A08 | Réussi |
| CT-12 | US-06 | RG-04 | Aucune référence, IBAN du tiers, montant d'une seule facture ouverte | Proposition RG-04, la facture reste ouverte tant qu'elle n'est pas validée | 12 propositions sur 12, 12 sur la bonne facture, 12 factures encore ouvertes | Réussi |
| CT-13 | US-07 | A01 | Paiement inférieur au reste dû | Anomalie A01, le paiement est affecté, la facture reste partiellement payée | 9 sur 9 en A01 | Réussi |
| CT-14 | US-07 | A01 | Un paiement partiel puis le solde | Premier paiement A01, second RG-01, facture soldée | 6 paiements conformes sur 6, 3 factures soldées sur 3 | Réussi |
| CT-15 | US-07 | A02 | Paiement supérieur au reste dû | Anomalie A02, seul le reste dû est affecté, la facture est soldée | 4 sur 4 en A02, 4 affectées au reste dû exact | Réussi |
| CT-16 | US-08 | A03 | Une facture payée deux fois | Premier paiement rapproché, second en A03 sans affectation | 5 premiers paiements rapprochés, 5 seconds en A03 sur 5, 0 affectation | Réussi |
| CT-17 | US-09 | A04 | Référence qui ne mène à aucune facture | Anomalie A04 | 7 sur 7 en A04 | Réussi |
| CT-18 | US-09 | A04 | La file propose la facture probable | La facture réellement visée est proposée dans le détail | 7 factures probables justes sur 7 ; 1 référence RF à la clé fausse détectée | Réussi |
| CT-19 | US-10 | A07 | Ni référence, ni IBAN connu | Anomalie A07 | 5 sur 5 en A07 | Réussi |
| CT-20 | US-10 | A07B | IBAN d'un tiers, aucune facture de ce montant | Anomalie A07B | 3 sur 3 en A07B | Réussi |
| CT-21 | US-11 | A05 | Bonne référence, paiement venu d'un autre compte | Rapproché et signalé A05 | 12 signalées sur 12, dont 11 rapprochées automatiquement | Réussi |
| CT-22 | US-12 | A06 | Paiement d'un tiers au KYC expiré ou bloqué | Signalé A06, placé dans la file de la conformité, non lettré avant validation  | 10 signalées sur 10, 10 dans la file de la conformité, 0 lettrée avant validation ; 8 paiements de tiers « en_revue », 0 signalé | Réussi |
| CT-23 | US-13 | Q01-Q04 | Défauts du référentiel : IBAN invalide, doublon, revue dépassée, BIC manquant | Les dix défauts injectés sont trouvés, et aucun autre | 10 défauts trouvés sur 10, 0 en trop | Réussi |
| CT-24 | US-14 | - | Bouclage des montants | Encaissé = lettré + proposé + retenu par la conformité + en attente, au centime | écart de 0,00 EUR sur 1143113,61 EUR encaissés | Réussi |
| CT-25 | US-15 | - | Balance âgée | Chaque facture non soldée est dans une tranche  | total des tranches 522462,33 EUR, reste dû 522462,33 EUR, 0 facture sans tranche | Réussi |
| CT-26 | US-16 | - | Le référentiel est lu par l'API REST au lieu du fichier | Même base, mêmes résultats qu'avec le fichier | 60 tiers lus par GET /tiers ; résultats identiques : oui | Réussi |
| CT-27 | - | - | Non-régression sur tout le jeu de données | Chaque écriture obtient le résultat et les signalements attendus | 303 écritures conformes sur 303 | Réussi |
| CT-28 | US-06 | A07B | Aucune référence, IBAN du tiers, deux factures ouvertes du même montant | Aucune proposition : anomalie A07B | résultat A07B pour le tiers T0001, 0 facture proposée | Réussi |
