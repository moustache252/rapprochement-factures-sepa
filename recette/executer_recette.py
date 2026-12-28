#!/usr/bin/env python3
"""Recette automatisée : rejoue chaque cas de recette/cas-de-test.csv et écrit rapport/recette.md.

Les résultats attendus (recette/attendus/) sont fixés par le générateur de données au moment où il
fabrique chaque situation. Le moteur ne les lit jamais : la recette compare après coup.

Usage : python executer.py            (la recette est lancée à la fin)
        python recette/executer_recette.py
"""
import csv
import sys
import tempfile
import threading
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / 'src'))
sys.path.insert(0, str(RACINE / 'api'))

import charger          # noqa: E402
import controles        # noqa: E402
import serveur_mock     # noqa: E402

# Les relevés dont recette/attendus/ donne le résultat, écriture par écriture. Un relevé déposé plus tard n'en fait pas partie :
# la recette rejoue toujours ces trois-là, elle ne dépend pas de ce qui se trouve dans donnees/releves/ ce jour-là.
RELEVES = [RACINE / 'donnees' / 'releves' / f'camt053-2026-{mois}.xml' for mois in ('09', '10', '11')]


def _lire(fichier):
    with open(fichier, newline='', encoding='utf-8-sig') as fh:
        return list(csv.DictReader(fh, delimiter=';'))


def _base_essai(releves, source_tiers=None):
    return charger.construire(charger.EN_MEMOIRE, source_tiers=source_tiers, releves=releves)


def lancer(sortie=RACINE / 'rapport'):
    base, _ = _base_essai(RELEVES)
    try:
        return _rejouer(base, Path(sortie))
    finally:
        base.close()


def _rejouer(base, sortie):
    attendus = _lire(RACINE / 'recette' / 'attendus' / 'paiements.csv')
    attendu_ref = {(l['tiers_id'], l['code']) for l in _lire(RACINE / 'recette' / 'attendus' / 'referentiel.csv')}
    obtenu = dict(base.execute('SELECT paiement_id, code FROM resultat'))
    detail = dict(base.execute('SELECT paiement_id, detail FROM resultat'))
    drapeaux = {}
    for pid, code in base.execute('SELECT paiement_id, code FROM signalement ORDER BY code'):
        drapeaux.setdefault(pid, []).append(code)
    un = lambda sql, *p: base.execute(sql, p).fetchone()[0]
    oui = lambda vrai: 'oui' if vrai else 'non'

    def par_code(code):
        lot = [a for a in attendus if a['resultat_attendu'] == code]
        bons = sum(obtenu.get(a['paiement_id']) == code for a in lot)
        autres = sum(1 for pid, c in obtenu.items() if c == code) - bons
        return bons == len(lot) and autres == 0 and lot, f'{bons} sur {len(lot)} en {code}' + (f', {autres} en trop' if autres else '')

    def par_scenario(nom):
        lot = [a for a in attendus if a['scenario'] == nom]
        bons = sum(obtenu.get(a['paiement_id']) == a['resultat_attendu'] for a in lot)
        soldees = sum(un("SELECT etat = 'soldée' FROM v_facture_etat WHERE facture_id = ?", f)
                      for f in {a['factures'] for a in lot})
        nb_factures = len({a['factures'] for a in lot})
        return bons == len(lot) and soldees == nb_factures and lot, f'{bons} paiements conformes sur {len(lot)}, {soldees} factures soldées sur {nb_factures}'

    def par_signalement(code):
        voulu = {a['paiement_id'] for a in attendus if code in a['signalements_attendus'].split('|')}
        eu = {pid for pid, codes in drapeaux.items() if code in codes}
        ok = voulu == eu and voulu
        if code == 'A06':
            conformite = {r[0] for r in base.execute("SELECT paiement_id FROM v_file_de_travail WHERE equipe = 'Conformité'")}
            retenus = {r[0] for r in base.execute("SELECT DISTINCT paiement_id FROM rapprochement WHERE mode = 'retenu_conformite'")}
            lettres = un("SELECT COUNT(*) FROM rapprochement WHERE mode = 'automatique' AND paiement_id IN (SELECT paiement_id FROM signalement WHERE code = 'A06')")
            jointure = 'JOIN facture f ON f.facture_id = l.facture_id JOIN tiers t ON t.tiers_id = f.tiers_id WHERE t.statut_kyc = \'en_revue\''
            en_revue = un(f'SELECT COUNT(DISTINCT l.paiement_id) FROM lien l {jointure}')
            a_tort = un(f"SELECT COUNT(*) FROM signalement s JOIN lien l ON l.paiement_id = s.paiement_id {jointure} AND s.code = 'A06'")
            return (ok and conformite == voulu and retenus <= voulu and lettres == 0 and en_revue > 0 and a_tort == 0,
                    f'{len(eu & voulu)} signalées sur {len(voulu)}, {len(conformite)} dans la file de la conformité, {lettres} lettrée avant validation ; '
                    f'{en_revue} paiements de tiers « en_revue », {a_tort} signalé')
        rapprochees = sum(obtenu[p].startswith('RG') for p in eu)
        return ok, f'{len(eu & voulu)} signalées sur {len(voulu)}, dont {rapprochees} rapprochées automatiquement'

    def chargement():
        nb_releves, nb = un('SELECT COUNT(*) FROM releve'), un('SELECT COUNT(*) FROM paiement')
        return nb_releves == len(RELEVES) and nb == len(attendus), f'{nb_releves} relevés, {nb} écritures sur {len(attendus)}'

    def releve_doublon():
        essai, journal = _base_essai([RELEVES[0], RELEVES[0]])
        nb, une_fois = essai.execute('SELECT COUNT(*) FROM paiement').fetchone()[0], RELEVES[0].read_text(encoding='utf-8').count('<Ntry>')
        essai.close()
        return 'déjà chargé' in journal[1] and nb == une_fois, f'second passage : {journal[1].split(" : ", 1)[1]} ; {nb} écritures en base'

    def releve_solde():
        with tempfile.TemporaryDirectory() as d:
            faux = Path(d) / 'solde-faux.xml'
            texte = RELEVES[0].read_text(encoding='utf-8')
            debut = texte.index('<Amt Ccy="EUR">', texte.index('CLBD')) + len('<Amt Ccy="EUR">')
            faux.write_text(texte[:debut] + '1.00' + texte[texte.index('</Amt>', debut):], encoding='utf-8')
            essai, journal = _base_essai([faux])
            nb = essai.execute('SELECT COUNT(*) FROM paiement').fetchone()[0]
            essai.close()
        return 'soldes incohérents' in journal[0] and nb == 0, f'{journal[0].split(" : ", 1)[1]} ; {nb} écriture en base'

    def releve_format():
        with tempfile.TemporaryDirectory() as d:
            autre = Path(d) / 'autre.xml'
            autre.write_text(RELEVES[0].read_text(encoding='utf-8').replace('camt.053.001.02', 'pain.001.001.03'), encoding='utf-8')
            essai, journal = _base_essai([autre])
            nb = essai.execute('SELECT COUNT(*) FROM releve').fetchone()[0]
            essai.close()
        return 'format inattendu' in journal[0] and nb == 0, journal[0].split(' : ', 1)[1]

    def releve_chaine():
        essai, journal = _base_essai([RELEVES[0], RELEVES[2]])
        nb = essai.execute('SELECT COUNT(*) FROM releve').fetchone()[0]
        essai.close()
        return 'rupture de chaîne' in journal[1] and nb == 1, journal[1].split(' : ', 1)[1]

    def cles():
        justes = controles.iban_valide('GB82 WEST 1234 5698 7654 32') and controles.reference_rf_valide('RF18 5390 0754 7034')
        fausses = not controles.iban_valide('GB83 WEST 1234 5698 7654 32') and not controles.reference_rf_valide('RF19 5390 0754 7034')
        numeros = controles.numeros_de_facture('fact. n° fac-2026-00012 et FAC202600013, merci') == ['FAC-2026-00012', 'FAC-2026-00013']
        return justes and fausses and numeros, f'exemples justes acceptés : {oui(justes)} ; exemples faux refusés : {oui(fausses)} ; deux numéros lus dans un libellé : {oui(numeros)}'

    def proposition():
        lot = [a for a in attendus if a['resultat_attendu'] == 'RG-04']
        bons = sum(obtenu.get(a['paiement_id']) == 'RG-04' for a in lot)
        bonne_facture = sum(un("SELECT COUNT(*) FROM rapprochement WHERE paiement_id = ? AND facture_id = ? AND mode = 'proposition'",
                               a['paiement_id'], a['factures']) for a in lot)
        ouvertes = sum(un("SELECT etat = 'ouverte' FROM v_facture_etat WHERE facture_id = ?", a['factures']) for a in lot)
        return bons == bonne_facture == ouvertes == len(lot), f'{bons} propositions sur {len(lot)}, {bonne_facture} sur la bonne facture, {ouvertes} factures encore ouvertes'

    def ambiguite():
        # situation absente du jeu de données : on l'ajoute dans une base d'essai, puis on relance les règles
        essai, _ = _base_essai(RELEVES)
        tiers_id, iban = essai.execute("""SELECT t.tiers_id, t.iban FROM tiers t
                                           WHERE t.iban_valide = 1 AND t.statut_kyc = 'valide'
                                             AND (SELECT COUNT(*) FROM tiers x WHERE x.iban = t.iban) = 1
                                           ORDER BY t.tiers_id LIMIT 1""").fetchone()
        releve = essai.execute('SELECT msg_id FROM releve LIMIT 1').fetchone()[0]
        for n in (1, 2):   # deux factures du même tiers, du même montant
            essai.execute("INSERT INTO facture VALUES (?, ?, '2026-11-02', '2026-12-02', 77777, 'EUR', ?)",
                          (f'FAC-2026-9990{n}', tiers_id, f'RF00ESSAI{n}'))
        essai.execute("INSERT INTO paiement VALUES ('ESSAI-AMBIGU', ?, '2026-11-20', 77777, 'EUR', 'CRDT', 'ESSAI', ?, NULL, 'Paiement facture')", (releve, iban))
        charger.executer_sql(essai, '02_rapprochement.sql')
        code = essai.execute("SELECT code FROM resultat WHERE paiement_id = 'ESSAI-AMBIGU'").fetchone()[0]
        proposees = essai.execute("SELECT COUNT(*) FROM rapprochement WHERE paiement_id = 'ESSAI-AMBIGU'").fetchone()[0]
        essai.close()
        return code == 'A07B' and proposees == 0, f'résultat {code} pour le tiers {tiers_id}, {proposees} facture proposée'

    def trop_percu():
        lot = [a for a in attendus if a['resultat_attendu'] == 'A02']
        bons = sum(obtenu.get(a['paiement_id']) == 'A02' for a in lot)
        justes = sum(un("""SELECT r.montant_affecte_cents = f.montant_cents AND p.montant_cents > f.montant_cents
                           FROM rapprochement r JOIN facture f ON f.facture_id = r.facture_id JOIN paiement p ON p.paiement_id = r.paiement_id
                           WHERE r.paiement_id = ?""", a['paiement_id']) for a in lot)
        return bons == justes == len(lot), f'{bons} sur {len(lot)} en A02, {justes} affectées au reste dû exact'

    def doublon():
        seconds = [a for a in attendus if a['scenario'] == 'doublon']
        premiers = [a for a in attendus if a['scenario'] == 'doublon_premier']
        ok1 = sum(obtenu.get(a['paiement_id'], '').startswith('RG') for a in premiers)
        ok2 = sum(obtenu.get(a['paiement_id']) == 'A03' for a in seconds)
        affectes = sum(un('SELECT COUNT(*) FROM rapprochement WHERE paiement_id = ?', a['paiement_id']) for a in seconds)
        return ok1 == len(premiers) and ok2 == len(seconds) and affectes == 0 and seconds, f'{ok1} premiers paiements rapprochés, {ok2} seconds en A03 sur {len(seconds)}, {affectes} affectation'

    def facture_probable():
        lot = [a for a in attendus if a['resultat_attendu'] == 'A04']
        bons = sum(f'Facture probable : {a["facture_probable"]}' in (detail.get(a['paiement_id']) or '') for a in lot)
        cle = sum('clé de contrôle RF fausse' in (detail.get(a['paiement_id']) or '') for a in lot)
        return bons == len(lot) and lot, f'{bons} factures probables justes sur {len(lot)} ; {cle} référence RF à la clé fausse détectée'

    def referentiel():
        eu = set(base.execute('SELECT tiers_id, code FROM qualite_referentiel'))
        return eu == attendu_ref, f'{len(eu & attendu_ref)} défauts trouvés sur {len(attendu_ref)}, {len(eu - attendu_ref)} en trop'

    def bouclage():
        encaisse, affecte, propose, retenu, attente = base.execute('SELECT * FROM v_bouclage').fetchone()
        return encaisse == affecte + propose + retenu + attente and attente >= 0, f'écart de {(encaisse - affecte - propose - retenu - attente) / 100:.2f} EUR sur {encaisse / 100:.2f} EUR encaissés'.replace('.', ',')

    def balance():
        total = un('SELECT SUM(reste_cents) FROM v_balance_agee')
        reste = un('SELECT SUM(reste_cents) FROM v_facture_etat WHERE reste_cents > 0')
        sans = un('SELECT COUNT(*) FROM v_facture_etat WHERE reste_cents > 0 AND tranche_retard IS NULL')
        return total == reste and sans == 0, f'total des tranches {total / 100:.2f} EUR, reste dû {reste / 100:.2f} EUR, {sans} facture sans tranche'.replace('.', ',')

    def api():
        serveur = serveur_mock.creer_serveur(0)   # port libre choisi par le système
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        try:
            essai, _ = _base_essai(RELEVES, source_tiers=f'http://127.0.0.1:{serveur.server_address[1]}/tiers')
            nb_tiers = essai.execute('SELECT COUNT(*) FROM tiers').fetchone()[0]
            memes = dict(essai.execute('SELECT paiement_id, code FROM resultat')) == obtenu
            essai.close()
        finally:
            serveur.shutdown()
            serveur.server_close()
        return memes and nb_tiers == un('SELECT COUNT(*) FROM tiers'), f'{nb_tiers} tiers lus par GET /tiers ; résultats identiques : {oui(memes)}'

    def complet():
        ecarts = [a['paiement_id'] for a in attendus
                  if obtenu.get(a['paiement_id']) != a['resultat_attendu']
                  or '|'.join(drapeaux.get(a['paiement_id'], [])) != a['signalements_attendus']]
        return not ecarts and len(obtenu) == len(attendus), f'{len(attendus) - len(ecarts)} écritures conformes sur {len(attendus)}' + (f' ; écarts : {", ".join(ecarts[:5])}' if ecarts else '')

    nommes = {f.__name__: f for f in (chargement, releve_doublon, releve_solde, releve_format, releve_chaine, cles, proposition, ambiguite,
                                      trop_percu, doublon, facture_probable, referentiel, bouclage, balance, api, complet)}
    lignes, reussis = [], 0
    cas = _lire(RACINE / 'recette' / 'cas-de-test.csv')
    for c in cas:
        genre, _, cible = c['controle'].partition(':')
        try:
            ok, constat = {'code': par_code, 'scenario': par_scenario, 'signalement': par_signalement}[genre](cible) if cible else nommes[genre]()
        except Exception as erreur:   # un cas qui plante est un cas en échec, pas une recette interrompue
            ok, constat = False, f'erreur : {erreur!r}'
        reussis += bool(ok)
        lignes.append(f'| {c["id"]} | {c["user_story"] or "-"} | {c["regle"] or "-"} | {c["cas"]} | {c["resultat_attendu"]} | {constat} | {"Réussi" if ok else "**ÉCHEC**"} |')

    texte = ['# Rapport de recette', '',
             '> Fichier produit par `python executer.py`. Chaque ligne est un cas de `recette/cas-de-test.csv`, rejoué sur le jeu de données.', '',
             f'**{reussis} cas réussis sur {len(cas)}.**', '',
             '| Cas | User story | Règle | Situation | Résultat attendu | Résultat obtenu | Statut |',
             '| --- | --- | --- | --- | --- | --- | --- |', *lignes, '']
    sortie.mkdir(parents=True, exist_ok=True)
    (sortie / 'recette.md').write_text('\n'.join(texte), encoding='utf-8')
    return reussis, len(cas)


if __name__ == '__main__':
    reussis, total = lancer()
    print(f'Recette : {reussis} cas réussis sur {total} (rapport/recette.md)')
    sys.exit(0 if reussis == total else 1)
