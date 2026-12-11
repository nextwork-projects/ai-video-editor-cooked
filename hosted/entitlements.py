#!/usr/bin/env python3
"""Account entitlements: project capacity and master-render allowance, resolved once. Stdlib only.

    python3 entitlements.py decide <account> <action> [--program NAME] [--at ISO] [--projects N] [--masters N]
    python3 entitlements.py usage <account> [--projects N] [--masters N]
    python3 entitlements.py policy set <program|account> <subject> <version> <projects> <masters> [--effective ISO]
    python3 entitlements.py demo          self-check

`decide` prints one Decision as JSON: allowed, action, reason, limit, used, remaining, policy_version,
and guidance (the sentence a caller shows to move the creator forward). Four actions are known:
project.create and master.render are gated; preview.render and master.download are ungated: always
allowed with reason not_gated, with no policy read and no quota figures, so previews, revisions and
repeat downloads never consume the allowance.

Policy is effective-dated and versioned, scoped to the program or to one account. The most specific
already-effective account override wins, else the newest already-effective program record. Held
projects are counted per account and program. Master consumption is account-wide and append-only.
Releasing a project slot leaves master history intact. Nothing here deletes work or rewrites usage.

A gated request with no account, no effective policy, or an unknown action raises EntitlementError with
the reason code no_account_context, no_policy_context or unknown_action, and no Decision is returned.
An ungated action needs only the account identifier. A resolver built with `program=` is bound to that
program: any other program raises no_policy_context, and that is the second cause of the same reason
code. `saved_allowances` returns the project and master decisions from one policy read, so Saved work
shows one consistent version.

No HTTP server, database, ORM, auth, queue or UI lives here. PolicyStore and UsageLedger are ports;
this story ships in-memory adapters, and the deferred stack spike binds the durable ones. The CLI runs
against a freshly seeded in-memory store every time: --projects and --masters preload usage for the
probe, and nothing survives the process.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import Lock

PROGRAM = "early-access"
_DEFAULT_PROGRAM = object()
SCOPE_PROGRAM = "program"
SCOPE_ACCOUNT = "account"
SCOPES = (SCOPE_PROGRAM, SCOPE_ACCOUNT)

GATED = ("project.create", "master.render")
UNGATED = ("preview.render", "master.download")
ACTIONS = GATED + UNGATED

OK = "ok"
NOT_GATED = "not_gated"
PROJECT_CAPACITY_REACHED = "project_capacity_reached"
MASTER_ALLOWANCE_EXHAUSTED = "master_allowance_exhausted"

NO_ACCOUNT_CONTEXT = "no_account_context"
NO_POLICY_CONTEXT = "no_policy_context"
UNKNOWN_ACTION = "unknown_action"

GUIDANCE = {
    MASTER_ALLOWANCE_EXHAUSTED: "Previews, revisions and downloads stay available; another master needs a new allowance.",
}

# The project capacity copy is built per decision from the held count, so full, over-limit and
# zero-capacity accounts each get one sentence here instead of a fixed string.

# Denial copy for a zero-capacity policy: telling the creator to delete a project cannot restore capacity.
NO_PROJECT_ALLOWED = "The effective policy does not allow a saved project."

# The earliest instant a policy can be effective from. Not a limit: the seeded record carries its own
# numbers, and every other capacity or allowance arrives through a caller-supplied record.
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _utc(value):
    """A timezone-aware datetime in UTC; a naive one is read as UTC, never as local time."""
    if not isinstance(value, datetime):
        raise ValueError(f"expected a datetime, got {value!r}")
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _iso(value):
    return _utc(value).isoformat().replace("+00:00", "Z")


def _whole(text, label):
    """A whole number >= 0 from the command line (usage counts and policy limits both arrive this way)."""
    try:
        n = int(text)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a whole number, not {text!r}") from None
    if n < 0:
        raise ValueError(f"{label} must be 0 or more, not {n}")
    return n


class EntitlementError(Exception):
    """A request that cannot be resolved to a decision; `reason` is the stable, programmatic part."""

    def __init__(self, reason, message):
        super().__init__(f"{reason}: {message}")
        self.reason = reason
        self.message = message


@dataclass(frozen=True)
class PolicyRecord:
    """One version of project capacity and master allowance, in force for one subject from a date.

    scope is "program" (subject is the program name) or "account" (subject is the opaque account id).
    A record is immutable: changing the numbers means adding another version with a new effective_from.
    """
    version: str
    scope: str
    subject: str
    project_capacity: int
    master_allowance: int
    effective_from: datetime

    def __post_init__(self):
        if self.scope not in SCOPES:
            raise ValueError(f"scope must be one of {', '.join(SCOPES)}, not {self.scope!r}")
        for name in ("version", "subject"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
            # Account subjects are opaque identifiers. Program names and versions are normalized labels.
            normalized = value if name == "subject" and self.scope == SCOPE_ACCOUNT else value.strip()
            object.__setattr__(self, name, normalized)
        for name in ("project_capacity", "master_allowance"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a whole number 0 or more, not {value!r}")
        object.__setattr__(self, "effective_from", _utc(self.effective_from))

    def to_dict(self):
        return {"version": self.version, "scope": self.scope, "subject": self.subject,
                "project_capacity": self.project_capacity, "master_allowance": self.master_allowance,
                "effective_from": _iso(self.effective_from)}


@dataclass(frozen=True)
class MasterConsumption:
    """One successful master render. Events are appended, never edited or removed; `reference` is opaque."""
    account: str
    at: datetime
    reference: str = ""

    def __post_init__(self):
        if not isinstance(self.account, str) or not self.account.strip():
            raise ValueError("account must be a non-empty string")
        object.__setattr__(self, "at", _utc(self.at))
        if not isinstance(self.reference, str):
            raise ValueError("reference must be a string")

    def to_dict(self):
        return {"account": self.account, "at": _iso(self.at), "reference": self.reference}


@dataclass(frozen=True)
class Decision:
    """The one answer every caller uses: enforcement, worker authorization and quota copy render this.

    limit, used, remaining and policy_version are all None for an ungated action, which reads no policy
    and consumes nothing. `guidance` is the sentence a caller shows when the decision is denied; it
    never performs the action it names.
    """
    allowed: bool
    action: str
    reason: str
    limit: int | None
    used: int | None
    remaining: int | None
    policy_version: str | None
    guidance: str | None = None

    def to_dict(self):
        return {"allowed": self.allowed, "action": self.action, "reason": self.reason, "limit": self.limit,
                "used": self.used, "remaining": self.remaining, "policy_version": self.policy_version,
                "guidance": self.guidance}


class PolicyStore(ABC):
    """Port: effective-dated policy versions. The stack spike binds a durable adapter here."""

    @abstractmethod
    def add(self, record):
        """Store one policy version and return it."""

    @abstractmethod
    def records(self, scope, subject):
        """Every version for that scope and subject, in the order they were added."""


class UsageLedger(ABC):
    """Read held project usage and access account-wide master history.

    Held slots come from whatever actually holds a project: story 1.1's fixture ledger counts them,
    and the project store derives them from its records. `snapshot` is the audit view both provide.
    The probe helpers `claim_project` and `release_project` exist only on `InMemoryUsageLedger`, for
    the CLI and demos; a durable adapter and the project store never implement them.
    """

    @abstractmethod
    def projects_held(self, account, program=PROGRAM):
        """The number of project slots the account currently holds in the program."""

    @abstractmethod
    def masters_consumed(self, account):
        """The number of successful master renders recorded for the account."""

    @abstractmethod
    def append_master_consumption(self, account, at=None, reference=""):
        """Append one successful master consumption and return it."""

    @abstractmethod
    def snapshot(self, account, program=PROGRAM):
        """A JSON-serializable view of everything recorded for the account, for probes and audits."""


class InMemoryPolicyStore(PolicyStore):
    def __init__(self, records=()):
        self._records = []
        for record in records:
            self.add(record)

    def add(self, record):
        if not isinstance(record, PolicyRecord):
            raise TypeError(f"expected a PolicyRecord, got {type(record).__name__}")
        if any(r.scope == record.scope and r.subject == record.subject and r.version == record.version
               for r in self._records):
            raise ValueError(f"policy version {record.version!r} already exists for {record.scope} {record.subject!r}")
        self._records.append(record)
        return record

    def records(self, scope, subject):
        return [r for r in self._records if r.scope == scope and r.subject == subject]


class InMemoryMasterHistory:
    """Account-wide history shared by project usage and entitlement probes."""

    def __init__(self):
        self._lock = Lock()
        self._masters = {}

    def masters_consumed(self, account):
        with self._lock:
            return len(self._masters.get(_account(account), ()))

    def append_master_consumption(self, account, at=None, reference=""):
        """Append one successful master consumption and return it."""
        account = _account(account)
        event = MasterConsumption(account=account, at=at if at is not None else datetime.now(timezone.utc), reference=reference)
        with self._lock:
            self._masters.setdefault(account, []).append(event)
        return event

    def consumptions(self, account):
        with self._lock:
            return tuple(self._masters.get(_account(account), ()))


class InMemoryUsageLedger(UsageLedger):
    """Fixture counters for entitlement probes that have no saved project store."""

    def __init__(self):
        self._projects = {}
        self._master_history = InMemoryMasterHistory()

    def projects_held(self, account, program=PROGRAM):
        return self._projects.get((_account(account), _program(program)), 0)

    def claim_project(self, account, program=PROGRAM):
        key = (_account(account), _program(program))
        self._projects[key] = self._projects.get(key, 0) + 1
        return self._projects[key]

    def release_project(self, account, program=PROGRAM):
        key = (_account(account), _program(program))
        held = self._projects.get(key, 0)
        if held == 0:
            raise ValueError(f"account {account!r} holds no project to release")
        self._projects[key] = held - 1
        return self._projects[key]

    def masters_consumed(self, account):
        return self._master_history.masters_consumed(account)

    def append_master_consumption(self, account, at=None, reference=""):
        return self._master_history.append_master_consumption(account, at=at, reference=reference)

    def snapshot(self, account, program=PROGRAM):
        consumptions = self._master_history.consumptions(account)
        return {"account": account,
                "projects_held": self.projects_held(account, program),
                "masters_consumed": len(consumptions),
                "consumptions": [e.to_dict() for e in consumptions]}


def _account(value):
    """An opaque account identifier, supplied by the caller; story 1.2 creates the account and story
    1.3 proves the paid access that gates editing."""
    if not isinstance(value, str) or not value.strip():
        raise EntitlementError(NO_ACCOUNT_CONTEXT, "an account identifier is required")
    return value


def _program(value):
    if not isinstance(value, str) or not value.strip():
        raise EntitlementError(NO_POLICY_CONTEXT, "a non-empty program identifier is required")
    return value.strip()


def seed_early_access_defaults(store):
    """The one place the early-access numbers are written down: one project, one master, program-wide.

    This is a policy record, not a constant: every module reads the stored record, and a later story can
    add another version without touching this function or any caller.
    """
    record = PolicyRecord(version="early-access:v1", scope=SCOPE_PROGRAM, subject=PROGRAM,
                          project_capacity=1, master_allowance=1, effective_from=EPOCH)
    return store.add(record)


class Entitlements:
    """The single resolution entry point: policy plus usage in, one Decision out."""

    def __init__(self, policy_store, usage_ledger, *, program=None):
        self.policy_store = policy_store
        self._usage = usage_ledger
        self._program = _program(program) if program is not None else None

    @property
    def usage(self):
        return self._usage

    @property
    def program(self):
        """The bound program, or None for a resolver that accepts explicit program scopes."""
        return self._program

    def _resolve_program(self, program):
        if program is _DEFAULT_PROGRAM:
            return self.program or PROGRAM
        program = _program(program)
        if self.program is not None and program != self.program:
            raise EntitlementError(NO_POLICY_CONTEXT, f"entitlement resolver serves {self.program!r}")
        return program

    def policy(self, account, program=_DEFAULT_PROGRAM, at=None):
        """The record in force for the account at that instant, or EntitlementError no_policy_context."""
        account = _account(account)
        program = self._resolve_program(program)
        at = _utc(at) if at is not None else datetime.now(timezone.utc)
        override = _newest_effective(self.policy_store.records(SCOPE_ACCOUNT, account), at)
        if override is not None:
            return override
        record = _newest_effective(self.policy_store.records(SCOPE_PROGRAM, program), at)
        if record is None:
            raise EntitlementError(NO_POLICY_CONTEXT,
                                   f"no effective policy for account {account!r} in program {program!r} at {_iso(at)}")
        return record

    def decide(self, account, action, program=_DEFAULT_PROGRAM, at=None):
        """One decision for one action. Raises EntitlementError instead of guessing missing context."""
        if action not in ACTIONS:
            raise EntitlementError(UNKNOWN_ACTION, f"{action!r} is not one of {', '.join(ACTIONS)}")
        account = _account(account)
        if action in UNGATED:
            # Before the policy read: nothing an account has or has not bought can gate a preview or download.
            return Decision(True, action, NOT_GATED, None, None, None, None)
        record = self.policy(account, program=program, at=at)
        return self._decide_gated(account, program, action, record)

    def saved_allowances(self, account, program=_DEFAULT_PROGRAM, at=None):
        """Return the project and master decisions from one effective policy record."""
        record = self.policy(account, program=program, at=at)
        return (self._decide_gated(account, program, "project.create", record),
                self._decide_gated(account, program, "master.render", record))

    def _decide_gated(self, account, program, action, record):
        if action == "project.create":
            used = self.usage.projects_held(account, self._resolve_program(program))
            limit, reason = record.project_capacity, PROJECT_CAPACITY_REACHED
        else:
            used, limit, reason = self.usage.masters_consumed(account), record.master_allowance, MASTER_ALLOWANCE_EXHAUSTED
        remaining = max(0, limit - used)
        if remaining == 0:
            if action == "project.create" and limit == 0:
                guidance = NO_PROJECT_ALLOWED
            elif action == "project.create":
                needed = max(1, used - limit + 1)
                noun = "project" if needed == 1 else "projects"
                guidance = f"Delete {needed} existing {noun} to free enough capacity, then create again."
            else:
                guidance = GUIDANCE[reason]
            return Decision(False, action, reason, limit, used, 0, record.version, guidance)
        return Decision(True, action, OK, limit, used, remaining, record.version)


def _newest_effective(records, at):
    """The latest version already in force at that instant; ties go to the one added last."""
    effective = [(i, record) for i, record in enumerate(records) if record.effective_from <= at]
    return max(effective, key=lambda pair: (pair[1].effective_from, pair[0]))[1] if effective else None


def seeded():
    """A seeded in-memory store, ledger and resolver: the starting point for the CLI and the demo."""
    store = InMemoryPolicyStore()
    record = seed_early_access_defaults(store)
    return Entitlements(store, InMemoryUsageLedger()), store, record


# ---------------------------------------------------------------- command line
def _flags(argv, allowed):
    """Positional words and --flag value pairs; an option this verb does not take is rejected by name."""
    words, flags = [], {}
    items = iter(argv)
    for item in items:
        if not item.startswith("--"):
            words.append(item)
            continue
        key, sep, value = item[2:].partition("=")
        key = key.replace("-", "_")
        if key not in allowed:
            raise ValueError(f"unknown option {item.split('=', 1)[0]}")
        if not sep:
            value = next(items, None)
            if value is None or value.startswith("--"):
                raise ValueError(f"--{key} needs a value")
        flags[key] = value
    return words, flags


def _when(text, label="--at"):
    """A point in time from ISO 8601 text (a bare date means midnight UTC), or None when not given."""
    if text is None:
        return None
    text = str(text).strip()
    if text[-1:] in ("Z", "z"):   # fromisoformat only learns the Z suffix in 3.11
        text = text[:-1] + "+00:00"
    try:
        value = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be an ISO 8601 date or date-time, not {text!r}") from None
    return _utc(value)


def _preload(ledger, account, flags, program=PROGRAM):
    """Fill the CLI fixture ledger, so a probe can show a denial without a durable store.

    Only `InMemoryUsageLedger` carries the claim_project and release_project probe helpers; a project
    store derives held slots from its records and never implements them.
    """
    for _ in range(_whole(flags.get("projects", 0), "--projects")):
        ledger.claim_project(account, program)
    for n in range(_whole(flags.get("masters", 0), "--masters")):
        ledger.append_master_consumption(account, reference=f"cli-master-{n + 1}")


def _decide(argv):
    words, flags = _flags(argv, {"program", "at", "projects", "masters"})
    if len(words) != 2:
        print("usage: entitlements.py decide <account> <action> [--program NAME] [--at ISO] [--projects N] [--masters N]",
              file=sys.stderr)
        return 2
    account, action = words
    entitlements, _, _ = seeded()
    program = flags.get("program", PROGRAM)
    _preload(entitlements.usage, account, flags, program if action in GATED else PROGRAM)
    decision = entitlements.decide(account, action, program=program, at=_when(flags.get("at")))
    print(json.dumps(decision.to_dict(), indent=1))
    return 0


def _usage(argv):
    words, flags = _flags(argv, {"projects", "masters"})
    if len(words) != 1:
        print("usage: entitlements.py usage <account> [--projects N] [--masters N]", file=sys.stderr)
        return 2
    account = words[0]
    entitlements, _, _ = seeded()
    _preload(entitlements.usage, account, flags)
    print(json.dumps(entitlements.usage.snapshot(account), indent=1))
    return 0


def _policy_set(argv):
    words, flags = _flags(argv, {"effective"})
    if len(words) != 5:
        print("usage: entitlements.py policy set <program|account> <subject> <version> <projects> <masters> "
              "[--effective ISO]", file=sys.stderr)
        return 2
    scope, subject, version, projects, masters = words
    record = PolicyRecord(version=version, scope=scope, subject=subject,
                          project_capacity=_whole(projects, "projects"),
                          master_allowance=_whole(masters, "masters"),
                          effective_from=_when(flags.get("effective"), "--effective") or datetime.now(timezone.utc))
    _, store, _ = seeded()
    store.add(record)
    print(json.dumps(record.to_dict(), indent=1))
    print(f"note: {record.version!r} is in-memory only; it does not persist between runs, and decide "
          f"starts from the seeded early-access policy.", file=sys.stderr)
    return 0


# ---------------------------------------------------------------- self-check
def demo():
    """Every row of the I/O matrix, plus the invariants that keep policy and usage apart."""
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    tomorrow = now + timedelta(days=1)

    # Under capacity: no usage against the seeded policy, which reports its own version and remaining.
    ent, store, seeded_policy = seeded()
    assert seeded_policy.version == "early-access:v1" and seeded_policy.scope == SCOPE_PROGRAM, seeded_policy
    d = ent.decide("acct-a", "project.create", at=now)
    assert d.allowed and d.reason == OK and d.limit == seeded_policy.project_capacity, d
    assert d.used == 0 and d.remaining == seeded_policy.project_capacity and d.policy_version == seeded_policy.version, d
    assert d.guidance is None, d

    # At capacity: denied, remaining floors at 0, the guidance names deletion, and nothing is deleted.
    ent.usage.claim_project("acct-a")
    d = ent.decide("acct-a", "project.create", at=now)
    assert not d.allowed and d.reason == PROJECT_CAPACITY_REACHED and d.used == 1 and d.remaining == 0, d
    assert "delete" in d.guidance.lower(), d
    assert "1 existing project" in d.guidance, d
    assert ent.usage.projects_held("acct-a") == 1, "resolving a decision never touches the project"

    # Master unused: allowed with no consumption yet.
    d = ent.decide("acct-a", "master.render", at=now)
    assert d.allowed and d.reason == OK and d.remaining == seeded_policy.master_allowance, d

    # Master consumed: denied, while preview and download stay ungated and carry no quota.
    ent.usage.append_master_consumption("acct-a", at=now, reference="master-1")
    assert ent.usage.masters_consumed("acct-a") == 1
    d = ent.decide("acct-a", "master.render", at=now)
    assert not d.allowed and d.reason == MASTER_ALLOWANCE_EXHAUSTED and d.used == 1 and d.remaining == 0, d
    for action in UNGATED:
        u = ent.decide("acct-a", action, at=now)
        assert u.allowed and u.reason == NOT_GATED, u
        assert u.limit is None and u.used is None and u.remaining is None and u.policy_version is None, u

    # Policy raised above usage: allowed again, the new version is echoed, usage is byte-identical.
    used = json.dumps(ent.usage.snapshot("acct-a"), sort_keys=True)
    store.add(PolicyRecord("early-access:v2", SCOPE_PROGRAM, PROGRAM, 2, seeded_policy.master_allowance,
                           now - timedelta(days=1)))
    d = ent.decide("acct-a", "project.create", at=now)
    assert d.allowed and d.used == 1 and d.remaining == 1 and d.policy_version == "early-access:v2", d
    assert json.dumps(ent.usage.snapshot("acct-a"), sort_keys=True) == used, "a policy change never rewrites usage"
    assert [e["reference"] for e in ent.usage.snapshot("acct-a")["consumptions"]] == ["master-1"]

    # Policy cut below usage: denied, usage keeps its real count, and no project is evicted.
    ent2, store2, _ = seeded()
    store2.add(PolicyRecord("raised", SCOPE_ACCOUNT, "acct-b", 5, 1, now - timedelta(days=2)))
    assert ent2.decide("acct-b", "project.create", at=now).remaining == 5
    for _ in range(2):
        ent2.usage.claim_project("acct-b")
    held = json.dumps(ent2.usage.snapshot("acct-b"), sort_keys=True)
    store2.add(PolicyRecord("cut", SCOPE_ACCOUNT, "acct-b", 1, 1, now - timedelta(days=1)))
    d = ent2.decide("acct-b", "project.create", at=now)
    assert not d.allowed and d.reason == PROJECT_CAPACITY_REACHED and d.used == 2 and d.remaining == 0, d
    assert d.policy_version == "cut" and ent2.usage.projects_held("acct-b") == 2, "usage is not rewritten"
    assert "2 existing projects" in d.guidance, d
    assert json.dumps(ent2.usage.snapshot("acct-b"), sort_keys=True) == held

    # Future-dated policy: today uses the previous version, from its effective instant the new one, and
    # usage is byte-identical on either side of the change.
    ent3, store3, _ = seeded()
    ent3.usage.claim_project("acct-c")
    used = json.dumps(ent3.usage.snapshot("acct-c"), sort_keys=True)
    store3.add(PolicyRecord("early-access:v2", SCOPE_PROGRAM, PROGRAM, 2, 1, tomorrow))
    d = ent3.decide("acct-c", "project.create", at=now)
    assert d.policy_version == "early-access:v1" and not d.allowed, d
    d = ent3.decide("acct-c", "project.create", at=tomorrow)
    assert d.policy_version == "early-access:v2" and d.used == 1 and d.remaining == 1, d
    store3.add(PolicyRecord("backfilled", SCOPE_PROGRAM, PROGRAM, 9, 9, now + timedelta(hours=6)))
    d = ent3.decide("acct-c", "project.create", at=tomorrow)
    assert d.policy_version == "early-access:v2" and d.limit == 2, d
    assert json.dumps(ent3.usage.snapshot("acct-c"), sort_keys=True) == used

    # Account override: it wins for that account only, and alone it is enough context.
    ent4, store4, _ = seeded()
    store4.add(PolicyRecord("vip", SCOPE_ACCOUNT, "acct-d", 3, 2, now - timedelta(days=1)))
    assert ent4.decide("acct-d", "project.create", at=now).limit == 3
    assert ent4.decide("acct-d", "master.render", at=now).limit == 2
    d = ent4.decide("acct-e", "project.create", at=now)
    assert d.limit == seeded_policy.project_capacity and d.policy_version == seeded_policy.version, d
    only_override = Entitlements(InMemoryPolicyStore([PolicyRecord("vip", SCOPE_ACCOUNT, "acct-d", 3, 2, now)]),
                                 InMemoryUsageLedger())
    assert only_override.decide("acct-d", "project.create", at=now).allowed

    # Account identifiers are opaque: surrounding whitespace is not silently rewritten.
    opaque_id = " acct-space "
    opaque_store = InMemoryPolicyStore([PolicyRecord("opaque", SCOPE_ACCOUNT, opaque_id, 2, 1, now)])
    assert opaque_store.records(SCOPE_ACCOUNT, opaque_id)[0].subject == opaque_id
    opaque_usage = InMemoryUsageLedger()
    opaque_usage.claim_project(opaque_id)
    assert opaque_usage.projects_held(opaque_id) == 1 and opaque_usage.projects_held(opaque_id.strip()) == 0

    # Constructor records pass through the same validation as later additions.
    try:
        InMemoryPolicyStore([seeded_policy, seeded_policy])
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate constructor policy versions were accepted")
    try:
        InMemoryPolicyStore([object()])
    except TypeError:
        pass
    else:
        raise AssertionError("a non-policy constructor record was accepted")

    # Program scoping: a beta record is used only when beta is the program asked for.
    ent5, store5, _ = seeded()
    store5.add(PolicyRecord("beta:v1", SCOPE_PROGRAM, "beta", 4, 3, now - timedelta(days=1)))
    d = ent5.decide("acct-g", "project.create", program="beta", at=now)
    assert d.allowed and d.limit == 4 and d.policy_version == "beta:v1", d
    d = ent5.decide("acct-g", "project.create", at=now)
    assert d.limit == seeded_policy.project_capacity and d.policy_version == seeded_policy.version, d
    ent6, _, _ = seeded()
    try:
        ent6.decide("acct-h", "project.create", program="beta", at=now)
    except EntitlementError as e:
        assert e.reason == NO_POLICY_CONTEXT, e.reason
    else:
        raise AssertionError("a program with no effective record was resolved")

    # No account: missing or blank is rejected with its own code, for gated and ungated actions alike.
    for bad in (None, "", "   "):
        for action in ACTIONS:
            try:
                ent4.decide(bad, action, at=now)
            except EntitlementError as e:
                assert e.reason == NO_ACCOUNT_CONTEXT, e.reason
            else:
                raise AssertionError(f"no account context accepted for {action!r}")

    # No policy: a gated account and program with no effective record cannot be resolved; ungated is fine.
    empty = Entitlements(InMemoryPolicyStore(), InMemoryUsageLedger())
    try:
        empty.decide("acct-f", "project.create", at=now)
    except EntitlementError as e:
        assert e.reason == NO_POLICY_CONTEXT, e.reason
    else:
        raise AssertionError("no policy context accepted")
    assert empty.decide("acct-f", "preview.render", at=now).allowed, "an ungated action reads no policy"

    # Unknown action: the vocabulary is closed, so a typo cannot pass as an ungated action.
    try:
        ent4.decide("acct-d", "project.delete", at=now)
    except EntitlementError as e:
        assert e.reason == UNKNOWN_ACTION, e.reason
    else:
        raise AssertionError("unknown action accepted")

    # Zero capacity: both shapes are denied with copy that does not promise a delete will help.
    ent0, store0, _ = seeded()
    store0.add(PolicyRecord("none", SCOPE_ACCOUNT, "acct-z", 0, 1, now - timedelta(days=1)))
    for held in (0, 1):
        if held:
            ent0.usage.claim_project("acct-z")
        d = ent0.decide("acct-z", "project.create", at=now)
        assert not d.allowed and d.reason == PROJECT_CAPACITY_REACHED, d
        assert d.used == held and d.remaining == 0, d
        assert "delete" not in d.guidance.lower(), d
        assert d.guidance == NO_PROJECT_ALLOWED, d

    # Releasing the slot frees capacity and never resets master history, so deletion cannot refill it.
    ent.usage.release_project("acct-a")
    assert ent.usage.projects_held("acct-a") == 0 and ent.usage.masters_consumed("acct-a") == 1
    try:
        ent.usage.release_project("acct-a")
    except ValueError:
        pass
    else:
        raise AssertionError("a second release with no project held was accepted")
    assert ent.decide("acct-a", "project.create", at=now).allowed
    assert not ent.decide("acct-a", "master.render", at=now).allowed, "deletion never resets the allowance"
    ent.usage.append_master_consumption("acct-a", at=now, reference="master-2")
    assert [e["reference"] for e in ent.usage.snapshot("acct-a")["consumptions"]] == ["master-1", "master-2"]

    # Master allowance changes preserve usage, stay account-scoped, and never reset at a month boundary.
    ent7, store7, _ = seeded()
    ent7.usage.append_master_consumption("acct-i", at=now, reference="old-master")
    store7.add(PolicyRecord("acct-i:v2", SCOPE_ACCOUNT, "acct-i", 1, 2, tomorrow))
    d = ent7.decide("acct-i", "master.render", at=tomorrow)
    assert d.allowed and d.used == 1 and d.remaining == 1 and d.policy_version == "acct-i:v2", d
    ent7.usage.append_master_consumption("acct-i", at=tomorrow, reference="new-master")
    next_month = tomorrow + timedelta(days=31)
    d = ent7.decide("acct-i", "master.render", at=next_month)
    assert not d.allowed and d.used == 2 and d.remaining == 0, d
    assert ent7.decide("acct-j", "master.render", at=next_month).allowed, "usage is account-scoped"

    # A new version is added, never edited: the seeded record is unchanged and both remain readable.
    assert store.records(SCOPE_PROGRAM, PROGRAM)[0] is seeded_policy, "a policy change never edits a record"
    try:
        store.add(PolicyRecord("early-access:v2", SCOPE_PROGRAM, PROGRAM, 3, 1, now))
    except ValueError as e:
        assert "early-access:v2" in str(e), e
    else:
        raise AssertionError("a duplicate policy version was accepted")
    assert [r.version for r in store.records(SCOPE_PROGRAM, PROGRAM)] == ["early-access:v1", "early-access:v2"]

    def cli(argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main(argv)
        return status, out.getvalue(), err.getvalue()

    # The CLI contract: one call per verb, its status, the reason and version printed, and a bare date
    # read as midnight UTC rather than shifted by the machine's offset.
    assert _when("2026-11-20") == datetime(2026, 11, 20, tzinfo=timezone.utc), "a bare date is midnight UTC"
    assert _when("2026-11-20T00:00:00Z") == _when("2026-11-20"), "a trailing Z parses as UTC"
    status, out, _ = cli(["decide", "acct-cli", "project.create", "--at", "2026-11-20"])
    payload = json.loads(out)
    assert status == 0 and payload == {
        "allowed": True, "action": "project.create", "reason": OK, "limit": 1, "used": 0,
        "remaining": 1, "policy_version": seeded_policy.version, "guidance": None,
    }, (status, payload)
    status, out, _ = cli(["decide", "acct-cli", "project.create", "--projects", "1", "--at", "2026-11-20"])
    payload = json.loads(out)
    assert status == 0 and payload == {
        "allowed": False, "action": "project.create", "reason": PROJECT_CAPACITY_REACHED, "limit": 1,
        "used": 1, "remaining": 0, "policy_version": seeded_policy.version,
        "guidance": "Delete 1 existing project to free enough capacity, then create again.",
    }, (status, payload)
    status, out, _ = cli(["decide", "acct-cli", "preview.render"])
    payload = json.loads(out)
    assert status == 0 and payload == {
        "allowed": True, "action": "preview.render", "reason": NOT_GATED, "limit": None,
        "used": None, "remaining": None, "policy_version": None, "guidance": None,
    }, (status, payload)
    status, out, _ = cli(["decide", "acct-cli", "preview.render", "--program", "", "--projects", "1"])
    assert status == 0 and json.loads(out) == payload, (status, out)
    status, out, _ = cli(["usage", "acct-cli", "--projects", "1", "--masters", "1"])
    snapshot = json.loads(out)
    assert status == 0 and snapshot["projects_held"] == 1 and snapshot["masters_consumed"] == 1, (status, snapshot)
    status, out, err = cli(["policy", "set", "account", "acct-cli", "cli:v1", "2", "2", "--effective", "2026-11-20"])
    record = json.loads(out)
    assert status == 0 and record["version"] == "cli:v1", (status, record)
    assert record["effective_from"] == "2026-11-20T00:00:00Z", record
    assert "in-memory only" in err and "does not persist between runs" in err, err
    status, out, err = cli(["decide", "acct-cli", "project.create", "--program", "beta"])
    assert status == 2 and out == "" and NO_POLICY_CONTEXT in err, (status, out, err)
    status, out, err = cli(["decide", "acct-cli", "project.create", "--program", ""])
    assert status == 2 and out == "" and NO_POLICY_CONTEXT in err, (status, out, err)
    status, out, err = cli(["decide", "acct-cli", "project.create", "--at", "--projects", "1"])
    assert status == 2 and out == "" and "--at needs a value" in err, (status, out, err)
    status, out, err = cli(["demo", "--typo"])
    assert status == 2 and "entitlements.py" in out, (status, out, err)
    status, _, err = cli(["decide", "acct-cli", "project.create", "--project", "1"])
    assert status == 2 and "--project" in err, (status, err)

    print("entitlements demo ok")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args == ["demo"]:
            return demo()
        if args[:1] == ["decide"]:
            return _decide(args[1:])
        if args[:1] == ["usage"]:
            return _usage(args[1:])
        if args[:2] == ["policy", "set"]:
            return _policy_set(args[2:])
    except EntitlementError as e:
        print(f"error: {e.reason}: {e.message}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
