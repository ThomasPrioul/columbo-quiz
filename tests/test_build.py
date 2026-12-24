import json
import shutil
import tempfile
import unittest
from pathlib import Path

from columbo.build import build, normal, reuse_episode_distractors, validate_questions
from columbo.corpus import CONTENT, ROOT, load_episodes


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
            investigation_questions = [
                question for question in data["questions"]
                if question["niveau"] == "Enquête" and question["categorie"] != "Vrai / faux"
                and isinstance(question["reponse"], str)
            ]
            for question in investigation_questions:
                sourced_answers = {
                    normal(source["reponse"])
                    for source in investigation_questions
                    if source["episode"] != question["episode"]
                    and source["categorie"] == question["categorie"]
                    and normal(source["reponse"]) != normal(question["reponse"])
                    and len(source["reponse"]) <= 180
                    and not source["reponse"].isdecimal()
                }
                if sourced_answers:
                    self.assertTrue(
                        any(normal(choice) in sourced_answers for choice in question["choix"]),
                        question["id"],
                    )
            self.assertEqual(questions["acteur-episodes-cassidy"]["reponse"], ["Édition tragique", "Tout n’est qu’illusion"])
            self.assertEqual([item["titre"] for item in questions["acteur-episodes-cassidy"]["preuves"]],
                             ["Édition tragique", "Tout n’est qu’illusion"])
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

    def test_investigation_distractors_reuse_answers_from_other_episodes(self):
        questions = [
            {
                "episode": 3, "niveau": "Enquête", "categorie": "Motifs",
                "reponse": "Le premier mobile.", "choix": [
                    "Le premier mobile.", "Choix inventé A", "Choix inventé B", "Choix inventé C",
                ],
            },
            {
                "episode": 4, "niveau": "Enquête", "categorie": "Motifs",
                "reponse": "Le second mobile.", "choix": [
                    "Le second mobile.", "Choix inventé D", "Choix inventé E", "Choix inventé F",
                ],
            },
            {
                "episode": 5, "niveau": "Enquête", "categorie": "Vrai / faux",
                "reponse": "Vrai", "choix": ["Vrai", "Faux"],
            },
        ]

        reuse_episode_distractors(questions)

        self.assertIn("Le second mobile.", questions[0]["choix"])
        self.assertIn("Le premier mobile.", questions[1]["choix"])
        self.assertEqual(questions[2]["choix"], ["Vrai", "Faux"])


if __name__ == "__main__":
    unittest.main()
