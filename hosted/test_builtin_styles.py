"""Built-in styles mirror the presets shipped with the editor and land as ordinary saved styles."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_builtin_styles")

import json
import re
import unittest
from pathlib import Path

from . import builtin_styles
from .builtin_styles import PRESETS, get, load, public_view
from .edits import EditError, StyleCatalog, _Pin, guidance_dict

STYLE_ID = re.compile(r"^style_[0-9a-f]{32}$")
TOKEN = re.compile(r"^[0-9a-f]{32}$")


def preset(handle):
    return json.loads((PRESETS / handle / "style.json").read_text(encoding="utf-8"))


class BuiltinStyleTests(unittest.TestCase):
    def test_every_shipped_preset_is_a_builtin_with_the_same_words(self):
        handles = sorted(path.parent.name for path in PRESETS.glob("*/style.json"))
        builtins = load()
        self.assertEqual([b.handle for b in builtins], handles)
        self.assertEqual({b.name for b in builtins}, {"Card edit", "50/50", "Motion design"})
        for builtin in builtins:
            raw = preset(builtin.handle)
            self.assertTrue(raw.get("sample"), builtin.handle)
            self.assertEqual(builtin.name, raw["name"])
            self.assertEqual(builtin.aspect, raw.get("aspect", ""))
            self.assertEqual(builtin.format, raw.get("format", ""))
            self.assertEqual(builtin.about, raw.get("about", ""))
            self.assertTrue(builtin.about_id, builtin.handle)
            self.assertRegex(builtin.style_id, STYLE_ID)
            self.assertRegex(builtin.version, TOKEN)

    def test_identity_is_deterministic_across_loads(self):
        self.assertEqual([(b.style_id, b.version) for b in load()],
                         [(b.style_id, b.version) for b in load()])
        self.assertIsNone(get("no-such-style"))
        self.assertIsNone(get("../secret"))
        self.assertEqual(get("sample-card-edit").name, "Card edit")

    def test_guidance_is_clean_hosted_guidance(self):
        for builtin in load():
            self.assertEqual(guidance_dict(builtin.guidance), builtin.guidance, builtin.handle)
            captions = builtin.guidance["captions"]
            raw_captions = preset(builtin.handle)["captions"]
            if raw_captions.get("present") is False:
                self.assertEqual(captions, {"present": False}, builtin.handle)
            else:
                for field in ("present", "y_pct", "size_pct", "words_per_caption", "lines", "case"):
                    self.assertIn(field, captions, builtin.handle)
                self.assertTrue(captions["present"])
                self.assertIn(captions["case"], ("upper", "lower", "sentence"))
                self.assertGreaterEqual(captions["words_per_caption"], 1)
                self.assertGreaterEqual(captions["lines"], 1)

    def test_preset_caption_defaults_fill_only_what_the_preset_omits(self):
        cast = {b.handle: b.guidance["captions"] for b in load()}
        self.assertEqual(cast["sample-card-edit"]["y_pct"], 72)
        self.assertEqual(cast["sample-card-edit"]["lines"], 1)
        self.assertEqual(cast["sample-50-50"]["y_pct"], 66)  # the renderer's fallback position
        self.assertEqual(cast["sample-50-50"]["words_per_caption"], 1)

    def test_public_view_carries_no_guidance(self):
        view = public_view(get("sample-motion-design"), added=False)
        self.assertEqual(view["name"], "Motion design")
        self.assertEqual(view["aspect"], "16:9")
        self.assertFalse(view["added"])
        self.assertNotIn("guidance", view)

    def test_a_builtin_adds_resolves_and_stays_scoped_like_a_saved_style(self):
        builtin = get("sample-card-edit")
        catalog = StyleCatalog()
        snapshot = catalog.add("acct-a", "prog", builtin.style_id, builtin.version,
                               builtin.guidance, approved=True, name=builtin.name)
        self.assertEqual(snapshot.style_id, builtin.style_id)
        resolved = catalog.resolve(("acct-a", "prog", "project-1"),
                                   _Pin(builtin.style_id, builtin.version, None))
        self.assertEqual(resolved.guidance, guidance_dict(builtin.guidance))
        with self.assertRaises(EditError):
            catalog.resolve(("acct-b", "prog", "project-1"), _Pin(builtin.style_id, builtin.version, None))
        with self.assertRaises(EditError):
            catalog.resolve(("acct-a", "prog", "project-1"), _Pin(builtin.style_id, "0" * 32, None))

    def test_the_edit_worker_builds_a_style_from_each_builtin(self):
        from .edit_worker import style_from_snapshot

        for builtin in load():
            catalog = StyleCatalog()
            catalog.add("acct", "prog", builtin.style_id, builtin.version,
                        builtin.guidance, approved=True, name=builtin.name)
            snapshot = catalog.resolve(("acct", "prog", "project-1"),
                                       _Pin(builtin.style_id, builtin.version, None))
            style = style_from_snapshot(snapshot)
            self.assertEqual(style["aspect"], builtin.aspect, builtin.handle)
            self.assertEqual(style["captions"]["present"],
                             builtin.guidance["captions"]["present"], builtin.handle)

    def test_presets_dir_is_the_shipped_one(self):
        self.assertTrue((Path(PRESETS) / "sample-card-edit" / "style.json").is_file())
        self.assertTrue((Path(PRESETS) / "sample-50-50" / "style.json").is_file())
        self.assertTrue((Path(PRESETS) / "sample-motion-design" / "style.json").is_file())
