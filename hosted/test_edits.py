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
from unittest.mock import patch

from .access import Principal
from .admission import TEST_GRANT, GrantEvent
from .api.app import Composition
from .config import Config
from .cut_worker import Worker as CutWorker
from .edit_worker import Engine as EditEngine, Worker as EditWorker
from .edits import EditError, binding, canonical, verification_receipt, validate_manifest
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
        # A changed guidance snapshot for the same exact pin is a different request.
        self.register_style(guidance={"captions": CaptionGuidance(False)})
        with self.assertRaises(EditError) as caught:
            self.start(revision)
        self.assertEqual(caught.exception.code, "edit_in_progress")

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
