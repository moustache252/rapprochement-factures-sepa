-- Contrôles de concordance (CC) : le payeur lu sur le relevé est-il bien le tiers que décrit le référentiel ?
-- Ils portent sur tous les encaissements, y compris ceux que le moteur a rapprochés.
-- Ils signalent, ils ne bloquent rien : le résultat et le lettrage d'une écriture ne changent pas.
-- Les règles sont décrites dans docs/03-specifications.md, section 3.8.

DELETE FROM concordance;
DELETE FROM rattachement;

-- ---------------------------------------------------------------------------
-- 1. Rattacher chaque encaissement à un tiers : par la facture reliée, sinon par le compte, sinon par le nom.
--    Quand deux fiches conviennent (doublon Q02), la première est retenue.
-- ---------------------------------------------------------------------------
INSERT INTO rattachement (paiement_id, tiers_id, par)
SELECT l.paiement_id, MIN(f.tiers_id), 'facture'
FROM lien l
JOIN facture f ON f.facture_id = l.facture_id
GROUP BY l.paiement_id;

INSERT INTO rattachement (paiement_id, tiers_id, par)
SELECT p.paiement_id, MIN(t.tiers_id), 'compte'
FROM paiement p
JOIN tiers t ON t.iban = p.payeur_iban
WHERE p.sens = 'CRDT'
  AND p.payeur_iban <> ''
  AND p.paiement_id NOT IN (SELECT paiement_id FROM rattachement)
GROUP BY p.paiement_id;

INSERT INTO rattachement (paiement_id, tiers_id, par)
SELECT p.paiement_id, MIN(t.tiers_id), 'nom'
FROM paiement p
JOIN nom_compare np ON np.nom = p.payeur_nom
JOIN nom_compare nt ON nt.cle = np.cle
JOIN tiers t ON t.raison_sociale = nt.nom
WHERE p.sens = 'CRDT'
  AND p.paiement_id NOT IN (SELECT paiement_id FROM rattachement)
GROUP BY p.paiement_id;

-- ---------------------------------------------------------------------------
-- 2. Comparer le nom et le compte du payeur à la fiche du tiers.
--    Une donnée absente du relevé ne se compare pas : elle ne compte pas comme un désaccord.
--      nom et compte justes                                    -> rien à signaler
--      un seul des deux est juste, ou compte d'un autre tiers  -> CC-01
--      ni l'un ni l'autre, et compte absent du référentiel     -> CC-02
-- ---------------------------------------------------------------------------
INSERT INTO concordance (paiement_id, tiers_id, code, nom_concorde, compte_concorde, detail)
WITH lu AS (
  SELECT p.paiement_id, p.payeur_nom, p.payeur_iban, t.tiers_id, t.raison_sociale, t.iban, t.iban_valide,
         np.cle = nt.cle AS meme_nom,
         p.payeur_iban = t.iban AS meme_compte,
         (SELECT MIN(x.tiers_id) FROM tiers x WHERE x.iban = p.payeur_iban AND x.tiers_id IS NOT t.tiers_id) AS autre_tiers
  FROM paiement p
  LEFT JOIN rattachement r ON r.paiement_id = p.paiement_id
  LEFT JOIN tiers t ON t.tiers_id = r.tiers_id
  LEFT JOIN nom_compare np ON np.nom = p.payeur_nom
  LEFT JOIN nom_compare nt ON nt.nom = t.raison_sociale
  WHERE p.sens = 'CRDT'
),
compare AS (
  SELECT lu.*,
         COALESCE(meme_nom, CASE WHEN payeur_nom IS NULL THEN meme_compte END, 0) AS nom_ok,
         COALESCE(meme_compte, CASE WHEN payeur_iban IS NULL THEN meme_nom END, 0) AS compte_ok
  FROM lu
)
SELECT paiement_id, tiers_id,
       CASE WHEN nom_ok = 1 OR compte_ok = 1 OR autre_tiers IS NOT NULL THEN 'CC-01' ELSE 'CC-02' END,
       nom_ok, compte_ok,
       CASE WHEN nom_ok = 1 THEN 'Nom juste, compte différent. Payé depuis ' || payeur_iban || ' ; la fiche porte ' || COALESCE(NULLIF(iban, ''), 'aucun compte')
                                 || CASE WHEN iban_valide = 0 AND iban <> '' THEN ', dont la clé de contrôle est fausse' ELSE '' END
            WHEN compte_ok = 1 THEN 'Compte juste, nom différent. Le relevé dit « ' || payeur_nom || ' »'
            WHEN autre_tiers IS NOT NULL THEN 'Payé par « ' || COALESCE(payeur_nom, 'nom absent') || ' » depuis le compte d''un autre tiers, ' || autre_tiers
            ELSE 'Payé par « ' || COALESCE(payeur_nom, 'nom absent') || ' » depuis ' || COALESCE(payeur_iban, 'un compte non indiqué') END
FROM compare
WHERE NOT (nom_ok = 1 AND compte_ok = 1);
