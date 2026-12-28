-- Vues du tableau de bord. Elles relisent le résultat du moteur, elles n'y changent rien.
-- Les définitions (écart, ouvert, ancien, expliqué) sont dans docs/03-specifications.md, section 3.9.

-- ---------------------------------------------------------------------------
-- Un écart = une ligne de la file de travail, avec son âge, son statut et la personne qui doit agir.
--   cause     : le motif d'anomalie ou de proposition ; pour un paiement rapproché mais signalé, le signalement
--   statut, action : ceux de la file de travail, sans rien y changer
--   explique  : 1 si le moteur sait nommer la facture concernée, certaine ou probable
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS v_ecart;
CREATE VIEW v_ecart AS
WITH base AS (
  SELECT w.paiement_id, w.date_comptable, w.montant_cents, w.payeur_nom, w.code AS resultat, w.signalements, w.equipe, w.statut, w.action,
         r.tiers_id,
         CASE WHEN m.famille IN ('Anomalie', 'Proposition') THEN w.code
              WHEN w.equipe = 'Conformité' THEN 'A06'
              ELSE 'A05' END AS cause,
         w.montant_cents - COALESCE((SELECT SUM(a.montant_affecte_cents) FROM rapprochement a WHERE a.paiement_id = w.paiement_id), 0) AS non_affecte_cents,
         CAST(julianday((SELECT valeur FROM parametre WHERE cle = 'date_arrete')) - julianday(w.date_comptable) AS INTEGER) AS age_jours,
         EXISTS (SELECT 1 FROM lien l WHERE l.paiement_id = w.paiement_id)
           OR EXISTS (SELECT 1 FROM facture_probable x WHERE x.paiement_id = w.paiement_id) AS explique
  FROM v_file_de_travail w
  JOIN motif m ON m.code = w.code
  LEFT JOIN rattachement r ON r.paiement_id = w.paiement_id
)
SELECT b.*, c.famille, c.libelle AS cause_libelle, t.raison_sociale,
       b.statut = 'ouvert' AND b.age_jours > (SELECT CAST(valeur AS INTEGER) FROM parametre WHERE cle = 'seuil_anciennete_jours') AS ancien,
       substr(b.date_comptable, 1, 7) = substr((SELECT valeur FROM parametre WHERE cle = 'date_arrete'), 1, 7) AS du_mois
FROM base b
JOIN motif c ON c.code = b.cause
LEFT JOIN tiers t ON t.tiers_id = b.tiers_id;

-- Les écarts par cause
DROP VIEW IF EXISTS v_ecarts_par_cause;
CREATE VIEW v_ecarts_par_cause AS
SELECT famille, cause, cause_libelle,
       COUNT(*) AS nb,
       SUM(statut = 'ouvert') AS nb_ouverts,
       SUM(montant_cents) AS montant_cents,
       SUM(non_affecte_cents) AS non_affecte_cents
FROM v_ecart
GROUP BY famille, cause, cause_libelle;

-- Les écarts encore ouverts, par tiers. Un payeur non identifié n'a pas de tiers : il n'est pas dans cette vue.
DROP VIEW IF EXISTS v_ecarts_par_tiers;
CREATE VIEW v_ecarts_par_tiers AS
SELECT e.tiers_id, e.raison_sociale,
       COUNT(*) AS nb_ouverts,
       SUM(e.montant_cents) AS montant_cents,
       (SELECT group_concat(x.libelle, ' ; ')
        FROM (SELECT o.cause_libelle || ' (' || COUNT(*) || ')' AS libelle FROM v_ecart o
              WHERE o.tiers_id = e.tiers_id AND o.statut = 'ouvert'
              GROUP BY o.cause, o.cause_libelle ORDER BY COUNT(*) DESC, o.cause) x) AS causes
FROM v_ecart e
WHERE e.statut = 'ouvert' AND e.tiers_id IS NOT NULL
GROUP BY e.tiers_id, e.raison_sociale;

-- Taux de rapprochement automatique : pour chaque relevé, puis en cumul depuis le premier
DROP VIEW IF EXISTS v_taux_par_releve;
CREATE VIEW v_taux_par_releve AS
WITH par_releve AS (
  SELECT v.msg_id, v.fichier, v.date_debut, v.date_fin,
         COUNT(p.paiement_id) AS nb_encaissements,
         COALESCE(SUM(m.famille = 'Rapprochement automatique'), 0) AS nb_auto
  FROM releve v
  LEFT JOIN paiement p ON p.msg_id = v.msg_id AND p.sens = 'CRDT'
  LEFT JOIN resultat r ON r.paiement_id = p.paiement_id
  LEFT JOIN motif m ON m.code = r.code
  GROUP BY v.msg_id, v.fichier, v.date_debut, v.date_fin
),
cumul AS (
  SELECT *,
         SUM(nb_encaissements) OVER (ORDER BY date_fin, msg_id) AS cumul_encaissements,
         SUM(nb_auto) OVER (ORDER BY date_fin, msg_id) AS cumul_auto
  FROM par_releve
)
SELECT *,
       ROUND(100.0 * nb_auto / NULLIF(nb_encaissements, 0), 1) AS taux,
       ROUND(100.0 * cumul_auto / NULLIF(cumul_encaissements, 0), 1) AS taux_cumule
FROM cumul;

-- Les tiers dont les données ne concordent pas entre la facturation, les paiements et le référentiel
DROP VIEW IF EXISTS v_tiers_a_verifier;
CREATE VIEW v_tiers_a_verifier AS
WITH
-- CC-01 et CC-02 : une ligne par tiers ; sans tiers, une ligne par nom de payeur
cc AS (
  SELECT c.code, c.tiers_id, COALESCE(t.raison_sociale, p.payeur_nom, 'nom absent') AS nom, p.montant_cents,
         c.detail, COALESCE(p.payeur_nom, 'nom absent') AS payeur, COALESCE(p.payeur_iban, 'un compte non indiqué') AS compte
  FROM concordance c
  JOIN paiement p ON p.paiement_id = c.paiement_id
  LEFT JOIN tiers t ON t.tiers_id = c.tiers_id
),
-- le constat tient en une phrase par payeur, même s'il paie depuis plusieurs comptes
cc_phrase AS (
  SELECT DISTINCT code, tiers_id, nom, detail AS phrase FROM cc WHERE code = 'CC-01'
  UNION ALL
  SELECT code, tiers_id, nom, 'Payé par « ' || payeur || ' » depuis ' || group_concat(compte, ' et ')
  FROM (SELECT DISTINCT code, tiers_id, nom, payeur, compte FROM cc WHERE code = 'CC-02' ORDER BY compte)
  GROUP BY code, tiers_id, nom, payeur
),
cc_tiers AS (
  SELECT code, tiers_id, nom, COUNT(*) AS nb_paiements, SUM(montant_cents) AS montant_cents,
         (SELECT group_concat(y.phrase, '. ') FROM cc_phrase y WHERE y.code = cc.code AND y.tiers_id IS cc.tiers_id AND y.nom = cc.nom) AS detail
  FROM cc
  GROUP BY code, tiers_id, nom
),
paye AS (
  SELECT r.tiers_id, COUNT(*) AS nb_paiements, SUM(p.montant_cents) AS montant_cents
  FROM rattachement r JOIN paiement p ON p.paiement_id = r.paiement_id
  GROUP BY r.tiers_id
),
retenu AS (
  SELECT r.tiers_id, COUNT(*) AS nb_paiements, SUM(p.montant_cents) AS montant_cents
  FROM signalement s JOIN rattachement r ON r.paiement_id = s.paiement_id JOIN paiement p ON p.paiement_id = s.paiement_id
  WHERE s.code = 'A06'
  GROUP BY r.tiers_id
)
SELECT 1 AS ordre, m.code, m.libelle, c.tiers_id, c.nom, c.nb_paiements, c.montant_cents, c.detail, 'Comptabilité clients' AS equipe, m.action
FROM cc_tiers c JOIN motif m ON m.code = c.code
WHERE c.code = 'CC-01'
UNION ALL
SELECT 2, m.code, m.libelle, c.tiers_id, c.nom, c.nb_paiements, c.montant_cents, c.detail, 'Comptabilité clients',
       CASE WHEN c.tiers_id IS NULL THEN (SELECT action FROM motif WHERE code = 'A07') ELSE m.action END
FROM cc_tiers c JOIN motif m ON m.code = c.code
WHERE c.code = 'CC-02'
UNION ALL
SELECT 3, m.code, 'Fiche en double', q.tiers_id, t.raison_sociale, COALESCE(p.nb_paiements, 0), COALESCE(p.montant_cents, 0), q.detail,
       'Responsable du référentiel', m.action
FROM qualite_referentiel q
JOIN motif m ON m.code = q.code
JOIN tiers t ON t.tiers_id = q.tiers_id
LEFT JOIN paye p ON p.tiers_id = q.tiers_id
WHERE q.code = 'Q02'
UNION ALL
SELECT 4, m.code, 'KYC expiré ou bloqué', t.tiers_id, t.raison_sociale, COALESCE(p.nb_paiements, 0), COALESCE(p.montant_cents, 0),
       CASE t.statut_kyc WHEN 'expire' THEN 'Dossier KYC expiré' ELSE 'Dossier KYC bloqué' END
         || CASE WHEN p.nb_paiements IS NULL THEN '. Aucun paiement reçu à ce jour' ELSE '. Paiements retenus avant lettrage' END,
       'Conformité',
       CASE WHEN p.nb_paiements IS NULL THEN 'Revoir le dossier avant le prochain paiement' ELSE m.action END
FROM tiers t
JOIN motif m ON m.code = 'A06'
LEFT JOIN retenu p ON p.tiers_id = t.tiers_id
WHERE t.statut_kyc IN ('expire', 'bloque');
