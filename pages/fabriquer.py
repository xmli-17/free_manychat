#!/usr/bin/env python3
"""Fabrique la page que le lien du message privé ouvre : un tableau de ressources ou un article.

    python3 pages/fabriquer.py <dossier de la vidéo>                  # aperçu, dans pages/apercu/<adresse>/
    python3 pages/fabriquer.py <dossier de la vidéo> --site <dossier> # vraie page, dans <dossier>/<adresse>/

Le dossier de la vidéo contient page.json, la miniature et fichiers/ (voir pages/exemples/ressources).
Pour une page d'article, la fiche donne "article": "article.md" à la place de "ressources"
(voir pages/exemples/article). Le texte prend des titres (## et ###), des paragraphes, des listes
(- ou 1.), des tableaux (lignes qui commencent par |) et du **gras**. Rien d'autre : pas de lien, pas de HTML.

Le nom du site, son adresse et vos réseaux se règlent une fois, dans pages/site.json
(copie de pages/site.example.json).

Le script vérifie la fiche, remplit gabarit/index.html, copie les fichiers communs
(logo, favicon, polices), construit tout.zip et s'arrête au premier problème.
Python 3.10 ou plus récent suffit, sans rien à installer.
"""
import html
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
GABARIT = ICI / "gabarit"
COMMUNS = ["favicon.png", "logo.png", "polices"]
# Ce que la page sait afficher. Une autre extension demande une pastille dans le gabarit.
TYPES = {
    ".pdf": {"type": "pdf", "format": "PDF", "voir": True},
    ".html": {"type": "html", "format": "HTML", "voir": True, "copier": True},
    ".txt": {"type": "texte", "format": "Texte", "voir": True, "copier": True},
    ".md": {"type": "texte", "format": "Texte", "voir": True, "copier": True},
    # Images : Voir les montre dans la fenêtre de la page. Pas de .svg, qui peut contenir du code.
    ".png": {"type": "image", "format": "PNG", "voir": True},
    ".jpg": {"type": "image", "format": "JPG", "voir": True},
    ".jpeg": {"type": "image", "format": "JPG", "voir": True},
    ".webp": {"type": "image", "format": "WebP", "voir": True},
}
LIEN_INSTAGRAM = re.compile(r"^https://www\.instagram\.com/(reel|p)/[A-Za-z0-9_-]+/$")
LIEN_YOUTUBE = re.compile(r"^https://www\.youtube\.com/(shorts/|watch\?v=)[A-Za-z0-9_-]+$")
NOM_PROPRE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
DOMAINE = re.compile(r"^[a-z0-9.-]+(/[A-Za-z0-9._-]+)*$")
# L'adresse se tape à la main depuis la vidéo : courte, sans suffixe.
ADRESSE_MAX = 20
# Noms que le site utilise souvent pour autre chose : une page ne peut pas s'appeler ainsi.
RESERVES = {"api", "webhook", "polices", "fichiers"}


def stop(message):
    sys.exit("Arrêt : " + message)


def remplacer(texte, motif, nouveau, quoi, combien=1, drapeaux=re.S):
    """Remplace un repère du gabarit, qui doit apparaître exactement le nombre de fois prévu."""
    trouves = len(re.findall(motif, texte, drapeaux))
    if trouves != combien:
        stop(f"le repère « {quoi} » apparaît {trouves} fois dans gabarit/index.html (il en faut {combien}).")
    return re.sub(motif, lambda _: nouveau, texte, flags=drapeaux)


def lire_json(fichier, aide):
    if not fichier.exists():
        stop(f"{fichier} n'existe pas. {aide}")
    try:
        return json.loads(fichier.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        stop(f"{fichier.name} est mal formé, ligne {e.lineno} : {e.msg}")


def lire_site():
    """Les réglages communs à toutes les pages : nom du site, adresse, réseaux."""
    site = lire_json(ICI / "site.json", "Copier pages/site.example.json en pages/site.json, puis le remplir.")
    for champ in ("nom", "domaine"):
        if not site.get(champ):
            stop(f"le champ « {champ} » manque dans site.json.")
    if not DOMAINE.match(site["domaine"]):
        stop("« domaine » s'écrit sans https:// et sans / à la fin, par exemple exemple.fr ou moi.github.io/pages.")
    for champ in ("instagram", "youtube", "confidentialite"):
        if site.get(champ) and not site[champ].startswith("https://"):
            stop(f"dans site.json, « {champ} » doit commencer par https://")
    return site


def lire_fiche(dossier):
    page = lire_json(dossier / "page.json", "Copier pages/exemples/ressources/page.json pour commencer.")

    for champ in ("adresse", "titre"):
        if not page.get(champ):
            stop(f"le champ « {champ} » manque dans page.json.")
    if bool(page.get("ressources")) == bool(page.get("article")):
        stop("page.json donne soit « ressources » (un tableau de fichiers), soit « article » (un texte), pas les deux.")
    if not NOM_PROPRE.match(page["adresse"]) or "." in page["adresse"]:
        stop("l'adresse ne prend que des minuscules sans accent, des chiffres et des tirets.")
    if len(page["adresse"]) > ADRESSE_MAX:
        stop(f"l'adresse fait {len(page['adresse'])} caractères : {ADRESSE_MAX} au plus, pour qu'on puisse la taper.")
    if page["adresse"] in RESERVES:
        stop(f"l'adresse « {page['adresse']} » sert souvent à autre chose sur un site. En choisir une autre.")
    if page["titre"].count("[") != page["titre"].count("]") or page["titre"].count("[") > 1:
        stop("le titre prend au plus un passage surligné, entre [ et ].")

    # Deux vidéos rangées côte à côte ne peuvent pas avoir la même adresse.
    for autre in dossier.parent.glob("*/page.json"):
        if autre.parent == dossier:
            continue
        try:
            prise = json.loads(autre.read_text(encoding="utf-8")).get("adresse")
        except json.JSONDecodeError:
            continue
        if prise == page["adresse"]:
            stop(f"l'adresse « {page['adresse']} » est déjà prise par {autre.parent.name}.")

    insta, yt = page.get("instagram", ""), page.get("youtube", "")
    if insta and not LIEN_INSTAGRAM.match(insta):
        stop("le lien Instagram doit ressembler à https://www.instagram.com/reel/XXXX/")
    if yt and not LIEN_YOUTUBE.match(yt):
        stop("le lien YouTube doit ressembler à https://www.youtube.com/shorts/XXXX")

    return page


def preparer_ressources(dossier, page):
    """Vérifie chaque ressource et renvoie la liste écrite dans la page."""
    liste, fichiers = [], []
    for i, r in enumerate(page["ressources"], 1):
        if not r.get("nom") or not r.get("description"):
            stop(f"la ressource n° {i} n'a pas de nom ou pas de description.")
        if r.get("lien"):
            if not r["lien"].startswith("https://github.com/"):
                stop(f"« {r['nom']} » : seuls les liens GitHub sont prévus dans le gabarit.")
            liste.append({"type": "github", "nom": r["nom"], "description": r["description"], "url": r["lien"]})
            continue
        nom = r.get("fichier", "")
        chemin = dossier / "fichiers" / nom
        if not nom or not chemin.is_file():
            stop(f"« {r['nom']} » : le fichier fichiers/{nom} est introuvable.")
        if not NOM_PROPRE.match(nom):
            stop(f"« {nom} » : renommer le fichier en minuscules, sans accent ni espace.")
        sorte = TYPES.get(chemin.suffix.lower())
        if not sorte:
            stop(f"« {nom} » : les fichiers {chemin.suffix} ne sont pas prévus dans le gabarit.")
        liste.append({"nom": r["nom"], "description": r["description"], "fichier": "fichiers/" + nom, **sorte})
        fichiers.append(chemin)
    return liste, fichiers


def insecables(texte):
    """Colle les guillemets et la ponctuation double à leur mot, pour qu'ils ne partent pas seuls à la ligne."""
    texte = texte.replace("« ", "« ").replace(" »", " »")
    return re.sub(r" ([?!:;])", " \\1", texte)


def gras(texte):
    """Échappe le texte, puis met **ceci** en gras."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(insecables(texte), quote=False))


def lire_article(dossier, page):
    """Transforme le texte de l'article en HTML. Chaque ligne est un bloc ou la suite d'une liste."""
    source = dossier / page["article"]
    if not source.is_file():
        stop(f"l'article {page['article']} est introuvable dans {dossier.name}/.")
    sortie, liste, table = [], None, []

    def fermer():
        nonlocal liste, table
        if liste:
            sortie.append(f"</{liste}>")
            liste = None
        if table:
            lignes = [[c.strip() for c in l.strip().strip("|").split("|")] for l in table]
            lignes = [l for l in lignes if not all(re.fullmatch(r":?-+:?", c) for c in l)]
            if len({len(l) for l in lignes}) != 1:
                stop(f"un tableau de {page['article']} n'a pas le même nombre de colonnes à chaque ligne.")
            tete = "".join(f"<th>{gras(c)}</th>" for c in lignes[0])
            corps = "".join("<tr>" + "".join(f"<td>{gras(c)}</td>" for c in l) + "</tr>" for l in lignes[1:])
            sortie.append(f'<div class="article-table"><table><thead><tr>{tete}</tr></thead><tbody>{corps}</tbody></table></div>')
            table = []

    for n, ligne in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        ligne = ligne.strip()
        if ligne.startswith("|"):
            if liste:
                fermer()
            table.append(ligne)
            continue
        puce = re.match(r"(-|\d+\.) +(.*)", ligne)
        if puce:
            sorte = "ul" if puce.group(1) == "-" else "ol"
            if liste != sorte:
                fermer()
                liste = sorte
                sortie.append(f"<{sorte}>")
            sortie.append(f"<li>{gras(puce.group(2))}</li>")
            continue
        fermer()
        if not ligne:
            continue
        titre = re.match(r"(##|###) +(.*)", ligne)
        if titre:
            balise = "h2" if titre.group(1) == "##" else "h3"
            sortie.append(f"<{balise}>{gras(titre.group(2))}</{balise}>")
        elif ligne.startswith(("#", "<", ">", "```")):
            stop(f"{page['article']}, ligne {n} : seuls ## et ### sont prévus pour les titres, et pas de HTML.")
        else:
            sortie.append(f"<p>{gras(ligne)}</p>")
    fermer()
    if not sortie:
        stop(f"l'article {page['article']} est vide.")
    return "\n    ".join(sortie)


def remplir(site, page, ressources, article=None):
    texte = (GABARIT / "index.html").read_text(encoding="utf-8")
    nom_site = html.escape(site["nom"])
    titre = page["titre"]
    titre_simple = titre.replace("[", "").replace("]", "")
    # « 5 prompts pour [parler à une IA] » : le passage entre crochets est surligné.
    titre_html = re.sub(r"\[(.+?)\]", r"<mark>\1</mark>", html.escape(insecables(titre) if article else titre))
    url_page = f"https://{site['domaine']}/{page['adresse']}/"

    texte = remplacer(texte, r"<!--\s*GABARIT D'UNE PAGE.*?-->\n", "", "commentaire du gabarit")
    texte = remplacer(texte, r"<title>.*?</title>", f"<title>{html.escape(titre_simple)} · {nom_site}</title>", "title")
    texte = remplacer(texte, r'<h1 id="titre">.*?</h1>', f'<h1 id="titre">{titre_html}</h1>', "h1")
    if page.get("chapo"):
        texte = remplacer(texte, r'<p class="chapo">.*?</p>', f'<p class="chapo">{html.escape(page["chapo"])}</p>', "chapo")
    texte = remplacer(texte, r'<code id="adresse">.*?</code>',
                      f'<code id="adresse">{html.escape(site["domaine"])}<wbr>/{page["adresse"]}</code>', "adresse affichée")
    texte = remplacer(texte, r'const URL_PAGE = ".*?";', f"const URL_PAGE = {json.dumps(url_page)};", "URL_PAGE")

    # Le site : son nom en haut et en bas, ses réseaux, sa page de confidentialité.
    texte = remplacer(texte, r'(?<=<a class="marque" href="#" aria-label=")[^"]*', nom_site, "nom du site (lien)", 2)
    texte = remplacer(texte, r'(?<=alt="" width="44" height="44">\n)(\s*)<span>[^<]*</span>',
                      f"    <span>{nom_site}</span>", "nom du site (texte)", 2)
    for reseau, libelle in (("instagram", "Instagram"), ("youtube", "YouTube")):
        motif = rf'\s*<a class="reseau" href="[^"]*" target="_blank" rel="noopener" aria-label="{libelle}">.*?</a>'
        if site.get(reseau):
            texte = remplacer(texte, rf'(?<=<a class="reseau" href=")[^"]*(?=" target="_blank" rel="noopener" aria-label="{libelle}">)',
                              html.escape(site[reseau]), f"lien {libelle} du site", 2)
        else:
            texte = remplacer(texte, motif, "", f"lien {libelle} du site", 2)
    if site.get("confidentialite"):
        texte = remplacer(texte, r'<a data-lien="confidentialite" href="[^"]*">',
                          f'<a href="{html.escape(site["confidentialite"])}">', "lien de confidentialité")
    else:
        texte = remplacer(texte, r'\s*<a data-lien="confidentialite".*?</a>', "", "lien de confidentialité")

    # La liste des ressources, en JSON. « </ » est échappé pour ne pas fermer le <script>.
    lignes = ",\n".join("  " + json.dumps(r, ensure_ascii=False).replace("</", "<\\/") for r in ressources)
    liste = f"[\n{lignes},\n]" if ressources else "[]"
    motif = r"const RESSOURCES = \[.*?\];\n// FIN RESSOURCES"
    texte = remplacer(texte, motif, f"const RESSOURCES = {liste};\n// FIN RESSOURCES", "RESSOURCES")

    partage = json.dumps(("L'article du Reel de " if article else "Les ressources du Reel de ") + site["nom"], ensure_ascii=False)
    texte = remplacer(texte, r'const titre = ".*?";  // TITRE PARTAGE', f"const titre = {partage};", "titre du partage")

    if article:
        # Le texte prend la place du tableau, et les libellés ne parlent plus de ressources.
        texte = remplacer(texte, r"<!-- DEBUT LISTE -->.*?<!-- FIN LISTE -->",
                          f'<article class="article">\n    {article}\n  </article>', "LISTE")
        texte = remplacer(texte, r'\s*<div class="actions-haut">.*?</div>', "", "bouton Tout télécharger")
        texte = remplacer(texte, r'<section class="haut" data-haut', '<section class="haut haut-article"', "haut de page")
        texte = remplacer(texte, r' data-corps aria-labelledby="t-fichiers"', ' aria-label="Article"', "section du texte")
        texte = remplacer(texte, r' data-libelle="surtitre">.*?</span>', ">Article du Reel</span>", "surtitre")
        texte = remplacer(texte, r' data-libelle="barre">.*?</span>', ">Lire cet article sur ton ordinateur</span>", "barre du téléphone")
    else:
        # Page de ressources : les repères de l'article sont retirés, le reste ne change pas.
        texte = remplacer(texte, r"\n\s*<!-- (?:DEBUT|FIN) LISTE -->", "", "LISTE", 2)
        for repere in (" data-haut", " data-corps", ' data-libelle="surtitre"', ' data-libelle="barre"'):
            texte = remplacer(texte, re.escape(repere), "", repere.strip())

    # La vidéo : Instagram d'abord, YouTube sinon.
    insta, yt = page.get("instagram", ""), page.get("youtube", "")
    principal = insta or yt
    if not principal:
        return remplacer(texte, r'\s*<figure class="video video-(?:haut|bas)">.*?</figure>', "", "bloc vidéo", 2)
    texte = re.sub(r'(data-lien="principal" href=")[^"]*', lambda m: m.group(1) + html.escape(principal), texte)
    if not insta:
        texte = texte.replace('aria-label="Revoir la vidéo sur Instagram"', 'aria-label="Revoir la vidéo sur YouTube"')
        texte = re.sub(r'\s*<a class="video-lien" data-lien="instagram".*?</a>', "", texte, flags=re.S)
    else:
        texte = re.sub(r'(data-lien="instagram" href=")[^"]*', lambda m: m.group(1) + html.escape(insta), texte)
    if not yt:
        texte = re.sub(r'\s*<a class="video-lien" data-lien="youtube".*?</a>', "", texte, flags=re.S)
    else:
        texte = re.sub(r'(data-lien="youtube" href=")[^"]*', lambda m: m.group(1) + html.escape(yt), texte)
    return texte


def miniature(dossier, page, sortie):
    """Copie la miniature de la vidéo en JPEG, réduite à 720 px de haut si l'ordinateur sait le faire."""
    nom = page.get("miniature", "miniature.jpg")
    source = dossier / nom
    # Sans lien vers la vidéo, la page ne montre pas la miniature : elle peut manquer.
    if not source.is_file() and not page.get("instagram") and not page.get("youtube"):
        return
    if not source.is_file():
        stop(f"la miniature {nom} est introuvable dans {dossier.name}/.")
    cible = sortie / "miniature.jpg"
    taille = None
    if shutil.which("sips"):
        # sips est fourni avec macOS.
        tailles = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(source)],
                                 check=True, capture_output=True, text=True).stdout
        taille = tuple(int(x) for x in re.findall(r": (\d+)", tailles))
        reduire = ["-Z", "720"] if max(taille) > 720 else []
        subprocess.run(["sips", "-s", "format", "jpeg", *reduire, str(source), "--out", str(cible)],
                       check=True, capture_output=True)
    else:
        try:
            from PIL import Image  # Pillow, s'il est installé
        except ImportError:
            if source.suffix.lower() not in (".jpg", ".jpeg"):
                stop(f"la miniature {nom} doit être un fichier .jpg (ou installer Pillow : pip install pillow).")
            shutil.copy2(source, cible)
            print("  Miniature copiée telle quelle : prévoir une image verticale 9:16, de 720 px de haut au plus.")
            return
        with Image.open(source) as image:
            taille = image.size
            image = image.convert("RGB")
            image.thumbnail((720, 720))
            image.save(cible, "JPEG", quality=85)
    largeur, hauteur = taille
    if abs(largeur / hauteur - 9 / 16) > 0.02:
        print(f"  Attention : la miniature fait {largeur}×{hauteur}, la page attend une image verticale 9:16. Elle sera rognée.")


def main():
    args = sys.argv[1:]
    racine_site = None
    if "--site" in args:
        i = args.index("--site")
        if i + 1 >= len(args):
            stop("après --site, donner le dossier du site, par exemple : --site /var/www/pages")
        racine_site = Path(args[i + 1]).expanduser().resolve()
        del args[i:i + 2]
    if len(args) != 1 or args[0].startswith("--"):
        stop("donner le dossier de la vidéo, par exemple : python3 pages/fabriquer.py pages/exemples/ressources")
    dossier = Path(args[0]).expanduser().resolve()
    if not dossier.is_dir():
        stop(f"le dossier {dossier} n'existe pas.")

    site = lire_site()
    page = lire_fiche(dossier)
    article = lire_article(dossier, page) if page.get("article") else None
    ressources, fichiers = ([], []) if article else preparer_ressources(dossier, page)
    texte = remplir(site, page, ressources, article)

    sortie = (racine_site or ICI / "apercu") / page["adresse"]
    if sortie.exists():
        # On ne remplace qu'une page fabriquée ici, jamais un autre dossier du site.
        if not (sortie / "index.html").is_file() or not (sortie / "polices").is_dir():
            stop(f"{sortie} existe déjà et n'est pas une page fabriquée par ce script.")
        shutil.rmtree(sortie)
    (sortie if article else sortie / "fichiers").mkdir(parents=True)
    (sortie / "index.html").write_text(texte, encoding="utf-8")
    for nom in COMMUNS:
        source = GABARIT / nom
        (shutil.copytree if source.is_dir() else shutil.copy2)(source, sortie / nom)
    for f in fichiers:
        shutil.copy2(f, sortie / "fichiers" / f.name)
    miniature(dossier, page, sortie)
    if not article:
        with zipfile.ZipFile(sortie / "tout.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in fichiers:
                z.write(f, f.name)

    print(f"Page écrite dans {sortie}/")
    if article:
        print(f"  Un article ({page['article']}), sans fichier à télécharger")
    else:
        print(f"  {len(ressources)} ressource(s), tout.zip avec {len(fichiers)} fichier(s)")
    if not page.get("instagram") and not page.get("youtube"):
        print("  Pas de lien vers la vidéo : le bloc « Revoir la vidéo » est retiré.")
    print(f"  Adresse une fois en ligne : https://{site['domaine']}/{page['adresse']}/")
    if not racine_site:
        print(f"  Aperçu : python3 -m http.server 8791 --bind 127.0.0.1 --directory {sortie.parent}")
        print(f"           puis ouvrir http://localhost:8791/{page['adresse']}/")


if __name__ == "__main__":
    main()
