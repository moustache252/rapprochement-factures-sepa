#!/usr/bin/env python3
"""Lance toute la chaîne : chargement, rapprochement, contrôles du référentiel, rapports, recette.

Usage
  python executer.py                                   lit donnees/tiers.json
  python executer.py --api http://localhost:8080/tiers lit le référentiel par l'API (voir api/serveur_mock.py)

Aucune dépendance : Python 3.10 ou plus, bibliothèque standard seulement.
"""
import argparse
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / 'src'))
sys.path.insert(0, str(RACINE / 'recette'))

import charger   # noqa: E402
import rapport   # noqa: E402

BASE = RACINE / 'sortie' / 'rapprochement.db'


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument('--api', help='adresse de l\'API du référentiel tiers, par exemple http://localhost:8080/tiers')
    options.add_argument('--date-arrete', default='2026-11-30', help='date à laquelle on juge les retards (AAAA-MM-JJ)')
    options.add_argument('--sans-recette', action='store_true', help='ne lance pas la recette')
    args = options.parse_args()

    base, journal = charger.construire(BASE, source_tiers=args.api, date_arrete=args.date_arrete)
    for ligne in journal:
        print(ligne.replace('`', ''))
    bilan = rapport.ecrire(base, journal)
    print(f'\n{bilan["credits"]} encaissements traités :')
    for famille, nb, cents in bilan['familles']:
        print(f'  {famille:<28} {nb:>4}  ({100 * nb / bilan["credits"]:.1f} %)  {rapport.euros(cents):>14} EUR')
    print(f'\nRapports écrits dans {rapport.SORTIE.relative_to(RACINE)}/')

    if not args.sans_recette:
        import executer_recette
        reussis, total = executer_recette.lancer(base)
        print(f'Recette : {reussis} cas réussis sur {total} (rapport/recette.md)')
        return 0 if reussis == total else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
