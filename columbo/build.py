import hashlib
import json
import re
import shutil
from pathlib import Path
from random import Random

from .corpus import CONTENT, ROOT, json_blocks, load_episodes, write_text

MEDIA = ROOT / "medias"
WEB = ROOT / "web"
DIST = ROOT / "dist"


def normal(text: str) -> str:
    return " ".join(text.replace("’", "'").split()).casefold()


def episode_reference(episode: dict) -> str:
    if episode["saison"] > 0 and episode["rang"] > 0:
        return f"S{episode['saison']:02}E{episode['rang']:02}"
    if episode["saison"] == 0 and episode["numero"] in (1, 2):
        return "Téléfilm de 1968" if episode["numero"] == 1 else "Pilote de 1971"
    raise ValueError(f"Position saison/épisode invalide : {episode['numero']}")


def validate_questions(questions: list[dict], episodes: list[dict]) -> None:
    ids = set()
    by_number = {episode["numero"]: episode for episode in episodes}
    for question in questions:
        label = question.get("id")
        if not isinstance(label, str) or not re.fullmatch(r"[a-z0-9-]+", label) or label in ids:
            raise ValueError(f"Identifiant de question invalide ou dupliqué : {label}")
        ids.add(label)
        episode = by_number.get(question.get("episode"))
        if episode is None:
            raise ValueError(f"{label} : épisode inconnu")
        for key in ("categorie", "question", "explication", "preuve"):
            if not isinstance(question.get(key), str) or not question[key].strip():
                raise ValueError(f"{label} : texte {key} manquant")
        choices = question.get("choix")
        if not isinstance(choices, list) or not all(isinstance(choice, str) and choice.strip() for choice in choices):
            raise ValueError(f"{label} : choix invalides")
        if len(choices) not in (2, 4) or len({normal(choice) for choice in choices}) != len(choices):
            raise ValueError(f"{label} : deux ou quatre choix distincts requis")
        if len(choices) == 2 and set(choices) != {"Vrai", "Faux"}:
            raise ValueError(f"{label} : les choix binaires doivent être Vrai / Faux")
        answer = question.get("reponse")
        if isinstance(answer, str):
            answers = [answer]
        elif isinstance(answer, list) and len(answer) >= 2 and all(isinstance(item, str) for item in answer):
            answers = answer
        else:
            raise ValueError(f"{label} : réponse invalide")
        if len(set(answers)) != len(answers) or not all(item in choices for item in answers):
            raise ValueError(f"{label} : les réponses doivent être distinctes et figurer dans les choix")
        if normal(question["preuve"]) not in normal(episode["texte"]):
            raise ValueError(f"{label} : extrait justificatif absent de la fiche Markdown")
        extra_evidence = question.get("preuves", [])
        if not isinstance(extra_evidence, list):
            raise ValueError(f"{label} : extraits complémentaires invalides")
        for evidence in extra_evidence:
            if not isinstance(evidence, dict):
                raise ValueError(f"{label} : extrait complémentaire invalide")
            evidence_episode = by_number.get(evidence.get("episode"))
            text = evidence.get("texte")
            if (evidence_episode is None or not isinstance(text, str) or not text.strip()
                    or normal(text) not in normal(evidence_episode["texte"])):
                raise ValueError(f"{label} : extrait complémentaire absent de la fiche Markdown")


def reuse_episode_distractors(questions: list[dict]) -> None:
    seed = Random(19710916)
    by_category: dict[str, list[dict]] = {}
    for question in questions:
        if question.get("niveau") == "Enquête" and isinstance(question.get("reponse"), str):
            by_category.setdefault(question["categorie"], []).append(question)

    for question in questions:
        answer = question.get("reponse")
        choices = question.get("choix")
        if (question.get("niveau") != "Enquête" or question.get("categorie") == "Vrai / faux"
                or not isinstance(answer, str) or not isinstance(choices, list)):
            continue

        answer_key = normal(answer)
        candidates = {}
        for source in by_category.get(question["categorie"], []):
            value = source["reponse"].strip()
            if (source["episode"] != question["episode"] and len(value) <= 180
                    and not value.isdecimal() and normal(value) != answer_key):
                candidates.setdefault(normal(value), value)
        if not candidates or any(normal(choice) in candidates for choice in choices):
            continue

        wrong_indices = [index for index, choice in enumerate(choices) if normal(choice) != answer_key]
        available = [value for key, value in candidates.items()
                     if all(normal(choice) != key for choice in choices)]
        if wrong_indices and available:
            choices[seed.choice(wrong_indices)] = seed.choice(available)


def questions_from_markdown(episodes: list[dict], content_dir: Path = CONTENT) -> list[dict]:
    seed = Random(19710915)
    questions = []
    seasonal = [item for item in episodes if item["saison"] > 0]
    references = [episode_reference(item) for item in episodes]
    if len(set(references)) != len(references):
        raise ValueError("Positions saison/épisode dupliquées")
    for episode in episodes:
        number = episode["numero"]
        others = [item for item in episodes if item["numero"] != number]
        for key, category, label, prompt, proof in (
            ("vo", "Titres", "vo", f"Quel est le titre original de « {episode['fr']} » ?", episode["vo"]),
            ("fr", "Titres", "fr", f"Quel est le titre français de « {episode['vo']} » ?", episode["fr"]),
        ):
            value = str(episode[key])
            choices = [value, *(str(item[key]) for item in seed.sample(others, 3))]
            questions.append(dict(
                id=f"{label}-{number}", episode=number, categorie=category,
                question=prompt, reponse=value, choix=choices,
                explication=f"« {episode['fr']} » a pour titre original « {episode['vo']} » ({episode_reference(episode)}).",
                preuve=proof, niveau="Repérage",
            ))
        if episode["saison"] > 0:
            seasonal_others = [item for item in seasonal if item["numero"] != number]
            reference = episode_reference(episode)
            questions.append(dict(
                id=f"saison-{number}", episode=number, categorie="Repères",
                question=f"Quel est le numéro de saison et d'épisode de « {episode['fr']} » ?",
                reponse=reference,
                choix=[reference, *(episode_reference(item) for item in seed.sample(seasonal_others, 3))],
                explication=f"« {episode['fr']} » est {reference} selon la numérotation TV originale. Les coffrets DVD regroupent autrement les épisodes à partir de la saison 11.",
                preuve=f'"saison": {episode["saison"]}', niveau="Repérage",
            ))
    for path in sorted((content_dir / "questions").glob("*.md")):
        for block in json_blocks(path.read_text("utf-8")):
            items = block if isinstance(block, list) else [block]
            for item in items:
                questions.append(item | {"niveau": "Enquête"})
    validate_questions(questions, episodes)
    reuse_episode_distractors(questions)
    by_number = {episode["numero"]: episode for episode in episodes}
    for question in questions:
        episode = by_number[question["episode"]]
        question["source"] = episode["source"]
        question["fiche"] = episode["fiche"]
        if "preuves" in question:
            question["preuves"] = [
                evidence | {
                    "source": by_number[evidence["episode"]]["source"],
                    "fiche": by_number[evidence["episode"]]["fiche"],
                    "titre": by_number[evidence["episode"]]["fr"],
                }
                for evidence in question["preuves"]
            ]
    return questions


def load_media(media_dir: Path) -> dict:
    credits = json.loads((media_dir / "commons.json").read_text("utf-8"))
    if (media_dir / "captures.json").exists():
        local = json.loads((media_dir / "captures.json").read_text("utf-8"))
        if credits.keys() & local.keys():
            raise ValueError("Identifiants de médias dupliqués")
        credits.update(local)
    for name, image in credits.items():
        for key in ("file", "author", "license", "source"):
            if not isinstance(image.get(key), str) or not image[key].strip():
                raise ValueError(f"{name} : crédit {key} absent")
        path = media_dir / image["file"]
        if not path.resolve().is_relative_to(media_dir.resolve()) or not path.is_file():
            raise ValueError(f"{name} : fichier local absent ou hors du dossier medias")
        if not image["source"].startswith("https://"):
            raise ValueError(f"{name} : URL de provenance HTTPS requise")
        if image["license"] not in {"Public domain", "CC0"} and not image.get("license_url", "").startswith("https://"):
            raise ValueError(f"{name} : URL HTTPS de licence requise")
    return credits


def build(content_dir: Path = CONTENT, media_dir: Path = MEDIA, output_dir: Path = DIST) -> None:
    episodes = load_episodes(content_dir)
    questions = questions_from_markdown(episodes, content_dir)
    credits = load_media(media_dir)
    for question in questions:
        if question.get("image") and question["image"] not in credits:
            raise ValueError(f"{question['id']} : image sans crédit ni fichier")
    linked = {episode["numero"]: set(episode.get("images", [])) for episode in episodes}
    for question in questions:
        if question.get("image"):
            linked[question["episode"]].add(question["image"])
    missing = [episode for episode in episodes if not linked[episode["numero"]]]
    coverage = "# Photos de plateau à compléter\n\n"
    coverage += "Photos rattachées après vérification : " + ", ".join(
        episode_reference(episode) for episode in episodes if episode["numero"] in (17, 22, 25, 29)
    ) + ". Portraits génériques non substitués aux scènes.\n\n"
    coverage += "Les fichiers manquants ne bloquent pas le quiz. Pour ajouter une capture autorisée, voir le README (medias/captures.json).\n\n"
    coverage += "Détenir un épisode ne donne pas automatiquement le droit de publier ses captures.\n\n"
    coverage += "".join(f"- [ ] {episode_reference(episode)} — {episode['fr']}\n" for episode in missing)
    write_text(content_dir / "photos-a-fournir.md", coverage)
    for episode in episodes:
        episode["images"] = sorted(linked[episode["numero"]])
        episode["repere"] = episode_reference(episode)
        del episode["texte"]
    data = {"schema": 1, "episodes": episodes, "questions": questions, "images": credits}
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
    output_dir.mkdir(parents=True, exist_ok=True)
    for child in output_dir.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    write_text(output_dir / "data.json", encoded)
    for asset in WEB.iterdir():
        if asset.is_file() and asset.name != "service-worker.js":
            shutil.copy2(asset, output_dir / asset.name)
    shutil.copytree(WEB / "fonts", output_dir / "fonts")
    for image in credits.values():
        target = output_dir / "medias" / image["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(media_dir / image["file"], target)
    for episode in episodes:
        target = output_dir / episode["fiche"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(content_dir / "episodes" / f"{episode['numero']:02}.md", target)
    shutil.copytree(content_dir / "sources", output_dir / "sources", dirs_exist_ok=True)
    credit_text = "# Sources et licences\n\nTextes adaptés de Wikipédia, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).\n"
    credit_text += "Les fiches sont modifiées (conversion et questions), et les exports intégraux restent disponibles.\n\n"
    credit_text += "".join(f"- [{episode['fr']}]({episode['source']}) — [fiche locale]({episode['fiche']})\n" for episode in episodes)
    credit_text += "\n## Photos\n\n" + "".join(
        f"- [{name}]({image['source']}) — {image['author']} — {image['license']}"
        + (f" ([licence]({image['license_url']}))" if image.get("license_url") else "") + "\n"
        for name, image in credits.items()
    )
    write_text(output_dir / "credits.md", credit_text)
    write_text(output_dir / ".nojekyll", "")
    assets = sorted(path.relative_to(output_dir).as_posix() for path in output_dir.rglob("*")
                    if path.is_file() and path.name not in {"service-worker.js", ".nojekyll"})
    digest = hashlib.sha256()
    for name in assets:
        digest.update(name.encode())
        digest.update((output_dir / name).read_bytes())
    template = (WEB / "service-worker.js").read_text("utf-8")
    write_text(output_dir / "service-worker.js",
               template.replace("__VERSION__", digest.hexdigest()[:16])
               .replace("__ASSETS__", json.dumps(["./", *("./" + name for name in assets)], ensure_ascii=False)))
    print(f"Site prêt : {len(episodes)} épisodes, {len(questions)} questions, {len(credits)} images.")
