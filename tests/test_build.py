import json
import shutil
import tempfile
import unittest
from pathlib import Path

from columbo.build import build, quiz_question, validate_questions
from quizator import json_blocks

from columbo.corpus import load_episodes
from columbo.paths import CONTENT, MEDIA


class BuildTests(unittest.TestCase):
    def test_static_build_contains_markdown_database_credits_and_offline_assets(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            content = workspace / "contenu"
            shutil.copytree(CONTENT, content)
            output = workspace / "dist"
            (output / "obsolete.txt").parent.mkdir(parents=True)
            (output / "obsolete.txt").write_text("stale", encoding="utf-8")

            build(content, MEDIA, output)

            data = json.loads((output / "data.json").read_text("utf-8"))
            self.assertEqual(len(data["episodes"]), 69)
            self.assertEqual(len({question["id"] for question in data["questions"]}), len(data["questions"]))
            questions = {question["id"]: question for question in data["questions"]}
            authored_questions = {}
            for path in (content / "questions").glob("*.md"):
                for block in json_blocks(path.read_text("utf-8")):
                    items = block if isinstance(block, list) else [block]
                    authored_questions.update((item["id"], item) for item in items)
            for question_id, authored in authored_questions.items():
                self.assertEqual(questions[question_id]["choices"], authored["choices"], question_id)
            self.assertEqual(questions["acteur-episodes-cassidy"]["answer"], ["Édition tragique", "Tout n’est qu’illusion"])
            self.assertEqual([source["title"] for source in questions["acteur-episodes-cassidy"]["sources"][1:]],
                             ["Édition tragique", "Tout n’est qu’illusion"])
            shatner_count = questions["acteur-nombre-shatner"]
            self.assertEqual(shatner_count["answer"], "2")
            self.assertTrue(all(choice.isdecimal() for choice in shatner_count["choices"]))
            self.assertEqual(questions["saison-12"]["context"], "S02E03 · Le grain de sable")
            self.assertEqual(questions["saison-12"]["sources"][0]["document"], "fiches/12.md")
            page = (output / "index.html").read_text("utf-8")
            self.assertIn("<title>Encore une question… · Columbo</title>", page)
            self.assertIn('<img class="brand-logo" src="./Columbo-Logo.svg" alt="">', page)
            self.assertIn('href="./css/theme.css"', page)
            self.assertTrue((output / "Columbo-Logo.svg").is_file())
            self.assertFalse((output / "obsolete.txt").exists())
            self.assertTrue((output / "sources" / "Saison_6_de_Columbo.md").is_file())
            self.assertTrue((output / "fiches" / "38.md").is_file())
            self.assertTrue((output / "credits.md").is_file())
            for name in ("FolioBQ-BoldExtended.otf", "ArchivoBlack-Regular.ttf", "Besley-Variable.ttf",
                         "Arimo-Variable.ttf", "Arimo-Italic-Variable.ttf",
                         "OFL-Arimo.txt", "OFL-ArchivoBlack.txt", "OFL-Besley.txt"):
                self.assertTrue((output / "fonts" / name).is_file(), name)
            worker = (output / "service-worker.js").read_text("utf-8")
            self.assertNotIn("__VERSION__", worker)
            self.assertNotIn("__ASSETS__", worker)
            self.assertIn("fiches/38.md", worker)
            self.assertIn("Columbo-Logo.svg", worker)
            self.assertIn("medias/commons-", worker)
            self.assertIn("fonts/FolioBQ-BoldExtended.otf", worker)
            self.assertIn("fonts/ArchivoBlack-Regular.ttf", worker)
            self.assertIn("fonts/Besley-Variable.ttf", worker)
            self.assertIn("fonts/Arimo-Variable.ttf", worker)
            self.assertIn("fonts/Arimo-Italic-Variable.ttf", worker)

    def test_quiz_uses_season_episode_codes_instead_of_broadcast_numbers(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            content = workspace / "contenu"
            shutil.copytree(CONTENT, content)
            output = workspace / "dist"
            build(content, MEDIA, output)
            data = json.loads((output / "data.json").read_text("utf-8"))

        episodes = {episode["numero"]: episode for episode in data["episodes"]}
        self.assertEqual(episodes[12]["repere"], "S02E03")
        self.assertEqual(episodes[38]["repere"], "S06E01")
        self.assertEqual(episodes[1]["repere"], "Téléfilm de 1968")
        self.assertEqual(episodes[2]["repere"], "Pilote de 1971")
        questions = {question["id"]: question for question in data["questions"]}
        self.assertEqual(questions["saison-12"]["answer"], "S02E03")
        self.assertNotIn("saison-1", questions)
        self.assertNotIn("saison-2", questions)
        self.assertFalse(any(question_id.startswith("numero-") for question_id in questions))
        for question in questions.values():
            self.assertNotIn("ordre de diffusion", json.dumps(question, ensure_ascii=False).lower())
            if question["category"] == "Repères":
                self.assertEqual(question["answer"], episodes[question["episode"]]["repere"])
                self.assertEqual(len(set(question["choices"])), 4)
                for choice in question["choices"]:
                    self.assertRegex(choice, r"^S\d{2}E\d{2}$")

    def test_multiple_answers_and_additional_evidence_are_validated(self):
        episodes = load_episodes()
        question = {
            "id": "test-acteur", "episode": 3, "category": "Acteurs",
            "question": "Quels épisodes ?", "answer": ["A", "B"],
            "choices": ["A", "B", "C", "D"], "explanation": "Explication",
            "evidence": "Jack Cassidy (Ken Franklin)",
            "extra_evidence": [{"episode": 22, "text": "Jack Cassidy (Riley Greenleaf)"}],
        }
        validate_questions([question], episodes)
        for answer in ([], ["A"], ["A", "A"], ["A", "absent"], ["A", 3]):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                validate_questions([question | {"answer": answer}], episodes)
        for evidence in ([{"episode": 22, "text": "texte absent"}], [{"episode": 999, "text": "Jack Cassidy"}], "invalide"):
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                validate_questions([question | {"extra_evidence": evidence}], episodes)

    def test_episode_context_is_hidden_when_it_reveals_an_answer(self):
        episode = next(item for item in load_episodes() if item["numero"] == 3)
        question = {
            "id": "test", "episode": 3, "category": "Titres", "level": "Repérage",
            "question": "Question ?", "choices": ["A", "B", "C", "D"],
            "answer": "Autre réponse", "explanation": "Explication", "evidence": "Extrait",
        }
        by_number = {3: episode}
        visible = quiz_question(question, by_number)
        self.assertEqual(visible["context_before_answer"], episode["fr"])
        self.assertEqual(visible["context"], f"S01E01 · {episode['fr']}")
        for answer in (episode["fr"].upper(), ["Autre réponse", episode["fr"]]):
            with self.subTest(answer=answer):
                hidden = quiz_question(question | {"answer": answer}, by_number)
                self.assertNotIn("context_before_answer", hidden)
                self.assertEqual(hidden["context"], visible["context"])

if __name__ == "__main__":
    unittest.main()
