#!/usr/bin/env python3
"""Tire backlog/backlog.csv de docs/04-backlog.md : une ligne par user story.

Le Markdown reste la référence ; le CSV sert à importer les stories dans un outil de suivi
(les colonnes reprennent des champs courants : Summary, Issue Type, Priority, Story Points...).

Usage : python outils/backlog_csv.py
"""
import csv
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
texte = (RACINE / 'docs' / '04-backlog.md').read_text(encoding='utf-8')

lignes, epic = [], ''
for bloc in re.split(r'\n(?=## |### )', texte):
    titre = bloc.splitlines()[0]
    if titre.startswith('## '):
        epic = titre[3:].strip()
        continue
    if not titre.startswith('### US-'):
        continue
    cle, resume = titre[4:].split(' ', 1)
    champ = lambda nom: re.search(rf'\*\*{nom}\*\* : (.+)', bloc).group(1).strip()
    recit = re.search(r'^En tant que .+$', bloc, re.M).group(0)
    criteres = re.search(r'```gherkin\n(.*?)```', bloc, re.S)
    lignes.append([cle, 'Story', resume, epic, champ('Priorité'), champ('Points'), recit,
                   criteres.group(1).strip() if criteres else '', champ('Règles'), champ('Cas de test'), champ('Dépend de')])

(RACINE / 'backlog').mkdir(exist_ok=True)
with open(RACINE / 'backlog' / 'backlog.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.writer(fh, delimiter=';')
    w.writerow(['Issue Key', 'Issue Type', 'Summary', 'Epic Name', 'Priority', 'Story Points', 'Description',
                'Acceptance Criteria', 'Business Rules', 'Test Cases', 'Depends On'])
    w.writerows(lignes)
print(f'{len(lignes)} stories, {sum(int(l[5]) for l in lignes)} points -> backlog/backlog.csv')
