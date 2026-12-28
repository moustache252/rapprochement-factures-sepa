#!/usr/bin/env python3
"""Recette du tableau de bord : rejoue chaque cas de recette/cas-tableau-de-bord.csv et écrit rapport/recette-tableau-de-bord.md.

Elle est séparée de la recette du moteur (28 cas) : celle-ci juge le rapprochement, celle-là juge ce que la page en dit.
Les résultats attendus viennent de recette/attendus/ et de donnees/tiers.json, jamais du moteur.

Usage : python executer.py            (les deux recettes sont lancées à la fin)
        python recette/recette_tableau.py
"""
import json
import re
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / 'src'))

import charger              # noqa: E402
import controles            # noqa: E402
import rapport              # noqa: E402
import tableau_de_bord      # noqa: E402
from executer_recette import RELEVES, _lire   # noqa: E402
from verifier_page import verifier            # noqa: E402

PAGE = tableau_de_bord.NOM_PAGE


def produire(dossier, releves):
    """Fait un passage complet dans un dossier d'essai. Renvoie la base ouverte ; les rapports et la page sont écrits."""
    base, journal = charger.construire(charger.EN_MEMOIRE, releves=charger.par_date(releves))
    rapport.ecrire(base, journal, Path(dossier))
    tableau_de_bord.ecrire(base, Path(dossier))
    return base


def octets(dossier):
    return {f.name: f.read_bytes() for f in sorted(Path(dossier).iterdir())}


def releve_de_decembre(base, dossier, encaissements, cloture_fausse=False, sans_periode=False):
    """Un quatrième relevé camt.053, qui reprend le solde du dernier. encaissements : (centimes, nom, IBAN, libellé)."""
    ouverture = base.execute('SELECT solde_cloture_cents FROM releve ORDER BY date_fin DESC LIMIT 1').fetchone()[0]
    cloture = ouverture + sum(e[0] for e in encaissements) + (100 if cloture_fausse else 0)
    solde = lambda code, cents: (f'<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">{cents / 100:.2f}</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>')
    ecritures = ''.join(
        f'<Ntry><Amt Ccy="EUR">{cents / 100:.2f}</Amt><CdtDbtInd>CRDT</CdtDbtInd><BookgDt><Dt>2026-12-1{n}</Dt></BookgDt><AcctSvcrRef>ESSAI-DEC-{n}</AcctSvcrRef>'
        f'<NtryDtls><TxDtls><RltdPties><Dbtr><Nm>{escape(nom)}</Nm></Dbtr><DbtrAcct><Id><IBAN>{iban}</IBAN></Id></DbtrAcct></RltdPties>'
        f'<RmtInf><Ustrd>{escape(libelle)}</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>' for n, (cents, nom, iban, libelle) in enumerate(encaissements))
    fichier = Path(dossier) / 'banque-decembre.xml'   # un nom qui passe avant les autres dans l'ordre alphabétique
    periode = '' if sans_periode else '<FrToDt><FrDtTm>2026-12-01T00:00:00</FrDtTm><ToDtTm>2026-12-31T23:59:59</ToDtTm></FrToDt>'
    fichier.write_text(f'<Document xmlns="{charger.ESPACE_CAMT053}"><BkToCstmrStmt><GrpHdr><MsgId>ESSAI-STMT-202612</MsgId></GrpHdr><Stmt>'
                       f'{periode}<Acct><Id><IBAN>ESSAI</IBAN></Id></Acct>'
                       f'{solde("OPBD", ouverture)}{solde("CLBD", cloture)}{ecritures}</Stmt></BkToCstmrStmt></Document>', encoding='utf-8')
    return fichier


def lancer(sortie=RACINE / 'rapport'):
    with tempfile.TemporaryDirectory() as d:
        etapes = [Path(d) / f'etape-{n}' for n in (1, 2, 3)]
        bases = [produire(etape, RELEVES[:n]) for n, etape in enumerate(etapes, 1)]
        essai = Path(d) / 'decembre'
        essai.mkdir()
        try:
            base = bases[-1]
            tiers = base.execute("""SELECT tiers_id, raison_sociale, iban FROM tiers t WHERE iban_valide = 1 AND statut_kyc = 'valide'
                                    AND (SELECT COUNT(*) FROM tiers x WHERE x.iban = t.iban) = 1 ORDER BY tiers_id LIMIT 2""").fetchall()
            facture = base.execute("""SELECT facture_id, tiers_id, reste_cents FROM v_facture_etat WHERE reste_cents = montant_cents AND tiers_id NOT IN (?, ?)
                                      ORDER BY facture_id LIMIT 1""", (tiers[0][0], tiers[1][0])).fetchone()
            # le compte d'un tiers sous un autre nom ; le nom d'un tiers depuis un compte inconnu ; la facture d'un tiers payée par un autre tiers connu
            relv = releve_de_decembre(base, essai, [(12345, 'AUTRE NOM SARL', tiers[0][2], 'Paiement'),
                                                    (67890, tiers[1][1].upper(), 'GB82WEST12345698765432', 'Paiement'),
                                                    (facture[2], tiers[0][1].upper(), tiers[0][2], f'Facture {facture[0]}')])
            bases.append(produire(essai, [relv, *RELEVES]))
            return _rejouer(etapes, essai, bases, tiers, facture, Path(sortie))
        finally:
            for b in bases:
                b.close()


def _rejouer(etapes, essai, bases, tiers_essai, facture_essai, sortie):
    base, base_dec = bases[2], bases[3]
    attendus = _lire(RACINE / 'recette' / 'attendus' / 'paiements.csv')
    fiches_voulues = json.loads((RACINE / 'donnees' / 'tiers.json').read_text(encoding='utf-8'))['tiers']
    ids = lambda sql, b=base: {r[0] for r in b.execute(sql)}
    page = lambda dossier: (dossier / PAGE).read_text(encoding='utf-8')
    cc01, cc02 = ids("SELECT paiement_id FROM concordance WHERE code = 'CC-01'"), ids("SELECT paiement_id FROM concordance WHERE code = 'CC-02'")
    autre_compte = {a['paiement_id'] for a in attendus if 'A05' in a['signalements_attendus'].split('|')}
    holding = {a['paiement_id'] for a in attendus if a['scenario'] == 'iban_different'}
    non_identifies = {a['paiement_id'] for a in attendus if a['scenario'] == 'non_identifie'}
    encaissements = {a['paiement_id'] for a in attendus if a['resultat_attendu'] != 'HORS'}

    def nom_juste():
        voulu = autre_compte - holding
        tiers = ids("SELECT DISTINCT tiers_id FROM concordance WHERE code = 'CC-01'")
        ibans_faux = {l['tiers_id'] for l in _lire(RACINE / 'recette' / 'attendus' / 'referentiel.csv') if l['code'] == 'Q01'}
        return voulu and cc01 == voulu and tiers == ibans_faux, f'{len(cc01 & voulu)} paiements signalés sur {len(voulu)}, chez les {len(tiers)} tiers dont la fiche porte un IBAN faux'

    def compte_inconnu():
        voulu = holding | non_identifies
        sans_tiers = ids("SELECT paiement_id FROM concordance WHERE tiers_id IS NULL")
        return voulu and cc02 == voulu and sans_tiers == non_identifies, f'{len(cc02 & voulu)} paiements signalés sur {len(voulu)}, dont {len(sans_tiers)} sans aucun tiers'

    def pas_de_fausse_alerte():
        calmes = encaissements - autre_compte - non_identifies
        a_tort = calmes & (cc01 | cc02)
        paires = [('Merostban Énergie S.à r.l.', 'MEROSTBAN ENERGIE SARL'), ('Cœur & Fils, S.A.', 'COEUR FILS SA')]
        justes = sum(controles.nom_comparable(a) == controles.nom_comparable(b) for a, b in paires)
        justes += controles.nom_comparable('Merostban Énergie S.A.') != controles.nom_comparable('Merostban Énergie S.à r.l.')   # deux sociétés
        return calmes and not a_tort and justes == 3, f'{len(calmes)} encaissements concordants, {len(a_tort)} signalé à tort ; {justes} comparaisons de noms justes sur 3'

    def compte_juste():
        ligne = base_dec.execute("SELECT code, tiers_id, nom_concorde, compte_concorde FROM concordance WHERE paiement_id = 'ESSAI-DEC-0'").fetchone()
        return ligne == ('CC-01', tiers_essai[0][0], 0, 1), f'résultat {ligne[0]} sur le tiers {ligne[1]}, nom différent, compte juste' if ligne else 'non signalé'

    def rattache_par_nom():
        ligne = base_dec.execute("""SELECT c.code, c.tiers_id, r.par, c.nom_concorde, c.compte_concorde FROM concordance c
                                    JOIN rattachement r ON r.paiement_id = c.paiement_id WHERE c.paiement_id = 'ESSAI-DEC-1'""").fetchone()
        return ligne == ('CC-01', tiers_essai[1][0], 'nom', 1, 0), f'résultat {ligne[0]}, rattaché au tiers {ligne[1]} par son {ligne[2]}' if ligne else 'non signalé'

    def autre_tiers():
        ligne = base_dec.execute("""SELECT r.code, c.code, c.tiers_id, c.detail FROM concordance c JOIN resultat r ON r.paiement_id = c.paiement_id
                                    WHERE c.paiement_id = 'ESSAI-DEC-2'""").fetchone()
        ok = ligne and ligne[:3] == ('RG-02', 'CC-01', facture_essai[1]) and ligne[3].endswith(tiers_essai[0][0])
        return ok, f'facture du tiers {ligne[2]} réglée ({ligne[0]}), signalée {ligne[1]} : compte du tiers {tiers_essai[0][0]}' if ligne else 'non signalé'

    def fiches():
        comptes = [t['iban'] for t in fiches_voulues]
        doubles = {t['tiers_id'] for t in fiches_voulues if comptes.count(t['iban']) > 1}
        kyc = {t['tiers_id'] for t in fiches_voulues if t['statut_kyc'] in ('expire', 'bloque')}
        sans_paiement = ids("SELECT tiers_id FROM v_tiers_a_verifier WHERE code = 'A06' AND nb_paiements = 0")
        ok = doubles == ids("SELECT tiers_id FROM v_tiers_a_verifier WHERE code = 'Q02'") and kyc == ids("SELECT tiers_id FROM v_tiers_a_verifier WHERE code = 'A06'")
        return ok and doubles and kyc, f'{len(doubles)} fiches en double, {len(kyc)} dossiers expirés ou bloqués, dont {len(sans_paiement)} sans paiement'

    def ecarts():
        nb, distincts, sans_facture = base.execute('SELECT COUNT(*), COUNT(DISTINCT paiement_id), SUM(non_affecte_cents) FROM v_ecart').fetchone()
        attente = base.execute('SELECT en_attente_cents FROM v_bouclage').fetchone()[0]
        voulu = {a['paiement_id'] for a in attendus if a['resultat_attendu'][:1] == 'A' or a['resultat_attendu'] == 'RG-04' or a['signalements_attendus']}
        return ids('SELECT paiement_id FROM v_ecart') == voulu and nb == distincts and sans_facture == attente, f'{nb} écarts pour {len(voulu)} attendus, {rapport.euros(sans_facture)} EUR sans facture en face'

    def clos():
        voulu = {a['paiement_id'] for a in attendus if a['scenario'] == 'partiel_puis_solde' and a['resultat_attendu'] == 'A01'}
        eu = ids("SELECT paiement_id FROM v_ecart WHERE statut = 'clos'")
        return voulu and eu == voulu, f'{len(eu & voulu)} écarts clos sur {len(voulu)}, {len(eu - voulu)} en trop'

    def consigne():
        # lue dans le fichier que les équipes ouvrent, pas dans la base
        lignes = {l['paiement_id']: l['action'] for l in _lire(etapes[2] / 'file-de-travail.csv')}
        deja_payes = {a['paiement_id'] for a in attendus if a['scenario'] == 'partiel_puis_solde' and a['resultat_attendu'] == 'A01'}
        conformite = {a['paiement_id'] for a in attendus if 'A06' in a['signalements_attendus'].split('|')}
        action = lambda code: base.execute('SELECT action FROM motif WHERE code = ?', (code,)).fetchone()[0]
        aucune = {p for p, a in lignes.items() if a.startswith('Aucune') or not a}
        retenus = {p for p, a in lignes.items() if a.startswith(action('A06'))}
        comptes = {p for p, a in lignes.items() if a.endswith(action('A05'))}
        relances = {p for p, a in lignes.items() if action('A01') in a}
        partiels = {a['paiement_id'] for a in attendus if a['resultat_attendu'] == 'A01'}
        ok = deja_payes and conformite and aucune == deja_payes and retenus == conformite and comptes == autre_compte and relances == partiels - deja_payes
        return ok, f'{len(aucune)} lignes sans rien à faire, {len(relances)} relances, {len(retenus)} pour la conformité, {len(comptes)} comptes à faire confirmer'

    def anciennete():
        # le plus jeune des écarts anciens : on recule la date d'arrêté jusqu'à lui donner 31, puis 30 jours
        pid, jour = base.execute('SELECT paiement_id, date_comptable FROM v_ecart WHERE ancien ORDER BY date_comptable DESC LIMIT 1').fetchone()
        vu = {}
        for age in (30, 31):
            date = base.execute("SELECT date(?, '+' || ? || ' days')", (jour, age)).fetchone()[0]
            b, _ = charger.construire(charger.EN_MEMOIRE, releves=RELEVES, date_arrete=date)
            vu[age] = b.execute('SELECT age_jours, ancien FROM v_ecart WHERE paiement_id = ?', (pid,)).fetchone()
            b.close()
        return vu == {30: (30, 0), 31: (31, 1)}, f'à 30 jours : {"ancien" if vu[30][1] else "pas encore ancien"} ; à 31 jours : {"ancien" if vu[31][1] else "pas encore ancien"}'

    def inexpliques():
        voulu = {a['paiement_id'] for a in attendus if a['resultat_attendu'] in ('A07', 'A07B')}
        eu = ids('SELECT paiement_id FROM v_ecart WHERE NOT explique')
        return voulu and eu == voulu, f'{len(eu & voulu)} écarts sans explication sur {len(voulu)}, {len(eu - voulu)} en trop'

    def un_par_un():
        pages = [page(e) for e in etapes]
        bilans = [verifier(e) for e in etapes]
        dates = [b.lus['date_dernier_releve'] for b in bilans]
        problemes = sum(len(b.problemes) for b in bilans)
        return len(set(pages)) == 3 and problemes == 0, f'{len(set(pages))} pages différentes ({", ".join(dates)}), {problemes} désaccord avec les rapports'

    def sans_rien_de_neuf():
        avant = octets(etapes[2])
        with tempfile.TemporaryDirectory() as d:
            produire(d, RELEVES).close()
            apres = octets(d)
        changes = [n for n in avant.keys() | apres.keys() if avant.get(n) != apres.get(n)]
        return PAGE in avant and not changes, f'{len(avant)} fichiers comparés, {len(changes)} changé'

    def quatrieme_releve():
        bilan = verifier(essai)
        avant, apres = dict(base.execute('SELECT paiement_id, code FROM resultat')), dict(base_dec.execute('SELECT paiement_id, code FROM resultat'))
        changes = sum(apres[p] != code for p, code in avant.items())
        return (bilan.lus['nb_releves'] == '4' and bilan.lus['date_arrete'] == '31 décembre 2026' and not bilan.problemes and not changes,
                f'{bilan.lus["nb_releves"]} relevés, page au {bilan.lus["date_arrete"]}, {len(bilan.problemes)} désaccord ; {changes} résultat modifié sur {len(avant)}')

    def sans_periode():
        with tempfile.TemporaryDirectory() as d:
            relv = releve_de_decembre(base, d, [(12345, 'AUTRE NOM SARL', tiers_essai[0][2], 'Paiement'), (1000, 'AUTRE NOM SARL', tiers_essai[0][2], 'Paiement')], sans_periode=True)
            produire(d, [relv, *RELEVES]).close()
            bilan = verifier(d)
        return bilan.lus['date_arrete'] == '11 décembre 2026' and bilan.lus['nb_releves'] == '4' and not bilan.problemes, f'{bilan.lus["nb_releves"]} relevés, page au {bilan.lus["date_arrete"]}, {len(bilan.problemes)} désaccord'

    def releve_refuse():
        with tempfile.TemporaryDirectory() as d:
            faux = releve_de_decembre(base, d, [(12345, 'AUTRE NOM SARL', tiers_essai[0][2], 'Paiement')], cloture_fausse=True)
            produire(d, [*RELEVES, faux]).close()
            bilan, texte = verifier(d), page(Path(d))
        normal = verifier(etapes[2]).lus
        bouge = [k for k in normal if bilan.lus.get(k) != normal[k]]
        annonce = texte.index('class="alerte"') < texte.index('class="phrase"') if 'class="alerte"' in texte else False
        return annonce and bilan.lus.get('nb_refuses') == '1' and not bouge and not bilan.problemes, f'{bilan.lus.get("nb_refuses", 0)} relevé refusé annoncé en tête, {len(bouge)} autre chiffre modifié'

    def page_truquee():
        juste = page(etapes[2])
        saine = verifier(etapes[2])
        fausse = re.sub(r'(<span data-c="[^"]+">)', r'\g<1>9', juste)                       # un chiffre de trop dans chaque nombre
        vus = sum('la page affiche' in p for p in verifier(etapes[2], fausse).problemes)
        cellules = re.sub(r'(<table data-table="[^"]+".*?<td[^>]*><div>)', r'\g<1>9', juste, flags=re.S)   # la première cellule de chaque tableau
        tableaux = sum(p.startswith('tableau ') for p in verifier(etapes[2], cellules).problemes)
        sans_marque = sum('sans marque' in p for p in verifier(etapes[2], juste.replace('</header>', '<p>Environ 250 paiements</p></header>')).problemes)
        return (not saine.problemes and vus == saine.nb_chiffres and tableaux == saine.nb_tableaux and sans_marque == 1,
                f'{vus} chiffres faussés vus sur {saine.nb_chiffres}, {tableaux} tableaux faussés vus sur {saine.nb_tableaux}, {sans_marque} chiffre sans marque vu')

    def autonome():
        texte = page(etapes[2])
        interdits = [x for x in ('<script', '<img', '<link', '<iframe', 'http:', 'https:', 'url(', '@import', ' src=') if x in texte]
        return not interdits, f'{len(texte.encode("utf-8")) // 1024} Ko, {len(interdits)} dépendance extérieure'

    nommes = {f.__name__: f for f in (nom_juste, compte_inconnu, pas_de_fausse_alerte, compte_juste, rattache_par_nom, autre_tiers, fiches, ecarts, clos, consigne, anciennete, inexpliques,
                                      un_par_un, sans_rien_de_neuf, quatrieme_releve, sans_periode, releve_refuse, page_truquee, autonome)}
    lignes, reussis = [], 0
    cas = _lire(RACINE / 'recette' / 'cas-tableau-de-bord.csv')
    for c in cas:
        try:
            ok, constat = nommes[c['controle']]()
        except Exception as erreur:   # un cas qui plante est un cas en échec, pas une recette interrompue
            ok, constat = False, f'erreur : {erreur!r}'
        reussis += bool(ok)
        lignes.append(f'| {c["id"]} | {c["user_story"]} | {c["regle"] or "-"} | {c["cas"]} | {c["resultat_attendu"]} | {constat} | {"Réussi" if ok else "**ÉCHEC**"} |')

    texte = ['# Recette du tableau de bord', '',
             '> Fichier produit par `python executer.py`. Chaque ligne est un cas de `recette/cas-tableau-de-bord.csv`, rejoué sur les trois relevés de référence. '
             'La recette du moteur est dans `recette.md`.', '',
             f'**{reussis} cas réussis sur {len(cas)}.**', '',
             '| Cas | User story | Règle | Situation | Résultat attendu | Résultat obtenu | Statut |',
             '| --- | --- | --- | --- | --- | --- | --- |', *lignes, '']
    sortie.mkdir(parents=True, exist_ok=True)
    (sortie / 'recette-tableau-de-bord.md').write_text('\n'.join(texte), encoding='utf-8', newline='\n')
    return reussis, len(cas)


if __name__ == '__main__':
    reussis, total = lancer()
    print(f'Recette du tableau de bord : {reussis} cas réussis sur {total} (rapport/recette-tableau-de-bord.md)')
    sys.exit(0 if reussis == total else 1)
