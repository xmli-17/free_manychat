"""Mot-clé en commentaire → message privé avec un lien.

Appelé par reception.py pour chaque commentaire reçu de Meta. Ce module n'écrit jamais de nom
ni de texte de commentaire dans le résumé : seulement le mot-clé reconnu et ce qui s'est passé.

Les mots viennent de deux endroits.

1. Le fichier de la page de suivi (variable SUIVI_SHORTS, facultative) : chaque short qui a
   un mot_cle et une page, et qui n'est pas abandonné, envoie ce lien. Le message est celui
   du short s'il en a un, sinon message_defaut.

2. Le réglage, DONNEES/mots-cles.json (voir exemples/mots-cles.example.json) :

    {
      "mode": "essai",                 « essai » : rien ne part, le résumé dit ce qui serait parti
                                       « envoi » : les messages partent pour de vrai
      "max_par_heure": 100,
      "message_defaut": "Voici le lien : {lien}",
      "mots": [ … ],                   mots en plus, hors page de suivi (un mot d'essai par exemple)
      "reponses_publiques": [ … ]      vide = aucune réponse publique sous le commentaire
    }

Règles :
- le mot est reconnu sous n'importe quelle publication du compte, en mot entier, sans tenir
  compte des majuscules ni des accents (« ManyChat », « manychat ! » ; pas « manychats ») ;
- un mot sert à un seul lien ; si un commentaire contient deux mots, seul le premier de la
  liste compte ;
- une personne reçoit le message une seule fois par mot, et Meta n'accepte qu'une réponse
  privée par commentaire ;
- les commentaires du compte lui-même sont ignorés (sinon ses réponses publiques relanceraient tout) ;
- la réponse publique ne part que si le message privé est bien parti, et seulement si la liste
  des réponses publiques n'est pas vide ;
- au-delà de max_par_heure messages, le reste est ignoré et noté dans le résumé.

Le réglage et la liste des shorts sont relus à chaque commentaire : pas besoin de redémarrer.
"""
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import threading
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import meta as M

DONNEES = Path(os.environ.get('MOTS_CLES_DONNEES', Path.home() / 'donnees'))
REGLAGE = DONNEES / 'mots-cles.json'
SHORTS = Path(os.environ['SUIVI_SHORTS']) if os.environ.get('SUIVI_SHORTS') else None
DEJA = DONNEES / 'mots-cles-envoyes.json'      # empreintes (personne + mot), jamais de nom
REPONSES = DONNEES / 'reponses-envoyees.json'  # commentaires qui ont déjà eu leur réponse privée
CLE = DONNEES / 'cle_empreintes'               # tirée au hasard au premier lancement, ne sort pas du serveur
VERROU = threading.Lock()
ENVOIS_RECENTS = []                             # heures des derniers envois, pour la limite


def simplifier(texte):
    """Minuscules, sans accents, mots séparés par une espace."""
    t = unicodedata.normalize('NFKD', texte or '')
    t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    return ' '.join(re.findall(r'[a-z0-9]+', t))


def trouver(texte, mots):
    """Renvoie le premier réglage de mot présent en mot entier dans le texte, sinon None."""
    t = ' ' + simplifier(texte) + ' '
    for m in mots:
        mot = simplifier(m.get('mot', ''))
        if mot and f' {mot} ' in t:
            return m
    return None


def lire_json(chemin, defaut):
    try:
        return json.loads(chemin.read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        return defaut


def ecrire_json(chemin, obj):
    tmp = chemin.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding='utf-8')
    os.chmod(tmp, 0o600)
    tmp.replace(chemin)


def tous_les_mots(reglage):
    """Les mots du réglage, puis ceux des shorts de la page de suivi."""
    mots = list(reglage.get('mots', []))
    defaut = reglage.get('message_defaut', '{lien}')
    if SHORTS:
        for s in lire_json(SHORTS, {}).get('shorts', []):
            if s.get('mot_cle') and s.get('page') and s.get('statut') != 'abandonne':
                mots.append({'mot': s['mot_cle'], 'short': f"{s['num']}-{s.get('nom', '')}",
                             'lien': s['page'], 'message': s.get('message') or defaut})
    return mots


def cle():
    if not CLE.is_file():
        DONNEES.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(CLE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(secrets.token_hex(32))
    return CLE.read_text().strip().encode()


def empreinte(id_personne, mot):
    return hmac.new(cle(), f'{id_personne}|{simplifier(mot)}'.encode(), hashlib.sha256).hexdigest()[:24]


def sous_la_limite(maxi):
    maintenant = time.time()
    while ENVOIS_RECENTS and ENVOIS_RECENTS[0] < maintenant - 3600:
        ENVOIS_RECENTS.pop(0)
    return len(ENVOIS_RECENTS) < maxi


def traiter(changement, noter):
    """changement = un élément de entry[].changes[] reçu de Meta (champ « comments »)."""
    if changement.get('field') != 'comments':
        return
    v = changement.get('value') or {}
    reglage = lire_json(REGLAGE, {})
    m = trouver(v.get('text', ''), tous_les_mots(reglage))
    if not m:
        return
    mot, cid = m['mot'], v.get('id')
    personne = (v.get('from') or {}).get('id')
    if not cid or not personne:
        return noter(f'mot-clé « {mot} » : commentaire sans identifiant, rien fait')

    jt = M.jeton()
    if personne == jt.get('ig_id') or (v.get('from') or {}).get('username', '').lower() == jt.get('ig_nom', '').lower():
        return  # le compte lui-même

    texte = m.get('message', '{lien}').replace('{lien}', m.get('lien', ''))
    essai = reglage.get('mode') != 'envoi'
    publiques = reglage.get('reponses_publiques') or []

    with VERROU:
        deja = lire_json(DEJA, {})
        cle_personne = empreinte(personne, mot)
        if cle_personne in deja:
            return noter(f'mot-clé « {mot} » : cette personne l’a déjà reçu, rien envoyé')
        if cid in lire_json(REPONSES, {}):
            return noter(f'mot-clé « {mot} » : ce commentaire a déjà eu sa réponse privée')
        if essai:
            reponse = 'avec une réponse publique' if publiques else 'sans réponse publique (liste vide)'
            return noter(f'ESSAI mot-clé « {mot} » ({m.get("short", "?")}) : '
                         f'le message privé serait parti, {reponse}. Rien envoyé.')
        if not sous_la_limite(int(reglage.get('max_par_heure', 100))):
            return noter(f'mot-clé « {mot} » : limite de l’heure atteinte, rien envoyé')
        ENVOIS_RECENTS.append(time.time())

        try:
            # Réponse privée à un commentaire : Meta l'accepte une fois, dans les 7 jours.
            r = M.ecrire(jt['jeton'], jt['ig_id'] + '/messages',
                         {'recipient': {'comment_id': cid}, 'message': {'text': texte}})
        except M.Erreur as e:
            if getattr(e, 'code', None) in (102, 190):
                try:
                    import etat_cle
                    etat_cle.signaler_refus()
                except Exception:
                    pass
            return noter(f'mot-clé « {mot} » : Meta a refusé le message privé ({str(e)[:160]})')
        quand = datetime.now(timezone.utc).isoformat(timespec='seconds')
        deja[cle_personne] = quand
        ecrire_json(DEJA, deja)
        rep = lire_json(REPONSES, {})
        rep[cid] = {'envoye': quand, 'message_id': r.get('message_id'), 'mot': mot}
        ecrire_json(REPONSES, rep)

    bilan = f'mot-clé « {mot} » ({m.get("short", "?")}) : message privé envoyé'
    if publiques:
        try:
            M.ecrire(jt['jeton'], cid + '/replies', {'message': random.choice(publiques)})
            bilan += ', réponse publique postée'
        except M.Erreur as e:
            bilan += f', réponse publique refusée ({str(e)[:120]})'
    noter(bilan)


def traiter_envoi(donnees, noter):
    """Parcourt un envoi de Meta et traite chaque commentaire. Ne lève jamais d'erreur."""
    for e in donnees.get('entry', []):
        for c in e.get('changes', []):
            try:
                traiter(c, noter)
            except Exception as ex:  # un commentaire qui pose problème ne doit pas bloquer les autres
                noter(f'mot-clé : erreur inattendue ({type(ex).__name__})')
