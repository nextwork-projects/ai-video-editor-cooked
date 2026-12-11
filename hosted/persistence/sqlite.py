"""SQLite adapters for the hosted ports, with one re-entrant transaction boundary.

The callable cores in `hosted/*.py` define the contracts; this module binds them to a real database
file so accounts, sessions, projects, tombstone fences, grants and policy survive a restart. It adds
no product rule of its own.

Three properties matter and are tested in `hosted/test_persistence.py`:

* The project store's transaction is re-entrant, because the bound entitlement resolver reads held
  slots back through the same store while the lock is held. One lock, one connection and a depth
  counter keep that true.
* Deletion moves the live row to `project_tombstones` in the same transaction, so the slot is
  released and the command replay is answered by the tombstone, never by a replacement.
* The deletion-confirmation key comes from configuration, not from process memory, so a confirmation
  still validates after a restart. It is a stable HMAC key over account, program, project, displayed
  contents, message and nonce; it is not an approval record.

Every write is one explicit `BEGIN IMMEDIATE` transaction. Reads outside a transaction use the same
lock, so a caller never observes a half-applied write. This is a single-process adapter: the chosen
production database and multi-process locking remain part of D-02.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from time import time
from pathlib import Path
from threading import RLock

from ..access import Account, Accounts, LinkRecord, Links, Session, Sessions
from ..admission import EventLog, EventRecord, Grant, GrantEvent, Grants
from ..cuts import CutError, binding
from ..edits import (
    EditError, binding as edit_binding, canonical, detail_from_manifest,
    guidance_for_operations, snapshot_style, validate_manifest,
)
from ..entitlements import MasterConsumption, PolicyRecord, PolicyStore, PROGRAM
from ..projects import (
    CREATED, DELETED, DENIED, REPLAYED, PROJECT_NOT_IN_SETUP, STAGE_SETUP, STAGE_CUT_REVIEW,
    STAGE_STYLING, STAGE_EDIT_REVIEW, STALE_CONFIRMATION,
    STYLE_PIN_CONFLICT, UNKNOWN_PROJECT,
    DELETE_CONFIRMATION_MESSAGE, DELETE_REPLAYED_GUIDANCE, DELETE_STALE_GUIDANCE,
    ClaimResult, DeleteConfirmation, DeleteResult, NewProject, Project, ProjectError,
    ProjectStore, SavedWork, StylePin, Tombstone, _contents_digest,
)

MIGRATIONS = Path(__file__).resolve().parent / "migrations"
SCHEMA_VERSION = "015_cut_progress"


def _iso(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _moment(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("a stored instant is required")
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    instant = datetime.fromisoformat(text)
    return instant.replace(tzinfo=timezone.utc) if instant.tzinfo is None else instant.astimezone(timezone.utc)


def _statements(source):
    """Split a migration into complete statements without `executescript` (which would commit).

    Line comments are removed first: a semicolon inside a comment is not a statement boundary.
    """
    lines = [line for line in source.splitlines(keepends=True)
             if not line.lstrip().startswith("--")]
    buffer = ""
    for line in lines:
        buffer += line
        while sqlite3.complete_statement(buffer):
            statement, buffer = buffer.split(";", 1)
            if statement.strip():
                yield statement + ";"
    if buffer.strip():
        raise ValueError("the migration ends with an incomplete statement")


class Database:
    """One connection, one re-entrant write lock, explicit transactions."""

    def __init__(self, path, *, timeout=10.0):
        self.path = Path(path)
        self._lock = RLock()
        self._depth = 0
        self._connection = sqlite3.connect(str(self.path), timeout=timeout,
                                           isolation_level=None, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA foreign_keys=ON")
            self._connection.execute("PRAGMA busy_timeout=10000")

    @contextmanager
    def transaction(self):
        with self._lock:
            if self._depth:
                # Join the outer transaction: the resolver reads through the same store.
                self._depth += 1
                try:
                    yield self._connection
                finally:
                    self._depth -= 1
                return
            self._connection.execute("BEGIN IMMEDIATE")
            self._depth = 1
            try:
                yield self._connection
            except BaseException:
                self._depth = 0
                self._connection.execute("ROLLBACK")
                raise
            else:
                self._depth = 0
                try:
                    self._connection.execute("COMMIT")
                except sqlite3.Error:
                    if self._connection.in_transaction:
                        self._connection.execute("ROLLBACK")
                    raise

    def owns_transaction(self, connection):
        """Whether this connection is the database's currently active caller transaction."""
        with self._lock:
            return (connection is self._connection and self._depth > 0
                    and connection.in_transaction)

    def migrate(self):
        """Apply pending migrations once, in order, inside one transaction."""
        with self.transaction() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
            applied = {row[0] for row in connection.execute("SELECT version FROM schema_migrations")}
            for path in sorted(MIGRATIONS.glob("*.sql")):
                version = path.stem
                if version in applied:
                    continue
                for statement in _statements(path.read_text(encoding="utf-8")):
                    connection.execute(statement)
                connection.execute("INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                                   (version, _iso(datetime.now(timezone.utc))))

    def migrations(self):
        with self._lock:
            return tuple(row[0] for row in self._connection.execute(
                "SELECT version FROM schema_migrations ORDER BY version"))

    def check(self):
        """A cheap real read for readiness. Raises sqlite3.Error when the file is unusable."""
        with self._lock:
            self._connection.execute("SELECT 1 FROM schema_migrations LIMIT 1").fetchone()
            self._connection.execute("SELECT count(*) FROM accounts").fetchone()

    def close(self):
        with self._lock:
            self._connection.close()


class SqlitePolicyStore(PolicyStore):
    def __init__(self, database):
        self.db = database

    def add(self, record):
        if not isinstance(record, PolicyRecord):
            raise TypeError(f"expected a PolicyRecord, got {type(record).__name__}")
        with self.db.transaction() as connection:
            try:
                connection.execute(
                    "INSERT INTO policy_records "
                    "(version, scope, subject, project_capacity, master_allowance, effective_from) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (record.version, record.scope, record.subject, record.project_capacity,
                     record.master_allowance, _iso(record.effective_from)))
            except sqlite3.IntegrityError:
                raise ValueError(
                    f"policy version {record.version!r} already exists for "
                    f"{record.scope} {record.subject!r}") from None
        return record

    def records(self, scope, subject):
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT version, scope, subject, project_capacity, master_allowance, effective_from "
                "FROM policy_records WHERE scope = ? AND subject = ? ORDER BY id",
                (scope, subject)).fetchall()
        return [PolicyRecord(row["version"], row["scope"], row["subject"],
                             row["project_capacity"], row["master_allowance"],
                             _moment(row["effective_from"])) for row in rows]


class SqliteMasterHistory:
    """Account-wide, append-only master history shared by every program's policy."""

    def __init__(self, database):
        self.db = database

    def masters_consumed(self, account):
        with self.db.transaction() as connection:
            return connection.execute(
                "SELECT count(*) FROM master_consumptions WHERE account = ?", (account,)).fetchone()[0]

    def append_master_consumption(self, account, at=None, reference=""):
        event = MasterConsumption(
            account=account,
            at=at if at is not None else datetime.now(timezone.utc),
            reference=reference)
        with self.db.transaction() as connection:
            connection.execute(
                "INSERT INTO master_consumptions (account, at, reference) VALUES (?, ?, ?)",
                (event.account, _iso(event.at), event.reference))
        return event

    def consumptions(self, account):
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT account, at, reference FROM master_consumptions WHERE account = ? ORDER BY id",
                (account,)).fetchall()
        return tuple(MasterConsumption(row["account"], _moment(row["at"]), row["reference"])
                     for row in rows)


class SqliteAccounts(Accounts):
    def __init__(self, database):
        self.db = database

    def by_address(self, address):
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT id, address, verified_at FROM accounts WHERE address = ?", (address,)).fetchone()
        return None if row is None else Account(row["id"], row["address"], _moment(row["verified_at"]))

    def by_id(self, account):
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT id, address, verified_at FROM accounts WHERE id = ?", (account,)).fetchone()
        return None if row is None else Account(row["id"], row["address"], _moment(row["verified_at"]))

    def account_for(self, address, at):
        existing = self.by_address(address)
        if existing is not None:
            return existing
        record = Account(id=secrets.token_hex(16), address=address, verified_at=at)
        with self.db.transaction() as connection:
            try:
                connection.execute("INSERT INTO accounts (id, address, verified_at) VALUES (?, ?, ?)",
                                   (record.id, record.address, _iso(record.verified_at)))
            except sqlite3.IntegrityError:
                # Another request created this account between the read and the insert.
                row = connection.execute(
                    "SELECT id, address, verified_at FROM accounts WHERE address = ?",
                    (address,)).fetchone()
                if row is None:
                    raise
                return Account(row["id"], row["address"], _moment(row["verified_at"]))
        return record


class SqliteLinks(Links):
    def __init__(self, database):
        self.db = database

    def add(self, record):
        if not isinstance(record, LinkRecord):
            raise TypeError(f"expected a LinkRecord, got {type(record).__name__}")
        with self.db.transaction() as connection:
            try:
                connection.execute(
                    "INSERT INTO links (token_digest, address, issued_at, expires_at, consumed, consumed_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (record.token_digest, record.address, _iso(record.issued_at), _iso(record.expires_at),
                     int(record.consumed),
                     _iso(record.consumed_at) if record.consumed_at is not None else None))
            except sqlite3.IntegrityError:
                raise ValueError("that token digest is already recorded") from None
        return record

    @staticmethod
    def _record(row):
        return LinkRecord(row["address"], row["token_digest"], _moment(row["issued_at"]),
                          _moment(row["expires_at"]), bool(row["consumed"]),
                          _moment(row["consumed_at"]) if row["consumed_at"] else None)

    def by_digest(self, token_digest):
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM links WHERE token_digest = ?", (token_digest,)).fetchone()
        return None if row is None else self._record(row)

    def for_address(self, address):
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT * FROM links WHERE address = ? ORDER BY rowid", (address,)).fetchall()
        return [self._record(row) for row in rows]

    def claim(self, token_digest, at):
        with self.db.transaction() as connection:
            cursor = connection.execute(
                "UPDATE links SET consumed = 1, consumed_at = ? WHERE token_digest = ? AND consumed = 0",
                (_iso(at), token_digest))
            return cursor.rowcount == 1


class SqliteSessions(Sessions):
    def __init__(self, database):
        self.db = database

    def issue(self, account, at):
        record = Session(id=secrets.token_hex(32), account=account, issued_at=at)
        with self.db.transaction() as connection:
            connection.execute("INSERT INTO sessions (id, account, issued_at) VALUES (?, ?, ?)",
                               (record.id, record.account, _iso(record.issued_at)))
        return record

    @staticmethod
    def _record(row):
        return Session(row["id"], row["account"], _moment(row["issued_at"]))

    def for_account(self, account):
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT id, account, issued_at FROM sessions WHERE account = ? ORDER BY rowid",
                (account,)).fetchall()
        return [self._record(row) for row in rows]

    def by_id(self, session_id):
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT id, account, issued_at FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return None if row is None else self._record(row)

    def revoke(self, session_id):
        """Delete one issued session. An explicit sign-out, not an invented expiry policy."""
        with self.db.transaction() as connection:
            cursor = connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cursor.rowcount == 1

    def snapshot(self):
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT id, account, issued_at FROM sessions ORDER BY rowid").fetchall()
        return [self._record(row).to_dict() for row in rows]


class SqliteGrants(Grants):
    def __init__(self, database):
        self.db = database

    def for_account(self, environment, account, program):
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT environment, account, program, source, granted_at, event_id FROM grants "
                "WHERE environment = ? AND account = ? AND program = ?",
                (environment, account, program)).fetchone()
        if row is None:
            return None
        return Grant(row["environment"], row["account"], row["program"], row["source"],
                     _moment(row["granted_at"]), row["event_id"])

    def put(self, grant):
        if not isinstance(grant, Grant):
            raise TypeError(f"expected a Grant, got {type(grant).__name__}")
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT environment, account, program, source, granted_at, event_id FROM grants "
                "WHERE environment = ? AND account = ? AND program = ?",
                (grant.environment, grant.account, grant.program)).fetchone()
            if row is not None:
                recorded = Grant(row["environment"], row["account"], row["program"], row["source"],
                                 _moment(row["granted_at"]), row["event_id"])
                if grant.granted_at < recorded.granted_at:
                    return recorded
            connection.execute(
                "INSERT INTO grants (environment, account, program, source, granted_at, event_id) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (environment, account, program) DO UPDATE SET "
                "source = excluded.source, granted_at = excluded.granted_at, event_id = excluded.event_id",
                (grant.environment, grant.account, grant.program, grant.source,
                 _iso(grant.granted_at), grant.event_id))
        return grant

    def snapshot(self):
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT environment, account, program, source, granted_at, event_id "
                "FROM grants ORDER BY rowid").fetchall()
        return [Grant(row["environment"], row["account"], row["program"], row["source"],
                      _moment(row["granted_at"]), row["event_id"]).to_dict() for row in rows]


class SqliteEventLog(EventLog):
    def __init__(self, database):
        self.db = database

    @staticmethod
    def _record(row):
        return EventRecord(
            GrantEvent(row["event_id"], row["source"], row["environment"], row["account"],
                       _moment(row["occurred_at"])),
            row["outcome"], row["reason"], _moment(row["received_at"]))

    def claim(self, record):
        if not isinstance(record, EventRecord):
            raise TypeError(f"expected an EventRecord, got {type(record).__name__}")
        event = record.event
        with self.db.transaction() as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO events "
                "(event_id, source, environment, account, occurred_at, outcome, reason, received_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (event.event_id, event.source, event.environment, event.account,
                 _iso(event.occurred_at), record.outcome, record.reason, _iso(record.received_at)))
            return cursor.rowcount == 1

    def for_event(self, event_id):
        with self.db.transaction() as connection:
            row = connection.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
        return None if row is None else self._record(row)

    def snapshot(self):
        with self.db.transaction() as connection:
            rows = connection.execute("SELECT * FROM events ORDER BY rowid").fetchall()
        return [self._record(row).to_dict() for row in rows]


class SqliteProjects(ProjectStore):
    """Durable project records and the deletion fence, sharing one account-wide master history."""

    def __init__(self, database, master_history, confirmation_secret):
        if not isinstance(confirmation_secret, (bytes, bytearray)) or len(confirmation_secret) < 32:
            raise ValueError("a confirmation secret of at least 32 bytes is required")
        self.db = database
        self.master_history = master_history
        self._confirmation_key = bytes(confirmation_secret)

    def bind_environment(self, environment):
        """Keep every service sharing this database in the environment it was first composed in.

        The binding is persisted because the file outlives the process: a restart under another
        environment raises here instead of writing one environment's rows into another's scope.
        """
        if not isinstance(environment, str) or not environment.strip():
            raise ValueError("an environment is required")
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT environment FROM environment_binding WHERE id = 1").fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO environment_binding (id, environment) VALUES (1, ?)",
                    (environment,))
            elif row["environment"] != environment:
                raise ValueError("project store is already bound to a different environment")

    @staticmethod
    def _project(row):
        pin = None
        if "style_pin" in row.keys() and row["style_pin"] is not None:
            stored = json.loads(row["style_pin"])
            pin = StylePin(stored["style_id"], stored["version"], stored.get("instructions"))
        return Project(row["id"], row["account"], row["program"], row["command"],
                       _moment(row["created_at"]), row["stage"],
                       tuple(json.loads(row["instructions"])), row["source"],
                       tuple(json.loads(row["results"])), pin,
                       row["edit_revision"] if "edit_revision" in row.keys() else None)

    def _live(self, connection, account, program, project_id):
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ? AND account = ? AND program = ?",
            (project_id, account, program)).fetchone()
        return None if row is None else self._project(row)

    def projects_held(self, account, program=PROGRAM):
        with self.db.transaction() as connection:
            return connection.execute(
                "SELECT count(*) FROM projects WHERE account = ? AND program = ?",
                (account, program)).fetchone()[0]

    def masters_consumed(self, account):
        return self.master_history.masters_consumed(account)

    def append_master_consumption(self, account, at=None, reference=""):
        return self.master_history.append_master_consumption(account, at=at, reference=reference)

    def snapshot(self, account, program=PROGRAM):
        consumptions = self.master_history.consumptions(account)
        return {"account": account,
                "projects_held": self.projects_held(account, program),
                "masters_consumed": len(consumptions),
                "consumptions": [event.to_dict() for event in consumptions]}

    def create_if_allowed(self, project, resolver, at):
        if not isinstance(project, NewProject):
            raise TypeError("expected a NewProject")
        account, program, command = project.account, project.program, project.command
        self.require_resolver(resolver, program)
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM projects WHERE account = ? AND program = ? AND command = ?",
                (account, program, command)).fetchone()
            if row is not None:
                return ClaimResult(REPLAYED, self._project(row))
            retired = connection.execute(
                "SELECT 1 FROM project_tombstones WHERE account = ? AND program = ? AND command = ?",
                (account, program, command)).fetchone()
            if retired is not None:
                return ClaimResult(DELETED, guidance=DELETE_REPLAYED_GUIDANCE)
            decision = resolver.decide(account, "project.create", program=program, at=at)
            if not decision.allowed:
                return ClaimResult(DENIED, reason=decision.reason, guidance=decision.guidance)
            record = Project(secrets.token_hex(16), account, program, command, at)
            if connection.execute("SELECT 1 FROM project_tombstones WHERE id = ?", (record.id,)).fetchone():
                raise ValueError("duplicate project id")
            try:
                connection.execute(
                    "INSERT INTO projects "
                    "(id, account, program, command, created_at, stage, instructions, source, results) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (record.id, record.account, record.program, record.command, _iso(record.created_at),
                     record.stage, json.dumps(list(record.instructions)), record.source,
                     json.dumps(list(record.results))))
            except sqlite3.IntegrityError:
                raise ValueError("duplicate project id") from None
            return ClaimResult(CREATED, record)

    def saved(self, account, program, at, resolver):
        self.require_resolver(resolver, program)
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT * FROM projects WHERE account = ? AND program = ? ORDER BY rowid",
                (account, program)).fetchall()
            projects = tuple(self._project(row) for row in rows)
            project_allowance, master_allowance = resolver.saved_allowances(
                account, program=program, at=at)
        return SavedWork(projects, project_allowance, master_allowance)

    def by_id(self, account, program, project_id):
        if not isinstance(project_id, str):
            return None
        with self.db.transaction() as connection:
            return self._live(connection, account, program, project_id)

    def _signature(self, confirmation, nonce):
        payload = json.dumps((confirmation.account, confirmation.program, confirmation.project_id,
                              confirmation.contents, confirmation.message, nonce)).encode("utf-8")
        return hmac.new(self._confirmation_key, payload, hashlib.sha256).hexdigest()

    def _valid_confirmation(self, confirmation):
        nonce, separator, signature = confirmation.token.partition(".")
        return bool(separator) and hmac.compare_digest(
            self._signature(confirmation, nonce).encode("ascii"), signature.encode("utf-8"))

    def delete_confirmation(self, account, program, project_id):
        with self.db.transaction() as connection:
            project = self._live(connection, account, program, project_id)
            if project is None:
                raise ProjectError(UNKNOWN_PROJECT,
                                   "this project is not available; return to Saved work")
            preview = DeleteConfirmation(account, program, project.id, _contents_digest(project),
                                         DELETE_CONFIRMATION_MESSAGE, project)
            nonce = preview.token
            # The signature is stable across restarts because the key is configured, not minted.
            return DeleteConfirmation(
                preview.account, preview.program, preview.project_id, preview.contents,
                preview.message, preview.project, nonce + "." + self._signature(preview, nonce))

    def delete_project(self, account, program, confirmation, clock):
        if not isinstance(confirmation, DeleteConfirmation):
            raise ValueError("a DeleteConfirmation is required")
        if confirmation.account != account or confirmation.program != program:
            raise ProjectError(UNKNOWN_PROJECT, "this project is not available; return to Saved work")
        with self.db.transaction() as connection:
            tombstone = connection.execute(
                "SELECT * FROM project_tombstones WHERE id = ?", (confirmation.project_id,)).fetchone()
            if tombstone is not None:
                if ((tombstone["account"], tombstone["program"]) == (account, program)
                        and tombstone["confirmation_token"] == confirmation.token
                        and self._valid_confirmation(confirmation)):
                    return DeleteResult(DELETED)
                raise ProjectError(UNKNOWN_PROJECT,
                                   "this project is not available; return to Saved work")
            record = self._live(connection, account, program, confirmation.project_id)
            if record is None:
                raise ProjectError(UNKNOWN_PROJECT,
                                   "this project is not available; return to Saved work")
            if (not self._valid_confirmation(confirmation)
                    or _contents_digest(record) != confirmation.contents
                    or confirmation.project != record
                    or confirmation.message != DELETE_CONFIRMATION_MESSAGE):
                return DeleteResult(STALE_CONFIRMATION, reason=STALE_CONFIRMATION,
                                    guidance=DELETE_STALE_GUIDANCE)
            retired = Tombstone(record.id, record.account, record.program, record.command,
                                clock(), confirmation.token)
            connection.execute(
                "INSERT INTO project_tombstones "
                "(id, account, program, command, deleted_at, confirmation_token) VALUES (?, ?, ?, ?, ?, ?)",
                (retired.id, retired.account, retired.program, retired.command,
                 _iso(retired.deleted_at), retired.confirmation_token))
            connection.execute("DELETE FROM projects WHERE id = ?", (record.id,))
            return DeleteResult(DELETED)

    @contextmanager
    def publication_fence(self, account, program, project_id):
        with self.db.transaction() as connection:
            yield self._live(connection, account, program, project_id)

    def attach_source_if_empty(self, account, program, project_id, source):
        if not isinstance(source, str) or not source.strip():
            raise ValueError("source must be a non-empty string")
        with self.db.transaction() as connection:
            project = self._live(connection, account, program, project_id)
            if project is None or project.source not in (None, source):
                return None
            connection.execute("UPDATE projects SET source = ? WHERE id = ?", (source, project.id))
            return self._live(connection, account, program, project_id)

    def pin_setup_style(self, account, program, project_id, pin):
        if type(pin) is not StylePin:
            raise ValueError("a StylePin is required")
        with self.db.transaction() as connection:
            project = self._live(connection, account, program, project_id)
            if project is None:
                raise ProjectError(UNKNOWN_PROJECT,
                                   "This project is not available. Return to Saved work.")
            if project.stage != STAGE_SETUP:
                raise ProjectError(PROJECT_NOT_IN_SETUP,
                                   "Open the project to continue from its current stage.")
            if project.style_pin == pin:
                return project
            if project.style_pin is not None:
                raise ProjectError(STYLE_PIN_CONFLICT,
                                   "Open the project to review its saved style and instructions.")
            connection.execute(
                "UPDATE projects SET style_pin = ? WHERE id = ?",
                (json.dumps({"style_id": pin.style_id, "version": pin.version,
                             "instructions": pin.instructions}), project.id))
            return self._live(connection, account, program, project_id)


class SqliteStyleCatalog:
    """Durable owned immutable versions and an explicitly registered approved head.

    Names may be absent on older development registrations. Such rows resolve exact edit pins,
    but cannot supply a learning identity until a real name is registered.
    """
    def __init__(self, database):
        self.db = database

    def _draft_environment(self, connection, scope):
        row = connection.execute("SELECT environment FROM environment_binding WHERE id = 1").fetchone()
        if row is None:
            connection.execute("INSERT INTO environment_binding (id, environment) VALUES (1, ?)", (scope.environment,))
            return True
        return row["environment"] == scope.environment

    def register(self, account, program, snapshot, *, name=None, approved=True, source_draft_id=None):
        from ..style_drafts import _style_name
        from unicodedata import normalize
        if name is not None:
            name = _style_name(name)
            if name is None:
                raise ValueError("invalid style name")
        if any(type(v) is not str or not v.strip() or len(v) > 200 for v in
               (account, program, snapshot.style_id, snapshot.version)):
            raise ValueError("invalid catalog identity")
        name_key = normalize("NFKC", normalize("NFKC", name).casefold()) if name else None
        with self.db.transaction() as connection:
            owned = connection.execute(
                "SELECT * FROM named_styles WHERE account = ? AND program = ? AND style_id = ?",
                (account, program, snapshot.style_id)).fetchone()
            if owned and name is not None and owned["name"] not in (None, name):
                raise ValueError("immutable style name")
            connection.execute(
                "INSERT INTO named_styles (account, program, style_id, name, name_key, source_draft_id) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (account, program, style_id) DO UPDATE SET "
                "name = coalesce(named_styles.name, excluded.name), "
                "name_key = coalesce(named_styles.name_key, excluded.name_key)",
                (account, program, snapshot.style_id, name, name_key, source_draft_id))
            existing = connection.execute(
                "SELECT * FROM named_style_versions WHERE account = ? AND program = ? AND style_id = ? AND version = ?",
                (account, program, snapshot.style_id, snapshot.version)).fetchone()
            encoded = json.dumps(snapshot.guidance, sort_keys=True, allow_nan=False)
            if existing and (existing["guidance_digest"] != snapshot.guidance_digest
                             or existing["guidance"] != encoded):
                raise ValueError("immutable style version")
            connection.execute(
                "INSERT INTO named_style_versions (account, program, style_id, version, guidance, guidance_digest, approved) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (account, program, style_id, version) DO UPDATE SET "
                "approved = max(named_style_versions.approved, excluded.approved)",
                (account, program, snapshot.style_id, snapshot.version, encoded, snapshot.guidance_digest, int(approved)))
            current = owned["current_version"] if owned else None
            if approved and (existing is None or current is None):
                connection.execute(
                    "UPDATE named_styles SET current_version = ? WHERE account = ? AND program = ? AND style_id = ?",
                    (snapshot.version, account, program, snapshot.style_id))
        return snapshot

    def version(self, scope, style_id, version, *, connection=None):
        if connection is None:
            with self.db.transaction() as connection:
                return self.version(scope, style_id, version, connection=connection)
        row = connection.execute(
            "SELECT s.name, s.current_version, v.* FROM named_styles s JOIN named_style_versions v "
            "USING (account, program, style_id) WHERE v.account = ? AND v.program = ? "
            "AND v.style_id = ? AND v.version = ?", (*scope[:2], style_id, version)).fetchone()
        return dict(row) if row else None

    def resolve(self, scope, pin):
        with self.db.transaction() as connection:
            row = self.version(scope, pin.style_id, pin.version, connection=connection)
            if row is None:
                if connection.execute(
                        "SELECT 1 FROM named_styles WHERE account = ? AND program = ? AND style_id = ?",
                        (*scope[:2], pin.style_id)).fetchone():
                    raise EditError("style_stale_version")
                if connection.execute("SELECT 1 FROM named_styles WHERE style_id = ?", (pin.style_id,)).fetchone():
                    raise EditError("style_foreign")
                raise EditError("style_not_selected")
            if not row["approved"]:
                raise EditError("style_not_approved")
            snapshot = snapshot_style(pin, json.loads(row["guidance"]))
            if snapshot.guidance_digest != row["guidance_digest"]:
                raise EditError("style_unavailable")
            return snapshot

    @staticmethod
    def _saved(row):
        from ..style_drafts import DraftGuidance, SavedStyle
        from ..style_analysis import CaptionGuidance, PacingGuidance
        raw = json.loads(row["guidance"])
        captions = None
        if isinstance(raw, dict) and isinstance(raw.get("captions"), dict) and raw["captions"]:
            legacy_six = {"present", "y_pct", "size_pct", "words_per_caption", "lines", "case"}
            if set(raw["captions"]) <= legacy_six:
                try:
                    captions = CaptionGuidance(**raw["captions"])
                except (TypeError, ValueError):
                    captions = None
            if captions is None:
                try:
                    from ..style_analysis import caption_projection
                    captions = caption_projection(raw)
                except Exception:
                    captions = None
        elif isinstance(raw, dict) and "captions" in raw:
            try:
                from ..style_analysis import caption_projection
                captions = caption_projection(raw)
            except Exception:
                captions = None
        return SavedStyle(row["style_id"], row["name"], row["version"], DraftGuidance(
            captions,
            PacingGuidance(**raw["pacing"]) if isinstance(raw, dict) and "pacing" in raw else None,
            style=dict(raw) if isinstance(raw, dict) else None))

    def saved_replay(self, scope, draft_id, version, name):
        with self.db.transaction() as connection:
            if not self._draft_environment(connection, scope):
                return None
            row = connection.execute(
                "SELECT s.*, v.version, v.guidance FROM named_styles s JOIN named_style_versions v "
                "USING (account, program, style_id) WHERE s.account = ? AND s.program = ? "
                "AND s.source_draft_id = ? AND v.version = ? AND s.name = ? AND v.approved = 1",
                (scope.account, scope.program, draft_id, version, name)).fetchone()
            return self._saved(row) if row else None

    def save_approved(self, scope, draft_id, version, name, guidance):
        from ..style_drafts import NamedStyleResult, _style_denied
        with self.db.transaction() as connection:
            if not self._draft_environment(connection, scope):
                return _style_denied("catalog_unavailable", "Reload saved styles or retry the same save.")
            replay = self.saved_replay(scope, draft_id, version, name)
            if replay:
                return NamedStyleResult("saved", style=replay)
            snapshot = snapshot_style(_Pin("style_" + secrets.token_hex(16), version), guidance)
            try:
                self.register(scope.account, scope.program, snapshot, name=name, approved=True,
                              source_draft_id=draft_id)
            except sqlite3.IntegrityError:
                return _style_denied("duplicate_name", "Choose another name for this style.")
            row = self.version((scope.account, scope.program), snapshot.style_id, version)
            return NamedStyleResult("saved", style=self._saved(row))

    def list_styles(self, scope):
        from ..style_drafts import NamedStyleResult
        with self.db.transaction() as connection:
            if not self._draft_environment(connection, scope):
                return NamedStyleResult("listed")
            rows = connection.execute(
                "SELECT s.*, v.version, v.guidance FROM named_styles s JOIN named_style_versions v "
                "ON s.account = v.account AND s.program = v.program AND s.style_id = v.style_id "
                "AND s.current_version = v.version WHERE s.account = ? AND s.program = ? "
                "AND s.name IS NOT NULL AND v.approved = 1 ORDER BY s.rowid", (scope.account, scope.program))
            return NamedStyleResult("listed", styles=tuple(self._saved(r) for r in rows))

    def select_style(self, scope, style_id, version, instructions, pin_project):
        from ..style_drafts import NamedStyleResult, _style_denied, _unknown_style
        with self.db.transaction() as connection:
            if not self._draft_environment(connection, scope):
                return _unknown_style()
            row = self.version((scope.account, scope.program), style_id, version, connection=connection)
            owned = connection.execute(
                "SELECT 1 FROM named_styles WHERE account = ? AND program = ? AND style_id = ?",
                (scope.account, scope.program, style_id)).fetchone()
            if not owned:
                return _unknown_style()
            if row is None or not row["approved"] or not row["name"] or row["current_version"] != version:
                return _style_denied("stale_version", "Reload saved styles and review the version before selecting it.")
            if instructions is not None and (type(instructions) is not str or len(instructions) > 4000):
                return _style_denied("invalid_instructions", "Enter up to 4,000 characters of video instructions or leave them out.")
            return NamedStyleResult("selected", project=pin_project(StylePin(style_id, version, instructions)))


class _CutLeaseExpired(Exception):
    """Roll back a result if the lease elapses while writing the transaction."""


class SqliteCuts:
    """The request is the dispatch record. Never-reused project IDs are local generations:
    a delete and recreate cannot give an old worker authority over a replacement."""

    def __init__(self, projects, *, clock=time, lease_seconds=900, max_attempts=2, queue_seconds=3600):
        if not 0 < lease_seconds <= 900 or not 1 <= max_attempts <= 3 or not 0 < queue_seconds <= 3600:
            raise ValueError("invalid cut lease or retry bound")
        self.projects = projects
        self.db = projects.db
        self.clock = clock
        self.lease_seconds = lease_seconds
        self.max_attempts = max_attempts
        self.queue_seconds = queue_seconds

    @staticmethod
    def _live(connection, account, program, project_id):
        return connection.execute(
            "SELECT * FROM projects WHERE id = ? AND account = ? AND program = ?",
            (project_id, account, program)).fetchone()

    @staticmethod
    def _manifest(connection, project_id, revision):
        row = connection.execute(
            "SELECT manifest FROM cut_revisions WHERE project_id = ? AND id = ?",
            (project_id, revision)).fetchone()
        return json.loads(row[0]) if row else None

    def request(self, scope, parent, correction, check_source):
        with self.db.transaction() as connection:
            project = self._live(connection, *scope)
            if project is None:
                raise CutError("not_found")
            if parent != project["cut_revision"]:
                raise CutError("stale_revision")
            now = self.clock()
            if self._edit_work(connection, now, project["id"]):
                raise CutError("edit_in_progress")
            project = self._live(connection, *scope)
            if project["stage"] not in ((STAGE_SETUP,) if parent is None else
                                        (STAGE_CUT_REVIEW, STAGE_EDIT_REVIEW)):
                raise CutError("not_ready")
            if project["style_pin"] is None:
                raise CutError("not_ready")
            check_source(project["source"])
            self._expire(connection, now, project_id=project["id"])
            change = correction(self._manifest(connection, project["id"], parent)) if parent else None
            canonical = json.dumps(change, sort_keys=True) if change is not None else None
            working = connection.execute(
                "SELECT id, parent, correction FROM cut_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone()
            if working:
                if working["parent"] == parent and working["correction"] == canonical:
                    return working["id"], True
                raise CutError("cut_in_progress")
            job_id = secrets.token_hex(16)
            connection.execute(
                "INSERT INTO cut_jobs (id, project_id, account, program, source, style_pin, parent, correction, "
                "queued_until, state) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued')",
                (job_id, project["id"], project["account"], project["program"], project["source"],
                 project["style_pin"], parent, canonical, now + self.queue_seconds))
            return job_id, False

    def history(self, scope, *, before=None):
        with self.db.transaction() as connection:
            project = self._live(connection, *scope)
            if project is None:
                raise CutError("not_found")
            return _draft_history(connection, "cut_revisions", scope[2], project["cut_revision"], before)

    def _edit_work(self, connection, now, project_id):
        # An independent cut adapter has no edit retry policy to apply. A configured edit
        # store may expire only this project's jobs while the cut transaction is held.
        edits = getattr(self, "edits", None)
        if edits is not None:
            edits._expire(connection, now, project_id=project_id)
        return connection.execute(
            "SELECT 1 FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
            (project_id,)).fetchone() is not None

    def status(self, scope):
        with self.db.transaction() as connection:
            project = self._live(connection, *scope)
            if project is None:
                raise CutError("not_found")
            latest = connection.execute(
                "SELECT state, error, expires, attempt, queued_until, progress FROM cut_jobs "
                "WHERE project_id = ? ORDER BY rowid DESC LIMIT 1",
                (project["id"],)).fetchone()
            job = dict(latest) if latest else None
            edit_busy = self._edit_work(connection, self.clock(), project["id"])
            project = self._live(connection, *scope)
            if job and job["state"] == "running" and job["expires"] <= self.clock():
                if job["attempt"] >= self.max_attempts:
                    job.update(state="failed", error="attempts_exhausted")
                else:
                    job.update(state="queued")
            if job and job["state"] == "queued" and job["queued_until"] <= self.clock():
                job.update(state="failed", error="queue_expired")
            return (self._manifest(connection, project["id"], project["cut_revision"]),
                    job, project["stage"], bool(project["source"] and project["style_pin"]),
                    edit_busy, self._approval(connection, project["id"], project["cut_revision"]))

    @staticmethod
    def _approval(connection, project_id, revision):
        if revision is None:
            return None
        row = connection.execute(
            "SELECT id, revision, approved_at FROM cut_approvals WHERE project_id = ? AND revision = ?",
            (project_id, revision)).fetchone()
        return dict(row) if row else None

    def _require_review(self, connection, scope, revision, now):
        """Every approval/eligibility decision shares one serialized, current state."""
        project = self._live(connection, *scope)
        if project is None:
            raise CutError("not_found")
        if self._edit_work(connection, now, project["id"]):
            raise CutError("edit_in_progress")
        project = self._live(connection, *scope)
        if project["stage"] != STAGE_CUT_REVIEW:
            raise CutError("not_ready")
        if (project["cut_revision"] != revision or not connection.execute(
                "SELECT 1 FROM cut_revisions WHERE project_id = ? AND id = ?",
                (project["id"], revision)).fetchone()):
            raise CutError("stale_revision")
        self._expire(connection, now, project_id=project["id"])
        if connection.execute(
                "SELECT 1 FROM cut_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone():
            raise CutError("cut_in_progress")

    def approve(self, scope, revision):
        with self.db.transaction() as connection:
            now = self.clock()
            self._require_review(connection, scope, revision, now)
            saved = self._approval(connection, scope[2], revision)
            if saved is not None:
                return saved
            approval = {"id": secrets.token_hex(16), "revision": revision,
                        "approved_at": _iso(datetime.fromtimestamp(now, timezone.utc))}
            try:
                connection.execute(
                    "INSERT INTO cut_approvals (id, project_id, revision, approved_at) VALUES (?, ?, ?, ?)",
                    (approval["id"], scope[2], revision, approval["approved_at"]))
            except sqlite3.IntegrityError:
                # Another writer committed first; that event is the one to return.
                return self._approval(connection, scope[2], revision)
            return approval

    def styling_eligibility(self, scope, revision):
        with self.db.transaction() as connection:
            return self.require_styling_approval(connection, scope, revision)

    def require_styling_approval(self, connection, scope, revision):
        """Check inside the caller's write transaction; returns no reusable token."""
        self._require_review(connection, scope, revision, self.clock())
        approval = self._approval(connection, scope[2], revision)
        if approval is None:
            raise CutError("cut_not_approved")
        return approval

    def revision(self, scope, revision):
        with self.db.transaction() as connection:
            if self._live(connection, *scope) is None:
                return None
            return self._manifest(connection, scope[2], revision)

    def _expire(self, connection, now, *, project_id=None):
        query = ("UPDATE cut_jobs SET state = 'failed', error = 'attempts_exhausted', lease = NULL, expires = NULL "
                 "WHERE state = 'running' AND expires <= ? AND attempt >= ?")
        params = (now, self.max_attempts)
        if project_id is not None:
            query += " AND project_id = ?"
            params += (project_id,)
        connection.execute(query, params)
        query = ("UPDATE cut_jobs SET state = 'failed', error = 'queue_expired', lease = NULL, expires = NULL "
                 "WHERE queued_until <= ? AND (state = 'queued' OR (state = 'running' AND expires <= ?))")
        suffix = " AND project_id = ?" if project_id is not None else ""
        connection.execute(query + suffix, (now, now) + ((project_id,) if project_id is not None else ()))

    def claim(self):
        with self.db.transaction() as connection:
            now = self.clock()
            self._expire(connection, now)
            row = connection.execute(
                "SELECT * FROM cut_jobs WHERE state = 'queued' OR (state = 'running' AND expires <= ?) "
                "ORDER BY rowid LIMIT 1", (now,)).fetchone()
            if row is None:
                return None
            lease, expires = secrets.token_hex(16), now + self.lease_seconds
            connection.execute(
                "UPDATE cut_jobs SET state = 'running', attempt = attempt + 1, lease = ?, expires = ?, "
                "error = NULL, progress = NULL WHERE id = ?", (lease, expires, row["id"]))
            return {**dict(row), "state": "running", "attempt": row["attempt"] + 1, "lease": lease,
                    "expires": expires, "error": None}

    def progress(self, job, step):
        """Record the worker's current pipeline step for the review surface.

        The in-memory job snapshot is updated with the row, because `_current`
        fences publish/fail on an exact snapshot match.
        """
        with self.db.transaction() as connection:
            if self._current(connection, job) is None:
                return False
            connection.execute("UPDATE cut_jobs SET progress = ? WHERE id = ?", (step, job["id"]))
            job["progress"] = step
            return True

    def _current(self, connection, job):
        row = connection.execute("SELECT * FROM cut_jobs WHERE id = ?", (job["id"],)).fetchone()
        if row is None or dict(row) != job or row["state"] != "running" or row["expires"] <= self.clock():
            return None
        project = self._live(connection, row["account"], row["program"], row["project_id"])
        if (project is None or project["source"] != row["source"] or project["style_pin"] != row["style_pin"]
                or project["cut_revision"] != row["parent"]
                or project["stage"] not in ((STAGE_SETUP,) if row["parent"] is None else
                                            (STAGE_CUT_REVIEW, STAGE_EDIT_REVIEW))
                or connection.execute(
                    "SELECT 1 FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                    (project["id"],)).fetchone()):
            return None
        return project

    def work_input(self, job):
        with self.db.transaction() as connection:
            if self._current(connection, job) is None:
                return False, None
            return True, self._manifest(connection, job["project_id"], job["parent"])

    def fail(self, job, error, *, retry=False):
        with self.db.transaction() as connection:
            if self._current(connection, job) is None:
                return False
            state = "queued" if retry and job["attempt"] < self.max_attempts else "failed"
            connection.execute(
                "UPDATE cut_jobs SET state = ?, error = ?, lease = NULL, expires = NULL, progress = NULL "
                "WHERE id = ?",
                (state, error, job["id"]))
            return True

    def publish(self, job, manifest):
        encoded = json.dumps(manifest, allow_nan=False)
        try:
            with self.db.transaction() as connection:
                project = self._current(connection, job)
                if project is None or manifest.get("binding") != binding(job):
                    return False
                revision = manifest["id"]
                connection.execute(
                    "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, ?, ?)",
                    (revision, project["id"], job["parent"], encoded))
                connection.execute(
                    "UPDATE projects SET cut_revision = ?, stage = ?, results = ? WHERE id = ?",
                    (revision, STAGE_CUT_REVIEW,
                     json.dumps([*json.loads(project["results"]), revision]), project["id"]))
                connection.execute(
                    "UPDATE cut_jobs SET state = 'completed', lease = NULL, expires = NULL WHERE id = ?",
                    (job["id"],))
                if job["expires"] <= self.clock():
                    raise _CutLeaseExpired()
        except _CutLeaseExpired:
            return False
        return True


def _draft_history(connection, table, project_id, current, before):
    rows = connection.execute(
        f"SELECT id, parent, json_extract(manifest, '$.video_s') AS duration FROM {table} "
        f"WHERE project_id = ? AND (? IS NULL OR rowid < "
        f"(SELECT rowid FROM {table} WHERE project_id = ? AND id = ?)) "
        "ORDER BY rowid DESC LIMIT 20", (project_id, before, project_id, before))
    return [{**dict(row), "current": row["id"] == current} for row in rows]


class _EditLeaseExpired(Exception):
    """Roll back a result if the lease elapses while the publish transaction runs."""


class SqliteEdits:
    """Dispatch, fence and immutable publication for revision-bound styled previews.

    Every start reuses the cut store's approval check inside the caller's write transaction. The
    exact pinned catalog identity and guidance are snapshotted into the job here; the worker never
    reads a saved style again. `learning=None` keeps edit-only callers independent; when provided,
    its approval enqueue is isolated by a savepoint so learning-storage failures do not undo approval.
    """

    def __init__(self, projects, cuts_store, *, learning=None, clock=time, lease_seconds=900, max_attempts=2,
                 queue_seconds=3600):
        if not 0 < lease_seconds <= 900 or not 1 <= max_attempts <= 3 or not 0 < queue_seconds <= 3600:
            raise ValueError("invalid edit lease or retry bound")
        self.projects = projects
        self.cuts = cuts_store
        self.db = projects.db
        self.clock = clock
        self.lease_seconds = lease_seconds
        self.max_attempts = max_attempts
        self.queue_seconds = queue_seconds
        # Optional for callers that only need edit review; approval dispatches learning when supplied.
        self.learning = learning
        self.cuts.edits = self
        self._phase_supported = None
        self._visuals_supported = None

    def _has_phase(self, connection):
        """True once migration 009 added edit_jobs.phase (older schemas in staged
        upgrades insert/claim without it and behave as the legacy single phase)."""
        if self._phase_supported is None:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(edit_jobs)")}
            self._phase_supported = "phase" in columns
        return self._phase_supported

    def _has_visuals(self, connection):
        if self._visuals_supported is None:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(edit_jobs)")}
            self._visuals_supported = "visual_endpoint" in columns
        return self._visuals_supported

    @staticmethod
    def _live(connection, account, program, project_id):
        return connection.execute(
            "SELECT * FROM projects WHERE id = ? AND account = ? AND program = ?",
            (project_id, account, program)).fetchone()

    @staticmethod
    def _manifest(connection, project_id, revision):
        row = connection.execute(
            "SELECT manifest FROM edit_revisions WHERE project_id = ? AND id = ?",
            (project_id, revision)).fetchone()
        return json.loads(row[0]) if row else None

    def request(self, scope, cut_revision, resolve_style, check_cut, visual_endpoint=None):
        with self.db.transaction() as connection:
            project = self._live(connection, *scope)
            if project is None:
                raise EditError("not_found")
            if project["cut_revision"] != cut_revision:
                raise EditError("stale_revision")
            if project["style_pin"] is None:
                raise EditError("style_not_selected")
            pin = json.loads(project["style_pin"])
            exact_pin = _Pin(pin["style_id"], pin["version"], pin.get("instructions"))
            snapshot = resolve_style(scope, exact_pin)
            taste_snapshot = None
            if connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'taste_preferences'").fetchone():
                from ..taste import applicable, apply
                effective, applied = apply(snapshot.guidance, applicable(connection, scope, snapshot.style_id))
                if applied:
                    taste_snapshot = {"base_digest": snapshot.guidance_digest, "rules": applied}
                    snapshot = snapshot_style(exact_pin, effective)
            now = self.clock()
            self._expire(connection, now)
            working = connection.execute(
                "SELECT * FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone()
            has_visuals = self._has_visuals(connection)
            if visual_endpoint and not has_visuals:
                raise EditError("visual_prep_unavailable")
            if working is not None:
                if (dict(working).get("visual_endpoint") == visual_endpoint
                        and bool(dict(working).get("visual_consent")) == bool(visual_endpoint)
                        and working["cut_revision"] == cut_revision
                        and working["style_pin"] == project["style_pin"]
                        and working["guidance_digest"] == snapshot.guidance_digest
                        and working["instructions_digest"] == snapshot.instructions_digest
                        and working["parent"] is None and working["target"] is None
                        and working["request_digest"] is None and working["decision_digest"] is None):
                    return working["id"], True
                raise EditError("edit_in_progress")
            # Cut approval, currency, stage and active cut-job absence are checked atomically here.
            try:
                self.cuts.require_styling_approval(connection, scope, cut_revision)
            except CutError as error:
                raise EditError({"not_ready": "stale_revision"}.get(error.code, error.code)) from None
            check_cut(scope, cut_revision)
            instructions = snapshot.instructions
            if instructions is not None and (type(instructions) is not str or len(instructions) > 4000):
                raise EditError("style_unavailable")
            manifest = self.cuts.revision(scope, cut_revision)
            if manifest is None:
                raise EditError("cut_unavailable")
            job_id = secrets.token_hex(16)
            columns = ("id, project_id, account, program, cut_revision, style_pin, "
                       "guidance_digest, instructions_digest, guidance, cut_manifest, queued_until, state")
            values = [job_id, project["id"], project["account"], project["program"], cut_revision,
                      project["style_pin"], snapshot.guidance_digest, snapshot.instructions_digest,
                      json.dumps(snapshot.guidance, sort_keys=True), json.dumps(manifest, sort_keys=True),
                      now + self.queue_seconds]
            placeholders = ["?"] * len(values) + ["'queued'"]
            if self._has_phase(connection):
                columns += ", phase"
                values.append("stills")
                placeholders.append("?")
            if visual_endpoint:
                columns += ", visual_consent, visual_endpoint"
                values.extend([1, visual_endpoint])
                placeholders.extend(["?", "?"])
            if taste_snapshot:
                columns += ", taste_snapshot"
                values.append(json.dumps(taste_snapshot, sort_keys=True))
                placeholders.append("?")
            connection.execute(
                f"INSERT INTO edit_jobs ({columns}) VALUES ({', '.join(placeholders)})", values)
            return job_id, False

    def revise_context(self, scope, revision):
        """Minimal trusted facts about the visible preview, given to the interpreter only."""
        with self.db.transaction() as connection:
            project, manifest = self._require_current(connection, scope, revision, allow_edit_work=True)
            parent_job = connection.execute(
                "SELECT guidance, cut_manifest FROM edit_jobs WHERE project_id = ? "
                "AND state = 'completed' ORDER BY rowid DESC LIMIT 1", (project["id"],)).fetchone()
            if parent_job is None:
                raise EditError("stale_revision")
            guidance = json.loads(parent_job["guidance"])
            detail = manifest.get("detail") or detail_from_manifest(manifest, guidance)
            facts = {key: manifest.get(key) for key in
                     ("captions", "cards", "zooms", "sfx", "music", "aspect")}
            facts["detail"] = detail
            return {"facts": facts, "detail": detail, "guidance": guidance}

    def record_turn(self, scope, revision, text, kind, message, model, digest):
        """Append one conversation turn, fenced by the still-current reviewable revision."""
        with self.db.transaction() as connection:
            project, _ = self._require_current(connection, scope, revision)
            connection.execute(
                "INSERT INTO edit_revision_turns (id, project_id, account, parent, request, kind, "
                "message, model, decision_digest, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (secrets.token_hex(16), project["id"], project["account"], revision, text.strip(),
                 kind, str(message)[:400], model, digest, _iso(datetime.now(timezone.utc))))

    def revise(self, scope, revision, text, decision, operation, model, prompt_sha256):
        """Queue one validated, parent-linked revision inside the currency transaction."""
        with self.db.transaction() as connection:
            project, parent = self._require_current(connection, scope, revision, allow_edit_work=True)
            parent_job = connection.execute(
                "SELECT * FROM edit_jobs WHERE project_id = ? "
                "AND state = 'completed' ORDER BY rowid DESC LIMIT 1", (project["id"],)).fetchone()
            if parent_job is None:
                raise EditError("stale_revision")
            try:
                applied = json.loads(parent_job["applied_operations"] or "[]")
            except (TypeError, ValueError):
                applied = []
            request_digest = canonical({"request": text.strip(), "decision": decision.digest,
                                        "model": model, "prompt_sha256": prompt_sha256})
            now = self.clock()
            self._expire(connection, now)
            working = connection.execute(
                "SELECT * FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone()
            if working is not None:
                if (working["parent"] == revision and working["target"] == operation["target"]
                        and working["request_digest"] == request_digest
                        and working["decision_digest"] == decision.digest
                        and working["cut_revision"] == project["cut_revision"]
                        and working["style_pin"] == project["style_pin"]):
                    return working["id"], True
                raise EditError("edit_in_progress")

            applied_operations = [*applied, operation]
            parent_guidance = json.loads(parent_job["guidance"])
            guidance_text = json.dumps(guidance_for_operations(parent_guidance, [operation]),
                                       sort_keys=True)
            pin = json.loads(project["style_pin"])
            snapshot = snapshot_style(_Pin(pin["style_id"], pin["version"], pin.get("instructions")),
                                      json.loads(guidance_text))
            parent_detail = parent.get("detail") or detail_from_manifest(parent, parent_guidance)
            job_id = secrets.token_hex(16)
            columns = ("id, project_id, account, program, cut_revision, style_pin, "
                       "guidance_digest, instructions_digest, guidance, cut_manifest, queued_until, state, "
                       "parent, target, request, request_digest, operation, decision_digest, model, "
                       "prompt_sha256, detail, applied_operations")
            values = [job_id, project["id"], project["account"], project["program"], project["cut_revision"],
                      project["style_pin"], snapshot.guidance_digest, snapshot.instructions_digest,
                      guidance_text, parent_job["cut_manifest"], now + self.queue_seconds, revision,
                      operation["target"], text.strip(), request_digest,
                      json.dumps(operation, sort_keys=True), decision.digest, model, prompt_sha256,
                      json.dumps(parent_detail, sort_keys=True),
                      json.dumps(applied_operations, sort_keys=True)]
            placeholders = ["?"] * 11 + ["'queued'"] + ["?"] * (len(values) - 11)
            if self._has_phase(connection):
                columns += ", phase"
                values.append("stills")
                placeholders.append("?")
            if self._has_visuals(connection):
                columns += ", visual_recipe"
                values.append(parent_job["visual_recipe"])
                placeholders.append("?")
            connection.execute(
                f"INSERT INTO edit_jobs ({columns}) "
                f"VALUES ({', '.join(placeholders)})", values)
            connection.execute(
                "INSERT INTO edit_revision_turns (id, project_id, account, parent, request, kind, "
                "message, model, decision_digest, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (secrets.token_hex(16), project["id"], project["account"], revision, text.strip(),
                 "revision", "Change request accepted. The preview stays available until the new one is ready.",
                 model, decision.digest, _iso(datetime.now(timezone.utc))))
            return job_id, False

    def _require_current(self, connection, scope, revision, *, allow_edit_work=False):
        """Live exact-input guard. Call only inside the action's own write transaction."""
        project = self._live(connection, *scope)
        if project is None:
            raise EditError("not_found")
        now = self.clock()
        self._expire(connection, now)
        self.cuts._expire(connection, now, project_id=project["id"])
        if connection.execute(
                "SELECT 1 FROM cut_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone():
            raise EditError("cut_in_progress")
        edit_busy = connection.execute(
                "SELECT 1 FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone()
        if not allow_edit_work and edit_busy:
            raise EditError("edit_in_progress")
        # Expiry may have restored the previous review stage.
        project = self._live(connection, *scope)
        manifest = self._manifest(connection, project["id"], revision)
        if (revision is None or project["edit_revision"] != revision or manifest is None
                or manifest.get("cut_revision") != project["cut_revision"]):
            raise EditError("stale_revision")
        if project["style_pin"] is None:
            raise EditError("style_not_selected")
        pin = json.loads(project["style_pin"])
        if (manifest.get("style_id") != pin.get("style_id")
                or manifest.get("style_version") != pin.get("version")
                or manifest.get("binding", {}).get("style_pin") != project["style_pin"]):
            raise EditError("style_stale_version")
        if not connection.execute(
                "SELECT 1 FROM cut_approvals WHERE project_id = ? AND revision = ?",
                (project["id"], project["cut_revision"])).fetchone():
            raise EditError("cut_not_approved")
        if not (project["stage"] == STAGE_EDIT_REVIEW or
                (allow_edit_work and edit_busy and project["stage"] == STAGE_STYLING)):
            raise EditError("stale_revision")
        return project, manifest

    @staticmethod
    def _approval(connection, project_id, revision):
        row = connection.execute(
            "SELECT id, revision, cut_revision, style_id, style_version, style_pin, approved_at "
            "FROM edit_approvals WHERE project_id = ? AND revision = ?",
            (project_id, revision)).fetchone()
        return dict(row) if row else None

    def approve(self, scope, revision):
        with self.db.transaction() as connection:
            project, manifest = self._require_current(connection, scope, revision)
            saved = self._approval(connection, project["id"], revision)
            if saved is not None:
                self._enqueue_learning(connection, scope, revision)
                return saved
            approval = {"id": secrets.token_hex(16), "revision": revision,
                        "cut_revision": manifest["cut_revision"], "style_id": manifest["style_id"],
                        "style_version": manifest["style_version"], "style_pin": project["style_pin"],
                        "approved_at": _iso(datetime.fromtimestamp(self.clock(), timezone.utc))}
            connection.execute(
                "INSERT INTO edit_approvals (id, project_id, revision, cut_revision, style_id, "
                "style_version, style_pin, approved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (approval["id"], project["id"], revision, approval["cut_revision"], approval["style_id"],
                 approval["style_version"], approval["style_pin"], approval["approved_at"]))
            self._enqueue_learning(connection, scope, revision)
            return approval

    def _enqueue_learning(self, connection, scope, revision):
        if self.learning is None:
            return
        connection.execute("SAVEPOINT edit_approval_learning")
        try:
            self.learning.enqueue(scope, revision)
        except sqlite3.Error:
            connection.execute("ROLLBACK TO SAVEPOINT edit_approval_learning")
        finally:
            connection.execute("RELEASE SAVEPOINT edit_approval_learning")

    def require_edit_approval(self, connection, scope, revision):
        """Future consumers MUST call this in the transaction that writes their dispatch.

        The returned identity is informational; it grants no authority outside this transaction.
        """
        if not connection.in_transaction:
            raise RuntimeError("edit authorization requires the consumer's write transaction")
        project = self._live(connection, *scope)
        if project is None:
            raise EditError("not_found")
        if project["edit_revision"] is None:
            raise EditError("edit_not_approved")
        project, manifest = self._require_current(connection, scope, revision)
        saved = self._approval(connection, project["id"], revision)
        if saved is None:
            raise EditError("edit_not_approved")
        if (saved["cut_revision"] != manifest["cut_revision"]
                or saved["style_pin"] != project["style_pin"]):
            raise EditError("stale_revision")
        return saved

    def prerequisite(self, scope, revision):
        with self.db.transaction() as connection:
            return self.require_edit_approval(connection, scope, revision)

    def status(self, scope):
        with self.db.transaction() as connection:
            now = self.clock()
            self._expire(connection, now)
            project = self._live(connection, *scope)
            if project is None:
                raise EditError("not_found")
            self.cuts._expire(connection, now, project_id=project["id"])
            columns = ("id, state, error, expires, attempt, queued_until, "
                       "cut_revision, style_pin, parent")
            if self._has_phase(connection):
                columns += ", phase, stills_artifact"
            latest = connection.execute(
                f"SELECT {columns} FROM edit_jobs "
                "WHERE project_id = ? ORDER BY rowid DESC LIMIT 1",
                (project["id"],)).fetchone()
            job = dict(latest) if latest else None
            busy = connection.execute(
                "SELECT 1 FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone()
            cut_busy = connection.execute(
                "SELECT 1 FROM cut_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                (project["id"],)).fetchone()
            approved_cut = connection.execute(
                "SELECT 1 FROM cut_approvals WHERE project_id = ? AND revision = ?",
                (project["id"], project["cut_revision"])).fetchone()
            can_start = bool(
                project["stage"] == STAGE_CUT_REVIEW and project["cut_revision"]
                and project["style_pin"] is not None and not busy and not cut_busy and approved_cut)
            manifest = self._manifest(connection, project["id"], project["edit_revision"])
            blocker = None
            try:
                self._require_current(connection, scope, project["edit_revision"])
            except EditError as error:
                blocker = error.code
            approval = self._approval(connection, project["id"], project["edit_revision"])
            can_revise = manifest is not None and blocker is None
            turns = [dict(row) for row in connection.execute(
                "SELECT id, parent, request, kind, message, model, decision_digest, at "
                "FROM edit_revision_turns WHERE project_id = ? AND parent = ? ORDER BY rowid",
                (project["id"], project["edit_revision"]))]
            return (manifest, job, project["stage"], can_start, can_revise,
                    project["cut_revision"], project["style_pin"], turns, approval, blocker,
                    bool(cut_busy))

    def history(self, scope, *, before=None):
        with self.db.transaction() as connection:
            project = self._live(connection, *scope)
            if project is None:
                raise EditError("not_found")
            return _draft_history(connection, "edit_revisions", scope[2], project["edit_revision"], before)

    def editor_timeline(self, scope, revision, *, source_spans=False):
        with self.db.transaction() as connection:
            if self._live(connection, *scope) is None:
                raise EditError("not_found")
            row = connection.execute(
                "SELECT edit.editor_timeline, json_extract(cut.manifest, '$.timeline') AS cut_spans "
                "FROM edit_revisions AS edit LEFT JOIN cut_revisions AS cut "
                "ON cut.project_id = edit.project_id AND cut.id = edit.cut_revision "
                "WHERE edit.project_id = ? AND edit.id = ?",
                (scope[2], revision)).fetchone()
            if row is None:
                raise EditError("not_found")
            if not row["editor_timeline"]:
                return None
            timeline = json.loads(row["editor_timeline"])
            if row["cut_spans"]:
                spans = json.loads(row["cut_spans"])
                timeline["segments"] = [round(end - start, 3) for start, end in spans]
            else:
                spans = []
            if (footage := timeline.get("footage")) and "clips" not in footage:
                from ..editor_scene import clips_from_cut
                footage["clips"] = clips_from_cut(spans, footage["fps"], footage["source_duration"])
            if source_spans:
                timeline["source_spans"] = spans
            return timeline

    def revision(self, scope, revision):
        with self.db.transaction() as connection:
            if self._live(connection, *scope) is None:
                return None
            return self._manifest(connection, scope[2], revision)

    def _expire(self, connection, now, project_id=None):
        suffix = " AND project_id = ?" if project_id is not None else ""
        params = lambda base: base + ((project_id,) if project_id is not None else ())
        # An elapsed running lease is retryable below the bound, not a failed job.
        connection.execute(
            "UPDATE edit_jobs SET state = 'queued', error = 'lease_expired', lease = NULL, expires = NULL, "
            "queued_until = ? WHERE state = 'running' AND expires <= ? AND attempt < ?" + suffix,
            params((now + self.queue_seconds, now, self.max_attempts)))
        connection.execute(
            "UPDATE edit_jobs SET state = 'failed', error = 'attempts_exhausted', lease = NULL, expires = NULL "
            "WHERE state = 'running' AND expires <= ? AND attempt >= ?" + suffix,
            params((now, self.max_attempts)))
        connection.execute(
            "UPDATE edit_jobs SET state = 'failed', error = 'queue_expired', lease = NULL, expires = NULL "
            "WHERE state = 'queued' AND queued_until <= ?" + suffix, params((now,)))
        project_filter = " AND id = ?" if project_id is not None else ""
        project_params = (project_id,) if project_id is not None else ()
        # Return a project whose only job just expired to the stage of its latest attempt: a failed
        # revision leaves the previous preview reviewable instead of sending the creator to cut review.
        connection.execute(
            "UPDATE projects SET stage = CASE WHEN (SELECT parent FROM edit_jobs WHERE project_id = "
            "projects.id ORDER BY rowid DESC LIMIT 1) IS NOT NULL THEN ? ELSE ? END "
            "WHERE stage = ? AND id NOT IN "
            "(SELECT project_id FROM edit_jobs WHERE state IN ('queued', 'running')) "
            "AND (SELECT state FROM edit_jobs WHERE project_id = projects.id "
            "ORDER BY rowid DESC LIMIT 1) = 'failed'" + project_filter,
            (STAGE_EDIT_REVIEW, STAGE_CUT_REVIEW, STAGE_STYLING) + project_params)

    def claim(self):
        with self.db.transaction() as connection:
            now = self.clock()
            self._expire(connection, now)
            queued = ("state = 'queued' AND phase != 'await_stills'" if self._has_phase(connection)
                      else "state = 'queued'")
            row = connection.execute(
                f"SELECT * FROM edit_jobs WHERE ({queued}) "
                "OR (state = 'running' AND expires <= ?) "
                "ORDER BY rowid LIMIT 1", (now,)).fetchone()
            if row is None:
                return None
            lease, expires = secrets.token_hex(16), now + self.lease_seconds
            connection.execute(
                "UPDATE edit_jobs SET state = 'running', attempt = attempt + 1, lease = ?, expires = ?, "
                "error = NULL WHERE id = ?", (lease, expires, row["id"]))
            connection.execute(
                "UPDATE projects SET stage = ? WHERE id = ? AND stage IN (?, ?)",
                (STAGE_STYLING, row["project_id"], STAGE_CUT_REVIEW, STAGE_EDIT_REVIEW))
            return {**dict(row), "state": "running", "attempt": row["attempt"] + 1, "lease": lease,
                    "expires": expires, "error": None}

    def _current(self, connection, job):
        row = connection.execute("SELECT * FROM edit_jobs WHERE id = ?", (job["id"],)).fetchone()
        if row is None or dict(row) != job or row["state"] != "running" or row["expires"] <= self.clock():
            return None
        project = self._live(connection, row["account"], row["program"], row["project_id"])
        if (project is None or project["cut_revision"] != row["cut_revision"]
                or project["style_pin"] != row["style_pin"]
                or project["stage"] not in (STAGE_CUT_REVIEW, STAGE_STYLING)
                or connection.execute(
                    "SELECT 1 FROM cut_jobs WHERE project_id = ? AND state IN ('queued', 'running')",
                    (project["id"],)).fetchone()):
            return None
        if row["parent"] is not None and project["edit_revision"] != row["parent"]:
            return None
        return project

    def work_input(self, job):
        with self.db.transaction() as connection:
            return self._current(connection, job) is not None

    def fail(self, job, error, *, retry=False):
        with self.db.transaction() as connection:
            if self._current(connection, job) is None:
                return False
            state = "queued" if retry and job["attempt"] < self.max_attempts else "failed"
            connection.execute(
                "UPDATE edit_jobs SET state = ?, error = ?, lease = NULL, expires = NULL WHERE id = ?",
                (state, error, job["id"]))
            connection.execute(
                "UPDATE projects SET stage = CASE WHEN ? IS NOT NULL THEN ? ELSE ? END "
                "WHERE id = ? AND stage = ? AND NOT EXISTS "
                "(SELECT 1 FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running'))",
                (job["parent"], STAGE_EDIT_REVIEW, STAGE_CUT_REVIEW, job["project_id"],
                 STAGE_STYLING, job["project_id"]))
            return True

    def mark_stills_ready(self, job, artifact, visual_recipe=None):
        """Park a claimed stills-phase job for the creator's approval.

        The attempt counter resets: the render phase is a fresh claim with its
        own retry budget, and the approval window gets a full queue window.
        """
        with self.db.transaction() as connection:
            if self._current(connection, job) is None:
                return False
            now = self.clock()
            recipe_column = ", visual_recipe = ?" if self._has_visuals(connection) else ""
            recipe_value = (json.dumps(visual_recipe, sort_keys=True),) if recipe_column else ()
            cursor = connection.execute(
                "UPDATE edit_jobs SET state = 'queued', phase = 'await_stills', lease = NULL, "
                f"expires = NULL, attempt = 0, queued_until = ?, stills_artifact = ?{recipe_column} "
                "WHERE id = ? AND lease = ? AND state = 'running'",
                (now + self.queue_seconds, json.dumps(artifact, sort_keys=True),
                 *recipe_value, job["id"], job["lease"]))
            return cursor.rowcount == 1

    def _awaiting_stills(self, connection, scope):
        project = self._live(connection, *scope)
        if project is None:
            raise EditError("not_found")
        now = self.clock()
        self._expire(connection, now, project_id=project["id"])
        project = self._live(connection, *scope)
        job = connection.execute(
            "SELECT * FROM edit_jobs WHERE project_id = ? AND phase = 'await_stills' AND state = 'queued' "
            "ORDER BY rowid DESC LIMIT 1", (project["id"],)).fetchone()
        return project, job

    def _fail_awaiting(self, connection, job, error):
        connection.execute(
            "UPDATE edit_jobs SET state = 'failed', error = ?, lease = NULL, expires = NULL WHERE id = ?",
            (error, job["id"]))
        connection.execute(
            "UPDATE projects SET stage = CASE WHEN ? IS NOT NULL THEN ? ELSE ? END "
            "WHERE id = ? AND stage = ? AND NOT EXISTS "
            "(SELECT 1 FROM edit_jobs WHERE project_id = ? AND state IN ('queued', 'running'))",
            (job["parent"], STAGE_EDIT_REVIEW, STAGE_CUT_REVIEW, job["project_id"],
             STAGE_STYLING, job["project_id"]))

    def approve_stills(self, scope, cut_revision):
        with self.db.transaction() as connection:
            project, job = self._awaiting_stills(connection, scope)
            if job is None:
                raise EditError("stills_not_ready")
            if job["cut_revision"] != project["cut_revision"] or job["style_pin"] != project["style_pin"]:
                self._fail_awaiting(connection, job, "stale_revision")
                raise EditError("stale_revision")
            now = self.clock()
            connection.execute(
                "UPDATE edit_jobs SET phase = 'render', queued_until = ?, error = NULL WHERE id = ?",
                (now + self.queue_seconds, job["id"]))
            return job["id"]

    def reject_stills(self, scope, cut_revision):
        with self.db.transaction() as connection:
            project, job = self._awaiting_stills(connection, scope)
            if job is None:
                raise EditError("stills_not_ready")
            if job["cut_revision"] != project["cut_revision"] or job["style_pin"] != project["style_pin"]:
                self._fail_awaiting(connection, job, "stale_revision")
                raise EditError("stale_revision")
            self._fail_awaiting(connection, job, "stills_rejected")
            return job["id"]

    def stills_job(self, scope):
        """The latest job that produced stills (awaiting approval or rendering), or None."""
        with self.db.transaction() as connection:
            project = self._live(connection, *scope)
            if project is None:
                return None
            row = connection.execute(
                "SELECT * FROM edit_jobs WHERE project_id = ? AND stills_artifact IS NOT NULL "
                "ORDER BY rowid DESC LIMIT 1", (project["id"],)).fetchone()
            return dict(row) if row else None

    def publish(self, job, manifest, editor_timeline=None):
        encoded = json.dumps(manifest, allow_nan=False)
        try:
            with self.db.transaction() as connection:
                project = self._current(connection, job)
                if project is None or manifest.get("binding") != edit_binding(job):
                    return False
                revision = manifest["id"]
                detail = manifest.get("detail")
                connection.execute(
                    "INSERT INTO edit_revisions (id, project_id, cut_revision, manifest, parent, target, "
                    "request_digest, operation, decision_digest, model, prompt_sha256, detail, "
                    "applied_operations, request) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (revision, project["id"], job["cut_revision"], encoded, job["parent"],
                     job["target"], job["request_digest"], job["operation"],
                     job["decision_digest"], job["model"], job["prompt_sha256"],
                     json.dumps(detail, sort_keys=True) if detail is not None else None,
                     job["applied_operations"], job["request"]))
                if editor_timeline is not None:
                    connection.execute(
                        "UPDATE edit_revisions SET editor_timeline = ? WHERE id = ?",
                        (json.dumps(editor_timeline, allow_nan=False), revision))
                connection.execute(
                    "UPDATE projects SET edit_revision = ?, stage = ? WHERE id = ?",
                    (revision, STAGE_EDIT_REVIEW, project["id"]))
                connection.execute(
                    "UPDATE edit_jobs SET state = 'completed', lease = NULL, expires = NULL WHERE id = ?",
                    (job["id"],))
                if job.get("taste_snapshot"):
                    rules = json.loads(job["taste_snapshot"])["rules"]
                    connection.executemany(
                        "UPDATE taste_preferences SET applied = applied + 1 WHERE id = ? AND value = ?",
                        [(rule["id"], rule["value"]) for rule in rules])
                if job["expires"] <= self.clock():
                    raise _EditLeaseExpired()
        except _EditLeaseExpired:
            return False
        return True


class _LearningLeaseExpired(Exception):
    pass


class SqliteLearning:
    """Approval-bound learning generations and explicit preference persistence."""
    def __init__(self, edits, catalog, *, clock=time, lease_seconds=60, max_attempts=2,
                 queue_seconds=3600):
        if not 0 < lease_seconds <= 60 or not 1 <= max_attempts <= 3 or not 0 < queue_seconds <= 3600:
            raise ValueError("invalid learning retry or lease bound")
        self.edits, self.catalog = edits, catalog
        self.db = edits.db if edits is not None else catalog.db
        self.clock, self.lease_seconds = clock, lease_seconds
        self.max_attempts, self.queue_seconds = max_attempts, queue_seconds

    def bind_edits(self, edits):
        """Complete the composition cycle before passing this store to SqliteEdits."""
        if self.edits is not None or edits.db is not self.db:
            raise ValueError("learning store is already bound or uses another database")
        self.edits = edits

    @staticmethod
    def _scope(row):
        return row["account"], row["program"], row["project_id"]

    @staticmethod
    def _latest(connection, project_id):
        return connection.execute("SELECT * FROM learning_jobs WHERE project_id = ? ORDER BY generation DESC LIMIT 1",
                                  (project_id,)).fetchone()

    def _source(self, connection, row):
        try:
            approval = self.edits.require_edit_approval(connection, self._scope(row), row["revision"])
            return (approval["id"] == row["approval_id"] and approval["cut_revision"] == row["cut_revision"]
                    and approval["style_pin"] == row["style_pin"]
                    and approval["style_id"] == row["style_id"] and approval["style_version"] == row["base_version"])
        except (EditError, TypeError, ValueError, KeyError, AttributeError):
            return False

    def _evidence(self, connection, scope, revision, style):
        from ..learning import CONFIG, LearningError, validate_evidence
        ancestry, seen, cursor = [], set(), revision
        while cursor is not None:
            if cursor in seen or len(ancestry) > CONFIG["max_changes"]:
                raise LearningError("invalid_evidence")
            seen.add(cursor)
            row = connection.execute("SELECT * FROM edit_revisions WHERE project_id = ? AND id = ?",
                                     (scope[2], cursor)).fetchone()
            if row is None:
                raise LearningError("invalid_evidence")
            manifest = json.loads(row["manifest"])
            bound = manifest.get("binding")
            if type(bound) is not dict or type(bound.get("id")) is not str:
                raise LearningError("invalid_evidence")
            job_row = connection.execute(
                "SELECT * FROM edit_jobs WHERE id = ? AND project_id = ? AND account = ? AND program = ? AND state = 'completed'",
                (bound["id"], scope[2], scope[0], scope[1])).fetchone()
            if job_row is None:
                raise LearningError("invalid_evidence")
            job = dict(job_row)
            # Completion clears the lease column, but the immutable manifest retains the exact
            # published attempt. All other binding fields must still match the completed job.
            if (bound != edit_binding({**job, "lease": bound.get("lease")})
                    or not isinstance(bound.get("lease"), str) or len(bound["lease"]) != 32
                    or row["parent"] != job["parent"] or row["operation"] != job["operation"]
                    or manifest.get("id") != cursor or manifest.get("cut_revision") != job["cut_revision"]
                    or manifest.get("guidance_digest") != job["guidance_digest"]):
                raise LearningError("invalid_evidence")
            # Revalidate the published contract, stripping only fields added by trusted storage.
            # This also rejects malformed baseline counters/provenance instead of guessing defaults.
            projection = {k: v for k, v in manifest.items() if k != "id"}
            if type(projection.get("artifact")) is not dict:
                raise LearningError("invalid_evidence")
            projection["artifact"] = {k: v for k, v in projection["artifact"].items() if k != "key"}
            try:
                validate_manifest({**job, "lease": bound["lease"]}, projection)
                stored_pin = json.loads(job["style_pin"])
                snapshot = snapshot_style(_Pin(stored_pin["style_id"], stored_pin["version"], stored_pin.get("instructions")),
                                          json.loads(job["guidance"]))
                if (snapshot.guidance_digest != job["guidance_digest"]
                        or snapshot.instructions_digest != job["instructions_digest"]):
                    raise LearningError("invalid_evidence")
            except (EditError, TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):
                raise LearningError("invalid_evidence") from None
            if (any(re.fullmatch(r"[0-9]+ " + key, manifest[key]) is None for key in ("captions", "cards", "zooms"))
                    or manifest["music"] not in ("on", "off") or manifest["sfx"] not in ("on", "off")):
                raise LearningError("invalid_evidence")
            ancestry.append((dict(row), manifest, job))
            cursor = row["parent"]
        ancestry.reverse()
        root, initial, first_job = ancestry[0]
        pin = json.loads(first_job["style_pin"])
        if pin["style_id"] != style["style_id"] or pin["version"] != style["version"]:
            raise LearningError("invalid_evidence")
        expected_guidance = json.loads(style["guidance"])
        if first_job.get("taste_snapshot"):
            from ..taste import apply
            taste = json.loads(first_job["taste_snapshot"])
            if taste["base_digest"] != style["guidance_digest"]:
                raise LearningError("invalid_evidence")
            expected_guidance, _ = apply(expected_guidance, taste["rules"])
        expected = snapshot_style(_Pin(pin["style_id"], pin["version"], pin.get("instructions")),
                                  expected_guidance)
        if first_job["guidance_digest"] != expected.guidance_digest:
            raise LearningError("invalid_evidence")
        baseline = detail_from_manifest(initial, json.loads(first_job["guidance"]))
        changes, applied = [], []
        for row, manifest, job in ancestry[1:]:
            # The manifest identifies the completed job. Old (pre-008) revisions have NULL text;
            # use that bound job's original request, never the current parent-filtered UI turns.
            request = job["request"]
            if request is None:
                turns = connection.execute(
                    "SELECT DISTINCT request FROM edit_revision_turns WHERE project_id = ? AND account = ? "
                    "AND parent = ? AND decision_digest = ? AND model = ? AND kind = 'revision'",
                    (scope[2], scope[0], row["parent"], row["decision_digest"], row["model"])).fetchall()
                if len(turns) != 1:
                    raise LearningError("invalid_evidence")
                request = turns[0][0]
            if (row["request"] is not None and row["request"] != request
                    or any(row[k] != job[k] for k in ("target", "request_digest", "decision_digest", "model", "prompt_sha256"))
                    or job["cut_revision"] != first_job["cut_revision"] or job["style_pin"] != first_job["style_pin"]):
                raise LearningError("invalid_evidence")
            op = json.loads(row["operation"])
            applied.append(op)
            if (json.loads(job["applied_operations"]) != applied
                    or manifest.get("operation") != row["operation"]
                    or manifest.get("detail") != op.get("detail")
                    or manifest.get("request_digest") != row["request_digest"]):
                raise LearningError("invalid_evidence")
            changes.append({"revision": row["id"], "parent": row["parent"], "request": request,
                            **{key: row[key] for key in ("request_digest", "decision_digest", "model", "prompt_sha256")},
                            "operation": op})
        evidence = {"version": 1, "initial_revision": root["id"], "baseline": baseline,
                    "final": ancestry[-1][1].get("detail") or baseline,
                    "initial_guidance": json.loads(first_job["guidance"]), "changes": changes,
                    "manifest_digests": {row["id"]: canonical(manifest) for row, manifest, _ in ancestry},
                    "instructions_excluded": bool(pin.get("instructions")),
                    "style": {"id": style["style_id"], "name": style["name"], "base_version": style["version"],
                              "guidance_digest": expected.guidance_digest}}
        return validate_evidence(evidence)

    def enqueue(self, scope, revision, *, retry_id=None):
        from ..learning import CONFIG, LearningError
        with self.db.transaction() as connection:
            # This is deliberately before replay/retry: no prior event is a reusable grant.
            approval = self.edits.require_edit_approval(connection, scope, revision)
            self._expire(connection)
            latest = self._latest(connection, scope[2])
            if retry_id is not None:
                if latest is None or latest["id"] != retry_id or latest["revision"] != revision:
                    raise LearningError("not_found")
                if latest["state"] in ("queued", "running"):
                    raise LearningError("not_retryable")
            elif latest is not None and latest["revision"] == revision:
                return self._view(connection, latest, replayed=True)
            generation = latest["generation"] + 1 if latest else 1
            if latest:
                connection.execute("UPDATE learning_jobs SET state = 'superseded', lease = NULL, expires = NULL WHERE id = ?",
                                   (latest["id"],))
            state, error, evidence = "queued", None, {}
            try:
                try:
                    style = self.catalog.version(scope, approval["style_id"], approval["style_version"], connection=connection)
                except Exception:
                    raise LearningError("catalog_unavailable") from None
                if style is None or not style["approved"] or not style["name"] or not style["current_version"]:
                    raise LearningError("catalog_unavailable")
                evidence = self._evidence(connection, scope, revision, style)
            except LearningError as failure:
                state, error = "failed", failure.code
            except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
                state, error = "failed", "invalid_evidence"
            job_id = secrets.token_hex(16)
            connection.execute(
                "INSERT INTO learning_jobs (id, project_id, account, program, revision, approval_id, cut_revision, "
                "style_id, base_version, style_pin, generation, evidence, evidence_digest, config, config_digest, "
                "state, error, queued_until) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (job_id, scope[2], scope[0], scope[1], revision, approval["id"], approval["cut_revision"],
                 approval["style_id"], approval["style_version"], approval["style_pin"], generation,
                 json.dumps(evidence, sort_keys=True), canonical(evidence), json.dumps(CONFIG, sort_keys=True),
                 canonical(CONFIG), state, error, self.clock() + self.queue_seconds))
            return self._view(connection, self._latest(connection, scope[2]))

    def _expire(self, connection):
        now = self.clock()
        connection.execute(
            "UPDATE learning_jobs SET state = CASE WHEN attempt >= ? THEN 'failed' ELSE 'queued' END, "
            "error = CASE WHEN attempt >= ? THEN 'attempts_exhausted' ELSE NULL END, lease = NULL, expires = NULL "
            "WHERE state = 'running' AND expires <= ?", (self.max_attempts, self.max_attempts, now))
        connection.execute("UPDATE learning_jobs SET state = 'failed', error = 'queue_expired', lease = NULL, expires = NULL "
                           "WHERE state = 'queued' AND queued_until <= ?", (now,))

    def _stale(self, connection, row):
        connection.execute("UPDATE learning_jobs SET state = 'stale', error = 'stale_source', lease = NULL, expires = NULL "
                           "WHERE id = ? AND state != 'superseded'", (row["id"],))

    def _view(self, connection, row, *, replayed=False):
        from ..learning import MESSAGES
        eligible = self._source(connection, row)
        if not eligible and row["state"] != "superseded":
            self._stale(connection, row)
            row = connection.execute("SELECT * FROM learning_jobs WHERE id = ?", (row["id"],)).fetchone()
        try:
            style = self.catalog.version(self._scope(row), row["style_id"], row["base_version"], connection=connection)
        except Exception:
            style = None
        current_version = style["current_version"] if style and style["approved"] else None
        conflict = current_version is not None and current_version != row["base_version"]
        proposal = connection.execute("SELECT * FROM learning_proposals WHERE analysis_id = ?", (row["id"],)).fetchone()
        result = None
        if proposal and eligible and row["state"] == "ready":
            try:
                if not style or not style["name"] or not style["approved"] or not current_version:
                    from ..learning import LearningError
                    raise LearningError("catalog_unavailable")
                result = json.loads(proposal["result"])
                self._validate_stored(row, result)
                self._evidence_current(connection, row)
            except Exception as error:
                result = None
                code = "catalog_unavailable" if getattr(error, "code", None) == "catalog_unavailable" else "invalid_result"
                connection.execute("UPDATE learning_jobs SET state = 'failed', error = ? WHERE id = ?", (code, row["id"]))
                row = connection.execute("SELECT * FROM learning_jobs WHERE id = ?", (row["id"],)).fetchone()
        saved = bool(result and connection.execute(
            "SELECT 1 FROM taste_preferences WHERE proposal_id = ? LIMIT 1", (proposal["id"],)).fetchone())
        return {"analysis_id": row["id"], "proposal_id": proposal["id"] if result else None,
                "generation": row["generation"], "revision": row["revision"], "cut_revision": row["cut_revision"],
                "approval_id": row["approval_id"], "state": row["state"], "error": row["error"],
                "message": MESSAGES.get(row["error"]) or (MESSAGES["catalog_unavailable"] if style is None else None),
                "replayed": replayed,
                "style": {"id": row["style_id"], "name": style["name"] if style else None,
                          "base_version": row["base_version"], "current_version": current_version},
                "conflict": conflict, "result": result,
                "can_retry": eligible and row["state"] not in ("queued", "running", "superseded"),
                "reviewable": bool(result and result["candidates"] and not conflict and style and style["name"]),
                "saved": saved}

    @staticmethod
    def _request(row):
        from ..learning import binding, validate_request
        return validate_request({"version": 1, "binding": binding(row), "config": json.loads(row["config"]),
                                 "evidence": json.loads(row["evidence"])})

    def _validate_stored(self, row, result):
        from ..learning import validate_stored_result
        # Ready jobs have released their lease; the immutable proposal retains its published binding.
        original = {**dict(row), "lease": result["binding"]["lease"]}
        validate_stored_result(self._request(original), result)

    def _evidence_current(self, connection, row):
        from ..learning import CONFIG, LearningError
        try:
            try:
                style = self.catalog.version(self._scope(row), row["style_id"], row["base_version"], connection=connection)
            except Exception:
                raise LearningError("catalog_unavailable") from None
            if style is None or not style["name"] or not style["approved"]:
                raise LearningError("catalog_unavailable")
            if (canonical(self._evidence(connection, self._scope(row), row["revision"], style)) != row["evidence_digest"]
                    or canonical(json.loads(row["evidence"])) != row["evidence_digest"]
                    or json.loads(row["config"]) != CONFIG or canonical(CONFIG) != row["config_digest"]):
                raise LearningError("invalid_evidence")
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
            raise LearningError("invalid_evidence") from None

    def status(self, scope):
        from ..learning import LearningError
        with self.db.transaction() as connection:
            project = self.edits._live(connection, *scope)
            if project is None:
                raise LearningError("not_found")
            self._expire(connection)
            row = self._latest(connection, scope[2])
            if row:
                return self._view(connection, row)
            revision = project["edit_revision"]
            approval = self.edits._approval(connection, scope[2], revision) if revision else None
            style = None
            if approval:
                style = self.catalog.version(scope, approval["style_id"], approval["style_version"],
                                             connection=connection)
            return {"state": "idle", "analysis_id": None, "proposal_id": None,
                    "revision": revision, "cut_revision": approval["cut_revision"] if approval else None,
                    "approval_id": approval["id"] if approval else None,
                    "style": ({"id": approval["style_id"], "name": style["name"] if style else None,
                               "base_version": approval["style_version"],
                               "current_version": style["current_version"] if style else None}
                              if approval else None),
                    "conflict": False, "result": None, "error": None, "message": None,
                    "can_retry": False, "reviewable": False, "saved": False}

    def claim(self):
        with self.db.transaction() as connection:
            self._expire(connection)
            rows = connection.execute("SELECT * FROM learning_jobs WHERE state = 'queued' ORDER BY rowid").fetchall()
            for row in rows:
                if self._latest(connection, row["project_id"])["id"] != row["id"] or not self._source(connection, row):
                    self._stale(connection, row)
                    continue
                lease, expires = secrets.token_hex(16), self.clock() + self.lease_seconds
                connection.execute("UPDATE learning_jobs SET state = 'running', attempt = attempt + 1, lease = ?, expires = ?, "
                                   "error = NULL WHERE id = ?", (lease, expires, row["id"]))
                return dict(connection.execute("SELECT * FROM learning_jobs WHERE id = ?", (row["id"],)).fetchone())
            return None

    def _attempt(self, connection, job):
        from ..learning import BIND_FIELDS, LearningError
        row = connection.execute("SELECT * FROM learning_jobs WHERE id = ?", (job.get("id"),)).fetchone()
        # Attempt identity fences foreign/newer leases. Payload mismatch fails only this owned
        # attempt; expiry recovery cannot clear a newer worker's lease.
        if row is None or row["state"] != "running" or any(row[k] != job.get(k) for k in BIND_FIELDS):
            return None
        if row["expires"] <= self.clock():
            self._expire(connection)
            return None
        if self._latest(connection, row["project_id"])["id"] != row["id"] or not self._source(connection, row):
            self._stale(connection, row)
            return None
        try:
            if dict(row) != job:
                raise LearningError("invalid_evidence")
            self._evidence_current(connection, row)
        except LearningError as error:
            self._finish_failure(connection, row, error.code)
            return None
        return row

    def work_input(self, job):
        from ..learning import LearningError
        with self.db.transaction() as connection:
            row = self._attempt(connection, job)
            if row is None:
                return None
            try:
                return self._request(row)
            except (LearningError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
                self._finish_failure(connection, row, "invalid_evidence")
                return None

    @staticmethod
    def _finish_failure(connection, row, error):
        connection.execute("UPDATE learning_jobs SET state = 'failed', error = ?, lease = NULL, expires = NULL WHERE id = ?",
                           (error, row["id"]))

    def fail(self, job, error="analysis_failed", *, retry=False):
        from ..learning import MESSAGES
        if error not in MESSAGES:
            error = "analysis_failed"
        with self.db.transaction() as connection:
            row = self._attempt(connection, job)
            if row is None:
                return False
            if retry and row["attempt"] < self.max_attempts:
                connection.execute("UPDATE learning_jobs SET state = 'queued', error = ?, lease = NULL, expires = NULL, "
                                   "queued_until = ? WHERE id = ?",
                                   (error, self.clock() + self.queue_seconds, row["id"]))
            else:
                self._finish_failure(connection, row, error)
            return True

    def publish(self, job, result):
        from ..learning import LearningError, validate_result
        try:
            with self.db.transaction() as connection:
                row = self._attempt(connection, job)
                if row is None:
                    return False
                try:
                    validate_result(self._request(row), result)
                except (LearningError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
                    self._finish_failure(connection, row, "invalid_result")
                    return False
                # Catalog head drift is surfaced by status/guard, never a rebase or style write.
                connection.execute("INSERT INTO learning_proposals (id, analysis_id, result) VALUES (?, ?, ?)",
                                   (secrets.token_hex(16), row["id"], json.dumps(result, sort_keys=True, allow_nan=False)))
                connection.execute("UPDATE learning_jobs SET state = 'ready', error = NULL, lease = NULL, expires = NULL WHERE id = ?",
                                   (row["id"],))
                if job["expires"] <= self.clock():
                    raise _LearningLeaseExpired()
        except _LearningLeaseExpired:
            # The insertion rolled back. Expire only this original attempt, never a reclaimed lease.
            self.fail(job, "attempts_exhausted")
            return False
        return True

    def require_proposal(self, connection, scope, proposal_id, *, current_version):
        """5.2 boundary: validate inside the caller's transaction; no reusable authorization token."""
        from ..learning import LearningError
        if not self.db.owns_transaction(connection):
            raise RuntimeError("proposal authorization requires the caller's write transaction")
        row = connection.execute(
            "SELECT j.*, p.id AS proposal_id, p.result AS proposal_result FROM learning_jobs j JOIN learning_proposals p "
            "ON p.analysis_id = j.id WHERE p.id = ? AND j.account = ? AND j.program = ? AND j.project_id = ?",
            (proposal_id, *scope)).fetchone()
        if (row is None or row["state"] != "ready" or self._latest(connection, scope[2])["id"] != row["id"]
                or not self._source(connection, row)):
            raise LearningError("proposal_invalid")
        try:
            result = json.loads(row["proposal_result"])
            self._validate_stored(row, result)
            self._evidence_current(connection, row)
        except (LearningError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
            raise LearningError("proposal_invalid") from None
        style = self.catalog.version(scope, row["style_id"], row["base_version"], connection=connection)
        if (style is None or not style["approved"] or not style["name"] or not result["candidates"]):
            raise LearningError("proposal_invalid")
        if current_version != style["current_version"] or row["base_version"] != current_version:
            raise LearningError("style_conflict")
        return result

    def preferences(self, scope):
        from ..learning import LearningError
        with self.db.transaction() as connection:
            if self.edits._live(connection, *scope) is None:
                raise LearningError("not_found")
            rows = connection.execute(
                "SELECT t.id, t.scope, t.setting, t.value, t.applied, s.name AS style_name "
                "FROM taste_preferences t LEFT JOIN named_styles s ON t.scope = 'style' "
                "AND t.account = s.account AND t.program = s.program AND t.context = s.style_id "
                "WHERE t.account = ? AND t.program = ? AND (t.scope != 'project' OR t.context = ?) "
                "ORDER BY t.scope, t.setting, t.context", scope)
            return {"preferences": [{**dict(row), "value": json.loads(row["value"])} for row in rows]}

    def save_preferences(self, scope, proposal_id, base_version, preference_scope, settings):
        from ..learning import LearningError
        with self.db.transaction() as connection:
            result = self.require_proposal(connection, scope, proposal_id, current_version=base_version)
            candidates = {item["setting"]: item["value"] for item in result["candidates"]}
            if any(field not in candidates for field in settings):
                raise LearningError("proposal_invalid")
            context = {"account": "", "style": result["binding"]["style_id"], "project": scope[2]}[preference_scope]
            connection.executemany(
                "INSERT INTO taste_preferences (id, account, program, scope, context, project_id, "
                "setting, value, proposal_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (account, program, scope, context, setting) DO UPDATE SET "
                "id = CASE WHEN taste_preferences.value = excluded.value THEN taste_preferences.id ELSE excluded.id END, "
                "value = excluded.value, proposal_id = excluded.proposal_id, "
                "applied = CASE WHEN taste_preferences.value = excluded.value THEN taste_preferences.applied ELSE 0 END",
                [(secrets.token_hex(16), *scope[:2], preference_scope, context,
                  scope[2] if preference_scope == "project" else None,
                  field, json.dumps(candidates[field], allow_nan=False), proposal_id) for field in settings])
        return self.preferences(scope)

    def forget_preference(self, scope, preference_id):
        from ..learning import LearningError
        with self.db.transaction() as connection:
            if self.edits._live(connection, *scope) is None:
                raise LearningError("not_found")
            cursor = connection.execute(
                "DELETE FROM taste_preferences WHERE id = ? AND account = ? AND program = ? "
                "AND (scope != 'project' OR context = ?)", (preference_id, *scope))
            if cursor.rowcount != 1:
                raise LearningError("not_found")
        return self.preferences(scope)

    def proposal_valid(self, scope, proposal_id, *, current_version, connection):
        from ..learning import LearningError
        try:
            self.require_proposal(connection, scope, proposal_id, current_version=current_version)
            return True
        except LearningError:
            return False


@dataclass(frozen=True)
class _Pin:
    style_id: str
    version: str
    instructions: str | None = None


def open_database(path):
    """Open and migrate in one call; readiness still reports the applied versions."""
    database = Database(path)
    database.migrate()
    return database
