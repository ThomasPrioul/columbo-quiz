import json
import shutil
import tempfile
import unittest
from pathlib import Path

from columbo.build import build, validate_questions
from columbo.corpus import CONTENT, ROOT, json_blocks, load_episodes


class BuildTests(unittest.TestCase):
    def test_static_build_contains_markdown_database_credits_and_offline_assets(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            content = workspace / "contenu"
            shutil.copytree(CONTENT, content)
            output = workspace / "dist"
            (output / "obsolete.txt").parent.mkdir(parents=True)
            (output / "obsolete.txt").write_text("stale", encoding="utf-8")

            build(content, ROOT / "medias", output)

            data = json.loads((output / "data.json").read_text("utf-8"))
            self.assertEqual(len(data["episodes"]), 69)
            self.assertEqual(len(data["questions"]), 297)
            self.assertEqual(len({question["id"] for question in data["questions"]}), 297)
            self.assertEqual(len([question for question in data["questions"] if question["niveau"] == "Enquête"]), 92)
            questions = {question["id"]: question for question in data["questions"]}
            authored_questions = {}
            for path in (content / "questions").glob("*.md"):
                for block in json_blocks(path.read_text("utf-8")):
                    items = block if isinstance(block, list) else [block]
                    authored_questions.update((item["id"], item) for item in items)
            for question_id, authored in authored_questions.items():
                self.assertEqual(questions[question_id]["choix"], authored["choix"], question_id)
            self.assertEqual(questions["acteur-episodes-cassidy"]["reponse"], ["Édition tragique", "Tout n’est qu’illusion"])
            self.assertEqual([item["titre"] for item in questions["acteur-episodes-cassidy"]["preuves"]],
                             ["Édition tragique", "Tout n’est qu’illusion"])
            shatner_count = questions["acteur-nombre-shatner"]
            self.assertEqual(shatner_count["reponse"], "2")
            self.assertTrue(all(choice.isdecimal() for choice in shatner_count["choix"]))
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
            build(content, ROOT / "medias", output)
            data = json.loads((output / "data.json").read_text("utf-8"))

        episodes = {episode["numero"]: episode for episode in data["episodes"]}
        self.assertEqual(episodes[12]["repere"], "S02E03")
        self.assertEqual(episodes[38]["repere"], "S06E01")
        self.assertEqual(episodes[1]["repere"], "Téléfilm de 1968")
        self.assertEqual(episodes[2]["repere"], "Pilote de 1971")
        questions = {question["id"]: question for question in data["questions"]}
        self.assertEqual(questions["saison-12"]["reponse"], "S02E03")
        self.assertNotIn("saison-1", questions)
        self.assertNotIn("saison-2", questions)
        self.assertFalse(any(question_id.startswith("numero-") for question_id in questions))
        for question in questions.values():
            self.assertNotIn("ordre de diffusion", json.dumps(question, ensure_ascii=False).lower())
            if question["categorie"] == "Repères":
                self.assertEqual(question["reponse"], episodes[question["episode"]]["repere"])
                self.assertEqual(len(set(question["choix"])), 4)
                for choice in question["choix"]:
                    self.assertRegex(choice, r"^S\d{2}E\d{2}$")

    def test_multiple_answers_and_additional_evidence_are_validated(self):
        episodes = load_episodes()
        question = {
            "id": "test-acteur", "episode": 3, "categorie": "Acteurs",
            "question": "Quels épisodes ?", "reponse": ["A", "B"],
            "choix": ["A", "B", "C", "D"], "explication": "Explication",
            "preuve": "Jack Cassidy (Ken Franklin)",
            "preuves": [{"episode": 22, "texte": "Jack Cassidy (Riley Greenleaf)"}],
        }
        validate_questions([question], episodes)
        for answer in ([], ["A"], ["A", "A"], ["A", "absent"], ["A", 3]):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                validate_questions([question | {"reponse": answer}], episodes)
        for evidence in ([{"episode": 22, "texte": "texte absent"}], [{"episode": 999, "texte": "Jack Cassidy"}], "invalide"):
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                validate_questions([question | {"preuves": evidence}], episodes)

if __name__ == "__main__":
    unittest.main()
