"""Regression checks for grounded beat selection and verified-only logo placement."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from .cut_worker import dump
from .visual_prep import select, validate, verify_logos


def timed(text):
    return [{"text": word, "start": i * 0.4, "end": i * 0.4 + 0.3}
            for i, word in enumerate(text.split())]


class VisualPrepTests(unittest.TestCase):
    def test_select_grounds_words_and_uses_local_nested_occurrences(self):
        words = timed("First then stop. Check the source then compare the frame.")
        sentences = [list(range(3)), list(range(3, len(words)))]
        provider = Mock()
        provider.decide.return_value = {"beats": [{"kind": "notes", "spans": [[3, 5], [6, 9]]}]}
        beat, = select(provider, words, sentences, {"cards": {"per_min": 4}}, 10)
        self.assertEqual(beat["word"], "Check")
        self.assertEqual(beat["props"]["lines"], [
            {"text": "Check the source", "word": "Check", "nth": 1},
            {"text": "then compare the frame.", "word": "then", "nth": 1},
        ])
        offered, limit, timeout = provider.decide.call_args.args
        self.assertEqual((limit, timeout), (1, 10))
        self.assertEqual(set(offered[0]), {"start", "words", "brands"})

    def test_closed_routes_fail_on_unspoken_claims_or_untrusted_sources(self):
        words = timed("In Figma check the design. Now compare GitHub.")
        sentences = [list(range(5)), list(range(5, len(words)))]
        for beat in ({"kind": "logos", "words": [1], "url": "https://example.com/"},
                     {"kind": "logos", "words": [1, 7]}, {"kind": "logos", "words": [2]},
                     {"kind": "progress", "span": [0, 3]}, {"kind": "notes", "spans": [[0, 1], [5, 6]]}):
            with self.subTest(beat=beat), self.assertRaises(ValueError):
                validate({"beats": [beat]}, words, sentences, 1)

    def test_partial_logo_cluster_reanchors_to_verified_brand(self):
        words = timed("Figma first. Compare GitHub and Figma.")
        sentences = [list(range(2)), list(range(2, len(words)))]
        beats = validate({"beats": [{"kind": "logos", "words": [3, 5]}]}, words, sentences, 1)
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)

            def command(*_, **__):
                pack = json.loads((directory / "logos.json").read_text())
                self.assertEqual(pack["together"], [["GitHub", "Figma"]])
                for logo in pack["logos"]:
                    logo["check"] = {"ok": logo["brand"] == "figma"}
                dump(directory / "logos.json", pack)
                (directory / "images").mkdir()
                for brand in ("figma", "github"):
                    (directory / "images" / f"logo-{brand}.svg").touch()

            self.assertEqual(verify_logos(beats, words, directory, command, dump),
                             [{"kind": "logo", "brand": "figma", "word": "Figma.", "nth": 2}])
