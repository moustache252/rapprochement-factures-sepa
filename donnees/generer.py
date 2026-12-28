#!/usr/bin/env python3
"""Génère le jeu de données synthétique de l'étude de cas.

Tout est inventé : sociétés, IBAN, montants. La graine est fixe, donc deux
exécutions donnent exactement les mêmes fichiers.

Sorties
  donnees/tiers.json                     référentiel tiers (réponse de GET /tiers)
  donnees/factures.csv                   factures émises
  donnees/releves/camt053-AAAA-MM.xml    relevés bancaires ISO 20022 (camt.053.001.02)
  recette/attendus/paiements.csv         résultat attendu pour chaque écriture du relevé
  recette/attendus/referentiel.csv       défauts de qualité attendus dans le référentiel

Usage : python donnees/generer.py
"""
import csv
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

RACINE = Path(__file__).resolve().parent.parent
rnd = random.Random(20261130)
DEBUT, FIN = date(2026, 9, 1), date(2026, 11, 30)   # période des relevés ; FIN = date d'arrêté
NB_TIERS, NB_FACTURES = 60, 400
SOCIETE = 'Fictilux Services S.A.'


# ---------------------------------------------------------------- clés de contrôle
def _num(s):
    """Lettres -> nombres (A=10 ... Z=35), comme le demandent l'IBAN et la référence RF."""
    return int(''.join(str(int(c, 36)) for c in s))


def chiffres(n):
    return ''.join(rnd.choice('0123456789') for _ in range(n))


def faire_iban(pays):
    if pays == 'LU':
        bban = chiffres(3) + chiffres(13)
    elif pays == 'DE':
        bban = chiffres(8) + chiffres(10)
    elif pays == 'BE':
        base = chiffres(10)
        bban = base + f'{int(base) % 97 or 97:02d}'
    else:  # FR : banque, guichet, compte, clé RIB
        bq, gu, cp = chiffres(5), chiffres(5), chiffres(11)
        bban = bq + gu + cp + f'{97 - (89 * int(bq) + 15 * int(gu) + 3 * int(cp)) % 97:02d}'
    return pays + f'{98 - _num(bban + pays + "00") % 97:02d}' + bban


def ref_rf(corps):
    """Référence structurée du créancier, ISO 11649 : RF + clé + corps."""
    return 'RF' + f'{98 - _num(corps + "RF00") % 97:02d}' + corps


def jour_ouvre(d):
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def plus_mois(d, n):
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, min(d.day, 28))


# ---------------------------------------------------------------- référentiel tiers
SYL = ['bel', 'kir', 'mos', 'val', 'tor', 'nex', 'dal', 'vin', 'ros', 'lum', 'gar', 'sen',
       'ard', 'ost', 'mer', 'fal', 'tiv', 'zel', 'cor', 'ban']
SECTEUR = ['Logistique', 'Conseil', 'Ingénierie', 'Transport', 'Industrie', 'Immobilier',
           'Distribution', 'Énergie', 'Informatique', 'Construction', 'Restauration', 'Santé']
FORME = {'LU': ['S.A.', 'S.à r.l.'], 'FR': ['SAS', 'SARL'], 'BE': ['SRL', 'SA'], 'DE': ['GmbH', 'AG']}
BIC = {'LU': ['FICALULL', 'FICBLULL', 'FICCLULL'], 'FR': ['FICAFRPP', 'FICBFRPP'],
       'BE': ['FICABEBB', 'FICBBEBB'], 'DE': ['FICADEFF', 'FICBDEFF']}
REVUE_MOIS = {'faible': 36, 'moyen': 24, 'eleve': 12}   # fréquence de revue KYC selon le risque

tiers, noms = [], set()
for i in range(1, NB_TIERS):          # le 60e sera le doublon d'un autre
    pays = rnd.choices(['LU', 'FR', 'BE', 'DE'], [50, 20, 20, 10])[0]
    while True:
        nom = ''.join(rnd.sample(SYL, rnd.choice([2, 2, 3]))).capitalize()
        nom = f'{nom} {rnd.choice(SECTEUR)} {rnd.choice(FORME[pays])}'
        if nom not in noms:
            noms.add(nom)
            break
    risque = rnd.choices(['faible', 'moyen', 'eleve'], [60, 30, 10])[0]
    duree = REVUE_MOIS[risque]
    derniere = FIN - timedelta(days=rnd.randint(30, duree * 30 - 45))
    tiers.append({
        'tiers_id': f'T{i:04d}', 'raison_sociale': nom, 'pays': pays, 'iban': faire_iban(pays),
        'bic': rnd.choice(BIC[pays]), 'statut_kyc': 'valide', 'niveau_risque': risque,
        'date_derniere_revue': derniere.isoformat(),
        'date_prochaine_revue': plus_mois(derniere, duree).isoformat(),
    })

# rôles particuliers, sur des tiers tous différents
melange = rnd.sample(tiers, len(tiers))
kyc_expire, kyc_bloque, en_revue = melange[0:3], melange[3:4], melange[4:6]
revue_depassee, iban_invalide, bic_manquant = melange[6:10], melange[10:12], melange[12:14]
original_doublon = melange[14]
vrai_iban = {t['tiers_id']: t['iban'] for t in tiers}   # l'IBAN d'où le tiers paie vraiment
defauts = []                                            # (tiers_id, code)

for t in kyc_expire + revue_depassee:                   # la date de revue est passée
    duree = REVUE_MOIS[t['niveau_risque']]
    derniere = FIN - timedelta(days=duree * 30 + rnd.randint(25, 200))
    t['date_derniere_revue'] = derniere.isoformat()
    t['date_prochaine_revue'] = plus_mois(derniere, duree).isoformat()
for t in kyc_expire:
    t['statut_kyc'] = 'expire'
for t in kyc_bloque:
    t['statut_kyc'] = 'bloque'
for t in en_revue:
    t['statut_kyc'] = 'en_revue'
for t in revue_depassee:                                # statut resté « valide » : défaut Q03
    defauts.append((t['tiers_id'], 'Q03'))
for t in iban_invalide:                                 # une faute de saisie dans le référentiel
    cle = int(t['iban'][2:4])
    t['iban'] = t['iban'][:2] + f'{(cle + 7) % 97 + 1:02d}' + t['iban'][4:]
    if t['iban'] == vrai_iban[t['tiers_id']]:
        raise SystemExit('IBAN non corrompu')
    defauts.append((t['tiers_id'], 'Q01'))
for t in bic_manquant:
    t['bic'] = ''
    defauts.append((t['tiers_id'], 'Q04'))

copie = dict(original_doublon)                          # le même tiers créé deux fois : Q02
copie['tiers_id'] = f'T{NB_TIERS:04d}'
copie['raison_sociale'] = re.sub(r'[.]', '', original_doublon['raison_sociale']).upper()
tiers.append(copie)
vrai_iban[copie['tiers_id']] = copie['iban']
defauts += [(original_doublon['tiers_id'], 'Q02'), (copie['tiers_id'], 'Q02')]

par_id = {t['tiers_id']: t for t in tiers}
particuliers = {t['tiers_id'] for t in kyc_expire + kyc_bloque + iban_invalide} | {original_doublon['tiers_id'], copie['tiers_id']}

# ---------------------------------------------------------------- factures
poids = [rnd.choice([1, 1, 2, 3, 5]) for _ in tiers]
montants, brouillon = set(), []
for _ in range(NB_FACTURES):
    t = rnd.choices(tiers, poids)[0]
    emission = jour_ouvre(DEBUT + timedelta(days=rnd.randint(0, 80)))
    while True:
        bas, haut = rnd.choices([(180, 3000), (3000, 9000), (9000, 18500)], [70, 25, 5])[0]
        cents = rnd.randint(bas * 100, haut * 100)
        if cents not in montants:                       # chaque montant est unique : pas d'ambiguïté cachée
            montants.add(cents)
            break
    brouillon.append({'tiers_id': t['tiers_id'], 'emission': emission, 'cents': cents})
brouillon.sort(key=lambda f: f['emission'])
factures = []
for n, f in enumerate(brouillon, 1):
    fid = f'FAC-2026-{n:05d}'
    factures.append({'facture_id': fid, 'tiers_id': f['tiers_id'], 'emission': f['emission'],
                     'echeance': f['emission'] + timedelta(days=30), 'cents': f['cents'],
                     'rf': ref_rf(fid.replace('-', ''))})

# ---------------------------------------------------------------- paiements
ecritures = []   # une ligne du relevé = un dictionnaire


def ecriture(jour, cents, attendu, scenario, payeur=None, iban=None, rf=None, libelle='', liens=(), sens='CRDT', visee=''):
    ecritures.append({'jour': jour_ouvre(jour), 'cents': cents, 'sens': sens, 'payeur': payeur, 'iban': iban,
                      'rf': rf, 'libelle': libelle, 'attendu': attendu, 'scenario': scenario,
                      'liens': list(liens), 'visee': visee, 'ordre': len(ecritures)})


def nom_banque(t):
    return t['raison_sociale'].upper()


def libelle_avec_numero(fid):
    return rnd.choice([fid, f'Facture {fid}', f'Paiement {fid.replace("-", " ")}', f'REGLEMENT {fid.replace("-", "")}',
                       f'fact. n° {fid.lower()} merci', f'{fid.replace("-", "/")} prestations'])


LIBELLE_VAGUE = ['Paiement facture', 'Règlement prestations', 'Virement fournisseur', 'Votre facture du mois', 'Paiement']

payables = []
for f in factures:
    f['paiement'] = jour_ouvre(f['emission'] + timedelta(days=int(rnd.triangular(4, 55, 24))))
    if f['paiement'] <= FIN and rnd.random() > 0.06:    # 6 % ne paient pas du tout
        payables.append(f)
rnd.shuffle(payables)
propres = [f for f in payables if f['tiers_id'] not in particuliers]
pris = set()


def tirer(n, source):
    lot = [f for f in source if f['facture_id'] not in pris][:n]
    pris.update(f['facture_id'] for f in lot)
    return lot


def payer(f, attendu, scenario, cents=None, jour=None, mode=None, iban=None, payeur=None):
    t = par_id[f['tiers_id']]
    mode = mode or rnd.choices(['rf', 'texte'], [70, 30])[0]
    ecriture(jour or f['paiement'], cents if cents is not None else f['cents'],
             attendu or ('RG-01' if mode == 'rf' else 'RG-02'), scenario,
             payeur=payeur or nom_banque(t), iban=iban or vrai_iban[t['tiers_id']],
             rf=f['rf'] if mode == 'rf' else None,
             libelle='' if mode == 'rf' else libelle_avec_numero(f['facture_id']), liens=[f['facture_id']])


# paiements groupés : un virement pour plusieurs factures du même tiers
par_tiers = {}
for f in payables:
    par_tiers.setdefault(f['tiers_id'], []).append(f)
groupes = [fs for fs in par_tiers.values() if len(fs) >= 3]
rnd.shuffle(groupes)
for k, fs in enumerate(groupes[:9]):
    lot = fs[:rnd.choice([2, 3])]
    pris.update(f['facture_id'] for f in lot)
    t = par_id[lot[0]['tiers_id']]
    total = sum(f['cents'] for f in lot)
    ecart = k == 8                                      # le 9e groupe ne paie pas la bonne somme
    ecriture(max(f['paiement'] for f in lot), total - 15000 if ecart else total, 'A08' if ecart else 'RG-03',
             'groupe_ecart' if ecart else 'groupe', payeur=nom_banque(t), iban=vrai_iban[t['tiers_id']],
             libelle=('Factures ' if k % 2 else '') + ' / '.join(f['facture_id'] for f in lot),
             liens=[f['facture_id'] for f in lot])

for f in tirer(12, propres):                            # aucune référence, mais IBAN connu et montant exact
    t = par_id[f['tiers_id']]
    ecriture(f['paiement'], f['cents'], 'RG-04', 'sans_reference', payeur=nom_banque(t), iban=t['iban'],
             libelle=rnd.choice(LIBELLE_VAGUE), liens=[f['facture_id']])
for f in tirer(6, payables):                            # paiement partiel
    payer(f, 'A01', 'partiel', cents=int(f['cents'] * rnd.uniform(0.4, 0.7)))
for f in tirer(3, [f for f in payables if f['paiement'] <= FIN - timedelta(days=14)]):   # partiel puis solde
    part = int(f['cents'] * 0.5)
    payer(f, 'A01', 'partiel_puis_solde', cents=part, mode='rf')
    payer(f, 'RG-01', 'partiel_puis_solde', cents=f['cents'] - part, jour=f['paiement'] + timedelta(days=9), mode='rf')
for f in tirer(4, payables):                            # trop-perçu
    payer(f, 'A02', 'trop_percu', cents=f['cents'] + rnd.randint(1000, 20000))
for f in tirer(5, [f for f in payables if f['paiement'] <= FIN - timedelta(days=7)]):    # payé deux fois
    mode = rnd.choice(['rf', 'texte'])
    payer(f, None, 'doublon_premier', mode=mode)
    payer(f, 'A03', 'doublon', jour=f['paiement'] + timedelta(days=rnd.randint(2, 5)), mode=mode)
for k, f in enumerate(tirer(7, propres)):               # référence fausse
    t = par_id[f['tiers_id']]
    faux = f'FAC-2026-9{rnd.randint(0, 9999):04d}'
    if k < 4:                                           # numéro de facture inexistant dans le libellé
        rf, lib = None, f'Facture {faux}'
    elif k < 6:                                         # référence RF bien formée, facture inexistante
        rf, lib = ref_rf(faux.replace('-', '')), ''
    else:                                               # référence RF avec une clé de contrôle fausse
        rf, lib = f['rf'][:2] + f'{(int(f["rf"][2:4]) + 3) % 97 + 1:02d}' + f['rf'][4:], ''
    ecriture(f['paiement'], f['cents'], 'A04', 'reference_inconnue', payeur=nom_banque(t), iban=t['iban'], rf=rf, libelle=lib, visee=f['facture_id'])
for f in tirer(5, payables):                            # ni référence, ni IBAN connu
    ecriture(f['paiement'], f['cents'], 'A07', 'non_identifie', payeur=rnd.choice(['M. ET MME EXEMPLE', 'COMPTE TIERS PAYEUR', 'SOCIETE INCONNUE']),
             iban=faire_iban(rnd.choice(['LU', 'FR', 'BE'])), libelle=rnd.choice(LIBELLE_VAGUE))
for f in tirer(7, propres):                             # bonne référence, payé depuis un autre compte
    t = par_id[f['tiers_id']]
    payer(f, None, 'iban_different', iban=faire_iban(t['pays']), payeur=nom_banque(t).rsplit(' ', 1)[0] + ' HOLDING')
for t in rnd.sample([t for t in tiers if t['tiers_id'] not in particuliers], 3):          # tiers connu, aucune facture de ce montant
    ecriture(DEBUT + timedelta(days=rnd.randint(20, 85)), rnd.choice([100000, 250000, 500000]), 'A07B', 'tiers_sans_facture',
             payeur=nom_banque(t), iban=t['iban'], libelle=rnd.choice(['Acompte', 'Avance sur commande', 'Provision']))
for f in tirer(len(payables), payables):                # tous les autres : paiement normal
    payer(f, None, 'normal')

mois = DEBUT
while mois <= FIN:                                      # frais bancaires, au débit : hors périmètre
    for jour, lib, cents in [(5, 'Frais de tenue de compte', 2450), (15, 'Commission sur virements SEPA', 1820), (27, 'Cotisation carte', 1500)]:
        ecriture(mois.replace(day=jour), cents, 'HORS', 'debit', libelle=lib, sens='DBIT')
    mois = plus_mois(mois, 1)

ecritures.sort(key=lambda e: (e['jour'], e['ordre']))
for n, e in enumerate(ecritures, 1):
    e['id'] = f'FIC{e["jour"]:%Y%m%d}-{n:04d}'

# signalements attendus : ils s'ajoutent au résultat dès que l'écriture est reliée à une facture
fact_par_id = {f['facture_id']: f for f in factures}
for e in ecritures:
    drapeaux = set()
    for fid in e['liens']:
        t = par_id[fact_par_id[fid]['tiers_id']]
        if e['attendu'] != 'RG-04' and e['iban'] != t['iban']:
            drapeaux.add('A05')
        if t['statut_kyc'] in ('expire', 'bloque'):
            drapeaux.add('A06')
    e['drapeaux'] = sorted(drapeaux)

# ---------------------------------------------------------------- écriture des fichiers
(RACINE / 'donnees' / 'releves').mkdir(parents=True, exist_ok=True)
(RACINE / 'recette' / 'attendus').mkdir(parents=True, exist_ok=True)

(RACINE / 'donnees' / 'tiers.json').write_text(
    json.dumps({'total': len(tiers), 'tiers': tiers}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

with open(RACINE / 'donnees' / 'factures.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, delimiter=';')
    w.writerow(['facture_id', 'tiers_id', 'date_emission', 'date_echeance', 'montant_ttc', 'devise', 'reference_rf'])
    for f in factures:
        w.writerow([f['facture_id'], f['tiers_id'], f['emission'], f['echeance'], f'{f["cents"] / 100:.2f}', 'EUR', f['rf']])

COMPTE = faire_iban('LU')


def euros(cents):
    return f'{cents / 100:.2f}'


def solde_xml(code, cents, jour):
    return (f'      <Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">{euros(abs(cents))}</Amt>'
            f'<CdtDbtInd>{"CRDT" if cents >= 0 else "DBIT"}</CdtDbtInd><Dt><Dt>{jour}</Dt></Dt></Bal>')


def ecriture_xml(e):
    x = [f'      <Ntry>', f'        <Amt Ccy="EUR">{euros(e["cents"])}</Amt>', f'        <CdtDbtInd>{e["sens"]}</CdtDbtInd>',
         '        <Sts>BOOK</Sts>', f'        <BookgDt><Dt>{e["jour"]}</Dt></BookgDt>', f'        <ValDt><Dt>{e["jour"]}</Dt></ValDt>',
         f'        <AcctSvcrRef>{e["id"]}</AcctSvcrRef>']
    if e['sens'] == 'DBIT':
        x.append('        <BkTxCd><Domn><Cd>ACMT</Cd><Fmly><Cd>MDOP</Cd><SubFmlyCd>CHRG</SubFmlyCd></Fmly></Domn></BkTxCd>')
        x.append(f'        <NtryDtls><TxDtls><RmtInf><Ustrd>{escape(e["libelle"])}</Ustrd></RmtInf></TxDtls></NtryDtls>')
    else:
        x.append('        <BkTxCd><Domn><Cd>PMNT</Cd><Fmly><Cd>RCDT</Cd><SubFmlyCd>ESCT</SubFmlyCd></Fmly></Domn></BkTxCd>')
        x.append('        <NtryDtls><TxDtls>')
        x.append('          <Refs><EndToEndId>NOTPROVIDED</EndToEndId></Refs>')
        x.append(f'          <RltdPties><Dbtr><Nm>{escape(e["payeur"])}</Nm></Dbtr><DbtrAcct><Id><IBAN>{e["iban"]}</IBAN></Id></DbtrAcct></RltdPties>')
        if e['rf']:
            x.append(f'          <RmtInf><Strd><CdtrRefInf><Tp><CdOrPrtry><Cd>SCOR</Cd></CdOrPrtry></Tp><Ref>{e["rf"]}</Ref></CdtrRefInf></Strd></RmtInf>')
        else:
            x.append(f'          <RmtInf><Ustrd>{escape(e["libelle"])}</Ustrd></RmtInf>')
        x.append('        </TxDtls></NtryDtls>')
    x.append('      </Ntry>')
    return '\n'.join(x)


solde = 12500000   # 125 000,00 EUR à l'ouverture
mois, seq = DEBUT, 0
while mois <= FIN:
    seq += 1
    fin_mois = plus_mois(mois, 1) - timedelta(days=1)
    lot = [e for e in ecritures if mois <= e['jour'] <= fin_mois]
    cloture = solde + sum(e['cents'] if e['sens'] == 'CRDT' else -e['cents'] for e in lot)
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.02">
  <BkToCstmrStmt>
    <GrpHdr><MsgId>FICT-STMT-{mois:%Y%m}</MsgId><CreDtTm>{fin_mois}T23:30:00</CreDtTm></GrpHdr>
    <Stmt>
      <Id>STMT-{mois:%Y-%m}</Id>
      <ElctrncSeqNb>{seq}</ElctrncSeqNb>
      <CreDtTm>{fin_mois}T23:30:00</CreDtTm>
      <FrToDt><FrDtTm>{mois}T00:00:00</FrDtTm><ToDtTm>{fin_mois}T23:59:59</ToDtTm></FrToDt>
      <Acct><Id><IBAN>{COMPTE}</IBAN></Id><Ccy>EUR</Ccy><Ownr><Nm>{SOCIETE}</Nm></Ownr><Svcr><FinInstnId><BIC>FICALULL</BIC></FinInstnId></Svcr></Acct>
{solde_xml('OPBD', solde, mois)}
{solde_xml('CLBD', cloture, fin_mois)}
{chr(10).join(ecriture_xml(e) for e in lot)}
    </Stmt>
  </BkToCstmrStmt>
</Document>
'''
    (RACINE / 'donnees' / 'releves' / f'camt053-{mois:%Y-%m}.xml').write_text(xml, encoding='utf-8')
    solde, mois = cloture, plus_mois(mois, 1)

with open(RACINE / 'recette' / 'attendus' / 'paiements.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, delimiter=';')
    w.writerow(['paiement_id', 'scenario', 'resultat_attendu', 'signalements_attendus', 'factures', 'facture_probable'])
    for e in ecritures:
        w.writerow([e['id'], e['scenario'], e['attendu'], '|'.join(e['drapeaux']), '|'.join(e['liens']), e['visee']])

with open(RACINE / 'recette' / 'attendus' / 'referentiel.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, delimiter=';')
    w.writerow(['tiers_id', 'code'])
    w.writerows(sorted(defauts))

comptes = {}
for e in ecritures:
    comptes[e['attendu']] = comptes.get(e['attendu'], 0) + 1
print(f'{len(tiers)} tiers, {len(factures)} factures, {len(ecritures)} écritures')
print('résultats attendus :', dict(sorted(comptes.items())))
print('signalements attendus :', sum('A05' in e['drapeaux'] for e in ecritures), 'A05,', sum('A06' in e['drapeaux'] for e in ecritures), 'A06')
