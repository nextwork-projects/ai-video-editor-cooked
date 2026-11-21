"""Claim and reopen private saved projects through the callable application service."""
from __future__ import annotations

import secrets
from abc import abstractmethod
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from threading import RLock

from .access import Principal
from .entitlements import PROGRAM, Decision, Entitlements, InMemoryMasterHistory, UsageLedger

CREATED = "created"
REPLAYED = "replayed"
DENIED = "denied"
STAGE_SETUP = "setup"

NO_IDENTITY_CONTEXT = "no_identity_context"
NO_COMMAND_CONTEXT = "no_command_context"
UNKNOWN_PROJECT = "unknown_project"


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
    def create_if_allowed(self, project: NewProject, resolver: Entitlements, at: datetime) -> ClaimResult:
        """Serialize scoped replay lookup, capacity resolution and publication of one record."""

    @abstractmethod
    def saved(self, account, program, at, resolver):
        """Read scoped records and both allowance decisions in one coherent view."""

    @abstractmethod
    def by_id(self, account, program, project_id):
        """Return a record in this scope by id, or None."""

    @abstractmethod
    def attach_source_if_empty(self, account, program, project_id, source):
        """Atomically attach a source in scope, returning the updated record or None on conflict.

        Repeating the same source is safe. Prepare the immutable record before publication.
        """


class InMemoryProjects(ProjectStore):
    def __init__(self, projects=(), *, master_history=None):
        self._lock = RLock()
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

    def _for_scope(self, account, program):
        return tuple(project for project in self._records.values()
                      if (project.account, project.program) == (account, program))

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
        if not isinstance(project_id, str):
            return None
        program = _program(program)
        with self._lock:
            project = self._records.get(project_id)
            if project is not None and (project.account, project.program) == (account, program):
                return project
            return None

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


class Projects:
    """Application service for a trusted Principal resolved by the host's auth boundary.

    The clock is bound once at composition, so no request chooses the instant that selects policy,
    stamps `created_at` or bounds the Saved-work allowances. Tests pass a clock that returns a fixed
    instant; the host passes its own UTC clock, never a value taken from a request.
    """

    def __init__(self, store, admission, entitlements, *, clock=None):
        store.require_resolver(entitlements, admission.program)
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

    def _authenticated(self, principal):
        if isinstance(principal, Principal):
            account = self._admission.accounts.by_id(principal.account)
            if account is not None and account.address == principal.address:
                return account.id
        raise ProjectError(NO_IDENTITY_CONTEXT, "an authenticated account is required")
