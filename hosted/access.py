#!/usr/bin/env python3
"""Waitlist email access: one single-use link, one account, one session. Stdlib only.

    python3 access.py request <address> --ttl-minutes N [--at ISO]
    python3 access.py verify <token> [--at ISO]
    python3 access.py demo          self-check

`request` asks the read-only Waitlist port whether the address is eligible. An eligible address gets
one link record: the normalised address, the SHA-256 digest of a fresh token, the instant it was
issued, the instant it expires, and a consumed marker. Only the digest is stored. The raw token is
returned once, to the caller that delivers the mail, and nothing else writes it anywhere. An address
that is not on the waitlist gets outcome "eligibility_denied": no link, no account, no session, and no
error, because eligibility denial is an access state the experience must show.

`verify` is the only thing that authenticates anyone. It claims the link with one store call that
reports whether it won the claim, so a durable adapter can make the claim atomic; it creates the
account on the first successful verification and issues a session. One account exists per mailbox: a
later verification for the same address returns the same account identifier and a new session. The
account identifier is opaque, carries no part of the address, and is the identifier story 1.1's
resolver accepts verbatim.

Expiry is the `ttl` the caller supplies on every request; there is no default, at the API or the CLI.
This module enforces the expiry instant and decides no session policy: lifetime, rotation, sign-out,
recovery and rate limits are all deferred. Nothing here is an HTTP server, a database, an ORM, a mail
client, a waitlist provider client or a UI; Waitlist, Accounts, Links and Sessions are ports, this
story ships in-memory adapters, and the deferred stack spike binds the durable ones. Nothing here
consumes project capacity or master allowance.

The CLI runs against a fresh in-memory core every time, so its waitlist is empty and a link made by
one invocation cannot be verified by the next; `main` takes a composed core for exactly that. --at
makes the clock explicit, and -- ends option parsing so a token the CLI printed is always redeemable.
The raw token is printed to stdout once, on the request that issued it, and is stored nowhere.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import secrets
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

LINK_SENT = "link_sent"
ELIGIBILITY_DENIED = "eligibility_denied"
OUTCOMES = (LINK_SENT, ELIGIBILITY_DENIED)

NO_EMAIL_CONTEXT = "no_email_context"
NO_LINK_CONTEXT = "no_link_context"
UNKNOWN_LINK = "unknown_link"
REPLAYED_LINK = "replayed_link"
EXPIRED_LINK = "expired_link"

EMAIL_REQUIRED = "a valid email address is required"
LINK_REQUIRED = "a link token is required"

# One message for every link failure. Telling a stranger whether a token is unknown, expired or used,
# and naming whose address it was, is exactly the private detail the epic forbids on this path.
BAD_LINK = "this link is not valid"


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


def _digest(token):
    """What is stored for a token: its SHA-256 hex digest, never the token itself."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _email(value):
    """A mailbox address normalised once, for membership and account lookup: trimmed and casefolded."""
    if not isinstance(value, str):
        raise AccessError(NO_EMAIL_CONTEXT, EMAIL_REQUIRED)
    address = value.strip().casefold()
    if not _shaped(address):
        raise AccessError(NO_EMAIL_CONTEXT, EMAIL_REQUIRED)
    return address


def _shaped(address):
    """Structurally an address: one @, a non-empty local part and domain, and no whitespace.

    Whether the mailbox exists, and what the provider accepts as its syntax, stays with the waitlist
    provider: this module only needs an address it can normalise and look up.
    """
    local, at, domain = address.partition("@")
    return (bool(local) and bool(at) and bool(domain) and "@" not in domain
            and not any(ch.isspace() for ch in address))


def _link(value):
    """A presented token, trimmed of a copy-paste's surroundings; the token itself is case sensitive."""
    if not isinstance(value, str) or not value.strip():
        raise AccessError(NO_LINK_CONTEXT, LINK_REQUIRED)
    return value.strip()


def _ttl(value):
    """The caller's link lifetime. There is no default: expiry is a pre-production gate they decide."""
    if not isinstance(value, timedelta):
        raise ValueError(f"ttl must be a timedelta, not {type(value).__name__}")
    if value <= timedelta(0):
        raise ValueError(f"ttl must be greater than zero, not {value}")
    return value


def _expiry(at, ttl):
    """The expiry instant, or a caller error: an absurd ttl must not escape as an OverflowError."""
    try:
        return at + ttl
    except OverflowError:
        raise ValueError("ttl is too large: the expiry instant is out of range") from None


class AccessError(Exception):
    """A request that cannot proceed; `reason` is the stable, programmatic part."""

    def __init__(self, reason, message):
        super().__init__(f"{reason}: {message}")
        self.reason = reason
        self.message = message


@dataclass(frozen=True)
class LinkRecord:
    """One link issued to one address. The token is not here: only its digest is stored.

    A record is created once and only its consumed marker changes, through the port's claim. A durable
    adapter would key a unique index on token_digest and update the marker with a compare-and-set.
    """
    address: str
    token_digest: str
    issued_at: datetime
    expires_at: datetime
    consumed: bool = False
    consumed_at: datetime | None = None

    def __post_init__(self):
        if not isinstance(self.address, str) or not self.address.strip() or any(ch.isspace() for ch in self.address):
            raise ValueError("address must be a normalised, non-empty address")
        if not isinstance(self.token_digest, str) or len(self.token_digest) != 64:
            raise ValueError("token_digest must be a SHA-256 hex digest")
        object.__setattr__(self, "issued_at", _utc(self.issued_at))
        object.__setattr__(self, "expires_at", _utc(self.expires_at))
        if self.expires_at <= self.issued_at:
            raise ValueError("expires_at must be after issued_at")
        if not isinstance(self.consumed, bool):
            raise ValueError("consumed must be a bool")
        if self.consumed_at is None:
            if self.consumed:
                raise ValueError("a consumed link carries the instant it was consumed")
        else:
            if not self.consumed:
                raise ValueError("only a consumed link carries a consumption instant")
            object.__setattr__(self, "consumed_at", _utc(self.consumed_at))

    def to_dict(self):
        return {"address": self.address, "token_digest": self.token_digest,
                "issued_at": _iso(self.issued_at), "expires_at": _iso(self.expires_at),
                "consumed": self.consumed,
                "consumed_at": _iso(self.consumed_at) if self.consumed_at is not None else None}


@dataclass(frozen=True)
class Account:
    """The one account for one mailbox. `id` is opaque and carries no part of the address."""
    id: str
    address: str
    verified_at: datetime

    def __post_init__(self):
        for name in ("id", "address"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        object.__setattr__(self, "verified_at", _utc(self.verified_at))


@dataclass(frozen=True)
class Session:
    """Proof that a verification happened. No policy lives on it: lifetime and rotation are deferred."""
    id: str
    account: str
    issued_at: datetime

    def __post_init__(self):
        for name in ("id", "account"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        object.__setattr__(self, "issued_at", _utc(self.issued_at))

    def to_dict(self):
        return {"id": self.id, "account": self.account, "issued_at": _iso(self.issued_at)}


@dataclass(frozen=True)
class LinkRequest:
    """The answer to `request`: either a link to deliver, or a visible eligibility denial.

    `token` and `expires_at` are set only for link_sent. A denial is not an exception: the experience
    shows the accurate next step, and nothing about the address is stored.
    """
    outcome: str
    address: str
    token: str | None = None
    expires_at: datetime | None = None

    def __post_init__(self):
        if self.outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {', '.join(OUTCOMES)}, not {self.outcome!r}")
        if not isinstance(self.address, str) or not self.address.strip():
            raise ValueError("address must be a non-empty string")
        if self.outcome == LINK_SENT:
            if not isinstance(self.token, str) or not self.token:
                raise ValueError("a sent link carries the raw token returned once")
            if self.expires_at is None:
                raise ValueError("a sent link carries its expiry instant")
            object.__setattr__(self, "expires_at", _utc(self.expires_at))
        elif self.token is not None or self.expires_at is not None:
            raise ValueError("an eligibility denial carries no token and no expiry")

    def to_dict(self):
        return {"outcome": self.outcome, "address": self.address, "token": self.token,
                "expires_at": _iso(self.expires_at) if self.expires_at is not None else None}


@dataclass(frozen=True)
class Principal:
    """Who verification authenticated: the opaque account, the normalised address, and the session."""
    account: str
    address: str
    session: str
    verified_at: datetime

    def __post_init__(self):
        for name in ("account", "address", "session"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        object.__setattr__(self, "verified_at", _utc(self.verified_at))

    def to_dict(self):
        return {"account": self.account, "address": self.address, "session": self.session,
                "verified_at": _iso(self.verified_at)}


class Waitlist(ABC):
    """Port: read-only landing-page waitlist membership. The spike binds the provider adapter here."""

    @abstractmethod
    def contains(self, address):
        """True when that already-normalised address is on the waitlist."""


class Accounts(ABC):
    """Port: one account per mailbox. The spike binds a durable adapter with a unique address index."""

    @abstractmethod
    def by_address(self, address):
        """The account for that normalised address, or None."""

    @abstractmethod
    def by_id(self, account):
        """The account for that opaque account identifier, or None. Story 1.3 resolves events on it."""

    @abstractmethod
    def account_for(self, address, at):
        """The account for that address, created exactly once on first use. Callers never mint an id."""


class Links(ABC):
    """Port: link records. A durable adapter must make `claim` atomic and unique on the digest."""

    @abstractmethod
    def add(self, record):
        """Store one link record and return it; a token digest is recorded once, ever."""

    @abstractmethod
    def by_digest(self, token_digest):
        """The record for that digest, or None."""

    @abstractmethod
    def for_address(self, address):
        """Every record issued to that address, in the order they were added."""

    @abstractmethod
    def claim(self, token_digest, at):
        """Mark the record consumed and return True only for the one call that won the claim."""


class Sessions(ABC):
    """Port: issued sessions. Nothing here decides how long one lasts or when it is replaced."""

    @abstractmethod
    def issue(self, account, at):
        """Issue one session for that opaque account identifier and return it."""

    @abstractmethod
    def for_account(self, account):
        """Every session issued to that account, in the order they were issued."""

    @abstractmethod
    def snapshot(self):
        """A JSON-serializable view of every session issued, for probes and audits."""


class InMemoryWaitlist(Waitlist):
    """A stand-in for the landing page's list: membership is seeded when the core is composed,
    never read from the request that is being checked against it."""

    def __init__(self, addresses=()):
        self._addresses = {_email(address) for address in addresses}

    def contains(self, address):
        return address in self._addresses


class InMemoryAccounts(Accounts):
    def __init__(self):
        self._accounts = {}
        self._ids = {}

    def by_address(self, address):
        return self._accounts.get(address)

    def by_id(self, account):
        return self._ids.get(account)

    def account_for(self, address, at):
        existing = self._accounts.get(address)
        if existing is not None:
            return existing
        account = Account(id=secrets.token_hex(16), address=address, verified_at=at)
        self._accounts[address] = account
        self._ids[account.id] = account
        return account


class InMemoryLinks(Links):
    def __init__(self, records=()):
        self._records = {}
        for record in records:
            self.add(record)

    def add(self, record):
        if not isinstance(record, LinkRecord):
            raise TypeError(f"expected a LinkRecord, got {type(record).__name__}")
        if record.token_digest in self._records:
            raise ValueError("that token digest is already recorded")
        self._records[record.token_digest] = record
        return record

    def by_digest(self, token_digest):
        return self._records.get(token_digest)

    def for_address(self, address):
        return [record for record in self._records.values() if record.address == address]

    def claim(self, token_digest, at):
        record = self._records.get(token_digest)
        if record is None or record.consumed:
            return False
        # One assignment: the in-memory stand-in for a durable compare-and-set on the consumed marker.
        self._records[token_digest] = replace(record, consumed=True, consumed_at=_moment(at))
        return True


class InMemorySessions(Sessions):
    def __init__(self):
        self._sessions = []

    def issue(self, account, at):
        session = Session(id=secrets.token_hex(16), account=account, issued_at=at)
        self._sessions.append(session)
        return session

    def for_account(self, account):
        return [session for session in self._sessions if session.account == account]

    def snapshot(self):
        return [session.to_dict() for session in self._sessions]


class Access:
    """The single entry point: eligibility in and a link out; a token in and a principal out."""

    def __init__(self, waitlist, accounts, links, sessions):
        self.waitlist = waitlist
        self.accounts = accounts
        self.links = links
        self.sessions = sessions

    def request(self, address, ttl, at=None):
        """One link for one eligible address, or a visible denial. Creates no account and no session.

        `ttl` is required because link expiry is a gate the caller decides; this module never invents
        a duration. Eligibility is decided here, when the link is issued: a link is proof that the
        address was on the waitlist at this instant. A second request for the same address does not
        invalidate an earlier unexpired link: each link is independent until its own expiry instant.
        """
        address = _email(address)
        ttl = _ttl(ttl)
        at = _moment(at)
        if not self.waitlist.contains(address):
            return LinkRequest(ELIGIBILITY_DENIED, address)
        expires_at = _expiry(at, ttl)
        token = secrets.token_urlsafe(32)
        record = self.links.add(LinkRecord(address=address, token_digest=_digest(token),
                                           issued_at=at, expires_at=expires_at))
        return LinkRequest(LINK_SENT, address, token, record.expires_at)

    def verify(self, token, at=None):
        """Consume one link and authenticate its address. The only thing that creates a session."""
        digest = _digest(_link(token))
        at = _moment(at)
        record = self.links.by_digest(digest)
        if record is None:
            raise AccessError(UNKNOWN_LINK, BAD_LINK)
        # Expiry before the consumed marker: a link presented at or after its expiry instant is
        # expired whatever else it is, and the state that governs it is the one the contract names.
        if at >= record.expires_at:
            raise AccessError(EXPIRED_LINK, BAD_LINK)
        if record.consumed:
            raise AccessError(REPLAYED_LINK, BAD_LINK)
        if not self.links.claim(digest, at):
            # Another verification won the claim between the read above and this call.
            raise AccessError(REPLAYED_LINK, BAD_LINK)
        account = self.accounts.account_for(record.address, at)
        session = self.sessions.issue(account.id, at)
        return Principal(account=account.id, address=account.address, session=session.id, verified_at=at)


def new_access(waitlist_addresses=()):
    """A core on in-memory adapters, with exactly the given addresses as its waitlist."""
    return Access(InMemoryWaitlist(waitlist_addresses), InMemoryAccounts(), InMemoryLinks(), InMemorySessions())


# ---------------------------------------------------------------- command line
def _flags(argv, allowed):
    """Positional words and --flag value pairs; an option this verb does not take is rejected by name.

    A bare -- ends option parsing, so a token that itself starts with -- is still a positional word.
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


def _minutes(text):
    """The caller's link lifetime in whole minutes; the CLI has no default either."""
    try:
        n = int(text)
    except (TypeError, ValueError):
        raise ValueError(f"--ttl-minutes must be a whole number of minutes, not {text!r}") from None
    if n <= 0:
        raise ValueError(f"--ttl-minutes must be 1 or more, not {n}")
    try:
        return timedelta(minutes=n)
    except OverflowError:
        raise ValueError(f"--ttl-minutes is too large: {n} minutes does not fit a date") from None


def _request(argv, access):
    words, flags = _flags(argv, {"ttl_minutes", "at"})
    if len(words) != 1:
        print("usage: access.py request <address> --ttl-minutes N [--at ISO]", file=sys.stderr)
        return 2
    if "ttl_minutes" not in flags:
        print("error: --ttl-minutes is required: link expiry is the caller's decision", file=sys.stderr)
        return 2
    ttl = _minutes(flags["ttl_minutes"])
    core = access if access is not None else new_access()
    print(json.dumps(core.request(words[0], ttl, at=_when(flags.get("at"))).to_dict(), indent=1))
    return 0


def _verify(argv, access):
    words, flags = _flags(argv, {"at"})
    if len(words) != 1:
        print("usage: access.py verify <token> [--at ISO]", file=sys.stderr)
        return 2
    core = access if access is not None else new_access()
    print(json.dumps(core.verify(words[0], at=_when(flags.get("at"))).to_dict(), indent=1))
    return 0


# ---------------------------------------------------------------- self-check
def demo():
    """Every row of the I/O matrix, the CLI contract, and the cross-story account acceptance."""
    # Story 1.1's resolver is imported here, not at module import, so this module stands alone and
    # `python3 hosted/access.py demo` works with hosted/ (not the repo root) on sys.path.
    try:
        from hosted.entitlements import seeded as seeded_entitlements
    except ModuleNotFoundError as exc:
        if exc.name != "hosted":   # a real failure inside entitlements.py must not be retried
            raise
        from entitlements import seeded as seeded_entitlements

    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    ttl = timedelta(minutes=15)
    creator = "Creator@Example.com"
    creator_normal = "creator@example.com"
    late_normal = "late@example.com"
    fresh_normal = "fresh@example.com"
    access = new_access([creator, late_normal, fresh_normal])

    # Registered address: one link recorded for that address, one token returned, no account, no session.
    first = access.request(creator, ttl, at=now)
    assert first.outcome == LINK_SENT and first.address == creator_normal, first
    assert first.token and first.expires_at == now + ttl, first
    assert creator_normal not in first.token, "the token is not derived from the address"
    records = access.links.for_address(creator_normal)
    assert len(records) == 1 and records[0].consumed is False, records
    assert records[0].token_digest == _digest(first.token), records[0]
    assert first.token not in records[0].token_digest and creator_normal not in records[0].token_digest
    assert records[0].issued_at == now and records[0].expires_at == now + ttl, records[0]
    assert access.accounts.by_address(creator_normal) is None, "requesting a link creates no account"
    assert access.sessions.snapshot() == [], "requesting a link creates no session"

    # Unregistered address: eligibility denied is a visible outcome, with no link, account or session.
    stranger = "stranger@example.com"
    refused = access.request(stranger, ttl, at=now)
    assert refused.outcome == ELIGIBILITY_DENIED and refused.address == stranger, refused
    assert refused.token is None and refused.expires_at is None, refused
    assert access.links.for_address(stranger) == [] and access.accounts.by_address(stranger) is None
    assert access.sessions.snapshot() == [], "an eligibility denial creates no session"

    # Blank or malformed address: no link is requested, and the failure has its own stable reason.
    for bad in ("", "   ", "nobody", "@example.com", "creator@", "two@@example.com", "a b@example.com", None):
        try:
            access.request(bad, ttl, at=now)
        except AccessError as e:
            assert e.reason == NO_EMAIL_CONTEXT, (bad, e.reason)
            assert e.message == EMAIL_REQUIRED, e.message
        else:
            raise AssertionError(f"a malformed address was accepted: {bad!r}")
    assert access.links.for_address(creator_normal) == records, "a bad address records no link"

    # Only structure is checked here: the provider owns mailbox syntax, and normalisation keeps the
    # local part's own characters (a plus tag is part of the address, not decoration to strip).
    odd = "First.Last+tag@Host"
    odd_access = new_access([odd])
    odd_request = odd_access.request(odd, ttl, at=now)
    assert odd_request.outcome == LINK_SENT and odd_request.address == "first.last+tag@host", odd_request

    # Expiry is the caller's: a missing, zero, negative or non-timedelta lifetime is a caller error.
    for bad_ttl in (None, timedelta(0), timedelta(minutes=-1), 15, "15"):
        try:
            access.request(creator, bad_ttl, at=now)
        except ValueError as e:
            assert "ttl" in str(e), e
        else:
            raise AssertionError(f"a bad ttl was accepted: {bad_ttl!r}")
    assert access.links.for_address(creator_normal) == records, "a bad ttl records no link"

    # Fresh link: the account is created, the session issued, and the link consumed.
    verified_at = now + timedelta(minutes=1)
    principal = access.verify(first.token, at=verified_at)
    assert principal.address == creator_normal and principal.verified_at == verified_at, principal
    assert principal.account and principal.session, principal
    account = access.accounts.by_address(creator_normal)
    assert account is not None and account.id == principal.account, account
    assert access.accounts.by_id(principal.account) is account, "an opaque account id resolves back to its account"
    assert access.accounts.by_id("no-such-account") is None, "an unknown account id resolves to nothing"
    assert account.verified_at == verified_at, "the account records its first verification instant"
    assert creator_normal not in principal.account and "@" not in principal.account, "the account id is opaque"
    consumed = access.links.by_digest(_digest(first.token))
    assert consumed.consumed is True and consumed.consumed_at == verified_at, consumed
    assert [session.id for session in access.sessions.for_account(principal.account)] == [principal.session]

    # Replayed link: no authentication and no second session, and the message names no address.
    try:
        access.verify(first.token, at=verified_at + timedelta(minutes=1))
    except AccessError as e:
        assert e.reason == REPLAYED_LINK, e.reason
        assert e.message == BAD_LINK and creator_normal not in str(e), e
        assert principal.account not in str(e), "the message names no account identifier"
    else:
        raise AssertionError("a consumed link was verified twice")
    assert len(access.sessions.for_account(principal.account)) == 1, "a replay issues no session"

    # A lost claim (another verification won the race between the read and the claim) is a replay:
    # no account, no session, and the record stays unconsumed by the loser.
    class LosingClaimLinks(InMemoryLinks):
        """A Links adapter that loses every claim, as a concurrent verifier would."""

        def claim(self, token_digest, at):
            record = self.by_digest(token_digest)
            assert record is not None and record.consumed is False, "only a live claim can be lost"
            return False

    race_normal = "race@example.com"
    race_sessions = InMemorySessions()
    racing = Access(InMemoryWaitlist([race_normal]), InMemoryAccounts(), LosingClaimLinks(), race_sessions)
    raced = racing.request(race_normal, ttl, at=now)
    try:
        racing.verify(raced.token, at=now + timedelta(minutes=1))
    except AccessError as e:
        assert e.reason == REPLAYED_LINK, e.reason
        assert e.message == BAD_LINK and race_normal not in str(e), e
    else:
        raise AssertionError("a lost claim authenticated someone")
    assert racing.links.by_digest(_digest(raced.token)).consumed is False, "a lost claim consumes nothing"
    assert racing.accounts.by_address(race_normal) is None, "a lost claim creates no account"
    assert race_sessions.snapshot() == [], "a lost claim issues no session"

    # Expired link: at the expiry instant and after it, no authentication and no account.
    expired = access.request(late_normal, ttl, at=now)
    for moment in (now + ttl, now + ttl + timedelta(seconds=1)):
        try:
            access.verify(expired.token, at=moment)
        except AccessError as e:
            assert e.reason == EXPIRED_LINK, e.reason
            assert e.message == BAD_LINK and late_normal not in str(e), e
        else:
            raise AssertionError(f"an expired link verified at {moment}")
    assert access.links.by_digest(_digest(expired.token)).consumed is False, "an expiry never consumes"
    assert access.accounts.by_address(late_normal) is None, "an expired link creates no account"

    # Just before expiry the same shape of link still verifies: the boundary is the expiry instant.
    almost = access.request(fresh_normal, ttl, at=now)
    just_inside = now + ttl - timedelta(microseconds=1)
    inside = access.verify(almost.token, at=just_inside)
    assert inside.address == fresh_normal and inside.verified_at == just_inside, inside

    # Unknown token: no authentication, and the message names no address.
    for unused in ("never-issued", "x" * 43):
        try:
            access.verify(unused, at=now)
        except AccessError as e:
            assert e.reason == UNKNOWN_LINK, e.reason
            assert e.message == BAD_LINK, e.message
            assert creator_normal not in str(e) and late_normal not in str(e), e
        else:
            raise AssertionError("an unknown token authenticated someone")

    # Blank token: rejected before any lookup.
    for bad in ("", "   ", None, 0):
        try:
            access.verify(bad, at=now)
        except AccessError as e:
            assert e.reason == NO_LINK_CONTEXT, (bad, e.reason)
            assert e.message == LINK_REQUIRED, e.message
        else:
            raise AssertionError(f"a blank token was accepted: {bad!r}")
    assert len(access.sessions.for_account(principal.account)) == 1, "a failed verification issues no session"
    assert len(access.sessions.for_account(inside.account)) == 1, "a failed verification issues no session"

    # Second sign-in: the same mailbox, the same account identifier, a new session.
    again = access.request("  CREATOR@example.com ", ttl, at=now)
    assert again.address == creator_normal, again
    second = access.verify(again.token, at=verified_at + timedelta(minutes=5))
    assert second.account == principal.account, (second.account, principal.account)
    assert second.session != principal.session, "each verification issues its own session"
    assert access.sessions.snapshot() == [
        {"id": principal.session, "account": principal.account, "issued_at": _iso(verified_at)},
        {"id": inside.session, "account": inside.account, "issued_at": _iso(just_inside)},
        {"id": second.session, "account": principal.account,
         "issued_at": _iso(verified_at + timedelta(minutes=5))},
    ], access.sessions.snapshot()
    assert [session.id for session in access.sessions.for_account(principal.account)] == [
        principal.session, second.session], "sessions read back in the order they were issued"
    assert [record.token_digest for record in access.links.for_address(creator_normal)] == [
        _digest(first.token), _digest(again.token)], "links read back in the order they were issued"
    assert access.accounts.by_address(creator_normal).verified_at == verified_at, "the account is not re-created"

    # A dead link does not block a fresh one: request again and verify, while the old token stays dead.
    revived = access.request(late_normal, ttl, at=now + timedelta(minutes=30))
    late = access.verify(revived.token, at=now + timedelta(minutes=31))
    assert late.address == late_normal and late.account, late
    assert access.accounts.by_address(late_normal).id == late.account
    assert access.accounts.by_id(late.account).address == late_normal, "an account id reaches only its own account"
    # A link that is both consumed and past its expiry reports the expiry, because that is the state
    # the contract names for a presentation at or after the expiry instant.
    for dead in (expired.token, first.token):
        try:
            access.verify(dead, at=now + timedelta(minutes=32))
        except AccessError as e:
            assert e.reason == EXPIRED_LINK, e.reason
        else:
            raise AssertionError("an expired link authenticated")

    # Still inside its window, the consumed link reports the replay instead, and authenticates nobody.
    try:
        access.verify(again.token, at=verified_at + timedelta(minutes=6))
    except AccessError as e:
        assert e.reason == REPLAYED_LINK, e.reason
    else:
        raise AssertionError("a consumed, unexpired link authenticated")

    # Two live links for one address are independent: each verifies, in either order, one account.
    pair_normal = "pair@example.com"
    pair = new_access([pair_normal])
    one = pair.request(pair_normal, ttl, at=now)
    two = pair.request(pair_normal, ttl, at=now)
    assert one.token != two.token, "each request mints its own token"
    pair_first = pair.verify(two.token, at=now + timedelta(minutes=1))
    pair_second = pair.verify(one.token, at=now + timedelta(minutes=2))
    assert pair_first.account == pair_second.account, "both links land on one account"
    assert [session.id for session in pair.sessions.for_account(pair_first.account)] == [
        pair_first.session, pair_second.session], "both links issued their own session"

    # Only the digest is stored, and a digest is recorded once. Records reject a raw token as a digest.
    try:
        access.links.add(LinkRecord(address=creator_normal, token_digest=_digest(first.token),
                                    issued_at=now, expires_at=now + ttl))
    except ValueError as e:
        assert "already recorded" in str(e), e
    else:
        raise AssertionError("a duplicate digest was accepted")
    try:
        access.links.add(object())
    except TypeError:
        pass
    else:
        raise AssertionError("a non-link constructor record was accepted")
    for bad_record in (
        dict(address=creator_normal, token_digest="short", issued_at=now, expires_at=now + ttl),
        dict(address=creator_normal, token_digest=_digest("t"), issued_at=now, expires_at=now),
        dict(address="", token_digest=_digest("t"), issued_at=now, expires_at=now + ttl),
    ):
        try:
            LinkRecord(**bad_record)
        except ValueError:
            pass
        else:
            raise AssertionError(f"an invalid link record was accepted: {bad_record}")

    # The cross-story contract: the identifier verification reports is accepted verbatim by story 1.1,
    # and the ledger it resolves against is untouched: no capacity held, no master consumed.
    entitlements, _, _ = seeded_entitlements()
    for action in ("project.create", "master.render"):
        decision = entitlements.decide(principal.account, action, at=now)
        assert decision.allowed and decision.used == 0, decision
        assert decision.remaining == decision.limit, decision
    for opaque in (principal.account, late.account):
        assert entitlements.usage.snapshot(opaque) == {
            "account": opaque, "projects_held": 0, "masters_consumed": 0, "consumptions": [],
        }, entitlements.usage.snapshot(opaque)

    # The core is composed of its four access ports and nothing else, so there is no entitlement
    # ledger for it to touch: the proof above does not rest on a ledger built after the fact.
    composed = new_access()
    assert set(vars(composed)) == {"waitlist", "accounts", "links", "sessions"}, vars(composed)
    assert isinstance(composed.waitlist, Waitlist) and isinstance(composed.accounts, Accounts)
    assert isinstance(composed.links, Links) and isinstance(composed.sessions, Sessions)

    def cli(argv, core=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main(argv, core)
        return status, out.getvalue(), err.getvalue()

    # The CLI contract: a bare date is midnight UTC, a trailing Z is UTC, and one call per verb.
    assert _when("2026-11-20") == datetime(2026, 11, 20, tzinfo=timezone.utc), "a bare date is midnight UTC"
    assert _when("2026-11-20T00:00:00Z") == _when("2026-11-20"), "a trailing Z parses as UTC"
    cli_core = new_access(["cli@example.com"])
    status, out, _ = cli(["request", "cli@example.com", "--ttl-minutes", "15", "--at", "2026-11-20"], cli_core)
    payload = json.loads(out)
    assert status == 0 and payload["outcome"] == LINK_SENT, (status, payload)
    assert payload["address"] == "cli@example.com", payload
    assert payload["expires_at"] == "2026-11-20T00:15:00Z", payload
    token = payload["token"]
    status, out, _ = cli(["verify", token, "--at", "2026-11-20T00:05:00Z"], cli_core)
    payload = json.loads(out)
    assert status == 0 and set(payload) == {"account", "address", "session", "verified_at"}, (status, payload)
    assert payload["address"] == "cli@example.com" and payload["verified_at"] == "2026-11-20T00:05:00Z", payload

    # The CLI requires the caller's expiry, and every failure prints nothing on stdout.
    status, out, err = cli(["request", "cli@example.com", "--at", "2026-11-20"], cli_core)
    assert status == 2 and out == "" and "--ttl-minutes" in err, (status, out, err)
    status, out, err = cli(["request", "cli@example.com", "--ttl-minutes", "0"], cli_core)
    assert status == 2 and out == "" and "--ttl-minutes" in err, (status, out, err)
    status, out, err = cli(["request", "cli@example.com", "--ttl-minutes", "soon"], cli_core)
    assert status == 2 and out == "" and "--ttl-minutes" in err, (status, out, err)
    status, out, err = cli(["request", "nobody", "--ttl-minutes", "15"], cli_core)
    assert status == 2 and out == "" and NO_EMAIL_CONTEXT in err, (status, out, err)
    status, out, err = cli(["request", "cli@example.com", "--ttl-minutes", "15", "--typo", "1"], cli_core)
    assert status == 2 and out == "" and "--typo" in err, (status, out, err)
    status, out, err = cli(["request", "cli@example.com", "--ttl-minutes", "--at", "2026-11-20"], cli_core)
    assert status == 2 and out == "" and "--ttl-minutes needs a value" in err, (status, out, err)
    status, out, err = cli(["request", "cli@example.com", "--ttl-minutes", str(10 ** 20)], cli_core)
    assert status == 2 and out == "" and "--ttl-minutes" in err and "too large" in err, (status, out, err)
    status, out, err = cli(["request", "cli@example.com", "--ttl-minutes", str(10 ** 12),
                            "--at", "2026-11-20"], cli_core)
    assert status == 2 and out == "" and "too large" in err, (status, out, err)
    status, out, err = cli(["verify", "   "], cli_core)
    assert status == 2 and out == "" and NO_LINK_CONTEXT in err, (status, out, err)
    status, out, err = cli(["verify", "never-issued"], cli_core)
    assert status == 2 and out == "" and UNKNOWN_LINK in err and "cli@example.com" not in err, (status, out, err)
    status, out, err = cli(["verify", token, "--at", "not-a-date"], cli_core)
    assert status == 2 and out == "" and "--at" in err, (status, out, err)
    status, out, err = cli([])
    assert status == 2 and "access.py" in out, (status, out, err)
    status, out, err = cli(["demo", "--typo"])
    assert status == 2 and "access.py" in out, (status, out, err)
    status, out, err = cli(["request"])
    assert status == 2 and "access.py" in err, (status, out, err)
    status, out, err = cli(["verify"])
    assert status == 2 and "access.py" in err, (status, out, err)

    # A token the CLI printed can start with --, so -- ends option parsing and it stays redeemable.
    status, out, _ = cli(["request", "cli@example.com", "--ttl-minutes", "15", "--at", "2026-11-20"], cli_core)
    redeemable = json.loads(out)["token"]
    status, out, _ = cli(["verify", "--at", "2026-11-20T00:06:00Z", "--", redeemable], cli_core)
    payload = json.loads(out)
    assert status == 0 and payload["address"] == "cli@example.com", (status, payload)
    status, out, err = cli(["verify", "--", "--" + "x" * 41], cli_core)
    assert status == 2 and out == "" and UNKNOWN_LINK in err, (status, out, err)

    # The API rejects a lifetime that overflows the expiry instant, rather than raising OverflowError.
    try:
        access.request(creator, timedelta(days=999999999), at=now)
    except ValueError as e:
        assert "too large" in str(e), e
    else:
        raise AssertionError("an overflowing expiry instant was accepted")

    # A fresh CLI process has an empty waitlist, so eligibility is denied rather than self-declared.
    status, out, _ = cli(["request", "other@example.com", "--ttl-minutes", "15"])
    payload = json.loads(out)
    assert status == 0 and payload["outcome"] == ELIGIBILITY_DENIED, (status, payload)

    print("access demo ok")


def main(argv=None, access=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args == ["demo"]:
            return demo()
        if args[:1] == ["request"]:
            return _request(args[1:], access)
        if args[:1] == ["verify"]:
            return _verify(args[1:], access)
    except AccessError as e:
        print(f"error: {e.reason}: {e.message}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
