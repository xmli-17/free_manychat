#!/usr/bin/env python3
"""Adresse de réception des webhooks Meta (champ « comments » d'Instagram).

Ce que fait ce programme, et rien d'autre :
- il répond à la vérification de Meta (GET avec hub.verify_token) ;
- il vérifie la signature de chaque envoi (en-tête X-Hub-Signature-256, calculée avec la
  clé secrète de l'app) et refuse ce qui n'est pas signé ;
- il range l'envoi tel quel dans DONNEES/webhooks/AAAA-MM-JJ.jsonl (ce fichier contient des
  noms et des commentaires : protégez-le comme une donnée personnelle) ;
- il ajoute une ligne sans nom ni texte dans DONNEES/webhooks-resume.txt (heure, type d'objet,
  champs reçus, et ce qu'a fait le moteur de mots-clés) ;
- il passe chaque envoi à mots_cles.py, après avoir répondu « ok » à Meta ;
- il vérifie le jeton Meta toutes les heures et écrit son état (etat_cle.py), sans le jeton.
Les envois rangés depuis plus de GARDE_JOURS jours sont effacés au démarrage.

Réglages lus dans l'environnement :
  WEBHOOK_ADRESSE   adresse d'écoute (par défaut 127.0.0.1 ; le reverse proxy passe devant)
  WEBHOOK_PORT      port d'écoute (par défaut 8787)
  WEBHOOK_CHEMIN    chemin déclaré chez Meta (par défaut /webhook/meta)
  MOTS_CLES_DONNEES dossier des données (par défaut ~/donnees)
  MOTS_CLES_SECRETS dossier des secrets (par défaut ~/.config/mots-cles), qui contient :
      webhook_verify_token   le mot de passe de la vérification, tiré au hasard
      app_secret             la clé secrète de l'app Meta
"""
import hashlib
import hmac
import json
import os
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from meta import lire_secret

ADRESSE = os.environ.get('WEBHOOK_ADRESSE', '127.0.0.1')
PORT = int(os.environ.get('WEBHOOK_PORT', '8787'))
CHEMIN = os.environ.get('WEBHOOK_CHEMIN', '/webhook/meta')
DONNEES = Path(os.environ.get('MOTS_CLES_DONNEES', Path.home() / 'donnees'))
BRUTS = DONNEES / 'webhooks'
RESUME = DONNEES / 'webhooks-resume.txt'
TAILLE_MAX = 1_000_000
GARDE_JOURS = int(os.environ.get('GARDE_JOURS', '365'))


def maintenant():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')


def noter(ligne):
    DONNEES.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(RESUME, 'a') as f:
        f.write(f'{maintenant()}  {ligne}\n')


def ranger(corps):
    BRUTS.mkdir(mode=0o700, parents=True, exist_ok=True)
    jour = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    with open(BRUTS / f'{jour}.jsonl', 'a') as f:
        f.write(corps.decode('utf-8', 'replace').replace('\n', ' ') + '\n')


def menage():
    limite = time.time() - GARDE_JOURS * 86400
    if BRUTS.exists():
        for f in BRUTS.glob('*.jsonl'):
            if f.stat().st_mtime < limite:
                f.unlink()


def resumer(corps):
    """Type d'objet et champs reçus, sans aucun nom ni texte."""
    try:
        d = json.loads(corps)
    except ValueError:
        return 'envoi signé mais illisible'
    champs = []
    for e in d.get('entry', []):
        for c in e.get('changes', []):
            champs.append(c.get('field', '?'))
        if e.get('messaging'):
            champs.append(f"messaging×{len(e['messaging'])}")
    return f"objet={d.get('object', '?')} champs={','.join(champs) or 'aucun'}"


def mots_cles_traiter(corps):
    try:
        import mots_cles
        mots_cles.traiter_envoi(json.loads(corps), noter)
    except Exception as e:  # la réception ne doit jamais tomber à cause des mots-clés
        noter(f'mot-clé : module en panne ({type(e).__name__})')


class Reception(BaseHTTPRequestHandler):
    server_version = 'reception'
    sys_version = ''

    def log_message(self, *a):
        pass  # rien dans les journaux système : ni adresse IP ni contenu

    def repondre(self, code, texte=''):
        b = texte.encode()
        self.send_response(code)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path != CHEMIN:
            return self.repondre(404)
        q = parse_qs(u.query)
        attendu = lire_secret('webhook_verify_token')
        recu = q.get('hub.verify_token', [''])[0]
        if (q.get('hub.mode', [''])[0] == 'subscribe' and attendu
                and hmac.compare_digest(recu, attendu)):
            noter('vérification de Meta acceptée')
            return self.repondre(200, q.get('hub.challenge', [''])[0])
        noter('vérification refusée (mauvais mot de passe ou absent)')
        return self.repondre(403)

    def do_POST(self):
        if urlparse(self.path).path != CHEMIN:
            return self.repondre(404)
        n = int(self.headers.get('Content-Length') or 0)
        if n <= 0 or n > TAILLE_MAX:
            return self.repondre(413)
        corps = self.rfile.read(n)
        secret = lire_secret('app_secret')
        if not secret:
            noter('envoi refusé : clé secrète de l’app absente')
            return self.repondre(403)
        attendu = 'sha256=' + hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(self.headers.get('X-Hub-Signature-256', ''), attendu):
            noter('envoi refusé : signature fausse')
            return self.repondre(403)
        ranger(corps)
        noter(resumer(corps))
        # Meta veut une réponse rapide : le mot-clé est traité à côté, après le « ok ».
        threading.Thread(target=mots_cles_traiter, args=(corps,), daemon=True).start()
        return self.repondre(200, 'ok')


def veiller_jeton():
    """Vérifie le jeton Meta au démarrage puis toutes les heures (voir etat_cle.py)."""
    while True:
        try:
            import etat_cle
            etat_cle.verifier()
        except Exception as e:  # l'alerte ne doit jamais faire tomber la réception
            noter(f'jeton : vérification en panne ({type(e).__name__})')
        time.sleep(3600)


def main():
    menage()
    noter(f'démarrage sur {ADRESSE}:{PORT}')
    threading.Thread(target=veiller_jeton, daemon=True).start()
    ThreadingHTTPServer((ADRESSE, PORT), Reception).serve_forever()


if __name__ == '__main__':
    sys.exit(main())
