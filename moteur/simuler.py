#!/usr/bin/env python3
"""Envoie un faux commentaire signé à la réception, comme le ferait Meta.

    python3 -B simuler.py "Je veux le lien du MOTCLE svp"

À lancer sur le serveur, avec le même utilisateur et les mêmes variables que la réception,
pour qu'il lise la même clé secrète. En mode essai, le résumé doit montrer une ligne
« ESSAI mot-clé … Rien envoyé. ». Ne le lancez pas en mode envoi : Meta refuserait de
répondre à un commentaire qui n'existe pas, et le résumé le dirait.
"""
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request

from meta import lire_secret

ADRESSE = os.environ.get('WEBHOOK_ADRESSE', '127.0.0.1')
PORT = os.environ.get('WEBHOOK_PORT', '8787')
CHEMIN = os.environ.get('WEBHOOK_CHEMIN', '/webhook/meta')

if len(sys.argv) != 2:
    sys.exit(__doc__)
secret = lire_secret('app_secret')
if not secret:
    sys.exit('✗ clé secrète de l’app absente : voir docs/installation.md')
corps = json.dumps({'object': 'instagram', 'entry': [{'id': '0', 'time': int(time.time()), 'changes': [
    {'field': 'comments', 'value': {'id': f'essai-{int(time.time())}', 'text': sys.argv[1],
                                    'from': {'id': 'personne-essai', 'username': 'personne_essai'},
                                    'media': {'id': '0'}}}]}]}).encode()
signature = 'sha256=' + hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()
req = urllib.request.Request(f'http://{ADRESSE}:{PORT}{CHEMIN}', data=corps, method='POST',
                             headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': signature})
with urllib.request.urlopen(req, timeout=10) as r:
    print(r.status, r.read().decode())
print('Regardez la fin de webhooks-resume.txt dans le dossier des données.')
