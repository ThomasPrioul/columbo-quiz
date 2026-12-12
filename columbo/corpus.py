import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote

import wikitextparser as wtp

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "docs" / "pages wikipedia"
CONTENT = ROOT / "contenu"
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
ORDINALS = (
    "première deuxième troisième quatrième cinquième sixième septième huitième "
    "neuvième dixième onzième douzième treizième quatorzième quinzième seizième "
    "dix-septième dix-huitième"
).split()
FIELDS = {
    "titre original": "Titre original",
    "traduction titre": "Traduction littérale du titre",
    "première diffusion": "Première diffusion",
    "réalisateur": "Réalisation",
    "réalisation": "Réalisation",
    "scénariste": "Scénario",
    "invités": "Distribution",
    "commentaire": "Anecdotes et commentaires",
}


def article(page: Path) -> str:
    return "https://fr.wikipedia.org/wiki/" + quote(page.stem)


def catalogue(text: str) -> dict[int, dict]:
    records = {}
    for section in wtp.parse(text).get_sections(include_subsections=False):
        heading = (section.title or "").strip().lower()
        if "<s>" in heading:
            continue  # Le projet de saison 19 n'a pas été tourné.
        lines = re.findall(r"^#\s*\[(\d+)\]\s*(.+)$", section.contents, re.M)
        if not lines:
            continue
        prefix = heading.split()[0]
        season = 0 if prefix in {"téléfilm", "pilote"} else ORDINALS.index(prefix) + 1
        for rank, (number, line) in enumerate(lines, start=1):
            titles = re.match(r"''(.+?)''\s*\(''(.+?)''\)", line) or re.match(
                r"''(.+?)\s*\((.+?)\)''", line
            )
            if not titles or int(number) in records:
                raise ValueError(f"Entrée de catalogue ambiguë : {line}")
            records[int(number)] = dict(
                numero=int(number), saison=season, rang=rank if season else int(number),
                fr=titles[1], vo=titles[2],
            )
    return records


def filenames(wiki: wtp.WikiText) -> list[str]:
    names = []
    for link in wiki.wikilinks:
        ns, _, name = link.target.partition(":")
        if ns.lower() in {"fichier", "file", "image"}:
            names.append(name.strip())
    for template in wiki.templates:
        for arg in template.arguments:
            if arg.name.strip().lower() == "image" and arg.value.strip():
                names.append(arg.value.strip())
    return sorted(set(names))


def render_template(template: wtp.Template) -> str:
    name = template.name.strip().casefold()
    args = {a.name.strip().casefold(): a.value.strip() for a in template.arguments}
    positional = [a.value.strip() for a in template.arguments if a.name.strip().isdigit()]
    constants = {
        "usa": "États-Unis ", "etats-unis": "États-Unis ", "états-unis": "États-Unis ",
        "france": "France ", "dr": "Dr ", "pr": "Pr ", "mme": "Mme ", "m.": "M. ",
        "melle": "Mlle ", "1er": "1er ", "1re": "1re ", ",": ",", "!": "|",
    }
    if name in constants:
        return constants[name] + " ".join(readable(value) for value in positional)
    if name == "lien":
        value = args.get("texte") or args.get("fr") or args.get("1") or args.get("trad")
        return readable(value) if value else str(template)
    if name in {"date", "date-", "unité", "nobr", "citation"}:
        return " ".join(readable(value) for value in positional)
    if name == "langue":
        value = args.get("texte") or args.get("2")
        return readable(value) if value else str(template)
    if name == "doublage":
        return " (" + ", ".join(f"{key.upper()} : {readable(value)}" for key, value in args.items()) + ")"
    # Unknown templates remain explicit; the full raw source is also archived.
    return str(template)


def readable(value: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    text = wtp.parse(text).plain_text(
        replace_templates=render_template, replace_parser_functions=False
    ).strip()
    return re.sub(
        r"(?m)^(\*+)[ \t]*",
        lambda match: "  " * (len(match[1]) - 1) + "- ",
        text,
    )


def fenced(text: str, language: str) -> str:
    fence = "`" * max(3, max((len(run) + 1 for run in re.findall(r"`+", text)), default=0))
    return f"{fence}{language}\n{text}\n{fence}\n"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def extract(source_dir: Path = SOURCES, content_dir: Path = CONTENT, overwrite: bool = False) -> None:
    index = catalogue((source_dir / "Liste_des_épisodes_de_Columbo.wikitext").read_text("utf-8"))
    seen = set()
    preserved = 0
    pages = sorted(source_dir.rglob("*.wikitext"))
    for page in pages:
        original = page.read_bytes()
        raw = original.decode("utf-8")
        parsed = wtp.parse(raw)
        source = article(page)
        credit = f"[Contributeurs de Wikipédia]({source}) · [CC BY-SA 4.0]({LICENSE})"
        pics = filenames(parsed)
        archive = f"# {page.stem.replace('_', ' ')}\n\n{credit}\n\n"
        archive += "Export fourni : révision exacte inconnue. Texte intégral conservé, sans normalisation.\n\n"
        archive += f"SHA-256 : `{hashlib.sha256(original).hexdigest()}`\n\n"
        if pics:
            archive += "## Médias mentionnés\n\n" + "".join(
                f"- [{pic}](https://commons.wikimedia.org/wiki/File:{quote(pic.replace(' ', '_'))})\n"
                for pic in pics
            ) + "\n"
        archive += "## Source intégrale\n\n" + fenced(raw, "wikitext")
        write_text(content_dir / "sources" / f"{page.stem}.md", archive)
        sections = parsed.get_sections(include_subsections=False)
        for template in parsed.templates:
            if template.name.strip().casefold() != "saison de série télévisée/épisode":
                continue
            fields = [(a.name.strip().casefold(), a.value.strip()) for a in template.arguments]
            number = int(dict(fields)["numéro"].split()[0])
            if number in seen or number not in index:
                raise ValueError(f"Épisode inconnu ou en double : {number} dans {page}")
            seen.add(number)
            path = content_dir / "episodes" / f"{number:02}.md"
            if path.exists() and not overwrite:
                preserved += 1
                continue
            section = next(s for s in sections if s.span[0] <= template.span[0] < s.span[1])
            info = index[number] | {
                "source": source, "images": filenames(wtp.parse(section.string)),
            }
            text = f"# {number:02} · {info['fr']}\n\n" + fenced(json.dumps(info, ensure_ascii=False, indent=2), "json")
            text += f"\n{credit} · [Wikitext intégral](../sources/{quote(page.stem)}.md)\n"
            text += "\nFiche éditable. Le build lit cette fiche sans la réécrire. Saison = diffusion TV, pas DVD.\n"
            for key, value in fields:
                text += f"\n## {FIELDS.get(key, key.capitalize())}\n\n{readable(value)}\n"
            text += "\n## Compléments personnels\n\n"
            text += "## Source de l'épisode (sans perte)\n\n" + fenced(section.string, "wikitext")
            write_text(path, text)
    if missing := index.keys() - seen:
        raise ValueError(f"Fiches manquantes : {sorted(missing)}")
    print(f"{len(pages)} pages archivées, {len(seen)} épisodes, {preserved} fiches existantes préservées.")


def json_blocks(text: str) -> list:
    return [json.loads(match) for match in re.findall(r"(?m)^```json\r?\n(.*?)^```[ \t]*$", text, re.S)]


def load_episodes(content_dir: Path = CONTENT) -> list[dict]:
    episodes = []
    for path in sorted((content_dir / "episodes").glob("*.md")):
        text = path.read_text("utf-8")
        blocks = json_blocks(text)
        if not blocks or not isinstance(blocks[0], dict):
            raise ValueError(f"Métadonnées JSON absentes : {path}")
        info = blocks[0]
        for key in ("numero", "saison", "rang"):
            if type(info.get(key)) is not int:
                raise ValueError(f"Entier {key} absent : {path}")
        for key in ("fr", "vo", "source"):
            if not isinstance(info.get(key), str) or not info[key].strip():
                raise ValueError(f"Texte {key} absent : {path}")
        if not info["source"].startswith("https://fr.wikipedia.org/"):
            raise ValueError(f"Source Wikipédia invalide : {path}")
        body = text.split("## Source de l'épisode (sans perte)", 1)[0]
        episodes.append(info | {"texte": body, "fiche": f"fiches/{path.name}"})
    numbers = [episode["numero"] for episode in episodes]
    if len(numbers) != 69 or set(numbers) != set(range(1, 70)):
        raise ValueError("69 fiches uniques (01 à 69) sont requises. Exécuter d'abord main.py extract.")
    return sorted(episodes, key=lambda item: item["numero"])
