# AGENTS.md

## Écriture de documentation

Utilise un français naturel et des phrases simples et concises, sans sur-documenter.
Dans la documentation technique française, privilégie les formulations impersonnelles ou le vouvoiement et évite l'emploi excessif de la deuxième personne.
Ne mets pas d'emphase dans tes phrases, et ne documente pas systématiquement tout le comportement d'une fonction, demande moi d'abord.
Dans la prose Markdown ou AsciiDoc, écris une phrase par ligne source sans la couper, quelle que soit sa longueur, afin que les différences Git portent sur des phrases entières.
Préserve les structures Markdown comme les titres, les listes, les tableaux et les blocs de code délimités.
N'écris pas dans README.md de texte qui ressemble à une mémoire ou à des instructions pour une IA.
Utilise plutôt AGENTS.md pour cela.
N'écris pas dans README.md sans l'accord de l'utilisateur.
Dans README.md, privilégie une documentation concise destinée aux utilisateurs humains de l'application.
Une section technique destinée aux ingénieurs peut être ajoutée à la demande explicite de l'utilisateur.
N'utilise pas les README.md comme ta mémoire.
Utilise agents.md ou des fichiers dédiés pour ça, et demande moi avant.
Dans la prose de la documentation, n'emploie pas de point-virgule inutilement.
Scinde la phrase ou relie ses idées avec une conjonction et une ponctuation courante.
Avant de terminer une modification documentaire, relis les passages modifiés et supprime tout point-virgule qui ne semble pas indispensable dans un extrait de code, une commande ou une syntaxe citée.

## Fonctionnement technique de l’application

Le dépôt sépare un moteur de quiz générique, `quizator/`, et l’application Columbo qui l’utilise.
Le moteur est un projet Python autonome, destiné à devenir un sous-module Git, et sa documentation pour les agents IA se trouve dans [quizator/.github/skills/quizator/SKILL.md](quizator/.github/skills/quizator/SKILL.md).
Le code propre à Columbo se trouve dans `src/columbo/` et son thème dans `src/theme/` (configuration `app.json`, libellés `labels.json`, CSS, polices et logo).

Les exports Wikitext de Wikipédia sont conservés dans `docs/pages wikipedia/` et servent d’entrées à la commande `uv run columbo extract`.
Cette commande les analyse avec `wikitextparser`, archive le texte brut dans `contenu/sources/` et crée les fiches d’épisodes dans `contenu/episodes/`.
Les fiches sont en Markdown, avec un bloc JSON de métadonnées et le texte de l’épisode converti en contenu lisible.
Le Wikitext original de chaque épisode reste aussi inclus dans sa fiche, et les modifications éditoriales des fiches existantes sont conservées par défaut.

Les questions écrites à la main sont stockées dans `contenu/questions/` sous forme de blocs JSON dans des fichiers Markdown.
Chaque question porte une catégorie dans le champ `category` et un extrait de fiche dans `evidence`, complété si besoin par `extra_evidence`.
La commande `uv run columbo build` lit les fiches et les questions, génère les questions sur les titres et les repères d’épisodes, puis vérifie les extraits dans les fiches.
Elle convertit ensuite les questions au format générique de quizator, avec un contexte et des sources, et appelle `build_site`.
Le moteur valide les questions, assemble l’interface web avec le thème et écrit `dist/data.json`, qui contient les questions, les crédits des images et les épisodes.
Les thèmes du quiz ne sont pas des fichiers JSON séparés : l’interface les forme à partir des valeurs de `category`.

Le fichier `js/app.js` du moteur charge `./data.json` et construit l’accueil et les questions à partir de ces données.
Les libellés d’interface sont injectés dans `index.html` lors du build, et le service worker précharge les fichiers générés afin de permettre l’utilisation hors ligne.

```mermaid
flowchart TD
    W["Exports Wikitext<br>docs/pages wikipedia/"] --> X["extract<br>src/columbo/corpus.py"]
    X --> S["Archives brutes<br>contenu/sources/"]
    X --> F["Fiches d’épisodes<br>contenu/episodes/"]
    F --> B["build<br>src/columbo/build.py"]
    Q["Questions en Markdown<br>contenu/questions/"] --> B
    M["Médias et crédits<br>medias/"] --> B
    B --> G["build_site<br>quizator/src/quizator/site.py"]
    TH["Thème Columbo<br>src/theme/"] --> G
    WEB["Interface générique<br>quizator/src/quizator/web/"] --> G
    G --> D["dist/data.json<br>questions, images, épisodes"]
    G --> T["dist/<br>interface, thème, fiches, sources, médias"]
    D --> A["Navigateur<br>js/app.js"]
    T --> A
    A --> C["Thèmes construits depuis category"]
```

## Comportement attendu de l'agent IA

- Pour chaque appel à `pylanceFileSyntaxErrors`, renseigner explicitement `workspaceRoot` avec le chemin absolu de la racine de ce dépôt dans WSL, et non celui du dossier qui contient le fichier Python.
- Dès qu'une tâche nécessite de choisir entre plusieurs options que l'utilisateur n'a pas explicitement tranchées, poser une question de clarification et attendre sa réponse avant de choisir ou de modifier le code, y compris en mode `Agent` ou autonome. Ne pas décider seul au motif qu'une option semble évidente ou déductible du contexte.
- Quand on ajoute une chaîne de caractères destinée à l'affichage, la mettre dans les libellés JSON plutôt que de l'écrire en dur dans le code.
  Les libellés génériques vont dans `quizator/src/quizator/web/labels/fr.json` et les surcharges propres à Columbo dans `src/theme/labels.json`.
  Les clés utilisent des underscores.
- Lorsqu'une tâche de travail IA a besoin de valider l'écriture d'un code, considérer l'écriture d'un test unitaire et/ou fonctionnel.
Montrer les tests générés et demander à l'utilisateur s'ils sont pertinents.
