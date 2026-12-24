# Columbo Cards

Quiz PWA en français : fichiers statiques, JavaScript sans framework et aucune
API ni serveur d'application au runtime. `dist/` contient le site prêt à publier.

## Corpus et commandes

Les sources fournies sont dans `docs/pages wikipedia/` et
`docs/pages wikipedia/episodes/`, dont les trois épisodes de la saison 6.
L'environnement Python utilise uv :

```powershell
uv sync
uv run python main.py extract
uv run python main.py media
uv run python main.py build
uv run python -m unittest discover -s tests -v
node --test tests/*.test.mjs
```

- `extract` parse les modèles avec `wikitextparser`. Il crée une fiche par
  épisode dans `contenu/episodes/` et conserve chaque export wikitext complet
  dans `contenu/sources/`, avec son empreinte SHA-256. Les fiches gardent aussi
  le wikitext exact de leur section d'épisode.
- Les fiches Markdown sont la source du build : elles ne sont pas réécrites par
  `build`. Une fiche existante n'est pas écrasée par `extract`. Si tu veux
  réextraire les sources et remplacer explicitement les fiches, utilise
  `uv run python main.py extract --overwrite-fiches` : cette action remplace
  les compléments faits dans ces fiches.
- `contenu/questions/*.md` contient les QCM narratifs et leurs extraits
  justificatifs. Le build vérifie identifiants, réponses, choix, extraits et
  photos. Les faux choix sont inventés ; l'extrait référence le fait source,
  mais ne constitue pas une vérification indépendante de Wikipédia.
  `reponse` est une chaîne pour un choix unique ou un tableau d'au moins deux
  choix pour une sélection multiple. `preuve` cite la fiche de `episode` ;
  `preuves` peut ajouter des objets `episode` / `texte` pour les autres fiches.
- `media` consulte Commons, conserve auteur, licence et URL source, et n'inclut
  que les licences qu'il peut vérifier. `contenu/medias.md` recense les images
  téléchargées et celles laissées de côté.
- `build` compile les titres et les repères saison/épisode (`S02E03`) depuis les
  fiches, ajoute les QCM éditoriaux, puis assemble `dist/`. Une révision
  éditoriale ne nécessite donc pas de modifier Python ou JavaScript.
  Les codes suivent les saisons TV originales ; les deux téléfilms précédant la
  série restent identifiés séparément. Les coffrets DVD regroupent autrement les
  épisodes à partir de la saison 11.

## Photos et droits

Les portraits Commons ne sont pas automatiquement présentés comme des captures
de leur épisode. Les images choisies pour les questions visuelles correspondent
à des photos de plateau Commons identifiées. Les épisodes sans scène adaptée
sont listés dans `contenu/photos-a-fournir.md`.

Pour une image fournie localement, ajoute le fichier sous `medias/captures/` et
une entrée dans `medias/captures.json` avec l'identifiant `capture:NN`, son
chemin relatif, l'auteur, la licence et sa source. Le build exige des crédits
non vides. **Détenir un épisode ne donne pas automatiquement le droit de publier
une capture** ; confirme les droits et documente-les avant de déployer.

Les textes adaptés de Wikipédia sont attribués sous CC BY-SA 4.0 ; les pages
sources sont archivées dans le site publié. Les images affichent leur attribution
et leur source. `dist/credits.md` regroupe ces crédits.

## Identité visuelle

L'interface associe fond beige d'imperméable (`#e8e1d3`), boutons clairs
(`#f5f2eb`), encre anthracite, olive et accent rouille. Les bordures épaisses
des boutons et les tons chauds évoquent les graphismes des années 1970.
Folio BQ Bold Extended est réservée aux titres principaux, en capitales. Arimo
est utilisée pour les textes et réponses, Besley pour les titres secondaires,
Archivo Black pour la marque et une police de machine à écrire pour les repères.
Le nom de l'épisode apparaît en jaune sur fond sombre après la réponse. Les
polices sont dans `web/fonts/`, incluses dans le site et disponibles hors ligne ;
les licences SIL Open Font License d'Arimo, Besley et Archivo Black y figurent.
Les conditions de redistribution de Folio restent à documenter avant publication.
L'application utilise directement `web/logo.jpg`.
Les couleurs, polices et états des composants sont définis dans `web/styles.css`.
Le thème suit automatiquement la préférence claire ou sombre du système via
`color-scheme` et `light-dark()`, en conservant les tons chauds dans les deux modes.

## Application et publication

L'accueil présente le bilan global et le nombre de bonnes réponses par thème.
Chaque thème ouvre ses questions ; « Toutes les questions » réunit tous les
thèmes. Les options et les sources s'ouvrent dans des fenêtres modales ; la
révision reprend les erreurs du thème en cours, ou de tous les thèmes depuis
l'accueil. Sur mobile, les réponses et l'action pour passer ou continuer sont
rapprochées du bas de l'écran lorsque la hauteur disponible le permet.
Pour une question à réponses multiples, sélectionnez toutes les bonnes réponses
puis validez : une sélection incomplète ou contenant un intrus est incorrecte.
La progression est conservée localement ; les anciennes réponses sont
migrées vers le nouveau format. Le service worker précharge le site, les fiches,
les archives et les images, et son cache est versionné à chaque build.

Teste avec `uv run python -m http.server 8765 --directory dist`, puis ouvre
`http://127.0.0.1:8765/`. Il faut HTTP(S) : `file://` ne permet pas le service
worker. Le workflow `.github/workflows/pages.yml` teste puis publie `dist/` sur
GitHub Pages lors d'un push sur `master`. Choisis « GitHub Actions » comme
source Pages dans les paramètres du dépôt.
