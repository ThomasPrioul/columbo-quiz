import re
from collections.abc import Sequence


def normal(text: str) -> str:
    return " ".join(text.replace("’", "'").split()).casefold()


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_questions(questions: list[dict], binary_choices: Sequence[str] | None = None) -> None:
    ids = set()
    for question in questions:
        label = question.get("id")
        if not isinstance(label, str) or not re.fullmatch(r"[a-z0-9-]+", label) or label in ids:
            raise ValueError(f"Identifiant de question invalide ou dupliqué : {label}")
        ids.add(label)
        for key in ("category", "question", "explanation"):
            if not _text(question.get(key)):
                raise ValueError(f"{label} : texte {key} manquant")
        for key in ("level", "context", "image"):
            if key in question and not _text(question[key]):
                raise ValueError(f"{label} : texte {key} invalide")
        choices = question.get("choices")
        if not isinstance(choices, list) or not all(_text(choice) for choice in choices):
            raise ValueError(f"{label} : choix invalides")
        if len(choices) not in (2, 4) or len({normal(choice) for choice in choices}) != len(choices):
            raise ValueError(f"{label} : deux ou quatre choix distincts requis")
        if len(choices) == 2 and binary_choices and set(choices) != set(binary_choices):
            raise ValueError(f"{label} : les choix binaires doivent être {' / '.join(binary_choices)}")
        answer = question.get("answer")
        if isinstance(answer, str):
            answers = [answer]
        elif isinstance(answer, list) and len(answer) >= 2 and all(isinstance(item, str) for item in answer):
            answers = answer
        else:
            raise ValueError(f"{label} : réponse invalide")
        if len(set(answers)) != len(answers) or not all(item in choices for item in answers):
            raise ValueError(f"{label} : les réponses doivent être distinctes et figurer dans les choix")
        sources = question.get("sources", [])
        if not isinstance(sources, list):
            raise ValueError(f"{label} : sources invalides")
        for source in sources:
            if (not isinstance(source, dict) or not _text(source.get("title")) or not _text(source.get("excerpt"))
                    or any(key in source and not _text(source[key]) for key in ("url", "document"))):
                raise ValueError(f"{label} : source invalide")
