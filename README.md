<a href="https://www.instagram.com/ml.iaventuriere/"><img src="docs/logo.png" alt="ML IAventurière" width="88" align="right"></a>

# Mot-clé en commentaire, lien en message privé

Quelqu'un écrit un mot-clé sous une publication Instagram, par exemple « guide ». Le compte lui répond en message privé avec un lien. C'est le principe des outils comme ManyChat, refait ici en quelques fichiers Python, sans dépendance, sur votre propre serveur.

Le dépôt contient trois morceaux. Le moteur reçoit les commentaires et envoie les messages. La page de suivi sert à tenir la liste des vidéos et de leur mot-clé depuis un navigateur. On peut s'en passer, mais il faut alors écrire les mots-clés à la main dans un fichier du serveur. Le fabricant de pages construit la page que le lien ouvre, avec des fichiers à télécharger ou un article à lire. Cette page ne demande aucune adresse mail.

Ce dépôt s'adresse à quelqu'un qui sait administrer un petit serveur Linux. Il faut aussi une app Meta, ce qui prend le plus de temps : comptez une heure la première fois.

## Comment ça marche

![Schéma d'architecture](docs/schema-technique.png)

Le schéma existe aussi en fichier à part : [image PNG](docs/schema-technique.png) et [SVG](docs/schema-technique.svg). Pour l'expliquer à quelqu'un qui ne code pas, une version sans jargon : [schéma grand public](docs/schema-grand-public.png) ([SVG](docs/schema-grand-public.svg)).

1. Meta appelle votre serveur à chaque nouveau commentaire sur le compte (webhook, champ `comments`).
2. `reception.py` vérifie que l'envoi vient bien de Meta grâce à la signature, le range sur le disque et répond tout de suite.
3. Juste après, `mots_cles.py` cherche un mot-clé dans le texte. S'il en trouve un et que les règles le permettent, il envoie une réponse privée au commentaire, avec le lien.
4. Les mots-clés viennent du fichier de réglage, et de la page de suivi si vous l'utilisez. Les deux sont relus à chaque commentaire, donc un nouveau mot marche sans redémarrer.
5. Le lien du message ouvre une page de votre site. `pages/fabriquer.py` la construit à partir d'une courte fiche : un tableau de fichiers à voir, copier et télécharger, ou un article.

Les messages partent par la « réponse privée » de Meta. Elle s'adresse au commentaire et pas à la personne : Meta l'accepte une seule fois par commentaire, dans les 7 jours. Une personne qui ne suit pas le compte la reçoit dans ses demandes de message.

## Les règles du moteur

- Deux modes. En mode `essai`, rien ne part et le résumé dit ce qui serait parti. En mode `envoi`, les messages partent. Le dépôt démarre en essai.
- Le mot est reconnu en mot entier, sans tenir compte des majuscules ni des accents. « Guide ! » et « GUIDE » déclenchent « guide », « guides » ne le déclenche pas.
- Une personne reçoit le message une seule fois par mot. Le moteur garde une empreinte (HMAC de l'identifiant et du mot), jamais le nom.
- Une limite par heure (`max_par_heure`) arrête les envois si quelque chose s'emballe.
- Les commentaires du compte lui-même sont ignorés.
- Une réponse publique sous le commentaire est possible, tirée au hasard dans une liste. Elle part seulement après le message privé. Liste vide, pas de réponse publique.

## Ce qu'il y a dans le dépôt

```
moteur/
  reception.py        reçoit les webhooks de Meta
  mots_cles.py        le moteur : mot reconnu → message privé
  meta.py             appels à l'API Graph, branchement du compte (jeton)
  etat_cle.py         vérifie le jeton toutes les heures, pour l'alerte de la page de suivi
  simuler.py          envoie un faux commentaire signé, pour tester en mode essai
  reception.service   service systemd d'exemple
suivi/                la page de suivi
  serveur.py          petit serveur de la page de suivi, et ligne de commande
  page/               la page (HTML et JavaScript, sans bibliothèque)
  suivi.service       service systemd d'exemple
  nginx.conf.example  la page derrière un mot de passe, et l'adresse des webhooks
pages/                la page que le lien ouvre
  fabriquer.py        construit la page d'une vidéo à partir de sa fiche
  gabarit/            le modèle commun à toutes les pages, son logo et ses polices
  site.example.json   le nom du site, son adresse et vos réseaux
  exemples/           une page de ressources et une page d'article
  nginx.conf.example  le réglage du serveur pour Voir et Télécharger
exemples/
  mots-cles.example.json   le réglage du moteur
  shorts.example.json      la liste tenue par la page de suivi
  reglages.env.example     toutes les variables d'environnement
docs/
  meta.md             créer et régler l'app Meta
  installation.md     installer sur un serveur et tester
  utilisation.md      au quotidien : les vidéos, les mots-clés, les messages
  pages.md            fabriquer la page d'une vidéo et la mettre en ligne
  schema-technique.png / .svg      le schéma ci-dessus, en fichier à part
  schema-grand-public.png / .svg   la même chose expliquée sans jargon
```

Python 3.10 ou plus récent suffit. Il n'y a rien à installer avec pip.

## Par où commencer

1. Créez l'app Meta en suivant [docs/meta.md](docs/meta.md).
2. Installez le moteur avec [docs/installation.md](docs/installation.md), en mode essai.
3. Testez avec `simuler.py`, puis avec un vrai commentaire depuis un autre compte.
4. Passez en mode envoi quand le résumé dit ce que vous attendez.
5. Fabriquez la page de votre première vidéo avec [docs/pages.md](docs/pages.md).
6. Gérez ensuite vos vidéos et vos mots-clés avec [docs/utilisation.md](docs/utilisation.md).

## Se faire accompagner par une IA

Une IA qui sait lancer des commandes et piloter un navigateur, comme Claude Code avec l'extension Claude pour Chrome, peut vous guider du début à la fin. Collez-lui ce texte dans une nouvelle conversation. Elle s'arrêtera chaque fois que c'est à vous d'agir : vous connecter, accepter une fenêtre de Meta, payer, coller une clé secrète.

```text
Accompagne-moi de A à Z pour installer free_manychat, le programme qui envoie un lien en message privé à toute personne qui écrit un mot-clé en commentaire sous une de mes publications Instagram. Le code et les guides sont sur GitHub : github.com/xmli-17/free_manychat.

Comment travailler avec moi
- Lis d'abord le README, docs/meta.md, docs/installation.md, docs/utilisation.md et docs/pages.md du dépôt. En cas de doute, ce sont eux qui ont raison.
- Commence par me demander ce que j'ai déjà (compte Instagram professionnel, page Facebook, serveur, nom de domaine), pour sauter ce qui est fait.
- Avance une étape à la fois, dans l'ordre plus bas. Au début de chaque étape, dis-moi en deux phrases ce qu'on va faire et pourquoi. À la fin, vérifie que ça marche, puis attends que je te dise de continuer.
- Fais toi-même ce que tu peux faire : les commandes sur le serveur et les écrans de Meta dans le navigateur. Explique chaque commande en une phrase avant de la lancer.
- Arrête-toi et laisse-moi faire quand il faut me connecter (Facebook, Instagram, hébergeur, serveur), taper un mot de passe ou un code, accepter une fenêtre d'accord de Meta, payer quelque chose, ou coller une clé secrète. Pour une clé, donne-moi la commande où la coller. Ne me la demande jamais dans la conversation et ne l'affiche jamais.
- Ne passe jamais en mode envoi sans mon accord écrit.
- Si quelque chose bloque, lis le résumé du programme avec moi et cherche la cause avant de recommencer.
- Je ne suis pas développeur, alors parle simplement.

Les étapes
1. Mon compte Instagram : vérifier qu'il est professionnel et relié à une page Facebook. Sinon, me dire où cliquer.
2. Le serveur : si je n'en ai pas, m'aider à choisir un serveur Ubuntu, gratuit d'abord (Oracle Cloud Always Free, Google Cloud e2-micro), sinon payant (un VPS à quelques euros par mois), et deux adresses web, une pour le programme et une pour la page de suivi (gratuites chez DuckDNS, ou sur un nom de domaine). Je m'inscris et je paie moi-même. Puis faire pointer webhooks.monsite.fr et suivi.monsite.fr vers le serveur.
3. L'app Meta : docs/meta.md, sections 1 à 3 (créer l'app, les autorisations, la configuration de connexion).
4. L'installation sur le serveur : docs/installation.md, étapes 1 à 6, https compris.
5. Le jeton (docs/meta.md, section 4), puis les webhooks (section 5), maintenant que le programme tourne.
6. Le mode essai (docs/installation.md, étape 7) : je commente le mot d'essai depuis un autre compte, et tu me montres la ligne ESSAI du résumé.
7. Publier l'app (docs/meta.md, section 6).
8. La page de suivi et son alerte du jeton (docs/installation.md, étape 9). Je choisis et je tape moi-même son mot de passe. Puis tu me montres la page dans mon navigateur.
9. La page de ma première vidéo (docs/pages.md) : tu me montres les deux exemples, je choisis entre un tableau de fichiers et un article, tu me relis les textes de la page, puis tu la mets en ligne après mon oui.
10. Le mode envoi et mon premier mot-clé (docs/utilisation.md) : je crée la fiche de ma vidéo dans la page de suivi, tu me demandes le mot et le texte du message, tu me les relis avec l'adresse de la page, puis tu les donnes à la fiche. Tu passes en envoi seulement après mon oui.
11. Pour finir, résume-moi ce qui tourne, où sont les fichiers, et ce que je devrai refaire tous les 90 jours. Donne-moi aussi la phrase à te redire pour ajouter un mot-clé la prochaine fois.
```

## Données et vie privée

Le moteur ne garde aucun nom dans ses propres fichiers : seulement des empreintes, des identifiants de commentaire et l'heure. Par contre, `reception.py` range chaque envoi de Meta tel quel, et ces envois contiennent le nom du compte et le texte du commentaire. Ces fichiers sont effacés au bout de `GARDE_JOURS` jours (365 par défaut). Baissez ce chiffre si vous n'en avez pas besoin, et dites dans vos mentions légales ce que vous gardez et combien de temps.

La page que le lien ouvre ne demande aucune adresse mail. Elle ne pose aucun cookie, ne contient aucun outil de mesure et ne charge rien depuis un autre site.

## Licence

MIT, voir [LICENSE](LICENSE). Vous pouvez utiliser, modifier et redistribuer ce code, y compris pour un usage commercial, à condition de garder la mention de copyright et le texte de la licence. Le code est fourni sans garantie.

Les deux polices du gabarit de page, Archivo et IBM Plex Mono, sont sous licence SIL Open Font License 1.1. Leur texte est dans `pages/gabarit/polices/`.

---

Partagé par ML IAventurière, [@ml.iaventuriere](https://www.instagram.com/ml.iaventuriere/) sur Instagram.
