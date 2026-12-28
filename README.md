# Columbo Cards

Columbo Cards est un quiz en français sur la série Columbo, accessible sur ordinateur et mobile.

## Lancer le quiz en local

La compilation nécessite Python 3.12+ et [uv](https://docs.astral.sh/uv/).
Depuis la racine du dépôt, exécutez les commandes suivantes pour compiler et lancer le site :

```powershell
uv sync
uv run columbo build
uv run python -m http.server 8765 --directory dist
```

Le serveur reste actif dans le terminal et le quiz est accessible à l’adresse <http://127.0.0.1:8765/>.

Dans VS Code, la configuration « Lancer en local » (F5) compile le site, démarre le serveur et ouvre le quiz.

## Jouer

Le quiz propose un parcours par thème ou un parcours réunissant toutes les questions.

La progression est conservée sur l'appareil et le site peut être utilisé hors ligne après son premier chargement.

## Crédits

Les textes adaptés de Wikipédia sont attribués sous CC BY-SA 4.0 et les pages sources sont incluses au site publié.

Les images affichent leur attribution et leur source, et `dist/credits.md` regroupe ces crédits.

### Ajouter une capture autorisée

Placez le fichier image dans `medias/` et ajoutez une entrée dans `medias/captures.json`, au même format de crédits que `medias/commons.json`.
Chaque entrée doit fournir `file`, `author`, `license` et une URL `source` en HTTPS.
Ajoutez aussi `license_url` en HTTPS, sauf pour une image du domaine public ou sous CC0.
La clé de l’entrée sert de nom d’image à référencer dans la fiche d’épisode, dans `images`, ou dans une question, dans `image`.

```json
{
  "Nom de la capture.jpg": {
    "file": "capture-episode.jpg",
    "author": "Nom de l’auteur",
    "license": "CC BY-SA 4.0",
    "license_url": "https://exemple.org/licence",
    "source": "https://exemple.org/source"
  }
}
```

## Fonctionnement technique

Le quiz repose sur quizator, un moteur de quiz générique décrit dans [quizator/README.md](quizator/README.md), et le code propre à Columbo se trouve dans `src/`.
Les exports Wikitext des pages Wikipédia à propos de Columbo sont conservés dans `docs/pages wikipedia/` et servent d’entrées à la commande `uv run columbo extract`.
La query string `?action=raw` a été ajoutée aux URL Wikipédia pour récupérer le source Wikitext des pages.
Cette commande les analyse avec `wikitextparser`, archive le texte brut dans `contenu/sources/` et crée les fiches d’épisodes dans `contenu/episodes/`.
Les fiches sont en Markdown, avec un bloc JSON de métadonnées et le texte de l’épisode converti en contenu lisible.
Le Wikitext original de chaque épisode reste aussi inclus dans sa fiche, et les modifications éditoriales des fiches existantes sont conservées par défaut.

Les questions écrites à la main sont stockées dans `contenu/questions/` sous forme de blocs JSON dans des fichiers Markdown.
Chaque question porte une catégorie dans le champ `category` et des extraits de fiche qui servent de preuves.
La commande `build` lit les fiches et les questions, génère les questions sur les titres et les repères d’épisodes, puis vérifie leurs identifiants, leurs réponses et leurs preuves.
Elle rassemble les métadonnées des épisodes, les questions et les crédits des images dans un seul fichier, `dist/data.json`.
Les thèmes ne sont pas des fichiers JSON séparés : l’application les forme à partir des valeurs de `category`.

Le fichier `quizator/src/quizator/web/js/app.js` charge `./data.json`, produit par le build sous `dist/data.json`, puis construit l’accueil et les questions à partir de ces données.
Les ressources web, les fiches, les sources et les images sont copiées dans `dist/`, que le serveur HTTP local ou l’hébergement statique peut servir directement.
Le service worker précharge les fichiers générés afin de permettre l’utilisation hors ligne.

```mermaid
flowchart TD
    W["Exports Wikitext<br>docs/pages wikipedia/"] --> X["extract<br>src/columbo/corpus.py"]
    X --> S["Archives brutes<br>contenu/sources/"]
    X --> F["Fiches d’épisodes<br>contenu/episodes/"]
    F --> B["build<br>src/columbo/build.py"]
    Q["Questions en Markdown<br>contenu/questions/"] --> B
    M["Médias et crédits<br>medias/"] --> B
    TH["Thème Columbo<br>src/theme/"] --> B
    WEB["Interface web<br>quizator/src/quizator/web/"] --> B
    B --> D["dist/data.json<br>métadonnées, questions, images"]
    B --> T["dist/<br>interface, fiches, sources, médias"]
    D --> A["Navigateur<br>app.js"]
    T --> A
    A --> C["Thèmes construits depuis category"]
```
