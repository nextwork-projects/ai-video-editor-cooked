"""Claim, reopen and delete private saved projects and publish setup state."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from abc import abstractmethod
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from threading import RLock

from .access import Principal
from .entitlements import PROGRAM, Decision, Entitlements, InMemoryMasterHistory, UsageLedger

CREATED = "created"
REPLAYED = "replayed"
DENIED = "denied"
DELETED = "deleted"
STAGE_SETUP = "setup"
STAGE_CUT_REVIEW = "cut_review"
STAGE_STYLING = "styling"
STAGE_EDIT_REVIEW = "edit_review"

NO_IDENTITY_CONTEXT = "no_identity_context"
NO_COMMAND_CONTEXT = "no_command_context"
UNKNOWN_PROJECT = "unknown_project"
STALE_CONFIRMATION = "stale_confirmation"
CONFIRMATION_REQUIRED = "confirmation_required"
DELETE_UNAVAILABLE = "delete_unavailable"
STYLE_PIN_CONFLICT = "style_pin_conflict"
PROJECT_NOT_IN_SETUP = "project_not_in_setup"

# What a deletion confirmation explains, and the recovery sentences the failures name.
DELETE_CONFIRMATION_MESSAGE = (
    "You lose access to this project's footage and results through it. Your account render usage is "
    "unchanged, and styles saved separately from the project are unchanged."
)
DELETE_STALE_GUIDANCE = (
    "The project changed since the confirmation; preview the deletion again and confirm it."
)
DELETE_REPLAYED_GUIDANCE = "This project was deleted; use a new command to start new work."
DELETE_UNAVAILABLE_GUIDANCE = (
    "Deletion could not be confirmed. Return to Saved work to check the project, then retry the same "
    "confirmation; preview and confirm again if the project changed."
)


def _program(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("program must be a non-empty string")
    return value.strip()


def _utc_now():
    return datetime.now(timezone.utc)


class ProjectError(Exception):
    """A request that cannot proceed. The reason is stable across callers."""

    def __init__(self, reason, message):
        super().__init__(f"{reason}: {message}")
        self.reason = reason
        self.message = message


@dataclass(frozen=True)
class StylePin:
    """The explicit saved style version and video-specific instructions for one project."""

    style_id: str
    version: str
    instructions: str | None = None

    def __post_init__(self):
        for value in (self.style_id, self.version):
            if type(value) is not str or not value.strip():
                raise ValueError("style id and version must be non-empty strings")
        if self.instructions is not None and type(self.instructions) is not str:
            raise ValueError("video instructions must be text or None")


@dataclass(frozen=True)
class Project:
    id: str
    account: str
    program: str
    command: str
    created_at: datetime
    stage: str = STAGE_SETUP
    instructions: tuple[str, ...] = ()
    source: str | None = None
    results: tuple[str, ...] = ()
    style_pin: StylePin | None = None
    edit_revision: str | None = None

    def __post_init__(self):
        for name in ("id", "account", "command", "stage"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        object.__setattr__(self, "program", _program(self.program))
        for name in ("instructions", "results"):
            refs = getattr(self, name)
            if not isinstance(refs, (tuple, list)) or any(
                    not isinstance(ref, str) or not ref.strip() for ref in refs):
                raise ValueError(f"{name} must be a sequence of non-empty strings")
            object.__setattr__(self, name, tuple(refs))
        if self.source is not None and (not isinstance(self.source, str) or not self.source.strip()):
            raise ValueError("source must be a non-empty string or None")
        if self.style_pin is not None and type(self.style_pin) is not StylePin:
            raise ValueError("style_pin must be a StylePin or None")
        if self.edit_revision is not None and (not isinstance(self.edit_revision, str)
                                                or not self.edit_revision.strip()):
            raise ValueError("edit_revision must be a non-empty string or None")
        if not isinstance(self.created_at, datetime):
            raise ValueError("created_at must be a datetime")
        instant = self.created_at
        if instant.utcoffset() is None:
            instant = instant.replace(tzinfo=timezone.utc)
        object.__setattr__(self, "created_at", instant.astimezone(timezone.utc))


@dataclass(frozen=True)
class ClaimResult:
    outcome: str
    project: Project | None = None
    reason: str | None = None
    guidance: str | None = None


@dataclass(frozen=True)
class NewProject:
    """An authorized create request. The store mints the record only when it accepts the request."""

    account: str
    program: str
    command: str

    def __post_init__(self):
        object.__setattr__(self, "program", _program(self.program))


@dataclass(frozen=True)
class SavedWork:
    projects: tuple[Project, ...]
    project_allowance: Decision
    master_allowance: Decision

    @property
    def state(self):
        return "occupied" if self.projects else "empty"


def _contents_digest(project):
    """A digest of the project's displayed content, so a confirmation stale-detects later changes."""
    content = {
        "id": project.id,
        "account": project.account,
        "program": project.program,
        "command": project.command,
        "created_at": project.created_at.isoformat(),
        "stage": project.stage,
        "instructions": list(project.instructions),
        "source": project.source,
        "results": list(project.results),
        "style_pin": asdict(project.style_pin) if project.style_pin is not None else None,
        "edit_revision": project.edit_revision,
    }
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class DeleteConfirmation:
    """The owner-confirmed deletion preview: identity, bound contents, and the effects to explain.

    `account`, `program` and `project_id` are what the confirmation binds; the store requires them to
    match the authenticated owner, the admission program and the project when the deletion commits.
    `contents` digests the displayed project contents at preview time, so a changed project is stale.
    `project` is that immutable displayed snapshot; `token` identifies this particular confirmation
    for a stable committed retry without retaining working content in the tombstone.
    `message` explains the effects: losing access to the project's footage and results through the
    project, unchanged account render usage, and unchanged styles saved separately.
    """

    account: str
    program: str
    project_id: str
    contents: str
    message: str
    project: Project | None = None
    token: str = field(default_factory=lambda: secrets.token_hex(32))

    def __post_init__(self):
        object.__setattr__(self, "program", _program(self.program))
        for name in ("account", "project_id", "contents", "message", "token"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")


@dataclass(frozen=True)
class DeleteResult:
    """The answer to one confirmed deletion: what happened, and recovery guidance when it did not."""

    outcome: str
    reason: str | None = None
    guidance: str | None = None


@dataclass(frozen=True)
class Tombstone:
    """The permanent identity fence left where a deleted project's record was.

    A tombstone keeps only identity, deletion time and confirmation/create replay metadata. It
    deliberately carries no saved working content, so the dead record cannot revive the footage or
    results that were there. `by_id` returns None for a tombstone: the live record is the authority
    for claim, open and attachment, so an upload intent or idempotency key that names the retired id
    cannot bind to a replacement, and a retried create for the retired command returns the `deleted`
    outcome instead of creating one.
    """

    id: str
    account: str
    program: str
    command: str
    deleted_at: datetime
    confirmation_token: str

    def __post_init__(self):
        for name in ("id", "account", "command", "confirmation_token"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        object.__setattr__(self, "program", _program(self.program))
        if not isinstance(self.deleted_at, datetime):
            raise ValueError("deleted_at must be a datetime")
        instant = self.deleted_at
        if instant.utcoffset() is None:
            instant = instant.replace(tzinfo=timezone.utc)
        object.__setattr__(self, "deleted_at", instant.astimezone(timezone.utc))


class ProjectStore(UsageLedger):
    """Project records are the source of held slots for the bound resolver.

    `create_if_allowed` and `saved` hold the store's lock while the bound resolver reads held slots
    through the same store, so that lock must be re-entrant. The in-memory adapter uses RLock; a
    durable adapter must let the same transaction re-enter its lock (or read on the same connection),
    otherwise the first claim deadlocks.
    """

    def require_resolver(self, resolver, program):
        if resolver.usage is not self:
            raise ValueError("project entitlements must use the project store for usage")
        if resolver.program is not None and resolver.program != program:
            raise ValueError("project entitlement scope must match the admission program")

    @abstractmethod
    def bind_environment(self, environment):
        """Keep all services sharing this project store in one environment."""

    @abstractmethod
    def create_if_allowed(self, project: NewProject, resolver: Entitlements, at: datetime) -> ClaimResult:
        """Serialize scoped replay lookup, capacity resolution and publication of one record."""

    @abstractmethod
    def saved(self, account, program, at, resolver):
        """Read scoped records and both allowance decisions in one coherent view."""

    @abstractmethod
    def by_id(self, account, program, project_id):
        """Return a live record in this scope by id, or None; a deleted project reads as None."""

    @abstractmethod
    def delete_confirmation(self, account, program, project_id):
        """Preview and bind the current owned snapshot without changing records or capacity."""

    @abstractmethod
    def delete_project(self, account, program, confirmation, clock):
        """Commit the owner-confirmed deletion of one live project in scope.

        The tombstone and the slot release happen together under the same lock that reads claim,
        open and attachment. Refusals return a typed result before any publication and preserve the
        record; a confirmed retry is stable. Evaluate the composition-bound clock only when a
        current live confirmation needs a deletion timestamp, after checking committed retries.
        """

    @abstractmethod
    def publication_fence(self, account, program, project_id):
        """Trusted writer context manager yielding a live project, or None after retirement.

        Hold the same lock as deletion for the entire publication and any consumption append.
        Writers must check the yielded record (and their expected inputs) before effects. This is
        a composition port for future workers, not a callable request or render implementation.
        """

    @abstractmethod
    def attach_source_if_empty(self, account, program, project_id, source):
        """Atomically attach a source in scope, returning the updated record or None on conflict.

        Repeating the same source is safe. Prepare the immutable record before publication. A
        deleted project also returns None: the live/tombstone decision is authoritative here.
        """

    @abstractmethod
    def pin_setup_style(self, account, program, project_id, pin: StylePin) -> Project:
        """Publish an already authorized catalog selection, under the live project fence."""


class InMemoryProjects(ProjectStore):
    def __init__(self, projects=(), *, master_history=None):
        self._lock = RLock()
        self._environment = None
        self._confirmation_key = secrets.token_bytes(32)
        self._master_history = InMemoryMasterHistory() if master_history is None else master_history
        self._records = {}
        commands = set()
        for project in projects:
            if not isinstance(project, Project):
                raise TypeError("expected a Project")
            key = (project.account, project.program, project.command)
            if key in commands or project.id in self._records:
                raise ValueError("duplicate project id or scoped command")
            commands.add(key)
            self._records[project.id] = project

    def bind_environment(self, environment):
        with self._lock:
            if self._environment is None:
                self._environment = environment
            elif self._environment != environment:
                raise ValueError("project store is already bound to a different environment")

    def _for_scope(self, account, program):
        return tuple(project for project in self._records.values()
                      if isinstance(project, Project)
                      and (project.account, project.program) == (account, program))

    def _tombstones_for_scope(self, account, program):
        return tuple(tombstone for tombstone in self._records.values()
                     if isinstance(tombstone, Tombstone)
                     and (tombstone.account, tombstone.program) == (account, program))

    def projects_held(self, account, program=PROGRAM):
        with self._lock:
            return len(self._for_scope(account, _program(program)))

    def masters_consumed(self, account):
        return self._master_history.masters_consumed(account)

    def append_master_consumption(self, account, at=None, reference=""):
        return self._master_history.append_master_consumption(account, at=at, reference=reference)

    def snapshot(self, account, program=PROGRAM):
        """The same audit view the fixture ledger prints: slots, masters and consumption history."""
        program = _program(program)
        consumptions = self._master_history.consumptions(account)
        return {"account": account,
                "projects_held": self.projects_held(account, program),
                "masters_consumed": len(consumptions),
                "consumptions": [event.to_dict() for event in consumptions]}

    def create_if_allowed(self, project: NewProject, resolver: Entitlements, at: datetime) -> ClaimResult:
        account, program, command = project.account, project.program, project.command
        self.require_resolver(resolver, program)
        with self._lock:
            for existing in self._for_scope(account, program):
                if existing.command == command:
                    return ClaimResult(REPLAYED, existing)
            # A retired command never creates a replacement: its tombstone answers the replay.
            for tombstone in self._tombstones_for_scope(account, program):
                if tombstone.command == command:
                    return ClaimResult(DELETED, guidance=DELETE_REPLAYED_GUIDANCE)

            decision = resolver.decide(account, "project.create", program=program, at=at)
            if not decision.allowed:
                return ClaimResult(DENIED, reason=decision.reason, guidance=decision.guidance)

            record = Project(secrets.token_hex(16), account, program, command, at)
            if record.id in self._records:
                raise ValueError("duplicate project id")
            result = ClaimResult(CREATED, record)
            # Publication is one write. The same record is read by open, replay and slot counting.
            self._records[record.id] = record
            return result

    def saved(self, account, program, at, resolver):
        program = _program(program)
        self.require_resolver(resolver, program)
        with self._lock:
            projects = self._for_scope(account, program)
            project_allowance, master_allowance = resolver.saved_allowances(account, program=program, at=at)
            return SavedWork(projects, project_allowance, master_allowance)

    def by_id(self, account, program, project_id):
        """A live record in this scope by id, or None; a deleted project reads as None."""
        if not isinstance(project_id, str):
            return None
        program = _program(program)
        with self._lock:
            project = self._records.get(project_id)
            if isinstance(project, Project) and (project.account, project.program) == (account, program):
                return project
            return None

    def _confirmation_signature(self, confirmation, nonce):
        payload = json.dumps((confirmation.account, confirmation.program, confirmation.project_id,
                              confirmation.contents, confirmation.message, nonce)).encode("utf-8")
        return hmac.new(self._confirmation_key, payload, hashlib.sha256).hexdigest()

    def _valid_confirmation(self, confirmation):
        nonce, separator, signature = confirmation.token.partition(".")
        return bool(separator) and hmac.compare_digest(
            self._confirmation_signature(confirmation, nonce).encode("ascii"), signature.encode("utf-8"))

    def delete_confirmation(self, account, program, project_id):
        program = _program(program)
        with self._lock:
            project = self.by_id(account, program, project_id)
            if project is None:
                raise ProjectError(UNKNOWN_PROJECT, "this project is not available; return to Saved work")
            preview = DeleteConfirmation(account, program, project.id, _contents_digest(project),
                                         DELETE_CONFIRMATION_MESSAGE, project)
            # Stateless binding: preview stores neither working content nor a pending approval.
            nonce = preview.token
            return replace(preview, token=nonce + "." + self._confirmation_signature(preview, nonce))

    def delete_project(self, account, program, confirmation, clock):
        if not isinstance(confirmation, DeleteConfirmation):
            raise ValueError("a DeleteConfirmation is required")
        program = _program(program)
        if confirmation.account != account or confirmation.program != program:
            raise ProjectError(UNKNOWN_PROJECT, "this project is not available; return to Saved work")
        with self._lock:
            record = self._records.get(confirmation.project_id)
            if isinstance(record, Tombstone):
                if ((record.account, record.program) == (account, program)
                        and record.confirmation_token == confirmation.token
                        and self._valid_confirmation(confirmation)):
                    # The same confirmed retry: the committed deletion is the stable outcome.
                    return DeleteResult(DELETED)
                raise ProjectError(UNKNOWN_PROJECT, "this project is not available; return to Saved work")
            if not isinstance(record, Project):
                raise ProjectError(UNKNOWN_PROJECT, "this project is not available; return to Saved work")
            if (record.account, record.program) != (confirmation.account, confirmation.program):
                raise ProjectError(UNKNOWN_PROJECT, "this project is not available; return to Saved work")
            if (not self._valid_confirmation(confirmation)
                    or _contents_digest(record) != confirmation.contents or confirmation.project != record
                    or confirmation.message != DELETE_CONFIRMATION_MESSAGE):
                return DeleteResult(STALE_CONFIRMATION, reason=STALE_CONFIRMATION,
                                     guidance=DELETE_STALE_GUIDANCE)
            # Prepare the outcome before the single publication: the tombstone is the record.
            tombstone = Tombstone(record.id, record.account, record.program,
                                  record.command, clock(), confirmation.token)
            result = DeleteResult(DELETED)
            self._records[record.id] = tombstone
            return result

    @contextmanager
    def publication_fence(self, account, program, project_id):
        with self._lock:
            yield self.by_id(account, program, project_id)

    def attach_source_if_empty(self, account, program, project_id, source):
        if not isinstance(source, str) or not source.strip():
            raise ValueError("source must be a non-empty string")
        with self._lock:
            project = self.by_id(account, program, project_id)
            if project is None or project.source not in (None, source):
                return None
            candidate = replace(project, source=source)
            self._records[project.id] = candidate
            return candidate

    def pin_setup_style(self, account, program, project_id, pin):
        if type(pin) is not StylePin:
            raise ValueError("a StylePin is required")
        with self.publication_fence(account, program, project_id) as project:
            if project is None:
                raise ProjectError(UNKNOWN_PROJECT, "This project is not available. Return to Saved work.")
            if project.stage != STAGE_SETUP:
                raise ProjectError(PROJECT_NOT_IN_SETUP, "Open the project to continue from its current stage.")
            if project.style_pin == pin:
                return project
            if project.style_pin is not None:
                raise ProjectError(STYLE_PIN_CONFLICT, "Open the project to review its saved style and instructions.")
            candidate = replace(project, style_pin=pin)
            self._records[candidate.id] = candidate
            return candidate


class Projects:
    """Application service for a trusted Principal resolved by the host's auth boundary.

    The clock is bound once at composition, so no request chooses the instant that selects policy,
    stamps `created_at` or bounds the Saved-work allowances. Tests pass a clock that returns a fixed
    instant; the host passes its own UTC clock, never a value taken from a request.
    """

    def __init__(self, store, admission, entitlements, *, clock=None):
        store.require_resolver(entitlements, admission.program)
        store.bind_environment(admission.environment)
        self._store = store
        self._admission = admission
        self._entitlements = entitlements
        self._clock = _utc_now if clock is None else clock

    def claim(self, principal, command):
        account = self._authenticated(principal)
        admission = self._admission.evaluate(principal)
        if not admission.allowed:
            return ClaimResult(DENIED, reason=admission.state, guidance=admission.guidance)
        if not isinstance(command, str) or not command.strip():
            raise ProjectError(NO_COMMAND_CONTEXT, "a create command identifier is required")
        project = NewProject(account, self._admission.program, command)
        return self._store.create_if_allowed(project, self._entitlements, self._clock())

    def saved(self, principal):
        account = self._authenticated(principal)
        return self._store.saved(account, self._admission.program, self._clock(), self._entitlements)

    def open(self, principal, project_id):
        account = self._authenticated(principal)
        project = self._store.by_id(account, self._admission.program, project_id)
        if project is None:
            raise ProjectError(UNKNOWN_PROJECT, "this project is not available")
        return project

    def _pin_style(self, principal, project_id, pin):
        """Trusted style service only: it must verify the exact scoped catalog entry first."""
        account = self._authenticated(principal)
        return self._store.pin_setup_style(account, self._admission.program, project_id, pin)

    def delete_confirmation(self, principal, project_id):
        """Preview one confirmed deletion: identify the project and explain its effects, without mutation."""
        try:
            account = self._authenticated(principal)
            program = self._admission.program
            return self._store.delete_confirmation(account, program, project_id)
        except ProjectError:
            raise
        except Exception:
            raise ProjectError(DELETE_UNAVAILABLE,
                               "Deletion preview is unavailable. Return to Saved work and retry the preview.") from None

    def delete_project(self, principal, confirmation):
        """Commit one confirmed deletion of an owned project."""
        try:
            account = self._authenticated(principal)
            program = self._admission.program
            if not isinstance(confirmation, DeleteConfirmation):
                return DeleteResult(DENIED, reason=CONFIRMATION_REQUIRED,
                                    guidance="Preview the project deletion and explicitly confirm it.")
            return self._store.delete_project(account, program, confirmation, self._clock)
        except ProjectError:
            raise
        except Exception:
            # A lost adapter reply may follow a commit. Do not claim failure released no slot;
            # the same confirmation retry resolves against the live record or its tombstone.
            return DeleteResult(DELETE_UNAVAILABLE, reason=DELETE_UNAVAILABLE,
                                guidance=DELETE_UNAVAILABLE_GUIDANCE)

    def _authenticated(self, principal):
        if isinstance(principal, Principal):
            account = self._admission.accounts.by_id(principal.account)
            if account is not None and account.address == principal.address:
                return account.id
        raise ProjectError(NO_IDENTITY_CONTEXT, "an authenticated account is required")
