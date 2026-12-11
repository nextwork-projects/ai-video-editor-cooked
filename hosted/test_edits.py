"""Styled-preview integration: immutable jobs, fences, provenance and a real FFmpeg render."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_edits")

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

from .access import Principal
from .admission import TEST_GRANT, GrantEvent
from .api.app import Composition
from .config import Config
from .cut_worker import Worker as CutWorker
from .cuts import CutError
from .edit_worker import Engine as EditEngine, Worker as EditWorker
from .edit_interpretation import PROMPT_SHA256, Decision, OpenAIInterpreter, interpreted_action
from .edits import (
    EditError, binding, canonical, detail_from_manifest, verification_receipt, validate_manifest,
)
from .projects import STAGE_CUT_REVIEW, STAGE_EDIT_REVIEW, STAGE_STYLING, ProjectError, StylePin
from .style_analysis import CaptionGuidance, PacingGuidance
from .test_cuts import FixtureEditorial, attach_fixture, fixture_engine, fixture_video
from .test_projects import observe_contention

HAS_FFMPEG = os.name != "nt" and shutil.which("ffmpeg") and shutil.which("ffprobe")
GUIDANCE = {"captions": CaptionGuidance(True, 70, 6.0, 3, 2, "sentence"),
            "pacing": PacingGuidance(4)}


def ffmpeg_renderer(directory, plan_path, env, remaining):
    """A real, playable 9:16 artifact without the optional Remotion/Node toolchain."""
    out = Path(directory) / "render.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(Path(directory) / "cut.mp4"),
         "-vf", "scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)],
        check=True, timeout=60, stdin=subprocess.DEVNULL, env={"PATH": env["PATH"]})
    return out


def synthetic_manifest(job, cut_sha="a" * 64, cut_bytes=10, video_sha="b" * 64, video_bytes=20):
    """A structurally valid worker projection for fence tests that do not need a render."""
    artifact = {"bytes": video_bytes, "sha256": video_sha}
    plan_sha = "c" * 64
    behavior = {"captions": "3 captions", "cards": "0 cards", "zooms": "1 zooms",
                "sfx": "on", "music": "off", "aspect": "9:16"}
    pin = json.loads(job["style_pin"])
    provenance = {
        "engine_commit": "cooked-pinned-style-edit", "engine_sha256": "d" * 64,
        "dependency_lock_sha256": "e" * 64, "runtime": "test runtime", "ffmpeg": "ffmpeg test",
        "ffprobe": "ffprobe test", "renderer": "synthetic", "plan_sha256": plan_sha,
        "style_id": pin["style_id"], "style_version": pin["version"],
        "guidance_digest": job["guidance_digest"], "instructions_digest": job["instructions_digest"],
        "cut_revision": job["cut_revision"], "cut_sha256": cut_sha, **behavior,
    }
    return {"binding": binding(job), "cut_revision": job["cut_revision"],
            "cut_sha256": cut_sha, "cut_bytes": cut_bytes, "plan_sha256": plan_sha,
            "style_id": pin["style_id"], "style_version": pin["version"],
            "guidance_digest": job["guidance_digest"], "instructions_digest": job["instructions_digest"],
            "video_s": 1.0, "provenance": provenance,
            "verification": verification_receipt(job, cut_sha, plan_sha, artifact),
            "artifact": artifact, **behavior}


class FixtureInterpreter:
    """Injected only in tests. Never selected from env or HTTP; records every prompt it receives."""

    name = "fixture"
    prompt_sha256 = PROMPT_SHA256

    def __init__(self, decisions):
        self.decisions = decisions
        self.calls = []

    def decide(self, text, facts, timeout):
        self.calls.append((text, facts))
        value = self.decisions(text, facts) if callable(self.decisions) else self.decisions.get(text)
        if value is None:
            raise AssertionError(f"no fixture decision for {text!r}")
        return value, self.name


def synthetic_revision_manifest(job, cut_sha="a" * 64, cut_bytes=10):
    """A structurally valid revision projection for fence tests that do not need a render."""
    operation = json.loads(job["operation"])
    detail = operation["detail"]
    behavior = {
        "captions": "0 captions" if not detail["captions"]["present"] else "3 captions",
        "cards": f"{detail['visuals']['cards']} cards",
        "zooms": f"{detail['visuals']['zooms']} zooms",
        "sfx": detail["sound"], "music": detail["music"], "aspect": "9:16",
    }
    data = synthetic_manifest(job, cut_sha=cut_sha, cut_bytes=cut_bytes)
    data.update(behavior)
    data["provenance"].update(behavior)
    data["provenance"].update({
        "interpreter_model": job["model"], "prompt_sha256": job["prompt_sha256"],
        "decision_digest": job["decision_digest"], "parent": job["parent"],
    })
    data.update({
        "parent": job["parent"], "target": job["target"],
        "request_digest": job["request_digest"], "operation": job["operation"],
        "decision_digest": job["decision_digest"], "model": job["model"],
        "prompt_sha256": job["prompt_sha256"], "applied_operations": job["applied_operations"],
        "detail": detail,
    })
    return data


class EditsTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        waitlist = self.directory / "waitlist.json"
        waitlist.write_text('["owner@example.invalid", "other@example.invalid"]', encoding="utf-8")
        self.parts = Composition.build(Config("development", self.directory, b"s" * 32,
                                              timedelta(minutes=15), waitlist))
        self.addCleanup(self.parts.close)
        now = datetime.now(timezone.utc)
        self.owner_account = self.parts.access.accounts.account_for("owner@example.invalid", now)
        self.other_account = self.parts.access.accounts.account_for("other@example.invalid", now)
        for i, account in enumerate((self.owner_account, self.other_account)):
            self.parts.admission.accept(GrantEvent(f"grant-{i}", TEST_GRANT, "development", account.id, now))
        self.owner = Principal(self.owner_account.id, self.owner_account.address, "owner-session", now)
        self.other = Principal(self.other_account.id, self.other_account.address, "other-session", now)
        self.project = self.parts.projects.claim(self.owner, "edit-creation").project
        self.edits = self.parts.edits
        self.store = self.edits.store
        self.now = 1000.0
        self.parts.cuts.store.clock = lambda: self.now
        self.store.clock = lambda: self.now

    def register_style(self, *, approved=True, version="1", account=None, style_id="style",
                       guidance=GUIDANCE):
        self.parts.style_catalog.add(account or self.project.account, self.project.program,
                                     style_id, version, guidance, approved=approved)

    def approved_cut(self, video):
        video = attach_fixture(self.parts, self.owner, self.project, video)
        self.project = video
        worker = CutWorker(self.parts.cuts, FixtureEditorial(), fixture_engine(self.directory))
        self.parts.cuts.request(self.owner, self.project.id)
        self.assertTrue(worker.run_once())
        status = self.parts.cuts.status(self.owner, self.project.id)
        self.assertEqual(status["state"], "completed")
        revision = status["review"]["id"]
        self.parts.cuts.approve(self.owner, self.project.id, revision)
        return revision

    def seed_cut(self, revision="a" * 32, approved=True):
        """A minimal immutable cut revision for domain and fence tests without FFmpeg."""
        self.parts.store.pin_setup_style(self.project.account, self.project.program,
                                         self.project.id, StylePin("style", "1"))
        with self.parts.cuts.videos.create("f" * 64) as stream:
            stream.write(b"cut-bytes")
        self.parts.cuts.videos.finalize("f" * 64)
        manifest = {"id": revision, "video_s": 1.0, "source_s": 1.0,
                    "tokens": [{"kind": "retained", "text": "Hello", "time": 0.1, "end": 0.4}],
                    "artifact": {"key": "f" * 64, "bytes": 9,
                                 "sha256": hashlib.sha256(b"cut-bytes").hexdigest()}}
        with self.parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, NULL, ?)",
                (revision, self.project.id, json.dumps(manifest)))
            if approved:
                connection.execute(
                    "INSERT INTO cut_approvals (id, project_id, revision, approved_at) VALUES (?, ?, ?, ?)",
                    ("b" * 32, self.project.id, revision, "1970-01-01T00:00:00Z"))
            connection.execute(
                "UPDATE projects SET stage = ?, cut_revision = ? WHERE id = ?",
                (STAGE_CUT_REVIEW, revision, self.project.id))
        return revision, manifest

    def start(self, revision):
        return self.edits.request(self.owner, self.project.id, revision)

    def state(self):
        return self.edits.status(self.owner, self.project.id)

    def use(self, decisions):
        interpreter = FixtureInterpreter(decisions)
        self.edits._interpreter = interpreter
        return interpreter

    def publish_preview(self, revision, *, guidance=None, **behavior):
        """Seed one published 4.1 preview without a render, for revision-boundary tests."""
        self.start(revision)
        job = self.store.claim()
        if guidance is not None:
            job["guidance"] = json.dumps(guidance, sort_keys=True)
            with self.parts.database.transaction() as connection:
                connection.execute("UPDATE edit_jobs SET guidance = ? WHERE id = ?",
                                   (job["guidance"], job["id"]))
        cut_sha = hashlib.sha256(b"cut-bytes").hexdigest()
        data = synthetic_manifest(job, cut_sha=cut_sha, cut_bytes=9)
        data.update(behavior)
        data["provenance"].update(behavior)
        key = "9" * 64
        data["artifact"] = {"bytes": 13, "sha256": hashlib.sha256(b"preview-bytes").hexdigest()}
        data["verification"] = verification_receipt(job, cut_sha, data["plan_sha256"],
                                                    data["artifact"])
        with self.edits.videos.create(key) as stream:
            stream.write(b"preview-bytes")
        self.edits.videos.finalize(key)
        published = {**data, "id": "d" * 32, "artifact": {**data["artifact"], "key": key}}
        self.assertTrue(self.store.publish(job, published))
        return published["id"]

    def reset_preview(self):
        self.edits.videos.remove("9" * 64)
        with self.parts.database.transaction() as connection:
            for table in ("edit_jobs", "edit_revisions", "edit_revision_turns"):
                connection.execute(f"DELETE FROM {table} WHERE project_id = ?", (self.project.id,))
            connection.execute(
                "UPDATE projects SET stage = 'cut_review', edit_revision = NULL WHERE id = ?",
                (self.project.id,))

    def publish_revision(self, job, manifest, cut_sha):
        artifact_bytes = b"revision-bytes"
        artifact = {"bytes": len(artifact_bytes), "sha256": hashlib.sha256(artifact_bytes).hexdigest()}
        data = {**manifest, "artifact": artifact,
                "verification": verification_receipt(job, cut_sha, manifest["plan_sha256"], artifact)}
        source = self.directory / "revision.mp4"
        source.write_bytes(artifact_bytes)
        self.assertTrue(self.edits.publish(job, data, source))
        return self.state()["review"]

    # --------------------------------------------------------------- matrix rows
    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_first_preview_provenance_playback_and_boundaries(self):
        revision = self.approved_cut(fixture_video(self.directory))
        self.register_style()
        job_id, replay = self.start(revision)
        self.assertFalse(replay)
        self.assertTrue(EditWorker(self.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        status = self.state()
        self.assertEqual(status["stage"], STAGE_EDIT_REVIEW)
        self.assertEqual(status["state"], "completed")
        preview = status["review"]
        self.assertIsNone(preview["approval"])
        self.assertEqual(preview["cut_revision"], revision)
        self.assertEqual(preview["style_version"], "1")
        self.assertEqual(preview["aspect"], "9:16")
        self.assertEqual(preview["provenance"]["style_id"], "style")
        self.assertEqual(preview["provenance"]["cut_revision"], revision)
        self.assertIn("captions", preview["provenance"])
        scope = (self.project.account, self.project.program, self.project.id)
        stored = self.store.revision(scope, preview["id"])
        self.assertEqual(len(stored["artifact"]["key"]), 64)
        stream, size = self.edits.playback(self.owner, self.project.id,
                                           preview["id"], preview["playback"])
        with stream:
            self.assertEqual(len(stream.read(4)), 4)
        self.assertGreater(size, 0)
        self.assertEqual(self.parts.projects.open(self.owner, self.project.id).edit_revision,
                         preview["id"])
        self.assertEqual(self.parts.store.snapshot(self.owner.account)["masters_consumed"], 0)
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM master_consumptions").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM cut_approvals").fetchone()[0], 1)
        self.assertEqual(len(self.parts.style_catalog._entries), 1)
        self.assertEqual(len(job_id), 32)

    def test_unapproved_and_superseded_cut_are_refused(self):
        self.seed_cut(approved=False)
        self.register_style()
        with self.assertRaises(EditError) as caught:
            self.start("a" * 32)
        self.assertEqual(caught.exception.code, "cut_not_approved")
        self.assertIsNone(self.store.claim())
        with self.parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_approvals (id, project_id, revision, approved_at) VALUES (?, ?, ?, ?)",
                ("b" * 32, self.project.id, "a" * 32, "1970-01-01T00:00:00Z"))
        newer = "c" * 32
        with self.parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, NULL, ?)",
                (newer, self.project.id, "{}"))
            connection.execute("UPDATE projects SET cut_revision = ? WHERE id = ?",
                               (newer, self.project.id))
        with self.assertRaises(EditError) as caught:
            self.start("a" * 32)
        self.assertEqual(caught.exception.code, "stale_revision")
        self.assertEqual(self.state()["stage"], STAGE_CUT_REVIEW)
        self.assertIsNone(self.store.claim())

    def test_style_pin_approval_version_and_ownership_fail_closed(self):
        revision, _ = self.seed_cut()
        cases = [
            ({}, "style_not_selected"),
            ({"approved": False}, "style_not_approved"),
            ({"version": "2"}, "style_stale_version"),
            ({"account": self.other_account.id}, "style_foreign"),
        ]
        for options, code in cases:
            with self.subTest(code=code):
                self.parts.style_catalog._entries.clear()
                with self.parts.database.transaction() as connection:
                    connection.execute("DELETE FROM named_styles")
                if code != "style_not_selected":
                    self.register_style(**options)
                with self.assertRaises(EditError) as caught:
                    self.start(revision)
                self.assertEqual(caught.exception.code, code)
                self.assertIn("style", (caught.exception.guidance or "").lower())
                self.assertIsNone(self.store.claim())
        self.parts.style_catalog._entries.clear()
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET style_pin = NULL WHERE id = ?", (self.project.id,))
        with self.assertRaises(EditError) as caught:
            self.start(revision)
        self.assertEqual(caught.exception.code, "style_not_selected")
        self.assertIsNone(self.store.claim())

    def test_duplicate_start_replays_identical_active_job(self):
        revision, _ = self.seed_cut()
        self.register_style()
        first, replay = self.start(revision)
        self.assertFalse(replay)
        second, replay = self.start(revision)
        self.assertEqual((second, replay), (first, True))
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute(
                "SELECT count(*) FROM edit_jobs WHERE project_id = ?", (self.project.id,)).fetchone()[0], 1)
        job = self.store.claim()
        self.assertEqual(job["id"], first)
        self.assertEqual(self.start(revision), (first, True))
        # The durable catalog refuses changing content under an immutable existing version.
        with self.assertRaisesRegex(ValueError, "immutable style version"):
            self.register_style(guidance={"captions": CaptionGuidance(False)})
        self.assertEqual(self.start(revision), (first, True))

    def test_stale_tampered_expired_and_deleted_results_are_fenced(self):
        revision, _ = self.seed_cut()
        self.register_style()
        self.start(revision)
        job = self.store.claim()
        manifest = synthetic_manifest(job, cut_sha="a" * 64)
        self.assertFalse(self.edits.publish({**job, "account": "other"}, manifest, Path("absent")))
        self.assertFalse(self.edits.publish({**job, "lease": "stale"}, manifest, Path("absent")))
        for tampered in (
                {**manifest, "binding": {**manifest["binding"], "attempt": 99}},
                {**manifest, "cut_sha256": "f" * 64},
                {**manifest, "provenance": {}},
                {**manifest, "verification": {}}):
            with self.assertRaises(EditError) as caught:
                self.edits.publish(job, tampered, Path("absent"))
            self.assertEqual(caught.exception.code, "processing_failed")
        self.assertIsNone(self.state()["review"])
        self.assertEqual(self.state()["stage"], STAGE_STYLING)
        self.now += self.store.lease_seconds
        self.assertFalse(self.edits.publish(job, manifest, Path("absent")))
        preview = self.parts.projects.delete_confirmation(self.owner, self.project.id)
        self.assertEqual(self.parts.projects.delete_project(self.owner, preview).outcome, "deleted")
        self.assertFalse(self.edits.publish(job, manifest, Path("absent")))
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_jobs").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_revisions").fetchone()[0], 0)

    def test_worker_failure_queue_expiry_and_retry_bounds(self):
        revision, _ = self.seed_cut()
        self.register_style()
        first, replay = self.start(revision)
        self.assertFalse(replay)
        self.assertTrue(EditWorker(self.edits, None).run_once())
        self.assertEqual(self.state()["state"], "failed")
        self.assertEqual(self.state()["stage"], STAGE_CUT_REVIEW)
        self.assertTrue(self.state()["can_start"])
        second, replay = self.start(revision)
        self.assertFalse(replay)
        self.assertNotEqual(second, first)
        self.now += self.store.queue_seconds
        self.assertEqual(self.state()["state"], "failed")
        self.assertIn("No worker picked up", self.state()["error"])
        self.assertIsNone(self.store.claim())

    def test_deleted_subject_leaves_allowance_and_style_unchanged(self):
        revision, _ = self.seed_cut()
        self.register_style()
        self.start(revision)
        job = self.store.claim()
        before = self.parts.store.snapshot(self.owner.account)
        preview = self.parts.projects.delete_confirmation(self.owner, self.project.id)
        self.parts.projects.delete_project(self.owner, preview)
        self.assertFalse(self.edits.publish(job, synthetic_manifest(job), Path("absent")))
        self.assertEqual(self.parts.store.snapshot(self.owner.account)["masters_consumed"],
                         before["masters_consumed"])
        self.assertEqual(len(self.parts.style_catalog._entries), 1)

    def test_media_grants_are_scoped_expiring_and_revision_bound(self):
        revision, _ = self.seed_cut()
        self.register_style()
        self.start(revision)
        job = self.store.claim()
        key = "9" * 64
        with self.edits.videos.create(key) as stream:
            stream.write(b"preview-bytes")
        self.edits.videos.finalize(key)
        data = synthetic_manifest(job, cut_sha="a" * 64)
        data["artifact"] = {"bytes": 13, "sha256": hashlib.sha256(b"preview-bytes").hexdigest()}
        data["verification"] = verification_receipt(job, data["cut_sha256"], data["plan_sha256"],
                                                     data["artifact"])
        self.assertTrue(self.store.publish(job, {**data, "id": "d" * 32,
                                                  "artifact": {**data["artifact"], "key": key}}))
        preview = self.state()["review"]
        with self.assertRaises(ProjectError):
            self.edits.playback_manifest(self.other, self.project.id,
                                         preview["id"], preview["playback"])
        for rev, grant in (("e" * 32, preview["playback"]),
                           (preview["id"], "bad.grant")):
            with self.assertRaises(EditError) as caught:
                self.edits.playback_manifest(self.owner, self.project.id, rev, grant)
            self.assertEqual(caught.exception.code, "not_found")
        self.now += 601
        with self.assertRaises(EditError) as caught:
            self.edits.playback_manifest(self.owner, self.project.id, preview["id"], preview["playback"])
        self.assertEqual(caught.exception.code, "playback_expired")

    def test_start_serializes_with_cut_publication_and_deletion(self):
        revision, _ = self.seed_cut()
        self.register_style()
        waiting = observe_contention(self.parts.database)
        inside, release = Event(), Event()

        def pause(*_):
            inside.set()
            if not release.wait(5):
                raise RuntimeError("test did not release the transaction")

        def start():
            with patch.object(self.edits, "_cut_media", side_effect=pause):
                return self.start(revision)

        def publish_cut():
            with self.parts.database.transaction() as connection:
                connection.execute(
                    "UPDATE projects SET cut_revision = ? WHERE id = ?", ("f" * 32, self.project.id))

        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(start)
            self.assertTrue(inside.wait(5))
            second = pool.submit(publish_cut)
            self.assertTrue(waiting.wait(5), "cut publication did not wait on the start transaction")
            release.set()
            started, published = first.result(timeout=5), second.result(timeout=5)
        self.assertTrue(started[0])
        self.assertIsNone(published)
        job = self.store.claim()
        self.assertFalse(self.edits.publish(job, synthetic_manifest(job), Path("absent")))
        self.assertIsNone(self.state()["review"])

        # Reverse ordering: hold the database lock while a start waits, then let it commit against
        # the already-deleted subject and confirm it cannot publish.
        preview = self.parts.projects.delete_confirmation(self.owner, self.project.id)
        lock = self.parts.database._lock
        with ThreadPoolExecutor(1) as pool:
            lock.__enter__()
            try:
                waiting_start = pool.submit(self.start, "a" * 32)
                time.sleep(0.05)
                self.assertFalse(waiting_start.done())
            finally:
                lock.__exit__(None, None, None)
            with self.assertRaises(EditError):
                waiting_start.result(timeout=5)
        self.assertEqual(self.parts.projects.delete_project(self.owner, preview).outcome, "deleted")

    def test_expired_running_job_is_requeued_not_failed_early(self):
        revision, _ = self.seed_cut()
        self.register_style()
        self.start(revision)
        job = self.store.claim()
        self.now += self.store.lease_seconds
        status = self.state()
        self.assertEqual(status["state"], "queued")
        self.assertFalse(status["can_start"])
        retried = self.store.claim()
        self.assertIsNotNone(retried)
        self.assertEqual(retried["attempt"], 2)
        self.now += self.store.queue_seconds
        status = self.state()
        self.assertEqual(status["state"], "failed")
        self.assertIsNotNone(status["error"])
        self.assertEqual(status["stage"], STAGE_CUT_REVIEW)
        self.assertTrue(status["can_start"])

    def test_preview_from_superseded_cut_is_marked_stale(self):
        revision, _ = self.seed_cut()
        self.register_style()
        self.start(revision)
        job = self.store.claim()
        key = "9" * 64
        with self.edits.videos.create(key) as stream:
            stream.write(b"preview-bytes")
        self.edits.videos.finalize(key)
        data = synthetic_manifest(job, cut_sha="a" * 64)
        data["artifact"] = {"bytes": 13, "sha256": hashlib.sha256(b"preview-bytes").hexdigest()}
        data["verification"] = verification_receipt(job, data["cut_sha256"], data["plan_sha256"],
                                                     data["artifact"])
        self.assertTrue(self.store.publish(job, {**data, "id": "d" * 32,
                                                  "artifact": {**data["artifact"], "key": key}}))
        self.assertFalse(self.state()["review"]["stale"])
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET cut_revision = ? WHERE id = ?", ("e" * 32, self.project.id))
        status = self.state()
        self.assertTrue(status["review"]["stale"])
        self.assertEqual(status["review"]["cut_revision"], revision)

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_real_worker_fences_superseded_cut_and_publishes_valid_result(self):
        revision = self.approved_cut(fixture_video(self.directory))
        self.register_style()
        self.start(revision)
        job = self.store.claim()
        snapshot = {"style_id": "style", "version": "1", "guidance": GUIDANCE,
                    "instructions": None, "guidance_digest": job["guidance_digest"],
                    "instructions_digest": job["instructions_digest"]}
        cut_path = self.edits._cut_media((job["account"], job["program"], job["project_id"]), revision)
        with self.edits.workspace() as temp:
            data, video = EditEngine(renderer=ffmpeg_renderer).run(
                job, cut_path, json.loads(job["cut_manifest"]), snapshot, Path(temp), 60)
            self.assertTrue(validate_manifest(job, data))
            applied = json.loads((Path(temp) / "style.json").read_text(encoding="utf-8"))
            plan = json.loads((Path(temp) / "plan.json").read_text(encoding="utf-8"))
            cap = GUIDANCE["captions"]
            self.assertEqual(applied["captions"]["words_per_caption"], cap.words_per_caption)
            self.assertEqual(applied["captions"]["case"], cap.case)
            self.assertEqual(applied["cards"]["per_min"], GUIDANCE["pacing"].cuts_per_min)
            self.assertEqual(plan["captions"]["style"]["words_per_caption"], cap.words_per_caption)
            self.assertEqual(plan["captions"]["style"]["case"], cap.case)
            self.assertEqual(plan["captions"]["style"]["y_pct"], cap.y_pct)
            with self.parts.database.transaction() as connection:
                connection.execute("UPDATE projects SET cut_revision = NULL WHERE id = ?",
                                   (self.project.id,))
            self.assertFalse(self.edits.publish(job, data, video))
            self.assertIsNone(self.state()["review"])
            with self.parts.database.transaction() as connection:
                connection.execute("UPDATE projects SET cut_revision = ? WHERE id = ?",
                                   (revision, self.project.id))
            self.assertTrue(self.edits.publish(job, data, video))
        self.assertEqual(self.state()["stage"], STAGE_EDIT_REVIEW)
        self.assertIsNotNone(self.state()["review"])

    # ----------------------------------------------------------- revision matrix
    def test_interpreter_validates_only_closed_decisions(self):
        valid = interpreted_action({"action": "sfx_off"})
        self.assertEqual((valid.kind, valid.action), ("action", "sfx_off"))
        self.assertEqual(len(valid.digest), 64)
        self.assertEqual(interpreted_action({"clarify": "Which aspect?"}).kind, "clarify")
        self.assertEqual(interpreted_action({"decline": "Not available."}).kind, "decline")
        for bad in ({}, [], {"action": "change_voice"}, {"action": "sfx_off", "target": "sound"},
                    {"clarify": ""}, {"decline": 5}, {"action": "sfx_off", "extra": 1}):
            with self.subTest(bad=bad):
                with self.assertRaises(EditError) as caught:
                    interpreted_action(bad)
                self.assertEqual(caught.exception.code, "provider_decision_invalid")

    def test_openai_interpreter_env_gates_and_decide_envelope(self):
        env = {"KEMBAR_EDIT_INTERPRETER_PROVIDER": "openai",
               "KEMBAR_EDIT_INTERPRETER_MODEL": "gpt-test",
               "KEMBAR_EDIT_OPENAI_API_KEY": "sk-test-key"}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(EditError) as caught:
                OpenAIInterpreter.from_env()
            self.assertEqual(caught.exception.code, "interpretation_unavailable")
        with patch.dict(os.environ, {**env, "KEMBAR_EDIT_ALLOW_REVISION_EGRESS": "yes"}, clear=True):
            provider = OpenAIInterpreter.from_env()
        self.assertEqual(provider.model, "gpt-test")

        def envelope(*, model="gpt-test", finish="stop", refusal=None,
                     content=None):
            return {"choices": [{"finish_reason": finish,
                                 "message": {"content": json.dumps(content or {"action": "sfx_off"}),
                                             "refusal": refusal}}], "model": model}

        def transport(value, code=0):
            return SimpleNamespace(returncode=code, stdout=json.dumps(value).encode())

        with patch("hosted.edit_interpretation.subprocess.run",
                   return_value=transport(envelope())):
            self.assertEqual(provider.decide("matikan efek suara", {}, 5),
                             ({"action": "sfx_off"}, "gpt-test"))
        for bad in (envelope(refusal="no"), envelope(finish="length"), envelope(model="gpt-other")):
            with self.subTest(bad=bad):
                with patch("hosted.edit_interpretation.subprocess.run",
                           return_value=transport(bad)):
                    with self.assertRaises(EditError) as caught:
                        provider.decide("matikan efek suara", {}, 5)
                    self.assertEqual(caught.exception.code, "provider_decision_invalid")
        with patch("hosted.edit_interpretation.subprocess.run", return_value=transport({}, code=2)):
            with self.assertRaises(EditError) as caught:
                provider.decide("matikan efek suara", {}, 5)
            self.assertEqual(caught.exception.code, "provider_decision_invalid")

    def test_consent_and_availability_refuse_before_any_egress(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        interpreter = self.use({"matikan efek suara": {"action": "sfx_off"}})
        with self.assertRaises(EditError) as caught:
            self.edits.revise(self.owner, self.project.id, preview, "matikan efek suara", False)
        self.assertEqual(caught.exception.code, "revision_egress_not_consented")
        self.edits._interpreter = None
        with self.assertRaises(EditError) as caught:
            self.edits.revise(self.owner, self.project.id, preview, "matikan efek suara", True)
        self.assertEqual(caught.exception.code, "interpretation_unavailable")
        self.assertEqual(interpreter.calls, [])
        self.assertIsNone(self.store.claim())
        self.assertEqual(self.state()["review"]["id"], preview)

    def test_clarify_decline_and_invalid_decisions_change_nothing(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        self.use({
            "make it better": {"clarify": "Which aspect should change?"},
            "change the speaker's voice": {"decline": "I cannot change the speaker's voice."},
            "captions and music": {"action": "sfx_off", "target": "sound"},
        })
        for text, code in (("make it better", "needs_clarification"),
                           ("change the speaker's voice", "unsupported_revision"),
                           ("captions and music", "provider_decision_invalid")):
            with self.subTest(text=text):
                with self.assertRaises(EditError) as caught:
                    self.edits.revise(self.owner, self.project.id, preview, text, True)
                self.assertEqual(caught.exception.code, code)
                self.assertTrue(caught.exception.guidance)
                self.assertEqual(self.state()["review"]["id"], preview)
                self.assertIsNone(self.store.claim())
        turns = self.state()["conversation"]
        self.assertEqual([turn["kind"] for turn in turns], ["clarification", "decline"])
        self.assertEqual(turns[0]["message"], "Which aspect should change?")
        self.assertEqual(turns[0]["request"], "make it better")
        self.assertEqual(turns[0]["model"], "fixture")
        self.assertEqual(len(turns[0]["decision_digest"]), 64)

    def test_no_change_records_a_turn_and_queues_nothing(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision, sfx="off")
        self.use({"matikan efek suara": {"action": "sfx_off"}})
        with self.assertRaises(EditError) as caught:
            self.edits.revise(self.owner, self.project.id, preview, "matikan efek suara", True)
        self.assertEqual(caught.exception.code, "no_change")
        self.assertEqual([turn["kind"] for turn in self.state()["conversation"]], ["no_change"])
        self.assertIsNone(self.store.claim())
        self.assertEqual(self.state()["review"]["id"], preview)

    def test_future_preference_hint_stays_project_local(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision, sfx="on")
        original_pin = self.parts.projects.open(self.owner, self.project.id).style_pin
        self.use({"make all my videos look like this": {"action": "caption_size_up"}})
        self.edits.revise(self.owner, self.project.id, preview,
                          "make all my videos look like this", True)
        job = self.store.claim()
        self.assertEqual(job["target"], "captions")
        self.assertEqual(self.parts.projects.open(self.owner, self.project.id).style_pin, original_pin)
        self.assertEqual(len(self.parts.style_catalog._entries), 1)
        self.assertEqual(self.parts.store.snapshot(self.owner.account)["masters_consumed"], 0)

    def test_overlay_batch_uses_final_positions_and_replays_in_any_order(self):
        from .editor_timeline import timeline_from_plan
        from .edit_worker import apply_operation

        cut, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(cut)
        plan = {"durationInFrames": 300, "fps": 30, "captions": {"chunks": []},
                "cards": [{"start": 0, "end": 2, "box": [20, 15, 60, 20], "trigger_word": "first"},
                          {"start": 2, "end": 4, "box": [20, 15, 60, 20], "trigger_word": "second"}]}
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE edit_revisions SET editor_timeline=? WHERE id=?",
                               (json.dumps(timeline_from_plan(plan)), preview))
        first = {"index": 0, "width": 60, "top": 16, "start": 2, "end": 4}
        second = {"index": 1, "width": 50, "top": 18, "center": 40, "start": 0, "end": 2}
        with self.assertRaises(EditError) as error:
            self.edits.overlays(self.owner, self.project.id, preview, [first])
        self.assertEqual(error.exception.code, "overlay_overlap")
        self.assertIsNone(self.store.claim())
        job_id, replay = self.edits.overlays(self.owner, self.project.id, preview, [first, second])
        self.assertFalse(replay)
        self.assertEqual(self.edits.overlays(self.owner, self.project.id, preview, [second, first]),
                         (job_id, True))
        job = self.store.claim()
        apply_operation(plan, json.loads(job["operation"]), self.directory, [])
        self.assertEqual([(card["start"], card["end"], card["box"][1]) for card in plan["cards"]],
                         [(2, 4, 16), (0, 2, 18)])
        self.assertEqual(plan["cards"][1]["box"][0], 15)

    def test_footage_actions_validate_and_replay_against_the_visible_revision(self):
        from .editor_timeline import timeline_from_plan

        cut, manifest = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(cut)
        plan = {"durationInFrames": 300, "fps": 30, "captions": {"chunks": []}, "cards": []}
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE cut_revisions SET manifest=? WHERE id=?",
                               (json.dumps({**manifest, "timeline": [[0, 4], [10, 16]]}), cut))
            connection.execute("UPDATE edit_revisions SET editor_timeline=? WHERE id=?",
                               (json.dumps(timeline_from_plan(plan)), preview))
        self.assertEqual(self.edits.timeline(self.owner, self.project.id, preview)["timeline"]["footage"]["clips"],
                         [{"start": 0, "end": 4, "in": 0}, {"start": 4, "end": 10, "in": 4}])
        with patch("hosted.editor_preview.composition", return_value={"plan": plan}):
            for invalid in ({"op": "split", "index": 0, "time": 4},
                            {"op": "trim", "index": 1, "edge": "start", "by": -1},
                            {"op": "remove", "index": 9}):
                with self.assertRaises(EditError) as caught:
                    self.edits.editor_options(self.owner, self.project.id, preview, "editor_clip", invalid)
                self.assertEqual(caught.exception.code, "editor_option_invalid")
            self.assertIsNone(self.store.claim())
            values = {"op": "split", "index": 1, "time": 5}
            args = (self.owner, self.project.id, preview, "editor_clip", values)
            job_id, replay = self.edits.editor_options(*args)
            self.assertFalse(replay)
            self.assertEqual(self.edits.editor_options(*args), (job_id, True))
            self.assertEqual(json.loads(self.store.claim()["operation"])["guidance"], values)

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_scene_edits_project_the_same_footage_and_layer_times_for_playback(self):
        from .editor_scene import build_scene
        from .editor_timeline import timeline_from_plan

        directory = self.directory
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=s=180x320:r=30:d=2", str(directory / "cut.mp4")], check=True)
        plan = {"video": "cut.mp4", "width": 180, "height": 320, "fps": 30, "durationInFrames": 60,
                "cards": [], "captions": {"chunks": [
                    {"start": .6, "end": .9, "words": [{"text": "removed", "start": .65, "end": .87}]},
                    {"start": 1.1, "end": 1.4, "words": [{"text": "kept", "start": 1.15, "end": 1.37}]},
                ]}}
        ops = [{"action": "editor_clip", "guidance": {"op": "split", "index": 0, "time": .5}},
               {"action": "editor_clip", "guidance": {"op": "remove", "index": 1}},
               {"action": "editor_text", "guidance": {"text": "Manual edit", "look": "outline",
                                                    "time": .6, "duration": .5, "size_pct": 7, "y_pct": 40}},
               {"action": "editor_clip", "guidance": {"op": "trim", "index": 1, "edge": "end", "by": -.2}}]
        plan["hostedScene"] = build_scene(directory, plan, {"timeline": [[0, 1], [2, 3]]}, ops)
        timeline = timeline_from_plan(plan)
        self.assertEqual(timeline["footage"]["clips"],
                         [{"start": 0, "end": .5, "in": 0}, {"start": .5, "end": 1.3, "in": 1}])
        self.assertEqual(timeline["duration"], 1.3)
        self.assertEqual(timeline["lanes"]["text"], [{"start": .6, "end": 1.1, "label": "Manual edit"}])
        self.assertEqual([caption["label"] for caption in timeline["lanes"]["captions"]], ["kept"])
        self.assertAlmostEqual(timeline["lanes"]["captions"][0]["start"], .6)

    def test_supported_revision_replays_fences_and_publishes_a_parent_link(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision, sfx="on")
        self.use({"matikan efek suara": {"action": "sfx_off"}})
        first, replay = self.edits.revise(self.owner, self.project.id, preview,
                                         "matikan efek suara", True)
        self.assertFalse(replay)
        self.assertEqual(self.edits.revise(self.owner, self.project.id, preview,
                                           "matikan efek suara", True), (first, True))
        status = self.state()
        self.assertFalse(status["can_revise"])
        self.assertEqual(status["review"]["id"], preview)
        self.assertEqual([turn["kind"] for turn in status["conversation"]], ["revision"])
        with self.assertRaises(EditError) as caught:
            self.edits.revise(self.owner, self.project.id, "0" * 32, "matikan efek suara", True)
        self.assertEqual(caught.exception.code, "stale_revision")
        with self.assertRaises(ProjectError):
            self.edits.revise(self.other, self.project.id, preview, "matikan efek suara", True)

        job = self.store.claim()
        self.assertEqual(job["parent"], preview)
        self.assertEqual(self.edits.revise(self.owner, self.project.id, preview,
                                           "matikan efek suara", True), (first, True))
        self.assertEqual(job["target"], "sound")
        self.assertEqual(job["decision_digest"], interpreted_action({"action": "sfx_off"}).digest)
        self.assertEqual(job["model"], "fixture")
        self.assertEqual(job["prompt_sha256"], PROMPT_SHA256)
        valid = synthetic_revision_manifest(
            job, cut_sha=hashlib.sha256(b"cut-bytes").hexdigest(), cut_bytes=9)
        self.assertTrue(validate_manifest(job, valid))
        for tampered in (
                {**valid, "decision_digest": "0" * 64},
                {**valid, "target": "music"},
                {**valid, "detail": {**valid["detail"], "sound": "on"}},
                {**valid, "binding": {**valid["binding"], "decision_digest": "0" * 64}},
                {**valid, "provenance": {}}):
            with self.subTest(tampered=tampered):
                with self.assertRaises(EditError) as caught:
                    self.edits.publish(job, tampered, Path("absent"))
                self.assertEqual(caught.exception.code, "processing_failed")

        artifact_bytes = b"new-preview-bytes"
        artifact = {"bytes": len(artifact_bytes), "sha256": hashlib.sha256(artifact_bytes).hexdigest()}
        cut_sha = hashlib.sha256(b"cut-bytes").hexdigest()
        response = {**valid, "artifact": artifact,
                    "verification": verification_receipt(job, cut_sha, valid["plan_sha256"], artifact)}
        source = self.directory / "revision.mp4"
        source.write_bytes(artifact_bytes)
        self.assertTrue(self.edits.publish(job, response, source))
        after = self.state()["review"]
        self.assertNotEqual(after["id"], preview)
        self.assertEqual(after["parent"], preview)
        self.assertEqual(after["target"], "sound")
        self.assertEqual(after["sfx"], "off")
        self.assertEqual(after["model"], "fixture")
        self.assertEqual(after["provenance"]["interpreter_model"], "fixture")
        self.assertIsNone(after["approval"])
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute(
                "SELECT parent FROM edit_revisions WHERE id = ?", (after["id"],)).fetchone()[0], preview)
            self.assertEqual(connection.execute(
                "SELECT count(*) FROM edit_revision_turns WHERE project_id = ?",
                (self.project.id,)).fetchone()[0], 1)

    def test_hidden_captions_and_empty_cards_refuse_before_queueing(self):
        revision, _ = self.seed_cut()
        self.register_style()
        hidden = self.publish_preview(revision, guidance={"captions": {"present": False}},
                                      captions="0 captions")
        self.use({"make the captions bigger": {"action": "caption_size_up"}})
        with self.assertRaises(EditError) as caught:
            self.edits.revise(self.owner, self.project.id, hidden,
                              "make the captions bigger", True)
        self.assertEqual(caught.exception.code, "unsupported_revision")
        self.assertIsNone(self.store.claim())

        self.reset_preview()
        empty = self.publish_preview(revision, cards="0 cards")
        self.use({"more cards": {"action": "cards_more"}})
        with self.assertRaises(EditError) as caught:
            self.edits.revise(self.owner, self.project.id, empty, "more cards", True)
        self.assertEqual(caught.exception.code, "no_change")
        self.assertIsNone(self.store.claim())

    def test_stills_approval_gates_the_render_phase(self):
        revision, _ = self.seed_cut()
        self.register_style()
        job_id, replayed = self.edits.request(self.owner, self.project.id, revision)
        self.assertFalse(replayed)
        job = self.store.claim()
        self.assertEqual(job["id"], job_id)
        self.assertEqual(job["phase"], "stills")
        self.assertTrue(self.store.mark_stills_ready(
            job, {"archive": {"key": "a" * 64, "bytes": 1, "sha256": "b" * 64},
                  "sheet": {"key": "c" * 64, "bytes": 1, "sha256": "d" * 64}}))
        self.assertIsNone(self.store.claim())  # awaiting approval is not claimable
        status = self.edits.status(self.owner, self.project.id)
        self.assertEqual(status["state"], "stills_ready")
        self.assertTrue(status["can_approve_stills"])
        self.assertEqual(status["stills"]["job_id"], job_id)
        self.assertEqual(self.edits.approve_stills(self.owner, self.project.id, revision), job_id)
        job = self.store.claim()
        self.assertEqual(job["id"], job_id)
        self.assertEqual(job["phase"], "render")
        self.assertEqual(job["attempt"], 1)  # stills phase did not spend a retry

    def test_visual_consent_is_opt_in_and_part_of_active_job_identity(self):
        revision, _ = self.seed_cut()
        self.register_style()
        env = {"KEMBAR_EDIT_ALLOW_TRANSCRIPT_EGRESS": "no", "KEMBAR_EDIT_VISUAL_MODEL": "mock-model",
               "KEMBAR_EDIT_VISUAL_BASE_URL": "https://visuals.example/v1"}
        with patch.dict(os.environ, env):
            with self.assertRaises(EditError) as caught:
                self.edits.request(self.owner, self.project.id, revision, True)
            self.assertEqual(caught.exception.code, "visual_prep_unavailable")
        env["KEMBAR_EDIT_ALLOW_TRANSCRIPT_EGRESS"] = "yes"
        with patch.dict(os.environ, env):
            job_id, _ = self.edits.request(self.owner, self.project.id, revision, True)
            self.assertEqual(self.edits.request(self.owner, self.project.id, revision, True), (job_id, True))
            with self.assertRaises(EditError) as caught:
                self.start(revision)
            self.assertEqual(caught.exception.code, "edit_in_progress")
        job = self.store.claim()
        self.assertEqual(job["visual_consent"], 1)
        self.assertEqual(job["visual_endpoint"], "https://visuals.example/v1")
        recipe = [{"kind": "anim", "type": "notes", "word": "then", "nth": 1}]
        self.assertTrue(self.store.mark_stills_ready(job, {}, recipe))
        self.edits.approve_stills(self.owner, self.project.id, revision)
        self.assertEqual(json.loads(self.store.claim()["visual_recipe"]), recipe)

    def test_stills_rejection_fails_the_job_for_a_fresh_start(self):
        revision, _ = self.seed_cut()
        self.register_style()
        job_id, _ = self.edits.request(self.owner, self.project.id, revision)
        job = self.store.claim()
        self.assertTrue(self.store.mark_stills_ready(
            job, {"archive": {"key": "a" * 64, "bytes": 1, "sha256": "b" * 64},
                  "sheet": {"key": "c" * 64, "bytes": 1, "sha256": "d" * 64}}))
        self.assertEqual(self.edits.reject_stills(self.owner, self.project.id, revision), job_id)
        status = self.edits.status(self.owner, self.project.id)
        self.assertEqual(status["state"], "failed")
        self.assertTrue(status["can_start"])
        with self.assertRaises(EditError) as caught:
            self.edits.approve_stills(self.owner, self.project.id, revision)
        self.assertEqual(caught.exception.code, "stills_not_ready")

    def test_every_supported_action_publishes_its_named_detail(self):
        revision, _ = self.seed_cut()
        self.register_style()
        base = {"captions": "3 captions", "cards": "2 cards", "zooms": "2 zooms",
                "sfx": "off", "music": "on"}
        cases = (
            ("zoom_off", {"action": "zoom_off"}, ("zooms", 0), {}),
            ("cards_fewer", {"action": "cards_fewer"}, ("cards", 1), {}),
            ("captions_hide", {"action": "captions_hide"}, ("present", False), {}),
            ("caption_words_down", {"action": "caption_words_down"}, ("words_per_caption", 2), {}),
            ("music_off", {"action": "music_off"}, ("music", "off"), {}),
            ("sfx_on", {"action": "sfx_on"}, ("sound", "on"), {}),
        )
        cut_sha = hashlib.sha256(b"cut-bytes").hexdigest()
        for action, decision, (field, value), counters in cases:
            with self.subTest(action=action):
                self.reset_preview()
                preview = self.publish_preview(revision, **base)
                self.use({"request": decision})
                self.assertFalse(self.edits.revise(self.owner, self.project.id, preview,
                                                   "request", True)[1])
                job = self.store.claim()
                detail = json.loads(job["operation"])["detail"]
                if action == "zoom_off":
                    self.assertEqual(detail["visuals"]["zooms"], value)
                elif action == "cards_fewer":
                    self.assertEqual(detail["visuals"]["cards"], value)
                elif action in ("captions_hide", "caption_words_down"):
                    self.assertEqual(detail["captions"][field], value)
                elif action == "music_off":
                    self.assertEqual(detail["music"], value)
                else:
                    self.assertEqual(detail["sound"], value)
                manifest = synthetic_revision_manifest(job, cut_sha=cut_sha, cut_bytes=9)
                self.assertTrue(validate_manifest(job, manifest))
                self.assertEqual(manifest["cards"], f"{detail['visuals']['cards']} cards")
                self.assertEqual(manifest["zooms"], f"{detail['visuals']['zooms']} zooms")
                self.assertEqual(manifest["sfx"], detail["sound"])
                self.assertEqual(manifest["music"], detail["music"])
                self.assertEqual(manifest["captions"] == "0 captions",
                                 not detail["captions"]["present"])
                for key, expected in counters.items():
                    self.assertEqual(manifest[key], expected)
                after = self.publish_revision(job, manifest, cut_sha)
                self.assertEqual(after["parent"], preview)
                self.assertEqual(after["target"], json.loads(job["operation"])["target"])
                self.assertEqual(after["detail"], detail)
                self.assertEqual(after["captions"], manifest["captions"])
                self.assertEqual(after["cards"], manifest["cards"])
                self.assertEqual(after["zooms"], manifest["zooms"])
                self.assertEqual(after["sfx"], manifest["sfx"])
                self.assertEqual(after["music"], manifest["music"])

    def test_failed_and_expired_revision_jobs_keep_the_previous_preview(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        approval = self.edits.approve(self.owner, self.project.id, preview)
        self.use({"matikan efek suara": {"action": "sfx_off"}})
        self.edits.revise(self.owner, self.project.id, preview, "matikan efek suara", True)
        self.assertTrue(EditWorker(self.edits, None).run_once())
        status = self.state()
        self.assertEqual(status["stage"], STAGE_EDIT_REVIEW)
        self.assertTrue(status["can_revise"])
        self.assertEqual(status["review"]["id"], preview)
        self.assertEqual(status["review"]["approval"], approval)
        self.assertTrue(status["approval_usable"])
        self.assertIsNone(self.store.claim())

        # Exhausted running attempts also restore the exact previously accepted identity.
        self.edits.revise(self.owner, self.project.id, preview, "matikan efek suara", True)
        for attempt in range(self.store.max_attempts):
            job = self.store.claim()
            self.assertEqual(job["attempt"], attempt + 1)
            self.now = job["expires"]
        status = self.state()
        self.assertEqual(status["state"], "failed")
        self.assertEqual(status["review"]["approval"], approval)
        self.assertTrue(status["approval_usable"])
        self.assertEqual(self.edits.learning_prerequisite(
            self.owner, self.project.id, preview)["approval"], approval)

        self.edits.revise(self.owner, self.project.id, preview, "matikan efek suara", True)
        self.now += self.store.queue_seconds
        status = self.state()
        self.assertEqual(status["stage"], STAGE_EDIT_REVIEW)
        self.assertTrue(status["can_revise"])
        self.assertEqual(status["review"]["id"], preview)
        self.assertEqual(status["review"]["approval"], approval)
        self.assertTrue(status["approval_usable"])
        self.assertIsNone(self.store.claim())

    def test_exact_edit_approval_and_prerequisites_do_not_dispatch_or_change_style_or_usage(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        before = self.parts.store.snapshot(self.owner.account)
        entries = dict(self.parts.style_catalog._entries)
        for check in (self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaisesRegex(EditError, "^edit_not_approved$"):
                check(self.owner, self.project.id, preview)
        self.assertTrue(self.state()["can_approve"])
        saved = self.edits.approve(self.owner, self.project.id, preview)
        self.assertEqual((saved["revision"], saved["cut_revision"], saved["style_id"], saved["style_version"]),
                         (preview, revision, "style", "1"))
        self.assertEqual(self.edits.approve(self.owner, self.project.id, preview), saved)
        self.assertEqual(self.state()["review"]["approval"], saved)
        self.assertTrue(self.state()["approval_usable"])
        self.assertFalse(self.state()["can_approve"])
        for check in (self.edits.learning_prerequisite, self.edits.master_prerequisite):
            answer = check(self.owner, self.project.id, preview)
            self.assertEqual(answer["approval"], saved)
            self.assertTrue(answer["prerequisite_only"])
            self.assertFalse(answer["dispatched"])
            self.assertIn("No downstream action", answer["message"])
        self.assertEqual(self.parts.store.snapshot(self.owner.account), before)
        self.assertEqual(self.parts.style_catalog._entries, entries)
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_jobs").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM master_consumptions").fetchone()[0], 0)

    def test_edit_approval_privacy_stale_style_and_deleted_subject(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaises(ProjectError):
                command(self.other, self.project.id, preview)
            for bad in (None, 1, "0" * 32, preview + "\n"):
                with self.assertRaisesRegex(EditError, "^stale_revision$"):
                    command(self.owner, self.project.id, bad)
        self.edits.approve(self.owner, self.project.id, preview)
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET style_pin = ? WHERE id = ?",
                               (json.dumps({"style_id": "style", "version": "2"}), self.project.id))
        self.assertFalse(self.state()["approval_usable"])
        self.assertEqual(self.state()["stale_reason"], "style")
        for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaisesRegex(EditError, "^style_stale_version$"):
                command(self.owner, self.project.id, preview)
        confirmation = self.parts.projects.delete_confirmation(self.owner, self.project.id)
        self.assertEqual(self.parts.projects.delete_project(self.owner, confirmation).outcome, "deleted")
        for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaises(ProjectError):
                command(self.owner, self.project.id, preview)
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals").fetchone()[0], 0)

    def test_approval_guards_refuse_missing_cut_approval_and_cleared_style(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        with self.parts.database.transaction() as connection:
            connection.execute("DELETE FROM cut_approvals WHERE project_id = ? AND revision = ?",
                               (self.project.id, revision))
        for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaisesRegex(EditError, "^cut_not_approved$"):
                command(self.owner, self.project.id, preview)
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals").fetchone()[0], 0)

        with self.parts.database.transaction() as connection:
            for table in ("edit_approvals", "edit_jobs", "edit_revisions", "edit_revision_turns",
                          "cut_approvals", "cut_revisions"):
                connection.execute(f"DELETE FROM {table} WHERE project_id = ?", (self.project.id,))
            connection.execute("UPDATE projects SET stage = 'setup', cut_revision = NULL, "
                               "edit_revision = NULL, style_pin = NULL WHERE id = ?", (self.project.id,))
        self.parts.style_catalog._entries.clear()
        self.parts.cuts.videos.remove("f" * 64)
        self.parts.edits.videos.remove("9" * 64)
        revision, _ = self.seed_cut(revision="e" * 32)
        self.register_style()
        preview = self.publish_preview(revision)
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET style_pin = NULL WHERE id = ?", (self.project.id,))
        for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaisesRegex(EditError, "^style_not_selected$"):
                command(self.owner, self.project.id, preview)
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals").fetchone()[0], 0)

    def test_failed_cut_correction_keeps_current_cut_approval(self):
        revision, _ = self.seed_cut()
        scope = self.project.account, self.project.program, self.project.id
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET source = 'raw-fixture' WHERE id = ?", (self.project.id,))
        job, _ = self.parts.cuts.store.request(scope, revision, lambda _: {"pause": 0.12}, lambda _: None)
        claimed = self.parts.cuts.store.claim()
        self.assertEqual(claimed["id"], job)
        self.assertTrue(self.parts.cuts.store.fail(claimed, "processing_failed"))
        cut_status = self.parts.cuts.store.status(scope)
        self.assertEqual(cut_status[1]["state"], "failed")
        self.assertEqual(cut_status[0]["id"], revision)
        cut_approval = self.parts.cuts.approve(self.owner, self.project.id, revision)
        self.assertEqual(cut_status[-1], cut_approval)

    def test_approved_parent_pending_replacement_and_unapproved_child(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        saved = self.edits.approve(self.owner, self.project.id, preview)
        self.use({"no sound": {"action": "sfx_off"}})
        self.edits.revise(self.owner, self.project.id, preview, "no sound", True)
        for running in (False, True):
            job = self.store.claim() if running else None
            status = self.state()
            self.assertEqual(status["review"]["approval"], saved)
            self.assertFalse(status["approval_usable"])
            self.assertEqual(status["approval_blocker"], "edit_in_progress")
            for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
                with self.assertRaisesRegex(EditError, "^edit_in_progress$"):
                    command(self.owner, self.project.id, preview)
            with self.assertRaisesRegex(CutError, "^edit_in_progress$"):
                self.parts.cuts.request(self.owner, self.project.id, revision, "tighten pauses")
        cut_sha = hashlib.sha256(b"cut-bytes").hexdigest()
        manifest = synthetic_revision_manifest(job, cut_sha=cut_sha, cut_bytes=9)
        child = self.publish_revision(job, manifest, cut_sha)
        self.assertNotEqual(child["id"], preview)
        self.assertIsNone(child["approval"])
        self.assertTrue(self.state()["can_approve"])
        for check in (self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaisesRegex(EditError, "^edit_not_approved$"):
                check(self.owner, self.project.id, child["id"])
            with self.assertRaisesRegex(EditError, "^stale_revision$"):
                check(self.owner, self.project.id, preview)
        with self.parts.database.transaction() as connection:
            self.assertEqual(self.store._approval(connection, self.project.id, preview), saved)

    def test_declined_clarified_and_no_change_requests_preserve_usable_approval(self):
        revision, _ = self.seed_cut()
        self.register_style()
        preview = self.publish_preview(revision)
        saved = self.edits.approve(self.owner, self.project.id, preview)
        self.use({"better": {"clarify": "Which aspect?"},
                  "voice": {"decline": "Voice changes are unavailable."},
                  "no music": {"action": "music_off"}})
        for text, code in (("better", "needs_clarification"), ("voice", "unsupported_revision"),
                           ("no music", "no_change")):
            with self.assertRaisesRegex(EditError, "^" + code + "$"):
                self.edits.revise(self.owner, self.project.id, preview, text, True)
            self.assertEqual(self.state()["review"]["approval"], saved)
            self.assertTrue(self.state()["approval_usable"])
            self.assertIsNone(self.store.claim())

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_real_approved_edit_recut_reapprove_and_regenerate_journey(self):
        revision = self.approved_cut(fixture_video(self.directory))
        self.register_style()
        cut_worker = CutWorker(self.parts.cuts, FixtureEditorial(), fixture_engine(self.directory))
        edit_worker = EditWorker(self.edits, EditEngine(renderer=ffmpeg_renderer))
        self.start(revision)
        self.assertTrue(edit_worker.run_once())
        first = self.state()["review"]
        saved = self.edits.approve(self.owner, self.project.id, first["id"])
        self.use({"no sound": {"action": "sfx_off"}})
        self.assertTrue(self.parts.cuts.status(self.owner, self.project.id)["can_correct"])
        # A failed cut replacement changes no accepted inputs and restores eligibility.
        self.parts.cuts.request(self.owner, self.project.id, revision, "Restore removal 1")
        failed_cut = self.parts.cuts.store.claim()
        self.assertFalse(self.state()["approval_usable"])
        self.assertTrue(self.parts.cuts.store.fail(failed_cut, "processing_failed"))
        self.assertTrue(self.state()["approval_usable"])
        self.assertEqual(self.state()["review"]["approval"], saved)
        self.parts.cuts.request(self.owner, self.project.id, revision, "Restore removal 1")
        for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaisesRegex(EditError, "^cut_in_progress$"):
                command(self.owner, self.project.id, first["id"])
        with self.assertRaisesRegex(EditError, "^cut_in_progress$"):
            self.edits.revise(self.owner, self.project.id, first["id"], "no sound", True)
        self.assertFalse(self.state()["can_start"])
        self.assertTrue(cut_worker.run_once())
        current_cut = self.parts.cuts.status(self.owner, self.project.id)["review"]["id"]
        self.assertNotEqual(current_cut, revision)
        self.assertTrue(self.state()["review"]["stale"])
        self.assertEqual(self.state()["review"]["approval"], saved)
        self.assertFalse(self.state()["approval_usable"])
        for command in (self.edits.approve, self.edits.learning_prerequisite, self.edits.master_prerequisite):
            with self.assertRaisesRegex(EditError, "^stale_revision$"):
                command(self.owner, self.project.id, first["id"])
        with self.assertRaisesRegex(EditError, "^cut_not_approved$"):
            self.start(current_cut)
        self.parts.cuts.approve(self.owner, self.project.id, current_cut)
        self.assertTrue(self.state()["can_start"])
        self.start(current_cut)
        self.assertTrue(edit_worker.run_once())
        second = self.state()["review"]
        self.assertEqual(second["cut_revision"], current_cut)
        self.assertIsNone(second["approval"])
        self.assertTrue(self.state()["can_approve"])
        self.edits.approve(self.owner, self.project.id, second["id"])
        self.assertTrue(self.edits.master_prerequisite(self.owner, self.project.id, second["id"])["eligible"])
        self.assertEqual(self.parts.store.snapshot(self.owner.account)["masters_consumed"], 0)
        self.assertEqual(len(self.parts.style_catalog._entries), 1)

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_real_worker_revision_chain_carries_earlier_traits_forward(self):
        revision = self.approved_cut(fixture_video(self.directory))
        self.register_style()
        self.start(revision)
        self.assertTrue(EditWorker(self.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        first = self.state()["review"]
        self.assertIsNone(first["detail"])
        original_pin = self.parts.projects.open(self.owner, self.project.id).style_pin
        self.use({
            "matikan efek suara": {"action": "sfx_off"},
            "make the captions bigger": {"action": "caption_size_up"},
        })
        self.edits.revise(self.owner, self.project.id, first["id"],
                          "matikan efek suara", True)
        self.assertTrue(EditWorker(self.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        second = self.state()["review"]
        self.assertEqual(second["parent"], first["id"])
        self.assertEqual(second["target"], "sound")
        self.assertEqual(second["sfx"], "off")
        self.assertEqual(second["detail"]["sound"], "off")

        self.edits.revise(self.owner, self.project.id, second["id"],
                          "make the captions bigger", True)
        self.assertTrue(EditWorker(self.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        third = self.state()["review"]
        self.assertEqual(third["parent"], second["id"])
        self.assertEqual(third["target"], "captions")
        self.assertEqual(third["sfx"], "off")
        self.assertEqual(third["detail"]["sound"], "off")
        self.assertGreater(third["detail"]["captions"]["size_pct"],
                           second["detail"]["captions"]["size_pct"])
        for key in ("cards", "zooms", "music", "aspect"):
            self.assertEqual(third[key], first[key], key)
        with self.parts.database.transaction() as connection:
            rows = connection.execute(
                "SELECT id, parent FROM edit_revisions WHERE project_id = ? ORDER BY rowid",
                (self.project.id,)).fetchall()
        self.assertEqual([row["parent"] for row in rows], [None, first["id"], second["id"]])
        project = self.parts.projects.open(self.owner, self.project.id)
        self.assertEqual(project.edit_revision, third["id"])
        self.assertEqual(project.style_pin, original_pin)
        self.assertEqual(self.parts.store.snapshot(self.owner.account)["masters_consumed"], 0)
        self.assertEqual(len(self.parts.style_catalog._entries), 1)

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_real_worker_hides_captions_without_changing_other_traits(self):
        revision = self.approved_cut(fixture_video(self.directory))
        self.register_style()
        self.start(revision)
        self.assertTrue(EditWorker(self.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        first = self.state()["review"]
        self.use({"hide captions": {"action": "captions_hide"}})
        self.assertFalse(self.edits.revise(self.owner, self.project.id, first["id"],
                                           "hide captions", True)[1])
        self.assertTrue(EditWorker(self.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        after = self.state()["review"]
        self.assertEqual(after["parent"], first["id"])
        self.assertEqual(after["target"], "captions")
        self.assertEqual(after["captions"], "0 captions")
        self.assertFalse(after["detail"]["captions"]["present"])
        for key in ("cards", "zooms", "sfx", "music", "aspect"):
            self.assertEqual(after[key], first[key], key)
