import json
import tempfile
import unittest
from pathlib import Path

from quizator import build_site

QUESTION = {"id": "q-1", "category": "Thème", "question": "Vrai ?", "choices": ["Oui", "Non"],
            "answer": "Oui", "explanation": "Parce que.", "sources": [{"title": "Source", "excerpt": "Extrait"}]}


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        self.theme, self.output, self.media = root / "theme", root / "dist", root / "medias"
        (self.theme / "css").mkdir(parents=True)
        self.media.mkdir()
        (self.theme / "icon.png").write_bytes(b"png")
        (self.theme / "css" / "theme.css").write_text(":root { --color-accent: red; }", "utf-8")
        (self.theme / "app.json").write_text(json.dumps({
            "id": "demo", "lang": "fr", "icon": {"src": "icon.png", "sizes": "64x64", "type": "image/png"},
            "theme_color": {"light": "#ffffff", "dark": "#000000"}, "stylesheets": ["css/theme.css"],
            "binary_choices": ["Oui", "Non"],
        }), "utf-8")
        (self.theme / "labels.json").write_text(json.dumps({"app": {"title": "Démo <quiz>", "short_name": "Démo"}}), "utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    def test_builds_a_themed_offline_site_from_generic_questions(self):
        build_site(self.theme, self.output, [QUESTION], {}, self.media, {"notes/a.md": "# A"}, {"extra": 1})

        data = json.loads((self.output / "data.json").read_text("utf-8"))
        self.assertEqual((data["schema"], data["questions"], data["extra"]), (2, [QUESTION], 1))
        page = (self.output / "index.html").read_text("utf-8")
        self.assertIn("<title>Démo &lt;quiz&gt;</title>", page)
        self.assertIn('<link rel="stylesheet" href="./css/theme.css">', page)
        self.assertNotIn("{{", page)
        config = page.split('<script id="quizator-config" type="application/json">')[1].split("</script>")[0]
        self.assertNotIn("<", config)
        self.assertEqual(json.loads(config)["labels"]["app"]["title"], "Démo <quiz>")
        manifest = json.loads((self.output / "manifest.webmanifest").read_text("utf-8"))
        self.assertEqual((manifest["name"], manifest["icons"][0]["src"]), ("Démo <quiz>", "./icon.png"))
        self.assertTrue((self.output / "css" / "quiz.css").is_file())
        self.assertFalse((self.output / "app.json").exists())
        self.assertFalse((self.output / "labels").exists())
        worker = (self.output / "service-worker.js").read_text("utf-8")
        self.assertIn("demo-", worker)
        self.assertIn("./notes/a.md", worker)
        self.assertNotIn("__", worker)

    def test_rejects_questions_breaking_the_theme_contract(self):
        cases = (
            QUESTION | {"choices": ["Vrai", "Faux"], "answer": "Vrai"},
            QUESTION | {"image": "absente"},
            QUESTION | {"sources": [{"title": "Source"}]},
        )
        for question in cases:
            with self.subTest(question=question), self.assertRaises(ValueError):
                build_site(self.theme, self.output, [question], {}, self.media)


if __name__ == "__main__":
    unittest.main()