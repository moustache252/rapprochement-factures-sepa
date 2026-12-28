"""Écrit les rapports à partir des vues SQL : une synthèse en Markdown et trois fichiers CSV à ouvrir dans Excel."""
import csv
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / 'rapport'


def euros(cents):
    return f'{(cents or 0) / 100:,.2f}'.replace(',', ' ').replace('.', ',')


def ecrire_csv(sortie, nom, entetes, lignes):
    with open(sortie / nom, 'w', newline='', encoding='utf-8-sig') as fh:   # BOM : Excel lit les accents
        w = csv.writer(fh, delimiter=';')
        w.writerow(entetes)
        w.writerows(lignes)


def _tableau(entetes, lignes, droite=()):
    sep = ['---:' if i in droite else '---' for i in range(len(entetes))]
    return '\n'.join('| ' + ' | '.join(str(c) for c in l) + ' |' for l in [entetes, sep, *lignes])


def ecrire(base, journal, sortie=SORTIE):
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    q = lambda sql: base.execute(sql).fetchall()
    date_arrete = q("SELECT valeur FROM parametre WHERE cle = 'date_arrete'")[0][0]
    nb_tiers, nb_factures = q('SELECT COUNT(*) FROM tiers')[0][0], q('SELECT COUNT(*) FROM facture')[0][0]
    nb_credits, total_credits = q("SELECT COUNT(*), SUM(montant_cents) FROM paiement WHERE sens = 'CRDT'")[0]
    nb_debits = q("SELECT COUNT(*) FROM paiement WHERE sens = 'DBIT'")[0][0]

    familles = q("""SELECT famille, SUM(nb_ecritures), SUM(montant_cents) FROM v_indicateurs GROUP BY famille
                    ORDER BY CASE famille WHEN 'Rapprochement automatique' THEN 1 WHEN 'Proposition' THEN 2 ELSE 3 END""")
    indicateurs = q("SELECT code, libelle, nb_ecritures, montant_cents, part_nombre, part_montant FROM v_indicateurs ORDER BY code NOT LIKE 'RG%', code")
    signalements = q("""SELECT s.code, m.libelle, COUNT(*), SUM(p.montant_cents) FROM signalement s
                        JOIN motif m ON m.code = s.code JOIN paiement p ON p.paiement_id = s.paiement_id GROUP BY s.code""")
    bouclage = q('SELECT encaisse_cents, affecte_cents, propose_cents, retenu_cents, en_attente_cents FROM v_bouclage')[0]
    etats = q('SELECT etat, COUNT(*), SUM(montant_cents), SUM(reste_cents) FROM v_facture_etat GROUP BY etat ORDER BY 2 DESC')
    balance = q("""SELECT tranche_retard, nb_factures, reste_cents, dont_propose_cents, dont_retenu_cents FROM v_balance_agee
                   ORDER BY CASE tranche_retard WHEN 'non échue' THEN 0 WHEN '1 à 30 jours' THEN 1 WHEN '31 à 60 jours' THEN 2 ELSE 3 END""")
    qualite = q("""SELECT q.code, m.libelle, COUNT(*), group_concat(q.tiers_id, ', ') FROM qualite_referentiel q
                   JOIN motif m ON m.code = q.code GROUP BY q.code""")
    file_equipes = q('SELECT equipe, COUNT(*), SUM(montant_cents) FROM v_file_de_travail GROUP BY equipe')
    releves = q('SELECT fichier, msg_id, date_debut, date_fin, nb_ecritures, solde_ouverture_cents, solde_cloture_cents FROM releve ORDER BY date_debut')

    pct = lambda n: f'{100 * n / nb_credits:.1f} %'.replace('.', ',')
    t = [f'# Synthèse du rapprochement au {date_arrete}', '',
         '> Fichier produit par `python executer.py`. Données synthétiques : sociétés, IBAN et montants sont inventés.', '',
         '## 1. Ce qui a été chargé', '',
         f'- Référentiel : **{nb_tiers} tiers**',
         f'- Factures émises : **{nb_factures}**',
         f'- Relevés bancaires : **{len(releves)}** fichiers camt.053, **{nb_credits + nb_debits} écritures** '
         f'({nb_credits} encaissements pour {euros(total_credits)} EUR, {nb_debits} débits hors périmètre)', '',
         _tableau(['Relevé', 'Identifiant', 'Du', 'Au', 'Écritures', 'Solde d\'ouverture', 'Solde de clôture'],
                  [[r[0], r[1], r[2], r[3], r[4], euros(r[5]), euros(r[6])] for r in releves], droite=(4, 5, 6)), '']
    if journal:
        t += ['Journal du chargement :', '', *[f'- {ligne}' for ligne in journal], '']
    t += ['## 2. Résultat sur les encaissements', '',
          _tableau(['Famille', 'Écritures', 'Part', 'Montant (EUR)'],
                   [[f[0], f[1], pct(f[1]), euros(f[2])] for f in familles], droite=(1, 2, 3)), '',
          'Détail par règle ou par motif :', '',
          _tableau(['Code', 'Règle ou motif', 'Écritures', 'Part', 'Montant (EUR)', 'Part du montant'],
                   [[i[0], i[1], i[2], f'{i[4]} %'.replace('.', ','), euros(i[3]), f'{i[5]} %'.replace('.', ',')] for i in indicateurs],
                   droite=(2, 3, 4, 5)), '',
          'Signalements, qui s\'ajoutent au résultat (une écriture peut être rapprochée et signalée) :', '',
          _tableau(['Code', 'Signalement', 'Écritures', 'Montant (EUR)'],
                   [[s[0], s[1], s[2], euros(s[3])] for s in signalements], droite=(2, 3)), '',
          '## 3. File de travail', '',
          'Toute écriture qui demande une action humaine : anomalie, proposition à valider ou signalement. '
          'Le détail est dans `file-de-travail.csv`.', '',
          _tableau(['Équipe', 'Écritures', 'Montant (EUR)'], [[f[0], f[1], euros(f[2])] for f in file_equipes], droite=(1, 2)), '',
          '## 4. Bouclage', '',
          'Chaque euro encaissé est soit lettré, soit proposé à un gestionnaire, soit retenu par la conformité, soit en attente '
          '(anomalie non résolue, trop-perçu, doublon). La somme doit retomber sur le total encaissé.', '',
          _tableau(['Encaissé', 'Lettré automatiquement', 'Proposé (à valider)', 'Retenu par la conformité', 'En attente', 'Écart'],
                   [[*(euros(b) for b in bouclage), euros(bouclage[0] - sum(bouclage[1:]))]], droite=(0, 1, 2, 3, 4, 5)), '',
          '## 5. État des factures', '',
          _tableau(['État', 'Factures', 'Montant facturé (EUR)', 'Reste dû (EUR)'],
                   [[e[0], e[1], euros(e[2]), euros(e[3])] for e in etats], droite=(1, 2, 3)), '',
          'Balance âgée du reste dû (détail dans `factures-ouvertes.csv`) :', '',
          _tableau(['Retard', 'Factures', 'Reste dû (EUR)', 'Dont couvert par une proposition (EUR)', 'Dont retenu par la conformité (EUR)'],
                   [[b[0], b[1], euros(b[2]), euros(b[3]), euros(b[4])] for b in balance], droite=(1, 2, 3, 4)), '',
          '## 6. Qualité du référentiel tiers', '',
          _tableau(['Code', 'Défaut', 'Tiers', 'Fiches concernées'], [[x[0], x[1], x[2], x[3]] for x in qualite], droite=(2,)), '',
          'Le détail est dans `qualite-referentiel.csv`.', '']
    (sortie / 'synthese.md').write_text('\n'.join(t), encoding='utf-8')

    ecrire_csv(sortie, 'file-de-travail.csv',
         ['paiement_id', 'date_comptable', 'montant_eur', 'payeur', 'iban_payeur', 'reference_ou_libelle', 'code', 'motif',
          'signalements', 'equipe', 'detail', 'detail_signalements', 'action'],
         [[r[0], r[1], euros(r[2]), *r[3:]] for r in q(
             """SELECT paiement_id, date_comptable, montant_cents, payeur_nom, payeur_iban, reference_ou_libelle, code, motif,
                       COALESCE(signalements, ''), equipe, detail, COALESCE(detail_signalements, ''), action
                FROM v_file_de_travail ORDER BY equipe DESC, code, date_comptable""")])
    ecrire_csv(sortie, 'factures-ouvertes.csv',
         ['facture_id', 'tiers_id', 'raison_sociale', 'date_echeance', 'montant_eur', 'lettre_eur', 'propose_eur', 'retenu_conformite_eur', 'reste_eur', 'etat', 'jours_retard', 'tranche_retard'],
         [[r[0], r[1], r[2], r[3], euros(r[4]), euros(r[5]), euros(r[6]), euros(r[7]), euros(r[8]), r[9], max(r[10], 0), r[11]] for r in q(
             """SELECT facture_id, tiers_id, raison_sociale, date_echeance, montant_cents, recu_cents, propose_cents, retenu_cents, reste_cents, etat, jours_retard, tranche_retard
                FROM v_facture_etat WHERE reste_cents > 0 ORDER BY jours_retard DESC""")])
    ecrire_csv(sortie, 'qualite-referentiel.csv', ['tiers_id', 'raison_sociale', 'code', 'defaut', 'detail', 'action'],
         q("""SELECT q.tiers_id, t.raison_sociale, q.code, m.libelle, q.detail, m.action FROM qualite_referentiel q
              JOIN tiers t ON t.tiers_id = q.tiers_id JOIN motif m ON m.code = q.code ORDER BY q.code, q.tiers_id"""))
    return {'credits': nb_credits, 'familles': familles}
