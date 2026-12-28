#!/usr/bin/env python3
"""Serveur d'essai de l'API du référentiel tiers (contrat : api/referentiel-tiers.openapi.yaml).

Il sert donnees/tiers.json et permet d'exercer la chaîne sans le vrai référentiel :

  python api/serveur_mock.py                 démarre sur http://localhost:8080
  python executer.py --api http://localhost:8080/tiers

  GET /tiers                     tous les tiers
  GET /tiers?statut_kyc=expire   filtre sur le statut KYC
  GET /tiers/T0001               un tiers ; 404 s'il n'existe pas
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DONNEES = Path(__file__).resolve().parent.parent / 'donnees' / 'tiers.json'
STATUTS = {'valide', 'en_revue', 'expire', 'bloque'}


class Referentiel(BaseHTTPRequestHandler):
    def _repondre(self, code, corps):
        contenu = json.dumps(corps, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(contenu)))
        self.end_headers()
        self.wfile.write(contenu)

    def do_GET(self):
        tiers = json.loads(DONNEES.read_text(encoding='utf-8'))['tiers']
        adresse = urlparse(self.path)
        morceaux = [m for m in adresse.path.split('/') if m]
        if morceaux == ['tiers']:
            statut = parse_qs(adresse.query).get('statut_kyc', [None])[0]
            if statut and statut not in STATUTS:
                return self._repondre(400, {'erreur': 'statut_kyc_invalide', 'message': f'Valeurs admises : {", ".join(sorted(STATUTS))}'})
            if statut:
                tiers = [t for t in tiers if t['statut_kyc'] == statut]
            return self._repondre(200, {'total': len(tiers), 'tiers': tiers})
        if len(morceaux) == 2 and morceaux[0] == 'tiers':
            for t in tiers:
                if t['tiers_id'] == morceaux[1]:
                    return self._repondre(200, t)
            return self._repondre(404, {'erreur': 'tiers_introuvable', 'message': f'Aucun tiers {morceaux[1]}'})
        return self._repondre(404, {'erreur': 'ressource_inconnue', 'message': self.path})

    def log_message(self, *args):   # pas de journal dans la console pendant la recette
        pass


def creer_serveur(port=8080):
    return ThreadingHTTPServer(('127.0.0.1', port), Referentiel)


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f'Référentiel tiers (essai) sur http://localhost:{port}/tiers  -  Ctrl+C pour arrêter')
    creer_serveur(port).serve_forever()
