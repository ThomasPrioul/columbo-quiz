import json
import shutil
import tempfile
import unittest
from pathlib import Path

from columbo.build import build
from columbo.corpus import CONTENT, ROOT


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
            self.assertEqual(len(data["questions"]), 285)
            self.assertEqual(len({question["id"] for question in data["questions"]}), 285)
            self.assertEqual(len([question for question in data["questions"] if question["niveau"] == "Enquête"]), 80)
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


if __name__ == "__main__":
    unittest.main()
