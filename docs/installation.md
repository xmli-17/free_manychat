<a href="https://www.instagram.com/ml.iaventuriere/"><img src="logo.png" alt="ML IAventurière" width="88" align="right"></a>

# Installer sur un serveur

Les exemples supposent un serveur Debian ou Ubuntu avec systemd, nginx et Python 3.10 ou plus récent. Les chemins sont des suggestions : changez-les, puis reportez-les dans les fichiers `.service`.

| Quoi | Où |
|---|---|
| le code | `/opt/mots-cles` |
| les secrets du moteur | `/etc/mots-cles` |
| les données du moteur | `/var/lib/mots-cles` |
| les données de la page de suivi | `/var/lib/suivi` |

## 1. Les utilisateurs

Chaque morceau tourne avec son propre utilisateur, sans shell ni droits d'administration. Le moteur entre dans le groupe `suivi` pour pouvoir lire la liste des shorts.

```bash
sudo useradd --system --home /var/lib/mots-cles --shell /usr/sbin/nologin motscles
sudo useradd --system --home /var/lib/suivi --shell /usr/sbin/nologin suivi
sudo usermod -aG suivi motscles
```

Sans la page de suivi, l'utilisateur `suivi` et la dernière ligne sont inutiles.

## 2. Le code et les dossiers

```bash
sudo git clone <adresse-du-dépôt> /opt/mots-cles
sudo install -d -o motscles -g motscles -m 700 /etc/mots-cles /var/lib/mots-cles
sudo install -d -o suivi -g suivi -m 750 /var/lib/suivi
```

Le code appartient à root et reste en lecture seule pour les services.

## 3. Les secrets

Trois fichiers, tous dans `/etc/mots-cles`, lisibles par `motscles` seulement.

Le mot de passe de vérification des webhooks est tiré au hasard. La commande l'affiche une fois, pour que vous le colliez chez Meta.

```bash
sudo -u motscles sh -c 'umask 077; openssl rand -hex 24 > /etc/mots-cles/webhook_verify_token; cat /etc/mots-cles/webhook_verify_token'
```

La clé secrète de l'app se trouve chez Meta, dans Paramètres de l'app, Général. Collez-la après cette commande, puis Entrée et Ctrl+D. Elle ne reste pas dans l'historique du shell.

```bash
sudo -u motscles sh -c 'umask 077; cat > /etc/mots-cles/app_secret'
```

Le jeton se range avec `meta.py`, comme le décrit [meta.md](meta.md), section 4 :

```bash
cd /opt/mots-cles/moteur && sudo -u motscles env MOTS_CLES_SECRETS=/etc/mots-cles python3 -B meta.py connecter
```

## 4. Le réglage

```bash
sudo install -o motscles -g motscles -m 600 /opt/mots-cles/exemples/mots-cles.example.json /var/lib/mots-cles/mots-cles.json
```

Il démarre en mode `essai`, avec un mot d'essai, `essaimoteur`. Changez le lien de ce mot pour une page à vous.

## 5. Le service de réception

```bash
sudo cp /opt/mots-cles/moteur/reception.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now reception
systemctl status reception
```

Le service n'écoute que sur 127.0.0.1:8787. Le reverse proxy fait le lien avec Internet.

Si votre reverse proxy tourne dans Docker, il ne voit pas le 127.0.0.1 du serveur. Faites alors écouter le service sur l'adresse de la passerelle du réseau Docker (`WEBHOOK_ADRESSE`), et fermez ce port au reste du monde dans le pare-feu.

## 6. Le reverse proxy

Le second bloc de `suivi/nginx.conf.example` montre l'adresse des webhooks. Il faut du HTTPS, avec Let's Encrypt par exemple. Meta refuse une adresse en HTTP.

Vérifiez de l'extérieur qu'une adresse inconnue répond 404 et que l'adresse des webhooks répond 403 sans le bon mot de passe :

```bash
curl -i "https://webhooks.exemple.fr/webhook/meta?hub.mode=subscribe&hub.verify_token=faux&hub.challenge=1"
```

Déclarez ensuite l'adresse chez Meta ([meta.md](meta.md), section 5).

## 7. Tester en mode essai

Un faux commentaire, signé avec la clé secrète, envoyé au service sur le serveur même :

```bash
cd /opt/mots-cles/moteur && sudo -u motscles env MOTS_CLES_SECRETS=/etc/mots-cles python3 -B simuler.py "Je voudrais le lien, essaimoteur !"
sudo tail -n 5 /var/lib/mots-cles/webhooks-resume.txt
```

La dernière ligne doit commencer par `ESSAI mot-clé « essaimoteur »` et finir par `Rien envoyé.`

Puis un vrai commentaire. Écrivez le mot d'essai sous une publication du compte, depuis un autre compte Instagram. Le résumé doit montrer la même ligne quelques secondes plus tard. Rien ne part tant que le mode est `essai`.

## 8. Passer en mode envoi

Dans `/var/lib/mots-cles/mots-cles.json`, mettez `"mode": "envoi"`. Le fichier est relu à chaque commentaire, il n'y a pas à redémarrer. Refaites le commentaire depuis l'autre compte, avec un mot qu'il n'a pas encore reçu : le message doit arriver, dans ses demandes de message s'il ne suit pas le compte.

Le résumé dit pour chaque mot ce qui s'est passé : envoyé, déjà reçu, limite atteinte, ou refusé par Meta avec le message d'erreur.

## 9. La page de suivi

La page sert à noter les vidéos et leurs idées, et à voir les mots-clés en service. Une fois une vidéo prête, on lui donne un mot-clé et un lien en ligne de commande, et le moteur les prend en compte au commentaire suivant. Son usage au quotidien est dans [utilisation.md](utilisation.md).

On peut s'en passer : les mots-clés s'écrivent alors dans le réglage (`/var/lib/mots-cles/mots-cles.json`, voir [utilisation.md](utilisation.md)). Il faut dans ce cas modifier ce fichier à la main sur le serveur.

La clé partagée entre nginx et le serveur de la page :

```bash
sudo -u suivi sh -c 'umask 077; openssl rand -hex 32 > /var/lib/suivi/.cle'
```

Le service :

```bash
sudo cp /opt/mots-cles/suivi/suivi.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now suivi
```

Pour nginx, copiez le premier bloc de `suivi/nginx.conf.example`, créez le mot de passe avec `htpasswd`, puis remplacez `CLE_API` par la clé sans l'afficher :

```bash
sudo sh -c 'sed -i "s/CLE_API/$(cat /var/lib/suivi/.cle)/" /etc/nginx/sites-available/suivi'
sudo nginx -t && sudo systemctl reload nginx
```

Dites au moteur où trouver la liste : la ligne `SUIVI_SHORTS` de `reception.service` pointe déjà sur `/var/lib/suivi/shorts.json`. Le serveur de la page écrit ce fichier en 640, et le moteur le lit grâce au groupe `suivi`.

Le moteur vérifie le jeton Meta toutes les heures. Pour que la page affiche un bandeau quand il faut le refaire, donnez aux deux services le même fichier d'état, rangé dans un dossier que le moteur écrit et que la page lit :

```bash
sudo install -d -o motscles -g suivi -m 2750 /var/lib/etat-jeton
sudo mkdir -p /etc/systemd/system/reception.service.d /etc/systemd/system/suivi.service.d
printf '[Service]\nEnvironment=ETAT_CLE=/var/lib/etat-jeton/etat.json\nReadWritePaths=/var/lib/etat-jeton\n' | sudo tee /etc/systemd/system/reception.service.d/etat-jeton.conf
printf '[Service]\nEnvironment=ETAT_CLE=/var/lib/etat-jeton/etat.json\n' | sudo tee /etc/systemd/system/suivi.service.d/etat-jeton.conf
sudo systemctl daemon-reload && sudo systemctl restart reception suivi
```

Le bandeau est magenta quand Meta refuse le jeton, et jaune quatorze jours avant la coupure des 90 jours, ou quand la vérification n'a pas tourné depuis trois heures. Le fichier ne contient jamais le jeton.

Donner un mot-clé à une vidéo publiée :

```bash
cd /opt/mots-cles/suivi
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py maj 12 statut=publie mot_cle=guide page=https://exemple.fr/guide/
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py maj 12 "message=Voici le guide promis : {lien}"
```

Un mot-clé est un seul mot, et deux vidéos ne peuvent pas avoir le même. `{lien}` est remplacé par la page. Sans message, le moteur prend `message_defaut` du réglage. Les autres commandes (retirer un mot, voir la liste) sont dans [utilisation.md](utilisation.md).

Les polices de la page sont facultatives. Sans elles, la page prend celles du système. Pour les avoir, téléchargez Archivo, IBM Plex Mono et Silkscreen (toutes sous licence OFL) et déposez-les dans `suivi/page/polices/`, sous les noms que donne `index.html`.

## Mettre à jour

```bash
cd /opt/mots-cles && sudo git pull
sudo systemctl restart reception suivi
```

## Quand ça ne marche pas

- Rien dans le résumé après un commentaire : l'abonnement de la page manque (`meta.py abonner`), ou le champ `comments` n'est pas coché chez Meta.
- `envoi refusé : signature fausse` : la clé secrète de l'app n'est pas la bonne, ou un espace s'est glissé en la collant.
- `Meta a refusé le message privé`, avec une erreur d'autorisation : l'app n'est pas publiée, ou `instagram_manage_messages` manque dans la configuration du jeton.
- `Meta a refusé le jeton` : refaites le jeton ([meta.md](meta.md), section 4).
- Pour savoir où en est le jeton sans la page de suivi : `sudo -u motscles env MOTS_CLES_DONNEES=/var/lib/mots-cles MOTS_CLES_SECRETS=/etc/mots-cles python3 -B /opt/mots-cles/moteur/etat_cle.py`. La réponse donne la date de la coupure des 90 jours, jamais le jeton.
