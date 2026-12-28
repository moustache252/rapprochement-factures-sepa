-- Moteur de rapprochement : applique les règles de gestion dans l'ordre.
-- Une écriture reçoit un seul résultat ; dès qu'elle en a un, les étapes suivantes ne la regardent plus.
-- Les règles sont décrites dans docs/03-specifications.md.

DELETE FROM signalement;
DELETE FROM facture_probable;
DELETE FROM lien;
DELETE FROM rapprochement;
DELETE FROM resultat;

-- Chaque référence lue, reliée à sa facture quand elle existe.
--   référence structurée : la clé RF doit être juste, puis égalité avec facture.reference_rf
--   numéro lu dans le libellé : égalité avec facture.facture_id
DROP VIEW IF EXISTS v_reference;
CREATE VIEW v_reference AS
SELECT r.paiement_id, r.reference_lue, r.source, r.cle_valide,
       COALESCE(f1.facture_id, f2.facture_id) AS facture_id
FROM paiement_reference r
LEFT JOIN facture f1 ON r.source = 'structuree' AND r.cle_valide = 1 AND f1.reference_rf = r.reference_lue
LEFT JOIN facture f2 ON r.source = 'libelle' AND f2.facture_id = r.reference_lue;

-- Les factures existantes citées par une écriture (rang 1 = référence structurée, 2 = libellé)
DROP TABLE IF EXISTS t_candidat;
CREATE TEMP TABLE t_candidat AS
SELECT paiement_id, facture_id, MIN(CASE source WHEN 'structuree' THEN 1 ELSE 2 END) AS rang
FROM v_reference
WHERE facture_id IS NOT NULL
GROUP BY paiement_id, facture_id;

-- ---------------------------------------------------------------------------
-- Étape 0. Hors périmètre : les écritures au débit
-- ---------------------------------------------------------------------------
INSERT INTO resultat (paiement_id, code, detail)
SELECT paiement_id, 'HORS', libelle
FROM paiement
WHERE sens = 'DBIT';

-- ---------------------------------------------------------------------------
-- Étape 1. RG-03, paiement groupé : l'écriture cite au moins deux factures.
--          Montant = somme des factures -> rapproché. Sinon anomalie A08.
-- ---------------------------------------------------------------------------
INSERT INTO resultat (paiement_id, code, detail)
SELECT p.paiement_id,
       CASE WHEN p.montant_cents = SUM(f.montant_cents) THEN 'RG-03' ELSE 'A08' END,
       COUNT(*) || ' factures citées (' || group_concat(f.facture_id, ', ') || '), total '
         || printf('%.2f', SUM(f.montant_cents) / 100.0) || ' EUR, reçu ' || printf('%.2f', p.montant_cents / 100.0) || ' EUR'
FROM paiement p
JOIN t_candidat c ON c.paiement_id = p.paiement_id
JOIN facture f ON f.facture_id = c.facture_id
WHERE p.sens = 'CRDT'
GROUP BY p.paiement_id
HAVING COUNT(*) >= 2;

INSERT INTO rapprochement (paiement_id, facture_id, montant_affecte_cents, mode)
SELECT c.paiement_id, c.facture_id, f.montant_cents, 'automatique'
FROM t_candidat c
JOIN resultat r ON r.paiement_id = c.paiement_id AND r.code = 'RG-03'
JOIN facture f ON f.facture_id = c.facture_id;

INSERT INTO lien (paiement_id, facture_id)
SELECT c.paiement_id, c.facture_id
FROM t_candidat c
JOIN resultat r ON r.paiement_id = c.paiement_id AND r.code IN ('RG-03', 'A08');

-- ---------------------------------------------------------------------------
-- Étape 2. RG-01 et RG-02 : l'écriture cite une seule facture.
--   On compare le montant à ce qui reste dû au moment du paiement :
--   deja_recu = ce que la facture a déjà reçu (paiements groupés + paiements plus anciens).
--     déjà soldée           -> A03 doublon, rien n'est affecté
--     reçu < reste dû       -> A01 paiement partiel, tout le paiement est affecté
--     reçu = reste dû       -> RG-01 (référence structurée) ou RG-02 (libellé)
--     reçu > reste dû       -> A02 trop-perçu, seul le reste dû est affecté
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS t_mono;
CREATE TEMP TABLE t_mono AS
WITH mono AS (
  SELECT p.paiement_id, p.date_comptable, p.montant_cents, c.facture_id, c.rang, f.montant_cents AS du_cents
  FROM paiement p
  JOIN t_candidat c ON c.paiement_id = p.paiement_id
  JOIN facture f ON f.facture_id = c.facture_id
  WHERE p.sens = 'CRDT'
    AND p.paiement_id NOT IN (SELECT paiement_id FROM resultat)
)
SELECT m.*,
       COALESCE((SELECT SUM(r.montant_affecte_cents) FROM rapprochement r WHERE r.facture_id = m.facture_id), 0)
     + COALESCE(SUM(m.montant_cents) OVER (PARTITION BY m.facture_id
                                           ORDER BY m.date_comptable, m.paiement_id
                                           ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS deja_recu_cents
FROM mono m;

INSERT INTO resultat (paiement_id, code, detail)
SELECT paiement_id,
       CASE WHEN deja_recu_cents >= du_cents THEN 'A03'
            WHEN deja_recu_cents + montant_cents < du_cents THEN 'A01'
            WHEN deja_recu_cents + montant_cents > du_cents THEN 'A02'
            WHEN rang = 1 THEN 'RG-01'
            ELSE 'RG-02' END,
       facture_id || ' : facturé ' || printf('%.2f', du_cents / 100.0) || ' EUR, déjà reçu '
         || printf('%.2f', deja_recu_cents / 100.0) || ' EUR, ce paiement ' || printf('%.2f', montant_cents / 100.0) || ' EUR'
FROM t_mono;

INSERT INTO rapprochement (paiement_id, facture_id, montant_affecte_cents, mode)
SELECT paiement_id, facture_id, MIN(montant_cents, du_cents - deja_recu_cents), 'automatique'
FROM t_mono
WHERE deja_recu_cents < du_cents;

INSERT INTO lien (paiement_id, facture_id)
SELECT paiement_id, facture_id FROM t_mono;

-- Ce qui reste dû sur chaque facture après les étapes 1 et 2
DROP TABLE IF EXISTS t_reste;
CREATE TEMP TABLE t_reste AS
SELECT f.facture_id, f.tiers_id,
       f.montant_cents - COALESCE((SELECT SUM(r.montant_affecte_cents) FROM rapprochement r WHERE r.facture_id = f.facture_id), 0) AS reste_cents
FROM facture f;

-- ---------------------------------------------------------------------------
-- Étape 3. A04 : l'écriture porte une référence, mais elle ne mène à aucune facture
--          (numéro inexistant, ou clé de contrôle RF fausse).
--          Le détail propose la facture probable : même IBAN que le tiers, même montant restant dû.
-- ---------------------------------------------------------------------------
INSERT INTO facture_probable (paiement_id, facture_id)
SELECT DISTINCT p.paiement_id, x.facture_id
FROM paiement p
JOIN tiers t ON t.iban = p.payeur_iban
JOIN t_reste x ON x.tiers_id = t.tiers_id AND x.reste_cents = p.montant_cents
WHERE p.sens = 'CRDT'
  AND p.paiement_id NOT IN (SELECT paiement_id FROM resultat)
  AND EXISTS (SELECT 1 FROM paiement_reference r WHERE r.paiement_id = p.paiement_id);

INSERT INTO resultat (paiement_id, code, detail)
SELECT p.paiement_id, 'A04',
       'Référence lue : '
       || (SELECT group_concat(v.reference_lue || CASE WHEN v.source = 'structuree' AND v.cle_valide = 0
                                                    THEN ' (clé de contrôle RF fausse)' ELSE ' (facture inconnue)' END, ', ')
           FROM v_reference v WHERE v.paiement_id = p.paiement_id)
       || COALESCE('. Facture probable : '
                   || (SELECT group_concat(fp.facture_id, ', ') FROM facture_probable fp WHERE fp.paiement_id = p.paiement_id),
                   '. Aucune facture probable')
FROM paiement p
WHERE p.sens = 'CRDT'
  AND p.paiement_id NOT IN (SELECT paiement_id FROM resultat)
  AND EXISTS (SELECT 1 FROM paiement_reference r WHERE r.paiement_id = p.paiement_id);

-- ---------------------------------------------------------------------------
-- Étape 4. Écritures sans aucune référence.
--   RG-04 : l'IBAN du payeur est celui d'un tiers, et une seule facture de ce tiers a ce montant restant dû
--           -> proposition, à valider par un gestionnaire (jamais lettrée automatiquement)
--   A07B  : l'IBAN est celui d'un tiers, mais aucune facture (ou plusieurs) ne correspond
--   A07   : IBAN inconnu du référentiel
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS t_sans_reference;
CREATE TEMP TABLE t_sans_reference AS
SELECT p.paiement_id,
       COUNT(DISTINCT t.tiers_id) AS nb_tiers,
       COUNT(DISTINCT x.facture_id) AS nb_factures,
       MIN(x.facture_id) AS facture_id,
       MIN(t.tiers_id) AS tiers_id
FROM paiement p
LEFT JOIN tiers t ON t.iban = p.payeur_iban
LEFT JOIN t_reste x ON x.tiers_id = t.tiers_id AND x.reste_cents = p.montant_cents
WHERE p.sens = 'CRDT'
  AND p.paiement_id NOT IN (SELECT paiement_id FROM resultat)
GROUP BY p.paiement_id;

INSERT INTO resultat (paiement_id, code, detail)
SELECT paiement_id,
       CASE WHEN nb_factures = 1 THEN 'RG-04' WHEN nb_tiers >= 1 THEN 'A07B' ELSE 'A07' END,
       CASE WHEN nb_factures = 1 THEN 'Facture proposée : ' || facture_id || ' (tiers ' || tiers_id || ', même IBAN, même montant)'
            WHEN nb_tiers >= 1 THEN 'IBAN du tiers ' || tiers_id || ' ; ' || nb_factures || ' facture ouverte de ce montant'
            ELSE 'IBAN absent du référentiel' END
FROM t_sans_reference;

INSERT INTO rapprochement (paiement_id, facture_id, montant_affecte_cents, mode)
SELECT s.paiement_id, s.facture_id, p.montant_cents, 'proposition'
FROM t_sans_reference s JOIN paiement p ON p.paiement_id = s.paiement_id
WHERE s.nb_factures = 1;

INSERT INTO lien (paiement_id, facture_id)
SELECT paiement_id, facture_id FROM t_sans_reference WHERE nb_factures = 1;

-- ---------------------------------------------------------------------------
-- Étape 5. Signalements, sur toute écriture reliée à une facture.
--   A05 : le paiement ne vient pas du compte connu du tiers (sans objet pour RG-04, qui part de l'IBAN)
--   A06 : le tiers de la facture a un statut KYC expiré ou bloqué
-- ---------------------------------------------------------------------------
INSERT OR IGNORE INTO signalement (paiement_id, code, detail)
SELECT l.paiement_id, 'A05',
       'Payé depuis ' || p.payeur_iban || ' (' || p.payeur_nom || ') ; compte connu de ' || t.tiers_id || ' : ' || COALESCE(NULLIF(t.iban, ''), 'aucun')
FROM lien l
JOIN paiement p ON p.paiement_id = l.paiement_id
JOIN resultat r ON r.paiement_id = l.paiement_id AND r.code <> 'RG-04'
JOIN facture f ON f.facture_id = l.facture_id
JOIN tiers t ON t.tiers_id = f.tiers_id
WHERE p.payeur_iban <> COALESCE(t.iban, '');

INSERT OR IGNORE INTO signalement (paiement_id, code, detail)
SELECT l.paiement_id, 'A06', 'Tiers ' || t.tiers_id || ' (' || t.raison_sociale || ') au statut KYC « ' || t.statut_kyc || ' »'
FROM lien l
JOIN facture f ON f.facture_id = l.facture_id
JOIN tiers t ON t.tiers_id = f.tiers_id
WHERE t.statut_kyc IN ('expire', 'bloque');

-- Un paiement signalé A06 est bien relié à sa facture, mais il n'est pas lettré :
-- l'affectation reste retenue jusqu'à la décision de la conformité.
UPDATE rapprochement
SET mode = 'retenu_conformite'
WHERE paiement_id IN (SELECT paiement_id FROM signalement WHERE code = 'A06');
