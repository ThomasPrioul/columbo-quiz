import json
import re
from pathlib import Path


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def fenced(text: str, language: str) -> str:
    fence = "`" * max(3, max((len(run) + 1 for run in re.findall(r"`+", text)), default=0))
    return f"{fence}{language}\n{text}\n{fence}\n"


def json_blocks(text: str) -> list:
    return [json.loads(match) for match in re.findall(r"(?m)^```json\r?\n(.*?)^```[ \t]*$", text, re.S)]
