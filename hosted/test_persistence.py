"""The durable adapters keep the callable contracts across a restart."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_persistence")

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from unittest.mock import patch

from .access import InMemoryWaitlist, LinkRecord, Principal
from .admission import DEVELOPMENT, GRANTED, TEST_GRANT, EventRecord, Grant, GrantEvent
from .cuts import CutError
from .edits import EditError
from .entitlements import (
    PROGRAM, Entitlements, InMemoryUsageLedger, PolicyRecord, SCOPE_ACCOUNT, SCOPE_PROGRAM,
)
from .persistence import (
    SCHEMA_VERSION, Database, SqliteAccounts, SqliteCuts, SqliteEdits, SqliteEventLog, SqliteGrants,
    SqliteLinks, SqliteMasterHistory, SqlitePolicyStore, SqliteProjects, SqliteSessions,
)
from .persistence.sqlite import MIGRATIONS
from .projects import (
    CREATED, DELETED, DENIED, REPLAYED, PROJECT_NOT_IN_SETUP, STALE_CONFIRMATION,
    STYLE_PIN_CONFLICT, UNKNOWN_PROJECT,
    DeleteConfirmation, ProjectError, Projects, StylePin,
)

NOW = datetime(2026, 11, 22, 9, tzinfo=timezone.utc)
SECRET = b"p" * 48


class Clock:
    def __init__(self, at=NOW):
        self.at = at

    def __call__(self):
        return self.at


class Fixture:
    """One durable composition over a real database file, reopenable at the same path."""

    def __init__(self, root, *, capacity=1, master_allowance=1):
        self.root = Path(root)
        self.path = self.root / "kembar.sqlite3"
        self.open(capacity=capacity, master_allowance=master_allowance)

    def open(self, *, capacity=None, master_allowance=None, seed=None):
        self.db = Database(self.path)
        self.db.migrate()
        self.policies = SqlitePolicyStore(self.db)
        if capacity is not None:
            seed = PolicyRecord("early-access:v1", SCOPE_PROGRAM, PROGRAM,
                                capacity, master_allowance, datetime(1970, 1, 1, tzinfo=timezone.utc))
        if seed is not None and not self.policies.records(SCOPE_PROGRAM, PROGRAM):
            self.policies.add(seed)
        self.master_history = SqliteMasterHistory(self.db)
        self.store = SqliteProjects(self.db, self.master_history, SECRET)
        self.entitlements = Entitlements(self.policies, self.store, program=PROGRAM)
        self.accounts = SqliteAccounts(self.db)
        self.links = SqliteLinks(self.db)
        self.sessions = SqliteSessions(self.db)
        self.grants = SqliteGrants(self.db)
        self.events = SqliteEventLog(self.db)
        self.waitlist = InMemoryWaitlist(["creator@example.com", "other@example.com"])
        from .admission import Admission
        self.admission = Admission(DEVELOPMENT, self.waitlist, self.accounts, self.grants, self.events)
        self.projects = Projects(self.store, self.admission, self.entitlements, clock=Clock())
        return self

    def close(self):
        self.db.close()

    def reopen(self):
        self.close()
        return self.open()

    def sign_in(self, address="creator@example.com"):
        account = self.accounts.account_for(address, NOW)
        session = self.sessions.issue(account.id, NOW)
        return Principal(account.id, account.address, session.id, NOW)

    def grant(self, principal, event_id="local-1"):
        return self.admission.accept(GrantEvent(event_id, TEST_GRANT, DEVELOPMENT,
                                                principal.account, NOW))

    def cleanup(self):
        self.close()
        import shutil
        shutil.rmtree(self.root)


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="kembar-store-"))
        self.fixture = Fixture(self.root)
        self.creator = self.fixture.sign_in()
        self.fixture.grant(self.creator)

    def tearDown(self):
        self.fixture.cleanup()

    def test_migrations_are_recorded_and_idempotent(self):
        expected = ("001_initial", "002_style_pin_and_environment", "003_cut_review",
                    "004_cut_approvals", "005_styled_previews", "006_edit_revisions", "007_edit_approvals",
                    "008_learning_proposals", "009_stills_approval", "010_visual_prep",
                    "011_visual_endpoint", "012_taste_preferences", "013_editor_timeline", "014_master_renders",
                    "015_cut_progress")
        self.assertEqual(SCHEMA_VERSION, "015_cut_progress")
        self.assertEqual(self.fixture.db.migrations(), expected)
        self.fixture.db.migrate()
        self.assertEqual(self.fixture.db.migrations(), expected)
        with self.fixture.db.transaction() as connection:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(projects)")}
            tables = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
            fields = {table: {row["name"] for row in connection.execute(
                f"PRAGMA table_info({table})")} for table in ("edit_jobs", "edit_revisions")}
        self.assertIn("edit_revision", columns)
        self.assertIn("edit_jobs", tables)
        self.assertIn("edit_revisions", tables)
        self.assertIn("edit_revision_turns", tables)
        self.assertIn("edit_approvals", tables)
        for table in ("named_styles", "named_style_versions", "learning_jobs", "learning_proposals"):
            self.assertIn(table, tables)
        for table in ("edit_jobs", "edit_revisions"):
            for column in ("parent", "target", "request", "request_digest", "operation",
                           "decision_digest", "model", "prompt_sha256", "detail", "applied_operations"):
                self.assertIn(column, fields[table], f"{table}.{column}")

    def test_cut_approval_migration_preserves_legacy_draft_without_approving_it(self):
        legacy_dir = self.enterContext(tempfile.TemporaryDirectory())
        legacy_migrations = Path(legacy_dir) / "migrations"
        legacy_migrations.mkdir()
        for name in ("001_initial.sql", "002_style_pin_and_environment.sql", "003_cut_review.sql"):
            (legacy_migrations / name).write_bytes((MIGRATIONS / name).read_bytes())
        with patch("hosted.persistence.sqlite.MIGRATIONS", legacy_migrations):
            legacy = Fixture(legacy_dir)
        self.addCleanup(legacy.close)
        creator = legacy.sign_in()
        legacy.grant(creator, "legacy")
        project = legacy.projects.claim(creator, "legacy-draft").project
        revision = "a" * 32
        with legacy.db.transaction() as connection:
            connection.execute("INSERT INTO cut_revisions (id, project_id, manifest) VALUES (?, ?, ?)",
                               (revision, project.id, '{"tokens":[]}'))
            connection.execute("UPDATE projects SET stage = 'cut_review', cut_revision = ? WHERE id = ?",
                               (revision, project.id))
        legacy.db.migrate()
        cuts = SqliteCuts(legacy.store)
        cuts.clock = lambda: 1000.0
        scope = (project.account, project.program, project.id)
        self.assertEqual(cuts.revision(scope, revision), {"tokens": []})
        self.assertIsNone(cuts.status(scope)[-1])
        saved = cuts.approve(scope, revision)
        self.assertEqual(saved["approved_at"], "1970-01-01T00:16:40Z")
        legacy.reopen()
        cuts = SqliteCuts(legacy.store)
        self.assertEqual(cuts.status(scope)[-1], saved)
        self.assertEqual(cuts.styling_eligibility(scope, revision), saved)

    def test_correction_and_styling_dispatch_serialize_across_connections(self):
        project = self.fixture.projects.claim(self.creator, "styling-race").project
        scope = project.account, project.program, project.id
        revision = "a" * 32
        db = self.fixture.db
        cuts = SqliteCuts(self.fixture.store)
        with db.transaction() as connection:
            connection.execute("CREATE TABLE test_dispatch (revision TEXT NOT NULL, approval TEXT NOT NULL)")
            connection.execute("INSERT INTO cut_revisions (id, project_id, manifest) VALUES (?, ?, '{}')",
                               (revision, project.id))
            connection.execute(
                "UPDATE projects SET stage = 'cut_review', source = 'raw', style_pin = '{}', cut_revision = ? "
                "WHERE id = ?", (revision, project.id))
        approval = cuts.approve(scope, revision)

        def correction(store):
            return store.request(scope, revision, lambda parent: {"pause": 0.12}, lambda source: None)

        def record_dispatch(connection, saved):
            connection.execute("INSERT INTO test_dispatch VALUES (?, ?)", (saved["revision"], saved["id"]))
            connection.execute("UPDATE projects SET stage = 'styling' WHERE id = ?", (project.id,))

        with closing(Database(self.fixture.path)) as other, ThreadPoolExecutor(max_workers=1) as pool:
            other_cuts = SqliteCuts(SqliteProjects(other, SqliteMasterHistory(other), SECRET))
            attempting = Event()
            with other.transaction() as connection:
                connection.set_trace_callback(lambda sql: attempting.set() if sql == "BEGIN IMMEDIATE" else None)

            def other_dispatch():
                with other.transaction() as connection:
                    saved = other_cuts.require_styling_approval(connection, scope, revision)
                    record_dispatch(connection, saved)

            # A correction wins the first transaction; dispatch sees pending work.
            with db.transaction() as connection:
                job, _ = correction(cuts)
                contender = pool.submit(other_dispatch)
                self.assertTrue(attempting.wait(5))
                self.assertFalse(contender.done())
            with self.assertRaisesRegex(CutError, "^cut_in_progress$"):
                contender.result(timeout=5)
            with db.transaction() as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM test_dispatch").fetchone()[0], 0)
            claimed = cuts.claim()
            self.assertEqual(claimed["id"], job)
            self.assertTrue(cuts.fail(claimed, "processing_failed"))

            # Dispatch wins the second transaction; the correction sees a new stage.
            attempting.clear()
            with db.transaction() as connection:
                saved = cuts.require_styling_approval(connection, scope, revision)
                contender = pool.submit(correction, other_cuts)
                self.assertTrue(attempting.wait(5))
                self.assertFalse(contender.done())
                record_dispatch(connection, saved)
            with self.assertRaisesRegex(CutError, "^not_ready$"):
                contender.result(timeout=5)
        with db.transaction() as connection:
            self.assertEqual([tuple(row) for row in connection.execute("SELECT * FROM test_dispatch")],
                             [(revision, approval["id"])])
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM cut_jobs").fetchone()[0], 1)

    def test_real_cut_and_edit_dispatches_admit_only_one_replacement_across_connections(self):
        from .edits import snapshot_style

        project = self.fixture.projects.claim(self.creator, "real-replacement-race").project
        scope = project.account, project.program, project.id
        revision = "b" * 32
        with self.fixture.db.transaction() as connection:
            connection.execute("INSERT INTO cut_revisions (id, project_id, manifest) VALUES (?, ?, '{}')",
                               (revision, project.id))
            connection.execute("INSERT INTO cut_approvals (id, project_id, revision, approved_at) "
                               "VALUES (?, ?, ?, ?)", ("c" * 32, project.id, revision, "now"))
            connection.execute(
                "UPDATE projects SET stage = 'cut_review', source = 'raw', style_pin = ?, cut_revision = ? "
                "WHERE id = ?", (json.dumps({"style_id": "style", "version": "1", "instructions": None}),
                                  revision, project.id))

        def resolve(_scope, pin):
            return snapshot_style(pin, {})

        for edit_first in (False, True):
            with self.subTest(edit_first=edit_first):
                with self.fixture.db.transaction() as connection:
                    connection.execute("DELETE FROM cut_jobs WHERE project_id = ?", (project.id,))
                    connection.execute("DELETE FROM edit_jobs WHERE project_id = ?", (project.id,))
                    connection.execute("UPDATE projects SET stage = 'cut_review', edit_revision = NULL WHERE id = ?",
                                       (project.id,))
                with closing(Database(self.fixture.path)) as other, ThreadPoolExecutor(1) as pool:
                    other_projects = SqliteProjects(other, SqliteMasterHistory(other), SECRET)
                    other_cuts = SqliteCuts(other_projects)
                    other_edits = SqliteEdits(other_projects, other_cuts)
                    cuts = SqliteCuts(self.fixture.store)
                    edits = SqliteEdits(self.fixture.store, cuts)
                    entered = Event()
                    with other.transaction() as connection:
                        connection.set_trace_callback(lambda sql: entered.set()
                                                      if sql == "BEGIN IMMEDIATE" else None)

                    def local_cut():
                        return cuts.request(scope, revision, lambda _: {"pause": 0.12}, lambda _: None)

                    def remote_cut():
                        return other_cuts.request(scope, revision, lambda _: {"pause": 0.12}, lambda _: None)

                    def local_edit():
                        return edits.request(scope, revision, resolve, lambda *_: None)

                    def remote_edit():
                        return other_edits.request(scope, revision, resolve, lambda *_: None)

                    first = local_edit if edit_first else local_cut
                    second = remote_cut if edit_first else remote_edit
                    with self.fixture.db.transaction():
                        admitted = first()
                        contender = pool.submit(second)
                        self.assertTrue(entered.wait(5))
                        self.assertFalse(contender.done())
                    with self.assertRaisesRegex((EditError, CutError),
                                                "^(cut_in_progress|edit_in_progress)$"):
                        contender.result(timeout=5)
                    with self.fixture.db.transaction() as connection:
                        self.assertEqual(connection.execute(
                            "SELECT COUNT(*) FROM cut_jobs WHERE project_id = ?", (project.id,)).fetchone()[0],
                            0 if edit_first else 1)
                        self.assertEqual(connection.execute(
                            "SELECT COUNT(*) FROM edit_jobs WHERE project_id = ?", (project.id,)).fetchone()[0],
                            1 if edit_first else 0)

    def test_policy_versions_are_durable_and_unique(self):
        record = PolicyRecord("v2", SCOPE_ACCOUNT, self.creator.account, 2, 1, NOW)
        self.fixture.policies.add(record)
        with self.assertRaises(ValueError):
            self.fixture.policies.add(record)
        self.fixture.reopen()
        self.assertEqual([r.version for r in self.fixture.policies.records(
            SCOPE_ACCOUNT, self.creator.account)], ["v2"])

    def test_accounts_links_and_sessions(self):
        other = self.fixture.accounts.account_for("creator@example.com", NOW)
        self.assertEqual(other.id, self.creator.account)
        record = LinkRecord("creator@example.com", "a" * 64, NOW, NOW + timedelta(minutes=10))
        self.assertEqual(self.fixture.links.add(record), record)
        with self.assertRaises(ValueError):
            self.fixture.links.add(record)
        self.assertEqual(self.fixture.links.by_digest("a" * 64), record)
        self.assertTrue(self.fixture.links.claim("a" * 64, NOW))
        self.assertFalse(self.fixture.links.claim("a" * 64, NOW))
        claimed = self.fixture.links.by_digest("a" * 64)
        self.assertTrue(claimed.consumed)
        self.assertEqual(len(self.fixture.links.for_address("creator@example.com")), 1)

        session = self.fixture.sessions.by_id(self.creator.session)
        self.assertEqual(session.account, self.creator.account)
        self.assertTrue(self.fixture.sessions.revoke(self.creator.session))
        self.assertIsNone(self.fixture.sessions.by_id(self.creator.session))

    def test_session_and_grant_survive_restart(self):
        self.fixture.reopen()
        self.assertIsNotNone(self.fixture.sessions.by_id(self.creator.session))
        grant = self.fixture.grants.for_account(DEVELOPMENT, self.creator.account, PROGRAM)
        self.assertIsNotNone(grant)
        decision = self.fixture.admission.evaluate(self.creator)
        self.assertTrue(decision.allowed)

    def test_grants_never_regress_and_events_are_unique(self):
        older = Grant(DEVELOPMENT, self.creator.account, PROGRAM, TEST_GRANT,
                      NOW - timedelta(hours=1), "older")
        self.assertEqual(self.fixture.grants.put(older).event_id, "local-1")
        newer = Grant(DEVELOPMENT, self.creator.account, PROGRAM, TEST_GRANT,
                      NOW + timedelta(minutes=1), "newer")
        self.assertEqual(self.fixture.grants.put(newer).event_id, "newer")

        event = GrantEvent("event-1", TEST_GRANT, DEVELOPMENT, self.creator.account, NOW)
        first = EventRecord(event, GRANTED, None, NOW)
        second = EventRecord(replace(event), GRANTED, None, NOW)
        self.assertTrue(self.fixture.events.claim(first))
        self.assertFalse(self.fixture.events.claim(second))
        self.assertEqual(self.fixture.events.for_event("event-1").outcome, GRANTED)

    def test_projects_create_replay_and_capacity(self):
        self.assertEqual(self.fixture.projects.claim(self.creator, "command-0001").outcome, CREATED)
        replay = self.fixture.projects.claim(self.creator, "command-0001")
        self.assertEqual(replay.outcome, REPLAYED)
        denied = self.fixture.projects.claim(self.creator, "command-0002")
        self.assertEqual(denied.outcome, DENIED)
        self.assertEqual(denied.reason, "project_capacity_reached")
        saved = self.fixture.projects.saved(self.creator)
        self.assertEqual(saved.state, "occupied")
        self.assertEqual(saved.project_allowance.used, 1)
        self.assertEqual(saved.master_allowance.used, 0)

    def test_project_survives_restart(self):
        created = self.fixture.projects.claim(self.creator, "command-0001").project
        self.fixture.reopen()
        reopened = self.fixture.projects.open(self.creator, created.id)
        self.assertEqual(reopened, created)
        self.assertEqual(self.fixture.projects.claim(self.creator, "command-0001").outcome, REPLAYED)

    def test_confirmation_key_is_not_process_local(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        preview = self.fixture.projects.delete_confirmation(self.creator, project.id)
        saved = (preview.project_id, preview.contents, preview.message, preview.token)
        self.fixture.reopen()
        opened = self.fixture.projects.open(self.creator, project.id)
        confirmation = DeleteConfirmation(self.creator.account, PROGRAM, saved[0], saved[1], saved[2],
                                          opened, saved[3])
        result = self.fixture.projects.delete_project(self.creator, confirmation)
        self.assertEqual(result.outcome, DELETED)

    def test_stale_preview_does_not_delete(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        preview = self.fixture.projects.delete_confirmation(self.creator, project.id)
        self.fixture.store.attach_source_if_empty(self.creator.account, PROGRAM, project.id, "raw_" + "b" * 64)
        opened = self.fixture.projects.open(self.creator, project.id)
        result = self.fixture.projects.delete_project(
            self.creator, replace(preview, project=opened))
        self.assertEqual(result.outcome, STALE_CONFIRMATION)
        self.assertIsNotNone(self.fixture.projects.open(self.creator, project.id))

    def test_deletion_frees_the_slot_and_keeps_master_usage(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        self.fixture.store.append_master_consumption(self.creator.account, at=NOW, reference="published")
        preview = self.fixture.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.fixture.projects.delete_project(self.creator, preview).outcome, DELETED)
        saved = self.fixture.projects.saved(self.creator)
        self.assertEqual(saved.state, "empty")
        self.assertEqual(saved.project_allowance.used, 0)
        self.assertEqual(saved.master_allowance.used, 1)
        self.assertEqual(self.fixture.projects.claim(self.creator, "command-0002").outcome, CREATED)
        # The retired command cannot create a replacement.
        self.assertEqual(self.fixture.projects.claim(self.creator, "command-0001").outcome, DELETED)
        with self.assertRaises(ProjectError):
            self.fixture.projects.open(self.creator, project.id)

    def test_deleted_confirmation_retry_is_stable(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        preview = self.fixture.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.fixture.projects.delete_project(self.creator, preview).outcome, DELETED)
        self.assertEqual(self.fixture.projects.delete_project(self.creator, preview).outcome, DELETED)
        forged = replace(preview, contents="0" * 64)
        with self.assertRaises(ProjectError):
            self.fixture.projects.delete_project(self.creator, forged)

    def test_attachment_is_idempotent_and_scoped(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        source = "raw_" + "c" * 64
        attached = self.fixture.store.attach_source_if_empty(
            self.creator.account, PROGRAM, project.id, source)
        self.assertEqual(attached.source, source)
        self.assertEqual(self.fixture.store.attach_source_if_empty(
            self.creator.account, PROGRAM, project.id, source).source, source)
        self.assertIsNone(self.fixture.store.attach_source_if_empty(
            self.creator.account, PROGRAM, project.id, "raw_" + "d" * 64))
        self.assertIsNone(self.fixture.store.attach_source_if_empty(
            self.creator.account, PROGRAM, "f" * 32, source))

    def test_style_pin_survives_restart_and_is_idempotent(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        pin = StylePin("style-1", "v1", "Keep the opening under three seconds.")
        pinned = self.fixture.store.pin_setup_style(self.creator.account, PROGRAM, project.id, pin)
        self.assertEqual(pinned.style_pin, pin)
        # Selecting the same saved version again is stable, not a conflict.
        self.assertEqual(self.fixture.store.pin_setup_style(
            self.creator.account, PROGRAM, project.id, pin).style_pin, pin)
        self.fixture.reopen()
        reopened = self.fixture.projects.open(self.creator, project.id)
        self.assertEqual(reopened.style_pin, pin)
        # Instructions stay on the project, so the pin is compared without them.
        self.assertEqual(self.fixture.store.pin_setup_style(
            self.creator.account, PROGRAM, project.id, pin).style_pin, pin)

    def test_a_different_style_pin_is_a_conflict_and_keeps_the_record(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        first = StylePin("style-1", "v1")
        self.fixture.store.pin_setup_style(self.creator.account, PROGRAM, project.id, first)
        with self.assertRaises(ProjectError) as caught:
            self.fixture.store.pin_setup_style(
                self.creator.account, PROGRAM, project.id, StylePin("style-2", "v1"))
        self.assertEqual(caught.exception.reason, STYLE_PIN_CONFLICT)
        self.assertEqual(self.fixture.projects.open(self.creator, project.id).style_pin, first)

    def test_style_pin_is_scoped_and_requires_the_setup_stage(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        pin = StylePin("style-1", "v1")
        with self.assertRaises(ProjectError) as caught:
            self.fixture.store.pin_setup_style(self.creator.account, PROGRAM, "f" * 32, pin)
        self.assertEqual(caught.exception.reason, UNKNOWN_PROJECT)
        other = self.fixture.sign_in("other@example.com")
        self.fixture.grant(other, event_id="local-2")
        with self.assertRaises(ProjectError) as caught:
            self.fixture.store.pin_setup_style(other.account, PROGRAM, project.id, pin)
        self.assertEqual(caught.exception.reason, UNKNOWN_PROJECT)
        self.assertIsNone(self.fixture.projects.open(self.creator, project.id).style_pin)
        # Advancing the stage is a later story's write path; prove the guard with the stored row.
        with self.fixture.db.transaction() as connection:
            connection.execute("UPDATE projects SET stage = 'editing' WHERE id = ?", (project.id,))
        with self.assertRaises(ProjectError) as caught:
            self.fixture.store.pin_setup_style(self.creator.account, PROGRAM, project.id, pin)
        self.assertEqual(caught.exception.reason, PROJECT_NOT_IN_SETUP)
        self.assertIsNone(self.fixture.projects.open(self.creator, project.id).style_pin)

    def test_environment_binding_is_durable(self):
        # Composition already bound the database in Fixture.open.
        with self.assertRaises(ValueError):
            self.fixture.store.bind_environment("production")
        self.fixture.reopen()
        with self.assertRaises(ValueError):
            self.fixture.store.bind_environment("production")
        self.fixture.store.bind_environment(DEVELOPMENT)

    def test_publication_fence_blocks_after_deletion(self):
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        with self.fixture.store.publication_fence(self.creator.account, PROGRAM, project.id) as live:
            self.assertEqual(live.id, project.id)
            self.fixture.store.append_master_consumption(self.creator.account, at=NOW)
        preview = self.fixture.projects.delete_confirmation(self.creator, project.id)
        self.fixture.projects.delete_project(self.creator, preview)
        with self.fixture.store.publication_fence(self.creator.account, PROGRAM, project.id) as gone:
            self.assertIsNone(gone)
        self.assertEqual(self.fixture.store.masters_consumed(self.creator.account), 1)

    def test_resolver_must_use_this_store(self):
        wrong = Entitlements(self.fixture.policies, InMemoryUsageLedger(), program=PROGRAM)
        with self.assertRaises(ValueError):
            Projects(self.fixture.store, self.fixture.admission, wrong)

    def test_foreign_project_is_not_visible(self):
        other = self.fixture.sign_in("other@example.com")
        self.fixture.grant(other, event_id="local-2")
        project = self.fixture.projects.claim(self.creator, "command-0001").project
        with self.assertRaises(ProjectError):
            self.fixture.projects.open(other, project.id)
        self.assertIsNone(self.fixture.store.by_id(other.account, PROGRAM, project.id))

    def test_concurrent_create_is_one_project(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(
                lambda command: self.fixture.projects.claim(self.creator, command).outcome,
                ("command-aaaa", "command-aaaa")))
        self.assertEqual(sorted(outcomes), [CREATED, REPLAYED])
        self.assertEqual(self.fixture.store.projects_held(self.creator.account, PROGRAM), 1)

    def test_store_requires_a_real_confirmation_secret(self):
        with self.assertRaises(ValueError):
            SqliteProjects(self.fixture.db, self.fixture.master_history, b"short")


class MigrationTests(unittest.TestCase):
    def test_a_broken_migration_rolls_back(self):
        root = Path(tempfile.mkdtemp(prefix="kembar-migrate-"))
        try:
            database = Database(root / "db.sqlite3")
            try:
                with database.transaction() as connection:
                    connection.execute("CREATE TABLE demo (id TEXT)")
                    connection.execute("INSERT INTO demo VALUES ('one')")
                    raise RuntimeError("stop")
            except RuntimeError:
                pass
            with database.transaction() as connection:
                with self.assertRaises(Exception):
                    connection.execute("SELECT 1 FROM demo")
            database.close()
        finally:
            for path in sorted(root.rglob("*"), reverse=True):
                path.unlink() if path.is_file() else path.rmdir()
            root.rmdir()


class StyledPreviewPersistenceTests(unittest.TestCase):
    """Styling dispatch and cut/deletion writers serialize on the same durable transaction."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="kembar-edit-store-"))
        self.fixture = Fixture(self.root, capacity=2)
        self.creator = self.fixture.sign_in()
        self.fixture.grant(self.creator)
        self.cuts = SqliteCuts(self.fixture.store)
        self.edits = SqliteEdits(self.fixture.store, self.cuts)

    def tearDown(self):
        self.fixture.cleanup()

    def prepare(self, command):
        project = self.fixture.projects.claim(self.creator, command).project
        self.fixture.store.pin_setup_style(project.account, project.program, project.id,
                                           StylePin("style", "1"))
        revision = hashlib.sha256(command.encode()).hexdigest()
        with self.fixture.db.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, NULL, ?)",
                (revision, project.id, "{}"))
            connection.execute(
                "INSERT INTO cut_approvals (id, project_id, revision, approved_at) VALUES (?, ?, ?, ?)",
                (hashlib.sha256(revision.encode()).hexdigest(), project.id, revision,
                 "1970-01-01T00:00:00Z"))
            connection.execute("UPDATE projects SET stage = 'cut_review', source = 'raw-fixture', cut_revision = ? WHERE id = ?",
                               (revision, project.id))
        confirmation = self.fixture.projects.delete_confirmation(self.creator, project.id)
        return project, revision, confirmation

    def test_independent_cut_poll_does_not_exhaust_a_three_attempt_edit(self):
        from .edits import snapshot_style

        project, revision, _ = self.prepare("three-attempt-edit")
        scope = project.account, project.program, project.id
        cuts = SqliteCuts(self.fixture.store)
        edits = SqliteEdits(self.fixture.store, cuts, max_attempts=3)
        edits.request(scope, revision, lambda _scope, pin: snapshot_style(pin, {}), lambda *_: None)
        job = edits.claim()
        self.assertEqual(job["attempt"], 1)
        with closing(Database(self.fixture.path)) as other:
            other_cuts = SqliteCuts(SqliteProjects(other, SqliteMasterHistory(other), SECRET))
            edits.clock = lambda: job["expires"]
            other_cuts.clock = lambda: job["expires"]
            other_cuts.status(scope)
            job = edits.claim()
            self.assertEqual(job["attempt"], 2)
            edits.clock = lambda: job["expires"]
            other_cuts.clock = lambda: job["expires"]
            other_cuts.status(scope)
            job = edits.claim()
            self.assertEqual(job["attempt"], 3)

    def test_cut_poll_expires_only_the_requested_projects_edit_jobs(self):
        from .edits import snapshot_style

        first, first_cut, _ = self.prepare("scoped-expiry-a")
        second, second_cut, _ = self.prepare("scoped-expiry-b")
        cuts = SqliteCuts(self.fixture.store)
        edits = SqliteEdits(self.fixture.store, cuts, max_attempts=3)
        resolve = lambda _scope, pin: snapshot_style(pin, {})
        first_scope = first.account, first.program, first.id
        second_scope = second.account, second.program, second.id
        edits.request(first_scope, first_cut, resolve, lambda *_: None)
        edits.request(second_scope, second_cut, resolve, lambda *_: None)
        first_job = edits.claim()
        second_job = edits.claim()
        self.assertEqual((first_job["project_id"], second_job["project_id"]), (first.id, second.id))
        future = max(first_job["expires"], second_job["expires"])
        edits.clock = lambda: future
        cuts.clock = lambda: future
        cuts.status(first_scope)
        with self.fixture.db.transaction() as connection:
            self.assertEqual(connection.execute(
                "SELECT state FROM edit_jobs WHERE id = ?", (first_job["id"],)).fetchone()[0], "queued")
            self.assertEqual(connection.execute(
                "SELECT state FROM edit_jobs WHERE id = ?", (second_job["id"],)).fetchone()[0], "running")

    def publish_review(self, project, revision, edits=None):
        from .edits import snapshot_style
        from .test_edits import synthetic_manifest
        edits = edits or self.edits
        scope = project.account, project.program, project.id
        edits.request(scope, revision, lambda scope, pin: snapshot_style(pin, {}), lambda *_: None)
        job = edits.claim()
        preview = hashlib.sha256(project.id.encode()).hexdigest()[:32]
        self.assertTrue(edits.publish(job, {**synthetic_manifest(job), "id": preview}))
        return scope, preview

    def test_additive_edit_approval_migration_preserves_preview_and_reopens_stable_event(self):
        # Build a database at the exact previous schema, with a published preview and no approval.
        legacy_dir = self.enterContext(tempfile.TemporaryDirectory())
        migrations = Path(legacy_dir) / "migrations"
        migrations.mkdir()
        for source in MIGRATIONS.glob("*.sql"):
            if source.name < "007":
                (migrations / source.name).write_bytes(source.read_bytes())
        with patch("hosted.persistence.sqlite.MIGRATIONS", migrations):
            legacy = Fixture(legacy_dir)
        self.addCleanup(legacy.close)
        owner = legacy.sign_in()
        legacy.grant(owner)
        original_fixture, original_cuts, original_edits, original_creator = (
            self.fixture, self.cuts, self.edits, self.creator)
        try:
            self.fixture, self.creator = legacy, owner
            self.cuts = SqliteCuts(legacy.store)
            self.edits = SqliteEdits(legacy.store, self.cuts)
            project, revision, _ = self.prepare("legacy-edit")
            scope, preview = self.publish_review(project, revision)
            before = self.edits.revision(scope, preview)
            legacy.db.migrate()
            self.assertEqual(self.edits.revision(scope, preview), before)
            with legacy.db.transaction() as connection:
                self.assertIsNone(self.edits._approval(connection, project.id, preview))
            with self.assertRaisesRegex(EditError, "^edit_not_approved$"):
                self.edits.prerequisite(scope, preview)
            saved = self.edits.approve(scope, preview)
            legacy.reopen()
            reopened = SqliteEdits(legacy.store, SqliteCuts(legacy.store))
            self.assertEqual(reopened.approve(scope, preview), saved)
            self.assertEqual(reopened.prerequisite(scope, preview), saved)
            self.assertEqual(reopened.revision(scope, preview), before)
        finally:
            self.fixture, self.cuts, self.edits, self.creator = (
                original_fixture, original_cuts, original_edits, original_creator)

    def test_duplicate_edit_approval_uses_one_event_across_independent_connections(self):
        project, revision, _ = self.prepare("duplicate-edit-approval")
        scope, preview = self.publish_review(project, revision)
        with closing(Database(self.fixture.path)) as other, ThreadPoolExecutor(2) as pool:
            projects = SqliteProjects(other, SqliteMasterHistory(other), SECRET)
            other_edits = SqliteEdits(projects, SqliteCuts(projects))
            first = pool.submit(self.edits.approve, scope, preview)
            second = pool.submit(other_edits.approve, scope, preview)
            self.assertEqual(first.result(timeout=5), second.result(timeout=5))
        with self.fixture.db.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals").fetchone()[0], 1)

    def test_edit_approval_and_guarded_dispatch_serialize_with_replacement_and_deletion(self):
        from .edit_interpretation import PROMPT_SHA256, interpreted_action
        from .edits import detail_from_manifest

        with self.fixture.db.transaction() as connection:
            connection.execute("CREATE TABLE test_edit_dispatch (revision TEXT, approval TEXT)")
        for invalidation in ("cut", "edit", "delete"):
            for consumer in (False, True):
                for authorize_first in (False, True):
                    with self.subTest(invalidation=invalidation, consumer=consumer,
                                      authorize_first=authorize_first):
                        project, cut, _ = self.prepare(f"race-{invalidation}-{consumer}-{authorize_first}")
                        scope, preview = self.publish_review(project, cut)
                        if consumer:
                            self.edits.approve(scope, preview)
                        with closing(Database(self.fixture.path)) as other, ThreadPoolExecutor(1) as pool:
                            projects = SqliteProjects(other, SqliteMasterHistory(other), SECRET)
                            cuts = SqliteCuts(projects)
                            edits = SqliteEdits(projects, cuts)
                            attempting = Event()
                            with other.transaction() as connection:
                                connection.set_trace_callback(
                                    lambda sql: attempting.set() if sql == "BEGIN IMMEDIATE" else None)

                            def authorize(db, store):
                                with db.transaction() as connection:
                                    if consumer:
                                        saved = store.require_edit_approval(connection, scope, preview)
                                        connection.execute("INSERT INTO test_edit_dispatch VALUES (?, ?)",
                                                           (preview, saved["id"]))
                                        return saved
                                    return store.approve(scope, preview)

                            def invalidate(db, store, cut_store, project_store):
                                with db.transaction() as connection:
                                    if invalidation == "delete":
                                        confirmation = project_store.delete_confirmation(*scope)
                                        return project_store.delete_project(
                                            project.account, project.program, confirmation, lambda: NOW)
                                    if invalidation == "cut":
                                        return cut_store.request(scope, cut, lambda _: {"pause": 0.12}, lambda _: None)
                                    manifest = store.revision(scope, preview)
                                    detail = detail_from_manifest(manifest, {})
                                    detail["sound"] = "off"
                                    return store.revise(scope, preview, "no sound",
                                                        interpreted_action({"action": "sfx_off"}),
                                                        {"target": "sound", "action": "sfx_off",
                                                         "detail": detail, "guidance": None},
                                                        "fixture", PROMPT_SHA256)

                            with self.fixture.db.transaction() as connection:
                                before = connection.execute("SELECT count(*) FROM test_edit_dispatch").fetchone()[0]
                                if authorize_first:
                                    saved = authorize(self.fixture.db, self.edits)
                                    contender = pool.submit(invalidate, other, edits, cuts, projects)
                                else:
                                    invalidate(self.fixture.db, self.edits, self.cuts, self.fixture.store)
                                    contender = pool.submit(authorize, other, edits)
                                self.assertTrue(attempting.wait(5))
                                self.assertFalse(contender.done())
                            if authorize_first:
                                contender.result(timeout=5)
                                self.assertEqual(saved["revision"], preview)
                            else:
                                code = {"cut": "cut_in_progress", "edit": "edit_in_progress",
                                        "delete": "not_found"}[invalidation]
                                with self.assertRaisesRegex(EditError, "^" + code + "$"):
                                    contender.result(timeout=5)
                            with self.fixture.db.transaction() as connection:
                                count = connection.execute("SELECT count(*) FROM test_edit_dispatch").fetchone()[0]
                                self.assertEqual(count, before + int(consumer and authorize_first))
                        if invalidation != "delete":
                            confirmation = self.fixture.projects.delete_confirmation(self.creator, project.id)
                            self.assertEqual(self.fixture.projects.delete_project(
                                self.creator, confirmation).outcome, "deleted")

    def test_edit_start_and_deletion_or_cut_publication_commit_in_one_order(self):
        for start_first in (True, False):
            with self.subTest(start_first=start_first):
                project, revision, confirmation = self.prepare(f"edit-race-{start_first}")
                scope = (project.account, project.program, project.id)
                entered, release = Event(), Event()

                def pause(*_):
                    entered.set()
                    if not release.wait(5):
                        raise RuntimeError("test did not release the writer")

                def start():
                    def resolve(_scope, _pin):
                        pause()
                        raise EditError("style_unavailable")
                    return self.edits.request(scope, revision, resolve, lambda *_: None)

                def delete():
                    original = self.fixture.store._valid_confirmation

                    def paused_valid(subject):
                        pause()
                        return original(subject)

                    with patch.object(self.fixture.store, "_valid_confirmation", side_effect=paused_valid):
                        return self.fixture.projects.delete_project(self.creator, confirmation)

                def publish_cut():
                    with self.fixture.db.transaction() as connection:
                        connection.execute(
                            "UPDATE projects SET cut_revision = ? WHERE id = ?", ("0" * 32, project.id))

                holder = start if start_first else delete
                other = publish_cut if start_first else start
                with ThreadPoolExecutor(2) as pool:
                    first = pool.submit(holder)
                    self.assertTrue(entered.wait(5))
                    second = pool.submit(other)
                    time.sleep(0.05)
                    self.assertFalse(second.done(), "competing writer did not wait on the transaction")
                    release.set()

                    def outcome(future):
                        try:
                            return future.result(timeout=5)
                        except EditError as error:
                            return error.code

                    first_result, second_result = outcome(first), outcome(second)
                if start_first:
                    self.assertEqual(first_result, "style_unavailable")
                else:
                    self.assertEqual(first_result.outcome, "deleted")
                with self.fixture.db.transaction() as connection:
                    self.assertEqual(connection.execute(
                        "SELECT count(*) FROM edit_revisions WHERE project_id = ?",
                        (project.id,)).fetchone()[0], 0)
                    row = connection.execute(
                        "SELECT edit_revision FROM projects WHERE id = ?", (project.id,)).fetchone()
                    self.assertTrue(row is None or row[0] is None)

    def test_revision_replays_survives_reopen_and_is_fenced_by_cut_and_deletion(self):
        from .edit_interpretation import PROMPT_SHA256, interpreted_action
        from .edits import detail_from_manifest

        project, revision, _ = self.prepare("edit-revision-durable")
        scope = project.account, project.program, project.id
        preview = "d" * 32
        guidance = {"captions": {"present": True, "y_pct": 70, "size_pct": 6.0,
                                 "words_per_caption": 3, "lines": 2, "case": "sentence"}}
        manifest = {"cut_revision": revision, "captions": "3 captions", "cards": "0 cards",
                    "zooms": "1 zooms", "sfx": "on", "music": "off",
                    "style_id": "style", "style_version": "1",
                    "binding": {"style_pin": json.dumps({"style_id": "style", "version": "1",
                                                         "instructions": None})}}
        with self.fixture.db.transaction() as connection:
            connection.execute(
                "INSERT INTO edit_jobs (id, project_id, account, program, cut_revision, style_pin, "
                "guidance_digest, instructions_digest, guidance, cut_manifest, queued_until, state) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'completed')",
                ("c" * 32, project.id, project.account, project.program, revision,
                 manifest["binding"]["style_pin"], "g" * 64, "i" * 64,
                 json.dumps(guidance), json.dumps({"tokens": []}), 0.0))
            connection.execute(
                "INSERT INTO edit_revisions (id, project_id, cut_revision, manifest) VALUES (?, ?, ?, ?)",
                (preview, project.id, revision, json.dumps(manifest)))
            connection.execute(
                "UPDATE projects SET stage = 'edit_review', edit_revision = ? WHERE id = ?",
                (preview, project.id))

        decision = interpreted_action({"action": "sfx_off"})
        detail = detail_from_manifest(manifest, guidance)
        detail["sound"] = "off"
        operation = {"target": "sound", "action": "sfx_off", "detail": detail, "guidance": None}
        job_id, replay = self.edits.revise(scope, preview, "matikan efek suara", decision,
                                           operation, "fixture", PROMPT_SHA256)
        self.assertFalse(replay)
        self.assertEqual(self.edits.revise(scope, preview, "matikan efek suara", decision,
                                           operation, "fixture", PROMPT_SHA256), (job_id, True))
        with self.fixture.db.transaction() as connection:
            row = connection.execute("SELECT * FROM edit_jobs WHERE id = ?", (job_id,)).fetchone()
            self.assertEqual(row["parent"], preview)
            self.assertEqual(row["target"], "sound")
            self.assertEqual(row["request"], "matikan efek suara")
            self.assertEqual(len(row["request_digest"]), 64)
            self.assertEqual(row["decision_digest"], decision.digest)
            self.assertEqual(row["model"], "fixture")
            self.assertEqual(row["prompt_sha256"], PROMPT_SHA256)
            self.assertEqual(json.loads(row["operation"]), operation)
            self.assertEqual(json.loads(row["applied_operations"]), [operation])
            turns = connection.execute(
                "SELECT kind, request, parent FROM edit_revision_turns WHERE project_id = ? ORDER BY rowid",
                (project.id,)).fetchall()
            self.assertEqual([(t["kind"], t["request"], t["parent"]) for t in turns],
                             [("revision", "matikan efek suara", preview)])

        job = self.edits.claim()
        self.assertEqual(job["id"], job_id)
        self.fixture.reopen()
        edits = SqliteEdits(self.fixture.store, SqliteCuts(self.fixture.store))
        self.assertIsNotNone(edits.work_input(job))
        with self.fixture.db.transaction() as connection:
            connection.execute("UPDATE projects SET cut_revision = ? WHERE id = ?", ("0" * 32, project.id))
        self.assertFalse(edits.work_input(job))
        with self.fixture.db.transaction() as connection:
            connection.execute("UPDATE projects SET cut_revision = ? WHERE id = ?", (revision, project.id))
        self.assertTrue(edits.work_input(job))
        confirmation = self.fixture.projects.delete_confirmation(self.creator, project.id)
        self.assertEqual(self.fixture.projects.delete_project(self.creator, confirmation).outcome, "deleted")
        self.assertFalse(edits.work_input(job))
        with self.fixture.db.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_revision_turns").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_jobs").fetchone()[0], 0)
