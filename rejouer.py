#!/usr/bin/env python3
"""Montre que le tableau de bord se met à jour seul : dépose les relevés un par un et lance la vraie commande à chaque fois.

  1. un dossier de dépôt vide, à part ; les fichiers de l'étude ne sont pas touchés ;
  2. pour chaque relevé de donnees/releves/ : le déposer, lancer executer.py, lire la page obtenue ;
  3. relancer sans rien de neuf : aucun fichier ne doit changer ;
  4. comparer l'état final à rapport/ : ce doit être le même.

Sorties : rapport/rejeu.md, et la page de chaque étape dans rapport/rejeu/ (la dernière est rapport/tableau-de-bord.html).

Usage : python rejouer.py            (après python executer.py)
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / 'src'))
sys.path.insert(0, str(RACINE / 'recette'))

import charger                       # noqa: E402
from verifier_page import verifier   # noqa: E402

RAPPORT, REJEU = RACINE / 'rapport', RACINE / 'rapport' / 'rejeu'
PAGE = 'tableau-de-bord.html'
COLONNES = [('Dernier relevé affiché', 'date_dernier_releve'), ('Encaissements', 'nb_encaissements'), ('Rapprochés seuls', 'nb_auto'), ('Taux', 'taux_auto'),
            ('Écarts ouverts', 'nb_ouverts'), ('Depuis plus de 30 jours', 'nb_anciens'), ('Sans explication', 'inexpliques'), ('Factures non soldées', 'nb_factures_ouvertes'),
            ('Tiers en tête', 'premier_tiers')]


def passage(depot, sortie):
    """Un passage du moteur, par la commande que lance l'utilisateur. Renvoie le contenu de chaque fichier produit."""
    subprocess.run([sys.executable, str(RACINE / 'executer.py'), '--releves', str(depot), '--sortie', str(sortie), '--sans-recette'],
                   check=True, stdout=subprocess.DEVNULL)
    return {f.name: f.read_bytes() for f in sortie.iterdir() if f.suffix != '.db'}


def main():
    if REJEU.exists():
        shutil.rmtree(REJEU)
    releves = charger.par_date((RACINE / 'donnees' / 'releves').glob('*.xml'))
    lignes, avant = [], {}
    with tempfile.TemporaryDirectory() as d:
        depot, sortie = Path(d) / 'depot', Path(d) / 'rapport'
        depot.mkdir()
        for releve in releves:
            shutil.copy(releve, depot)
            apres = passage(depot, sortie)
            controle = verifier(sortie)
            lu = controle.lus
            change = sum(avant.get(nom) != contenu for nom, contenu in apres.items())
            page_changee = avant.get(PAGE) != apres[PAGE]
            avant = apres
            if releve == releves[-1]:
                lien = PAGE
            else:
                etape = REJEU / f'apres-{releve.stem}'
                etape.mkdir(parents=True)
                for nom, contenu in apres.items():
                    (etape / nom).write_bytes(contenu)
                lien = f'rejeu/{etape.name}/{PAGE}'
            lignes.append([f'[{releve.name}]({lien})', *(lu.get(cle, '0') for _, cle in COLONNES),
                           'oui' if page_changee else '**NON**', 'oui' if not controle.problemes else '**NON**'])
            print(f'{releve.name} déposé : page au {lu["date_dernier_releve"]}, {lu["nb_auto"]} rapprochés sur {lu["nb_encaissements"]}, '
                  f'{lu["nb_ouverts"]} écarts ouverts ; {change} fichiers écrits ou changés ; {controle.resume()}')

        encore = passage(depot, sortie)
        changes = [nom for nom in encore.keys() | avant.keys() if encore.get(nom) != avant.get(nom)]
        differents = [nom for nom, contenu in avant.items() if not (RAPPORT / nom).exists() or (RAPPORT / nom).read_bytes() != contenu]
    print(f'Relancé sans rien de neuf : {len(changes)} fichier changé sur {len(encore)}')
    print(f'État final comparé à rapport/ : {len(differents)} fichier différent sur {len(avant)}' + (f' ({", ".join(differents)}). Lancer executer.py d\'abord.' if differents else ''))

    entetes = ['Relevé déposé', *(titre for titre, _ in COLONNES), 'La page a changé', 'Égale aux rapports']
    texte = ['# Les relevés, un par un', '',
             '> Fichier produit par `python rejouer.py`. Chaque relevé est déposé dans un dossier vide au départ, puis la commande `python executer.py` est lancée. '
             'Les chiffres sont relus dans la page obtenue.', '',
             '| ' + ' | '.join(entetes) + ' |', '| ' + ' | '.join('---' for _ in entetes) + ' |', *('| ' + ' | '.join(l) + ' |' for l in lignes), '',
             f'- Relancé une fois de plus, sans rien de neuf : **{len(changes)} fichier changé sur {len(encore)}**, à l\'octet près.',
             f'- État final comparé au dossier `rapport/` : **{len(differents)} fichier différent sur {len(avant)}**.', '',
             'Les factures émises après le dernier relevé déposé sont laissées de côté : elles n\'existaient pas encore. '
             'Le référentiel des tiers est le même à chaque étape, car l\'étude n\'en a qu\'une version.', '']
    (RAPPORT / 'rejeu.md').write_text('\n'.join(texte), encoding='utf-8', newline='\n')
    juste = not changes and not differents and all('**NON**' not in l for l in lignes)
    print('Rejeu écrit dans rapport/rejeu.md' if juste else 'ÉCHEC : voir rapport/rejeu.md')
    return 0 if juste else 1


if __name__ == '__main__':
    sys.exit(main())
