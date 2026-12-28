-- Contrôles de qualité du référentiel tiers (gouvernance des données).
-- Ils ne dépendent pas des paiements : ils se lancent dès que le référentiel est chargé.

DELETE FROM qualite_referentiel;

-- Q01 : l'IBAN ne passe pas le contrôle de sa clé (modulo 97)
INSERT INTO qualite_referentiel (tiers_id, code, detail)
SELECT tiers_id, 'Q01', 'IBAN enregistré : ' || iban
FROM tiers
WHERE iban_valide = 0;

-- Q02 : le même IBAN est porté par plusieurs fiches
INSERT INTO qualite_referentiel (tiers_id, code, detail)
SELECT a.tiers_id, 'Q02', 'Même IBAN que ' || group_concat(b.tiers_id || ' (' || b.raison_sociale || ')', ', ')
FROM tiers a
JOIN tiers b ON b.iban = a.iban AND b.tiers_id <> a.tiers_id
WHERE a.iban <> ''
GROUP BY a.tiers_id;

-- Q03 : la date de la prochaine revue KYC est passée, et le statut est resté « valide »
INSERT INTO qualite_referentiel (tiers_id, code, detail)
SELECT tiers_id, 'Q03',
       'Revue prévue le ' || date_prochaine_revue || ', en retard de '
         || CAST(julianday((SELECT valeur FROM parametre WHERE cle = 'date_arrete')) - julianday(date_prochaine_revue) AS INTEGER) || ' jours'
FROM tiers
WHERE statut_kyc = 'valide'
  AND date_prochaine_revue < (SELECT valeur FROM parametre WHERE cle = 'date_arrete');

-- Q04 : BIC manquant
INSERT INTO qualite_referentiel (tiers_id, code, detail)
SELECT tiers_id, 'Q04', 'Pays ' || pays
FROM tiers
WHERE bic IS NULL OR bic = '';
