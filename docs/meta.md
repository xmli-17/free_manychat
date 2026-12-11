<a href="https://www.instagram.com/ml.iaventuriere/"><img src="logo.png" alt="ML IAventurière" width="88" align="right"></a>

# Créer et régler l'app Meta

Cette page décrit le chemin qui a marché, sur un compte Instagram professionnel relié à une page Facebook. Meta change souvent ses écrans et les noms des boutons, donc les libellés peuvent avoir bougé. Les noms des autorisations, eux, changent rarement.

## Ce qu'il faut avant de commencer

- Un compte Instagram professionnel (créateur ou entreprise).
- Une page Facebook reliée à ce compte, dans les réglages de la page ou dans l'Espace comptes de Meta.
- Un compte développeur sur developers.facebook.com, avec le compte Facebook qui gère la page.
- Une adresse en HTTPS sur votre serveur, joignable depuis Internet, pour recevoir les webhooks. Elle sera prête après [installation.md](installation.md), et vous pouvez créer l'app avant.
- Une page de politique de confidentialité en ligne. Meta la demande pour publier l'app.

Le code utilise l'API Instagram avec la connexion Facebook (adresses en `graph.facebook.com`). L'autre API, la connexion directe par Instagram, ne marche pas avec ce code.

## Se faire aider par une IA

Tous les réglages de cette page se font dans le navigateur, écran par écran. Si vous le voulez, une IA qui sait piloter un navigateur peut les faire à votre place, par exemple Claude avec son extension pour Chrome. Vous lui donnez cette page, elle ouvre les écrans, clique et remplit les champs, et vous la regardez faire.

Gardez trois choses pour vous.

- La connexion à Facebook. Connectez-vous vous-même avant de lui passer la main, et ne lui donnez jamais votre mot de passe.
- Les fenêtres où Meta demande votre accord, pour les autorisations ou les conditions. Lisez-les et validez-les vous-même.
- Le jeton et la clé secrète de l'app. Copiez-les vous-même sur le serveur (section 4 et [installation.md](installation.md)). Un secret qui passe par une conversation avec une IA peut rester dans son historique.

À la fin, vérifiez que l'app a bien les autorisations de la section 2.

## 1. Créer l'app

1. Sur developers.facebook.com, Mes apps, Créer une app.
2. Choisissez le cas d'utilisation qui gère les messages et les contenus Instagram. Son nom ressemble à « Gérer les messages et les contenus sur Instagram ».
3. Pas besoin de portefeuille business pour ce qui suit.

## 2. Les autorisations

Le moteur a besoin de celles-ci :

| Autorisation | Pourquoi |
|---|---|
| `instagram_basic` | lire le compte Instagram relié à la page |
| `pages_show_list` | retrouver la page à partir du jeton |
| `pages_read_engagement` | lire la page et son compte Instagram |
| `instagram_manage_comments` | recevoir les commentaires avec leur auteur, et poster une réponse publique |
| `instagram_manage_messages` | envoyer la réponse privée |
| `pages_manage_metadata` | abonner l'app à la page pour recevoir les webhooks |

`instagram_manage_insights` n'est pas nécessaire au moteur. Ajoutez-la seulement si vous voulez aussi lire les statistiques.

Dans le cas d'utilisation Instagram, ouvrez Personnaliser, puis cliquez Ajouter en face de chaque autorisation. Elles passent en « Prête pour le test ».

`pages_manage_metadata` n'est pas toujours proposée dans ce cas d'utilisation. Elle se trouve alors dans le cas qui gère une page Facebook (« Tout gérer sur votre Page ») : ajoutez ce cas, puis seulement cette autorisation. Les autres autorisations de ce cas, qui publient sur la page, ne servent pas.

## 3. La configuration de connexion

Le jeton se génère à partir d'une configuration de Facebook Login for Business.

1. Ouvrez Facebook Login for Business, puis Configurations, puis Créer.
2. Type de jeton : jeton d'accès utilisateur.
3. À l'étape des autorisations, cochez toutes celles de la section 2.
4. Enregistrez.

Si vous ajoutez une autorisation plus tard, il faut la cocher aussi dans cette configuration, puis refaire le jeton.

## 4. Le jeton

Le moteur garde un jeton de page. Il se fabrique en trois temps.

1. Dans l'Explorateur de l'API Graph (developers.facebook.com/tools/explorer), choisissez votre app, puis l'onglet des configurations, votre configuration, et générez le jeton. Dans la fenêtre de Facebook, cochez le compte Instagram **et** la page Facebook.
2. Ouvrez ce jeton dans l'outil de débogage (developers.facebook.com/tools/debug/accesstoken) et cliquez sur Étendre. Le jeton étendu dure 60 jours.
3. Sur le serveur, avec l'utilisateur du service, lancez `python3 -B meta.py connecter` et collez le jeton étendu. Il ne s'affiche pas pendant la saisie. Le programme l'échange contre un jeton de page, qui n'a pas de date de fin, et le range dans le dossier des secrets.

`meta.py verifier` dit ensuite quel compte est branché.

Un jeton de page sans date de fin ne suffit pas pour toujours. Meta coupe l'accès aux données au bout de 90 jours si l'utilisateur ne repasse pas par l'app. Le moteur vérifie le jeton toutes les heures et demande à Meta la date de cette coupure. Si vous avez installé la page de suivi, un bandeau vous prévient quatorze jours avant, puis dès que le jeton ne marche plus ([installation.md](installation.md), section 9). Il suffit alors de refaire ces trois étapes.

Il arrive que Meta ne renvoie aucune page dans la liste habituelle (`me/accounts`), même quand la page a été cochée. `meta.py` la retrouve alors par les autorisations du jeton. Si le programme dit qu'il n'a trouvé aucune page, refaites le jeton en vérifiant que la page est bien cochée.

Si le jeton donne plusieurs pages, indiquez la bonne dans la variable `PAGE_FACEBOOK`.

## 5. Les webhooks

1. Préparez deux secrets sur le serveur, comme le décrit [installation.md](installation.md) : un mot de passe de vérification tiré au hasard, et la clé secrète de l'app (Paramètres de l'app, Général).
2. Dans le cas d'utilisation Instagram, ajoutez Webhooks (« Ajouter d'autres éléments » si besoin), produit Instagram.
3. Adresse de rappel : l'adresse publique de `reception.py`, par exemple `https://webhooks.exemple.fr/webhook/meta`. Mot de passe de vérification : celui que vous avez tiré au hasard.
4. Validez. Meta appelle l'adresse en GET, et `reception.py` répond si le mot de passe est le bon. Le résumé note « vérification de Meta acceptée ».
5. Abonnez-vous au champ `comments`, et à lui seul. Meta propose un envoi de test : il doit arriver dans le résumé.
6. Abonnez l'app à la page avec `python3 -B meta.py abonner`. C'est ce qui demande `pages_manage_metadata`.

L'accès standard suffit pour recevoir les commentaires de tout le monde, y compris de personnes sans rôle dans l'app.

## 6. Publier l'app (Live)

Tant que l'app est en mode Développement, les messages privés ne partent que vers les personnes qui ont un rôle dans l'app (administrateur, développeur, testeur). Pour écrire à n'importe qui, il faut la publier.

1. Dans les paramètres de l'app, donnez l'adresse de votre politique de confidentialité, une catégorie et une icône.
2. Publiez l'app.

Dans le cas décrit ici, l'app a été publiée sans vérification d'entreprise et sans revue d'app, et la réponse privée vers une personne sans rôle a été acceptée. Meta peut exiger une revue d'app ou un accès avancé selon votre compte ou plus tard. Si l'envoi est refusé avec une erreur d'autorisation, c'est la première piste.

## Où arrive le message

Une personne qui suit le compte reçoit la réponse dans sa boîte principale. Une personne qui ne le suit pas la reçoit dans ses demandes de message. Les outils du même genre ont le même comportement.
