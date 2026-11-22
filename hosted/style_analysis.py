"""Adapt local teardown measurements to a closed, private hosted draft schema."""
from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from math import isfinite
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from typing import BinaryIO, Callable, ContextManager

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


def _caption_guidance(cap):
    if cap.get("present") is False:
        return CaptionGuidance(False)
    if cap.get("present") is not True:
        return None
    return CaptionGuidance(True, cap["y_pct"], cap["size_pct"], cap["words_per_caption"],
                           cap["lines"], cap["case"])


def _caption_tools():
    look = import_module(f"{TEARDOWN}.look")
    engine, ocr = look.ocr_engine()
    if not callable(ocr):
        return None
    return look, engine, ocr


class TeardownAnalysis:
    """Measure host-validated media without invoking a teardown CLI or looking up editor state."""

    def __init__(self, *, validate_media: Callable[[Path], None], max_bytes: int,
                 workspace_root: Path | None = None):
        if not callable(validate_media) or type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("a media validator and a positive byte limit are required")
        self._validate = validate_media
        self._max_bytes = max_bytes
        self._workspace_root = Path(workspace_root).resolve() if workspace_root is not None else None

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
        # Instructions stay private context for the draft. This deterministic adapter
        # extracts measurements only: it neither interprets the brief nor sends it to a tool.
        captions, pacing, unavailable = {}, {}, []
        caption_tools = visual = None
        if CAPTIONS in traits:
            try:
                caption_tools = _caption_tools()
            except (Exception, SystemExit):
                pass  # no OCR measurement, not evidence of absent captions
        if PACING in traits:
            try:
                visual = import_module(f"{TEARDOWN}.visual")
            except (Exception, SystemExit):
                pass
        if caption_tools is None and visual is None:
            return AnalysisReport()

        with TemporaryDirectory(prefix="style-draft-", dir=self._workspace_root) as working:
            path = Path(working) / "clip.mp4"  # never derive a filesystem name from source metadata
            for index, source in enumerate(sources):
                try:
                    self._stage(source, path)
                    if caption_tools:
                        look, engine, ocr = caption_tools
                        try:
                            row = look.measure_video(path, [], ocr=ocr, engine=engine)
                            if _caption_guidance(row["captions"]) is not None:
                                # The shared merge only needs these blocks, not the raw OCR samples.
                                captions[index] = {key: row[key] for key in ("captions", "face", "graphics")}
                        except (Exception, SystemExit):
                            pass
                    if visual is not None:
                        try:
                            row = visual.measure_video(path, sheet_dir=None, pacing_only=True)
                            duration = row["duration_s"]
                            cuts = row["cuts"]
                            if (_number(duration, 0, float("inf")) and duration > 0
                                    and type(cuts) in (list, tuple)
                                    and all(_number(cut, 0, duration + 0.01) for cut in cuts)):
                                pacing[index] = PacingGuidance(len(cuts) * 60 / duration).cuts_per_min
                        except (Exception, SystemExit):
                            pass
                except Exception:
                    unavailable.append(index)  # missing, unreadable or rejected by validation
                finally:
                    path.unlink(missing_ok=True)

        caption_guide = None
        if captions:
            try:
                cap = caption_tools[0].merge(list(captions.values()), [], {})["captions"]
                caption_guide = _caption_guidance(cap)
            except (Exception, SystemExit):
                pass
        pace_guide = PacingGuidance(round(median(pacing.values()), 1)) if pacing else None
        return AnalysisReport(caption_guide, pace_guide,
                              tuple(captions) if caption_guide is not None else (), tuple(pacing), tuple(unavailable))
