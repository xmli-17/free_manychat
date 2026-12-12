# Au quotidien

Une fois le programme installé ([installation.md](installation.md)), tout se passe à deux endroits. La page de suivi sert à noter les vidéos et à voir les mots-clés en service. Les mots-clés eux-mêmes se donnent sur le serveur, en ligne de commande, par vous ou par une IA qui lance des commandes.

## La page de suivi

Ouvrez son adresse (par exemple `https://suivi.exemple.fr`) et entrez le mot de passe créé à l'étape 9 de l'installation. Elle a trois onglets.

- **À venir** : les idées et les vidéos en cours. Le bouton Nouvelle idée crée une fiche avec un nom court, un sujet et des notes. Chaque fiche reçoit un numéro, et elle peut passer en cours ou être abandonnée.
- **Publiés** : les vidéos en ligne, avec leur lien Instagram et leur mot-clé.
- **Mots-clés** : les mots en service, avec le lien et le message que chacun envoie.

Un bandeau s'affiche en haut quand le jeton Meta arrive au bout de ses 90 jours ou ne marche plus.

La page ne change ni les mots-clés, ni les liens, ni les messages. Ce sont eux qui décident de ce que le programme envoie à des inconnus. En les gardant sur le serveur, un mot de passe de la page volé ne suffit pas pour envoyer d'autres liens.

## Donner un mot-clé à une vidéo

Créez d'abord la fiche dans la page, puis notez son numéro. Sur le serveur :

```bash
cd /opt/mots-cles/suivi
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py maj 12 mot_cle=guide page=https://exemple.fr/guide/
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py maj 12 "message=Voici le guide promis : {lien}"
```

- Un mot-clé est un seul mot, et deux fiches ne peuvent pas avoir le même.
- `page` est l'adresse de la page de la vidéo. Pour la fabriquer et la mettre en ligne, voir [pages.md](pages.md).
- `{lien}` est remplacé par l'adresse donnée dans `page`. Sans message, le moteur prend `message_defaut` du réglage.
- Le mot marche dès le commentaire suivant, sans redémarrer, sous toutes les publications du compte.

Quand la vidéo est en ligne :

```bash
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py maj 12 statut=publie instagram=https://www.instagram.com/reel/…/
```

Les autres commandes :

```bash
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py montrer          # la liste, avec les mots-clés
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py maj 12 mot_cle=   # retirer le mot (vide = retiré)
```

Une fiche abandonnée n'envoie plus rien, même si elle a encore un mot-clé.

## Le faire faire par une IA

Une IA qui lance des commandes, comme Claude Code, peut taper ces commandes pour vous. Remplacez ce qui est entre crochets :

```text
Connecte-toi à mon serveur, où tourne free_manychat. Dans la page de suivi, donne à la fiche [numéro] le mot-clé [mot], le lien [adresse de la page à envoyer] et le message « [texte du message, avec {lien} à l'endroit du lien] ». Si la vidéo est déjà en ligne, passe aussi la fiche en publiée, avec son lien Instagram [lien de la vidéo]. Suis docs/utilisation.md du dépôt free_manychat. Relis-moi le mot, le lien et le message avant de lancer la commande, puis vérifie qu'ils apparaissent dans l'onglet Mots-clés de la page.
```

## Avant de publier une vidéo

1. Créez sa fiche dans la page de suivi, si elle n'existe pas encore.
2. Fabriquez la page que le lien ouvrira et mettez-la en ligne ([pages.md](pages.md)).
3. Donnez à la fiche son mot-clé et l'adresse de cette page, puis vérifiez-les dans l'onglet Mots-clés.
4. Depuis un autre compte, écrivez le mot sous une de vos publications. Regardez si le message arrive et si le lien ouvre la bonne page.
5. Publiez la vidéo, en disant le mot dans la vidéo ou dans sa légende.

## Sans la page de suivi

Les mots-clés peuvent aussi s'écrire dans le réglage, `/var/lib/mots-cles/mots-cles.json`. Le fichier est relu à chaque commentaire.

```json
{
 "mode": "envoi",
 "max_par_heure": 100,
 "message_defaut": "Voici le lien : {lien}",
 "mots": [
  {"mot": "guide", "short": "12", "lien": "https://exemple.fr/guide/", "message": "Voici le guide promis : {lien}"}
 ],
 "reponses_publiques": []
}
```

- `mode` : `essai` (rien ne part) ou `envoi`.
- `max_par_heure` : au-delà de ce nombre de messages dans l'heure, les commentaires suivants sont ignorés et notés dans le résumé.
- `mots` : un bloc par mot. `short` est un nom libre qui apparaît dans le résumé.
- `reponses_publiques` : des phrases tirées au hasard pour répondre aussi sous le commentaire. Vide, pas de réponse publique.

Le format est strict : avec une virgule en trop ou un guillemet oublié, le moteur ne lit plus le fichier, repasse en mode essai et n'envoie plus rien. Vérifiez-le après chaque modification :

```bash
python3 -m json.tool /var/lib/mots-cles/mots-cles.json > /dev/null && echo "fichier correct"
```
