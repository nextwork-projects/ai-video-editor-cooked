"""Real service commands, nested contracts, durable review identity and worker fences.

Import fixture modules, not their TestCase classes: discover must execute each suite just once.
"""
import copy
import hashlib
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import Mock, patch

from . import test_edits as edit_fixtures
from .api.app import Composition
from .config import Config
from .edits import EditError, canonical
from .learning import LearningError, LocalAnalyzer, validate_evidence, validate_result
from .learning_worker import Worker
from .projects import ProjectError
from .style_analysis import AnalysisReport, CaptionGuidance
from .style_drafts import InMemoryStyleDrafts, ReferenceObject, STYLE_REFERENCE, StyleDrafts, StyleDraftWorker


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.fixture = edit_fixtures.EditsTests(methodName="test_no_change_records_a_turn_and_queues_nothing")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.h = self.fixture
        self.parts, self.owner, self.other, self.project = self.h.parts, self.h.owner, self.h.other, self.h.project
        self.learning, self.store = self.parts.learning, self.parts.learning.store
        self.store.clock = lambda: self.h.now
        self.scope = (self.project.account, self.project.program, self.project.id)
        self.h.seed_cut()
        self.parts.style_catalog.add(*self.scope[:2], "style", "1", edit_fixtures.GUIDANCE, name="Documentary")
        self.preview = self.h.publish_preview("a" * 32, cards="2 cards")

    def change(self, text, action):
        self.h.use({text: {"action": action}})
        self.h.edits.revise(self.owner, self.project.id, self.preview, text, True)
        job = self.h.store.claim()
        sha = hashlib.sha256(b"cut-bytes").hexdigest()
        data = edit_fixtures.synthetic_revision_manifest(job, cut_sha=sha, cut_bytes=9)
        self.preview = self.h.publish_revision(job, data, sha)["id"]
        return self.preview

    def approve(self):
        approval = self.h.edits.approve(self.owner, self.project.id, self.preview)
        state = self.learning.status(self.owner, self.project.id)
        self.assertEqual(state["approval_id"], approval["id"])
        return state

    def ready(self):
        state = self.approve()
        self.assertEqual(state["state"], "queued", state)
        self.assertTrue(Worker(self.learning).run_once())
        state = self.learning.status(self.owner, self.project.id)
        self.assertEqual(state["state"], "ready", state)
        self.assertIsNotNone(state["proposal_id"])
        return state

    def valid(self, state, scope=None, parts=None, version="1"):
        parts = parts or self.parts
        with parts.database.transaction() as connection:
            return parts.learning.store.proposal_valid(scope or self.scope, state["proposal_id"],
                                                       current_version=version, connection=connection)

    def retry(self, state):
        return self.learning.retry(self.owner, self.project.id, self.preview, state["analysis_id"])

    def test_approval_enqueues_once_reopen_and_no_style_or_usage_mutation(self):
        changed = self.change("bigger captions", "caption_size_up")
        before = self.parts.store.snapshot(self.owner.account)
        catalog = self.parts.style_catalog.store.list_styles(self.parts.style_drafts._scope(self.owner.account))
        queued = self.approve()
        self.assertEqual(queued["analysis_id"], self.approve()["analysis_id"])
        replay = self.learning.request(self.owner, self.project.id, self.preview)
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["analysis_id"], queued["analysis_id"])
        second = Composition.build(self.parts.config)
        self.addCleanup(second.close)
        second.learning.store.clock = self.store.clock
        self.assertEqual(second.learning.status(self.owner, self.project.id)["analysis_id"], queued["analysis_id"])
        self.assertTrue(Worker(second.learning).run_once())
        state = self.learning.status(self.owner, self.project.id)
        self.assertEqual(state["style"], {"id": "style", "name": "Documentary", "base_version": "1", "current_version": "1"})
        candidate = state["result"]["candidates"][0]
        self.assertEqual((candidate["setting"], candidate["before"], candidate["value"], candidate["evidence"]),
                         ("captions.size_pct", 6.0, 9, [changed]))
        self.assertTrue(self.valid(state))
        with patch("hosted.learning.LocalAnalyzer.analyze", side_effect=RuntimeError("analyzer changed")):
            self.assertTrue(self.valid(state))
            self.assertEqual(self.learning.status(self.owner, self.project.id)["proposal_id"], state["proposal_id"])
        self.assertFalse(self.valid(state, scope=(*self.scope[:2], "0" * 32)))
        self.assertFalse(self.valid(state, scope=(self.other.account, *self.scope[1:])))
        self.assertFalse(self.valid(state, scope=(self.scope[0], "different", self.scope[2])))
        self.assertEqual(second.learning.status(self.owner, self.project.id)["proposal_id"], state["proposal_id"])
        self.assertEqual(self.parts.store.snapshot(self.owner.account), before)
        self.assertEqual(self.parts.style_catalog.store.list_styles(self.parts.style_drafts._scope(self.owner.account)), catalog)
        for check in (self.h.edits.learning_prerequisite, self.h.edits.master_prerequisite):
            self.assertTrue(check(self.owner, self.project.id, self.preview)["prerequisite_only"])

    def test_saved_candidate_reaches_next_preview_and_forget_stops_application(self):
        self.change("bigger captions", "caption_size_up")
        state = self.ready()
        proposal = state["proposal_id"]
        save = self.learning.save_preferences
        settings = ["captions.size_pct"]
        with self.assertRaises(LearningError):
            save(self.owner, self.project.id, proposal, "1", "account", ["music"])
        with self.assertRaises((ProjectError, LearningError)):
            save(self.other, self.project.id, proposal, "1", "account", settings)
        rule, = save(self.owner, self.project.id, proposal, "1", "account", settings)["preferences"]
        self.assertEqual((rule["value"], rule["applied"]), (9, 0))
        self.assertEqual(save(self.owner, self.project.id, proposal, "1", "account", settings)["preferences"], [rule])
        self.assertTrue(self.learning.status(self.owner, self.project.id)["saved"])
        rules = save(self.owner, self.project.id, proposal, "1", "project", settings)["preferences"]
        self.assertEqual([r["scope"] for r in rules], ["account", "project"])

        second_id = "1" * 32
        second_cut = "c" * 32
        with self.parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO projects (id, account, program, command, created_at, stage, style_pin, cut_revision) "
                "SELECT ?, account, program, 'next-taste-project', created_at, 'cut_review', style_pin, ? "
                "FROM projects WHERE id = ?", (second_id, second_cut, self.project.id))
            manifest = self.parts.cuts.store.revision(self.scope, "a" * 32)
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, manifest) VALUES (?, ?, ?)",
                (second_cut, second_id, json.dumps({**manifest, "id": second_cut})))
            connection.execute(
                "INSERT INTO cut_approvals (id, project_id, revision, approved_at) VALUES (?, ?, ?, ?)",
                ("2" * 32, second_id, second_cut, "1970-01-01T00:00:00Z"))
        second = self.parts.projects.open(self.owner, second_id)
        self.h.project = second
        self.h.start("c" * 32)
        job = self.h.store.claim()
        self.assertEqual(json.loads(job["guidance"])["captions"]["size_pct"], 9)
        snapshot = json.loads(job["taste_snapshot"])
        self.assertEqual([rule["scope"] for rule in snapshot["rules"]], ["account"])
        data = edit_fixtures.synthetic_manifest(job, cut_sha=hashlib.sha256(b"cut-bytes").hexdigest(), cut_bytes=9)
        data.update(id="e" * 32, artifact={**data["artifact"], "key": "d" * 64})
        self.assertTrue(self.h.store.publish(job, data))
        self.assertEqual(self.learning.preferences(self.owner, second.id)["preferences"][0]["applied"], 1)
        self.h.edits.approve(self.owner, second.id, data["id"])
        self.assertTrue(Worker(self.learning).run_once())
        self.assertEqual(self.learning.status(self.owner, second.id)["state"], "ready")
        remaining = self.learning.forget_preference(self.owner, second.id, rule["id"])
        self.assertEqual(remaining, {"preferences": []})
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET stage = 'cut_review' WHERE id = ?", (second.id,))
        self.h.start(second_cut)
        self.assertEqual(json.loads(self.h.store.claim()["guidance"])["captions"]["size_pct"], 6.0)

    def test_original_scope_in_old_null_revision_and_cumulative_evidence(self):
        first = self.change("make captions bigger only for this video", "caption_size_up")
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE edit_revisions SET request = NULL WHERE id = ?", (first,))
        self.change("turn music on", "music_on")
        second = self.change("bigger captions", "caption_size_up")
        state = self.ready()
        self.assertEqual([c["setting"] for c in state["result"]["candidates"]], ["music"])
        exclusion = next(x for x in state["result"]["exclusions"] if x["reason"] == "current_video_only")
        self.assertEqual(exclusion["evidence"], [first, second])
        with self.parts.database.transaction() as connection:
            evidence = json.loads(connection.execute("SELECT evidence FROM learning_jobs").fetchone()[0])
            self.assertIn("only for this video", evidence["changes"][0]["request"])

    def test_cumulative_caption_evidence_includes_every_contribution(self):
        first = self.change("bigger captions", "caption_size_up")
        self.change("music on", "music_on")
        second = self.change("even bigger captions", "caption_size_up")
        state = self.ready()
        size = next(c for c in state["result"]["candidates"] if c["setting"] == "captions.size_pct")
        self.assertEqual(size["value"], 14)
        self.assertEqual(size["evidence"], [first, second])

    def test_interleaved_and_excluded_reversals_never_resurrect_preferences(self):
        first = self.change("turn music on", "music_on")
        self.change("no sound effects", "sfx_off")
        last = self.change("turn music off for this edit only", "music_off")
        state = self.ready()
        self.assertEqual([c["setting"] for c in state["result"]["candidates"]], ["sound"])
        excluded = next(c for c in state["result"]["exclusions"] if c["reason"] == "current_video_only")
        self.assertEqual(excluded["evidence"], [first, last])

    def test_no_change_empty_cannot_authorize_preference_write(self):
        state = self.ready()
        self.assertEqual(state["result"]["candidates"], [])
        self.assertIn("No reusable", state["result"]["summary"])
        self.assertFalse(self.valid(state))
        self.assertFalse(state["reviewable"])
        with self.parts.database.transaction() as connection:
            self.assertTrue(self.parts.database.owns_transaction(connection))
        self.assertFalse(self.parts.database.owns_transaction(connection))
        with self.assertRaisesRegex(RuntimeError, "caller"):
            self.store.require_proposal(connection, self.scope, state["proposal_id"], current_version="1")

    def test_reversal_and_content_specific_counts_are_excluded(self):
        self.change("music on", "music_on")
        self.change("one fewer card", "cards_fewer")
        self.change("music off", "music_off")
        state = self.ready()
        self.assertEqual(state["result"]["candidates"], [])
        self.assertEqual({x["reason"] for x in state["result"]["exclusions"]}, {"net_reversal", "content_count"})

    def test_bilingual_scope_phrases_and_content_replacements(self):
        from .learning import VIDEO_ONLY, CONTENT_SPECIFIC
        for phrase in ("only this video", "only for this video", "for this edit only", "this clip only",
                       "khusus video ini", "cuma untuk video ini", "hanya video ini", "video ini saja",
                       "untuk video ini", "buat video ini", "kali ini saja", "just for this one",
                       "jangan simpan", "don't remember this"):
            self.assertTrue(VIDEO_ONLY.search(phrase), phrase)
        for phrase in ("use this song", "ganti lagu ini", 'use "My Song"', "at 01:03", "replace the logo",
                       "add music by Taylor Swift", "lagu dari Coldplay"):
            self.assertTrue(CONTENT_SPECIFIC.search(phrase), phrase)
        self.change("musik on khusus video ini", "music_on")
        self.change("replace with this song", "sfx_off")
        state = self.ready()
        self.assertEqual(state["result"]["candidates"], [])
        self.assertEqual({x["reason"] for x in state["result"]["exclusions"]}, {"current_video_only", "content_specific"})

    def test_missing_original_provenance_fails_safely(self):
        changed = self.change("only this video", "sfx_off")
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE edit_revisions SET request = NULL WHERE id = ?", (changed,))
            connection.execute("UPDATE edit_jobs SET request = NULL WHERE parent IS NOT NULL")
            connection.execute("DELETE FROM edit_revision_turns")
        state = self.approve()
        self.assertEqual((state["state"], state["error"]), ("failed", "invalid_evidence"))
        self.assertIsNone(self.store.claim())

    def test_invalid_original_preview_contract_cannot_become_a_learning_baseline(self):
        with self.parts.database.transaction() as connection:
            manifest = json.loads(connection.execute("SELECT manifest FROM edit_revisions WHERE id = ?",
                                                      (self.preview,)).fetchone()[0])
            manifest["provenance"]["style_version"] = "different"
            connection.execute("UPDATE edit_revisions SET manifest = ? WHERE id = ?",
                               (json.dumps(manifest), self.preview))
        state = self.approve()
        self.assertEqual((state["state"], state["error"]), ("failed", "invalid_evidence"))
        self.assertIsNone(self.store.claim())

    def test_failed_catalog_response_is_honest_and_retry_has_new_identity(self):
        self.change("no sound", "sfx_off")
        with patch.object(self.store.catalog, "version", side_effect=RuntimeError("private text")):
            state = self.approve()
            self.assertEqual((state["state"], state["error"]), ("failed", "catalog_unavailable"))
            retried = self.retry(state)
            self.assertEqual((retried["state"], retried["error"]), ("failed", "catalog_unavailable"))
        retried = self.retry(retried)
        self.assertEqual(retried["state"], "queued")
        self.assertNotEqual(retried["analysis_id"], state["analysis_id"])
        self.assertTrue(Worker(self.learning).run_once())

    def test_conflict_retains_base_and_approved_head_and_historical_pin(self):
        self.change("no sound", "sfx_off")
        state = self.ready()
        catalog = self.parts.style_catalog
        catalog.add(*self.scope[:2], "style", "unapproved", edit_fixtures.GUIDANCE, approved=False, name="Documentary")
        self.assertEqual(self.learning.status(self.owner, self.project.id)["style"]["current_version"], "1")
        catalog.add(*self.scope[:2], "style", "2", edit_fixtures.GUIDANCE, name="Documentary")
        catalog.add(*self.scope[:2], "style", "1", edit_fixtures.GUIDANCE, name="Documentary")
        state = self.learning.status(self.owner, self.project.id)
        self.assertTrue(state["conflict"])
        self.assertEqual((state["style"]["base_version"], state["style"]["current_version"]), ("1", "2"))
        self.assertFalse(self.valid(state, version="2"))
        self.assertFalse(self.valid(state, version="1"))
        cold = Composition.build(self.parts.config)
        self.addCleanup(cold.close)
        pin = self.parts.projects.open(self.owner, self.project.id).style_pin
        self.assertEqual(cold.style_catalog.resolve(self.scope, pin).version, "1")
        self.assertTrue(cold.learning.status(self.owner, self.project.id)["conflict"])
        newer = self.retry(state)
        self.assertEqual(newer["style"]["base_version"], "1")
        self.assertNotEqual(newer["analysis_id"], state["analysis_id"])
        self.assertFalse(self.valid(state))

    def test_retry_requires_exact_live_approval_and_no_active_replacement(self):
        self.change("no sound", "sfx_off")
        state = self.ready()
        with self.parts.database.transaction() as connection:
            connection.execute("DELETE FROM cut_approvals WHERE project_id = ?", (self.project.id,))
        with self.assertRaisesRegex(EditError, "cut_not_approved"):
            self.retry(state)
        with self.parts.database.transaction() as connection:
            connection.execute("INSERT INTO cut_approvals (id, project_id, revision, approved_at) VALUES (?, ?, ?, ?)",
                               ("b" * 32, self.project.id, "a" * 32, "1970-01-01T00:00:00Z"))
        self.h.use({"bigger": {"action": "caption_size_up"}})
        self.h.edits.revise(self.owner, self.project.id, self.preview, "bigger", True)
        with self.assertRaisesRegex(EditError, "edit_in_progress"):
            self.retry(state)
        stale = self.learning.status(self.owner, self.project.id)
        self.assertEqual(stale["state"], "stale")
        self.assertIsNone(stale["result"])
        self.assertFalse(self.valid(state))
        job = self.h.store.claim()
        self.h.store.fail(job, "processing_failed")
        self.assertEqual(self.retry(stale)["state"], "queued")

    def test_nested_malformed_evidence_and_result_are_domain_errors_and_release_lease(self):
        self.change("bigger", "caption_size_up")
        self.approve()
        job = self.store.claim()
        request = self.store.work_input(job)
        self.assertIsNotNone(request)
        for bad in (None, [], {"x": 1}, "captions", {"present": 1}):
            broken = copy.deepcopy(request["evidence"])
            broken["changes"][0]["operation"]["detail"]["captions"] = bad
            with self.subTest(bad=bad), self.assertRaises(LearningError):
                validate_evidence(broken)
        for field, bad in (("action", []), ("target", {}), ("guidance", {"captions": {"present": "yes"}})):
            broken = copy.deepcopy(request["evidence"])
            broken["changes"][0]["operation"][field] = bad
            with self.assertRaises(LearningError):
                validate_evidence(broken)
        result = LocalAnalyzer().analyze(request)
        result["candidates"][0]["value"] = True
        with self.assertRaisesRegex(LearningError, "invalid_result"):
            validate_result(request, result)
        self.assertFalse(self.store.publish(job, result))
        state = self.learning.status(self.owner, self.project.id)
        self.assertEqual((state["state"], state["error"]), ("failed", "invalid_result"))
        with self.parts.database.transaction() as connection:
            self.assertIsNone(connection.execute("SELECT lease FROM learning_jobs").fetchone()[0])

    def test_worker_bounds_failures_and_malformed_return_cleanup(self):
        self.change("no sound", "sfx_off")
        state = self.approve()
        analyzer = Mock()
        analyzer.analyze.side_effect = RuntimeError("private request text")
        worker = Worker(self.learning, analyzer)
        for _ in range(self.store.max_attempts):
            self.assertTrue(worker.run_once())
        self.assertFalse(worker.run_once())
        failed = self.learning.status(self.owner, self.project.id)
        self.assertEqual((failed["state"], failed["error"]), ("failed", "analysis_failed"))
        self.retry(failed)
        self.assertTrue(Worker(self.learning, Mock(analyze=Mock(return_value=None))).run_once())
        self.assertEqual(self.learning.status(self.owner, self.project.id)["error"], "invalid_result")

    def test_expired_old_attempt_cannot_publish_or_clear_new_lease(self):
        self.change("no sound", "sfx_off")
        self.approve()
        old = self.store.claim()
        result = LocalAnalyzer().analyze(self.store.work_input(old))
        self.h.now = old["expires"]
        new = self.store.claim()
        self.assertNotEqual(old["lease"], new["lease"])
        self.assertEqual(new["attempt"], 2)
        self.assertFalse(self.store.publish(old, result))
        self.assertFalse(self.store.fail(old))
        self.assertIsNotNone(self.store.work_input(new))
        self.h.now = new["expires"]
        self.assertIsNone(self.store.work_input(new))
        self.assertEqual(self.learning.status(self.owner, self.project.id)["error"], "attempts_exhausted")

    def test_queue_expiry_and_latest_generation_fence(self):
        self.change("no sound", "sfx_off")
        queued = self.approve()
        self.h.now += self.store.queue_seconds
        failed = self.learning.status(self.owner, self.project.id)
        self.assertEqual(failed["error"], "queue_expired")
        self.retry(failed)
        old = self.store.claim()
        result = LocalAnalyzer().analyze(self.store.work_input(old))
        self.store.fail(old)
        latest = self.retry(self.learning.status(self.owner, self.project.id))
        new = self.store.claim()
        self.assertFalse(self.store.publish(old, result))
        self.assertIsNotNone(self.store.work_input(new))
        self.assertNotEqual(latest["analysis_id"], queued["analysis_id"])

    def test_claimed_source_invalidated_releases_lease_and_preserves_preview(self):
        self.change("no sound", "sfx_off")
        self.approve()
        job = self.store.claim()
        self.h.use({"bigger": {"action": "caption_size_up"}})
        self.h.edits.revise(self.owner, self.project.id, self.preview, "bigger", True)
        self.assertIsNone(self.store.work_input(job))
        state = self.learning.status(self.owner, self.project.id)
        self.assertEqual(state["state"], "stale")
        self.assertEqual(self.h.state()["review"]["id"], self.preview)
        with self.parts.database.transaction() as connection:
            self.assertIsNone(connection.execute("SELECT lease FROM learning_jobs").fetchone()[0])

    def test_altered_manifest_evidence_or_settings_cannot_publish(self):
        self.change("no sound", "sfx_off")
        queued = self.approve()
        for column in ("manifest", "evidence", "config", "guidance"):
            with self.subTest(column=column):
                job = self.store.claim()
                result = LocalAnalyzer().analyze(self.store.work_input(job))
                with self.parts.database.transaction() as connection:
                    table, id_ = ("edit_revisions", self.preview) if column == "manifest" else ("learning_jobs", job["id"])
                    if column == "guidance":
                        manifest = json.loads(connection.execute("SELECT manifest FROM edit_revisions WHERE id = ?",
                                                                 (self.preview,)).fetchone()[0])
                        table, id_ = "edit_jobs", manifest["binding"]["id"]
                    original = connection.execute(f"SELECT {column} FROM {table} WHERE id = ?", (id_,)).fetchone()[0]
                    value = json.loads(original)
                    value["untrusted"] = True
                    connection.execute(f"UPDATE {table} SET {column} = ? WHERE id = ?", (json.dumps(value), id_))
                self.assertFalse(self.store.publish(job, result))
                with self.parts.database.transaction() as connection:
                    connection.execute(f"UPDATE {table} SET {column} = ? WHERE id = ?", (original, id_))
                failed = self.learning.status(self.owner, self.project.id)
                self.assertEqual(failed["state"], "failed")
                self.assertEqual(self.retry(failed)["state"], "queued")

    def test_exact_approval_missing_and_foreign_privacy(self):
        with self.assertRaisesRegex(EditError, "edit_not_approved"):
            self.learning.request(self.owner, self.project.id, self.preview)
        for command in (lambda: self.learning.status(self.other, self.project.id),
                        lambda: self.learning.request(self.other, self.project.id, self.preview)):
            with self.assertRaises(ProjectError):
                command()
        state = self.approve()
        with self.assertRaisesRegex(LearningError, "not_retryable"):
            self.retry(state)
        with self.assertRaisesRegex(LearningError, "not_found"):
            self.learning.retry(self.owner, self.project.id, self.preview, "0" * 32)
        with self.assertRaisesRegex(LearningError, "stale_source"):
            self.learning.request(self.owner, self.project.id, "malformed")
        with self.assertRaisesRegex(LearningError, "stale_source"):
            self.learning.retry(self.owner, self.project.id, "malformed", state["analysis_id"])

    def test_approval_survives_learning_sqlite_failure_savepoint(self):
        self.change("no sound", "sfx_off")
        with patch.object(self.store, "enqueue", side_effect=sqlite3.IntegrityError("duplicate")):
            approval = self.h.edits.approve(self.owner, self.project.id, self.preview)
        self.assertEqual(approval["revision"], self.preview)
        status = self.learning.status(self.owner, self.project.id)
        self.assertEqual((status["state"], status["revision"], status["approval_id"]),
                         ("idle", self.preview, approval["id"]))
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM learning_jobs").fetchone()[0], 0)

    def test_worker_retry_refreshes_queue_deadline(self):
        self.change("no sound", "sfx_off")
        self.approve()
        job = self.store.claim()
        self.h.now += 10
        self.assertTrue(self.store.fail(job, "analysis_failed", retry=True))
        with self.parts.database.transaction() as connection:
            row = connection.execute("SELECT state, queued_until FROM learning_jobs WHERE id = ?", (job["id"],)).fetchone()
        self.assertEqual(row["state"], "queued")
        self.assertEqual(row["queued_until"], self.h.now + self.store.queue_seconds)

    def test_populated_007_database_upgrades_and_replays_approval_once(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="kembar-007-upgrade-")))
        state = root / "state"
        state.mkdir()
        waitlist = root / "waitlist.json"
        waitlist.write_text('["owner@example.invalid"]', encoding="utf-8")
        config = Config("development", state, b"u" * 32, timedelta(minutes=15), waitlist)
        old_migrations = root / "migrations"
        old_migrations.mkdir()
        migrations = Path(__file__).resolve().parent / "persistence" / "migrations"
        for path in sorted(migrations.glob("00[1-7]_*.sql")):
            shutil.copyfile(path, old_migrations / path.name)
        with patch("hosted.persistence.sqlite.MIGRATIONS", old_migrations):
            from .persistence import open_database
            old_db = open_database(config.database_path)
        old_parts = Composition.build(config, database=old_db)
        now = self.h.owner.verified_at
        account = old_parts.access.accounts.account_for("owner@example.invalid", now)
        from .admission import TEST_GRANT, GrantEvent
        old_parts.admission.accept(GrantEvent("upgrade-grant", TEST_GRANT, "development", account.id, now))
        principal = self.h.owner.__class__(account.id, account.address, "upgrade-session", now)
        project = old_parts.projects.claim(principal, "upgrade-project").project
        from .edits import StyleCatalog
        from .projects import StylePin
        fixture_catalog = StyleCatalog()
        fixture_catalog.add(account.id, project.program, "upgrade-style", "1", edit_fixtures.GUIDANCE,
                            approved=True)
        old_parts.edits._styles = fixture_catalog
        old_parts.store.pin_setup_style(account.id, project.program, project.id, StylePin("upgrade-style", "1"))
        cut = "a" * 32
        with old_parts.database.transaction() as connection:
            connection.execute("INSERT INTO cut_revisions (id, project_id, manifest) VALUES (?, ?, '{}')",
                               (cut, project.id))
            connection.execute("UPDATE projects SET cut_revision = ?, stage = 'cut_review' WHERE id = ?",
                               (cut, project.id))
            connection.execute("INSERT INTO cut_approvals (id, project_id, revision, approved_at) VALUES (?, ?, ?, ?)",
                               ("b" * 32, project.id, cut, "1970-01-01T00:00:00Z"))
        with patch.object(old_parts.edits, "_cut_media", return_value=None):
            old_parts.edits.request(principal, project.id, cut)
        edit_job = old_parts.edits.store.claim()
        edit_revision = "c" * 32
        self.assertTrue(old_parts.edits.store.publish(
            edit_job, {**edit_fixtures.synthetic_manifest(edit_job), "id": edit_revision}))
        approval = old_parts.edits.approve(principal, project.id, edit_revision)
        old_parts.close()
        with patch("hosted.persistence.sqlite.MIGRATIONS", migrations):
            from .persistence import open_database
            upgraded_db = open_database(config.database_path)
        upgraded = Composition.build(config, database=upgraded_db)
        self.addCleanup(upgraded.close)
        upgraded.style_catalog.add(account.id, project.program, "upgrade-style", "1",
                                   edit_fixtures.GUIDANCE, name="Upgraded style")
        replay = upgraded.edits.approve(principal, project.id, edit_revision)
        self.assertEqual(replay, approval)
        status = upgraded.learning.status(principal, project.id)
        self.assertEqual((status["state"], status["revision"], status["approval_id"]),
                         ("queued", edit_revision, approval["id"]))
        replay = upgraded.edits.approve(principal, project.id, edit_revision)
        self.assertEqual(replay, approval)
        with upgraded.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM learning_jobs").fetchone()[0], 1)

    def test_independent_connections_serialize_retries_and_publish_delete_both_orders(self):
        self.change("no sound", "sfx_off")
        state = self.ready()
        other = Composition.build(self.parts.config)
        self.addCleanup(other.close)
        other.learning.store.clock = self.store.clock
        ready = Barrier(2)
        def retry(parts):
            ready.wait(timeout=5)
            try:
                return parts.learning.retry(self.owner, self.project.id, self.preview, state["analysis_id"])
            except LearningError as error:
                return error.code
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(retry, (self.parts, other)))
        self.assertEqual(sum(type(r) is dict for r in results), 1)
        self.assertIn("not_found", results)
        job = self.store.claim()
        result = LocalAnalyzer().analyze(self.store.work_input(job))
        # Publication first: the independent delete waits for COMMIT, then cascades all review rows.
        entered, release = Event(), Event()
        original = self.store._request
        def pause(row):
            entered.set()
            if not release.wait(5):
                raise AssertionError("test never released publication")
            return original(row)
        confirmation = other.projects.delete_confirmation(self.owner, self.project.id)
        with patch.object(self.store, "_request", side_effect=pause), ThreadPoolExecutor(2) as pool:
            publishing = pool.submit(self.store.publish, job, result)
            self.assertTrue(entered.wait(5))
            deleting = pool.submit(other.projects.delete_project, self.owner, confirmation)
            self.assertFalse(deleting.done())
            release.set()
            self.assertTrue(publishing.result(timeout=5))
            self.assertEqual(deleting.result(timeout=5).outcome, "deleted")
        self.assertFalse(self.store.publish(job, result))
        self.assertFalse(self.valid(state))
        with self.parts.database.transaction() as connection:
            for table in ("learning_jobs", "learning_proposals"):
                self.assertEqual(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def test_competing_exact_approvals_create_one_analysis_across_connections(self):
        self.change("no sound", "sfx_off")
        other = Composition.build(self.parts.config)
        self.addCleanup(other.close)
        other.learning.store.clock = self.store.clock
        barrier = Barrier(2, timeout=5)
        def approve(parts):
            barrier.wait()
            return parts.edits.approve(self.owner, self.project.id, self.preview)
        with ThreadPoolExecutor(2) as pool:
            approvals = list(pool.map(approve, (self.parts, other)))
        self.assertEqual(approvals[0], approvals[1])
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM learning_jobs").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals").fetchone()[0], 1)

    def test_delete_first_rejects_independent_late_publication(self):
        self.change("no sound", "sfx_off")
        self.approve()
        job = self.store.claim()
        result = LocalAnalyzer().analyze(self.store.work_input(job))
        other = Composition.build(self.parts.config)
        self.addCleanup(other.close)
        confirmation = other.projects.delete_confirmation(self.owner, self.project.id)
        other.projects.delete_project(self.owner, confirmation)
        self.assertFalse(self.store.publish(job, result))
        self.assertFalse(self.store.fail(job))
        with self.assertRaises(ProjectError):
            self.learning.status(self.owner, self.project.id)

    def test_learning_analysis_never_holds_up_corrections_on_another_connection(self):
        self.change("no sound", "sfx_off")
        self.approve()
        other = Composition.build(self.parts.config)
        self.addCleanup(other.close)
        entered, release = Event(), Event()
        class SlowAnalyzer(LocalAnalyzer):
            def analyze(analyzer, request):
                entered.set()
                if not release.wait(5):
                    raise AssertionError("test did not release analysis")
                return super().analyze(request)
        other.edits._interpreter = edit_fixtures.FixtureInterpreter({"bigger": {"action": "caption_size_up"}})
        with ThreadPoolExecutor(2) as pool:
            worker = pool.submit(Worker(self.learning, SlowAnalyzer()).run_once)
            self.assertTrue(entered.wait(5))
            correction = pool.submit(other.edits.revise, self.owner, self.project.id, self.preview, "bigger", True)
            try:
                self.assertTrue(correction.result(timeout=3)[0])
            finally:
                release.set()
            self.assertTrue(worker.result(timeout=5))
        self.assertEqual(self.learning.status(self.owner, self.project.id)["state"], "stale")
        edit_job = other.edits.store.claim()
        other.edits.store.fail(edit_job, "processing_failed")
        # Reverse ordering: a committed learning proposal becomes stale as soon as correction starts.
        self.retry(self.learning.status(self.owner, self.project.id))
        self.assertTrue(Worker(self.learning).run_once())
        state = self.learning.status(self.owner, self.project.id)
        self.assertTrue(state["reviewable"])
        other.edits.revise(self.owner, self.project.id, self.preview, "bigger", True)
        self.assertIsNone(self.learning.status(self.owner, self.project.id)["result"])
        self.assertFalse(self.valid(state))

    def test_retry_checks_current_edit_approval_and_active_cut_replacement(self):
        self.change("no sound", "sfx_off")
        state = self.ready()
        with self.parts.database.transaction() as connection:
            approval = dict(connection.execute("SELECT * FROM edit_approvals").fetchone())
            connection.execute("DELETE FROM edit_approvals")
        with self.assertRaisesRegex(EditError, "edit_not_approved"):
            self.retry(state)
        self.assertFalse(self.valid(state))
        with self.parts.database.transaction() as connection:
            keys = ", ".join(approval)
            placeholders = ", ".join("?" for _ in approval)
            connection.execute(f"INSERT INTO edit_approvals ({keys}) VALUES ({placeholders})", tuple(approval.values()))
            connection.execute("INSERT INTO cut_jobs (id, project_id, account, program, source, style_pin, parent, correction, "
                               "queued_until, state) VALUES (?, ?, ?, ?, ?, ?, ?, '{}', ?, 'queued')",
                               ("3" * 32, self.project.id, *self.scope[:2], "fixture-source", approval["style_pin"],
                                approval["cut_revision"], self.h.now + 3600))
        with self.assertRaisesRegex(EditError, "cut_in_progress"):
            self.retry(state)
        self.assertFalse(self.valid(state))

    def test_lease_expiring_during_publication_rolls_back_and_releases_attempt(self):
        self.change("no sound", "sfx_off")
        self.approve()
        job = self.store.claim()
        result = LocalAnalyzer().analyze(self.store.work_input(job))
        calls = iter([self.h.now, job["expires"], job["expires"], job["expires"], job["expires"]])
        self.store.clock = lambda: next(calls, job["expires"])
        self.assertFalse(self.store.publish(job, result))
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM learning_proposals").fetchone()[0], 0)
            self.assertIsNone(connection.execute("SELECT lease FROM learning_jobs").fetchone()[0])

    def test_malformed_persisted_proposal_is_not_presented_as_current(self):
        self.change("no sound", "sfx_off")
        state = self.ready()
        with self.parts.database.transaction() as connection:
            connection.execute("UPDATE learning_proposals SET result = 'not json' WHERE id = ?", (state["proposal_id"],))
        self.assertFalse(self.valid(state))
        view = self.learning.status(self.owner, self.project.id)
        self.assertEqual((view["state"], view["error"]), ("failed", "invalid_result"))
        self.assertIsNone(view["result"])
        self.assertIsNone(view["proposal_id"])

    def test_real_approved_named_save_list_select_bridge_survives_reopen(self):
        # Create a real approved draft through the pre-existing callable flow, not fixture registration.
        references = Mock()
        references.resolve.side_effect = lambda scope, id_: ReferenceObject(id_, scope, STYLE_REFERENCE, True)
        references.open_media.side_effect = lambda *_: io.BytesIO(b"private fixture media")
        drafts = InMemoryStyleDrafts(catalog=self.parts.style_catalog.store)
        api = StyleDrafts(drafts, self.parts.admission, private_references=references, projects=self.parts.projects)
        analyzer = Mock()
        analyzer.analyze.return_value = AnalysisReport(captions=CaptionGuidance(True, 70, 6, 3, 2, "sentence"),
                                                       caption_indices=(0, 1, 2))
        pending = api.submit(self.owner, traits=["captions"], instructions="Study captions",
                             reference_ids=["ref-a", "ref-b", "ref-c"])
        worker = StyleDraftWorker(drafts, self.parts.admission, analyzer, private_references=references)
        self.assertTrue(worker.run(pending.draft_id))
        proposal = api.status(self.owner, pending.draft_id)
        self.assertEqual(api.save_style(self.owner, proposal.draft_id, version=proposal.version, name="Caption story").reason,
                         "approval_required")
        api.approve(self.owner, proposal.draft_id, version=proposal.version)
        saved = api.save_style(self.owner, proposal.draft_id, version=proposal.version, name="Caption story")
        self.assertEqual(saved.outcome, "saved")
        cold = Composition.build(self.parts.config)
        self.addCleanup(cold.close)
        self.assertIn(saved.style, cold.style_drafts.list_styles(self.owner).styles)
        self.assertEqual(cold.style_drafts.save_style(self.owner, proposal.draft_id, version=proposal.version,
                                                     name="Caption story"), saved)
        # Select a fresh project by freeing the existing slot. Catalog entries survive deletion.
        confirmation = self.parts.projects.delete_confirmation(self.owner, self.project.id)
        self.parts.projects.delete_project(self.owner, confirmation)
        project = cold.projects.claim(self.owner, "named-learning-project").project
        selected = cold.style_drafts.select_style(self.owner, project.id, style_id=saved.style.id,
                                                   version=saved.style.version, instructions="Only this project")
        self.assertEqual(selected.outcome, "selected")
        scope = (project.account, project.program, project.id)
        snapshot = cold.style_catalog.resolve(scope, selected.project.style_pin)
        self.assertEqual(snapshot.style_id, saved.style.id)
        self.assertEqual(snapshot.instructions, "Only this project")
        self.assertEqual(snapshot.guidance["captions"]["size_pct"], 6)
        # Drive the selected named style all the way through exact edit approval and learning.
        with cold.database.transaction() as connection:
            connection.execute("INSERT INTO cut_revisions (id, project_id, manifest) VALUES (?, ?, '{}')",
                               ("e" * 32, project.id))
            connection.execute("UPDATE projects SET cut_revision = ?, stage = 'cut_review' WHERE id = ?",
                               ("e" * 32, project.id))
        cold.cuts.approve(self.owner, project.id, "e" * 32)
        with patch.object(cold.edits, "_cut_media", return_value=None):
            cold.edits.request(self.owner, project.id, "e" * 32)
        initial_job = cold.edits.store.claim()
        initial = {**edit_fixtures.synthetic_manifest(initial_job), "id": "1" * 32}
        self.assertTrue(cold.edits.store.publish(initial_job, initial))
        cold.edits._interpreter = edit_fixtures.FixtureInterpreter({"bigger captions": {"action": "caption_size_up"}})
        cold.edits.revise(self.owner, project.id, "1" * 32, "bigger captions", True)
        changed_job = cold.edits.store.claim()
        changed = {**edit_fixtures.synthetic_revision_manifest(changed_job), "id": "2" * 32}
        self.assertTrue(cold.edits.store.publish(changed_job, changed))
        cold.edits.approve(self.owner, project.id, "2" * 32)
        self.assertTrue(Worker(cold.learning).run_once())
        state = cold.learning.status(self.owner, project.id)
        self.assertEqual(state["state"], "ready", state)
        self.assertEqual(state["style"]["name"], saved.style.name)
        self.assertEqual(state["result"]["candidates"][0]["value"], 9)
        self.assertIn("video_instructions", [x["reason"] for x in state["result"]["exclusions"]])
        self.assertIn(saved.style, cold.style_drafts.list_styles(self.owner).styles)


if __name__ == "__main__":
    unittest.main()
