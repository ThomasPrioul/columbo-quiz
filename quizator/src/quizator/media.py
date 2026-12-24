import json
from pathlib import Path

FREE_LICENSES = {"Public domain", "CC0"}


def load_credits(media_dir: Path, names: tuple[str, ...] = ("commons.json", "captures.json")) -> dict:
    """Fusionne les fichiers de crédits présents. Le premier fichier est obligatoire."""
    credits = {}
    for index, name in enumerate(names):
        path = media_dir / name
        if index and not path.exists():
            continue
        items = json.loads(path.read_text("utf-8"))
        if credits.keys() & items.keys():
            raise ValueError("Identifiants de médias dupliqués")
        credits.update(items)
    for name, image in credits.items():
        for key in ("file", "author", "license", "source"):
            if not isinstance(image.get(key), str) or not image[key].strip():
                raise ValueError(f"{name} : crédit {key} absent")
        path = media_dir / image["file"]
        if not path.resolve().is_relative_to(media_dir.resolve()) or not path.is_file():
            raise ValueError(f"{name} : fichier local absent ou hors du dossier medias")
        if not image["source"].startswith("https://"):
            raise ValueError(f"{name} : URL de provenance HTTPS requise")
        if image["license"] not in FREE_LICENSES and not image.get("license_url", "").startswith("https://"):
            raise ValueError(f"{name} : URL HTTPS de licence requise")
    return credits
