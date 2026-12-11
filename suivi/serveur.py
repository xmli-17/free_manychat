#!/usr/bin/env python3
"""Page de suivi des shorts, côté serveur.

Tout est dans un seul fichier, DONNEES/shorts.json. Le moteur de mots-clés (moteur/mots_cles.py)
le lit aussi : un short qui a un mot_cle et une page envoie ce lien en message privé.

Ce programme fait deux choses.

1. Il répond à la page (nginx lui passe /api/, après le mot de passe) :
     GET  /api/shorts     la liste
     POST /api/idee       {nom, sujet, idees}               nouvelle idée, numéro suivant
     POST /api/modifier   {num, nom, sujet, idees, statut}  changer une fiche
   Depuis la page, une fiche peut passer en idée, en cours ou abandonnée. Le passage en
   publié, les liens et le mot-clé se font en ligne de commande, sur le serveur.

2. En ligne de commande, avec l'utilisateur du service :
     python3 -B serveur.py montrer
     python3 -B serveur.py maj 25 statut=publie instagram=https://… \\
                                  mot_cle=guide page=https://exemple.fr/guide/
     python3 -B serveur.py maj 25 "message=Voici le lien : {lien}"
     python3 -B serveur.py maj 25 vignette=25.jpg       (image déjà copiée dans le dossier des vignettes)
     python3 -B serveur.py maj 25 mot_cle=               (vide = retiré)

Réglages lus dans l'environnement : DONNEES (dossier), ECOUTE (hôte:port), et ETAT_CLE
(facultatif : le fichier d'état du jeton écrit par moteur/etat_cle.py, pour le bandeau d'alerte).
La clé partagée avec nginx est dans DONNEES/.cle : sans elle, une requête est refusée,
même si elle vient d'une autre machine du réseau local.
"""
import fcntl
import hmac
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

DONNEES = Path(os.environ.get('DONNEES', 'donnees')).resolve()
FICHIER = DONNEES / 'shorts.json'
VERROU = DONNEES / '.verrou'
# Facultatif : l'état du jeton Meta écrit par moteur/etat_cle.py, pour le bandeau d'alerte.
ETAT_CLE = Path(os.environ['ETAT_CLE']) if os.environ.get('ETAT_CLE') else None
ECOUTE = os.environ.get('ECOUTE', '127.0.0.1:8789')

STATUTS_PAGE = ('idee', 'en_cours', 'abandonne')
STATUTS = STATUTS_PAGE + ('publie',)
LIMITES = {'nom': 40, 'sujet': 400, 'idees': 8000}
# Champs qu'on change en ligne de commande.
CHAMPS_ADMIN = ('statut', 'nom', 'sujet', 'idees', 'publie_le', 'youtube', 'instagram',
                 'mot_cle', 'page', 'message', 'vignette', 'note')
NOM_VIGNETTE = re.compile(r'^[a-z0-9-]{1,40}\.(jpg|png|webp)$')


def maintenant():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def simplifier(texte):
    t = unicodedata.normalize('NFKD', texte or '')
    t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    return ' '.join(re.findall(r'[a-z0-9]+', t))


def lire():
    try:
        return json.loads(FICHIER.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {'shorts': []}


def ecrire(d):
    tmp = FICHIER.with_suffix('.tmp')
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    os.chmod(tmp, 0o640)       # lisible par le groupe du service (le moteur de mots-clés en fait partie)
    tmp.replace(FICHIER)


class Verrou:
    """Un seul écrivain à la fois : la page, et la ligne de commande."""
    def __enter__(self):
        self.f = open(VERROU, 'a')
        fcntl.flock(self.f, fcntl.LOCK_EX)

    def __exit__(self, *a):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


def numero_suivant(d):
    nums = [int(s['num']) for s in d['shorts'] if str(s.get('num', '')).isdigit()]
    return f'{max(nums, default=0) + 1:02d}'


def trouver(d, num):
    for s in d['shorts']:
        if s['num'] == num:
            return s
    raise ValueError(f'pas de short {num}')


def texte(v, champ):
    if not isinstance(v, str):
        raise ValueError(f'{champ} : texte attendu')
    v = v.replace('\r\n', '\n').strip()
    if champ == 'nom':
        v = ' '.join(v.split())
    if len(v) > LIMITES[champ]:
        raise ValueError(f'{champ} : {LIMITES[champ]} caractères au plus')
    return v


def lien(v, champ):
    if v == '':
        return v
    u = urlparse(v)
    if u.scheme != 'https' or not u.netloc:
        raise ValueError(f'{champ} : un lien https:// est attendu')
    return v


# ---------- ce que la page peut faire ----------

def nouvelle_idee(corps):
    nom = texte(corps.get('nom', ''), 'nom')
    if not nom:
        raise ValueError('il faut un nom court')
    with Verrou():
        d = lire()
        s = {'num': numero_suivant(d), 'nom': nom,
             'sujet': texte(corps.get('sujet', ''), 'sujet'),
             'idees': texte(corps.get('idees', ''), 'idees'),
             'statut': 'idee', 'cree': maintenant(), 'modifie': maintenant()}
        d['shorts'].append(s)
        ecrire(d)
    return s


def modifier(corps):
    with Verrou():
        d = lire()
        s = trouver(d, str(corps.get('num', '')))
        for champ in ('nom', 'sujet', 'idees'):
            if champ in corps:
                s[champ] = texte(corps[champ], champ)
        if not s['nom']:
            raise ValueError('il faut un nom court')
        if 'statut' in corps and corps['statut'] != s['statut']:
            if s['statut'] == 'publie':
                raise ValueError('un short publié le reste : changez-le en ligne de commande')
            if corps['statut'] not in STATUTS_PAGE:
                raise ValueError('statut inconnu')
            s['statut'] = corps['statut']
        s['modifie'] = maintenant()
        ecrire(d)
    return s


# ---------- ce qu'on fait en ligne de commande ----------

def maj(num, paires):
    with Verrou():
        d = lire()
        s = trouver(d, num)
        for p in paires:
            champ, _, v = p.partition('=')
            if champ not in CHAMPS_ADMIN:
                raise ValueError(f'champ inconnu : {champ}')
            if champ == 'statut' and v not in STATUTS:
                raise ValueError('statut inconnu')
            if champ in ('youtube', 'instagram', 'page'):
                v = lien(v, champ)
            if champ == 'vignette' and v and not NOM_VIGNETTE.match(v):
                raise ValueError('vignette : un nom de fichier comme 25.jpg')
            if champ == 'mot_cle' and v:
                mot = simplifier(v)
                if not mot or ' ' in mot:
                    raise ValueError('mot_cle : un seul mot, lettres et chiffres')
                for autre in d['shorts']:
                    if autre is not s and simplifier(autre.get('mot_cle', '')) == mot:
                        raise ValueError(f"mot_cle : déjà pris par le short {autre['num']}")
            if champ in LIMITES:
                v = texte(v, champ)
            if v == '':
                s.pop(champ, None)
            else:
                s[champ] = v
        if s.get('statut') == 'publie' and 'publie_le' not in s:
            s['publie_le'] = maintenant()[:10]
        s['modifie'] = maintenant()
        ecrire(d)
    return s


def montrer():
    noms = {'idee': 'idée', 'en_cours': 'en cours', 'abandonne': 'abandonné', 'publie': 'publié'}
    for s in lire()['shorts']:
        extra = ' · '.join(f'{k}={s[k]}' for k in ('mot_cle', 'page', 'youtube', 'instagram', 'vignette') if s.get(k))
        print(f"short {s['num']} {s['nom']} · {noms.get(s['statut'], s['statut'])}" + (f' · {extra}' if extra else ''))


# ---------- serveur ----------

def etat_cle():
    try:
        d = json.loads(ETAT_CLE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return {k: d.get(k) for k in ('etat', 'raison', 'verifie', 'acces_jusqu_au')}


def cle_nginx():
    return (DONNEES / '.cle').read_text().strip().encode()


class Page(BaseHTTPRequestHandler):
    server_version = 'suivi'
    sys_version = ''

    def log_message(self, *a):
        pass

    def repondre(self, code, obj):
        corps = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def autorise(self):
        recu = (self.headers.get('X-Suivi-Cle') or '').encode()
        return bool(recu) and hmac.compare_digest(recu, cle_nginx())

    def do_GET(self):
        if not self.autorise():
            return self.repondre(403, {'erreur': 'refusé'})
        if self.path != '/api/shorts':
            return self.repondre(404, {'erreur': 'introuvable'})
        d = lire()
        rep = {'shorts': d['shorts'], 'prochain': numero_suivant(d)}
        if ETAT_CLE:
            rep['cle'] = etat_cle()
        return self.repondre(200, rep)

    def do_POST(self):
        if not self.autorise():
            return self.repondre(403, {'erreur': 'refusé'})
        # Un autre site ne peut pas envoyer cet en-tête sans l'accord du serveur, qu'il n'aura pas.
        if self.headers.get('X-Suivi') != '1':
            return self.repondre(403, {'erreur': 'refusé'})
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if n > 20000:
                raise ValueError('trop long')
            corps = json.loads(self.rfile.read(n) or b'{}')
            if not isinstance(corps, dict):
                raise ValueError('format inattendu')
            if self.path == '/api/idee':
                return self.repondre(200, nouvelle_idee(corps))
            if self.path == '/api/modifier':
                return self.repondre(200, modifier(corps))
            return self.repondre(404, {'erreur': 'introuvable'})
        except ValueError as e:
            return self.repondre(400, {'erreur': str(e)})


def main():
    a = sys.argv[1:]
    if a and a[0] == 'montrer':
        return montrer()
    if len(a) >= 3 and a[0] == 'maj':
        s = maj(a[1], a[2:])
        return print(json.dumps(s, ensure_ascii=False, indent=1))
    if not a:
        hote, port = ECOUTE.rsplit(':', 1)
        DONNEES.mkdir(parents=True, exist_ok=True)
        print(f'suivi : écoute sur {ECOUTE}', flush=True)
        ThreadingHTTPServer((hote, int(port)), Page).serve_forever()
    sys.exit(__doc__)


if __name__ == '__main__':
    try:
        main()
    except ValueError as e:
        sys.exit(f'✗ {e}')
