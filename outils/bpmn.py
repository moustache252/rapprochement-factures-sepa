#!/usr/bin/env python3
"""Écrit les deux diagrammes BPMN 2.0 de l'étude : processus actuel (as-is) et processus cible (to-be).

Chaque diagramme est décrit plus bas en quelques lignes (couloirs, étapes, flux) ; le script calcule
la mise en page et écrit un fichier .bpmn complet, qui s'ouvre dans Camunda Modeler ou sur demo.bpmn.io.

Usage : python outils/bpmn.py     ->  docs/processus/as-is.bpmn, docs/processus/to-be.bpmn
"""
from pathlib import Path
from xml.sax.saxutils import quoteattr

SORTIE = Path(__file__).resolve().parent.parent / 'docs' / 'processus'
POOL_X, POOL_Y, ETIQUETTE = 160, 80, 30      # coin du pool ; largeur des bandes de titre
X0, PAS = 315, 185                           # centre de la première colonne ; écart entre deux colonnes
TAILLE = {'Task': (130, 80), 'Gateway': (50, 50), 'Event': (36, 36)}


def _famille(genre):
    return next(f for f in TAILLE if genre.endswith(f))


def ecrire(nom_fichier, ident, titre, couloirs, etapes, flux):
    """couloirs : [(id, nom, hauteur)] ; etapes : [(id, genre, nom, couloir, colonne, décalage vertical, place du libellé)]
    flux : [(source, cible, libellé, tracé)]  tracé : 'h' horizontal, 'bas' ou 'haut' = part à la verticale."""
    hauts, y = {}, POOL_Y
    for cid, _, hauteur in couloirs:
        hauts[cid] = (y, hauteur)
        y += hauteur
    largeur = X0 + max(e[4] for e in etapes) * PAS + 110 - POOL_X

    boite = {}
    for eid, genre, _, couloir, col, dy, _ in etapes:
        w, h = TAILLE[_famille(genre)]
        cx, cy = X0 + col * PAS, hauts[couloir][0] + hauts[couloir][1] // 2 + dy
        boite[eid] = (cx - w // 2, cy - h // 2, w, h, cx, cy)

    entrants, sortants, traces = {}, {}, []
    for n, (src, dst, libelle, trace) in enumerate(flux, 1):
        fid = f'Flux_{n:02d}'
        sortants.setdefault(src, []).append(fid)
        entrants.setdefault(dst, []).append(fid)
        ax, ay, aw, ah, acx, acy = boite[src]
        bx, by, bw, bh, bcx, bcy = boite[dst]
        if trace == 'h':
            if acy == bcy:
                points = [(ax + aw, acy), (bx, bcy)]
            else:
                milieu = (ax + aw + bx) // 2
                points = [(ax + aw, acy), (milieu, acy), (milieu, bcy), (bx, bcy)]
            place = (ax + aw + 8, acy - 20)
        else:
            depart = (acx, ay + ah) if trace == 'bas' else (acx, ay)
            if acx == bcx:                                   # la cible est juste au-dessus ou au-dessous
                points = [depart, (bcx, by if trace == 'bas' else by + bh)]
            else:                                            # à la verticale, puis à l'horizontale
                points = [depart, (acx, bcy), (bx, bcy)]
            place = (acx + 8, depart[1] + (8 if trace == 'bas' else -22))
        traces.append((fid, src, dst, libelle, points, place))

    x = [f'<?xml version="1.0" encoding="UTF-8"?>',
         '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
         'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
         f'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" id="Definitions_{ident}" targetNamespace="http://bpmn.io/schema/bpmn">',
         f'  <bpmn:collaboration id="Collaboration_{ident}">',
         f'    <bpmn:participant id="Pool_{ident}" name={quoteattr(titre)} processRef="Processus_{ident}" />',
         '  </bpmn:collaboration>',
         f'  <bpmn:process id="Processus_{ident}" name={quoteattr(titre)} isExecutable="false">',
         f'    <bpmn:laneSet id="Couloirs_{ident}">']
    for cid, nom, _ in couloirs:
        x.append(f'      <bpmn:lane id="{cid}" name={quoteattr(nom)}>')
        x += [f'        <bpmn:flowNodeRef>{e[0]}</bpmn:flowNodeRef>' for e in etapes if e[3] == cid]
        x.append('      </bpmn:lane>')
    x.append('    </bpmn:laneSet>')
    for eid, genre, nom, *_ in etapes:
        balise = 'startEvent' if genre == 'messageStartEvent' else genre
        x.append(f'    <bpmn:{balise} id="{eid}" name={quoteattr(nom)}>')
        x += [f'      <bpmn:incoming>{f}</bpmn:incoming>' for f in entrants.get(eid, [])]
        x += [f'      <bpmn:outgoing>{f}</bpmn:outgoing>' for f in sortants.get(eid, [])]
        if genre == 'messageStartEvent':
            x.append(f'      <bpmn:messageEventDefinition id="Message_{eid}" />')
        x.append(f'    </bpmn:{balise}>')
    for fid, src, dst, libelle, _, _ in traces:
        nom = f' name={quoteattr(libelle)}' if libelle else ''
        x.append(f'    <bpmn:sequenceFlow id="{fid}"{nom} sourceRef="{src}" targetRef="{dst}" />')
    x += ['  </bpmn:process>',
          f'  <bpmndi:BPMNDiagram id="Diagramme_{ident}">',
          f'    <bpmndi:BPMNPlane id="Plan_{ident}" bpmnElement="Collaboration_{ident}">',
          f'      <bpmndi:BPMNShape id="Pool_{ident}_di" bpmnElement="Pool_{ident}" isHorizontal="true">',
          f'        <dc:Bounds x="{POOL_X}" y="{POOL_Y}" width="{largeur}" height="{y - POOL_Y}" />',
          '      </bpmndi:BPMNShape>']
    for cid, _, hauteur in couloirs:
        x += [f'      <bpmndi:BPMNShape id="{cid}_di" bpmnElement="{cid}" isHorizontal="true">',
              f'        <dc:Bounds x="{POOL_X + ETIQUETTE}" y="{hauts[cid][0]}" width="{largeur - ETIQUETTE}" height="{hauteur}" />',
              '      </bpmndi:BPMNShape>']
    for eid, genre, nom, _, _, _, place in etapes:
        bx, by, w, h, cx, cy = boite[eid]
        marque = ' isMarkerVisible="true"' if genre.endswith('Gateway') else ''
        x.append(f'      <bpmndi:BPMNShape id="{eid}_di" bpmnElement="{eid}"{marque}>')
        x.append(f'        <dc:Bounds x="{bx}" y="{by}" width="{w}" height="{h}" />')
        if not genre.endswith('Task'):                       # événements et passerelles : libellé à côté de la forme
            lignes = 1 + len(nom) // 26
            lx, ly = {'bas': (cx - 70, by + h + 5), 'haut': (cx - 70, by - 6 - 14 * lignes),
                      'bas-gauche': (cx - 150, by + h - 6)}[place]
            x.append(f'        <bpmndi:BPMNLabel><dc:Bounds x="{lx}" y="{ly}" width="140" height="{14 * lignes}" /></bpmndi:BPMNLabel>')
        x.append('      </bpmndi:BPMNShape>')
    for fid, _, _, libelle, points, place in traces:
        x.append(f'      <bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">')
        x += [f'        <di:waypoint x="{px}" y="{py}" />' for px, py in points]
        if libelle:
            x.append(f'        <bpmndi:BPMNLabel><dc:Bounds x="{place[0]}" y="{place[1]}" width="24" height="14" /></bpmndi:BPMNLabel>')
        x.append('      </bpmndi:BPMNEdge>')
    x += ['    </bpmndi:BPMNPlane>', '  </bpmndi:BPMNDiagram>', '</bpmn:definitions>', '']
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / nom_fichier).write_text('\n'.join(x), encoding='utf-8')
    print(f'{nom_fichier} : {len(etapes)} étapes, {len(flux)} flux')


# ----------------------------------------------------------------------------- processus actuel
ecrire('as-is.bpmn', 'AsIs', 'Encaissement des factures : processus actuel',
       couloirs=[('Couloir_Tresorerie', 'Trésorerie', 150), ('Couloir_Comptabilite', 'Comptabilité clients', 250)],
       etapes=[
           ('Debut', 'startEvent', 'Relevé du jour disponible', 'Couloir_Tresorerie', 0, 0, 'bas'),
           ('Telecharger', 'userTask', 'Télécharger le relevé sur le portail de la banque', 'Couloir_Tresorerie', 1, 0, ''),
           ('Envoyer', 'sendTask', 'Envoyer le relevé par e-mail', 'Couloir_Tresorerie', 2, 0, ''),
           ('Recopier', 'userTask', 'Recopier les lignes dans le fichier Excel de suivi', 'Couloir_Comptabilite', 3, -55, ''),
           ('Chercher', 'userTask', 'Chercher la facture par le libellé ou le nom du client', 'Couloir_Comptabilite', 4, -55, ''),
           ('Trouvee', 'exclusiveGateway', 'Facture trouvée ?', 'Couloir_Comptabilite', 5, -55, 'haut'),
           ('Lettrer', 'userTask', 'Lettrer la facture dans l\'outil de facturation', 'Couloir_Comptabilite', 6, -55, ''),
           ('Fin_Lettre', 'endEvent', 'Paiement lettré', 'Couloir_Comptabilite', 7, -55, 'bas'),
           ('Noter', 'userTask', 'Noter la ligne dans l\'onglet « à identifier »', 'Couloir_Comptabilite', 6, 60, ''),
           ('Ecrire', 'sendTask', 'Écrire au client pour savoir ce qu\'il a payé', 'Couloir_Comptabilite', 7, 60, ''),
           ('Fin_Attente', 'endEvent', 'En attente de réponse', 'Couloir_Comptabilite', 8, 60, 'bas'),
       ],
       flux=[
           ('Debut', 'Telecharger', '', 'h'), ('Telecharger', 'Envoyer', '', 'h'), ('Envoyer', 'Recopier', '', 'h'),
           ('Recopier', 'Chercher', '', 'h'), ('Chercher', 'Trouvee', '', 'h'), ('Trouvee', 'Lettrer', 'oui', 'h'),
           ('Lettrer', 'Fin_Lettre', '', 'h'), ('Trouvee', 'Noter', 'non', 'bas'), ('Noter', 'Ecrire', '', 'h'),
           ('Ecrire', 'Fin_Attente', '', 'h'),
       ])

# ----------------------------------------------------------------------------- processus cible
ecrire('to-be.bpmn', 'ToBe', 'Encaissement des factures : processus cible',
       couloirs=[('Couloir_Moteur', 'Moteur de rapprochement', 230), ('Couloir_Conformite', 'Conformité', 150),
                 ('Couloir_Comptabilite', 'Comptabilité clients', 150)],
       etapes=[
           ('Debut', 'messageStartEvent', 'Relevé camt.053 reçu', 'Couloir_Moteur', 0, -45, 'bas'),
           ('Controler_Releve', 'serviceTask', 'Contrôler le relevé (format, doublon, soldes)', 'Couloir_Moteur', 1, -45, ''),
           ('Releve_Valide', 'exclusiveGateway', 'Relevé valide ?', 'Couloir_Moteur', 2, -45, 'haut'),
           ('Fin_Rejet', 'endEvent', 'Relevé rejeté, trésorerie alertée', 'Couloir_Moteur', 2, 55, 'bas'),
           ('Appliquer_Regles', 'serviceTask', 'Appliquer les règles RG-01 à RG-04', 'Couloir_Moteur', 3, -45, ''),
           ('Rapproche', 'exclusiveGateway', 'Rapproché automatiquement ?', 'Couloir_Moteur', 4, -45, 'haut'),
           ('Controler_Tiers', 'serviceTask', 'Contrôler le tiers (statut KYC, compte du payeur)', 'Couloir_Moteur', 5, -45, ''),
           ('Kyc_Bloquant', 'exclusiveGateway', 'KYC expiré ou bloqué ?', 'Couloir_Moteur', 6, -45, 'haut'),
           ('Lettrer', 'serviceTask', 'Lettrer la facture', 'Couloir_Moteur', 7, -45, ''),
           ('Fin_Lettre', 'endEvent', 'Paiement lettré', 'Couloir_Moteur', 8, -45, 'bas'),
           ('Revoir_Kyc', 'userTask', 'Revoir le dossier KYC du tiers', 'Couloir_Conformite', 6, 0, ''),
           ('Dossier_Valide', 'exclusiveGateway', 'Dossier validé ?', 'Couloir_Conformite', 7, 0, 'bas-gauche'),
           ('Fin_Bloque', 'endEvent', 'Paiement bloqué', 'Couloir_Conformite', 8, 0, 'bas'),
           ('Traiter_File', 'userTask', 'Traiter la file de travail (motif, facture probable)', 'Couloir_Comptabilite', 4, 0, ''),
           ('Facture_Identifiee', 'exclusiveGateway', 'Facture identifiée ?', 'Couloir_Comptabilite', 5, 0, 'bas'),
           ('Contacter', 'sendTask', 'Contacter le tiers', 'Couloir_Comptabilite', 6, 0, ''),
           ('Fin_Attente', 'endEvent', 'En attente de réponse', 'Couloir_Comptabilite', 7, 0, 'bas'),
       ],
       flux=[
           ('Debut', 'Controler_Releve', '', 'h'), ('Controler_Releve', 'Releve_Valide', '', 'h'),
           ('Releve_Valide', 'Appliquer_Regles', 'oui', 'h'), ('Releve_Valide', 'Fin_Rejet', 'non', 'bas'),
           ('Appliquer_Regles', 'Rapproche', '', 'h'), ('Rapproche', 'Controler_Tiers', 'oui', 'h'),
           ('Rapproche', 'Traiter_File', 'non', 'bas'), ('Controler_Tiers', 'Kyc_Bloquant', '', 'h'),
           ('Kyc_Bloquant', 'Lettrer', 'non', 'h'), ('Kyc_Bloquant', 'Revoir_Kyc', 'oui', 'bas'),
           ('Lettrer', 'Fin_Lettre', '', 'h'), ('Revoir_Kyc', 'Dossier_Valide', '', 'h'),
           ('Dossier_Valide', 'Lettrer', 'oui', 'haut'), ('Dossier_Valide', 'Fin_Bloque', 'non', 'h'),
           ('Traiter_File', 'Facture_Identifiee', '', 'h'), ('Facture_Identifiee', 'Controler_Tiers', 'oui', 'haut'),
           ('Facture_Identifiee', 'Contacter', 'non', 'h'), ('Contacter', 'Fin_Attente', '', 'h'),
       ])
