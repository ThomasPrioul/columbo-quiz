import html
import json
import re
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import wikitextparser as wtp
from quizator import write_text

from .corpus import filenames
from .paths import CONTENT, MEDIA, SOURCES

EXTRA = {"Mickey Spillane Columbo 1974.JPG", "Patrick Macnee Columbo 1975.JPG"}
AUTHOR_OVERRIDES = {
    # Commons' file page credits Sannse, but lacks the structured Information template.
    "Basset Hound 600.jpg": "Sannse",
}


def fetch(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "ColumboCards/0.1 (educational quiz; Commons attribution)"})
    with urlopen(request, timeout=40) as response:
        return response.read()


def sync_media() -> None:
    names = EXTRA.copy()
    for path in SOURCES.rglob("*.wikitext"):
        names.update(filenames(wtp.parse(path.read_text("utf-8"))))
    params = dict(action="query", format="json", formatversion=2, prop="imageinfo",
                  titles="|".join("File:" + name for name in sorted(names)), iiprop="url|extmetadata",
                  iiurlwidth=500)
    response = json.loads(fetch("https://commons.wikimedia.org/w/api.php?" + urlencode(params)))
    credits = {}
    skipped = {}
    for page in response["query"]["pages"]:
        name = page["title"].removeprefix("File:")
        if "imageinfo" not in page:
            skipped[name] = "Fichier Commons introuvable"
            continue
        info = page["imageinfo"][0]
        meta = {k: html.unescape(re.sub(r"<[^>]*>", "", str(v["value"]))).strip()
                for k, v in info["extmetadata"].items()}
        license_name = meta.get("LicenseShortName", "")
        if not (
            license_name in {"Public domain", "CC0"}
            or re.fullmatch(r"CC BY(?:-SA)? [1-4]\.0", license_name)
        ):
            skipped[name] = f"Licence à vérifier : {license_name}"
            continue
        author = meta.get("Attribution") or meta.get("Artist") or AUTHOR_OVERRIDES.get(name)
        if not author and license_name not in {"Public domain", "CC0"}:
            skipped[name] = "Crédit d'auteur absent"
            continue
        if not author:
            author = "Auteur non indiqué sur Commons"
        filename = f"commons-{page['pageid']}.jpg"
        path = MEDIA / filename
        if not path.exists():
            try:
                data = fetch(info.get("thumburl", info["url"]))
            except (URLError, TimeoutError) as error:
                skipped[name] = f"Téléchargement impossible : {error}"
                continue
            if not data.startswith(b"\xff\xd8\xff"):
                skipped[name] = "Miniature non JPEG"
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        credits[name] = dict(file=filename, author=author,
                             license=license_name, license_url=meta.get("LicenseUrl", "").replace("http://", "https://"),
                             source=info["descriptionurl"])
        print(f"{filename} : {name}")
    write_text(MEDIA / "commons.json", json.dumps(credits, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    write_text(MEDIA / "non-telecharges.json", json.dumps(skipped, ensure_ascii=False, indent=2) + "\n")
    for name, reason in skipped.items():
        print(f"NON TÉLÉCHARGÉ : {name} : {reason}")
    document = "# Médias Wikipédia et Commons\n\nMiniatures téléchargées, non retouchées. Les portraits génériques ne sont pas des photos d'un épisode identifié.\n"
    for name, item in sorted(credits.items()):
        document += f"\n## {name}\n\n![{name}](../medias/{item['file']})\n\n"
        document += f"Auteur : {item['author']} · Licence : {item['license']} · [Source]({item['source']})\n"
        if item["license_url"]:
            document += f"\n[Texte de la licence]({item['license_url']})\n"
    if skipped:
        document += "\n## À compléter\n\n" + "".join(f"- {name} : {reason}\n" for name, reason in skipped.items())
    write_text(CONTENT / "medias.md", document)
