# quizator

Moteur générique de quiz web statique, utilisable hors ligne.
Une application de quiz fournit ses questions, un thème et ses libellés, puis quizator assemble un site prêt à être servi.

## Contenu

- `src/quizator/` : bibliothèque Python de validation et d'assemblage du site.
- `src/quizator/web/` : interface web générique (HTML, CSS, JavaScript, service worker).
- `src/quizator/web/labels/` : libellés par défaut, un fichier JSON par langue.
- `tests/` : tests Python et JavaScript du moteur.
- `.github/skills/quizator/SKILL.md` : description détaillée du moteur pour les agents IA.

## Utilisation

L'application déclare quizator comme dépendance, par exemple avec uv :

```toml
[tool.uv.sources]
quizator = { path = "quizator", editable = true }
```

Elle appelle ensuite `build_site` avec son dossier de thème et ses questions :

```python
from quizator import build_site

build_site(theme_dir, output_dir, questions, images, media_dir)
```

Le dossier de thème contient au minimum `app.json` et, si besoin, `labels.json` pour surcharger les libellés par défaut.

## Tests

```sh
uv run python -m unittest discover -s quizator/tests
node --test quizator/tests/
```
