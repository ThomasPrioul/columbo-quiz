import html
import json
import re
from pathlib import Path

LABELS_DIR = Path(__file__).parent / "web" / "labels"
ALTERNATIVES = re.compile(r"\[[^\[\]]*\]")
PLACEHOLDER = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


def merge_labels(base: dict, override: dict, path: str = "") -> dict:
    """Applique les labels d'une application sur ceux du moteur, sans accepter de clé inconnue."""
    merged = dict(base)
    for key, value in override.items():
        name = f"{path}{key}"
        if key not in base:
            raise ValueError(f"Label inconnu : {name}")
        if isinstance(base[key], dict) != isinstance(value, dict) or isinstance(base[key], list) != isinstance(value, list):
            raise ValueError(f"Type de label incompatible : {name}")
        merged[key] = merge_labels(base[key], value, f"{name}.") if isinstance(value, dict) else value
    return merged


def check_labels(labels: dict, path: str = "") -> None:
    for key, value in labels.items():
        name = f"{path}{key}"
        if isinstance(value, dict):
            check_labels(value, f"{name}.")
        elif isinstance(value, list):
            if not value or not all(isinstance(item, str) and item.strip() for item in value):
                raise ValueError(f"Liste de phrases vide ou invalide : {name}")
            for item in value:
                remainder = _innermost(item)
                if "[" in remainder or "]" in remainder:
                    raise ValueError(f"Crochets déséquilibrés dans {name} : {item}")
        elif not isinstance(value, str):
            raise ValueError(f"Label non textuel : {name}")


def _innermost(text: str) -> str:
    while True:
        reduced = ALTERNATIVES.sub("", text)
        if reduced == text:
            return text
        text = reduced


def load_labels(lang: str, override_path: Path | None = None) -> dict:
    base_path = LABELS_DIR / f"{lang}.json"
    if not base_path.is_file():
        raise ValueError(f"Langue non prise en charge par quizator : {lang}")
    labels = json.loads(base_path.read_text("utf-8"))
    if override_path is not None and override_path.is_file():
        labels = merge_labels(labels, json.loads(override_path.read_text("utf-8")))
    check_labels(labels)
    return labels


def lookup(context: dict, path: str):
    value = context
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise KeyError(f"Valeur de gabarit introuvable : {path}")
        value = value[part]
    return value


def render_template(template: str, context: dict, raw: dict[str, str] | None = None) -> str:
    """Remplace {{ chemin }} par une valeur échappée et <!-- quizator:nom --> par du HTML brut."""
    def replace(match: re.Match) -> str:
        value = lookup(context, match[1])
        if not isinstance(value, str):
            raise ValueError(f"Valeur de gabarit non textuelle : {match[1]}")
        return html.escape(value)

    text = PLACEHOLDER.sub(replace, template)
    for name, value in (raw or {}).items():
        marker = f"<!-- quizator:{name} -->"
        if marker not in text:
            raise ValueError(f"Marqueur absent du gabarit : {marker}")
        text = text.replace(marker, value)
    return text
