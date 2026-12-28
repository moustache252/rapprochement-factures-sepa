-- Vues de pilotage : ce que lisent le gestionnaire, la conformité et le responsable financier.

-- État de chaque facture à la date d'arrêté
DROP VIEW IF EXISTS v_facture_etat;
CREATE VIEW v_facture_etat AS
WITH affecte AS (
  SELECT facture_id,
         SUM(CASE WHEN mode = 'automatique' THEN montant_affecte_cents ELSE 0 END) AS recu_cents,
         SUM(CASE WHEN mode = 'proposition' THEN montant_affecte_cents ELSE 0 END) AS propose_cents,
         SUM(CASE WHEN mode = 'retenu_conformite' THEN montant_affecte_cents ELSE 0 END) AS retenu_cents
  FROM rapprochement
  GROUP BY facture_id
),
base AS (
  SELECT f.facture_id, f.tiers_id, t.raison_sociale, f.date_emission, f.date_echeance, f.montant_cents,
         COALESCE(a.recu_cents, 0) AS recu_cents,
         COALESCE(a.propose_cents, 0) AS propose_cents,
         COALESCE(a.retenu_cents, 0) AS retenu_cents,
         f.montant_cents - COALESCE(a.recu_cents, 0) AS reste_cents,
         CAST(julianday((SELECT valeur FROM parametre WHERE cle = 'date_arrete')) - julianday(f.date_echeance) AS INTEGER) AS jours_retard
  FROM facture f
  JOIN tiers t ON t.tiers_id = f.tiers_id
  LEFT JOIN affecte a ON a.facture_id = f.facture_id
)
SELECT *,
       CASE WHEN reste_cents = 0 THEN 'soldée'
            WHEN recu_cents > 0 THEN 'partiellement payée'
            ELSE 'ouverte' END AS etat,
       CASE WHEN reste_cents = 0 THEN NULL
            WHEN jours_retard <= 0 THEN 'non échue'
            WHEN jours_retard <= 30 THEN '1 à 30 jours'
            WHEN jours_retard <= 60 THEN '31 à 60 jours'
            ELSE 'plus de 60 jours' END AS tranche_retard
FROM base;

-- Balance âgée : le reste dû par tranche de retard
DROP VIEW IF EXISTS v_balance_agee;
CREATE VIEW v_balance_agee AS
SELECT tranche_retard,
       COUNT(*) AS nb_factures,
       SUM(reste_cents) AS reste_cents,
       SUM(propose_cents) AS dont_propose_cents,
       SUM(retenu_cents) AS dont_retenu_cents
FROM v_facture_etat
WHERE reste_cents > 0
GROUP BY tranche_retard;

-- File de travail : tout ce qui demande une action humaine, une ligne par écriture
DROP VIEW IF EXISTS v_file_de_travail;
CREATE VIEW v_file_de_travail AS
SELECT p.paiement_id, p.date_comptable, p.montant_cents, p.payeur_nom, p.payeur_iban,
       COALESCE(p.reference_structuree, p.libelle) AS reference_ou_libelle,
       r.code,
       m.libelle AS motif,
       (SELECT group_concat(s.code, ' + ') FROM signalement s WHERE s.paiement_id = p.paiement_id) AS signalements,
       CASE WHEN EXISTS (SELECT 1 FROM signalement s WHERE s.paiement_id = p.paiement_id AND s.code = 'A06') THEN 'Conformité'
            ELSE 'Comptabilité clients' END AS equipe,
       r.detail,
       (SELECT group_concat(s.detail, ' | ') FROM signalement s WHERE s.paiement_id = p.paiement_id) AS detail_signalements,
       m.action
FROM paiement p
JOIN resultat r ON r.paiement_id = p.paiement_id
JOIN motif m ON m.code = r.code
WHERE m.famille IN ('Anomalie', 'Proposition')
   OR EXISTS (SELECT 1 FROM signalement s WHERE s.paiement_id = p.paiement_id);

-- Indicateurs par résultat, sur les encaissements (écritures au crédit)
DROP VIEW IF EXISTS v_indicateurs;
CREATE VIEW v_indicateurs AS
SELECT m.famille, r.code, m.libelle,
       COUNT(*) AS nb_ecritures,
       SUM(p.montant_cents) AS montant_cents,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM paiement WHERE sens = 'CRDT'), 1) AS part_nombre,
       ROUND(100.0 * SUM(p.montant_cents) / (SELECT SUM(montant_cents) FROM paiement WHERE sens = 'CRDT'), 1) AS part_montant
FROM paiement p
JOIN resultat r ON r.paiement_id = p.paiement_id
JOIN motif m ON m.code = r.code
WHERE p.sens = 'CRDT'
GROUP BY m.famille, r.code, m.libelle;

-- Contrôle de bouclage : chaque euro encaissé est soit lettré, soit proposé, soit retenu par la conformité, soit en attente
DROP VIEW IF EXISTS v_bouclage;
CREATE VIEW v_bouclage AS
SELECT (SELECT SUM(montant_cents) FROM paiement WHERE sens = 'CRDT') AS encaisse_cents,
       (SELECT COALESCE(SUM(montant_affecte_cents), 0) FROM rapprochement WHERE mode = 'automatique') AS affecte_cents,
       (SELECT COALESCE(SUM(montant_affecte_cents), 0) FROM rapprochement WHERE mode = 'proposition') AS propose_cents,
       (SELECT COALESCE(SUM(montant_affecte_cents), 0) FROM rapprochement WHERE mode = 'retenu_conformite') AS retenu_cents,
       (SELECT SUM(montant_cents) FROM paiement WHERE sens = 'CRDT')
         - (SELECT COALESCE(SUM(montant_affecte_cents), 0) FROM rapprochement) AS en_attente_cents;
