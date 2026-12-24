import unittest

from quizator.labels import check_labels, load_labels, merge_labels, render_template


class LabelTests(unittest.TestCase):
    def test_application_labels_override_engine_labels_without_new_keys(self):
        base = load_labels("fr")
        merged = merge_labels(base, {"feedback": {"correct": ["[Bien vu|Exact], lieutenant."]}})
        self.assertEqual(merged["feedback"]["correct"], ["[Bien vu|Exact], lieutenant."])
        self.assertEqual(merged["feedback"]["incorrect"], base["feedback"]["incorrect"])
        with self.assertRaisesRegex(ValueError, "inconnu : feedback.bravo"):
            merge_labels(base, {"feedback": {"bravo": "Bravo"}})
        with self.assertRaisesRegex(ValueError, "incompatible : feedback.correct"):
            merge_labels(base, {"feedback": {"correct": "Bravo"}})

    def test_phrase_lists_must_have_balanced_alternatives(self):
        check_labels({"correct": ["[Bravo[ !|.]|Exact]"]})
        for phrases in ([], ["[Bravo|Exact"], ["Bravo]"], [""]):
            with self.subTest(phrases=phrases), self.assertRaises(ValueError):
                check_labels({"correct": phrases})

    def test_template_escapes_values_and_requires_raw_markers(self):
        page = render_template("<h1>{{ app.title }}</h1><!-- quizator:extra -->",
                               {"app": {"title": "A & <B>"}}, {"extra": "<b>brut</b>"})
        self.assertEqual(page, "<h1>A &amp; &lt;B&gt;</h1><b>brut</b>")
        with self.assertRaises(KeyError):
            render_template("{{ app.absent }}", {"app": {}})
        with self.assertRaisesRegex(ValueError, "Marqueur absent"):
            render_template("", {}, {"extra": ""})


if __name__ == "__main__":
    unittest.main()