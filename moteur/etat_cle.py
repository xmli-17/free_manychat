#!/usr/bin/env python3
"""État du jeton Meta, pour l'alerte de la page de suivi.

    python3 -B etat_cle.py          vérifie le jeton une fois et affiche l'état (jamais le jeton)

La réception des webhooks appelle verifier() au démarrage puis toutes les heures, et
signaler_refus() quand Meta refuse un message privé à cause du jeton. L'état va dans
ETAT_CLE (par défaut DONNEES/etat-cle.json). La page de suivi le relit si on lui donne
le même chemin (voir docs/installation.md). Sans page de suivi, « python3 -B etat_cle.py » suffit.

Le fichier ne contient jamais le jeton, seulement :
  etat            ok, bientot (l'accès aux données s'arrête dans moins de PREVENIR jours)
                  ou a_refaire (Meta refuse le jeton)
  raison          une phrase courte
  verifie         date de la dernière vérification
  acces_jusqu_au  date où Meta coupera l'accès aux données, si Meta la donne

Une panne de réseau ou de Meta ne change pas l'état : seul un jeton refusé déclenche l'alerte.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import meta as M  # noqa: E402

DONNEES = Path(os.environ.get('MOTS_CLES_DONNEES', Path.home() / 'donnees'))
ETAT = Path(os.environ.get('ETAT_CLE', DONNEES / 'etat-cle.json'))
PREVENIR = timedelta(days=int(os.environ.get('CLE_PREVENIR_JOURS', '14')))
CODES_CLE = {102, 190}   # codes de Meta pour un jeton expiré, retiré ou invalide


def lire_etat():
    try:
        return json.loads(ETAT.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def ecrire_etat(etat, raison, acces_jusqu_au=None):
    d = {'etat': etat, 'raison': raison,
         'verifie': datetime.now(timezone.utc).isoformat(timespec='seconds'),
         'acces_jusqu_au': acces_jusqu_au}
    try:
        tmp = ETAT.with_suffix('.tmp')
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
        os.chmod(tmp, 0o640)
        os.replace(tmp, ETAT)
    except OSError:
        pass  # l'alerte ne doit jamais faire tomber le moteur
    return d


def cle_refusee(erreur):
    return getattr(erreur, 'code', None) in CODES_CLE


def signaler_refus(raison='Meta a refusé un message privé à cause du jeton.'):
    return ecrire_etat('a_refaire', raison, lire_etat().get('acces_jusqu_au'))


def verifier():
    try:
        jt = M.jeton()
    except M.Erreur:
        return ecrire_etat('a_refaire', 'Aucun jeton enregistré.')
    try:
        M.lire(jt['jeton'], jt['ig_id'], {'fields': 'username'})
    except M.Erreur as e:
        if cle_refusee(e):
            return signaler_refus('Meta refuse le jeton.')
        return lire_etat()  # panne passagère : on garde l'état d'avant
    except OSError:
        return lire_etat()

    fin = None
    try:
        info = M.lire(jt['jeton'], 'debug_token', {'input_token': jt['jeton']}).get('data', {})
        if info.get('is_valid') is False:
            return signaler_refus('Meta dit que le jeton n\'est plus valable.')
        if info.get('data_access_expires_at'):
            fin = datetime.fromtimestamp(info['data_access_expires_at'], timezone.utc)
    except (M.Erreur, OSError, ValueError):
        pass  # la date est un plus : sans elle, on sait déjà que le jeton marche

    quand = fin.date().isoformat() if fin else None
    if fin and fin <= datetime.now(timezone.utc):
        return ecrire_etat('a_refaire', 'Meta a coupé l\'accès aux données.', quand)
    if fin and fin - datetime.now(timezone.utc) < PREVENIR:
        return ecrire_etat('bientot', f'Meta coupera l\'accès aux données le {fin:%d/%m/%Y}.', quand)
    return ecrire_etat('ok', 'Le jeton marche.', quand)


if __name__ == '__main__':
    print(json.dumps(verifier(), ensure_ascii=False, indent=1))
