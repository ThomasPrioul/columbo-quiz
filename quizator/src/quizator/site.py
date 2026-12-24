import hashlib
import html
import json
import re
import shutil
from pathlib import Path

from .labels import load_labels, render_template
from .markdown import write_text
from .questions import validate_questions

ENGINE_WEB = Path(__file__).parent / "web"
ENGINE_TEMPLATES = {"index.html", "service-worker.js", "labels"}
THEME_CONFIG = {"app.json", "labels.json"}
SCHEMA = 2


def load_app_config(theme_dir: Path) -> dict:
    config = json.loads((theme_dir / "app.json").read_text("utf-8"))
    if not isinstance(config.get("id"), str) or not re.fullmatch(r"[a-z0-9-]+", config["id"]):
        raise ValueError("app.json : identifiant id invalide (minuscules, chiffres et tirets)")
    if not isinstance(config.get("lang"), str):
        raise ValueError("app.json : langue lang absente")
    icon = config.get("icon")
    if not isinstance(icon, dict) or not all(isinstance(icon.get(key), str) for key in ("src", "sizes", "type")):
        raise ValueError("app.json : icône icon {src, sizes, type} absente")
    if not (theme_dir / icon["src"]).is_file():
        raise ValueError(f"app.json : icône introuvable dans le thème : {icon['src']}")
    colors = config.get("theme_color")
    if not isinstance(colors, dict) or not all(isinstance(colors.get(key), str) for key in ("light", "dark")):
        raise ValueError("app.json : couleurs theme_color {light, dark} absentes")
    for stylesheet in config.setdefault("stylesheets", []):
        if not (theme_dir / stylesheet).is_file():
            raise ValueError(f"app.json : feuille de style introuvable dans le thème : {stylesheet}")
    binary = config.get("binary_choices")
    if binary is not None and (not isinstance(binary, list) or len(binary) != 2):
        raise ValueError("app.json : binary_choices doit contenir deux valeurs")
    return config


def _copy_tree(source: Path, target: Path, skip: set[str]) -> None:
    for child in source.iterdir():
        if child.name in skip:
            continue
        if child.is_dir():
            shutil.copytree(child, target / child.name, dirs_exist_ok=True)
        else:
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(child, target / child.name)


def _clean(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for child in output_dir.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()


def _page(config: dict, labels: dict) -> str:
    stylesheets = "".join(
        f'\n    <link rel="stylesheet" href="./{html.escape(path)}">' for path in config["stylesheets"]
    )
    credits = ""
    if config.get("credits"):
        credits = f'<a href="./{html.escape(config["credits"])}">{html.escape(labels["settings"]["credits"])}</a>'
    runtime = json.dumps({"id": config["id"], "lang": config["lang"], "labels": labels}, ensure_ascii=False)
    template = (ENGINE_WEB / "index.html").read_text("utf-8")
    return render_template(template, {"app": config, "labels": labels}, {
        "stylesheets": stylesheets,
        "credits": credits,
        "config": runtime.replace("<", "\\u003c"),
    })


def _manifest(config: dict, labels: dict) -> str:
    manifest = {
        "name": labels["app"]["title"],
        "short_name": labels["app"]["short_name"],
        "description": labels["app"]["description"],
        "lang": config["lang"],
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": config["theme_color"]["light"],
        "theme_color": config["theme_color"]["light"],
        "icons": [{"src": f"./{config['icon']['src']}", "sizes": config["icon"]["sizes"],
                   "type": config["icon"]["type"], "purpose": "any"}],
    }
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def build_site(theme_dir: Path, output_dir: Path, questions: list[dict], images: dict, media_dir: Path,
               files: dict[str, Path | str] | None = None, extra: dict | None = None) -> None:
    """Assemble le site statique : moteur web, thème, données, médias et service worker."""
    config = load_app_config(theme_dir)
    labels = load_labels(config["lang"], theme_dir / "labels.json")
    validate_questions(questions, config.get("binary_choices"))
    for question in questions:
        if question.get("image") and question["image"] not in images:
            raise ValueError(f"{question['id']} : image sans crédit ni fichier")
    data = {"schema": SCHEMA, "questions": questions, "images": images, **(extra or {})}

    _clean(output_dir)
    _copy_tree(ENGINE_WEB, output_dir, ENGINE_TEMPLATES)
    _copy_tree(theme_dir, output_dir, THEME_CONFIG)
    write_text(output_dir / "index.html", _page(config, labels))
    write_text(output_dir / "manifest.webmanifest", _manifest(config, labels))
    write_text(output_dir / "data.json", json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    for image in images.values():
        target = output_dir / "medias" / image["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(media_dir / image["file"], target)
    for name, source in (files or {}).items():
        target = output_dir / name
        if isinstance(source, str):
            write_text(target, source)
        elif source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    write_text(output_dir / ".nojekyll", "")

    assets = sorted(path.relative_to(output_dir).as_posix() for path in output_dir.rglob("*")
                    if path.is_file() and path.name not in {"service-worker.js", ".nojekyll"})
    digest = hashlib.sha256()
    for name in assets:
        digest.update(name.encode())
        digest.update((output_dir / name).read_bytes())
    worker = (ENGINE_WEB / "service-worker.js").read_text("utf-8")
    write_text(output_dir / "service-worker.js",
               worker.replace("__APP_ID__", config["id"])
               .replace("__VERSION__", digest.hexdigest()[:16])
               .replace("__ASSETS__", json.dumps(["./", *("./" + name for name in assets)], ensure_ascii=False)))
