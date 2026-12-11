"""Validated, video-local controls used by the editor instead of the interpreter."""
from __future__ import annotations

import copy
import json
import re
import subprocess
import tempfile
from functools import lru_cache
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

from .edits import EditError, _number, guidance_dict, resolve_action
from .editor_scene import ACTION as CLIP_ACTION, clip_values

CAPTION_DIR = Path(__file__).resolve().parents[1] / "plugins" / "ai-editor" / "presets" / "captions"
CAPTION_LOOKS = ("plain", "bold", "karaoke", "minimal")
SOUND_CUES = ("whoosh-in", "pop", "zoom", "hit", "impact", "whoosh-out")
TEXT_LOOKS = ("plain", "outline", "box", "block")
EDITOR_MODEL = "local-editor-options-v1"
EDITOR_ACTIONS = frozenset(("editor_captions", "editor_sound", "editor_text", CLIP_ACTION))


@lru_cache(maxsize=1)
def caption_looks():
    return {name: json.loads((CAPTION_DIR / f"{name}.json").read_text(encoding="utf-8"))
            for name in CAPTION_LOOKS}


@lru_cache(maxsize=len(SOUND_CUES))
def sound_sample(cue):
    if cue not in SOUND_CUES:
        raise EditError("not_found")
    sfx = import_module("plugins.ai-editor.skills.style-edit.scripts.sfx")
    with tempfile.TemporaryDirectory(prefix="kembar-sound-") as directory:
        try:
            return sfx.preview(cue, "default", Path(directory) / "sample.wav").read_bytes()
        except (OSError, subprocess.SubprocessError):
            raise EditError("not_found") from None


def caption_guidance(guidance, values):
    current = guidance.get("captions") or {}
    if values == {"present": False}:
        return {"present": False}
    fields = {"look", "size_pct", "y_pct", "words_per_caption", "color", "highlight_color"}
    if (not values or set(values) - fields
            or ("look" in values and values["look"] not in CAPTION_LOOKS)
            or ("size_pct" in values and not _number(values["size_pct"], 2, 12))
            or ("y_pct" in values and not _number(values["y_pct"], 15, 85))
            or ("words_per_caption" in values and
                (type(values["words_per_caption"]) is not int or not 1 <= values["words_per_caption"] <= 12))
            or any(type(values[key]) is not str or not re.fullmatch(r"#[0-9a-fA-F]{6}", values[key])
                   for key in ("color", "highlight_color") if key in values)):
        raise EditError("editor_option_invalid")
    base = {"present": True, "size_pct": 6, "y_pct": 70, "words_per_caption": 3,
            "lines": 1, "case": "sentence"}
    if current.get("present") is not False:
        base.update(current)
    if "look" in values:
        look = caption_looks()[values["look"]]
        base.update(look)
        if "max_lines" in look:
            base["lines"] = look["max_lines"]
    if base["case"] not in ("sentence", "upper", "lower"):
        base["case"] = "sentence"
    base.update({key: value for key, value in values.items() if key != "look"})
    return guidance_dict({"captions": base})["captions"]


def operation(action, values, detail, guidance):
    if type(values) is not dict:
        raise EditError("editor_option_invalid")
    if action in ("music_on", "music_off", "sfx_off", "sfx_on"):
        if values:
            raise EditError("editor_option_invalid")
        return resolve_action(SimpleNamespace(action=action), detail, guidance)
    expected = copy.deepcopy(detail)
    if action == "editor_captions":
        caps = caption_guidance(guidance, values)
        if caps == guidance.get("captions"):
            raise EditError("no_change")
        expected["captions"] = {"present": caps["present"], "size_pct": caps.get("size_pct"),
                                "words_per_caption": caps.get("words_per_caption")}
        target = "captions"
    elif action == "editor_sound":
        if (set(values) != {"cue", "time"} or values["cue"] not in SOUND_CUES
                or not _number(values["time"], 0, 24 * 3600)):
            raise EditError("editor_option_invalid")
        expected["sound"] = "on"
        target = "sound"
    elif action == CLIP_ACTION:
        clip_values(values)
        target = "visuals"
    elif action == "editor_text":
        if (set(values) != {"text", "look", "time", "duration", "size_pct", "y_pct"}
                or type(values["text"]) is not str or not 1 <= len(values["text"].strip()) <= 120
                or any(ord(char) < 32 and char != "\n" for char in values["text"])
                or values["look"] not in TEXT_LOOKS or not _number(values["time"], 0, 24 * 3600)
                or not _number(values["duration"], 0.5, 15)
                or not _number(values["size_pct"], 2, 16) or not _number(values["y_pct"], 10, 90)):
            raise EditError("editor_option_invalid")
        target = "visuals"
    else:
        raise EditError("editor_option_invalid")
    return {"target": target, "action": action, "detail": expected, "guidance": dict(values)}
