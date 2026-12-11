#!/usr/bin/env python3
"""Paid early-access admission: one grant per account per environment, one answer per principal.

    python3 admission.py accept <event-id> <account> [--source payment] [--environment production] [--at ISO]
    python3 admission.py demo          self-check

`accept` is the one boundary a grant arrives through. It takes a `GrantEvent` from a payment provider
or a controlled test grant, deduplicates it on the provider's own event id, and keeps exactly one grant
per environment, account and program. The fences run in this order: the event must be well formed, it
must belong to the core's own environment, a test grant is refused in production by name, the account it
names must exist in the account directory, and that account's address must still be on the read-only
waitlist. Only then is the event id claimed with a single store call that reports whether it won. A lost
claim is the `duplicate` outcome and re-applies nothing; an event older than the grant already recorded
is `stale` and cannot regress its source or instant. Every accepted or rejected event is recorded with
its outcome, and a redelivery is answered from that record. Unknown accounts and accounts whose address
left the waitlist are outcomes (`rejected`), not exceptions, because each is a state the experience
shows.

`evaluate` is the one answer every caller uses: may this authenticated principal start hosted editing in
this environment, and if not, which pending state applies. Three predicates meet here and none is
re-implemented: the `Principal` story 1.2 authenticated, a waitlist re-check of its address, and a grant
this module owns. Eligibility is checked first, so a blocked creator is never sent to fix a payment while
eligibility is what actually failed.

A grant is a record, not a balance. The commercial terms are undecided, so this module defines, defaults,
stores and displays no price, discount, concession, trial, invitation, renewal, refund, cancellation,
expiry or billing-period value; the pending state says the terms are still being settled. Nothing here
is an HTTP server, a webhook endpoint, a payment-provider client, a database, an ORM or a UI: Grants and
EventLog are ports, this story ships in-memory adapters, and the deferred stack spike binds the durable
ones. Nothing here creates an account, adds a waitlist address, mints a session, or consumes project
capacity or master allowance.

The CLI runs against a fresh core every time: an empty waitlist, an empty account directory and an empty
grant store. It takes only --source, --environment and --at, so no flag can preload an account or a
waitlist entry and a delivery probe can never declare its own access. --at makes the clock explicit.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

try:   # `python3 hosted/admission.py` puts hosted/, not the repository root, on sys.path
    from hosted.access import ELIGIBILITY_DENIED, InMemoryAccounts, InMemoryWaitlist, Principal
    from hosted.entitlements import PROGRAM
except ModuleNotFoundError as exc:   # a real failure inside a neighbour must not be retried
    if exc.name != "hosted":
        raise
    from access import ELIGIBILITY_DENIED, InMemoryAccounts, InMemoryWaitlist, Principal
    from entitlements import PROGRAM

PRODUCTION = "production"
STAGING = "staging"
DEVELOPMENT = "development"
ENVIRONMENTS = (PRODUCTION, STAGING, DEVELOPMENT)

PAYMENT = "payment"
TEST_GRANT = "test_grant"
SOURCES = (PAYMENT, TEST_GRANT)

ACTIVE = "active"
PAID_ACCESS_PENDING = "paid_access_pending"
STATES = (ACTIVE, PAID_ACCESS_PENDING, ELIGIBILITY_DENIED)

GRANTED = "granted"
DUPLICATE = "duplicate"
STALE = "stale"
REJECTED = "rejected"
OUTCOMES = (GRANTED, DUPLICATE, STALE, REJECTED)

UNKNOWN_ACCOUNT = "unknown_account"
ACCOUNT_NOT_ELIGIBLE = "account_not_eligible"

NO_EVENT_CONTEXT = "no_event_context"
UNKNOWN_SOURCE = "unknown_source"
UNKNOWN_ENVIRONMENT = "unknown_environment"
ENVIRONMENT_MISMATCH = "environment_mismatch"
TEST_GRANT_REFUSED = "test_grant_refused"
NO_IDENTITY_CONTEXT = "no_identity_context"

EVENT_REQUIRED = "a well-formed grant event is required"
IDENTITY_REQUIRED = "an authenticated account is required"

# The one sentence the experience shows when hosted editing is blocked. No commercial term is named in
# either, because none is decided: the pending state says the terms are still being settled.
GUIDANCE = {
    PAID_ACCESS_PENDING: "Early access is not recorded for this account yet, so hosted editing cannot "
                         "start; the terms are still being settled.",
    ELIGIBILITY_DENIED: "This account's address is not on the waitlist, so hosted editing cannot start.",
}


def _utc(value):
    """A timezone-aware datetime in UTC; a naive one is read as UTC, never as local time."""
    if not isinstance(value, datetime):
        raise ValueError(f"expected a datetime, got {value!r}")
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _iso(value):
    return _utc(value).isoformat().replace("+00:00", "Z")


def _moment(value):
    """The instant a call acts at: the caller's, normalised, or now when the caller gave none."""
    return datetime.now(timezone.utc) if value is None else _utc(value)


class AdmissionError(Exception):
    """A delivery or a question that cannot proceed; `reason` is the stable, programmatic part."""

    def __init__(self, reason, message):
        super().__init__(f"{reason}: {message}")
        self.reason = reason
        self.message = message


@dataclass(frozen=True)
class GrantEvent:
    """One delivery from a payment provider or a controlled test grant, as it was handed to the core.

    Nothing here trusts the event: `Admission.accept` validates it, refuses an event for another
    environment, and resolves the account through the account directory. That boundary normalises the
    instant to UTC and records a copy; the provider's original offset is not retained.
    """
    event_id: str
    source: str
    environment: str
    account: str
    occurred_at: datetime

    def to_dict(self):
        return {"event_id": self.event_id, "source": self.source, "environment": self.environment,
                "account": self.account, "occurred_at": _iso(self.occurred_at)}


@dataclass(frozen=True)
class Grant:
    """One account's paid early-access grant in one environment and program.

    A record, not a balance: it names the source that produced it and the instant it was granted. It
    carries no amount, currency, period or expiry, because those terms are undecided.
    """
    environment: str
    account: str
    program: str
    source: str
    granted_at: datetime
    event_id: str

    def __post_init__(self):
        if self.environment not in ENVIRONMENTS:
            raise ValueError(f"environment must be one of {', '.join(ENVIRONMENTS)}, not {self.environment!r}")
        if self.source not in SOURCES:
            raise ValueError(f"source must be one of {', '.join(SOURCES)}, not {self.source!r}")
        if self.environment == PRODUCTION and self.source == TEST_GRANT:
            # A record is enough to admit editing, so this fence cannot live only at the boundary.
            raise ValueError("a test_grant cannot be recorded in production")
        for name in ("account", "program", "event_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        object.__setattr__(self, "granted_at", _utc(self.granted_at))

    def to_dict(self):
        return {"environment": self.environment, "account": self.account, "program": self.program,
                "source": self.source, "granted_at": _iso(self.granted_at), "event_id": self.event_id}


@dataclass(frozen=True)
class EventRecord:
    """What the boundary did with one delivery: its event, its outcome, its reason, when it arrived."""
    event: GrantEvent
    outcome: str
    reason: str | None
    received_at: datetime

    def __post_init__(self):
        if not isinstance(self.event, GrantEvent):
            raise TypeError(f"expected a GrantEvent, got {type(self.event).__name__}")
        if self.outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {', '.join(OUTCOMES)}, not {self.outcome!r}")
        if self.outcome == REJECTED:
            if not isinstance(self.reason, str) or not self.reason.strip():
                raise ValueError("a rejection carries its reason")
        elif self.reason is not None:
            raise ValueError("only a rejection carries a reason")
        object.__setattr__(self, "received_at", _utc(self.received_at))

    def to_dict(self):
        return {"event": self.event.to_dict(), "outcome": self.outcome, "reason": self.reason,
                "received_at": _iso(self.received_at)}


@dataclass(frozen=True)
class EventResult:
    """The answer to one delivery, whether or not anything changed."""
    outcome: str
    event_id: str
    account: str
    environment: str
    reason: str | None = None

    def __post_init__(self):
        if self.outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {', '.join(OUTCOMES)}, not {self.outcome!r}")
        for name in ("event_id", "account"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.environment not in ENVIRONMENTS:
            raise ValueError(f"environment must be one of {', '.join(ENVIRONMENTS)}, not {self.environment!r}")
        if self.outcome == REJECTED:
            if not isinstance(self.reason, str) or not self.reason.strip():
                raise ValueError("a rejection carries its reason")
        elif self.reason is not None:
            raise ValueError("only a rejection carries a reason")

    def to_dict(self):
        return {"outcome": self.outcome, "event_id": self.event_id, "account": self.account,
                "environment": self.environment, "reason": self.reason}


@dataclass(frozen=True)
class AdmissionDecision:
    """The one answer every caller uses: may this account start hosted editing, and if not, why not.

    There is no amount, currency, plan, period or expiry field, because no commercial term is decided.
    `guidance` is the single sentence the experience shows when the answer is blocked, and an active
    decision names the grant's source and instant so the state can be shown accurately.
    """
    allowed: bool
    state: str
    environment: str
    account: str
    guidance: str | None = None
    source: str | None = None
    granted_at: datetime | None = None

    def __post_init__(self):
        if not isinstance(self.allowed, bool):
            raise ValueError("allowed must be a bool")
        if self.state not in STATES:
            raise ValueError(f"state must be one of {', '.join(STATES)}, not {self.state!r}")
        if self.environment not in ENVIRONMENTS:
            raise ValueError(f"environment must be one of {', '.join(ENVIRONMENTS)}, not {self.environment!r}")
        if not isinstance(self.account, str) or not self.account.strip():
            raise ValueError("account must be a non-empty string")
        if self.allowed:
            if self.state != ACTIVE:
                raise ValueError("an allowed decision is active")
            if self.guidance is not None:
                raise ValueError("an allowed decision carries no guidance")
            if self.source not in SOURCES or self.granted_at is None:
                raise ValueError("an active decision names the grant that admitted it")
            object.__setattr__(self, "granted_at", _utc(self.granted_at))
            return
        if self.state == ACTIVE:
            raise ValueError("a blocked decision is not active")
        if not isinstance(self.guidance, str) or not self.guidance.strip():
            raise ValueError("a blocked decision carries guidance")
        if self.source is not None or self.granted_at is not None:
            raise ValueError("a blocked decision names no grant")

    def to_dict(self):
        return {"allowed": self.allowed, "state": self.state, "environment": self.environment,
                "account": self.account, "guidance": self.guidance, "source": self.source,
                "granted_at": _iso(self.granted_at) if self.granted_at is not None else None}


class Grants(ABC):
    """Port: the one grant per environment, account and program. The stack spike binds a durable one."""

    @abstractmethod
    def for_account(self, environment, account, program):
        """The grant recorded for that account in that environment and program, or None."""

    @abstractmethod
    def put(self, grant):
        """Conditional upsert: store the grant only when it is not older than the one already recorded
        for the same environment, account and program, and return the grant now stored."""

    @abstractmethod
    def snapshot(self):
        """A JSON-serializable view of every grant recorded, for probes and audits."""


class EventLog(ABC):
    """Port: the record of every accepted or rejected delivery. A durable adapter must make `claim`
    unique on the event id, because a read-then-write dedupe applies one delivery twice."""

    @abstractmethod
    def claim(self, record):
        """Record one event and return True only for the call that recorded its event id first."""

    @abstractmethod
    def for_event(self, event_id):
        """The record for that event id, or None."""

    @abstractmethod
    def snapshot(self):
        """A JSON-serializable view of every record, in the order the events were received."""


class InMemoryGrants(Grants):
    def __init__(self, grants=()):
        self._grants = {}
        for grant in grants:
            self.put(grant)

    @staticmethod
    def _key(environment, account, program):
        return environment, account, program

    def for_account(self, environment, account, program):
        return self._grants.get(self._key(environment, account, program))

    def put(self, grant):
        if not isinstance(grant, Grant):
            raise TypeError(f"expected a Grant, got {type(grant).__name__}")
        key = self._key(grant.environment, grant.account, grant.program)
        recorded = self._grants.get(key)
        # One assignment: the in-memory stand-in for a durable conditional upsert on those three columns.
        # A late older write never regresses the grant, even when it skips the boundary.
        if recorded is not None and grant.granted_at < recorded.granted_at:
            return recorded
        self._grants[key] = grant
        return grant

    def snapshot(self):
        return [grant.to_dict() for grant in self._grants.values()]


class InMemoryEventLog(EventLog):
    def __init__(self, records=()):
        self._records = []
        self._by_id = {}
        for record in records:
            self.claim(record)

    def claim(self, record):
        if not isinstance(record, EventRecord):
            raise TypeError(f"expected an EventRecord, got {type(record).__name__}")
        event_id = record.event.event_id
        if event_id in self._by_id:
            return False
        # One dict insert: the in-memory stand-in for a unique index on the event id plus one transaction.
        self._by_id[event_id] = record
        self._records.append(record)
        return True

    def for_event(self, event_id):
        return self._by_id.get(event_id)

    def snapshot(self):
        return [record.to_dict() for record in self._records]


def _event(value):
    """The delivery the boundary accepts, with its instant normalised, or the reason it cannot be."""
    if not isinstance(value, GrantEvent):
        raise AdmissionError(NO_EVENT_CONTEXT, EVENT_REQUIRED)
    for name in ("event_id", "account"):
        field = getattr(value, name)
        if not isinstance(field, str) or not field.strip():
            raise AdmissionError(NO_EVENT_CONTEXT, EVENT_REQUIRED)
    if value.source not in SOURCES:
        raise AdmissionError(UNKNOWN_SOURCE, f"source must be one of {', '.join(SOURCES)}, not {value.source!r}")
    if value.environment not in ENVIRONMENTS:
        raise AdmissionError(UNKNOWN_ENVIRONMENT,
                             f"environment must be one of {', '.join(ENVIRONMENTS)}, not {value.environment!r}")
    if not isinstance(value.occurred_at, datetime):
        raise AdmissionError(NO_EVENT_CONTEXT, EVENT_REQUIRED)
    return GrantEvent(event_id=value.event_id, source=value.source, environment=value.environment,
                      account=value.account, occurred_at=_utc(value.occurred_at))


class Admission:
    """The single entry point: a grant event in and one record out; a principal in and one answer out."""

    def __init__(self, environment, waitlist, accounts, grants, events, program=PROGRAM):
        if environment not in ENVIRONMENTS:
            raise AdmissionError(UNKNOWN_ENVIRONMENT,
                                 f"environment must be one of {', '.join(ENVIRONMENTS)}, not {environment!r}")
        if not isinstance(program, str) or not program.strip():
            raise ValueError("program must be a non-empty string")
        self.environment = environment
        self.waitlist = waitlist
        self.accounts = accounts
        self.grants = grants
        self.events = events
        self._program = program.strip()

    @property
    def program(self):
        """The program selected when this admission core was composed."""
        return self._program

    def accept(self, event, at=None):
        """Take one delivery and record what happened to it. The only way a grant enters this core.

        The fences run before the claim, so a malformed event, an event for another environment and a
        test grant in production are refused without a record. A well-formed delivery that passes those
        fences is always recorded: a rejection is a `rejected` outcome with its reason, not an exception.
        An event dated after its own delivery instant is refused because it would pin the grant into the
        future.
        """
        event = _event(event)
        at = _moment(at)
        if event.environment != self.environment:
            raise AdmissionError(ENVIRONMENT_MISMATCH,
                                 f"this core serves {self.environment}, not {event.environment}")
        if event.source == TEST_GRANT and self.environment == PRODUCTION:
            raise AdmissionError(TEST_GRANT_REFUSED, "a test grant is not recorded in production")
        if event.occurred_at > at:
            # A future instant would pin the grant until it arrives, making every later payment stale.
            raise AdmissionError(NO_EVENT_CONTEXT,
                                 "a grant event must not be dated after its delivery instant")
        account = self.accounts.by_id(event.account)
        if account is None:
            return self._record(event, REJECTED, UNKNOWN_ACCOUNT, at)
        if not self.waitlist.contains(account.address):
            return self._record(event, REJECTED, ACCOUNT_NOT_ELIGIBLE, at)
        recorded = self.grants.for_account(self.environment, account.id, self.program)
        if recorded is not None and event.occurred_at < recorded.granted_at:
            # Monotonic while no revocation term exists: a late older event cannot regress the grant.
            return self._record(event, STALE, None, at)
        grant = Grant(environment=self.environment, account=account.id, program=self.program,
                      source=event.source, granted_at=event.occurred_at, event_id=event.event_id)
        return self._record(event, GRANTED, None, at, grant)

    def evaluate(self, principal):
        """May this authenticated account start hosted editing here, and if not, which pending state.

        Nothing is written. Eligibility is checked before the grant, so a blocked creator is never sent
        to fix a payment while their eligibility is the predicate that failed.
        """
        account = self._authenticated(principal)
        if not self.waitlist.contains(account.address):
            return AdmissionDecision(False, ELIGIBILITY_DENIED, self.environment, account.id,
                                     GUIDANCE[ELIGIBILITY_DENIED])
        grant = self.grants.for_account(self.environment, account.id, self.program)
        if grant is None:
            return AdmissionDecision(False, PAID_ACCESS_PENDING, self.environment, account.id,
                                     GUIDANCE[PAID_ACCESS_PENDING])
        return AdmissionDecision(True, ACTIVE, self.environment, account.id, None, grant.source,
                                 grant.granted_at)

    def _authenticated(self, principal):
        """The directory's account for that principal; the account and its address must both match.

        An address is evidence, never identity: a principal whose account the directory does not hold,
        or whose address is not that account's, was not authenticated by story 1.2 and is refused.
        """
        if not isinstance(principal, Principal):
            raise AdmissionError(NO_IDENTITY_CONTEXT, IDENTITY_REQUIRED)
        for name in ("account", "address"):
            field = getattr(principal, name)
            if not isinstance(field, str) or not field.strip():
                raise AdmissionError(NO_IDENTITY_CONTEXT, IDENTITY_REQUIRED)
        account = self.accounts.by_id(principal.account)
        if account is None or account.address != principal.address:
            raise AdmissionError(NO_IDENTITY_CONTEXT, IDENTITY_REQUIRED)
        return account

    def _record(self, event, outcome, reason, at, grant=None):
        """Claim the event id with the final outcome; the winner writes its grant, the loser changes
        nothing. A lost claim is the duplicate outcome, answered from the record already stored rather
        than from what the redelivery claims."""
        record = EventRecord(event=event, outcome=outcome, reason=reason, received_at=at)
        if not self.events.claim(record):
            stored = self.events.for_event(event.event_id)
            # A lost claim means the record exists; the fallback only covers an adapter that broke
            # the port's contract, and still applies nothing.
            if stored is None:
                return EventResult(DUPLICATE, event.event_id, event.account, event.environment)
            return EventResult(DUPLICATE, stored.event.event_id, stored.event.account,
                               stored.event.environment)
        if grant is not None:
            self.grants.put(grant)
        return EventResult(outcome, event.event_id, event.account, event.environment, reason)


def new_admission(environment, waitlist, accounts, grants=None, events=None, program=PROGRAM):
    """A core for one environment on in-memory ports, with a fresh grant store and event log if unset."""
    return Admission(environment, waitlist, accounts,
                     InMemoryGrants() if grants is None else grants,
                     InMemoryEventLog() if events is None else events, program=program)


# ---------------------------------------------------------------- command line
def _flags(argv, allowed):
    """Positional words and --flag value pairs; an option this verb does not take is rejected by name.

    A bare -- ends option parsing, so an event id or account that itself starts with -- is still a
    positional word.
    """
    words, flags = [], {}
    items = iter(argv)
    for item in items:
        if item == "--":
            words.extend(items)
            break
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
                raise ValueError(f"--{key.replace('_', '-')} needs a value")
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


def _accept(argv, core):
    words, flags = _flags(argv, {"source", "environment", "at"})
    if len(words) != 2:
        print("usage: admission.py accept <event-id> <account> [--source payment] [--environment "
              "production] [--at ISO]", file=sys.stderr)
        return 2
    environment = flags.get("environment", PRODUCTION)
    if environment not in ENVIRONMENTS:
        raise AdmissionError(UNKNOWN_ENVIRONMENT,
                             f"environment must be one of {', '.join(ENVIRONMENTS)}, not {environment!r}")
    at = _moment(_when(flags.get("at")))
    # One instant for both the event and its delivery, so a CLI-delivered event is never dated after
    # itself. A fresh core every run: no flag can preload an account or a waitlist entry, so this probe
    # can never declare the access it is asking about.
    composed = core if core is not None else new_admission(environment, InMemoryWaitlist(), InMemoryAccounts())
    result = composed.accept(GrantEvent(event_id=words[0], source=flags.get("source", PAYMENT),
                                        environment=environment, account=words[1],
                                        occurred_at=at), at=at)
    print(json.dumps(result.to_dict(), indent=1))
    return 0


# ---------------------------------------------------------------- self-check
def demo():
    """Every row of the I/O matrix, the CLI contract, and the cross-story invariants."""
    # Story 1.2 composes the accounts and authenticates the principals this story admits. Imported here,
    # not at module import, so this module stands alone with hosted/ on sys.path.
    try:
        from hosted.access import new_access
        from hosted.entitlements import seeded as seeded_entitlements
    except ModuleNotFoundError as exc:
        if exc.name != "hosted":
            raise
        from access import new_access
        from entitlements import seeded as seeded_entitlements

    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    ttl = timedelta(minutes=15)
    creator_address = "creator@example.com"
    other_address = "other@example.com"
    # The waitlist this admission core sees does not hold the lapsed address, so a grant issued while it
    # did hold still cannot admit editing after it lapses.
    lapsed_address = "lapsed@example.com"

    access = new_access([creator_address, other_address, lapsed_address])

    def sign_in(address):
        return access.verify(access.request(address, ttl, at=now).token, at=now)

    creator = sign_in(creator_address)
    other = sign_in(other_address)
    lapsed = sign_in(lapsed_address)
    waitlist = InMemoryWaitlist([creator_address, other_address])
    production = new_admission(PRODUCTION, waitlist, access.accounts)

    # Commercial terms are undecided, so neither the guidance nor the decision may imply one.
    forbidden = ("price", "amount", "currency", "usd", "eur", "cost", "plan", "tier", "trial",
                 "subscription", "renew", "refund", "discount", "concession", "invitation",
                 "expire", "expiry", "billing", "invoice", "receipt", "charge")
    for state, sentence in GUIDANCE.items():
        assert state in STATES and not any(term in sentence.lower() for term in forbidden), sentence

    # 1. Eligible, verified, no grant: blocked with the pending paid state, and nothing recorded.
    pending = production.evaluate(creator)
    assert not pending.allowed and pending.state == PAID_ACCESS_PENDING, pending
    assert pending.environment == PRODUCTION and pending.account == creator.account, pending
    assert pending.source is None and pending.granted_at is None, pending
    assert pending.guidance == GUIDANCE[PAID_ACCESS_PENDING], pending
    copy = pending.guidance.lower()
    assert not any(term in copy for term in forbidden), pending.guidance
    assert production.grants.snapshot() == [], "evaluating records no grant"
    assert production.events.snapshot() == [], "evaluating records no event"

    # 2. Verified payment: the account it names becomes active, one grant with its source and instant.
    paid_at = now + timedelta(minutes=5)
    payment = GrantEvent(event_id="evt_payment_1", source=PAYMENT, environment=PRODUCTION,
                         account=creator.account, occurred_at=paid_at)
    result = production.accept(payment, at=now + timedelta(minutes=6))
    assert result.outcome == GRANTED and result.reason is None, result
    assert (result.event_id, result.account, result.environment) == (
        "evt_payment_1", creator.account, PRODUCTION), result
    grants = production.grants.snapshot()
    assert len(grants) == 1 and grants[0]["source"] == PAYMENT, grants
    assert grants[0]["account"] == creator.account and grants[0]["program"] == PROGRAM, grants[0]
    assert grants[0]["granted_at"] == _iso(paid_at) and grants[0]["event_id"] == "evt_payment_1", grants[0]
    active = production.evaluate(creator)
    assert active.allowed and active.state == ACTIVE and active.guidance is None, active
    assert active.source == PAYMENT and active.granted_at == paid_at, active
    assert set(active.to_dict()) == {"allowed", "state", "environment", "account", "guidance", "source",
                                     "granted_at"}, active.to_dict()

    # A grant reaches the account the event names and no other.
    assert production.grants.for_account(PRODUCTION, other.account, PROGRAM) is None
    assert not production.evaluate(other).allowed

    # 3. Duplicate delivery: a redelivery is answered from the stored record and re-applies nothing.
    again = production.accept(payment, at=now + timedelta(minutes=7))
    assert again.outcome == DUPLICATE and again.reason is None, again
    assert production.grants.snapshot() == grants, "a duplicate changes no grant"
    assert production.evaluate(creator).granted_at == paid_at, "a duplicate moves no instant"
    assert [record["event"]["event_id"] for record in production.events.snapshot()] == ["evt_payment_1"]
    assert len(production.events.snapshot()) == 1, "a redelivery is not recorded twice"

    # The duplicate answer comes from the stored record, so a redelivery that claims another account
    # reports the account and environment that were actually applied.
    misattributed = GrantEvent(event_id="evt_payment_1", source=PAYMENT, environment=PRODUCTION,
                               account=other.account, occurred_at=paid_at)
    mirrored = production.accept(misattributed, at=now + timedelta(minutes=7))
    assert mirrored.outcome == DUPLICATE, mirrored
    assert (mirrored.account, mirrored.environment) == (creator.account, PRODUCTION), mirrored
    assert production.grants.for_account(PRODUCTION, other.account, PROGRAM) is None
    # Same event id, different instant: the id is the whole dedupe key, so it changes nothing either.
    forged = GrantEvent(event_id="evt_payment_1", source=PAYMENT, environment=PRODUCTION,
                        account=creator.account, occurred_at=paid_at + timedelta(minutes=1))
    assert production.accept(forged, at=now + timedelta(minutes=7)).outcome == DUPLICATE
    assert production.grants.for_account(PRODUCTION, creator.account, PROGRAM).granted_at == paid_at

    # A delivery dated after the instant it arrives would pin the grant into the future and make every
    # later payment stale, so it is refused before anything is applied.
    before_future = production.events.snapshot(), production.grants.snapshot()
    future = GrantEvent(event_id="evt_future", source=PAYMENT, environment=PRODUCTION,
                        account=creator.account, occurred_at=now + timedelta(minutes=30))
    try:
        production.accept(future, at=now + timedelta(minutes=20))
    except AdmissionError as e:
        assert e.reason == NO_EVENT_CONTEXT and "after" in e.message, e
    else:
        raise AssertionError("an event dated after its delivery instant was accepted")
    assert production.events.snapshot() == before_future[0], "a future-dated event records nothing"
    assert production.grants.snapshot() == before_future[1], "a future-dated event grants nothing"
    assert production.grants.for_account(PRODUCTION, creator.account, PROGRAM).granted_at == paid_at

    # 4. Out-of-order delivery: a test grant older than the payment is stale, and the grant keeps the
    #    newer source and instant. A tie goes to the later delivery.
    staging = new_admission(STAGING, waitlist, access.accounts)
    staging_paid_at = now + timedelta(minutes=10)
    assert staging.accept(GrantEvent(event_id="evt_stg_payment", source=PAYMENT, environment=STAGING,
                                     account=creator.account, occurred_at=staging_paid_at),
                          at=now + timedelta(minutes=20)).outcome == GRANTED
    early = GrantEvent(event_id="evt_stg_early", source=TEST_GRANT, environment=STAGING,
                       account=creator.account, occurred_at=now + timedelta(minutes=1))
    stale = staging.accept(early, at=now + timedelta(minutes=20))
    assert stale.outcome == STALE and stale.reason is None, stale
    assert len(staging.grants.snapshot()) == 1, "a stale event creates no second grant"
    staged = staging.grants.for_account(STAGING, creator.account, PROGRAM)
    assert staged.source == PAYMENT and staged.granted_at == staging_paid_at, staged
    stale_record = staging.events.for_event("evt_stg_early")
    assert stale_record.outcome == STALE and stale_record.reason is None, stale_record
    assert stale_record.received_at == now + timedelta(minutes=20), "the audit trail keeps the arrival instant"
    tie = GrantEvent(event_id="evt_stg_tie", source=TEST_GRANT, environment=STAGING,
                     account=creator.account, occurred_at=staging_paid_at)
    assert staging.accept(tie, at=now + timedelta(minutes=21)).outcome == GRANTED, \
        "a tie goes to the later delivery"
    tied = staging.grants.for_account(STAGING, creator.account, PROGRAM)
    assert tied.source == TEST_GRANT and tied.granted_at == staging_paid_at and tied.event_id == "evt_stg_tie"
    assert len(staging.grants.snapshot()) == 1, "one grant per environment, account and program"

    # 5. Test grant in staging: staging is active, production for that account stays pending.
    test_at = now + timedelta(minutes=2)
    assert staging.accept(GrantEvent(event_id="evt_stg_test", source=TEST_GRANT, environment=STAGING,
                                     account=other.account, occurred_at=test_at),
                          at=now + timedelta(minutes=21)).outcome == GRANTED
    assert staging.evaluate(other).state == ACTIVE, "a staging test grant admits staging"
    assert production.evaluate(other).state == PAID_ACCESS_PENDING, "a staging grant never admits production"
    assert production.grants.for_account(PRODUCTION, other.account, PROGRAM) is None
    assert production.grants.snapshot() == grants, "production holds only its own grant"
    assert all(record["event"]["environment"] == STAGING for record in staging.events.snapshot())

    # 6. Test grant in development: development is active, and no other environment changes.
    development = new_admission(DEVELOPMENT, waitlist, access.accounts)
    dev_at = now + timedelta(minutes=3)
    assert development.accept(GrantEvent(event_id="evt_dev_test", source=TEST_GRANT,
                                         environment=DEVELOPMENT, account=creator.account,
                                         occurred_at=dev_at),
                              at=now + timedelta(minutes=21)).outcome == GRANTED
    assert development.evaluate(creator).state == ACTIVE
    assert development.grants.for_account(DEVELOPMENT, creator.account, PROGRAM).source == TEST_GRANT
    assert production.grants.for_account(PRODUCTION, creator.account, PROGRAM).source == PAYMENT
    assert production.evaluate(creator).granted_at == paid_at, "a development grant changes no production state"

    # 7. Test grant in production: refused by name, not recorded, and no grant exists.
    prod_events = production.events.snapshot()
    try:
        production.accept(GrantEvent(event_id="evt_prod_test", source=TEST_GRANT,
                                     environment=PRODUCTION, account=other.account, occurred_at=now),
                          at=now)
    except AdmissionError as e:
        assert e.reason == TEST_GRANT_REFUSED, e.reason
        assert "production" in e.message, e.message
    else:
        raise AssertionError("a test grant was accepted in production")
    assert production.events.snapshot() == prod_events, "a refused test grant is not recorded"
    assert production.grants.for_account(PRODUCTION, other.account, PROGRAM) is None
    assert not production.evaluate(other).allowed

    # 8. Event for another environment: refused in both directions, and nothing is recorded.
    for core, environment, event_id in ((production, STAGING, "evt_wrong_env_a"),
                                        (staging, PRODUCTION, "evt_wrong_env_b")):
        before = core.events.snapshot()
        try:
            core.accept(GrantEvent(event_id=event_id, source=PAYMENT, environment=environment,
                                   account=creator.account, occurred_at=now), at=now)
        except AdmissionError as e:
            assert e.reason == ENVIRONMENT_MISMATCH, e.reason
        else:
            raise AssertionError(f"an event for {environment} was accepted by the {core.environment} core")
        assert core.events.snapshot() == before, "an environment mismatch records nothing"
        assert core.events.for_event(event_id) is None

    # 9. Unknown account: a recorded rejection with its own reason, and no grant. A redelivery of the
    #    rejection is a duplicate, not a second attempt.
    unknown = GrantEvent(event_id="evt_unknown", source=PAYMENT, environment=PRODUCTION,
                         account="acct-never-issued", occurred_at=now)
    rejected = production.accept(unknown, at=now + timedelta(minutes=8))
    assert rejected.outcome == REJECTED and rejected.reason == UNKNOWN_ACCOUNT, rejected
    assert production.grants.for_account(PRODUCTION, "acct-never-issued", PROGRAM) is None
    recorded = production.events.for_event("evt_unknown")
    assert recorded.outcome == REJECTED and recorded.reason == UNKNOWN_ACCOUNT, recorded
    assert recorded.received_at == now + timedelta(minutes=8), recorded
    assert production.accept(unknown, at=now + timedelta(minutes=9)).outcome == DUPLICATE

    # An address is not identity: a delivery naming the mailbox instead of the account is unknown.
    lookalike = GrantEvent(event_id="evt_email", source=PAYMENT, environment=PRODUCTION,
                           account=creator_address, occurred_at=now)
    assert production.accept(lookalike, at=now + timedelta(minutes=10)).reason == UNKNOWN_ACCOUNT, \
        "an address is not an account identifier"
    assert waitlist.contains(creator_address), "the waitlist is unchanged"

    # 10. Ineligible account: a known account whose address left the waitlist is a recorded rejection.
    lapsed_event = GrantEvent(event_id="evt_lapsed", source=PAYMENT, environment=PRODUCTION,
                              account=lapsed.account, occurred_at=now)
    ineligible = production.accept(lapsed_event, at=now + timedelta(minutes=11))
    assert ineligible.outcome == REJECTED and ineligible.reason == ACCOUNT_NOT_ELIGIBLE, ineligible
    assert production.grants.for_account(PRODUCTION, lapsed.account, PROGRAM) is None
    assert production.events.for_event("evt_lapsed").reason == ACCOUNT_NOT_ELIGIBLE

    # 11. Another account's grant: B is blocked while A stays active.
    assert production.evaluate(creator).allowed, "A keeps its own grant"
    assert production.evaluate(other).state == PAID_ACCESS_PENDING, "B cannot use A's grant"

    # 12. Eligibility lapses after a grant: blocked as eligibility_denied, and the grant is untouched.
    lapse_grants = InMemoryGrants()
    while_listed = new_admission(PRODUCTION, InMemoryWaitlist([lapsed_address]), access.accounts,
                                 grants=lapse_grants)
    assert while_listed.accept(GrantEvent(event_id="evt_lapse", source=PAYMENT, environment=PRODUCTION,
                                          account=lapsed.account, occurred_at=now),
                               at=now).outcome == GRANTED
    assert while_listed.evaluate(lapsed).allowed, "the grant admits while the address is listed"
    held = lapse_grants.snapshot()
    after_lapse = new_admission(PRODUCTION, InMemoryWaitlist(), access.accounts, grants=lapse_grants)
    denied = after_lapse.evaluate(lapsed)
    assert not denied.allowed and denied.state == ELIGIBILITY_DENIED, denied
    assert denied.guidance == GUIDANCE[ELIGIBILITY_DENIED] and denied.source is None, denied
    assert lapse_grants.snapshot() == held, "an eligibility lapse never touches the grant"

    # 13. Malformed event: no record, no grant, and its own stable reason.
    before_events = production.events.snapshot()
    before_grants = production.grants.snapshot()
    for bad, reason in ((GrantEvent("", PAYMENT, PRODUCTION, creator.account, now), NO_EVENT_CONTEXT),
                        (GrantEvent("   ", PAYMENT, PRODUCTION, creator.account, now), NO_EVENT_CONTEXT),
                        (GrantEvent("evt_bad", PAYMENT, PRODUCTION, "", now), NO_EVENT_CONTEXT),
                        (GrantEvent("evt_bad", PAYMENT, PRODUCTION, creator.account, "2026-11-20"),
                         NO_EVENT_CONTEXT),
                        (GrantEvent("evt_bad", "cheque", PRODUCTION, creator.account, now), UNKNOWN_SOURCE),
                        (GrantEvent("evt_bad", PAYMENT, "qa", creator.account, now),
                         UNKNOWN_ENVIRONMENT),
                        (None, NO_EVENT_CONTEXT), (object(), NO_EVENT_CONTEXT)):
        try:
            production.accept(bad, at=now)
        except AdmissionError as e:
            assert e.reason == reason, (bad, e.reason)
        else:
            raise AssertionError(f"a malformed event was accepted: {bad!r}")
        assert production.events.snapshot() == before_events, "a malformed event records nothing"
        assert production.grants.snapshot() == before_grants, "a malformed event grants nothing"

    # 14. No identity context: nothing evaluates, and no grant changes.
    unknown_principal = Principal(account="acct-never-issued", address=creator_address, session="s",
                                  verified_at=now)
    forged_principal = Principal(account=creator.account, address=other_address, session="s",
                                 verified_at=now)
    for subject in (None, "", "not-a-principal", 42, object(), unknown_principal, forged_principal):
        try:
            production.evaluate(subject)
        except AdmissionError as e:
            assert e.reason == NO_IDENTITY_CONTEXT, (subject, e.reason)
        else:
            raise AssertionError(f"an unauthenticated subject was evaluated: {subject!r}")
    assert production.grants.snapshot() == before_grants, "a refused evaluation changes no grant"

    # 15. Naive instant: read as UTC, never as local time.
    naive_core = new_admission(DEVELOPMENT, InMemoryWaitlist([creator_address]), access.accounts)
    naive_event = GrantEvent(event_id="evt_naive", source=TEST_GRANT, environment=DEVELOPMENT,
                             account=creator.account, occurred_at=datetime(2026, 11, 20, 12, 0))
    naive_core.accept(naive_event, at=datetime(2026, 11, 20, 13, 0))
    naive_grant = naive_core.grants.for_account(DEVELOPMENT, creator.account, PROGRAM)
    assert naive_grant.granted_at == datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc), naive_grant
    assert naive_grant.granted_at.utcoffset() == timedelta(0), "a naive instant is read as UTC"
    assert naive_grant.to_dict()["granted_at"] == "2026-11-20T12:00:00Z"
    naive_record = naive_core.events.for_event("evt_naive")
    assert naive_record.received_at == datetime(2026, 11, 20, 13, 0, tzinfo=timezone.utc), naive_record

    # A newer payment replaces the single grant rather than adding a second one.
    renewed = new_admission(PRODUCTION, waitlist, access.accounts)
    first_at = now + timedelta(minutes=1)
    second_at = now + timedelta(minutes=2)
    for event_id, instant in (("evt_new_1", first_at), ("evt_new_2", second_at)):
        assert renewed.accept(GrantEvent(event_id=event_id, source=PAYMENT, environment=PRODUCTION,
                                         account=creator.account, occurred_at=instant),
                              at=now + timedelta(minutes=5)).outcome == GRANTED
    only = renewed.grants.for_account(PRODUCTION, creator.account, PROGRAM)
    assert len(renewed.grants.snapshot()) == 1 and only.event_id == "evt_new_2", only
    assert renewed.evaluate(creator).granted_at == second_at, "the newer instant is the one recorded"

    # Program scoping: one grant per program, each core reads only its own program's grant even when
    # both share one store, and a blank program is a caller error.
    shared = InMemoryGrants()
    default_core = new_admission(PRODUCTION, waitlist, access.accounts, grants=shared)
    beta_core = new_admission(PRODUCTION, waitlist, access.accounts, grants=shared, program="beta")
    for core, event_id, instant in ((default_core, "evt_prog_default", now + timedelta(minutes=30)),
                                    (beta_core, "evt_prog_beta", now + timedelta(minutes=10))):
        assert core.accept(GrantEvent(event_id=event_id, source=PAYMENT, environment=PRODUCTION,
                                      account=creator.account, occurred_at=instant),
                           at=now + timedelta(minutes=30)).outcome == GRANTED
    scoped = shared.snapshot()
    assert len(scoped) == 2 and {grant["program"] for grant in scoped} == {PROGRAM, "beta"}, scoped
    assert shared.for_account(PRODUCTION, creator.account, PROGRAM).event_id == "evt_prog_default"
    assert shared.for_account(PRODUCTION, creator.account, "beta").event_id == "evt_prog_beta"
    assert default_core.evaluate(creator).allowed and beta_core.evaluate(creator).allowed
    # The stale check reads the core's own program too: this beta payment is newer than the beta grant
    # even though the default program's grant is newer still, so it is granted, not stale.
    beta_later = beta_core.accept(GrantEvent(event_id="evt_prog_beta_later", source=PAYMENT,
                                             environment=PRODUCTION, account=creator.account,
                                             occurred_at=now + timedelta(minutes=20)),
                                  at=now + timedelta(minutes=30))
    assert beta_later.outcome == GRANTED, beta_later
    later_beta = shared.for_account(PRODUCTION, creator.account, "beta")
    assert later_beta.event_id == "evt_prog_beta_later", later_beta
    assert shared.for_account(PRODUCTION, creator.account, PROGRAM).event_id == "evt_prog_default"
    # A core is active only in the program it was composed for: the other program's grant alone does
    # not admit it.
    beta_grant = Grant(environment=PRODUCTION, account=creator.account, program="beta", source=PAYMENT,
                       granted_at=now, event_id="evt_beta_only")
    assert new_admission(PRODUCTION, waitlist, access.accounts,
                         grants=InMemoryGrants([beta_grant])).evaluate(creator).state == PAID_ACCESS_PENDING
    default_grant = Grant(environment=PRODUCTION, account=creator.account, program=PROGRAM,
                          source=PAYMENT, granted_at=now, event_id="evt_default_only")
    assert new_admission(PRODUCTION, waitlist, access.accounts, grants=InMemoryGrants([default_grant]),
                         program="beta").evaluate(creator).state == PAID_ACCESS_PENDING
    for blank_program in ("", "   ", None):
        try:
            new_admission(PRODUCTION, waitlist, access.accounts, program=blank_program)
        except ValueError as e:
            assert "program" in str(e), e
        else:
            raise AssertionError(f"a blank program composed a core: {blank_program!r}")

    # A grant store keeps the newer grant even when a caller writes an older one directly, so the
    # monotonic guarantee does not depend on the boundary alone.
    store = InMemoryGrants()
    store_new = Grant(environment=PRODUCTION, account=creator.account, program=PROGRAM, source=PAYMENT,
                      granted_at=now + timedelta(minutes=10), event_id="evt_store_new")
    store_old = Grant(environment=PRODUCTION, account=creator.account, program=PROGRAM, source=PAYMENT,
                      granted_at=now + timedelta(minutes=5), event_id="evt_store_old")
    assert store.put(store_new) is store_new
    assert store.put(store_old) is store_new, "an older write is not applied"
    assert store.for_account(PRODUCTION, creator.account, PROGRAM).event_id == "evt_store_new"

    # The event log of the production core holds exactly its accepted and rejected deliveries.
    assert [record["event"]["event_id"] for record in production.events.snapshot()] == [
        "evt_payment_1", "evt_unknown", "evt_email", "evt_lapsed"], production.events.snapshot()

    # Constructor and record validation: a bad environment, decision or record is a caller error.
    for bad_environment in ("qa", "", None):
        try:
            new_admission(bad_environment, waitlist, access.accounts)
        except AdmissionError as e:
            assert e.reason == UNKNOWN_ENVIRONMENT, (bad_environment, e.reason)
        else:
            raise AssertionError(f"an unknown environment composed a core: {bad_environment!r}")
    for bad in (dict(allowed=True, state=PAID_ACCESS_PENDING, environment=PRODUCTION,
                     account=creator.account, guidance="x"),
                dict(allowed=False, state=ACTIVE, environment=PRODUCTION, account=creator.account,
                     guidance="x"),
                dict(allowed=False, state=PAID_ACCESS_PENDING, environment=PRODUCTION,
                     account=creator.account),
                dict(allowed=True, state=ACTIVE, environment=PRODUCTION, account=creator.account,
                     source="cheque", granted_at=now)):
        try:
            AdmissionDecision(**bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"an invalid decision was accepted: {bad}")
    try:
        EventRecord(event=payment, outcome="maybe", reason=None, received_at=now)
    except ValueError:
        pass
    else:
        raise AssertionError("an unknown outcome was accepted")
    try:
        EventRecord(event=payment, outcome=REJECTED, reason=None, received_at=now)
    except ValueError:
        pass
    else:
        raise AssertionError("a rejection without a reason was accepted")
    try:
        InMemoryGrants([object()])
    except TypeError:
        pass
    else:
        raise AssertionError("a non-grant was accepted by the store")
    try:
        Grant(environment=PRODUCTION, account=creator.account, program=PROGRAM, source=TEST_GRANT,
              granted_at=now, event_id="evt_grant_bad")
    except ValueError as e:
        assert "test_grant" in str(e), e
    else:
        raise AssertionError("a production test_grant record was accepted")
    assert SOURCES == (PAYMENT, TEST_GRANT) and ENVIRONMENTS == (PRODUCTION, STAGING, DEVELOPMENT)
    assert ACTIVE in STATES and PAID_ACCESS_PENDING in STATES and ELIGIBILITY_DENIED in STATES, STATES
    assert set(OUTCOMES) == {GRANTED, DUPLICATE, STALE, REJECTED}, OUTCOMES

    # Nothing here consumes project capacity or master allowance, and the core is composed of its own
    # ports and nothing else, so there is no ledger for a grant to reach.
    entitlements, _, _ = seeded_entitlements()
    for action in ("project.create", "master.render"):
        decision = entitlements.decide(creator.account, action, at=now)
        assert decision.allowed and decision.used == 0, decision
        assert decision.remaining == decision.limit, decision
    assert entitlements.usage.snapshot(creator.account) == {
        "account": creator.account, "projects_held": 0, "masters_consumed": 0, "consumptions": [],
    }, entitlements.usage.snapshot(creator.account)
    composed = new_admission(PRODUCTION, waitlist, access.accounts)
    assert composed.program == PROGRAM and composed.environment == PRODUCTION, vars(composed)
    try:
        composed.program = "beta"
    except AttributeError:
        pass
    else:
        raise AssertionError("the admission program must be fixed at composition")
    assert isinstance(composed.grants, Grants) and isinstance(composed.events, EventLog), vars(composed)
    # Admission never creates an account, adds a waitlist address or mints a session either.
    assert access.accounts.by_address("nobody@example.com") is None
    assert len(access.sessions.snapshot()) == 3, "admission mints no session"

    def cli(argv, core=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main(argv, core)
        return status, out.getvalue(), err.getvalue()

    # 16. CLI delivery probe: a fresh core has no accounts and no waitlist, so the delivery is a
    #     recorded rejection with exit 0, and no flag can preload an account or a waitlist entry.
    assert _when("2026-11-20") == datetime(2026, 11, 20, tzinfo=timezone.utc), "a bare date is midnight UTC"
    assert _when("2026-11-20T00:00:00Z") == _when("2026-11-20"), "a trailing Z parses as UTC"
    status, out, err = cli(["accept", "evt_cli", "acct-cli", "--at", "2026-11-20"])
    payload = json.loads(out)
    assert status == 0 and payload == {"outcome": REJECTED, "event_id": "evt_cli", "account": "acct-cli",
                                       "environment": PRODUCTION, "reason": UNKNOWN_ACCOUNT}, (status, payload)
    for extra in (["--waitlisted", creator_address], ["--account", "acct-cli"],
                  ["--address", creator_address], ["--principal", "acct-cli"]):
        status, out, err = cli(["accept", "evt_cli", "acct-cli", *extra])
        assert status == 2 and out == "" and extra[0] in err, (extra, status, out, err)
    status, out, _ = cli(["accept", "evt_cli", "acct-cli"])
    assert status == 0 and json.loads(out)["reason"] == UNKNOWN_ACCOUNT, "each run composes a fresh core"
    status, out, _ = cli(["accept", "evt_cli", "acct-cli", "--environment", "staging",
                          "--source", "test_grant"])
    payload = json.loads(out)
    assert status == 0 and payload["environment"] == STAGING and payload["reason"] == UNKNOWN_ACCOUNT
    status, out, err = cli(["accept", "evt_cli", "acct-cli", "--source", "test_grant"])
    assert status == 2 and out == "" and TEST_GRANT_REFUSED in err, (status, out, err)
    status, out, err = cli(["accept", "evt_cli", "acct-cli", "--environment", "qa"])
    assert status == 2 and out == "" and UNKNOWN_ENVIRONMENT in err, (status, out, err)
    status, out, err = cli(["accept", "evt_cli", "acct-cli", "--source", "cheque"])
    assert status == 2 and out == "" and UNKNOWN_SOURCE in err, (status, out, err)
    status, out, err = cli(["accept", "evt_cli", "acct-cli", "--at", "not-a-date"])
    assert status == 2 and out == "" and "--at" in err, (status, out, err)
    status, out, err = cli(["accept", "evt_cli", "acct-cli", "--at", "--source", "payment"])
    assert status == 2 and out == "" and "--at needs a value" in err, (status, out, err)
    status, out, err = cli(["accept"])
    assert status == 2 and out == "" and "admission.py" in err, (status, out, err)
    # -- ends option parsing, so an event id that itself starts with -- is deliverable.
    status, out, _ = cli(["accept", "--", "--evt-hyphen", "acct-cli"])
    payload = json.loads(out)
    assert status == 0 and payload["event_id"] == "--evt-hyphen", (status, payload)
    assert payload["reason"] == UNKNOWN_ACCOUNT, "the hyphenated id is a positional word, not an option"
    status, out, err = cli([])
    assert status == 2 and "admission.py" in out, (status, out, err)
    status, out, err = cli(["demo", "--typo"])
    assert status == 2 and "admission.py" in out, (status, out, err)

    # The same CLI against an injected core reaches the granted path; only code can compose that core.
    injected = new_admission(DEVELOPMENT, waitlist, access.accounts)
    status, out, _ = cli(["accept", "evt_cli_ok", creator.account, "--source", "test_grant",
                          "--environment", "development", "--at", "2026-11-20T12:00:00Z"], injected)
    payload = json.loads(out)
    assert status == 0 and payload["outcome"] == GRANTED and payload["reason"] is None, (status, payload)
    assert injected.evaluate(creator).allowed, "the injected core records the grant the CLI delivered"
    status, out, err = cli(["accept", "evt_cli_bad", creator.account, "--environment", "production"],
                           injected)
    assert status == 2 and out == "" and ENVIRONMENT_MISMATCH in err, (status, out, err)

    print("admission demo ok")


def main(argv=None, admission=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args == ["demo"]:
            return demo()
        if args[:1] == ["accept"]:
            return _accept(args[1:], admission)
    except AdmissionError as e:
        print(f"error: {e.reason}: {e.message}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
