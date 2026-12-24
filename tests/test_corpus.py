import tempfile
import unittest
from pathlib import Path

import wikitextparser as wtp

from columbo.corpus import catalogue, extract, readable
from columbo.paths import SOURCES


class CorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.episodes = catalogue(
            (SOURCES / "Liste_des_épisodes_de_Columbo.wikitext").read_text("utf-8")
        )

    def test_catalogue_includes_broadcast_episodes_not_unfilmed_proposal(self):
        self.assertEqual(len(self.episodes), 69)
        self.assertEqual((min(self.episodes), max(self.episodes)), (1, 69))
        self.assertEqual(self.episodes[38]["saison"], 6)
        self.assertNotIn(70, self.episodes)

    def test_wikitext_templates_become_readable_without_dropping_dates(self):
        value = "Diffusé le {{date|10|octobre|1976|à la télévision}}."
        self.assertEqual(readable(value), "Diffusé le 10 octobre 1976 à la télévision.")

    def test_episode_templates_are_parsed_from_supplied_sixth_season(self):
        path = SOURCES / "episodes" / "Saison_6_de_Columbo.wikitext"
        templates = [
            item
            for item in wtp.parse(path.read_text("utf-8")).templates
            if item.name.strip().casefold() == "saison de série télévisée/épisode"
        ]
        self.assertEqual(len(templates), 3)
        self.assertEqual(
            [int({arg.name.strip(): arg.value.strip() for arg in item.arguments}["numéro"].split()[0])
             for item in templates],
            [38, 39, 40],
        )

    def test_extract_keeps_source_text_and_does_not_overwrite_editorial_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            extract(SOURCES, output)
            raw = (SOURCES / "episodes" / "Saison_6_de_Columbo.wikitext").read_text("utf-8")
            archive = (output / "sources" / "Saison_6_de_Columbo.md").read_text("utf-8")
            self.assertIn(raw, archive)
            fiche = output / "episodes" / "38.md"
            fiche.write_text(fiche.read_text("utf-8") + "\nAjout éditorial conservé.\n", "utf-8")
            extract(SOURCES, output)
            self.assertIn("Ajout éditorial conservé.", fiche.read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
