-- Schéma de la base de rapprochement (SQLite).
-- Tous les montants sont stockés en centimes, en entiers : les comparaisons d'égalité sont exactes.

PRAGMA foreign_keys = ON;

CREATE TABLE parametre (
  cle     TEXT PRIMARY KEY,
  valeur  TEXT NOT NULL
);

-- date_arrete s'y ajoute au chargement : la fin du dernier relevé, sauf demande contraire
INSERT INTO parametre VALUES
  ('objectif_taux_auto', '80'),        -- en % : objectif O1 du cadrage
  ('seuil_anciennete_jours', '30');    -- un écart est ancien au-delà de ce nombre de jours

-- Référentiel tiers, tel que le renvoie l'API (GET /tiers)
CREATE TABLE tiers (
  tiers_id              TEXT PRIMARY KEY,
  raison_sociale        TEXT NOT NULL,
  pays                  TEXT,
  iban                  TEXT,
  bic                   TEXT,
  statut_kyc            TEXT NOT NULL CHECK (statut_kyc IN ('valide', 'en_revue', 'expire', 'bloque')),
  niveau_risque         TEXT CHECK (niveau_risque IN ('faible', 'moyen', 'eleve')),
  date_derniere_revue   TEXT,
  date_prochaine_revue  TEXT,
  iban_valide           INTEGER NOT NULL CHECK (iban_valide IN (0, 1))   -- clé modulo 97, calculée au chargement
);

CREATE TABLE facture (
  facture_id     TEXT PRIMARY KEY,                       -- FAC-AAAA-NNNNN
  tiers_id       TEXT NOT NULL REFERENCES tiers (tiers_id),
  date_emission  TEXT NOT NULL,
  date_echeance  TEXT NOT NULL,
  montant_cents  INTEGER NOT NULL CHECK (montant_cents > 0),
  devise         TEXT NOT NULL,
  reference_rf   TEXT NOT NULL UNIQUE                    -- référence structurée du créancier (ISO 11649)
);

-- Un relevé bancaire camt.053 chargé. msg_id unique : un même fichier ne se charge pas deux fois.
CREATE TABLE releve (
  msg_id                 TEXT PRIMARY KEY,
  fichier                TEXT NOT NULL,
  compte_iban            TEXT NOT NULL,
  date_debut             TEXT,
  date_fin               TEXT,
  solde_ouverture_cents  INTEGER NOT NULL,
  solde_cloture_cents    INTEGER NOT NULL,
  nb_ecritures           INTEGER NOT NULL
);

-- Un fichier refusé par un contrôle CR-01 à CR-04 : le tableau de bord doit le dire, sinon la page paraît à jour
CREATE TABLE releve_refuse (
  fichier  TEXT NOT NULL,
  raison   TEXT NOT NULL
);

-- Une écriture du relevé (balise Ntry)
CREATE TABLE paiement (
  paiement_id           TEXT PRIMARY KEY,                -- AcctSvcrRef : référence donnée par la banque
  msg_id                TEXT NOT NULL REFERENCES releve (msg_id),
  date_comptable        TEXT NOT NULL,
  montant_cents         INTEGER NOT NULL CHECK (montant_cents > 0),
  devise                TEXT NOT NULL,
  sens                  TEXT NOT NULL CHECK (sens IN ('CRDT', 'DBIT')),
  payeur_nom            TEXT,
  payeur_iban           TEXT,
  reference_structuree  TEXT,                            -- RmtInf/Strd/CdtrRefInf/Ref
  libelle               TEXT                             -- RmtInf/Ustrd
);

-- Les références lues sur une écriture : la référence structurée, et chaque numéro de facture trouvé dans le libellé
CREATE TABLE paiement_reference (
  paiement_id    TEXT NOT NULL REFERENCES paiement (paiement_id),
  reference_lue  TEXT NOT NULL,                          -- RF... ou FAC-AAAA-NNNNN (forme normalisée)
  source         TEXT NOT NULL CHECK (source IN ('structuree', 'libelle')),
  cle_valide     INTEGER NOT NULL CHECK (cle_valide IN (0, 1)),   -- clé de la référence RF ; 1 pour un numéro lu dans le libellé
  PRIMARY KEY (paiement_id, reference_lue, source)
);

-- Les motifs : règles de gestion (RG), anomalies (A), hors périmètre, défauts du référentiel (Q)
CREATE TABLE motif (
  code     TEXT PRIMARY KEY,
  famille  TEXT NOT NULL,
  libelle  TEXT NOT NULL,
  action   TEXT NOT NULL
);

INSERT INTO motif (code, famille, libelle, action) VALUES
  ('RG-01', 'Rapprochement automatique', 'Référence structurée et montant exacts', 'Aucune : facture lettrée'),
  ('RG-02', 'Rapprochement automatique', 'Numéro de facture lu dans le libellé et montant exact', 'Aucune : facture lettrée'),
  ('RG-03', 'Rapprochement automatique', 'Paiement groupé : somme des factures citées', 'Aucune : factures lettrées'),
  ('RG-04', 'Proposition', 'Sans référence : IBAN du tiers et montant d''une seule facture ouverte', 'Valider ou refuser la proposition'),
  ('A01', 'Anomalie', 'Paiement partiel', 'Relancer le tiers pour le solde'),
  ('A02', 'Anomalie', 'Trop-perçu', 'Rembourser ou imputer sur une autre facture, avec l''accord du tiers'),
  ('A03', 'Anomalie', 'Doublon : facture déjà soldée', 'Rembourser le second paiement'),
  ('A04', 'Anomalie', 'Référence inconnue ou invalide', 'Vérifier la facture probable, sinon contacter le tiers'),
  ('A07', 'Anomalie', 'Paiement non identifié', 'Rechercher le payeur ; sans réponse, compte d''attente'),
  ('A07B', 'Anomalie', 'Tiers identifié, facture non identifiée', 'Demander au tiers ce que règle ce paiement'),
  ('A08', 'Anomalie', 'Paiement groupé : montant différent de la somme des factures', 'Répartir avec le tiers'),
  ('A05', 'Signalement', 'IBAN du payeur différent de celui du référentiel', 'Faire confirmer le compte ; mettre à jour le référentiel'),
  ('A06', 'Signalement', 'Tiers au statut KYC expiré ou bloqué', 'Validation par la conformité avant lettrage'),
  ('CC-01', 'Concordance', 'Nom et IBAN qui ne vont pas ensemble', 'Faire confirmer le compte par le tiers, puis corriger la fiche'),
  ('CC-02', 'Concordance', 'Compte inconnu du référentiel', 'Demander au tiers qui paie pour lui, et depuis quel compte'),
  ('HORS', 'Hors périmètre', 'Écriture au débit (frais, sortie de fonds)', 'Aucune'),
  ('Q01', 'Qualité du référentiel', 'IBAN invalide (clé de contrôle)', 'Corriger l''IBAN à partir d''un RIB du tiers'),
  ('Q02', 'Qualité du référentiel', 'Doublon : même IBAN sur plusieurs tiers', 'Fusionner les fiches'),
  ('Q03', 'Qualité du référentiel', 'Revue KYC dépassée, statut encore « valide »', 'Lancer la revue ; passer le statut à « en revue »'),
  ('Q04', 'Qualité du référentiel', 'BIC manquant', 'Compléter la fiche');

-- Résultat du moteur : un et un seul résultat par écriture
CREATE TABLE resultat (
  paiement_id  TEXT PRIMARY KEY REFERENCES paiement (paiement_id),
  code         TEXT NOT NULL REFERENCES motif (code),
  detail       TEXT
);

-- Affectation d'un paiement à une facture.
--   automatique       : la facture est lettrée
--   proposition       : à valider par un gestionnaire (règle RG-04)
--   retenu_conformite : à valider par la conformité avant lettrage (signalement A06)
CREATE TABLE rapprochement (
  paiement_id            TEXT NOT NULL REFERENCES paiement (paiement_id),
  facture_id             TEXT NOT NULL REFERENCES facture (facture_id),
  montant_affecte_cents  INTEGER NOT NULL CHECK (montant_affecte_cents > 0),
  mode                   TEXT NOT NULL CHECK (mode IN ('automatique', 'proposition', 'retenu_conformite')),
  PRIMARY KEY (paiement_id, facture_id)
);

-- Facture(s) à laquelle une écriture a été reliée, même si rien n'a été affecté (doublon)
CREATE TABLE lien (
  paiement_id  TEXT NOT NULL REFERENCES paiement (paiement_id),
  facture_id   TEXT NOT NULL REFERENCES facture (facture_id),
  PRIMARY KEY (paiement_id, facture_id)
);

-- Anomalie A04 : la ou les factures que le tiers a sans doute voulu payer (aide au gestionnaire, jamais un lettrage)
CREATE TABLE facture_probable (
  paiement_id  TEXT NOT NULL REFERENCES paiement (paiement_id),
  facture_id   TEXT NOT NULL REFERENCES facture (facture_id),
  PRIMARY KEY (paiement_id, facture_id)
);

-- Signalements : ils s'ajoutent au résultat (une écriture peut être rapprochée ET signalée)
CREATE TABLE signalement (
  paiement_id  TEXT NOT NULL REFERENCES paiement (paiement_id),
  code         TEXT NOT NULL REFERENCES motif (code),
  detail       TEXT,
  PRIMARY KEY (paiement_id, code)
);

-- Forme comparable de chaque nom lu (référentiel et relevés), calculée au chargement :
-- « Merostban Énergie S.à r.l. » et « MEROSTBAN ÉNERGIE S.À R.L. » donnent MEROSTBANENERGIESARL
CREATE TABLE nom_compare (
  nom  TEXT PRIMARY KEY,
  cle  TEXT NOT NULL
);

-- Le tiers auquel on rattache un encaissement, et par quoi : la facture reliée, sinon le compte, sinon le nom
CREATE TABLE rattachement (
  paiement_id  TEXT PRIMARY KEY REFERENCES paiement (paiement_id),
  tiers_id     TEXT NOT NULL REFERENCES tiers (tiers_id),
  par          TEXT NOT NULL CHECK (par IN ('facture', 'compte', 'nom'))
);

-- Contrôles de concordance (CC) : le payeur du relevé ne correspond pas à la fiche du tiers.
-- tiers_id est vide quand l'encaissement ne se rattache à personne.
CREATE TABLE concordance (
  paiement_id     TEXT PRIMARY KEY REFERENCES paiement (paiement_id),
  tiers_id        TEXT REFERENCES tiers (tiers_id),
  code            TEXT NOT NULL REFERENCES motif (code),
  nom_concorde    INTEGER NOT NULL CHECK (nom_concorde IN (0, 1)),
  compte_concorde INTEGER NOT NULL CHECK (compte_concorde IN (0, 1)),
  detail          TEXT NOT NULL
);

CREATE TABLE qualite_referentiel (
  tiers_id  TEXT NOT NULL REFERENCES tiers (tiers_id),
  code      TEXT NOT NULL REFERENCES motif (code),
  detail    TEXT,
  PRIMARY KEY (tiers_id, code)
);

CREATE INDEX idx_facture_tiers ON facture (tiers_id);
CREATE INDEX idx_paiement_iban ON paiement (payeur_iban);
CREATE INDEX idx_tiers_iban ON tiers (iban);
