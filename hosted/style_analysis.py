"""Adapt local teardown measurements to a closed, private hosted draft schema."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from importlib import import_module
import json
from math import isfinite
import os
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from typing import BinaryIO, Callable, ContextManager
import urllib.error
import urllib.request

CAPTIONS = "captions"
PACING = "pacing"
TRAITS = (CAPTIONS, PACING)
TEARDOWN = "plugins.creator-teardown.skills.creator-teardown.scripts"
MediaSource = Callable[[], ContextManager[BinaryIO]]


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high and isfinite(value)


@dataclass(frozen=True)
class CaptionGuidance:
    present: bool
    y_pct: float | None = None
    size_pct: float | None = None
    words_per_caption: int | None = None
    lines: int | None = None
    case: str | None = None

    def __post_init__(self):
        if type(self.present) is not bool:
            raise ValueError("caption presence must be measured")
        fields = (self.y_pct, self.size_pct, self.words_per_caption, self.lines, self.case)
        if not self.present:
            if any(value is not None for value in fields):
                raise ValueError("absent captions carry no settings")
            return
        if (not _number(self.y_pct, 0, 100) or not _number(self.size_pct, 0, 100) or self.size_pct == 0
                or type(self.words_per_caption) is not int or self.words_per_caption < 1
                or type(self.lines) is not int or self.lines < 1
                or type(self.case) is not str or self.case not in ("upper", "lower", "sentence")):
            raise ValueError("invalid caption settings")


@dataclass(frozen=True)
class PacingGuidance:
    cuts_per_min: float

    def __post_init__(self):
        if not _number(self.cuts_per_min, 0, float("inf")):
            raise ValueError("invalid cuts per minute")


@dataclass(frozen=True)
class AnalysisReport:
    """Indices identify successful source measurements inside the worker, never in status."""
    captions: CaptionGuidance | None = None
    pacing: PacingGuidance | None = None
    caption_indices: tuple[int, ...] = ()
    pacing_indices: tuple[int, ...] = ()
    unavailable_indices: tuple[int, ...] = ()
    style: dict | None = None
    measured_indices: tuple[int, ...] = ()


def _caption_guidance(cap):
    if cap.get("present") is False:
        return CaptionGuidance(False)
    if cap.get("present") is not True:
        return None
    return CaptionGuidance(True, cap["y_pct"], cap["size_pct"], cap["words_per_caption"],
                           cap["lines"], cap["case"])


def caption_projection(style) -> CaptionGuidance | None:
    if not isinstance(style, dict):
        return None
    cap = style.get("captions")
    if not isinstance(cap, dict):
        return None
    try:
        return _caption_guidance(cap)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def pacing_projection(style) -> PacingGuidance | None:
    if not isinstance(style, dict):
        return None
    motion = style.get("motion")
    if isinstance(motion, dict):
        value = motion.get("cuts_per_min")
        if type(value) in (int, float) and isfinite(value):
            try:
                return PacingGuidance(value)
            except ValueError:
                pass
    pace = style.get("pace")
    if isinstance(pace, dict):
        value = pace.get("cuts_per_10s")
        if type(value) in (int, float) and isfinite(value):
            try:
                return PacingGuidance(value * 6)
            except ValueError:
                pass
    return None


def _caption_tools():
    look = import_module(f"{TEARDOWN}.look")
    engine, ocr = look.ocr_engine()
    if not callable(ocr):
        return None
    return look, engine, ocr


def _is_number(value):
    return type(value) in (int, float) and isfinite(value)


def _median(values, nd=None):
    vals = [value for value in values if _is_number(value)]
    if not vals:
        return None
    return round(median(vals), nd) if nd is not None else round(median(vals))


_DROP_KEYS = frozenset(("samples", "opening_line", "title_on_screen", "sheets", "heatmap", "handle"))


def _clean_style(value, depth=0):
    if depth > 12:
        return None
    if value is None or type(value) is bool:
        return value
    if type(value) is int:
        return value
    if type(value) is float:
        return value if isfinite(value) else None
    if type(value) is str:
        return value[:500]
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if type(key) is not str or key in _DROP_KEYS:
                continue
            out[key] = _clean_style(item, depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        return [_clean_style(item, depth + 1) for item in value[:1000]]
    item_fn = getattr(value, "item", None)
    if callable(item_fn):
        try:
            return _clean_style(item_fn(), depth + 1)
        except Exception:
            return None
    return None


def _normalize_words(raw):
    if raw is None:
        return []
    try:
        iterator = iter(raw)
    except TypeError:
        return []
    words = []
    for item in iterator:
        if not isinstance(item, dict):
            continue
        text, start, end = item.get("text"), item.get("start"), item.get("end")
        kind = item.get("type", "word")
        if type(text) is not str or type(start) not in (int, float) or type(end) not in (int, float):
            continue
        if kind not in ("word", "spacing"):
            continue
        start, end = float(start), float(end)
        if not (isfinite(start) and isfinite(end)):
            continue
        words.append({"text": text, "start": start, "end": end, "type": kind})
    return words


def whisper_transcriber(model_dir):
    """Lazy faster-whisper transcriber in the upstream word/spacing shape."""
    model = None

    def transcribe(path):
        nonlocal model
        if model is None:
            from faster_whisper import WhisperModel
            model = WhisperModel(str(model_dir), device="cpu", compute_type="int8")
        segments, _info = model.transcribe(str(path), language=None, word_timestamps=True,
                                           vad_filter=False)
        words = []
        for segment in segments:
            for word in segment.words or []:
                if words and word.start > words[-1]["end"]:
                    words.append({"text": " ", "start": words[-1]["end"],
                                  "end": round(word.start, 3), "type": "spacing"})
                words.append({"text": word.word.strip(), "start": round(word.start, 3),
                              "end": round(word.end, 3), "type": "word"})
        return words

    return transcribe


def default_transcriber():
    """Quick-mode transcription for the hosted shell, on by default.

    Uses the operator-provisioned Whisper model when one exists: ``KEMBAR_CUT_WHISPER_DIR``
    first, then the cooked setup's pinned copy under ``AI_EDITOR_HOME`` (or
    ``~/.ai-video-editor``). Nothing is downloaded: with no provisioned model the
    transcriber returns no words and measurement continues without a transcript,
    exactly as upstream quick mode does before transcription.
    """
    resolved = {}

    def transcribe(path):
        if "fn" not in resolved:
            model_dir = os.environ.get("KEMBAR_CUT_WHISPER_DIR") or None
            if not model_dir:
                home = Path(os.environ.get("AI_EDITOR_HOME") or Path.home() / ".ai-video-editor")
                pinned = home / "models" / f"faster-whisper-{os.environ.get('AI_EDITOR_WHISPER_MODEL', 'small')}"
                if (pinned / "model.bin").is_file():
                    model_dir = str(pinned)
            resolved["fn"] = whisper_transcriber(model_dir) if model_dir else (lambda _path: [])
        return resolved["fn"](path)

    return transcribe


def _operator_env_value(name):
    """One value from ~/.ai-video-editor/.env (the shared cooked key file), or None."""
    env_file = Path.home() / ".ai-video-editor" / ".env"
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip("'\"") or None
    return None


def deepgram_key():
    """The operator's Deepgram key from the environment or the shared cooked key file.

    ``KEMBAR_STYLE_DEEPGRAM_API_KEY`` wins over ``DEEPGRAM_API_KEY``; the file fallback is
    ``~/.ai-video-editor/.env`` (the same place the local editor keeps its keys). The key
    itself is never returned anywhere public; callers pass it only to the transcriber.
    """
    for var in ("KEMBAR_STYLE_DEEPGRAM_API_KEY", "DEEPGRAM_API_KEY"):
        value = os.environ.get(var, "").strip()
        if value:
            return value
    return _operator_env_value("DEEPGRAM_API_KEY")


def deepgram_egress_consented():
    """True only when the operator explicitly consented to reference-audio egress.

    Set ``KEMBAR_STYLE_ALLOW_TRANSCRIPT_EGRESS=yes`` in the server environment or in
    ``~/.ai-video-editor/.env`` (the operator-owned key file). Anything else is no.
    """
    if os.environ.get("KEMBAR_STYLE_ALLOW_TRANSCRIPT_EGRESS", "").strip() == "yes":
        return True
    return _operator_env_value("KEMBAR_STYLE_ALLOW_TRANSCRIPT_EGRESS") == "yes"


def deepgram_transcriber(api_key, *, model="nova-3", timeout_s=120):
    """Deepgram pre-recorded transcriber in the upstream word/spacing shape.

    Extracts 16 kHz mono WAV with ffmpeg (as upstream transcribe does), then posts it to
    ``POST /v1/listen`` with Nova, smart format and language detection. The key is the
    operator's own, supplied by the host composition; audio egress to Deepgram is the
    operator's explicit decision, never a per-request user input.
    """
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("a Deepgram API key is required")
    url = (f"https://api.deepgram.com/v1/listen?model={model}"
           "&smart_format=true&detect_language=true")

    def transcribe(path):
        with TemporaryDirectory(prefix="deepgram-") as tmp:
            wav = Path(tmp) / "audio.wav"
            subprocess.run(["ffmpeg", "-y", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", str(wav)],
                           check=True, capture_output=True, timeout=timeout_s)
            request = urllib.request.Request(
                url, data=wav.read_bytes(), method="POST",
                headers={"Authorization": f"Token {api_key}", "Content-Type": "audio/wav"})
            with urllib.request.urlopen(request, timeout=timeout_s) as response:
                payload = json.loads(response.read().decode("utf-8"))
        alternatives = payload["results"]["channels"][0]["alternatives"][0]
        words = []
        for item in alternatives.get("words") or []:
            text = str(item.get("word") or "").strip()
            try:
                start, end = float(item["start"]), float(item["end"])
            except (KeyError, TypeError, ValueError):
                continue
            if not text or not (isfinite(start) and isfinite(end)) or end < start:
                continue
            if words and start > words[-1]["end"]:
                words.append({"text": " ", "start": words[-1]["end"],
                              "end": round(start, 3), "type": "spacing"})
            words.append({"text": text, "start": round(start, 3),
                          "end": round(end, 3), "type": "word"})
        return words

    return transcribe


class TeardownAnalysis:
    """Measure host-validated media without invoking a teardown CLI or looking up editor state."""

    def __init__(self, *, validate_media: Callable[[Path], None], max_bytes: int,
                 workspace_root: Path | None = None, transcriber=None, gemini_key=None):
        if not callable(validate_media) or type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("a media validator and a positive byte limit are required")
        if transcriber is not None and not callable(transcriber):
            raise ValueError("a transcriber must be callable")
        self._validate = validate_media
        self._max_bytes = max_bytes
        self._workspace_root = Path(workspace_root).resolve() if workspace_root is not None else None
        self._transcriber = transcriber
        self._gemini_key = gemini_key or None

    def _stage(self, source, path):
        remaining = self._max_bytes
        with source() as stream, path.open("xb") as output:
            while True:
                want = min(1024 * 1024, remaining + 1)
                chunk = stream.read(want)
                if type(chunk) is not bytes or len(chunk) > min(want, remaining):
                    raise ValueError("invalid or oversized reference media")
                if not chunk:
                    break
                output.write(chunk)
                remaining -= len(chunk)
        if remaining == self._max_bytes:
            raise ValueError("empty reference media")
        # A validator accepts by returning None; never infer validity from the extension or MIME.
        if self._validate(path) is not None:
            raise ValueError("media validation did not confirm acceptance")

    def analyze(self, sources: tuple[MediaSource, ...], traits: tuple[str, ...], instructions: str):
        # Measurement is always the full quick-mode pipeline. Traits and instructions are
        # accepted for compatibility only; neither limits nor directs measurement here.
        try:
            look = import_module(f"{TEARDOWN}.look")
            visual = import_module(f"{TEARDOWN}.visual")
        except (Exception, SystemExit):
            return AnalysisReport()

        def optional(name):
            try:
                return import_module(f"{TEARDOWN}.{name}")
            except (Exception, SystemExit):
                return None

        graphics_mod = optional("graphics")
        sound_mod = optional("sound")
        format_mod = optional("format_check")
        report_mod = optional("report")
        gemini_mod = optional("gemini") if self._gemini_key else None

        engine = ocr = None
        try:
            engine, ocr = look.ocr_engine()
        except (Exception, SystemExit):
            engine, ocr = None, None

        faces = None
        faces_tried = False
        visual_rows, look_rows, graphics_rows, sound_rows, words_by = {}, {}, {}, {}, {}
        gemini_rows = []
        unavailable = []

        with TemporaryDirectory(prefix="style-draft-", dir=self._workspace_root) as working:
            work = Path(working)
            transcripts = work / "transcripts"
            try:
                transcripts.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
            sheets_dir = work / "sheets"
            graphics_dir = work / "graphics"
            for index, source in enumerate(sources):
                stem = f"v{index}"
                path = work / f"{stem}.mp4"
                try:
                    try:
                        self._stage(source, path)
                    except (Exception, SystemExit):
                        unavailable.append(index)
                        continue
                    words = []
                    if self._transcriber is not None:
                        try:
                            words = _normalize_words(self._transcriber(path))
                        except (Exception, SystemExit):
                            words = []
                    words_by[index] = words
                    try:
                        (transcripts / f"{stem}.json").write_text(
                            json.dumps({"words": words}), encoding="utf-8")
                    except Exception:
                        pass
                    try:
                        measured_visual = visual.measure_video(path, sheets_dir)
                    except (Exception, SystemExit):
                        continue
                    if type(measured_visual) is not dict:
                        continue
                    visual_row = {**measured_visual, "id": stem}
                    if not faces_tried:
                        faces_tried = True
                        try:
                            faces = look.face_detector()
                        except (Exception, SystemExit):
                            faces = None
                    look_row = None
                    try:
                        # look.measure_video takes (norm(text), start) tuples, the
                        # load_words shape; the transcript dicts it gets here would
                        # fail its unpacking and drop the whole look measurement.
                        look_words = [(look.norm(w["text"]), w["start"])
                                      for w in words if w.get("type") == "word"]
                        measured_look = look.measure_video(
                            path, look_words, ocr=ocr, faces=faces, engine=engine or "vision")
                        if type(measured_look) is dict:
                            look_row = dict(measured_look)
                    except (Exception, SystemExit):
                        look_row = None
                    graphics_row = None
                    if graphics_mod is not None:
                        band = None
                        cap = (look_row or {}).get("captions") if isinstance(look_row, dict) else None
                        if isinstance(cap, dict) and _is_number(cap.get("y_pct")):
                            band = ((cap["y_pct"] - 4) / 100, (cap["y_pct"] + 4) / 100)
                        try:
                            measured_gfx = graphics_mod.measure_video(
                                path, look_row, visual_row, band, graphics_dir)
                            if type(measured_gfx) is dict:
                                graphics_row = dict(measured_gfx)
                                items = measured_gfx.get("graphics")
                                if isinstance(items, (list, tuple)):
                                    graphics_row["graphics"] = [
                                        dict(item) if isinstance(item, dict) else item for item in items]
                                graphics_row.setdefault("id", stem)
                        except (Exception, SystemExit):
                            graphics_row = None
                    sound_row = None
                    if sound_mod is not None:
                        try:
                            spans = [(w["start"], w["end"]) for w in words if w.get("type") == "word"]
                            cuts = visual_row.get("cuts", [])
                            if not isinstance(cuts, (list, tuple)):
                                cuts = []
                            gins = []
                            if graphics_row:
                                gins = [g["t_in"] for g in (graphics_row.get("graphics") or [])
                                        if isinstance(g, dict) and _is_number(g.get("t_in"))]
                            measured_sound = sound_mod.measure_audio(
                                sound_mod.load_audio(path), spans, cuts, gins)
                            if type(measured_sound) is dict:
                                sound_row = dict(measured_sound)
                                sound_row["id"] = stem
                        except (Exception, SystemExit):
                            sound_row = None
                    if self._gemini_key and gemini_mod is not None and index < 5:
                        try:
                            data = gemini_mod.video_bytes(path)
                            if isinstance(data, (bytes, bytearray)) and len(data) <= 15_000_000:
                                resp, model = gemini_mod.call(
                                    self._gemini_key, gemini_mod.body(bytes(data), 1.0))
                                parsed, _tokens = gemini_mod.parse(resp)
                                if type(parsed) is dict:
                                    gemini_rows.append({**parsed, "_source": model})
                        except (Exception, SystemExit):
                            pass
                    visual_rows[index] = visual_row
                    if look_row is not None:
                        look_rows[index] = look_row
                    if graphics_row is not None:
                        graphics_rows[index] = graphics_row
                    if sound_row is not None:
                        sound_rows[index] = sound_row
                finally:
                    path.unlink(missing_ok=True)

            measured_indices_all = list(visual_rows)
            fmt = None
            kept_indices = list(measured_indices_all)
            if format_mod is not None and measured_indices_all:
                try:
                    feature_rows = []
                    for idx in measured_indices_all:
                        stem = f"v{idx}"
                        features = format_mod.features(stem, visual_rows[idx], look_rows.get(idx))
                        row = {**features, "views_x": None, "url": None} if type(features) is dict else {
                            "id": stem, "views_x": None, "url": None}
                        row["id"] = stem
                        feature_rows.append(row)
                    fmt = format_mod.group(feature_rows)
                except (Exception, SystemExit):
                    fmt = None
            if isinstance(fmt, dict) and fmt.get("applied"):
                kept_ids = fmt.get("kept")
                if isinstance(kept_ids, (list, tuple)):
                    kept_set = set(kept_ids)
                    kept_indices = [i for i in measured_indices_all if f"v{i}" in kept_set]

            kept_visual = [visual_rows[i] for i in kept_indices]
            kept_look = [look_rows[i] for i in kept_indices if i in look_rows]
            kept_gfx = [graphics_rows[i] for i in kept_indices if i in graphics_rows]
            kept_sound = [sound_rows[i] for i in kept_indices if i in sound_rows]

            if self._gemini_key and gemini_mod is not None and kept_gfx:
                todo = []
                for row in kept_gfx:
                    for item in (row.get("graphics") or []):
                        if isinstance(item, dict) and item.get("crop") and item.get("kind_source") != "model":
                            todo.append((row, item))
                for start in range(0, len(todo), 12):
                    batch = todo[start:start + 12]
                    try:
                        paths = []
                        labels = []
                        for row, item in batch:
                            crop = item.get("crop")
                            crop_path = Path(str(crop))
                            paths.append(crop_path if crop_path.is_absolute() else work / crop_path)
                            if item.get("box"):
                                try:
                                    labels.append(gemini_mod.size_label(
                                        item, row.get("width") or 1080, row.get("height") or 1920))
                                except (Exception, SystemExit):
                                    labels.append(None)
                            else:
                                labels.append(None)
                        resp, _model = gemini_mod.call(
                            self._gemini_key, gemini_mod.kinds_body(paths, labels))
                        got, _tokens = gemini_mod.parse(resp)
                        items = got.get("items") if isinstance(got, dict) else None
                        if isinstance(items, list):
                            for item in items:
                                if not isinstance(item, dict):
                                    continue
                                pos = item.get("i")
                                if type(pos) is not int or not 0 <= pos < len(batch):
                                    continue
                                kind = item.get("kind")
                                if type(kind) is not str:
                                    continue
                                graphic = batch[pos][1]
                                graphic["kind"] = "set" if kind == getattr(
                                    gemini_mod, "KIND_SET", None) else kind
                                what = item.get("what", "")
                                graphic["what"] = (what if type(what) is str else str(what))[:80]
                                graphic["kind_source"] = "model"
                    except (Exception, SystemExit):
                        pass

            if not kept_indices:
                return AnalysisReport(None, None, (), (), tuple(unavailable), None, ())

            style = {}
            first = kept_visual[0] if kept_visual else {}
            style["aspect"] = "9:16" if (_is_number(first.get("height")) and _is_number(first.get("width"))
                                         and first["height"] > first["width"]) else "16:9"
            style["videos"] = len(kept_visual)

            speech_vals = []
            for idx, row in zip(kept_indices, kept_visual):
                try:
                    speech = visual.speech(transcripts, row.get("id") or f"v{idx}")
                except (Exception, SystemExit):
                    speech = None
                if speech:
                    speech_vals.append(speech)
            pace = {
                "wpm": _median([s[0] for s in speech_vals]) if speech_vals else None,
                "max_pause_s": _median([s[1] for s in speech_vals], 2) if speech_vals else None,
                "cuts_per_10s": _median([r.get("cuts_per_10s") for r in kept_visual], 2),
                "median_shot_s": _median([r.get("median_shot_s") for r in kept_visual], 2),
            }
            cut_counter = Counter()
            for row in kept_visual:
                kinds = row.get("cut_kinds")
                if isinstance(kinds, (list, tuple)):
                    cut_counter.update(k for k in kinds if type(k) is str)
            total_cuts = sum(cut_counter.values())
            pace["cut_kinds"] = {k: round(100 * v / total_cuts)
                                  for k, v in cut_counter.most_common()} if total_cuts else {}
            try:
                transitions = visual.transitions_of(pace["cut_kinds"])
            except (Exception, SystemExit):
                transitions = None
            if transitions is not None:
                style["transitions"] = transitions
            style["pace"] = pace

            try:
                zoom = visual.zoom_block(kept_visual, transcripts)
            except (Exception, SystemExit):
                zoom = None
            if type(zoom) is not dict:
                zoom = {"per_min": 0.0, "kind": None, "scale": 1.0, "duration_s": 0.0, "on": None}
            zoom = dict(zoom)
            eases = Counter()
            for row in kept_visual:
                for item in (row.get("zooms") or []):
                    if isinstance(item, dict) and item.get("kind") == zoom.get("kind"):
                        eases[item.get("ease")] += 1
            zoom["ease"] = eases.most_common(1)[0][0] if eases else None
            style["zoom"] = zoom

            def camera_median(getter, nd):
                vals = []
                for row in kept_visual:
                    try:
                        value = getter(row)
                    except (Exception, SystemExit):
                        continue
                    if _is_number(value):
                        vals.append(value)
                return round(median(vals), nd) if vals else 0

            def push_value(row):
                duration = row.get("duration_s")
                if not _is_number(duration) or duration <= 0:
                    return None
                zooms = row.get("zooms")
                if not isinstance(zooms, (list, tuple)):
                    return None
                return sum(1 for z in zooms if isinstance(z, dict) and z.get("kind") == "push") / duration * 60

            style["camera"] = {
                "pan_per_min": camera_median(
                    lambda r: (r.get("camera") or {}).get("pan_per_min")
                    if isinstance(r.get("camera"), dict) else None, 1),
                "shake_pct": camera_median(
                    lambda r: (r.get("camera") or {}).get("shake_pct")
                    if isinstance(r.get("camera"), dict) else None, None),
                "push_per_min": camera_median(push_value, 1),
            }

            try:
                merged = look.merge(kept_look, kept_visual, style)
                if isinstance(merged, dict):
                    style.update(merged)
            except (Exception, SystemExit):
                pass

            portrait = style["aspect"] == "9:16"
            if kept_gfx:
                gfx_first = kept_gfx[0]
                if _is_number(gfx_first.get("height")) and _is_number(gfx_first.get("width")):
                    portrait = gfx_first["height"] >= gfx_first["width"]
            if graphics_mod is not None and kept_gfx:
                summary = None
                try:
                    summary = graphics_mod.summarise(kept_gfx, style.get("face"))
                except (Exception, SystemExit):
                    summary = None
                if isinstance(summary, dict):
                    gfx = dict(style.get("graphics")) if isinstance(style.get("graphics"), dict) else {}
                    gfx.update(summary)
                    if summary.get("layout") and isinstance(summary.get("layout"), dict):
                        layout = dict(summary["layout"])
                        layout.pop("heatmap", None)
                        try:
                            layout["grid"] = graphics_mod.heatmap(kept_gfx, portrait)
                        except (Exception, SystemExit):
                            pass
                        gfx["layout"] = layout
                    try:
                        gfx["crop_palette"] = graphics_mod.crop_palette(work, kept_gfx)
                    except (Exception, SystemExit):
                        pass
                    style["graphics"] = gfx
                    layout_now = style.get("layout") if isinstance(style.get("layout"), dict) else {}
                    if layout_now.get("mode") != "letterbox":
                        try:
                            split = graphics_mod.split_layout(
                                summary.get("layout") if summary else None, style.get("face"), portrait)
                        except (Exception, SystemExit):
                            split = None
                        if split:
                            style["layout"] = split

            if sound_mod is not None and kept_sound:
                try:
                    style["sound"] = sound_mod.summarise(kept_sound)
                except (Exception, SystemExit):
                    pass

            if gemini_mod is not None and gemini_rows:
                try:
                    sources_seen = [r.get("_source") for r in gemini_rows
                                    if isinstance(r, dict) and r.get("_source")]
                    source_name = Counter(sources_seen).most_common(1)[0][0] if sources_seen else "gemini"
                    applied = gemini_mod.apply(style, gemini_mod.merge_rows(gemini_rows, source_name))
                    if isinstance(applied, dict):
                        style = applied
                except (Exception, SystemExit):
                    pass

            if report_mod is not None:
                hooks = []
                for idx in kept_indices:
                    try:
                        hook = report_mod.hook(
                            f"v{idx}",
                            [w for w in words_by.get(idx, []) if w.get("type") == "word"],
                            look_rows.get(idx), visual_rows[idx], graphics_rows.get(idx))
                    except (Exception, SystemExit):
                        continue
                    if isinstance(hook, dict):
                        hooks.append(hook)
                hook_keys = ("first_cut_s", "first_graphic_s", "first_text_s",
                             "first_caption_s", "first_word_s", "face_pct")
                style["hook"] = {
                    "winner": {key: None for key in hook_keys},
                    "control": {key: None for key in hook_keys},
                    "title_on_screen_pct": round(
                        100 * sum(1 for h in hooks if h.get("title_on_screen")) / len(hooks)) if hooks else None,
                }

            if isinstance(fmt, dict) and fmt.get("applied") and fmt.get("groups"):
                try:
                    style["format"] = fmt["groups"][0]["name"]
                except (Exception, SystemExit, TypeError, KeyError, IndexError):
                    pass

        cleaned = _clean_style(style)
        style = cleaned if isinstance(cleaned, dict) and cleaned else None
        if style is None:
            return AnalysisReport(None, None, (), (), tuple(unavailable), None, ())
        caption_idx = tuple(
            i for i in kept_indices
            if isinstance(look_rows.get(i), dict)
            and isinstance(look_rows[i].get("captions"), dict)
            and look_rows[i]["captions"].get("present") is not None)
        measured_idx = tuple(kept_indices)
        return AnalysisReport(caption_projection(style), pacing_projection(style),
                              caption_idx, measured_idx, tuple(unavailable), style, measured_idx)
