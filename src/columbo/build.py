from pathlib import Path
from random import Random

from quizator import build_site, json_blocks, load_app_config, load_credits, normal, write_text
from quizator import validate_questions as validate_quiz_questions

from .corpus import load_episodes
from .paths import CONTENT, DIST, MEDIA, THEME


def episode_reference(episode: dict) -> str:
    if episode["saison"] > 0 and episode["rang"] > 0:
        return f"S{episode['saison']:02}E{episode['rang']:02}"
    if episode["saison"] == 0 and episode["numero"] in (1, 2):
        return "Téléfilm de 1968" if episode["numero"] == 1 else "Pilote de 1971"
    raise ValueError(f"Position saison/épisode invalide : {episode['numero']}")


def validate_questions(questions: list[dict], episodes: list[dict]) -> None:
    validate_quiz_questions(questions, load_app_config(THEME).get("binary_choices"))
    by_number = {episode["numero"]: episode for episode in episodes}
    for question in questions:
        label = question["id"]
        episode = by_number.get(question.get("episode"))
        if episode is None:
            raise ValueError(f"{label} : épisode inconnu")
        if not isinstance(question.get("evidence"), str) or not question["evidence"].strip():
            raise ValueError(f"{label} : texte evidence manquant")
        if normal(question["evidence"]) not in normal(episode["texte"]):
            raise ValueError(f"{label} : extrait justificatif absent de la fiche Markdown")
        extra_evidence = question.get("extra_evidence", [])
        if not isinstance(extra_evidence, list):
            raise ValueError(f"{label} : extraits complémentaires invalides")
        for evidence in extra_evidence:
            if not isinstance(evidence, dict):
                raise ValueError(f"{label} : extrait complémentaire invalide")
            evidence_episode = by_number.get(evidence.get("episode"))
            text = evidence.get("text")
            if (evidence_episode is None or not isinstance(text, str) or not text.strip()
                    or normal(text) not in normal(evidence_episode["texte"])):
                raise ValueError(f"{label} : extrait complémentaire absent de la fiche Markdown")


def generated_questions(episodes: list[dict]) -> list[dict]:
    seed = Random(19710915)
    questions = []
    seasonal = [item for item in episodes if item["saison"] > 0]
    references = [episode_reference(item) for item in episodes]
    if len(set(references)) != len(references):
        raise ValueError("Positions saison/épisode dupliquées")
    for episode in episodes:
        number = episode["numero"]
        others = [item for item in episodes if item["numero"] != number]
        for key, prompt, proof in (
            ("vo", f"Quel est le titre original de « {episode['fr']} » ?", episode["vo"]),
            ("fr", f"Quel est le titre français de « {episode['vo']} » ?", episode["fr"]),
        ):
            value = str(episode[key])
            choices = [value, *(str(item[key]) for item in seed.sample(others, 3))]
            questions.append(dict(
                id=f"{key}-{number}", episode=number, category="Titres",
                question=prompt, answer=value, choices=choices,
                explanation=f"« {episode['fr']} » a pour titre original « {episode['vo']} » ({episode_reference(episode)}).",
                evidence=proof, level="Repérage",
            ))
        if episode["saison"] > 0:
            seasonal_others = [item for item in seasonal if item["numero"] != number]
            reference = episode_reference(episode)
            questions.append(dict(
                id=f"saison-{number}", episode=number, category="Repères",
                question=f"Quel est le numéro de saison et d'épisode de « {episode['fr']} » ?",
                answer=reference,
                choices=[reference, *(episode_reference(item) for item in seed.sample(seasonal_others, 3))],
                explanation=f"« {episode['fr']} » est {reference} selon la numérotation TV originale. Les coffrets DVD regroupent autrement les épisodes à partir de la saison 11.",
                evidence=f'"saison": {episode["saison"]}', level="Repérage",
            ))
    return questions


def authored_questions(content_dir: Path = CONTENT) -> list[dict]:
    questions = []
    for path in sorted((content_dir / "questions").glob("*.md")):
        for block in json_blocks(path.read_text("utf-8")):
            items = block if isinstance(block, list) else [block]
            questions.extend(item | {"level": "Enquête"} for item in items)
    return questions


def quiz_question(question: dict, by_number: dict[int, dict]) -> dict:
    """Convertit une question Columbo vers le format générique de quizator."""
    episode = by_number[question["episode"]]
    excerpts = [(episode, question["evidence"])]
    excerpts += [(by_number[item["episode"]], item["text"]) for item in question.get("extra_evidence", [])]
    result = {key: question[key] for key in ("id", "episode", "category", "level", "question", "choices", "answer", "explanation")}
    result["context"] = f"{episode_reference(episode)} · {episode['fr']}"
    answers = question["answer"] if isinstance(question["answer"], list) else [question["answer"]]
    if all(normal(episode["fr"]) != normal(answer) for answer in answers):
        result["context_before_answer"] = episode["fr"]
    if question.get("image"):
        result["image"] = question["image"]
    result["sources"] = [
        {"title": source["fr"], "excerpt": excerpt, "url": source["source"], "document": source["fiche"]}
        for source, excerpt in excerpts
    ]
    return result


def questions_from_markdown(episodes: list[dict], content_dir: Path = CONTENT) -> list[dict]:
    questions = generated_questions(episodes) + authored_questions(content_dir)
    validate_questions(questions, episodes)
    by_number = {episode["numero"]: episode for episode in episodes}
    return [quiz_question(question, by_number) for question in questions]


def photo_coverage(episodes: list[dict], linked: dict[int, set]) -> str:
    missing = [episode for episode in episodes if not linked[episode["numero"]]]
    coverage = "# Photos de plateau à compléter\n\n"
    coverage += "Photos rattachées après vérification : " + ", ".join(
        episode_reference(episode) for episode in episodes if episode["numero"] in (17, 22, 25, 29)
    ) + ". Portraits génériques non substitués aux scènes.\n\n"
    coverage += "Les fichiers manquants ne bloquent pas le quiz. Pour ajouter une capture autorisée, suivez la procédure du [README](../README.md), section « Ajouter une capture autorisée ».\n\n"
    coverage += "Détenir un épisode ne donne pas automatiquement le droit de publier ses captures.\n\n"
    coverage += "".join(f"- [ ] {episode_reference(episode)} — {episode['fr']}\n" for episode in missing)
    return coverage


def credits_markdown(episodes: list[dict], credits: dict) -> str:
    text = "# Sources et licences\n\nTextes adaptés de Wikipédia, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).\n"
    text += "Les fiches sont modifiées (conversion et questions), et les exports intégraux restent disponibles.\n\n"
    text += "".join(f"- [{episode['fr']}]({episode['source']}) — [fiche locale]({episode['fiche']})\n" for episode in episodes)
    text += "\n## Photos\n\n" + "".join(
        f"- [{name}]({image['source']}) — {image['author']} — {image['license']}"
        + (f" ([licence]({image['license_url']}))" if image.get("license_url") else "") + "\n"
        for name, image in credits.items()
    )
    return text


def build(content_dir: Path = CONTENT, media_dir: Path = MEDIA, output_dir: Path = DIST) -> None:
    episodes = load_episodes(content_dir)
    questions = questions_from_markdown(episodes, content_dir)
    credits = load_credits(media_dir)
    linked = {episode["numero"]: set(episode.get("images", [])) for episode in episodes}
    for question in questions:
        if question.get("image"):
            linked[question["episode"]].add(question["image"])
    write_text(content_dir / "photos-a-fournir.md", photo_coverage(episodes, linked))
    for episode in episodes:
        episode["images"] = sorted(linked[episode["numero"]])
        episode["repere"] = episode_reference(episode)
        del episode["texte"]
    files: dict[str, Path | str] = {
        episode["fiche"]: content_dir / "episodes" / f"{episode['numero']:02}.md" for episode in episodes
    }
    files["sources"] = content_dir / "sources"
    files["credits.md"] = credits_markdown(episodes, credits)
    build_site(THEME, output_dir, questions, credits, media_dir, files, extra={"episodes": episodes})
    print(f"Site prêt : {len(episodes)} épisodes, {len(questions)} questions, {len(credits)} images.")
