---
name: quizator
description: Connaissance du moteur de quiz statique quizator (Python et web). À utiliser pour modifier le moteur, créer une nouvelle application de quiz, changer un thème, des libellés d'interface, des phrases de retour ou le format des questions.
---

# quizator

quizator est un moteur générique de quiz web statique, utilisable hors ligne.
Une application fournit des questions, un dossier de thème et des médias, puis appelle `build_site` pour produire un site prêt à servir.
Le moteur ne connaît aucun contenu métier : le vocabulaire, les couleurs, les polices, le logo et les choix binaires viennent du thème.

## Organisation

- `src/quizator/site.py` : `load_app_config` et `build_site`, qui assemblent le site.
- `src/quizator/questions.py` : `validate_questions` et `normal` (comparaison de textes insensible à la casse et aux espaces).
- `src/quizator/labels.py` : chargement, fusion et vérification des libellés, rendu du gabarit HTML.
- `src/quizator/media.py` : `load_credits`, qui lit et valide les crédits d'images.
- `src/quizator/markdown.py` : `write_text`, `fenced` et `json_blocks` pour les fichiers Markdown à blocs JSON.
- `src/quizator/web/index.html` : gabarit de la page unique.
- `src/quizator/web/js/` : `app.js` (interface), `quiz.mjs` (progression, statistiques, libellés) et `phrases.mjs` (générateur de phrases).
- `src/quizator/web/css/` : feuilles de style du moteur, une par zone de l'interface.
- `src/quizator/web/labels/<lang>.json` : libellés par défaut d'une langue.
- `src/quizator/web/service-worker.js` : gabarit du service worker.
- `tests/` : tests Python (`unittest`) et JavaScript (`node --test`).

Le moteur n'a aucune dépendance Python et se construit avec `uv_build`.
Il peut être extrait tel quel dans un dépôt séparé puis ajouté en sous-module Git.

## Dossier de thème

Le dossier de thème est copié à la racine du site, sauf `app.json` et `labels.json`.
Ses fichiers peuvent donc compléter ou remplacer ceux du moteur, par exemple `css/theme.css`, `fonts/` ou une icône.

`app.json` décrit l'application :

```json
{
  "id": "columbo",
  "lang": "fr",
  "icon": {"src": "logo.jpg", "sizes": "236x277", "type": "image/jpeg"},
  "theme_color": {"light": "#e8e1d3", "dark": "#24231f"},
  "stylesheets": ["css/fonts.css", "css/theme.css"],
  "binary_choices": ["Vrai", "Faux"],
  "credits": "credits.md"
}
```

- `id` : identifiant en minuscules, chiffres et tirets. Il préfixe les clés `localStorage` (`<id>-quiz-progression-v2`) et le cache du service worker.
- `lang` : langue de la page et nom du fichier de libellés par défaut.
- `icon` : icône du manifeste et du logo, relative au thème.
- `theme_color` : couleur de la barre du navigateur en mode clair et sombre.
- `stylesheets` : feuilles de style du thème, chargées après celles du moteur.
- `binary_choices` : facultatif, les deux seules valeurs autorisées pour une question à deux choix.
- `credits` : facultatif, chemin d'une page de crédits liée depuis les options.

`labels.json` surcharge les libellés de `web/labels/<lang>.json`.
La fusion est récursive et refuse toute clé absente des libellés par défaut ou tout changement de type.
Pour ajouter un libellé, il faut donc l'ajouter d'abord au moteur.

Le manifeste web est généré à partir de `app.title`, `app.short_name`, `app.description` et de `app.json`.

## Libellés et gabarit

Les libellés sont rendus au build.
Dans `index.html`, `{{ labels.section.cle }}` est remplacé par la valeur échappée en HTML et `{{ app.cle }}` lit `app.json`.
Les marqueurs `<!-- quizator:stylesheets -->`, `<!-- quizator:credits -->` et `<!-- quizator:config -->` reçoivent du HTML brut.
Le marqueur `config` contient le JSON `{id, lang, labels}`, lu par `app.js` dans `<script id="quizator-config">`.

Dans le JavaScript, `labelFormatter(labels)` renvoie `t("section.cle", valeurs)`, qui remplace les variables `{nom}` et lève une erreur si la clé n'existe pas.
Toute chaîne affichée doit passer par les libellés plutôt que d'être écrite en dur.

## Phrases de retour

Les clés `feedback.correct`, `feedback.incorrect` et `feedback.incorrect_multiple` sont des listes de gabarits.
À chaque réponse, `phraseGenerator` tire un gabarit au hasard, puis chaque groupe `[a|b|c]` est remplacé par une de ses options.
Les groupes peuvent être imbriqués et une option peut être vide : `[Bravo[ !|.]|Exact]` ou `Bien vu[, lieutenant|].`
La variable `{answers}` reçoit les bonnes réponses, jointes par `feedback.answers_separator`, après le tirage.
Le générateur évite de répéter deux fois de suite la même phrase lorsque c'est possible.
Le build vérifie que les crochets sont équilibrés.

Les préfixes `feedback.correct_prefix` et `feedback.incorrect_prefix` sont ajoutés devant la phrase.

## Format des questions

`build_site` reçoit une liste de questions déjà prêtes :

```json
{
  "id": "acteur-ken-franklin-03",
  "category": "Acteurs",
  "question": "Qui interprète Ken Franklin ?",
  "choices": ["Jack Cassidy", "Robert Culp", "Patrick McGoohan", "William Shatner"],
  "answer": "Jack Cassidy",
  "explanation": "Jack Cassidy interprète Ken Franklin.",
  "level": "Enquête",
  "context": "S01E01 · Le livre témoin",
  "image": "scene-01",
  "sources": [
    {"title": "Le livre témoin", "excerpt": "Jack Cassidy (Ken Franklin)", "url": "https://…", "document": "fiches/03.md"}
  ]
}
```

- `id` est unique, en minuscules, chiffres et tirets. Il sert de clé à la progression enregistrée.
- `category` forme les thèmes de l'accueil, triés selon `lang`.
- `choices` contient deux ou quatre valeurs distinctes. Avec deux choix, `binary_choices` s'applique s'il est défini.
- `answer` est une chaîne ou une liste d'au moins deux choix. Une liste active la sélection multiple.
- `level`, `context`, `image` et `sources` sont facultatifs. `context` s'affiche après la réponse pour ne pas la dévoiler.
- `image` est une clé du dictionnaire de crédits.
- Les sources apparaissent dans une fenêtre, avec un lien externe (`url`) et un document hors ligne (`document`) facultatifs.
- Les autres champs sont conservés dans `data.json` sans être lus par l'interface.

`data.json` vaut `{"schema": 2, "questions": [...], "images": {...}, ...extra}`.
L'interface refuse un autre numéro de schéma, qu'il faut incrémenter à chaque changement incompatible du format.

Les crédits d'images viennent de `load_credits(media_dir)`, qui lit `commons.json` puis, s'il existe, `captures.json`.
Chaque entrée exige `file`, `author`, `license` et une `source` en HTTPS, ainsi que `license_url` hors domaine public et CC0.

## Assemblage du site

`build_site(theme_dir, output_dir, questions, images, media_dir, files=None, extra=None)` suit ces étapes :

1. Valider `app.json`, les libellés, les questions et les images.
2. Vider `output_dir`, copier l'interface du moteur, puis le thème par-dessus.
3. Écrire `index.html`, `manifest.webmanifest` et `data.json`, avec `extra` fusionné dans les données.
4. Copier les images dans `medias/` et écrire `files`, où une chaîne devient un fichier texte et un `Path` est copié (fichier ou dossier).
5. Générer le service worker, qui précharge tous les fichiers produits avec une version calculée à partir de leur contenu.

## CSS

Chaque feuille du moteur est enveloppée dans `@layer quizator` et utilise l'imbrication CSS native (`&`, `@media` imbriqués).
Les règles du thème, hors couche, l'emportent donc toujours sur celles du moteur, sans surenchère de sélecteurs.
`css/tokens.css` définit les variables surchargeables : couleurs `--color-*` (souvent avec `light-dark()`), rayons `--radius-*` et polices `--font-title`, `--font-display`, `--font-brand`, `--font-body` et `--font-mono`.
Un thème commence par redéfinir ces variables dans `:root`, puis ajoute des règles ciblées si besoin.
L'ordre de chargement est défini dans `index.html` : tokens, base, buttons, layout, home, quiz, choices, feedback, dialogs, puis les feuilles du thème.

## Créer une nouvelle application

1. Créer un projet Python qui dépend de quizator, par exemple avec `quizator = { path = "quizator", editable = true }` dans `[tool.uv.sources]`.
2. Créer un dossier de thème avec `app.json`, `labels.json`, une icône et une feuille `css/theme.css` qui redéfinit les tokens.
3. Écrire un script qui produit les questions au format ci-dessus, puis appelle `build_site`.
4. Servir le dossier de sortie avec un serveur HTTP statique, par exemple `python -m http.server --directory dist`.

L'application Columbo du dépôt parent en est un exemple complet : `src/columbo/build.py` convertit ses questions et `src/theme/` contient son thème.

## Tests

```sh
uv run python -m unittest discover -s quizator/tests
node --test quizator/tests/
```
