"""Separate hosted worker for styled previews; reuses cooked. in an isolated scratch workspace.

The worker never sees a creator's HOME, profile, taste, presets folder, review server or browser
login. Every input arrives from the immutable job snapshot and account-scoped objects; every output
is a complete, provenance-bearing manifest submitted through the trusted publication boundary.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sqlite3
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep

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
        *SCRIPTS.glob("*.py"), *(LIB / "ai_editor").glob("*.py"))]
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
    pacing = guidance.get("pacing") or {}
    cuts_per_min = pacing.get("cuts_per_min") if isinstance(pacing, dict) else None
    if (type(cuts_per_min) in (int, float) and not isinstance(cuts_per_min, bool)
            and 0 <= cuts_per_min <= max(presets.CARDS.values(), key=lambda v: v["per_min"])["per_min"]):
        per_min = cuts_per_min
    style = {"captions": cap, "zoom": dict(presets.ZOOM["smooth"]["zoom"]),
             "cards": {"per_min": per_min},
             "sfx": True, "music": False, "look": {"preset": "neutral"},
             "layout": {"mode": "overlay"}}
    if snapshot.instructions:
        # Video-local instructions never become a saved preset or a new style; they ride as a note
        # only if the planner itself reads one, which this pinned style.json deliberately does not.
        style["note"] = snapshot.instructions[:200]
    return presets.apply(style, {})


def apply_operation(plan, operation, directory, words):
    """Apply one closed, validated plan-level operation; never sees request text or identity.

    Caption traits are already carried by the cumulative pinned guidance snapshot; the tweaks here
    cover cards, zoom, music and sound effects only, and check.check_plan re-validates the result.
    An operation the engine cannot honour fails by name and leaves the prior preview in place.
    """
    action = operation["action"]
    if action in ("caption_size_up", "caption_words_down", "captions_hide"):
        return  # already reflected in the rebuilt plan's caption style
    if action == "zoom_off":
        plan["zooms"] = []
    elif action == "cards_fewer":
        if not plan["cards"]:
            raise EditError("processing_failed")
        plan["cards"] = plan["cards"][:-1]
    elif action == "cards_more":
        if not plan["cards"]:
            raise EditError("processing_failed")
        plan["cards"] = [*plan["cards"], dict(plan["cards"][-1])]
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
        plan["sfx"] = plan_module.place_sfx(plan, words, sfx.kit(Path(directory)))
    else:
        raise EditError("processing_failed")


class Engine:
    """Runs plan -> check -> render inside one scratch directory with a worker-local home."""

    def __init__(self, *, renderer=None):
        self.renderer = renderer  # Library-only fixture injection, never selected by CLI.

    def run(self, job, cut_path, cut_manifest, snapshot, directory, budget, operations=None):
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

        def command(*args, capture=False):
            with subprocess.Popen([str(arg) for arg in args], cwd=directory, env=env, umask=0o077,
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
        plan_data = plan.build(style, words, meta, aspect="9:16", edit_dir=str(directory))
        operations = operations or []
        for operation in operations:
            apply_operation(plan_data, operation, directory, words)
        if operations:
            # The published plan must still carry exactly the effective state the job promised.
            if revision_detail(plan_data) != operations[-1]["detail"]:
                raise EditError("processing_failed")
        dump(directory / "plan.json", plan_data)
        findings = check.check_plan(plan_data, cuts=(), edit=str(directory))
        if any(f.get("level") == "FAIL" for f in findings):
            raise EditError("processing_failed")
        plan_sha = file_digest(directory / "plan.json")

        if self.renderer is not None:
            video = Path(self.renderer(directory, directory / "plan.json", env, remaining()))
        else:
            command(sys.executable, SCRIPTS / "edit.py", "render", str(directory),
                    "--plan", "plan.json")
            video = directory / "render.mp4"

        cut_sha = file_digest(cut_path)
        artifact = {"sha256": file_digest(video), "bytes": video.stat().st_size}
        if not 0 < artifact["bytes"] <= MAX_BYTES or abs(
                media_duration(video) - plan_data["durationInFrames"] / plan_data["fps"]) > 0.5:
            raise EditError("processing_failed")
        engine_sha, lock_sha = _engine_digest()
        ffmpeg = command("ffmpeg", "-version", capture=True).decode().splitlines()[0]
        ffprobe = command("ffprobe", "-version", capture=True).decode().splitlines()[0]
        sfx_state = "on" if plan_data.get("sfx") else "off"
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
            if self.renderer is not None else "cooked-edit.py-render",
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
            with self.edits.workspace() as temp:
                budget = max(0, job["expires"] - self.edits.store.clock()
                             - min(20, self.edits.store.lease_seconds / 4))
                data, video = self.engine.run(job, cut_path, cut_manifest, snapshot, Path(temp), budget,
                                              operations)
                if not self.edits.publish(job, data, video):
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
    parts = Composition.build(config)
    worker = Worker(parts.edits, Engine())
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
