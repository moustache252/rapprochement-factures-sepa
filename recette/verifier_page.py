#!/usr/bin/env python3
"""Compare chaque chiffre affiché dans le tableau de bord aux fichiers du dossier de rapports.

La page est relue comme un lecteur la voit : on prend le texte affiché, pas une donnée cachée. Les valeurs attendues
sont recalculées ici à partir de synthese.md et des fichiers CSV, sans passer par la base ni par le code qui a écrit la page.

Quatre contrôles :
  1. chaque nombre d'une phrase (<span data-c="clé">) est égal à la valeur recalculée ;
  2. chaque tableau (<table data-table="nom">) a les mêmes lignes, dans les mêmes termes, que les fichiers ;
  3. aucun chiffre n'est affiché sans marque : il échapperait au contrôle ;
  4. les fichiers eux-mêmes concordent entre eux (écarts et file de travail, taux et synthèse, attente et bouclage).

Usage : python recette/verifier_page.py [dossier de rapports]     (par défaut : rapport/)
"""
import csv
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from html.parser import HTMLParser
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MOIS = 'janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split()
VISIBLES = 10              # une longue liste montre dix lignes, la suite se déplie
SEUIL, OBJECTIF = 30, 80   # docs/03-specifications.md, section 3.9, et objectif O1 du cadrage
VIDES = {'meta', 'br', 'link', 'img', 'input', 'hr'}


# ---------------------------------------------------------------- lire la page
class Page(HTMLParser):
    def __init__(self, texte):
        super().__init__()
        self.pile, self.chiffres, self.tables, self.sans_marque, self.liens, self.balises = [], [], {}, [], [], set()
        self.table = self.ligne = None
        self.feed(texte)

    def handle_starttag(self, balise, attributs):
        a = dict(attributs)
        self.balises.add(balise)
        self.liens += [v for k, v in a.items() if k in ('href', 'src')]
        if balise == 'br' and self.ligne:
            self.ligne[-1] += ' '
        if balise in VIDES:
            return
        self.pile.append((balise, a))
        if 'data-c' in a:
            self.chiffres.append([a['data-c'], ''])
        if balise == 'table':
            self.table = self.tables.setdefault(a.get('data-table', '(sans nom)'), [])
        if balise == 'tr' and self._dans('tbody') and a.get('class') != 'groupe':
            self.ligne = []
            self.table.append(self.ligne)
        if balise == 'td' and self.ligne is not None:
            self.ligne.append('')

    def handle_endtag(self, balise):
        while self.pile and self.pile.pop()[0] != balise:
            pass
        if balise == 'tr':
            self.ligne = None

    def _dans(self, balise):
        return any(b == balise for b, _ in self.pile)

    def handle_data(self, texte):
        if self._dans('style') or self._dans('title'):
            return
        marque = any('data-c' in a for _, a in self.pile)
        if marque:
            self.chiffres[-1][1] += texte
        if self.ligne:
            self.ligne[-1] += texte
        elif not marque and re.search(r'\d', texte):
            self.sans_marque.append(texte.strip())


# ---------------------------------------------------------------- lire les rapports
def _csv(dossier, nom):
    with open(dossier / nom, newline='', encoding='utf-8-sig') as fh:
        return list(csv.DictReader(fh, delimiter=';'))


def _tableaux_md(texte):
    """Les tableaux Markdown de la synthèse : {premier intitulé de colonne: lignes}."""
    tables, courant = {}, None
    for ligne in texte.splitlines():
        if not ligne.startswith('|'):
            courant = None
            continue
        cellules = [x.strip() for x in ligne.strip('|').split('|')]
        if courant is None:
            courant = tables.setdefault(cellules[0], [])
        elif not set(ligne) <= set('|-: '):
            courant.append(cellules)
    return tables


def cents(texte):
    return int(re.sub(r'[^\d-]', '', texte))   # « 1 143 113,61 » -> 114311361


def eur(n):
    signe, n = ('-' if n < 0 else ''), abs(n)
    return f'{signe}{n // 100:,}'.replace(',', ' ') + f',{n % 100:02d} EUR'


def pct(a, b):
    if not b:
        return '–'
    return str((Decimal(100 * a) / b).quantize(Decimal('0.1'), ROUND_HALF_UP)).replace('.', ',') + ' %'


def jour(iso):
    return '/'.join(reversed(iso.split('-')))


def jour_long(iso):
    a, m, j = iso.split('-')
    return f'{"1er" if j == "01" else int(j)} {MOIS[int(m) - 1]} {a}'


def mois_long(iso):
    return f'{MOIS[int(iso[5:7]) - 1]} {iso[:4]}'


def periode(debut, fin):
    entier = debut[:8] == fin[:8] and debut.endswith('-01') and int(fin[8:]) >= 28
    return mois_long(fin) if entier else jour(fin)


def majuscule(texte):
    return texte[:1].upper() + texte[1:]


def net(texte):
    return re.sub(r'\s+', ' ', texte.replace('\u00a0', ' ')).strip()


def iban_colle(texte):
    """« LU71 7846 6865 » -> « LU7178466865 » : la page coupe les IBAN en groupes de quatre, pas les fichiers."""
    return re.sub(r'\b([A-Z]{2}\d{2}(?: [A-Z0-9]{4})+(?: [A-Z0-9]{1,3})?)\b', lambda m: m.group(1).replace(' ', ''), texte)


def attendus(dossier):
    """(chiffres attendus par clé, lignes attendues par tableau, désaccords entre les fichiers)."""
    synthese = (dossier / 'synthese.md').read_text(encoding='utf-8')
    md = _tableaux_md(synthese)
    ecarts, file_travail = _csv(dossier, 'ecarts.csv'), _csv(dossier, 'file-de-travail.csv')
    factures, tiers, taux = _csv(dossier, 'factures-ouvertes.csv'), _csv(dossier, 'tiers-a-verifier.csv'), _csv(dossier, 'taux-par-releve.csv')
    arrete = re.search(r'au (\d{4}-\d{2}-\d{2})', synthese).group(1)
    refuses = re.findall(r'^- `(.+?)` : REJETÉ, (.+)$', synthese, re.M)
    familles = {l[0]: l for l in md['Famille']}
    encaisse, lettre, propose, retenu, attente, ecart = (cents(x) for x in md['Encaissé'][0])
    nb_enc = sum(int(l[1]) for l in familles.values())
    nb_auto = int(familles['Rapprochement automatique'][1]) if 'Rapprochement automatique' in familles else 0
    releves = sorted(md['Relevé'], key=lambda l: l[3])

    montant = lambda lot, champ='montant_eur': sum(cents(l[champ]) for l in lot)
    ouverts = [e for e in ecarts if e['statut'] == 'ouvert']
    anciens = [e for e in ouverts if int(e['age_jours']) > SEUIL]
    en_retard = [f for f in factures if int(f['jours_retard']) > 0]
    inexpliques = sorted((e for e in ouverts if e['facture_nommee'] == 'non'), key=lambda e: (e['date_comptable'], e['paiement_id']), reverse=True)
    du_mois = [e for e in inexpliques if e['date_comptable'][:7] == arrete[:7]]
    dernier = taux[-1]
    objectif_dernier = pct(int(dernier['rapproches_seuls']), int(dernier['encaissements']))

    # ------------------------------------------------ les chiffres des phrases
    v = {
        'date_arrete': jour_long(arrete), 'mois_arrete': mois_long(arrete), 'seuil': SEUIL, 'objectif': f'{OBJECTIF} %',
        'nb_auto': nb_auto, 'nb_encaissements': nb_enc, 'taux_auto': pct(nb_auto, nb_enc),
        'nb_releves': len(releves), 'date_dernier_releve': jour_long(releves[-1][3]), 'fichier_dernier_releve': releves[-1][0], 'nb_refuses': len(refuses),
        'encaisse': eur(encaisse), 'ecart_bouclage': eur(ecart),
        'part_lettre': pct(lettre, encaisse), 'part_propose': pct(propose, encaisse), 'part_retenu': pct(retenu, encaisse), 'part_attente': pct(attente, encaisse),
        'nb_ecarts': len(file_travail), 'montant_ecarts': eur(montant(file_travail)), 'attente_ecarts': eur(attente),
        'nb_clos': len(ecarts) - len(ouverts), 'nb_ouverts': len(ouverts), 'montant_ouverts': eur(montant(ouverts)),
        'nb_anciens': len(anciens), 'montant_anciens': eur(montant(anciens)), 'age_max': max((int(e['age_jours']) for e in anciens), default=0),
        'suite_anciens': len(anciens) - VISIBLES, 'suite_taux': len(taux) - VISIBLES,
        'nb_anomalies': int(familles['Anomalie'][1]) if 'Anomalie' in familles else 0,
        'nb_propositions': int(familles['Proposition'][1]) if 'Proposition' in familles else 0,
        'nb_signalements': sum(l['code'] in ('RG-01', 'RG-02', 'RG-03') for l in file_travail),
        'nb_factures': int(re.search(r'Factures émises : \*\*(\d+)\*\*', synthese).group(1)),
        'nb_factures_ouvertes': len(factures), 'reste_du': eur(montant(factures, 'reste_eur')),
        'nb_factures_retard': len(en_retard), 'reste_retard': eur(montant(en_retard, 'reste_eur')),
        'nb_tiers_a_verifier': len({t['tiers_id'] for t in tiers if t['tiers_id']}), 'nb_payeurs_inconnus': sum(not t['tiers_id'] for t in tiers),
        'inexpliques': len(inexpliques), 'inexpliques_montant': eur(montant(inexpliques)),
        'inexpliques_mois': len(du_mois), 'inexpliques_mois_montant': eur(montant(du_mois)),
        'ouverts_sans_tiers': sum(not e['tiers_id'] for e in ouverts),
        'periode_derniere': majuscule(periode(dernier['date_debut'], dernier['date_fin'])), 'taux_dernier': objectif_dernier,
    }
    for code in ('CC-01', 'CC-02', 'Q02', 'A06'):
        v['tiers_' + code] = sum(t['code'] == code for t in tiers)
    for e in {e['equipe'] for e in anciens}:
        v['anciens_' + e] = sum(x['equipe'] == e for x in anciens)
    for l in taux:
        v['taux_' + l['date_fin']] = pct(int(l['rapproches_seuls']), int(l['encaissements']))
        v['periode_' + l['date_fin']] = periode(l['date_debut'], l['date_fin'])
    if len(taux) > 1:
        a, b = (Decimal(l['taux_pct'].replace(',', '.') or 0) for l in taux[-2:])
        v['delta_taux'] = str(abs(b - a)).replace('.', ',')

    par_tiers = {}
    for e in ouverts:
        if e['tiers_id']:
            par_tiers.setdefault(e['tiers_id'], []).append(e)
    rang = sorted(par_tiers.items(), key=lambda x: (-len(x[1]), -montant(x[1]), x[0]))
    if rang:
        premier, gros = rang[0][1], max(rang, key=lambda x: montant(x[1]))[1]
        v |= {'premier_tiers': premier[0]['raison_sociale'], 'premier_nb': len(premier), 'premier_montant': eur(montant(premier)),
              'exaequo': sum(len(l) == len(premier) for _, l in rang), 'premier_en_montant': gros[0]['raison_sociale'],
              'montant_du_premier_en_montant': eur(montant(gros)), 'suite_par-tiers': len(rang) - VISIBLES}

    # ------------------------------------------------ les lignes des tableaux
    def compter(lot, champ):
        n = {}
        for l in lot:
            n[l[champ]] = n.get(l[champ], 0) + 1
        return n

    def situation(f):
        if cents(f['retenu_conformite_eur']):
            return 'Payée, retenue par la conformité'
        if cents(f['propose_eur']):
            return 'Paiement proposé, à valider'
        return 'Payée en partie' if cents(f['lettre_eur']) else 'Aucun paiement rattaché'

    causes = []
    for famille in ('Anomalie', 'Proposition', 'Signalement'):
        lots = {}
        for e in ecarts:
            if e['famille'] == famille:
                lots.setdefault(e['libelle'], []).append(e)
        causes += [[lib, len(lot), eur(montant(lot)), eur(montant(lot, 'non_affecte_eur'))] for lib, lot in sorted(lots.items(), key=lambda x: (-len(x[1]), -montant(x[1])))]
    qui = lambda l: f'{l["equipe"]} {l["action"]}'
    payeur = lambda e: f'{e["payeur"] or "nom absent"} {e["tiers_id"] or "payeur non identifié"}'
    tranches = []
    for t in ('plus de 60 jours', '31 à 60 jours', '1 à 30 jours', 'non échue'):
        lot = [f for f in factures if f['tranche_retard'] == t]
        tranches += [[majuscule(t), len(lot), eur(montant(lot, 'reste_eur'))]] if lot else []
    parts = [('Lettré la facture est retrouvée et soldée, ou payée en partie', lettre), ('Proposé une facture est proposée, un gestionnaire doit valider', propose),
             ('Retenu le dossier KYC du tiers est expiré ou bloqué, la conformité décide', retenu),
             ('En attente aucune facture ne correspond, ou le client a payé trop ou deux fois', attente)]
    tables = {
        'bouclage': [[nom, eur(n), pct(n, encaisse)] for nom, n in parts],
        'taux': [[majuscule(periode(l['date_debut'], l['date_fin'])), l['encaissements'], l['rapproches_seuls'], pct(int(l['rapproches_seuls']), int(l['encaissements'])),
                  pct(int(l['cumul_rapproches_seuls']), int(l['cumul_encaissements']))] for l in taux],
        'causes': causes,
        'tiers': [[f'{t["nom"]} {t["tiers_id"] or "payeur non identifié"}', t['constat'], t['paiements'], eur(cents(t['montant_eur'])), qui(t)] for t in tiers],
        'anciens': [[f'{jour(e["date_comptable"])} {e["age_jours"]} jours', payeur(e), e['libelle'], eur(cents(e['montant_eur'])), qui(e)] for e in anciens],
        'tranches': tranches,
        'factures': [[f['facture_id'], f['raison_sociale'], jour(f['date_echeance']), f'{f["jours_retard"]} j' if int(f['jours_retard']) else 'non échue',
                      eur(cents(f['reste_eur'])), situation(f)] for f in sorted(factures, key=lambda f: (f['date_echeance'], f['facture_id']))],
        'par-tiers': [[f'{l[0]["raison_sociale"]} {tid}', len(l), eur(montant(l)),
                       ' ; '.join(f'{lib} ({n})' for lib, n in sorted(compter(l, 'libelle').items(), key=lambda x: (-x[1], next(e['cause'] for e in l if e['libelle'] == x[0]))))]
                      for tid, l in rang],
        'inexpliques': [[jour(e['date_comptable']), payeur(e), e['libelle'], eur(cents(e['montant_eur'])), qui(e)] for e in inexpliques],
        'releves-refuses': [list(r) for r in refuses],
    }

    # ------------------------------------------------ les fichiers entre eux
    accords = [
        ('ecarts.csv et file-de-travail.csv n\'ont pas les mêmes paiements ou les mêmes montants',
         sorted((e['paiement_id'], e['montant_eur']) for e in ecarts) == sorted((f['paiement_id'], f['montant_eur']) for f in file_travail)),
        ('ecarts.csv et file-de-travail.csv ne donnent pas la même équipe ou la même consigne',
         {(e['paiement_id'], e['equipe'], e['action']) for e in ecarts} == {(f['paiement_id'], f['equipe'], f['action']) for f in file_travail}),
        ('taux-par-releve.csv ne retombe pas sur synthese.md',
         (int(dernier['cumul_encaissements']), int(dernier['cumul_rapproches_seuls'])) == (nb_enc, nb_auto)
         and all(l['taux_pct'] + ' %' == pct(int(l['rapproches_seuls']), int(l['encaissements'])) for l in taux if int(l['encaissements']))),
        ('la part sans facture des écarts ne retombe pas sur « en attente »', montant(ecarts, 'non_affecte_eur') == attente),
        ('le bouclage de synthese.md ne tombe pas juste', encaisse == lettre + propose + retenu + attente + ecart),
        ('la colonne « ancien » de ecarts.csv ne suit pas la règle des 30 jours', all((e['ancien'] == 'oui') == (e in anciens) for e in ecarts)),
        ('les fiches en double diffèrent entre tiers-a-verifier.csv et qualite-referentiel.csv',
         {t['tiers_id'] for t in tiers if t['code'] == 'Q02'} == {l['tiers_id'] for l in _csv(dossier, 'qualite-referentiel.csv') if l['code'] == 'Q02'}),
        ('les paiements retenus diffèrent entre tiers-a-verifier.csv et file-de-travail.csv',
         sum(int(t['paiements']) for t in tiers if t['code'] == 'A06') == sum('A06' in f['signalements'] for f in file_travail)),
        ('les autres comptes diffèrent entre tiers-a-verifier.csv et file-de-travail.csv',
         sum(int(t['paiements']) for t in tiers if t['code'] in ('CC-01', 'CC-02') and t['tiers_id']) >= sum('A05' in f['signalements'] for f in file_travail)),
    ]
    return v, tables, [texte for texte, juste in accords if not juste]


# ---------------------------------------------------------------- comparer
class Controle:
    def __init__(self):
        self.problemes, self.nb_chiffres, self.nb_lignes, self.nb_tableaux = [], 0, 0, 0
        self.lus = {}

    def resume(self):
        if self.problemes:
            return f'{len(self.problemes)} DÉSACCORD(S) avec les rapports'
        return f'{self.nb_chiffres} chiffres et {self.nb_lignes} lignes de tableau égaux aux rapports'


def verifier(dossier=RACINE / 'rapport', texte=None):
    """texte : le contenu d'une page à juger à la place de celle du dossier (la recette s'en sert pour essayer une page truquée)."""
    dossier, bilan = Path(dossier), Controle()
    page = Page(texte if texte is not None else (dossier / 'tableau-de-bord.html').read_text(encoding='utf-8'))
    valeurs, tables, desaccords = attendus(dossier)
    bilan.problemes += desaccords
    for cle, affiche in page.chiffres:
        bilan.nb_chiffres += 1
        affiche = net(affiche)
        bilan.lus[cle] = affiche
        if cle not in valeurs:
            bilan.problemes.append(f'{cle} : affiché « {affiche} », inconnu des rapports')
        elif net(str(valeurs[cle])) != affiche:
            bilan.problemes.append(f'{cle} : la page affiche « {affiche} », les rapports donnent « {valeurs[cle]} »')
    for nom, lignes in tables.items():
        lues = [[iban_colle(net(x)) for x in l] for l in page.tables.get(nom, [])]
        voulues = [[net(str(x)) for x in l] for l in lignes]
        bilan.nb_tableaux += nom in page.tables
        bilan.nb_lignes += len(lues)
        if lues == voulues:
            continue
        ecart = next((f'la page dit {a}, les rapports disent {b}' for a, b in zip(lues, voulues) if a != b), f'{len(lues)} lignes affichées, {len(voulues)} attendues')
        bilan.problemes.append(f'tableau {nom} : {ecart}')
    bilan.problemes += [f'tableau {nom} : inconnu du contrôle' for nom in page.tables if nom not in tables]
    bilan.problemes += [f'chiffre sans marque, donc non contrôlé : « {t[:80]} »' for t in page.sans_marque]
    bilan.problemes += [f'la page dépend de l\'extérieur : {l}' for l in page.liens if re.match(r'(?i)(https?:)?//', l)]
    bilan.problemes += [f'la page contient une balise {b}' for b in sorted(page.balises & {'script', 'link', 'iframe', 'img'})]
    return bilan


if __name__ == '__main__':
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / 'rapport'
    controle = verifier(dossier)
    print(f'{dossier.name}/tableau-de-bord.html : {controle.resume()}')
    for probleme in controle.problemes:
        print(f'  - {probleme}')
    sys.exit(1 if controle.problemes else 0)
