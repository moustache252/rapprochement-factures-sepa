#!/usr/bin/env python3
"""Lance toute la chaîne : chargement, rapprochement, contrôles, rapports, tableau de bord, recette.

Usage
  python executer.py                                   lit donnees/tiers.json
  python executer.py --api http://localhost:8080/tiers lit le référentiel par l'API (voir api/serveur_mock.py)

Un nouveau relevé ? Le déposer dans donnees/releves/ et relancer : rapports et tableau de bord sont refaits.

Aucune dépendance : Python 3.10 ou plus, bibliothèque standard seulement.
"""
import argparse
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / 'src'))
sys.path.insert(0, str(RACINE / 'recette'))

import charger            # noqa: E402
import rapport            # noqa: E402
import tableau_de_bord    # noqa: E402
import verifier_page      # noqa: E402

BASE = RACINE / 'sortie' / 'rapprochement.db'


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument('--api', help='adresse de l\'API du référentiel tiers, par exemple http://localhost:8080/tiers')
    options.add_argument('--date-arrete', help='date à laquelle on juge les retards (AAAA-MM-JJ) ; par défaut, la fin du dernier relevé chargé')
    options.add_argument('--releves', type=Path, default=RACINE / 'donnees' / 'releves', help='dossier où sont déposés les relevés')
    options.add_argument('--sortie', type=Path, default=rapport.SORTIE, help='dossier où écrire les rapports et la page')
    options.add_argument('--sans-recette', action='store_true', help='ne lance pas la recette')
    args = options.parse_args()

    base, journal = charger.construire(BASE if args.sortie == rapport.SORTIE else args.sortie / 'rapprochement.db', source_tiers=args.api,
                                       date_arrete=args.date_arrete, releves=charger.par_date(args.releves.glob('*.xml')))
    for ligne in journal:
        print(ligne.replace('`', ''))
    if not base.execute('SELECT COUNT(*) FROM releve').fetchone()[0]:
        print('Aucun relevé chargé : rien à rapprocher. Les rapports et la page n\'ont pas été touchés.')
        return 1
    bilan = rapport.ecrire(base, journal, args.sortie)
    page = tableau_de_bord.ecrire(base, args.sortie)
    print(f'\n{bilan["credits"]} encaissements traités :')
    for famille, nb, cents in bilan['familles']:
        print(f'  {famille:<28} {nb:>4}  ({100 * nb / bilan["credits"]:.1f} %)  {rapport.euros(cents):>14} EUR')
    print(f'\nRapports écrits dans {args.sortie.name}/')

    controle = verifier_page.verifier(args.sortie)
    print(f'Tableau de bord : {args.sortie.name}/{page.name}, {controle.resume()}')
    for probleme in controle.problemes[:10]:
        print(f'  - {probleme}')
    echecs = bool(controle.problemes)

    if not args.sans_recette:
        import executer_recette
        import recette_tableau
        reussis, total = executer_recette.lancer(args.sortie)
        print(f'Recette : {reussis} cas réussis sur {total} ({args.sortie.name}/recette.md)')
        reussis_tdb, total_tdb = recette_tableau.lancer(args.sortie)
        print(f'Recette du tableau de bord : {reussis_tdb} cas réussis sur {total_tdb} ({args.sortie.name}/recette-tableau-de-bord.md)')
        echecs = echecs or reussis != total or reussis_tdb != total_tdb
    return 1 if echecs else 0


if __name__ == '__main__':
    sys.exit(main())
