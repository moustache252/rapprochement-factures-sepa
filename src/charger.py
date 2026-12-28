"""Chargement des trois sources dans la base : référentiel tiers (JSON ou API REST), factures (CSV), relevés (XML camt.053)."""
import csv
import json
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

from controles import iban_valide, nom_comparable, numeros_de_facture, reference_rf_valide

RACINE = Path(__file__).resolve().parent.parent
ESPACE_CAMT053 = 'urn:iso:std:iso:20022:tech:xsd:camt.053.001.02'
NS = {'c': ESPACE_CAMT053}
EN_MEMOIRE = ':memory:'


class ReleveRejete(Exception):
    """Le relevé n'est pas chargé : aucune de ses écritures n'entre dans la base."""


def en_cents(texte):
    return int((Decimal(texte) * 100).to_integral_value())


def creer_base(chemin):
    """chemin : un fichier, refait de zéro ; ou EN_MEMOIRE pour une base d'essai qui ne laisse rien derrière elle."""
    if chemin != EN_MEMOIRE:
        chemin = Path(chemin)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        if chemin.exists():
            chemin.unlink()
    base = sqlite3.connect(chemin)
    # la base est refaite de zéro à chaque passage : inutile d'attendre le disque après chaque instruction
    base.execute('PRAGMA synchronous = OFF')
    base.execute('PRAGMA journal_mode = MEMORY')
    base.executescript((RACINE / 'sql' / '01_schema.sql').read_text(encoding='utf-8'))
    return base


def _noter_nom(base, nom):
    if nom:
        base.execute('INSERT OR IGNORE INTO nom_compare VALUES (?, ?)', (nom, nom_comparable(nom)))


def charger_tiers(base, source):
    """source : un fichier JSON, ou l'adresse de l'API (http://.../tiers). Même structure dans les deux cas."""
    if str(source).startswith('http'):
        with urllib.request.urlopen(str(source), timeout=10) as reponse:
            contenu = json.load(reponse)
    else:
        contenu = json.loads(Path(source).read_text(encoding='utf-8'))
    for t in contenu['tiers']:
        base.execute('INSERT INTO tiers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (
            t['tiers_id'], t['raison_sociale'], t['pays'], t['iban'], t['bic'], t['statut_kyc'], t['niveau_risque'],
            t['date_derniere_revue'], t['date_prochaine_revue'], int(iban_valide(t['iban']))))
        _noter_nom(base, t['raison_sociale'])
    return len(contenu['tiers'])


def charger_factures(base, fichier, jusqu_au):
    """Charge les factures émises jusqu'à la date donnée. Une facture plus récente n'existait pas encore au moment jugé."""
    with open(fichier, newline='', encoding='utf-8-sig') as fh:
        lignes = [f for f in csv.DictReader(fh, delimiter=';') if f['date_emission'] <= jusqu_au]
    for f in lignes:
        base.execute('INSERT INTO facture VALUES (?, ?, ?, ?, ?, ?, ?)', (
            f['facture_id'], f['tiers_id'], f['date_emission'], f['date_echeance'], en_cents(f['montant_ttc']), f['devise'], f['reference_rf']))
    return len(lignes)


def _texte(noeud, chemin):
    trouve = noeud.find(chemin, NS)
    return trouve.text.strip() if trouve is not None and trouve.text else None


def _solde(releve, code):
    for bal in releve.findall('c:Bal', NS):
        if _texte(bal, 'c:Tp/c:CdOrPrtry/c:Cd') == code:
            cents = en_cents(_texte(bal, 'c:Amt'))
            return cents if _texte(bal, 'c:CdtDbtInd') == 'CRDT' else -cents
    raise ReleveRejete(f'solde {code} absent')


def _periode(releve):
    """Premier et dernier jour du relevé. FrToDt est facultatif dans la norme : à défaut, la première et la dernière date comptable."""
    dates = sorted(d.text for d in releve.findall('c:Ntry/c:BookgDt/c:Dt', NS)) or ['']
    return (_texte(releve, 'c:FrToDt/c:FrDtTm') or dates[0])[:10], (_texte(releve, 'c:FrToDt/c:ToDtTm') or dates[-1])[:10]


def par_date(fichiers):
    """Les relevés dans l'ordre de leur période, quel que soit le nom du fichier. Un fichier illisible passe en dernier : il sera refusé."""
    def cle(fichier):
        try:
            releve = ET.parse(fichier).getroot().find('c:BkToCstmrStmt/c:Stmt', NS)
        except ET.ParseError:
            releve = None
        return (_periode(releve)[0] if releve is not None else '9999', Path(fichier).name)
    return sorted(fichiers, key=cle)


def charger_releve(base, fichier):
    """Charge un relevé camt.053 après trois contrôles : format, relevé déjà chargé, cohérence des soldes.

    Renvoie le nombre d'écritures chargées. Lève ReleveRejete si un contrôle échoue.
    """
    fichier = Path(fichier)
    try:
        racine = ET.parse(fichier).getroot()
    except ET.ParseError as erreur:
        raise ReleveRejete(f'XML illisible ({erreur})')
    if racine.tag != f'{{{ESPACE_CAMT053}}}Document':
        raise ReleveRejete('format inattendu : le fichier n\'est pas un camt.053.001.02')

    msg_id = _texte(racine, 'c:BkToCstmrStmt/c:GrpHdr/c:MsgId')
    if base.execute('SELECT 1 FROM releve WHERE msg_id = ?', (msg_id,)).fetchone():
        raise ReleveRejete(f'relevé {msg_id} déjà chargé')

    releve = racine.find('c:BkToCstmrStmt/c:Stmt', NS)
    ouverture, cloture = _solde(releve, 'OPBD'), _solde(releve, 'CLBD')
    ecritures = []
    for ntry in releve.findall('c:Ntry', NS):
        detail = ntry.find('c:NtryDtls/c:TxDtls', NS)
        ecritures.append({
            'id': _texte(ntry, 'c:AcctSvcrRef'),
            'date': _texte(ntry, 'c:BookgDt/c:Dt'),
            'cents': en_cents(_texte(ntry, 'c:Amt')),
            'devise': ntry.find('c:Amt', NS).get('Ccy'),
            'sens': _texte(ntry, 'c:CdtDbtInd'),
            'payeur': _texte(detail, 'c:RltdPties/c:Dbtr/c:Nm'),
            'iban': _texte(detail, 'c:RltdPties/c:DbtrAcct/c:Id/c:IBAN'),
            'rf': _texte(detail, 'c:RmtInf/c:Strd/c:CdtrRefInf/c:Ref'),
            'libelle': _texte(detail, 'c:RmtInf/c:Ustrd'),
        })
    mouvement = sum(e['cents'] if e['sens'] == 'CRDT' else -e['cents'] for e in ecritures)
    if ouverture + mouvement != cloture:
        raise ReleveRejete(f'soldes incohérents : ouverture + mouvements = {(ouverture + mouvement) / 100:.2f}, clôture annoncée = {cloture / 100:.2f}')
    precedent = base.execute('SELECT solde_cloture_cents, msg_id FROM releve ORDER BY date_fin DESC LIMIT 1').fetchone()
    if precedent and precedent[0] != ouverture:
        raise ReleveRejete(f'rupture de chaîne : le solde d\'ouverture ne reprend pas la clôture du relevé {precedent[1]}')

    base.execute('INSERT INTO releve VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (
        msg_id, fichier.name, _texte(releve, 'c:Acct/c:Id/c:IBAN'),
        *_periode(releve),
        ouverture, cloture, len(ecritures)))
    for e in ecritures:
        base.execute('INSERT INTO paiement VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (
            e['id'], msg_id, e['date'], e['cents'], e['devise'], e['sens'], e['payeur'], e['iban'], e['rf'], e['libelle']))
        _noter_nom(base, e['payeur'])
        if e['sens'] != 'CRDT':
            continue
        if e['rf']:
            base.execute('INSERT INTO paiement_reference VALUES (?, ?, ?, ?)',
                         (e['id'], e['rf'].replace(' ', '').upper(), 'structuree', int(reference_rf_valide(e['rf']))))
        for numero in numeros_de_facture(e['libelle']):
            base.execute('INSERT INTO paiement_reference VALUES (?, ?, ?, 1)', (e['id'], numero, 'libelle'))
    return len(ecritures)


def executer_sql(base, nom):
    base.executescript((RACINE / 'sql' / nom).read_text(encoding='utf-8'))


def construire(chemin_base, source_tiers=None, date_arrete=None, releves=None):
    """Construit la base de bout en bout. Renvoie (connexion, journal du chargement).

    Sans date d'arrêté, la situation est jugée à la fin du dernier relevé chargé : déposer un relevé suffit à l'avancer.
    """
    base = creer_base(chemin_base)
    journal = []
    charger_tiers(base, source_tiers or RACINE / 'donnees' / 'tiers.json')
    for fichier in releves if releves is not None else par_date((RACINE / 'donnees' / 'releves').glob('*.xml')):
        try:
            nb = charger_releve(base, fichier)
            journal.append(f'`{Path(fichier).name}` : chargé, {nb} écritures, soldes cohérents')
        except ReleveRejete as rejet:
            journal.append(f'`{Path(fichier).name}` : REJETÉ, {rejet}')
            base.execute('INSERT INTO releve_refuse VALUES (?, ?)', (Path(fichier).name, str(rejet)))
    fin_des_releves = base.execute('SELECT MAX(date_fin) FROM releve').fetchone()[0] or ''
    base.execute("INSERT INTO parametre VALUES ('date_arrete', ?)", (date_arrete or fin_des_releves,))
    charger_factures(base, RACINE / 'donnees' / 'factures.csv', jusqu_au=max(date_arrete or '', fin_des_releves))
    base.commit()
    for script in ('02_rapprochement.sql', '03_qualite_referentiel.sql', '04_pilotage.sql', '05_concordance.sql', '06_tableau_de_bord.sql'):
        executer_sql(base, script)
    base.commit()
    return base, journal
