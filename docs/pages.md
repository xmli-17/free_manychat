<a href="https://www.instagram.com/ml.iaventuriere/"><img src="logo.png" alt="ML IAventurière" width="88" align="right"></a>

# La page que le lien ouvre

Le message privé envoie un lien. Ce guide sert à fabriquer la page qui se trouve derrière, une par vidéo. Elle existe en deux formats. Le premier est un tableau de ressources, où chaque fichier peut être vu, copié et téléchargé. Le second est un article, qui se lit directement sur la page.

La page ne demande aucune adresse mail. Elle ne pose aucun cookie, ne contient aucun outil de mesure et ne charge rien depuis un autre site.

Tout se trouve dans le dossier `pages/` du dépôt. Le script `fabriquer.py` lit un petit fichier de description, remplit le gabarit et écrit un dossier prêt à mettre en ligne.

## Ce qu'il faut avant de commencer

- Python 3.10 ou plus récent, sans rien à installer avec pip.
- Un endroit où mettre des fichiers en ligne en https. Ce peut être le serveur du moteur, avec nginx, ou un hébergement de fichiers comme GitHub Pages.
- Une image verticale de la vidéo, en 9:16, si vous voulez que la page renvoie vers elle.

## Se faire accompagner par une IA

Une IA qui sait lancer des commandes et ouvrir un navigateur, comme Claude Code, peut vous guider du début à la fin. Collez-lui ce texte dans une nouvelle conversation. Elle s'arrêtera chaque fois que c'est à vous d'agir.

```text
Accompagne-moi de A à Z pour fabriquer et mettre en ligne la page d'une de mes vidéos avec free_manychat. C'est la page que le lien du message privé ouvre. Le code et les guides sont sur GitHub : github.com/xmli-17/free_manychat.

Comment travailler avec moi
- Lis d'abord docs/pages.md et le début de pages/fabriquer.py. En cas de doute, ce sont eux qui ont raison.
- Commence par me demander ce que j'ai déjà : le dépôt copié sur mon ordinateur, pages/site.json rempli, un endroit où mettre la page en ligne.
- Avance une étape à la fois, dans l'ordre plus bas. Au début de chaque étape, dis-moi en deux phrases ce qu'on va faire. À la fin, vérifie que ça marche, puis attends que je te dise de continuer.
- Fais toi-même ce que tu peux faire : écrire page.json, lancer fabriquer.py, ouvrir l'aperçu. Explique chaque commande en une phrase avant de la lancer.
- Arrête-toi et laisse-moi faire quand il faut me connecter (hébergeur, serveur, GitHub), taper un mot de passe, accepter des conditions ou payer. Ne me demande jamais un mot de passe ou une clé dans la conversation.
- Relis-moi chaque texte avant de l'écrire dans la fiche : le titre, la phrase sous le titre, le nom et la description de chaque fichier. Pour un article, garde mon texte mot pour mot.
- Ne mets rien en ligne sans mon accord écrit. Avant, montre-moi l'aperçu sur ordinateur et en taille téléphone.
- Je ne suis pas développeur, alors parle simplement.

Les étapes
1. Les réglages du site (pages/site.json), si ce n'est pas fait : le nom affiché, l'adresse du site, mes réseaux.
2. Les deux exemples : fabrique-les et montre-les-moi, pour que je choisisse entre un tableau de fichiers et un article.
3. Le dossier de ma vidéo : demande-moi l'adresse courte de la page, le titre, les fichiers ou le texte, le lien de la vidéo et son image. Écris page.json, puis relis-le-moi.
4. L'aperçu : fabrique la page, ouvre-la, et corrige avec moi ce qui ne va pas.
5. La mise en ligne, après mon oui, sur mon serveur ou sur mon hébergement. Ouvre ensuite l'adresse en ligne et vérifie que la page et ses fichiers s'affichent.
6. Le mot-clé : donne l'adresse de la page à la fiche de la vidéo (docs/utilisation.md), après m'avoir relu le mot, le lien et le message.
7. Pour finir, donne-moi la phrase à te redire pour la prochaine vidéo.
```

## 1. Régler le site, une fois

```bash
cp pages/site.example.json pages/site.json
```

Ce fichier reste sur votre ordinateur, git l'ignore. Il sert à toutes vos pages.

| Champ | Ce qu'il contient |
|---|---|
| `nom` | Le nom affiché en haut et en bas de la page, et dans le titre de l'onglet. |
| `domaine` | L'adresse du site, sans `https://` et sans `/` à la fin. Par exemple `exemple.fr`, ou `moi.github.io/pages` sur GitHub Pages. |
| `instagram`, `youtube` | Les liens de vos comptes. Laissé vide, un réseau disparaît de la page. |
| `confidentialite` | Le lien de votre page de confidentialité, affiché en bas. Laissé vide, il disparaît. |

## 2. Regarder les deux exemples

```bash
python3 pages/fabriquer.py pages/exemples/ressources
python3 pages/fabriquer.py pages/exemples/article
python3 -m http.server 8791 --bind 127.0.0.1 --directory pages/apercu
```

Ouvrez ensuite `http://localhost:8791/exemple/` et `http://localhost:8791/article/`. La page de ressources lit le poids de ses fichiers, donc elle a besoin de ce petit serveur local. Ouverte en double-cliquant sur le fichier, elle ne peut pas les lire.

## 3. Préparer le dossier d'une vidéo

Chaque vidéo a son dossier. Rangez-les où vous voulez, par exemple dans `pages/videos/`, que git ignore aussi.

```
pages/videos/guide/
  page.json        la fiche de la page
  miniature.jpg    l'image de la vidéo, verticale
  fichiers/        les fichiers à partager (page de ressources)
  article.md       le texte (page d'article)
```

La fiche d'une page de ressources :

```json
{
  "adresse": "guide",
  "titre": "5 prompts pour [parler à une IA]",
  "chapo": "Tout ce que je montre dans le Reel est ici.",
  "instagram": "https://www.instagram.com/reel/XXXX/",
  "youtube": "https://www.youtube.com/shorts/XXXX",
  "miniature": "miniature.jpg",
  "ressources": [
    {"fichier": "guide-5-prompts.pdf", "nom": "Guide de 5 prompts", "description": "Les cinq prompts du Reel, sur une page à garder."},
    {"lien": "https://github.com/vous/projet", "nom": "Le code complet", "description": "Tout le projet."}
  ]
}
```

- `adresse` est la fin de l'adresse de la page, ici `exemple.fr/guide/`. Elle fait 20 caractères au plus, en minuscules sans accent, pour qu'on puisse la taper depuis la vidéo. Le plus simple est de reprendre le mot-clé. Une fois le lien envoyé à des gens, ne la changez plus.
- `titre` accepte un passage entre crochets, qui sera surligné.
- `chapo` est la phrase sous le titre. Sans ce champ, la page garde celle du gabarit.
- `instagram` et `youtube` sont les liens de la vidéo. Avec au moins un des deux, la page affiche le bloc Revoir la vidéo et la miniature. Sans aucun, le bloc disparaît, et vous pourrez l'ajouter après la publication.
- Chaque ressource est un fichier du dossier `fichiers/` ou un lien GitHub. Les fichiers acceptés sont `.pdf`, `.html`, `.txt`, `.md`, `.png`, `.jpg`, `.jpeg` et `.webp`, avec un nom en minuscules sans accent ni espace.

La page propose Voir pour tous les fichiers, Copier pour les textes et le code, et Télécharger partout. Elle construit aussi un fichier `tout.zip` pour le bouton Tout télécharger.

Pour un article, la fiche donne `article` à la place de `ressources` :

```json
{
  "adresse": "avis",
  "titre": "Mon avis sur [trois outils d'IA]",
  "article": "article.md"
}
```

Le texte s'écrit dans `article.md`, avec très peu de règles.

| Ce qui est écrit | Ce que la page affiche |
|---|---|
| Une ligne de texte | Un paragraphe |
| `## Titre` | Un grand titre |
| `### Titre` | Un petit titre |
| Des lignes qui commencent par `- ` | Une liste à puces |
| Des lignes qui commencent par `1. ` | Une liste numérotée |
| Des lignes qui commencent par une barre verticale | Un tableau, dont la première ligne sert d'en-tête |
| `**mots**` | Des mots en gras |

Un article ne prend ni lien, ni image, ni HTML. Le script affiche le texte tel qu'il est écrit, et il s'arrête sur une ligne qui commence par une balise.

## 4. Fabriquer la page et la regarder

```bash
python3 pages/fabriquer.py pages/videos/guide
python3 -m http.server 8791 --bind 127.0.0.1 --directory pages/apercu
```

L'aperçu s'ouvre à `http://localhost:8791/guide/`. Le script vérifie la fiche avant d'écrire quoi que ce soit. Il s'arrête à la première erreur et dit laquelle, par exemple un fichier introuvable ou une adresse déjà prise par une autre vidéo du même dossier.

Regardez la page sur un téléphone, ou en réduisant la fenêtre. La plupart des gens l'ouvriront depuis Instagram.

## 5. Mettre en ligne

Avec `--site`, le script écrit la vraie page dans le dossier que votre site publie :

```bash
python3 pages/fabriquer.py pages/videos/guide --site /var/www/pages
```

La page se retrouve dans `/var/www/pages/guide/`. Relancer la commande la remplace. Le script refuse d'écraser un dossier qu'il n'a pas fabriqué.

**Sur un serveur avec nginx.** Partez de [pages/nginx.conf.example](../pages/nginx.conf.example). Ce réglage fait deux choses. Il envoie le fichier en pièce jointe quand on clique sur Télécharger, pour que le téléphone l'enregistre au lieu de l'afficher. Il isole aussi les fichiers HTML que vous partagez, pour qu'ils ne puissent rien lire du site.

**Sur un hébergement de fichiers** (GitHub Pages, Netlify, l'espace web d'un hébergeur). Donnez à `--site` le dossier que cet hébergement publie, puis envoyez-le comme d'habitude. Les pages marchent sans réglage. Le bouton Télécharger s'en remet alors au navigateur, et certains téléphones ouvrent le fichier au lieu de l'enregistrer.

## 6. Donner l'adresse au mot-clé

L'adresse de la page est celle que le message privé envoie. Elle se donne à la fiche de la vidéo, sur le serveur, comme l'explique [utilisation.md](utilisation.md) :

```bash
sudo -u suivi env DONNEES=/var/lib/suivi python3 -B serveur.py maj 12 mot_cle=guide page=https://exemple.fr/guide/
```

Ouvrez le lien une dernière fois depuis un téléphone avant de publier la vidéo.

## Changer l'apparence

Le gabarit est dans `pages/gabarit/`. Tout ce que vous y changez vaut pour toutes les pages, à condition de refabriquer celles qui sont déjà en ligne.

- Les couleurs sont au début de `index.html`, dans le bloc `:root`. Les dessins et la frise de pixels les reprennent.
- `logo.png` (256 × 256) et `favicon.png` (64 × 64) sont des images neutres, à remplacer par les vôtres.
- Les textes fixes de la page tutoient le visiteur, par exemple « Sur ton ordinateur ». Ils sont dans `index.html`. Trois libellés, dont « Article du Reel », sont dans `fabriquer.py`.
- Les polices sont Archivo et IBM Plex Mono, fournies avec leur licence dans `pages/gabarit/polices/`. La page les charge depuis votre site.

## Ce que la page fait et ne fait pas

- Elle ne demande rien au visiteur. Il n'y a ni formulaire, ni inscription, ni compte.
- Elle demande aux moteurs de recherche de ne pas la lister, avec la ligne `<meta name="robots" content="noindex">` du gabarit. Seules les personnes qui ont le lien la trouvent. Retirez cette ligne si vous voulez qu'elle apparaisse dans les recherches.
- Sur téléphone, une barre propose de retrouver la page sur un ordinateur. Le bouton ouvre le menu de partage du téléphone, ou l'application de mail du visiteur avec le lien déjà écrit. Rien ne passe par votre site.
- Votre serveur garde quand même une trace de chaque visite dans son journal, comme pour n'importe quel site. Dites-le dans votre page de confidentialité.
