#!/usr/bin/env python3
"""Accès à l'API Graph de Meta, et rangement du jeton.

    python3 -B meta.py connecter     colle un jeton utilisateur (il ne s'affiche pas),
                                     l'échange contre un jeton de page et le range
    python3 -B meta.py verifier      dit quel compte Instagram est branché, sans montrer le jeton
    python3 -B meta.py abonner       abonne l'app à la page Facebook, pour recevoir les webhooks

Le compte Instagram doit être professionnel et relié à une page Facebook. On passe par
l'API Instagram « avec la connexion Facebook » (graph.facebook.com). Voir docs/meta.md.

Réglages lus dans l'environnement :
  MOTS_CLES_SECRETS   dossier des secrets (par défaut ~/.config/mots-cles), en 700
  PAGE_FACEBOOK       nom de la page reliée au compte, si le jeton en donne plusieurs
  GRAPH_API           adresse de l'API, version comprise (par défaut v26.0)

Le jeton passe toujours dans l'en-tête Authorization, jamais dans l'adresse : un message
d'erreur ne peut pas le montrer. Rien que la bibliothèque standard de Python.
"""
import datetime
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = os.environ.get('GRAPH_API', 'https://graph.facebook.com/v26.0/')
SECRETS = Path(os.environ.get('MOTS_CLES_SECRETS', Path.home() / '.config' / 'mots-cles'))
JETON = SECRETS / 'instagram_jeton.json'
PAGE = os.environ.get('PAGE_FACEBOOK', '')


class Erreur(Exception):
    """code = le code d'erreur de Meta (190 = jeton refusé), si Meta l'a donné."""
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def _erreur_meta(e):
    try:
        return json.loads(e.read()).get('error', {})
    except ValueError:
        return {}


def lire(jeton, chemin, params=None):
    url = API + chemin + ('?' + urllib.parse.urlencode(params) if params else '')
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + jeton})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        err = _erreur_meta(e)
        if err.get('code') == 190:
            raise Erreur('Meta a refusé le jeton (expiré ou retiré). Relancez « meta.py connecter ».', 190)
        raise Erreur(f"{chemin} → {e.code} {err.get('message', '')[:300]}", err.get('code'))


def ecrire(jeton, chemin, corps):
    """POST en JSON, avec le jeton dans l'en-tête comme pour lire()."""
    req = urllib.request.Request(API + chemin, data=json.dumps(corps).encode(), method='POST',
                                 headers={'Authorization': 'Bearer ' + jeton,
                                          'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        err = _erreur_meta(e)
        raise Erreur(f"{chemin} → {e.code} (#{err.get('code')}/{err.get('error_subcode')}) "
                     f"{err.get('message', '')[:300]}", err.get('code'))


def lire_secret(nom):
    """Un secret d'une ligne rangé dans le dossier des secrets, ou '' s'il manque."""
    try:
        return (SECRETS / nom).read_text().strip()
    except FileNotFoundError:
        return ''


def ecrire_secret(chemin, obj):
    SECRETS.mkdir(parents=True, exist_ok=True)
    os.chmod(SECRETS, 0o700)
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(obj) if isinstance(obj, str) else json.dump(obj, f)


def jeton():
    """{'ig_id', 'ig_nom', 'jeton', …} tel que rangé par « connecter »."""
    if not JETON.is_file():
        raise Erreur('Pas encore connecté : lancez « python3 -B meta.py connecter ».')
    return json.loads(JETON.read_text(encoding='utf-8'))


# ---------- connexion ----------

CHAMPS_PAGE = 'id,name,access_token,instagram_business_account{id,username}'


def _pages(jeton_util, info):
    pages = lire(jeton_util, 'me/accounts', {'fields': CHAMPS_PAGE}).get('data', [])
    if pages:
        return pages
    # me/accounts revient parfois vide alors que la page est bien accordée à l'app.
    # On la demande alors par son id, lu dans les autorisations du jeton.
    ids = [i for g in info.get('granular_scopes', []) if g['scope'] == 'pages_show_list'
           for i in g.get('target_ids', [])]
    return [lire(jeton_util, i, {'fields': CHAMPS_PAGE}) for i in ids]


def connecter():
    t = getpass.getpass('Jeton utilisateur (il ne s’affiche pas) : ').strip()
    if not t.startswith('EAA') or any(c.isspace() for c in t) or len(t) < 100:
        raise Erreur('Ce texte ne ressemble pas à un jeton Meta (il commence par EAA, sans espace).')
    info = lire(t, 'debug_token', {'input_token': t}).get('data', {})
    pages = [p for p in _pages(t, info) if p.get('access_token') and p.get('instagram_business_account')]
    if PAGE:
        pages = [p for p in pages if p.get('name', '').lower() == PAGE.lower()]
    if len(pages) != 1:
        noms = ', '.join(p.get('name', '?') for p in pages) or 'aucune'
        raise Erreur(f'Il faut une seule page reliée à un compte Instagram (trouvées : {noms}). '
                     'Cochez la page en générant le jeton, ou précisez PAGE_FACEBOOK.')
    page = pages[0]
    compte = page['instagram_business_account']
    # Un jeton de page obtenu depuis un jeton utilisateur long (60 jours) n'expire pas.
    fin = lire(page['access_token'], 'debug_token',
               {'input_token': page['access_token']}).get('data', {}).get('expires_at')
    ecrire_secret(JETON, {'ig_id': compte['id'], 'ig_nom': compte.get('username', ''),
                          'jeton': page['access_token'], 'page_id': page['id'],
                          'expire': fin or None, 'cree': datetime.date.today().isoformat()})
    print(f"Branché sur la page « {page['name']} » et le compte Instagram @{compte.get('username')}.")
    print('Jeton rangé, ' + ('sans date de fin.' if not fin else
          f"valable jusqu'au {datetime.datetime.fromtimestamp(fin):%d/%m/%Y}. "
          'Étendez le jeton utilisateur avant de le coller pour en avoir un sans fin.'))


def verifier():
    j = jeton()
    c = lire(j['jeton'], j['ig_id'], {'fields': 'username'})
    print(f"Jeton valable pour @{c.get('username')}.")


def abonner():
    j = jeton()
    if not j.get('page_id'):
        raise Erreur('Pas de page enregistrée : relancez « meta.py connecter ».')
    r = ecrire(j['jeton'], j['page_id'] + '/subscribed_apps', {'subscribed_fields': 'feed'})
    print('Abonnement accepté.' if r.get('success') else f'Réponse inattendue : {r}')


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['connecter']:
            connecter()
        elif sys.argv[1:] == ['verifier']:
            verifier()
        elif sys.argv[1:] == ['abonner']:
            abonner()
        else:
            sys.exit(__doc__)
    except Erreur as e:
        sys.exit(f'✗ {e}')
