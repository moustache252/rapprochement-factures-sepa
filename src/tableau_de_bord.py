"""Écrit le tableau de bord des écarts : une page HTML autonome, et les trois tables CSV qui la nourrissent.

La page est refaite à chaque passage du moteur. Elle tient dans un seul fichier : ni bibliothèque, ni script, ni lien
vers un site. Aucun chiffre n'y est écrit à la main :
  - chaque nombre d'une phrase passe par c(clé, texte), qui le marque <span data-c="clé"> ;
  - chaque tableau porte un nom, <table data-table="nom">.
recette/verifier_page.py relit ces marques et les compare aux fichiers de rapport/. Un nombre sans marque est une erreur.
"""
import re
from html import escape
from pathlib import Path

from rapport import SORTIE, ecrire_csv, euros

NOM_PAGE = 'tableau-de-bord.html'
MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
NB_COLONNES_MAX = 6      # le graphique montre les six derniers relevés (quatre sur téléphone), le tableau les montre tous
NB_LIGNES_VISIBLES = 10  # au-delà, une longue liste se déplie
INSECABLE = '\u00a0'


# ---------------------------------------------------------------- mise en forme
def c(cle, texte):
    """Un chiffre affiché dans une phrase, marqué pour être contrôlé."""
    return f'<span data-c="{cle}">{escape(str(texte))}</span>'


def eur(cents):
    return euros(cents).replace(' ', INSECABLE) + INSECABLE + 'EUR'


def pct(valeur):
    return '–' if valeur is None else f'{valeur:.1f}'.replace('.', ',') + INSECABLE + '%'


def part(a, b):
    return None if not b else 100 * a / b


def jour(iso):
    return f'{iso[8:10]}/{iso[5:7]}/{iso[:4]}'


def jour_long(iso):
    return f'{"1er" if iso[8:10] == "01" else int(iso[8:10])} {MOIS[int(iso[5:7]) - 1]} {iso[:4]}'


def mois_long(iso):
    return f'{MOIS[int(iso[5:7]) - 1]} {iso[:4]}'


def periode(debut, fin):
    """« novembre 2026 » pour un relevé qui commence le 1er du mois et finit à la fin du même mois, sinon la date de fin."""
    plein = debut[:7] == fin[:7] and debut[8:10] == '01' and int(fin[8:10]) >= 28
    return mois_long(fin) if plein else jour(fin)


def pl(n, singulier, pluriel):
    return singulier if n <= 1 else pluriel


def iban_lisible(texte):
    """Coupe un IBAN en groupes de quatre : il se lit mieux et passe à la ligne sans déborder."""
    mots = []
    for mot in texte.split(' '):
        nu = mot.rstrip('.,;')
        if len(nu) >= 14 and nu[:2].isalpha() and nu[2:4].isdigit() and nu.isalnum():
            mot = ' '.join(nu[i:i + 4] for i in range(0, len(nu), 4)) + mot[len(nu):]
        mots.append(mot)
    return ' '.join(mots)


def _ligne(entetes, cellules):
    # une cellule = un seul bloc : sur téléphone, il se pose à côté de son intitulé
    return '<tr>' + ''.join(f'<td class="{cl}{" vide" if cellule == "" else ""}" data-label="{escape(t)}"><div>{cellule}</div></td>'
                            for (t, cl), cellule in zip(entetes, cellules)) + '</tr>'


def tableau(nom, entetes, lignes, pied=None, classe=''):
    """lignes : des listes de cellules déjà en HTML, ou une chaîne pour un titre de groupe."""
    x = [f'<table data-table="{nom}" class="{classe}"><thead><tr>',
         *(f'<th class="{cl}">{escape(t)}</th>' for t, cl in entetes), '</tr></thead><tbody>']
    for ligne in lignes:
        if isinstance(ligne, str):
            x.append(f'<tr class="groupe"><th colspan="{len(entetes)}">{ligne}</th></tr>')
            continue
        x.append(_ligne(entetes, ligne))
    x.append('</tbody>')
    if pied:
        x.append('<tfoot>' + _ligne(entetes, pied) + '</tfoot>')
    return ''.join(x) + '</table>'


def typographie(html):
    """Espace insécable devant ; : ? ! » et après « : la ponctuation ne part jamais seule à la ligne."""
    return re.sub(' (?=[;:?!»])', INSECABLE, html).replace('« ', '«' + INSECABLE)


def deux_lignes(titre, dessous):
    return f'{escape(titre)}<br><small>{escape(dessous)}</small>'


def liste(nom, entetes, lignes, quoi):
    """Un tableau dont la suite se déplie : les premières lignes se lisent d'un coup d'œil, rien n'est retiré."""
    x = tableau(nom, entetes, lignes[:NB_LIGNES_VISIBLES])
    suite = lignes[NB_LIGNES_VISIBLES:]
    if suite:
        x += f'<details><summary>Voir {pl(len(suite), "le suivant", "les " + c("suite_" + nom, len(suite)) + " " + quoi + " suivants")}</summary>{tableau(nom, entetes, suite)}</details>'
    return x


# ---------------------------------------------------------------- les trois tables
def ecrire_tables(base, sortie):
    q = lambda sql: base.execute(sql).fetchall()
    oui = lambda v: 'oui' if v else 'non'
    virgule = lambda v: '' if v is None else str(v).replace('.', ',')
    ecrire_csv(sortie, 'taux-par-releve.csv',
               ['fichier', 'date_debut', 'date_fin', 'encaissements', 'rapproches_seuls', 'taux_pct', 'cumul_encaissements', 'cumul_rapproches_seuls', 'taux_cumule_pct'],
               [[*r[:5], virgule(r[5]), r[6], r[7], virgule(r[8])] for r in q(
                   """SELECT fichier, date_debut, date_fin, nb_encaissements, nb_auto, taux, cumul_encaissements, cumul_auto, taux_cumule
                      FROM v_taux_par_releve ORDER BY date_fin""")])
    ecrire_csv(sortie, 'ecarts.csv',
               ['paiement_id', 'date_comptable', 'age_jours', 'montant_eur', 'non_affecte_eur', 'payeur', 'tiers_id', 'raison_sociale', 'famille',
                'cause', 'libelle', 'signalements', 'statut', 'ancien', 'facture_nommee', 'equipe', 'action'],
               [[r[0], r[1], r[2], euros(r[3]), euros(r[4]), *r[5:13], oui(r[13]), oui(r[14]), r[15], r[16]] for r in q(
                   """SELECT paiement_id, date_comptable, age_jours, montant_cents, non_affecte_cents, payeur_nom, COALESCE(tiers_id, ''), COALESCE(raison_sociale, ''),
                             famille, cause, cause_libelle, COALESCE(signalements, ''), statut, ancien, explique, equipe, action
                      FROM v_ecart ORDER BY date_comptable, paiement_id""")])
    ecrire_csv(sortie, 'tiers-a-verifier.csv',
               ['code', 'controle', 'tiers_id', 'nom', 'paiements', 'montant_eur', 'constat', 'equipe', 'action'],
               [[*r[:5], euros(r[5]), *r[6:]] for r in q(
                   """SELECT code, libelle, COALESCE(tiers_id, ''), nom, nb_paiements, montant_cents, detail, equipe, action
                      FROM v_tiers_a_verifier ORDER BY ordre, nb_paiements DESC, montant_cents DESC, nom""")])


# ---------------------------------------------------------------- la page
def bloc_tete(q, p):
    enc, lettre, propose, retenu, attente = q('SELECT encaisse_cents, affecte_cents, propose_cents, retenu_cents, en_attente_cents FROM v_bouclage')[0]
    ecart = enc - lettre - propose - retenu - attente
    nb_enc, nb_auto, taux = q('SELECT cumul_encaissements, cumul_auto, taux_cumule FROM v_taux_par_releve ORDER BY date_fin DESC LIMIT 1')[0]
    fichier, fin = q('SELECT fichier, date_fin FROM releve ORDER BY date_fin DESC LIMIT 1')[0]
    nb_releves = q('SELECT COUNT(*) FROM releve')[0][0]
    refuses = q('SELECT fichier, raison FROM releve_refuse')
    ouverts, m_ouverts, anciens, m_anciens = q("""SELECT COUNT(*), COALESCE(SUM(montant_cents), 0), COALESCE(SUM(ancien), 0), COALESCE(SUM(CASE WHEN ancien THEN montant_cents END), 0)
                                                  FROM v_ecart WHERE statut = 'ouvert'""")[0]
    nb_f, reste, retard = q('SELECT COUNT(*), COALESCE(SUM(reste_cents), 0), COALESCE(SUM(jours_retard > 0), 0) FROM v_facture_etat WHERE reste_cents > 0')[0]
    objectif = float(p['objectif_taux_auto'])
    atteint = taux is not None and taux >= objectif

    alerte = ''
    if refuses:
        alerte = ('<div class="alerte"><strong>' + c('nb_refuses', len(refuses)) + pl(len(refuses), ' relevé refusé.', ' relevés refusés.')
                  + '</strong> Les chiffres de cette page n\'en tiennent pas compte.'
                  + tableau('releves-refuses', [('Fichier', 'fichier'), ('Raison', '')], [[escape(f), escape(r)] for f, r in refuses]) + '</div>')

    parts = [('lettre', 'Lettré', 'la facture est retrouvée et soldée, ou payée en partie', lettre),
             ('propose', 'Proposé', 'une facture est proposée, un gestionnaire doit valider', propose),
             ('retenu', 'Retenu', 'le dossier KYC du tiers est expiré ou bloqué, la conformité décide', retenu),
             ('attente', 'En attente', 'aucune facture ne correspond, ou le client a payé trop ou deux fois', attente)]
    barre = ''.join(f'<i class="p-{cle}" style="flex-grow:{cents}">' + (c('part_' + cle, pct(part(cents, enc))) if part(cents, enc) >= 12 else '') + '</i>'
                    for cle, _, _, cents in parts if cents and enc)
    detail = tableau('bouclage', [('Où est l\'argent', ''), ('Montant', 'num'), ('Part', 'num')],
                     [[f'<b class="pastille p-{cle}"></b>{titre}<br><small>{explication}</small>', eur(cents), pct(part(cents, enc))] for cle, titre, explication, cents in parts],
                     pied=['Total encaissé', c('encaisse', eur(enc)), ''])
    verdict = (f'<p class="verdict bon">✓ Le compte est bon : écart de {c("ecart_bouclage", eur(ecart))}</p>' if ecart == 0 else
               f'<p class="verdict mauvais">✗ Le compte ne tombe pas juste : écart de {c("ecart_bouclage", eur(ecart))}. Ne pas utiliser ces chiffres avant de l\'avoir expliqué.</p>')
    tuile = lambda titre, valeur, dessous: f'<div class="tuile"><p>{titre}</p><strong>{valeur}</strong><small>{dessous}</small></div>'
    return f'''<header>
<h1>Tableau de bord des écarts</h1>
<p class="sous">Factures, paiements SEPA et référentiel des tiers de Fictilux Services. Société, clients et montants inventés pour une étude de cas.</p>
{alerte}
<p class="phrase">Au {c('date_arrete', jour_long(p['date_arrete']))}, le moteur a retrouvé seul la facture de {c('nb_auto', nb_auto)} {pl(nb_auto, 'encaissement', 'encaissements')} sur {c('nb_encaissements', nb_enc)}.
{c('nb_ouverts', ouverts)}{INSECABLE}{pl(ouverts, 'écart attend', 'écarts attendent')} encore une décision, dont {c('nb_anciens', anciens)} depuis plus de {c('seuil', p['seuil_anciennete_jours'])} jours.</p>
<p class="sous">Dernier relevé chargé : {c('date_dernier_releve', jour_long(fin))} ({c('fichier_dernier_releve', fichier)}). {c('nb_releves', nb_releves)} {pl(nb_releves, 'relevé lu', 'relevés lus')} en tout.</p>
<div class="tuiles">
{tuile('Rapprochés sans intervention', c('taux_auto', pct(taux)), ('✓ ' if atteint else '✗ sous ') + "l'objectif de " + c('objectif', p['objectif_taux_auto'] + INSECABLE + '%') + (' est atteint' if atteint else ''))}
{tuile('Écarts encore ouverts', c('nb_ouverts', ouverts), c('montant_ouverts', eur(m_ouverts)) + ' de paiements')}
{tuile('Depuis plus de ' + c('seuil', p['seuil_anciennete_jours']) + ' jours', c('nb_anciens', anciens), c('montant_anciens', eur(m_anciens)) + ' de paiements')}
{tuile('Factures non soldées', c('nb_factures_ouvertes', nb_f), c('reste_du', eur(reste)) + ' à recevoir, ' + c('nb_factures_retard', retard) + ' en retard')}
</div>
</header>
<section id="bouclage">
<h2>Chaque euro encaissé est-il retrouvé ?</h2>
{verdict}
<div class="barre">{barre}</div>
{detail}
</section>'''


def bloc_taux(q, p):
    lignes = q('SELECT date_debut, date_fin, nb_encaissements, nb_auto, taux, cumul_encaissements, cumul_auto, taux_cumule FROM v_taux_par_releve ORDER BY date_fin')
    dernier = lignes[-1]
    phrase = f'{c("periode_derniere", periode(dernier[0], dernier[1]).capitalize())} : {c("taux_dernier", pct(dernier[4]))} des encaissements rapprochés sans intervention'
    if len(lignes) > 1 and dernier[4] is not None and lignes[-2][4] is not None:
        delta = round(dernier[4] - lignes[-2][4], 1)
        ecart = f'{abs(delta):.1f}'.replace('.', ',')
        sens = 'comme ' if delta == 0 else c('delta_taux', ecart) + pl(abs(delta), ' point', ' points') + (' de plus' if delta > 0 else ' de moins') + " qu'"
        phrase += f', {sens}au relevé précédent'
    montres = lignes[-NB_COLONNES_MAX:]
    large = lambda i: ' large' if i < len(montres) - 4 else ''   # colonne montrée seulement quand la place le permet
    colonnes = ''.join(
        f'<div class="colonne{large(i)}"><span class="valeur">{c(f"taux_{l[1]}", pct(l[4]))}</span><i style="height:{(l[4] or 0) * 1.5:.0f}px"></i></div>'
        for i, l in enumerate(montres))
    axes = ''.join(f'<span class="{large(i).strip()}">{c(f"periode_{l[1]}", periode(l[0], l[1]))}</span>' for i, l in enumerate(montres))
    objectif = p['objectif_taux_auto']
    recents = ''
    if len(lignes) > 4:
        recents = f'<p class="{"note" if len(lignes) > NB_COLONNES_MAX else "note etroit"}">Le graphique montre les relevés les plus récents.</p>'
    entetes = [('Relevé', 'date'), ('Encaissements', 'num'), ('Rapprochés seuls', 'num'), ('Taux', 'num'), ('Taux en cumul', 'num')]
    detail = [[periode(l[0], l[1]).capitalize(), l[2], l[3], pct(l[4]), pct(l[7])] for l in lignes]
    anciens = ''
    if len(detail) > NB_LIGNES_VISIBLES:   # dans l'ordre du temps : ce sont les premiers relevés qui se replient
        plus_vieux = detail[:-NB_LIGNES_VISIBLES]
        anciens = (f'<details><summary>Voir {pl(len(plus_vieux), "le relevé plus ancien", "les " + c("suite_taux", len(plus_vieux)) + " relevés plus anciens")}</summary>'
                   f'{tableau("taux", entetes, plus_vieux)}</details>')
    return f'''<section id="taux">
<h2>Combien d'encaissements se rapprochent sans intervention ?</h2>
<p>{phrase}. Depuis le premier relevé : {c('taux_auto', pct(dernier[7]))}.</p>
<div class="deux">
<figure><figcaption>Objectif : {c('objectif', objectif + INSECABLE + '%')}</figcaption><div class="trace">{colonnes}<div class="objectif" style="bottom:{float(objectif) * 1.5:.0f}px"></div></div><div class="axe">{axes}</div>{recents}</figure>
<div>{anciens}{tableau('taux', entetes, detail[-NB_LIGNES_VISIBLES:])}</div>
</div>
</section>'''


GROUPES_DE_CAUSES = [('Anomalie', 'anomalies', 'Anomalies : le moteur n\'a pas pu rapprocher'),
                     ('Proposition', 'propositions', 'Propositions : une facture est trouvée, quelqu\'un doit confirmer'),
                     ('Signalement', 'signalements', 'Rapprochés, mais signalés : la facture est la bonne, le tiers pose question')]


def bloc_causes(q, p):
    causes = q('SELECT famille, cause, cause_libelle, nb, montant_cents, non_affecte_cents FROM v_ecarts_par_cause ORDER BY nb DESC, montant_cents DESC')
    total, clos = q("SELECT COUNT(*), COALESCE(SUM(statut = 'clos'), 0) FROM v_ecart")[0]
    maxi = max((l[3] for l in causes), default=1)
    lignes = []
    for famille, cle, titre in GROUPES_DE_CAUSES:
        lot = [l for l in causes if l[0] == famille]
        lignes.append(f'{titre} <b>{c("nb_" + cle, sum(l[3] for l in lot))}</b>')
        lignes += [[escape(l[2]), f'<span class="mesure"><i style="width:calc((100% - 44px) * {l[3] / maxi:.4f})"></i><span>{l[3]}</span></span>', eur(l[4]), eur(l[5])] for l in lot]
    note = ''
    if clos:
        note = (f' {c("nb_clos", clos)} {pl(clos, "est déjà réglé", "sont déjà réglés")} : un second paiement a soldé la facture. Il en reste {c("nb_ouverts", total - clos)} à traiter.')
    return f'''<section id="causes">
<h2>D'où viennent les écarts ?</h2>
<p>{c('nb_ecarts', total)} {pl(total, 'écart relevé', 'écarts relevés')} depuis le premier relevé, {pl(total, 'avec sa cause', 'chacun avec sa cause')}.{note}</p>
{tableau('causes', [('Cause', ''), ('Nombre', 'barres'), ('Montant des paiements', 'num'), ('Dont sans facture en face', 'num')], lignes,
         pied=['Total', c('nb_ecarts', total), c('montant_ecarts', eur(sum(l[4] for l in causes))), c('attente_ecarts', eur(sum(l[5] for l in causes)))])}
<p class="note">« Sans facture en face » : la part du paiement qui n'est rattachée à aucune facture. Le total est la somme « en attente » du contrôle plus haut.</p>
</section>'''


GROUPES_DE_TIERS = [('CC-01', 'Nom et IBAN qui ne vont pas ensemble'), ('CC-02', 'Compte inconnu du référentiel'),
                    ('Q02', 'Fiche en double'), ('A06', 'Dossier KYC expiré ou bloqué')]


def bloc_tiers(q, p):
    tiers = q('SELECT code, tiers_id, nom, nb_paiements, montant_cents, detail, equipe, action FROM v_tiers_a_verifier ORDER BY ordre, nb_paiements DESC, montant_cents DESC, nom')
    distincts = len({l[1] for l in tiers if l[1]})
    inconnus = sum(1 for l in tiers if not l[1])
    lignes = []
    for code, titre in GROUPES_DE_TIERS:
        lot = [l for l in tiers if l[0] == code]
        lignes.append(f'{titre} <b>{c("tiers_" + code, len(lot))}</b>')
        lignes += [[deux_lignes(l[2], l[1] or 'payeur non identifié'), escape(iban_lisible(l[5])), l[3], eur(l[4]), deux_lignes(l[6], l[7])] for l in lot]
    suite = f', et {c("nb_payeurs_inconnus", inconnus)} {pl(inconnus, "payeur ne se rattache", "payeurs ne se rattachent")} à aucun tiers' if inconnus else ''
    return f'''<section id="tiers">
<h2>Quels tiers ont des données qui ne concordent pas ?</h2>
<p>{c('nb_tiers_a_verifier', distincts)} tiers à vérifier{suite}. On compare trois sources : la facture, le relevé de la banque et la fiche du référentiel. Un tiers peut figurer dans deux listes.</p>
{tableau('tiers', [('Tiers', 'nom'), ('Ce qui ne va pas', ''), ('Paiements', 'num'), ('Montant', 'num'), ('Qui doit agir', 'qui')], lignes)}
</section>'''


def bloc_anciens(q, p):
    anciens = q("""SELECT date_comptable, age_jours, payeur_nom, tiers_id, cause_libelle, montant_cents, equipe, action FROM v_ecart
                   WHERE ancien ORDER BY date_comptable, paiement_id""")
    equipes = q('SELECT equipe, COUNT(*) FROM v_ecart WHERE ancien GROUP BY equipe ORDER BY 2 DESC, 1')
    seuil = c('seuil', p['seuil_anciennete_jours'])
    if not anciens:
        corps = f'<p>Aucun écart ouvert n\'a plus de {seuil} jours.</p>'
    else:
        repartition = ', '.join(f'{c("anciens_" + e, n)} pour l\'équipe {escape(e)}' for e, n in equipes)
        corps = (f'<p>{c("nb_anciens", len(anciens))} {pl(len(anciens), "écart", "écarts")} : {repartition}. Le plus ancien attend depuis {c("age_max", anciens[0][1])} jours.</p>'
                 + liste('anciens', [('Depuis', 'date'), ('Payeur', 'nom'), ('Cause', ''), ('Montant', 'num'), ('Qui doit agir', 'qui')],
                         [[f'{jour(l[0])}<br><small>{l[1]} jours</small>', deux_lignes(l[2] or 'nom absent', l[3] or 'payeur non identifié'), escape(l[4]), eur(l[5]), deux_lignes(l[6], l[7])]
                          for l in anciens], 'écarts'))
    return f'''<section id="anciens">
<h2>Quels écarts traînent depuis plus de {seuil} jours ?</h2>
{corps}
</section>'''


def situation(lettre, propose, retenu):
    if retenu:
        return 'Payée, retenue par la conformité'
    if propose:
        return 'Paiement proposé, à valider'
    return 'Payée en partie' if lettre else 'Aucun paiement rattaché'


def question_factures(q, p):
    total = q('SELECT COUNT(*) FROM facture')[0][0]
    nb, reste, retard, m_retard = q("""SELECT COUNT(*), COALESCE(SUM(reste_cents), 0), COALESCE(SUM(jours_retard > 0), 0), COALESCE(SUM(CASE WHEN jours_retard > 0 THEN reste_cents END), 0)
                                       FROM v_facture_etat WHERE reste_cents > 0""")[0]
    if not nb:
        return f'<p class="reponse">Aucune : les {c("nb_factures", total)} factures émises sont soldées.</p>'
    tranches = q("""SELECT tranche_retard, nb_factures, reste_cents FROM v_balance_agee
                    ORDER BY CASE tranche_retard WHEN 'plus de 60 jours' THEN 0 WHEN '31 à 60 jours' THEN 1 WHEN '1 à 30 jours' THEN 2 ELSE 3 END""")
    factures = q("""SELECT facture_id, raison_sociale, date_echeance, jours_retard, reste_cents, recu_cents, propose_cents, retenu_cents
                    FROM v_facture_etat WHERE reste_cents > 0 ORDER BY jours_retard DESC, facture_id""")
    return f'''<p class="reponse">{c('nb_factures_ouvertes', nb)} {pl(nb, 'facture', 'factures')} sur {c('nb_factures', total)}, pour {c('reste_du', eur(reste))}. {c('nb_factures_retard', retard)} {pl(retard, 'a', 'ont')} dépassé l'échéance ({c('reste_retard', eur(m_retard))}).</p>
{tableau('tranches', [('Retard', ''), ('Factures', 'num'), ('Reste dû', 'num')], [[t.capitalize(), n, eur(r)] for t, n, r in tranches], classe='court')}
<details><summary>Voir les {c('nb_factures_ouvertes', nb)} factures, une par ligne</summary>
{tableau('factures', [('Facture', 'date'), ('Client', 'nom'), ('Échéance', 'date'), ('Retard', 'num'), ('Reste dû', 'num'), ('Où en est-on', 'qui')],
         [[f[0], escape(f[1]), jour(f[2]), f'{f[3]}{INSECABLE}j' if f[3] > 0 else 'non échue', eur(f[4]), situation(f[5], f[6], f[7])] for f in factures])}
</details>'''


def question_tiers(q, p):
    rang = q('SELECT tiers_id, raison_sociale, nb_ouverts, montant_cents, causes FROM v_ecarts_par_tiers ORDER BY nb_ouverts DESC, montant_cents DESC, tiers_id')
    sans = q("SELECT COUNT(*) FROM v_ecart WHERE statut = 'ouvert' AND tiers_id IS NULL")[0][0]
    if not rang:
        return '<p class="reponse">Aucun : tous les écarts rattachés à un tiers sont réglés.</p>'
    premier = rang[0]
    exaequo = sum(1 for r in rang if r[2] == premier[2])
    par_montant = max(rang, key=lambda r: r[3])
    phrase = f'{c("premier_tiers", premier[1])} : {c("premier_nb", premier[2])} {pl(premier[2], "écart ouvert", "écarts ouverts")}, pour {c("premier_montant", eur(premier[3]))}.'
    if exaequo > 1:
        phrase += f' {c("exaequo", exaequo)} tiers en ont autant ; celui-ci est premier par le montant.'
    elif par_montant is premier:
        phrase += ' Il est premier en nombre et en montant.'
    else:
        phrase += f' En montant, le premier est {c("premier_en_montant", par_montant[1])} ({c("montant_du_premier_en_montant", eur(par_montant[3]))}).'
    x = f'<p class="reponse">{phrase}</p>' + liste('par-tiers', [('Tiers', 'nom'), ('Écarts ouverts', 'num'), ('Montant', 'num'), ('Causes', 'causes')],
                                                   [[deux_lignes(r[1], r[0]), r[2], eur(r[3]), escape(r[4])] for r in rang], 'tiers')
    if sans:
        x += f'<p class="note">{c("ouverts_sans_tiers", sans)} {pl(sans, "écart ouvert vient", "écarts ouverts viennent")} d\'un payeur non identifié : {pl(sans, "il n\'est", "ils ne sont")} pas dans ce classement.</p>'
    return x


def question_inexpliques(q, p):
    lot = q("""SELECT date_comptable, payeur_nom, tiers_id, cause_libelle, montant_cents, equipe, action, du_mois FROM v_ecart
               WHERE statut = 'ouvert' AND NOT explique ORDER BY date_comptable DESC, paiement_id DESC""")
    du_mois = [l for l in lot if l[7]]
    mois = c('mois_arrete', mois_long(p['date_arrete']))
    phrase = (f'{c("inexpliques_mois", len(du_mois))} {pl(len(du_mois), "écart", "écarts")} parmi les paiements de {mois} ({c("inexpliques_mois_montant", eur(sum(l[4] for l in du_mois)))}).' if du_mois
              else f'Aucun parmi les paiements de {mois}.')
    if len(lot) > len(du_mois):
        phrase += f' En comptant les mois précédents, il en reste {c("inexpliques", len(lot))} ({c("inexpliques_montant", eur(sum(l[4] for l in lot)))}).'
    x = f'<p class="reponse">{phrase}</p>'
    if lot:
        x += tableau('inexpliques', [('Date', 'date'), ('Payeur', 'nom'), ('Ce que le moteur a vu', ''), ('Montant', 'num'), ('Qui doit agir', 'qui')],
                     [[jour(l[0]), deux_lignes(l[1] or 'nom absent', l[2] or 'payeur non identifié'), escape(l[3]), eur(l[4]), deux_lignes(l[5], l[6])] for l in lot])
    return x + '<p class="note">Sans explication : le moteur ne sait nommer aucune facture pour ce paiement, ni certaine ni probable.</p>'


def bloc_questions(q, p):
    return f'''<section id="questions">
<h2>Trois questions, trois réponses</h2>
<article><h3>Quelles factures ne sont toujours pas rapprochées ?</h3>{question_factures(q, p)}</article>
<article><h3>Quel tiers concentre le plus d'écarts ?</h3>{question_tiers(q, p)}</article>
<article><h3>Combien d'écarts restent sans explication ce mois-ci ?</h3>{question_inexpliques(q, p)}</article>
</section>'''


PIED = '''<footer>
<h2>Pour lire cette page</h2>
<ul>
<li>Un écart est un paiement qui demande une action humaine : anomalie, proposition à valider, ou paiement rapproché mais signalé.</li>
<li>Un écart reste ouvert tant que les données ne montrent pas qu'il est réglé. Le moteur ne voit ni les remboursements, ni les validations faites à la main.</li>
<li>La page est refaite à chaque passage du moteur, à partir des relevés, des factures et du référentiel. Personne n'y saisit de chiffre.</li>
</ul>
<p>Les mêmes chiffres, en tableaux à ouvrir dans Excel : <a href="ecarts.csv">écarts</a>, <a href="tiers-a-verifier.csv">tiers à vérifier</a>, <a href="taux-par-releve.csv">taux par relevé</a>,
<a href="factures-ouvertes.csv">factures ouvertes</a>, <a href="file-de-travail.csv">file de travail</a>, <a href="qualite-referentiel.csv">qualité du référentiel</a>.</p>
</footer>'''

STYLE = '''
:root { color-scheme: light; --fond: #f9f9f9; --carte: #fff; --encre: #191919; --encre2: #5c5c5c; --trait: #e7e7e7; --axe: #c2c2c2;
  --bleu: #257de0; --orange: #f47230; --vert: #00b894; --jaune: #f2a600; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--fond); color: var(--encre); font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1120px; margin: 0 auto; padding: 32px 20px 56px; }
h1 { font-size: 26px; line-height: 1.25; margin: 0 0 4px; }
h2 { font-size: 20px; line-height: 1.3; margin: 0 0 8px; }
h3 { font-size: 17px; line-height: 1.35; margin: 0 0 6px; }
p { margin: 0 0 12px; }
small { color: var(--encre2); font-size: 13px; }
a { color: #1b64be; }
.sous, .note { color: var(--encre2); font-size: 14px; }
.note { margin: 12px 0 0; }
.etroit { display: none; }
.phrase { text-wrap: pretty; font-size: 21px; line-height: 1.45; margin: 20px 0 12px; max-width: 900px; }
nav { display: flex; flex-wrap: wrap; gap: 4px 18px; margin: 20px 0 0; font-size: 14px; }
section, article, footer { background: var(--carte); border: 1px solid rgba(11, 11, 11, .1); border-radius: 8px; padding: 20px; margin-top: 16px; }
#questions { background: none; border: 0; padding: 0; margin-top: 28px; }
footer ul { margin: 0 0 12px; padding-left: 20px; }
footer { font-size: 14px; }
.tuiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 20px; }
.tuile { background: var(--carte); border: 1px solid rgba(11, 11, 11, .1); border-radius: 8px; padding: 14px 16px; }
.tuile p { margin: 0; font-size: 14px; color: var(--encre2); }
.tuile strong { display: block; font-size: 30px; line-height: 1.3; }
.alerte { background: #fde6e6; border: 1px solid #e9a9a9; border-radius: 8px; padding: 14px 16px; margin: 16px 0; }
.verdict { font-weight: 600; }
.bon { color: #006c10; }
.mauvais { color: #a32122; }
.barre { display: flex; gap: 2px; height: 28px; margin: 0 0 12px; }
.barre i { border-radius: 4px; min-width: 3px; flex-basis: 0; color: #fff; font: 600 13px/28px system-ui, "Segoe UI", sans-serif; padding: 0; }
.barre i span { padding-left: 8px; }
.p-lettre { background: var(--bleu); } .p-propose { background: var(--orange); } .p-retenu { background: var(--vert); } .p-attente { background: var(--jaune); }
.pastille { display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 8px; }
.deux { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 32px; align-items: start; }
figure { margin: 0; }
.trace { position: relative; display: flex; align-items: flex-end; height: 186px; border-bottom: 1px solid var(--axe); }
figcaption { font-size: 13px; color: var(--encre2); }
figcaption::before { content: ""; display: inline-block; width: 24px; margin-right: 8px; vertical-align: middle; border-top: 1.5px dashed var(--encre2); }
.colonne { flex: 1 1 0; min-width: 0; text-align: center; }
.colonne i { display: block; width: 24px; max-width: 70%; margin: 0 auto; background: var(--bleu); border-radius: 4px 4px 0 0; }
.valeur { display: block; font-size: 14px; font-weight: 600; margin-bottom: 4px; }
.objectif { position: absolute; left: 0; right: 0; border-top: 1.5px dashed var(--encre2); }
.axe { display: flex; padding: 6px 0 0; font-size: 13px; color: var(--encre2); }
.axe > span { flex: 1 1 0; min-width: 0; text-align: center; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { text-align: left; vertical-align: top; padding: 8px 14px 8px 0; border-bottom: 1px solid var(--trait); }
th:last-child, td:last-child { padding-right: 0; }
thead th { color: var(--encre2); font-weight: 600; vertical-align: bottom; }
tbody tr:last-child td { border-bottom: 0; }
tfoot td { font-weight: 600; border-top: 1px solid var(--axe); border-bottom: 0; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
td.num, td.date { white-space: nowrap; }
td { overflow-wrap: break-word; }
.fichier { overflow-wrap: anywhere; }
th.nom { width: 21%; } th.qui { width: 27%; } th.causes { width: 48%; } th.barres { width: 26%; }
.groupe th { padding-top: 20px; font-size: 14px; }
.groupe b { display: inline-block; min-width: 24px; padding: 0 7px; margin-left: 6px; border-radius: 999px; background: #ececec; text-align: center; }
.mesure { display: flex; align-items: center; gap: 8px; }   /* 44 px réservés au chiffre : la barre la plus longue garde sa vraie longueur */
.mesure i { height: 14px; background: var(--bleu); border-radius: 0 4px 4px 0; flex: 0 1 auto; }
.mesure span { font-variant-numeric: tabular-nums; }
.court { max-width: 520px; }
.reponse { font-size: 18px; font-weight: 600; }
details { margin-top: 12px; }
summary { cursor: pointer; color: #1b64be; padding: 6px 0; }
@media (max-width: 900px) { .tuiles { grid-template-columns: repeat(2, 1fr); } .deux { grid-template-columns: minmax(0, 1fr); } }
/* Écran étroit : chaque ligne devient une fiche, chaque cellule porte son intitulé. Rien à défiler sur le côté. */
@media (max-width: 760px) {
  main { padding: 20px 12px 40px; }
  section, article, footer { padding: 16px 14px; }
  .phrase { font-size: 18px; }
  .tuile { padding: 12px; }
  .tuile strong { font-size: 24px; }
  .colonne.large, .axe .large { display: none; }
  .etroit { display: block; }
  table, tbody, tfoot, tr, td, .groupe th { display: block; width: auto; }
  thead { display: none; }
  tr { border-bottom: 1px solid var(--trait); padding: 10px 0; }
  tbody tr:last-child, tfoot tr { border-bottom: 0; }
  tr.groupe { border-bottom: 0; padding: 14px 0 0; }
  tfoot td { border: 0; }
  .groupe th { border: 0; padding: 0; }
  td, td:last-child { display: grid; grid-template-columns: 118px minmax(0, 1fr); gap: 10px; border: 0; padding: 3px 0; }
  td::before { content: attr(data-label); color: var(--encre2); font-size: 13px; font-weight: 400; white-space: normal; }
  td.num { text-align: left; }
  td.vide { display: none; }
  .court { max-width: none; }
}
@media print { body { background: #fff; } section, article, footer, .tuile { break-inside: avoid; } }
'''


def page(base):
    q = lambda sql: base.execute(sql).fetchall()
    p = dict(q('SELECT cle, valeur FROM parametre'))
    blocs = [bloc_tete, bloc_taux, bloc_causes, bloc_tiers, bloc_anciens, bloc_questions]
    tete, *suite = [bloc(q, p) for bloc in blocs]
    nav = '''<nav><a href="#bouclage">Contrôle des montants</a><a href="#taux">Taux de rapprochement</a><a href="#causes">Causes</a><a href="#tiers">Tiers à vérifier</a><a href="#anciens">Écarts anciens</a><a href="#questions">Trois questions</a></nav>'''
    return f'''<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tableau de bord des écarts</title>
<style>{STYLE}</style></head>
<body><main>
{typographie(tete.replace('</header>', nav + '</header>'))}
{typographie(chr(10).join(suite))}
{typographie(PIED)}
</main></body></html>
'''


def ecrire(base, sortie=SORTIE):
    sortie = Path(sortie)
    ecrire_tables(base, sortie)
    (sortie / NOM_PAGE).write_text(page(base), encoding='utf-8', newline='\n')
    return sortie / NOM_PAGE
