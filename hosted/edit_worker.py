"""Separate hosted worker for styled previews; reuses cooked. in an isolated scratch workspace.

The worker never sees a creator's HOME, profile, taste, presets folder, review server or browser
login. Every input arrives from the immutable job snapshot and account-scoped objects; every output
is a complete, provenance-bearing manifest submitted through the trusted publication boundary.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import signal
import sqlite3
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep

from . import editor_scene, visual_prep
from .config import Config, ConfigError
from .cut_worker import dump, file_digest, tree_digest
from .cuts import media_duration
from .edits import EditError, binding, guidance_dict, revision_detail, verification_receipt
from .uploads import MAX_BYTES

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "ai-editor"
SCRIPTS = PLUGIN / "skills" / "style-edit" / "scripts"
LIB = PLUGIN / "lib"
DEPENDENCY_LOCK = PLUGIN / "requirements" / "requirements.lock"


def _engine_digest():
    files = [str(path.relative_to(PLUGIN)) for path in (
        *SCRIPTS.glob("*.py"), SCRIPTS / "capture.mjs", visual_prep.LOGOS,
        *(PLUGIN / "skills" / "motion" / "scripts").glob("*.py"),
        *(PLUGIN / "skills" / "motion" / "template").glob("*"),
        *(LIB / "ai_editor").glob("*.py"))]
    return tree_digest(PLUGIN, files), file_digest(DEPENDENCY_LOCK)


def words_from_cut(manifest):
    """Caption word labels come from the approved cut, never from a worker-supplied transcript."""
    words = []
    for token in manifest.get("tokens", []):
        if token.get("kind") != "retained":
            continue
        text = str(token.get("text") or "").strip()
        if not text:
            continue
        words.append({"type": "word", "text": text,
                      "start": float(token["time"]), "end": float(token["end"])})
    if not words:
        raise EditError("processing_failed")
    return words


def style_from_snapshot(snapshot):
    """A pinned style.json built only from the snapshotted guidance and retained engine defaults."""
    sys.path.insert(0, str(LIB))
    from ai_editor import presets
    guidance = guidance_dict(snapshot.guidance)
    cap = dict(guidance.get("captions") or {})
    cap.setdefault("present", True)
    per_min = presets.CARDS["sometimes"]["per_min"]  # retained default when pacing is absent
    max_per_min = max(presets.CARDS.values(), key=lambda v: v["per_min"])["per_min"]

    def _usable(value):
        return (type(value) in (int, float) and not isinstance(value, bool)
                and 0 <= value <= max_per_min)

    pacing = guidance.get("pacing") or {}
    cuts_per_min = pacing.get("cuts_per_min") if isinstance(pacing, dict) else None
    motion = guidance.get("motion") or {}
    motion_cuts = motion.get("cuts_per_min") if isinstance(motion, dict) else None
    pace_block = guidance.get("pace") or {}
    pace_cuts = pace_block.get("cuts_per_10s") if isinstance(pace_block, dict) else None
    pace_per_min = pace_cuts * 6 if type(pace_cuts) in (int, float) and not isinstance(pace_cuts, bool) else None
    # The card rate comes from the creator's measured graphics, not her cut rate:
    # thin_cards caps placed cards at this many a minute (upstream card_rate).
    graphics_block = guidance.get("graphics") or {}
    graphics_per_min = graphics_block.get("per_min") if isinstance(graphics_block, dict) else None
    for candidate in (graphics_per_min, cuts_per_min, motion_cuts, pace_per_min):
        if _usable(candidate):
            per_min = candidate
            break
    # No "music" key: plan.music_wanted follows the creator's measured bed
    # (sound.music.present_pct) exactly as upstream main() does.
    style = {"captions": cap, "zoom": dict(presets.ZOOM["smooth"]["zoom"]),
             "cards": {"per_min": per_min},
             "sfx": True, "look": {"preset": "neutral"},
             "layout": {"mode": "overlay"}}
    for key in ("face", "graphics", "motion", "pace", "camera", "grade", "layout", "sound", "look",
                "hook", "format", "aspect", "transitions", "card_kinds"):
        if key in guidance and guidance[key] is not None:
            style[key] = copy.deepcopy(guidance[key])
    zoom_block = guidance.get("zoom")
    if isinstance(zoom_block, dict) and zoom_block:
        style["zoom"] = {**presets.ZOOM["smooth"]["zoom"],
                         **{key: copy.deepcopy(value) for key, value in zoom_block.items()
                            if value is not None}}
    taste = guidance.get("taste", {})
    if "sound" in taste:
        style["sfx"] = taste["sound"] == "on"
    if "visuals.zooms" in taste:
        style["zoom"] = {"per_min": 0}
    if snapshot.instructions:
        # Video-local instructions never become a saved preset or a new style; they ride as a note
        # only if the planner itself reads one, which this pinned style.json deliberately does not.
        style["note"] = snapshot.instructions[:200]
    return presets.apply(style, {})


def apply_operation(plan, operation, directory, words, sound=None):
    """Apply one closed, validated plan-level operation; never sees request text or identity.

    Caption traits are already carried by the cumulative pinned guidance snapshot; the tweaks here
    cover cards, zoom, music and sound effects only, and check.check_plan re-validates the result.
    An operation the engine cannot honour fails by name and leaves the prior preview in place.
    """
    action = operation["action"]
    if action in ("caption_size_up", "caption_words_down", "captions_hide", "editor_captions"):
        return  # already reflected in the rebuilt plan's caption style
    if action == "zoom_off":
        plan["zooms"] = []
    elif action == "overlay_layout":
        from .editor_timeline import card_id, overlay_items
        changes = overlay_items(operation["guidance"])
        if not changes:
            raise EditError("processing_failed")
        for change in changes:
            if change["index"] >= len(plan["cards"]):
                raise EditError("processing_failed")
            card = plan["cards"][change["index"]]
            if card_id(card) != change["id"]:
                raise EditError("processing_failed")
            card["box"] = change["box"]
            if "start" in change:
                if change["end"] > round(plan["durationInFrames"] / plan["fps"], 3):
                    raise EditError("processing_failed")
                card.update(start=change["start"], end=change["end"])
        if plan.get("sfx") and any("start" in change for change in changes):
            apply_operation(plan, {"action": "sfx_on"}, directory, words, sound=sound)
    elif action == "cards_fewer":
        if not plan["cards"]:
            raise EditError("processing_failed")
        plan["cards"] = plan["cards"][:-1]
    elif action == "cards_more":
        if not plan["cards"]:
            raise EditError("processing_failed")
        extra = copy.deepcopy(plan["cards"][-1])
        # Place the extra card after the last one instead of duplicating its timing.
        duration = plan.get("durationInFrames", 0) / max(1, plan.get("fps", 30))
        length = extra["end"] - extra["start"]
        start = extra["end"] + 0.4
        if duration and start + length <= duration:
            extra["start"], extra["end"] = round(start, 3), round(start + length, 3)
        plan["cards"] = [*plan["cards"], extra]
    elif action == "music_on":
        import sfx
        try:
            sfx.music(Path(directory))
        except Exception:
            raise EditError("processing_failed") from None
        plan["music"] = {"src": ".sfx/music.wav"}
    elif action == "music_off":
        plan.pop("music", None)
    elif action == "sfx_off":
        plan["sfx"] = []
    elif action == "sfx_on":
        import sfx
        import plan as plan_module
        manual = [cue for cue in plan.get("sfx", []) if cue.get("editor_added")]
        plan["sfx"] = plan_module.place_sfx(plan, words, sfx.kit(Path(directory)), sound) + manual
    elif action == "editor_sound":
        import sfx
        values = operation["guidance"]
        duration = plan["durationInFrames"] / plan["fps"]
        if values["cue"] not in sfx.KIT or not 0 <= values["time"] < duration:
            raise EditError("processing_failed")
        sfx.kit(Path(directory))
        plan.setdefault("sfx", []).append({"t": values["time"], "src": f".sfx/{values['cue']}.wav",
                                          "editor_added": True})
    elif action == "editor_text":
        values = operation["guidance"]
        duration = plan["durationInFrames"] / plan["fps"]
        end = min(duration, values["time"] + values["duration"])
        if end - values["time"] < 0.499:
            raise EditError("processing_failed")
        plan.setdefault("texts", []).append({"kind": "label", "text": values["text"].strip(),
            "style": values["look"], "start": values["time"], "end": end, "size_pct": values["size_pct"],
            "x_pct": 50, "y_pct": values["y_pct"], "width_pct": 84, "color": "#FFFFFF"})
    else:
        raise EditError("processing_failed")


_ENUM_MARKERS = {"pertama", "kedua", "ketiga", "keempat", "kelima", "keenam",
                 "first", "second", "third", "fourth", "fifth", "finally", "terakhir"}


def _sentence_indexes(words):
    """Word indexes grouped into sentences (pause gap or terminal punctuation)."""
    sentences, current = [], []
    for i, word in enumerate(words):
        if current and word["start"] - words[i - 1]["end"] > 0.7:
            sentences.append(current)
            current = []
        current.append(i)
        if word["text"].rstrip().endswith((".", "?", "!")):
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)
    return sentences


def _nth_of(words, index):
    target = visual_prep.token(words[index]["text"])
    return 1 + sum(1 for w in words[:index] if visual_prep.token(w["text"]) == target)


def _clean_token(text):
    return re.sub(r"[^A-Za-z0-9]", "", text or "")


def visual_beats(words, guidance):
    """Deterministic visuals.json beats from the cut's own words.

    Only the speaker's words become beats, mirroring the upstream visual-prep
    shapes that need no invented assets: an opening title when the measured
    graphics include text cards, a progress card on a spoken figure, a running
    list on an enumeration, a logo on a named brand, and notes (the take's own
    frames, filled by plan.py) on a long explanatory sentence. Spaced by the
    creator's measured graphics rate. The default style can use known logos.
    """
    graphics = guidance.get("graphics") if isinstance(guidance, dict) else None
    if not words:
        return []
    graphics = graphics if isinstance(graphics, dict) else {}
    per_min = graphics.get("per_min")
    if not (type(per_min) in (int, float) and per_min > 0):
        pacing = guidance.get("pacing") or {}
        per_min = pacing.get("cuts_per_min") if isinstance(pacing, dict) else None
    if not (type(per_min) in (int, float) and per_min > 0):
        per_min = 4
    min_gap = max(5.0, 60.0 / per_min)
    kinds = graphics.get("kinds") if isinstance(graphics.get("kinds"), dict) else {}
    sentences = _sentence_indexes(words)
    beats, last = [], [-1e9]

    def try_add(beat, at):
        if at - last[0] < min_gap:
            return False
        beats.append(beat)
        last[0] = at
        return True

    if sentences and kinds.get("text card", 0) and len(sentences[0]) >= 3:
        first = sentences[0]
        try_add({"kind": "title", "text": " ".join(words[i]["text"] for i in first[:8]),
                 "word": words[first[0]]["text"], "nth": 1, "hold_s": 2.8},
                words[first[0]]["start"])

    logos = dict(visual_prep.local_logo_beats(words, sentences))
    for sent in sentences:
        texts = [words[i]["text"] for i in sent]
        cores = [_clean_token(t).lower() for t in texts]
        logo = next(((i, logos[i]) for i in sent if i in logos), None)
        if not graphics:
            if logo:
                try_add(logo[1], words[logo[0]]["start"])
            continue
        # Enumeration -> running list on screen.
        markers = [j for j, c in enumerate(cores) if c in _ENUM_MARKERS]
        if len(markers) >= 2:
            items = []
            for m in markers[:4]:
                segment = sent[m:m + 6]
                label = " ".join(words[i]["text"] for i in segment[1:5]) or words[sent[m]]["text"]
                items.append({"text": label, "word": words[sent[m]]["text"],
                              "nth": _nth_of(words, sent[m])})
            at = words[sent[markers[0]]]["start"]
            if try_add({"kind": "list", "items": items}, at):
                continue
        # Spoken figure -> progress card over the take's own frames.
        number_at = next((j for j, t in enumerate(texts) if re.search(r"\d", t)), None)
        if number_at is not None and ("%" in texts[number_at] or "%" in " ".join(texts)
                                      or any(c in cores for c in ("persen", "percent"))):
            gi = sent[number_at]
            lo = max(0, number_at - 2)
            label = " ".join(texts[lo:number_at + 2])[:60]
            title = " ".join(texts[:6])[:60]
            try_add({"kind": "anim", "type": "progress", "word": texts[number_at],
                     "nth": _nth_of(words, gi),
                     "props": {"label": label, "title": title}}, words[gi]["start"])
            continue
        # A verified logo, or a cluster of distinct brands from this sentence.
        if logo and try_add(logo[1], words[logo[0]]["start"]):
            continue
        # Long explanation -> notes over the take's frames (plan fills src/avatar).
        if len(sent) >= 12:
            lines = []
            for k in range(0, min(len(sent), 15), 5):
                chunk = sent[k:k + 5]
                lines.append({"text": " ".join(words[i]["text"] for i in chunk),
                              **visual_prep.card_anchor(words, sent[0], chunk[0])})
            try_add({"kind": "anim", "type": "notes", "word": texts[0],
                     "nth": _nth_of(words, sent[0]),
                     "hold_s": round(words[sent[-1]]["end"] - words[sent[0]]["start"] + 1.0, 3),
                     "props": {"lines": lines}},
                    words[sent[0]]["start"])
    return beats


class _StillsReady(Exception):
    """Raised by Engine.run(stills_only=True) once stills pass: carries the plan and sheet paths."""

    def __init__(self, plan_path, sheet_path):
        super().__init__("stills ready")
        self.plan_path, self.sheet_path = plan_path, sheet_path


def _archive_workspace(directory, archive_path):
    """Zip the render inputs a later phase needs (plan, style, words, assets, sfx)."""
    import zipfile

    directory, archive_path = Path(directory), Path(archive_path)
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("plan.json", "style.json", "words.json", "face.json", "visuals.json", "decisions.json"):
            path = directory / name
            if path.is_file():
                z.write(path, name)
        for folder in ("images", ".sfx", "media"):
            base = directory / folder
            if base.is_dir():
                for path in sorted(base.rglob("*")):
                    if path.is_file():
                        z.write(path, str(path.relative_to(directory)))
    return archive_path


def _extract_archive(archive_path, directory):
    import zipfile

    directory = Path(directory)
    with zipfile.ZipFile(archive_path) as z:
        for info in z.infolist():
            parts = Path(info.filename).parts
            if info.filename.startswith("/") or ".." in parts:
                continue
            z.extract(info, directory)


def _render_scene(directory, document, command, *, stills=False):
    from importlib import import_module

    scene = import_module("plugins.ai-editor.lib.ai_editor.scene")
    public, props = scene.stage(directory, document)
    renderer = directory / "remotion" / "render.mjs"
    renderer_directory = renderer.parent.resolve()
    if not stills:
        command("node", renderer, "local", public, props, directory / "render.mp4", cwd=renderer_directory)
        return
    folder = directory / "stills"
    frames = max(1, round(document["duration"] * document["fps"]))
    labels = {str(frame): f"{frame / document['fps']:.2f}s"
              for frame in (0, frames // 2, frames - 1)}
    command("node", renderer, "stills", public, props, folder, *(f"{frame}={frame}" for frame in labels),
            cwd=renderer_directory)
    dump(folder / "labels.json", labels)
    command(sys.executable, SCRIPTS / "sheet.py", directory, "--plan", "plan.json")


class Engine:
    """Runs plan -> check -> render inside one scratch directory with a worker-local home."""

    def __init__(self, *, renderer=None, visual_provider=None):
        self.renderer = renderer  # Library-only fixture injection, never selected by CLI.
        self.visual_provider = visual_provider

    def run(self, job, cut_path, cut_manifest, snapshot, directory, budget, operations=None,
            stills_only=False):
        directory = Path(directory)
        deadline = monotonic() + budget
        env = {
            "PATH": os.environ.get("PATH", os.defpath), "HOME": str(directory),
            "TMPDIR": str(directory), "TMP": str(directory), "TEMP": str(directory),
            "AI_EDITOR_HOME": str(directory), "AI_EDITOR_NO_PROGRESS": "1",
            "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
            "HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
        }

        shared = Path.home() / ".ai-video-editor"
        renderer_dir = shared / "remotion"
        chrome_root = renderer_dir / "node_modules" / ".remotion" / "chrome-headless-shell"
        chrome = next((p for p in sorted(chrome_root.glob("*/*/chrome-headless-shell"))
                       if p.is_file() and os.access(p, os.X_OK)), None)
        if chrome:
            env["HYPERFRAMES_BROWSER_PATH"] = str(chrome)

        def remaining():
            seconds = deadline - monotonic()
            if seconds <= 0:
                raise subprocess.TimeoutExpired("edit_pipeline", budget)
            return seconds

        def command(*args, capture=False, allow_failure=False, max_seconds=None, cwd=directory):
            timeout = remaining()
            if max_seconds is not None:
                timeout = min(timeout, max_seconds)
            with subprocess.Popen([str(arg) for arg in args], cwd=cwd, env=env, umask=0o077,
                                  start_new_session=True, stdin=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE if capture else subprocess.DEVNULL) as task:
                try:
                    out, _ = task.communicate(timeout=timeout)
                except BaseException:
                    try:
                        os.killpg(task.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    task.communicate()
                    raise
                if task.returncode and not allow_failure:
                    raise EditError("processing_failed")
                return out

        if not isinstance(snapshot, dict) or "guidance" not in snapshot:
            raise EditError("processing_failed")
        from .edits import StyleSnapshot
        style_input = StyleSnapshot(snapshot["style_id"], snapshot["version"], snapshot["guidance"],
                                    snapshot.get("instructions"), snapshot["guidance_digest"],
                                    snapshot["instructions_digest"])
        style = style_from_snapshot(style_input)
        words = words_from_cut(cut_manifest)
        cut = directory / "cut.mp4"
        with Path(cut_path).open("rb") as source, cut.open("wb") as target:
            while chunk := source.read(1024 * 1024):
                target.write(chunk)
        dump(directory / "words.json", words)
        dump(directory / "style.json", style)

        # Import the pinned engine only after the isolated environment is prepared. Plan and check
        # are called as libraries: their CLIs read a personal profile/taste, which never crosses
        # the hosted boundary.
        for path in (str(SCRIPTS), str(LIB)):
            if path not in sys.path:
                sys.path.insert(0, path)
        import plan
        import check
        meta = plan.probe(cut)
        # Jump-cut points on the cut timeline, the same decisions.json shape the
        # cut skill writes (plan.cut_points sums the kept spans).
        cuts_list = []
        try:
            timeline = cut_manifest.get("timeline") if isinstance(cut_manifest, dict) else None
            if timeline:
                dump(directory / "decisions.json",
                     [{"start": float(s), "end": float(e)} for s, e in timeline])
                cuts_list = plan.cut_points(directory)
        except Exception as exc:  # noqa: BLE001 - enhancement only, never blocks the edit
            print(f"cut points skipped: {type(exc).__name__}", file=sys.stderr)
        # Face tracking so zooms grow from the head and cards keep off it. The
        # provisioned YuNet model is linked in when present; otherwise face.py
        # fetches its pinned model into the scratch home (fail-soft).
        try:
            shared_model = Path.home() / ".ai-video-editor" / "models" / "yunet.onnx"
            if shared_model.is_file():
                models_dir = directory / "models"
                models_dir.mkdir(exist_ok=True)
                link = models_dir / "yunet.onnx"
                if not link.exists():
                    link.symlink_to(shared_model)
            command(sys.executable, SCRIPTS / "face.py", str(directory))
        except Exception as exc:  # noqa: BLE001
            print(f"face tracking skipped: {type(exc).__name__}", file=sys.stderr)
        # Persist the template recipe for subsequent edits. A revision can
        # rebuild from it even if its original provider has been turned off.
        recipe = job.get("visual_recipe")
        if recipe and recipe != "null":
            beats = json.loads(recipe)
        else:
            beats = visual_beats(words, snapshot["guidance"])
            if (job.get("visual_consent") == 1 and self.visual_provider is not None
                    and job.get("visual_endpoint") == self.visual_provider.endpoint):
                try:
                    beats = visual_prep.select(self.visual_provider, words, _sentence_indexes(words),
                                               style, remaining())
                except Exception as exc:
                    print(f"model visuals fell back to local selection: {type(exc).__name__}", file=sys.stderr)
        dump(directory / "visual-recipe.json", beats)
        if renderer_dir.is_dir():
            (directory / "remotion").symlink_to(renderer_dir, target_is_directory=True)
        try:
            beats = visual_prep.verify_logos(beats, words, directory, command, dump)
        except (OSError, ValueError, subprocess.TimeoutExpired, EditError) as exc:
            print(f"logo verification skipped: {type(exc).__name__}", file=sys.stderr)
            beats = [v for v in beats if v["kind"] != "logo" and v.get("type") != "logo_cluster"]
        templates = beats
        if self.renderer is None:
            from . import visual_motion
            try:
                beats = visual_motion.promote(beats, words, style, directory, command, dump, plan, shared)
            except Exception as exc:
                print(f"motion preparation skipped: {type(exc).__name__}", file=sys.stderr)
        def build_visual_plan(visuals):
            result = plan.build(style, words, meta, [], aspect="9:16", cuts=cuts_list,
                                visuals=visuals, edit_dir=str(directory))
            if snapshot["guidance"].get("taste", {}).get("visuals.zooms") == 0:
                apply_operation(result, {"action": "zoom_off"}, directory, words)
            return result

        plan_data = build_visual_plan(beats)
        # Promotion may change placement geometry. Keep the template if the
        # final composition cannot place every motion card or pass the plan gate.
        clips = {v["motion"] for v in beats if v.get("motion")}
        if clips:
            placed = {((card.get("anim") or {}).get("props") or {}).get("motion")
                      for card in plan_data["cards"]}
            if not clips <= placed or any(f.get("level") == "FAIL" for f in
                                          check.check_plan(plan_data, cuts=cuts_list, edit=str(directory))):
                beats = templates
                plan_data = build_visual_plan(beats)
        if beats:
            dump(directory / "visuals.json", beats)
        # Establish the learned or measured music bed before applying revisions.
        music = snapshot["guidance"].get("taste", {}).get("music")
        try:
            if (music == "on" or (music is None and plan.music_wanted(style, None))) and "music" not in plan_data:
                import sfx as sfx_module
                measure = ((style.get("sound") or {}).get("music") or {})
                level = measure.get("level_db") if isinstance(measure, dict) else None
                sfx_module.music(directory, under_db=level)
                if (directory / ".sfx" / "music.wav").exists():
                    plan_data["music"] = {"src": ".sfx/music.wav"}
        except Exception as exc:
            print(f"music bed skipped: {type(exc).__name__}", file=sys.stderr)
        operations = operations or []
        scene_ops = []
        for operation in operations:
            action = operation["action"]
            if action == editor_scene.ACTION or (scene_ops and action in editor_scene.SCENE_ACTIONS):
                scene_ops.append(operation)
            else:
                apply_operation(plan_data, operation, directory, words, sound=style.get("sound"))
                if action == "sfx_off":
                    scene_ops = [op for op in scene_ops if op["action"] != "editor_sound"]
        detail = revision_detail(plan_data)
        if any(op["action"] == "editor_sound" for op in scene_ops):
            detail["sound"] = "on"
        if operations and detail != operations[-1]["detail"]:
            raise EditError("processing_failed")
        # Caption contrast treatment (upstream plan.main): pages that would read
        # under target on the footage behind them get its smallest treatment.
        try:
            changed = plan.treat_captions(plan_data, directory, meta)
            line = plan.contrast_summary(changed, plan_data["captions"]["chunks"])
            if line:
                print(line, file=sys.stderr)
        except Exception as exc:  # noqa: BLE001
            print(f"caption treatment skipped: {type(exc).__name__}", file=sys.stderr)
        face_file = directory / "face.json"
        face_data = json.loads(face_file.read_text()) if face_file.is_file() else None
        findings = check.check_plan(plan_data, face=face_data if any(
            op["action"] == "overlay_layout" for op in operations) else None,
            cuts=cuts_list, edit=str(directory))
        if any(f.get("level") == "FAIL" for f in findings):
            raise EditError("processing_failed")
        if scene_ops:
            plan_data[editor_scene.SCENE_KEY] = editor_scene.build_scene(directory, plan_data, cut_manifest, scene_ops)
        dump(directory / "plan.json", plan_data)
        # Surface plan-vs-style differences to the worker log (upstream prints
        # the style_check report; an agent fixes those lines, hosted logs them).
        try:
            import style_check
            print(style_check.report(style_check.check(plan_data, style), style), file=sys.stderr)
        except Exception as exc:  # noqa: BLE001
            print(f"style check skipped: {type(exc).__name__}", file=sys.stderr)
        if self.renderer is not None:
            video = Path(self.renderer(directory, directory / "plan.json", env, remaining()))
        elif scene_ops:
            _render_scene(directory, plan_data[editor_scene.SCENE_KEY], command, stills=stills_only)
            if stills_only:
                raise _StillsReady(directory / "plan.json", directory / "stills" / "sheet.png")
            video = directory / "render.mp4"
        else:
            # Stills gate (upstream step 5): rendered stills must pass check.py
            # plan before anything is rendered or published.
            command(sys.executable, SCRIPTS / "edit.py", "stills", str(directory),
                    "--plan", "plan.json")
            if stills_only:
                raise _StillsReady(directory / "plan.json", directory / "stills" / "sheet.png")
            command(sys.executable, SCRIPTS / "edit.py", "render", str(directory),
                    "--plan", "plan.json")
            # Post-render quality gate (upstream step 7): every frame checked
            # before anything is published; a FAIL fails the job, preview kept.
            command(sys.executable, SCRIPTS / "check.py", "render", str(directory),
                    "--plan", "plan.json", "--style", str(directory / "style.json"))
            video = directory / "render.mp4"

        return self._finish(job, snapshot, plan_data, cut_path, directory, operations, video, command)

    def _finish(self, job, snapshot, plan_data, cut_path, directory, operations, video, command):
        # The shared renderer preserves the source colour range (yuvj420p from
        # phones); hosted artifacts must be limited-range yuv420p, the shape
        # media_duration verifies for browser playback. Normalize only then.
        probe = json.loads(command("ffprobe", "-v", "error", "-select_streams", "v:0",
                                   "-show_entries", "stream=pix_fmt", "-of", "json",
                                   str(video), capture=True))
        if probe["streams"][0]["pix_fmt"] != "yuv420p":
            normalized = directory / "render-yuv420.mp4"
            command("ffmpeg", "-y", "-v", "error", "-i", str(video),
                    "-vf", "scale=in_range=full:out_range=limited", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-color_range", "tv", "-crf", "18",
                    "-preset", "medium", "-c:a", "copy", str(normalized))
            video = normalized

        plan_sha = file_digest(directory / "plan.json")
        cut_sha = file_digest(cut_path)
        artifact = {"sha256": file_digest(video), "bytes": video.stat().st_size}
        scene = plan_data.get(editor_scene.SCENE_KEY)
        duration = scene["duration"] if scene else plan_data["durationInFrames"] / plan_data["fps"]
        if not 0 < artifact["bytes"] <= MAX_BYTES or abs(media_duration(video) - duration) > 0.5:
            raise EditError("processing_failed")
        engine_sha, lock_sha = _engine_digest()
        ffmpeg = command("ffmpeg", "-version", capture=True).decode().splitlines()[0]
        ffprobe = command("ffprobe", "-version", capture=True).decode().splitlines()[0]
        sfx_state = "on" if plan_data.get("sfx") else "off"
        if scene and operations:
            sfx_state = operations[-1]["detail"]["sound"]
        music_state = "on" if plan_data.get("music") else "off"
        behavior = {
            "captions": f"{len(plan_data['captions']['chunks'])} captions",
            "cards": f"{len(plan_data['cards'])} cards",
            "zooms": f"{len(plan_data['zooms'])} zooms",
            "sfx": sfx_state, "music": music_state, "aspect": "9:16",
        }
        provenance = {
            "engine_commit": "cooked-pinned-style-edit", "engine_sha256": engine_sha,
            "dependency_lock_sha256": lock_sha, "runtime": f"{sys.platform} python {sys.version.split()[0]}",
            "ffmpeg": ffmpeg, "ffprobe": ffprobe, "renderer": type(self.renderer).__name__
            if self.renderer is not None else ("cooked-scene-render" if scene else "cooked-edit.py-render"),
            "style_id": snapshot["style_id"], "style_version": snapshot["version"],
            "guidance_digest": snapshot["guidance_digest"],
            "instructions_digest": snapshot["instructions_digest"],
            "cut_revision": job["cut_revision"], "cut_sha256": cut_sha,
            "plan_sha256": plan_sha, **behavior,
        }
        if operations:
            provenance.update({
                "interpreter_model": job["model"], "prompt_sha256": job["prompt_sha256"],
                "decision_digest": job["decision_digest"], "parent": job["parent"],
            })
        data = {
            "binding": binding(job), "cut_revision": job["cut_revision"],
            "cut_sha256": cut_sha, "cut_bytes": Path(cut_path).stat().st_size,
            "plan_sha256": plan_sha, "style_id": snapshot["style_id"],
            "style_version": snapshot["version"],
            "guidance_digest": snapshot["guidance_digest"],
            "instructions_digest": snapshot["instructions_digest"],
            "video_s": media_duration(video), "provenance": provenance,
            "verification": verification_receipt(job, cut_sha, plan_sha, artifact),
            "artifact": artifact, **behavior,
        }
        if operations:
            data.update({
                "parent": job["parent"], "target": job["target"],
                "request_digest": job["request_digest"], "operation": job["operation"],
                "decision_digest": job["decision_digest"], "model": job["model"],
                "prompt_sha256": job["prompt_sha256"], "applied_operations": job["applied_operations"],
                "detail": operations[-1]["detail"],
            })
        return data, video

    def render_only(self, job, cut_path, snapshot, directory, budget, operations=None):
        """Render phase from the stills-approved plan.json in this directory."""
        directory = Path(directory)
        deadline = monotonic() + budget
        env = {
            "PATH": os.environ.get("PATH", os.defpath), "HOME": str(directory),
            "TMPDIR": str(directory), "TMP": str(directory), "TEMP": str(directory),
            "AI_EDITOR_HOME": str(directory), "AI_EDITOR_NO_PROGRESS": "1",
            "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
        }

        def remaining():
            seconds = deadline - monotonic()
            if seconds <= 0:
                raise subprocess.TimeoutExpired("edit_pipeline", budget)
            return seconds

        def command(*args, capture=False, cwd=directory):
            with subprocess.Popen([str(arg) for arg in args], cwd=cwd, env=env, umask=0o077,
                                  start_new_session=True, stdin=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE if capture else subprocess.DEVNULL) as task:
                try:
                    out, _ = task.communicate(timeout=remaining())
                except BaseException:
                    try:
                        os.killpg(task.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    task.communicate()
                    raise
                if task.returncode:
                    raise EditError("processing_failed")
                return out

        plan_data = json.loads((directory / "plan.json").read_text(encoding="utf-8"))
        # The render reads cut.mp4 from the edit folder; the archive carries the
        # plan and assets, the cut itself is copied from its private object.
        if not (directory / "cut.mp4").exists():
            import shutil
            shutil.copyfile(cut_path, directory / "cut.mp4")
        shared = Path.home() / ".ai-video-editor" / "remotion"
        link = directory / "remotion"
        if shared.is_dir() and not link.exists():
            link.symlink_to(shared, target_is_directory=True)
        if document := plan_data.get(editor_scene.SCENE_KEY):
            _render_scene(directory, document, command)
        else:
            command(sys.executable, SCRIPTS / "edit.py", "render", str(directory),
                    "--plan", "plan.json")
            command(sys.executable, SCRIPTS / "check.py", "render", str(directory),
                    "--plan", "plan.json", "--style", str(directory / "style.json"))
        return self._finish(job, snapshot, plan_data, cut_path, directory,
                            operations or [], directory / "render.mp4", command)


class Worker:
    def __init__(self, edits, engine):
        self.edits, self.engine = edits, engine

    def run_once(self):
        job = self.edits.store.claim()
        if job is None:
            return False
        try:
            if not self.edits.store.work_input(job):
                return True
            if self.engine is None:
                raise EditError("processing_failed")
            scope = (job["account"], job["program"], job["project_id"])
            cut_path = self.edits._cut_media(scope, job["cut_revision"])
            snapshot = {"style_id": json.loads(job["style_pin"])["style_id"],
                        "version": json.loads(job["style_pin"])["version"],
                        "guidance": json.loads(job["guidance"]),
                        "instructions": json.loads(job["style_pin"]).get("instructions"),
                        "guidance_digest": job["guidance_digest"],
                        "instructions_digest": job["instructions_digest"]}
            cut_manifest = json.loads(job["cut_manifest"])
            operations = json.loads(job["applied_operations"]) if job["applied_operations"] else []
            phase = job.get("phase") or "render"
            with self.edits.workspace() as temp:
                budget = max(0, job["expires"] - self.edits.store.clock()
                             - min(20, self.edits.store.lease_seconds / 4))
                if self.engine.renderer is None and phase == "stills":
                    # Phase 1: plan + stills only; the creator approves the sheet
                    # before any full render (upstream step 5 -> step 6).
                    try:
                        self.engine.run(job, cut_path, cut_manifest, snapshot, Path(temp), budget,
                                        operations, stills_only=True)
                    except _StillsReady as ready:
                        archive = _archive_workspace(Path(temp), Path(temp) / "stills-archive.zip")
                        recipe = json.loads((Path(temp) / "visual-recipe.json").read_text())
                        if not self.edits.store_stills(job, archive, ready.sheet_path, recipe):
                            raise EditError("processing_failed") from None
                        return True
                    raise EditError("processing_failed")
                if self.engine.renderer is None and phase == "render" and job.get("stills_artifact"):
                    _extract_archive(self.edits.stills_archive_path(job), Path(temp))
                    data, video = self.engine.render_only(job, cut_path, snapshot, Path(temp), budget,
                                                          operations)
                    if not self.edits.publish(job, data, video, plan_path=Path(temp) / "plan.json"):
                        raise EditError("processing_failed")
                    return True
                data, video = self.engine.run(job, cut_path, cut_manifest, snapshot, Path(temp), budget,
                                              operations)
                if not self.edits.publish(job, data, video, plan_path=Path(temp) / "plan.json"):
                    raise EditError("processing_failed")
        except EditError as error:
            self.edits.store.fail(job, error.code)
        except (OSError, subprocess.TimeoutExpired):
            self.edits.store.fail(job, "processing_failed", retry=True)
        except Exception:
            # Engine failures may carry private text; never print their messages.
            self.edits.store.fail(job, "processing_failed")
        return True


def worker_step(worker, *, wait=sleep):
    for attempt in range(3):
        try:
            return worker.run_once()
        except sqlite3.OperationalError as error:
            code = getattr(error, "sqlite_errorcode", 0) or 0
            if code & 0xff not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) or attempt == 2:
                raise
            wait(0.1 * (attempt + 1))


def main(argv=None):
    from .api.app import Composition

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="process at most one queued attempt and exit")
    args = parser.parse_args(argv)
    try:
        config = Config.from_env()
    except ConfigError as error:
        print(error.message, file=sys.stderr)
        return 1
    visual_provider = None
    if endpoint := visual_prep.configured_endpoint(os.environ):
        try:
            key_file = os.environ.get("KEMBAR_EDIT_VISUAL_API_KEY_FILE")
            key = (Path(key_file).read_text(encoding="utf-8").strip() if key_file
                   else os.environ.get("KEMBAR_EDIT_VISUAL_API_KEY"))
            visual_provider = visual_prep.VisualModel(endpoint, os.environ["KEMBAR_EDIT_VISUAL_MODEL"], key)
        except (OSError, ValueError):
            print("Model visuals unavailable: configure the edit worker credential.", file=sys.stderr)
    parts = Composition.build(config)
    worker = Worker(parts.edits, Engine(visual_provider=visual_provider))
    try:
        if args.once:
            worker_step(worker)
        else:
            while True:
                if not worker_step(worker):
                    sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        parts.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
