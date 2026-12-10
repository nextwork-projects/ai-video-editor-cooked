import copy
import io
import json
import sys
from importlib import import_module
from types import ModuleType, SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from hosted.edits import guidance_dict
from hosted.edit_worker import style_from_snapshot
from hosted.api.app import _style_transcriber
from hosted.style_analysis import (TEARDOWN, CaptionGuidance, PacingGuidance, TeardownAnalysis,
                                   deepgram_egress_consented, deepgram_key, deepgram_transcriber,
                                   default_transcriber)
from hosted.style_drafts import DraftGuidance


def _import_tools():
    tools = {}
    for name in ("fetch", "look", "visual", "graphics", "sound", "format_check", "report", "gemini"):
        try:
            tools[name] = import_module(f"{TEARDOWN}.{name}")
        except Exception:
            pass
    return tools


def _visual_row(stem):
    return {
        "id": stem, "width": 720, "height": 1280, "duration_s": 30,
        "cuts": [2, 5, 9], "cut_kinds": ["hard", "hard", "whip"],
        "median_shot_s": 3.0, "cuts_per_10s": 1.0,
        "zooms": [{"kind": "punch", "t": 2.0, "scale": 1.3, "duration_s": 0.4,
                   "on_cut": True, "ease": "none"}],
        "camera": {"pan_per_min": 0.0, "shake_pct": 0},
    }


def _look_row(stem):
    return {
        "id": stem,
        "captions": {
            "present": True, "y_pct": 70, "x_pct": 50, "size_pct": 5.0,
            "words_per_caption": 3, "lines": 1, "case": "upper", "stack_pct": 0,
            "color": "#FFFFFF", "stroke": False, "stroke_color": None,
            "box": False, "box_color": None, "highlight_color": None,
            "entrance": "pop", "ease_s": 0.12, "shadow": False,
        },
        "face": {"present_pct": 80, "x_pct": 50, "y_pct": 30, "height_pct": 25, "framing": "close"},
        "graphics": {"share_pct": 10, "per_min": 2.0, "hold_s": 1.5, "ease_in_s": 0.2,
                     "palette": [{"hex": "#FF0000", "pct": 100}]},
        "grade": {"luma": 120.0, "sat": 0.4},
        "letterbox": None,
        "samples": [],
    }


def _graphics_row(stem):
    entrance = {"kind": "fade", "ease": "out", "duration_s": 0.2, "overshoot": 0, "fade": True}
    return {
        "id": stem, "duration_s": 30, "width": 720, "height": 1280,
        "graphics": [{
            "kind": "text card", "hold_s": 2.0, "t_in": 3.0, "box": [0.1, 0.1, 0.5, 0.2],
            "area_pct": 10.0, "entrance": dict(entrance), "exit": dict(entrance),
            "secondary": "none", "blur_behind": False,
        }],
    }


def _sound_row():
    return {
        "duration_s": 30.0,
        "sfx": [{"kind": "whoosh", "on_cut": True, "on_graphic": False, "in_voice": False}],
        "sfx_per_min": 2.0,
        "music": {"present": False, "level_db": None},
    }


def _fake_transcriber(path):
    words = []
    for i in range(30):
        start = round(i * 0.8, 3)
        words.append({"text": f"word{i}", "start": start, "end": round(start + 0.4, 3), "type": "word"})
        if i < 29:
            words.append({"text": " ", "start": round(start + 0.4, 3),
                          "end": round(start + 0.8, 3), "type": "spacing"})
    return words


class StyleParityTests(TestCase):
    def test_quick_mode_measurements_round_trip_into_guidance_and_style(self):
        # The teardown modules import numpy/PIL at module level; stub those sys.modules entries
        # for the whole import+analyze span (patch.dict would otherwise evict the imported
        # teardown modules from sys.modules before the analyzer could import them back).
        numpy = ModuleType("numpy")
        numpy.array, numpy.float32 = Mock(), object()
        pillow = ModuleType("PIL")
        pillow.Image = pillow.ImageDraw = pillow.ImageFont = object()
        sources = tuple((lambda: io.BytesIO(b"fake")) for _ in range(3))
        adapter = TeardownAnalysis(validate_media=Mock(return_value=None), max_bytes=10 ** 6,
                                   transcriber=_fake_transcriber)
        with patch.dict(sys.modules, {"numpy": numpy, "PIL": pillow}):
            tools = _import_tools()
            for name in ("look", "visual", "graphics", "sound", "format_check", "report"):
                self.assertIn(name, tools, f"teardown module {name} failed to import")
            look, visual = tools["look"], tools["visual"]
            graphics, sound = tools["graphics"], tools["sound"]
            with patch.object(look, "ocr_engine", return_value=("vision", Mock())), \
                    patch.object(look, "face_detector", return_value=lambda frame: None), \
                    patch.object(look, "measure_video",
                                 side_effect=lambda path, words, ocr=None, faces=None, engine="vision":
                                 _look_row(path.stem)), \
                    patch.object(visual, "measure_video",
                                 side_effect=lambda path, sheet_dir=None, **kwargs:
                                 _visual_row(path.stem)), \
                    patch.object(graphics, "measure_video",
                                 side_effect=lambda path, look_row=None, visual_row=None, band=None,
                                 crop_dir=None: _graphics_row(path.stem)), \
                    patch.object(sound, "load_audio", return_value=object()), \
                    patch.object(sound, "measure_audio",
                                 side_effect=lambda audio, spans, cuts=(), graphics=(): _sound_row()):
                # Only captions requested: measurement must still be the full quick-mode pipeline.
                report = adapter.analyze(sources, ("captions",), "study everything")

        self.assertEqual(report.measured_indices, (0, 1, 2))
        self.assertEqual(report.caption_indices, (0, 1, 2))
        self.assertEqual(report.pacing_indices, (0, 1, 2))
        self.assertEqual(report.unavailable_indices, ())
        self.assertIsNotNone(report.style)
        style = report.style
        self.assertEqual(style["aspect"], "9:16")
        self.assertEqual(style["videos"], 3)
        self.assertIs(type(style["pace"]["wpm"]), int)
        self.assertGreater(style["pace"]["wpm"], 0)
        self.assertEqual(style["pace"]["cuts_per_10s"], 1.0)
        self.assertEqual(style["zoom"]["kind"], "punch")
        self.assertEqual(style["camera"], {"pan_per_min": 0.0, "shake_pct": 0, "push_per_min": 0.0})
        self.assertEqual(style["captions"]["color"], "#FFFFFF")
        self.assertEqual(style["face"]["framing"], "close")
        self.assertEqual(style["graphics"]["kinds"]["text card"], 100)
        self.assertEqual(style["sound"]["sfx_per_min"], 2.0)
        self.assertEqual(style["motion"]["cuts_per_min"], 6.0)
        self.assertEqual(style["transitions"], ["push"])
        self.assertEqual(style["hook"]["title_on_screen_pct"], 0)
        self.assertIsInstance(style["format"], str)
        self.assertNotIn("word0", json.dumps(style))

        self.assertEqual(report.captions, CaptionGuidance(True, 70, 5.0, 3, 1, "upper"))
        self.assertEqual(report.pacing, PacingGuidance(style["motion"]["cuts_per_min"]))

        draft_guidance = guidance_dict(DraftGuidance(report.captions, report.pacing,
                                                     style=copy.deepcopy(style)))
        self.assertEqual(guidance_dict(draft_guidance), draft_guidance)
        self.assertNotIn("style", draft_guidance)
        self.assertEqual(draft_guidance["captions"]["color"], "#FFFFFF")
        self.assertEqual(draft_guidance["pacing"], {"cuts_per_min": 6.0})
        self.assertEqual(draft_guidance["zoom"]["kind"], "punch")
        self.assertEqual(draft_guidance["graphics"]["kinds"]["text card"], 100)

        flat_guidance = guidance_dict(copy.deepcopy(style))
        self.assertEqual(guidance_dict(flat_guidance), flat_guidance)
        self.assertEqual(flat_guidance["captions"]["color"], "#FFFFFF")

        snapshot = SimpleNamespace(guidance=draft_guidance, instructions=None)
        built = style_from_snapshot(snapshot)
        self.assertEqual(built["zoom"]["kind"], "punch")
        self.assertEqual(built["graphics"]["kinds"]["text card"], 100)
        self.assertEqual(built["camera"], style["camera"])
        self.assertEqual(built["motion"]["cuts_per_min"], 6.0)
        self.assertEqual(built["cards"]["per_min"], 6.0)
        self.assertEqual(built["face"]["framing"], "close")
        self.assertEqual(built["sound"]["sfx_per_min"], 2.0)
        self.assertEqual(built["captions"]["color"], "#FFFFFF")
        self.assertEqual(built["transitions"], ["push"])


class DefaultTranscriberTests(TestCase):
    def test_no_provisioned_model_means_no_words_and_no_download(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as home:
            with patch.dict("os.environ", {"AI_EDITOR_HOME": home, "KEMBAR_CUT_WHISPER_DIR": ""},
                            clear=False):
                transcribe = default_transcriber()
                self.assertEqual(transcribe(Path("clip.mp4")), [])
                self.assertEqual(transcribe(Path("clip.mp4")), [])


class DeepgramTranscriberTests(TestCase):
    def test_maps_words_to_upstream_shape_with_spacing(self):
        payload = {"results": {"channels": [{"alternatives": [{
            "transcript": "hello brave world",
            "words": [
                {"word": "hello", "start": 0.0, "end": 0.4, "confidence": 0.99},
                {"word": "brave", "start": 0.9, "end": 1.3, "confidence": 0.98},
                {"word": "backwards", "start": 2.0, "end": 1.0, "confidence": 0.5},
                {"word": "world", "start": 1.3, "end": 1.8, "confidence": 0.97},
            ]}]}]}}
        seen = {}

        def fake_run(cmd, **kwargs):
            from pathlib import Path as _P
            _P(cmd[-1]).write_bytes(b"RIFFfake-wav")
            seen["ffmpeg"] = cmd
            return Mock(returncode=0)

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return json.dumps(payload).encode("utf-8")

        def fake_urlopen(request, timeout=None):
            seen["url"] = request.full_url
            seen["auth"] = request.headers.get("Authorization")
            seen["body"] = request.data
            return FakeResponse()

        from pathlib import Path
        transcribe = deepgram_transcriber("test-key")
        with patch("hosted.style_analysis.subprocess.run", side_effect=fake_run), \
                patch("hosted.style_analysis.urllib.request.urlopen", side_effect=fake_urlopen):
            words = transcribe(Path("clip.mp4"))

        self.assertIn("api.deepgram.com/v1/listen", seen["url"])
        self.assertIn("model=nova-3", seen["url"])
        self.assertIn("detect_language=true", seen["url"])
        self.assertEqual(seen["auth"], "Token test-key")
        self.assertEqual(seen["body"], b"RIFFfake-wav")
        self.assertEqual([w["text"] for w in words if w["type"] == "word"],
                         ["hello", "brave", "world"])
        self.assertIn({"text": " ", "start": 0.4, "end": 0.9, "type": "spacing"}, words)

    def test_requires_a_key(self):
        with self.assertRaises(ValueError):
            deepgram_transcriber("")
        with self.assertRaises(ValueError):
            deepgram_transcriber(None)

    def test_key_resolution_env_then_none(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home, \
                patch.dict("os.environ", {"HOME": home, "DEEPGRAM_API_KEY": "",
                                          "KEMBAR_STYLE_DEEPGRAM_API_KEY": ""}, clear=False):
            self.assertIsNone(deepgram_key())
        with patch.dict("os.environ", {"DEEPGRAM_API_KEY": "env-key",
                                       "KEMBAR_STYLE_DEEPGRAM_API_KEY": "style-key"}, clear=False):
            self.assertEqual(deepgram_key(), "style-key")

    def test_egress_consent_from_env_file_and_selection(self):
        import tempfile
        from pathlib import Path
        empty = {"HOME": "", "DEEPGRAM_API_KEY": "", "KEMBAR_STYLE_DEEPGRAM_API_KEY": "",
                 "KEMBAR_STYLE_ALLOW_TRANSCRIPT_EGRESS": ""}
        with tempfile.TemporaryDirectory() as home:
            env_file = Path(home) / ".ai-video-editor" / ".env"
            env_file.parent.mkdir(parents=True)
            with patch.dict("os.environ", {**empty, "HOME": home}, clear=False):
                self.assertFalse(deepgram_egress_consented())
                self.assertTrue(_style_transcriber().__qualname__.startswith("default_transcriber"))
                env_file.write_text("DEEPGRAM_API_KEY=file-key\n"
                                    "KEMBAR_STYLE_ALLOW_TRANSCRIPT_EGRESS=yes\n", encoding="utf-8")
                self.assertEqual(deepgram_key(), "file-key")
                self.assertTrue(deepgram_egress_consented())
                self.assertTrue(_style_transcriber().__qualname__.startswith("deepgram_transcriber"))
            with patch.dict("os.environ", {**empty, "HOME": home,
                                           "KEMBAR_STYLE_ALLOW_TRANSCRIPT_EGRESS": "yes"}, clear=False):
                # Env consent alone is not enough without a key.
                self.assertTrue(deepgram_egress_consented())
