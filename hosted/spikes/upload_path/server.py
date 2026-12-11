#!/usr/bin/env python3
"""LAUNCH-01 local browser upload transport. Loopback only; no cloud, no deployment.

This is a qualified local adapter, not the hosted application. It binds one
loopback port, composes the real identity, admission, project and upload core
from ``hosted`` with in-memory adapters, and adds the resumable HTTP transport
the callable core deliberately does not have. Policy and media acceptance come
from ``hosted.uploads`` (``MAX_BYTES`` and ``FFmpegValidator``); this file does
not re-implement them.

    python3 hosted/spikes/upload_path/server.py --private-root /private/upload

Token model: ``POST /api/uploads`` returns one opaque session id and one opaque
token, both unguessable. Every later call must present the token and it is
usable only for that session. Unknown, expired and wrong-token requests are the
same ``404 not_found``. A published session answers an exact completion replay
with the same object id and never creates a second object.

Provider choice (D-02), TLS, durable queues, multi-tenant authorization,
production media policy, retention and deployment stay open.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import secrets
import socket
import stat
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
for entry in (str(ROOT), str(HERE)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from hosted.access import new_access  # noqa: E402
from hosted.admission import DEVELOPMENT, TEST_GRANT, GrantEvent, new_admission  # noqa: E402
from hosted.entitlements import (  # noqa: E402
    Entitlements, InMemoryMasterHistory, InMemoryPolicyStore, PolicyRecord, SCOPE_ACCOUNT,
    seed_early_access_defaults,
)
from hosted.projects import InMemoryProjects, Projects  # noqa: E402
from hosted.uploads import (  # noqa: E402
    MAX_BYTES, FFmpegValidator, PrivateLocalObjects, Uploads,
)
from upload_common import FIXTURE_PROJECT_CAPACITY, SPIKE_MEDIA  # noqa: E402

LOCAL_ADDRESS = "local-upload-fixture@example.invalid"
DEFAULT_TTL = timedelta(minutes=15)
MAX_WAIT_SECONDS = 600.0
READ_TIMEOUT_SECONDS = 20.0
JSON_LIMIT = 64 * 1024
BODY_CHUNK = 1024 * 1024
UPLOAD_ID = re.compile(r"[0-9a-f]{64}")
OBJECT_ID = re.compile(r"raw_[0-9a-f]{64}")
UPLOADING, VALIDATING, PUBLISHED, REJECTED, CANCELLED = (
    "uploading", "validating", "published", "rejected", "cancelled")
TERMINAL = frozenset((PUBLISHED, REJECTED, CANCELLED))
VALIDATION = {PUBLISHED: "accepted", REJECTED: "rejected", CANCELLED: None,
              UPLOADING: None, VALIDATING: None}


class FaultDrop(Exception):
    """Test-only fault injection: abort the connection as a dropped network would."""


class Refused(Exception):
    """A request this adapter answers without changing the published state."""

    def __init__(self, status, code, *, message=None, headers=None, payload=None):
        super().__init__(code)
        self.status, self.code = status, code
        self.message, self.headers, self.payload = message, headers or {}, payload


class Clock:
    """A mutable UTC instant for tests; the CLI uses the host clock."""

    def __init__(self, at=None):
        self.at = at or datetime.now(timezone.utc)

    def __call__(self):
        return self.at


def utc_now():
    return datetime.now(timezone.utc)


def _iso(value):
    return value.astimezone(timezone.utc).isoformat()


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).digest()


def private_root(value):
    """An exclusive host-owned directory outside Git, with private children."""
    root = Path(value).expanduser().absolute()
    if os.path.lexists(root) and root.is_symlink():
        raise ValueError("the private root must not be a symlink")
    resolved = root.resolve()
    if any((parent / ".git").exists() for parent in (resolved, *resolved.parents)):
        raise ValueError("the private root must be outside a Git worktree")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = root.lstat()
    if info.st_uid != os.getuid():
        raise ValueError("the private root must be owned by the current user")
    root.chmod(0o700)   # an existing root is tightened, not trusted
    for name in ("objects", "transport"):
        child = root / name
        child.mkdir(mode=0o700, exist_ok=True)
        child.chmod(0o700)
    return resolved


@dataclass
class Fixture:
    uploads: object
    projects: object
    principal: object
    objects_root: Path
    transport_root: Path
    private_root: Path
    max_bytes: int
    ttl: timedelta
    clock: object


def build_fixture(private_root_path, *, validator=None, clock=None, ttl=DEFAULT_TTL,
                  max_bytes=MAX_BYTES, media=None):
    """Compose the real domain core for one local fixture account.

    Identity is produced by the real ``Access`` flow and admission by a real test
    grant in a development core, so no domain module is bypassed. Each upload
    session claims a fresh project through ``Projects`` because the callable core
    accepts one source per project. The account-scoped policy below is fixture
    configuration for repeated local runs, not the early-access product policy.
    This is a single-user local fixture, not authentication or authorization design.
    """
    clock = clock or utc_now
    root = private_root(private_root_path)
    access = new_access([LOCAL_ADDRESS])
    request = access.request(LOCAL_ADDRESS, timedelta(minutes=15))
    principal = access.verify(request.token)
    admission = new_admission(DEVELOPMENT, access.waitlist, access.accounts)
    admission.accept(GrantEvent(f"{admission.program}/{principal.account}", TEST_GRANT,
                                DEVELOPMENT, principal.account, clock()))
    policies = InMemoryPolicyStore()
    seed_early_access_defaults(policies)
    policies.add(PolicyRecord("upload-fixture:v1", SCOPE_ACCOUNT, principal.account,
                              project_capacity=FIXTURE_PROJECT_CAPACITY,
                              master_allowance=FIXTURE_PROJECT_CAPACITY,
                              effective_from=clock()))
    store = InMemoryProjects(master_history=InMemoryMasterHistory())
    projects = Projects(store, admission, Entitlements(policies, store), clock=clock)
    objects = PrivateLocalObjects(root / "objects")
    validator = validator if validator is not None else FFmpegValidator(media or SPIKE_MEDIA)
    uploads = Uploads(store, admission, objects, validator, ttl=ttl, clock=clock)
    return Fixture(uploads, projects, principal, root / "objects",
                   root / "transport", root, max_bytes, ttl, clock)


@dataclass
class Session:
    id: str
    token_digest: bytes
    total: int
    path: Path
    expires_at: datetime
    received: int = 0
    status: str = UPLOADING
    object_id: str | None = None
    reason: str | None = None
    guidance: str | None = None
    sha256: str | None = None
    lock: object = field(default_factory=threading.RLock)

    def __post_init__(self):
        self.changed = threading.Condition(self.lock)

    @property
    def validation(self):
        return VALIDATION[self.status]

    def to_status(self):
        """The long-poll projection: opaque status, bytes, object id, validation only."""
        return {"status": self.status, "received_bytes": self.received,
                "object_id": self.object_id, "validation": self.validation}


class HashingStream:
    """Reads the private transport file once and hashes exactly the bytes validated."""

    def __init__(self, path):
        self._file = path.open("rb")
        self.hasher = hashlib.sha256()

    def read(self, size):
        chunk = self._file.read(size)
        if chunk:
            self.hasher.update(chunk)
        return chunk

    def close(self):
        self._file.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class Sessions:
    """Transport sessions: resumable bytes outside the callable core, atomic publish inside it."""

    def __init__(self, fixture):
        self.fixture = fixture
        self._sessions = {}
        self._tokens = {}
        self._lock = threading.RLock()
        self._stopped = threading.Event()

    def _now(self):
        return self.fixture.clock()

    @property
    def ceiling(self):
        """The one limit: never above the core's inclusive cap, never above the fixture's."""
        return min(MAX_BYTES, self.fixture.max_bytes)

    def create(self, declared):
        ceiling = self.ceiling
        if type(declared) is not int or not 0 < declared <= ceiling:
            raise Refused(422, "invalid_length",
                          message="Declare the complete file size, at most 2,000,000,000 bytes.")
        now = self._now()
        try:
            claim = self.fixture.projects.claim(
                self.fixture.principal, "local-upload-" + secrets.token_hex(8))
        except Exception:
            raise Refused(503, "upload_unavailable",
                          message="Retry when the upload service is available.")
        if claim.outcome != "created" or claim.project is None:
            raise Refused(503, "upload_unavailable",
                          message=claim.guidance or "Retry when the upload service is available.")
        result = self.fixture.uploads.begin(self.fixture.principal, claim.project.id, declared)
        if result.outcome != "ready" or not result.intent_id:
            raise Refused(422, result.reason or "upload_unavailable",
                          message=result.guidance or "This upload cannot start.")
        session_id, token = result.intent_id, secrets.token_urlsafe(32)
        session = Session(session_id, _digest(token), declared,
                          self.fixture.transport_root / (session_id + ".part"),
                          now + self.fixture.ttl)
        try:
            fd = os.open(session.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                         | getattr(os, "O_NOFOLLOW", 0), 0o600)
            os.close(fd)
        except OSError:
            try:
                self.fixture.uploads.cleanup(self.fixture.principal, session_id)
            except Exception:
                pass
            raise Refused(503, "upload_unavailable",
                          message="Retry when the upload service is available.")
        with self._lock:
            self._sessions[session_id] = session
            self._tokens[session.token_digest] = session
        return session, token

    def _expired(self, session):
        if session.status == VALIDATING:
            # Validation is bounded by the media validator's own timeouts; expiring its
            # staged bytes mid-read would race the one publish in flight.
            return False
        try:
            return self._now() >= session.expires_at
        except Exception:
            return False

    def _remove_partial(self, session):
        try:
            os.unlink(session.path)
        except FileNotFoundError:
            pass
        except OSError:
            pass

    def _expire_locked(self, session):
        """Caller holds the session lock. Expiry is indistinguishable from absence."""
        if session.status != PUBLISHED:
            try:
                self.fixture.uploads.cleanup(self.fixture.principal, session.id)
            except Exception:
                pass
        self._remove_partial(session)
        with self._lock:
            self._sessions.pop(session.id, None)
            self._tokens.pop(session.token_digest, None)
        session.changed.notify_all()

    def lookup(self, upload_id, token):
        if not isinstance(upload_id, str) or not UPLOAD_ID.fullmatch(upload_id):
            raise Refused(404, "not_found")
        if not isinstance(token, str) or not token or len(token) > 128:
            raise Refused(404, "not_found")
        digest = _digest(token)
        with self._lock:
            session = self._sessions.get(upload_id)
            known = self._tokens.get(digest)
        if session is None or known is not session or not hmac.compare_digest(
                digest, session.token_digest):
            raise Refused(404, "not_found")
        with session.lock:
            if self._expired(session):
                self._expire_locked(session)
                raise Refused(404, "not_found")
        return session

    def _fault_due(self, session):
        """Test-only: the first time received crosses the hook, abort the transfer."""
        at = getattr(self, "fault_drop_at", None)
        if at is None or getattr(session, "fault_fired", False):
            return False
        if session.received >= at:
            session.fault_fired = True
            # Fixed fields only: the acknowledged offset, never a token or body.
            print(f"upload-path FAULT dropped_at={session.received}", file=sys.stderr, flush=True)
            return True
        return False

    def append(self, session, start, end, total, content_length, reader):
        with session.lock:
            if self._expired(session):
                self._expire_locked(session)
                raise Refused(404, "not_found")
            if session.status != UPLOADING:
                raise Refused(409, "not_uploading", payload=session.to_status())
            if (type(start) is not int or type(end) is not int or start < 0 or end < start):
                raise Refused(416, "invalid_range")
            length = end - start + 1
            # Cap on the bytes this server would actually write, before the
            # client's own declared total, so a lying client cannot add bytes.
            if end + 1 > self.ceiling:
                session.status, session.reason = REJECTED, "file_too_large"
                self._remove_partial(session)
                session.received = 0
                try:
                    self.fixture.uploads.cleanup(self.fixture.principal, session.id)
                except Exception:
                    pass
                session.changed.notify_all()
                raise Refused(413, "file_too_large",
                              message="Choose footage at most 2,000,000,000 bytes.")
            if total is not None and total != session.total:
                raise Refused(400, "length_mismatch",
                              message="Send the declared file size and no other total.")
            if end + 1 > session.total:
                raise Refused(400, "length_mismatch",
                              message="Send the declared file size and no other total.")
            if start != session.received:
                raise Refused(409, "offset_mismatch",
                              headers={"Upload-Offset": str(session.received)},
                              payload={"received_bytes": session.received})
            if content_length != length:
                raise Refused(400, "invalid_request",
                              message="The request body must match its Content-Range.")
            offset = start
            fd = os.open(session.path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
            try:
                remaining = length
                while remaining:
                    chunk = reader(min(BODY_CHUNK, remaining))
                    if not chunk:
                        raise ConnectionError("the request body ended early")
                    view = memoryview(chunk)
                    while view:
                        written = os.write(fd, view)
                        view = view[written:]
                    # Invariant: received only advances after the bytes are written.
                    # Any later failure truncates the file back to the pre-chunk offset
                    # and resets received there, so the two can never disagree.
                    session.received += len(chunk)
                    remaining -= len(chunk)
                    if self._fault_due(session):
                        raise FaultDrop("fault injection: connection dropped mid-transfer")
                os.fsync(fd)
            except FaultDrop:
                try:
                    os.ftruncate(fd, offset)
                    os.fsync(fd)
                except OSError:
                    pass
                session.received = offset
                # A dropped connection is resumable: keep the session and its acknowledged
                # prefix. Only a cap rejection or cancel may discard the staged bytes.
                session.changed.notify_all()
                raise
            except Exception:
                try:
                    os.ftruncate(fd, offset)
                    os.fsync(fd)
                except OSError:
                    pass
                session.received = offset
                raise Refused(400, "incomplete_body",
                              message="The chunk did not arrive completely; resume from the server offset.",
                              headers={"Upload-Offset": str(offset)})
            finally:
                os.close(fd)
            session.changed.notify_all()
            return session

    def _object_path(self, object_id):
        if not isinstance(object_id, str) or not OBJECT_ID.fullmatch(object_id):
            return None
        path = self.fixture.objects_root / (object_id[4:] + ".blob")
        if path.parent != self.fixture.objects_root:
            return None
        try:
            info = path.lstat()
        except OSError:
            return None
        if not stat.S_ISREG(info.st_mode):
            return None
        return path

    def complete(self, session):
        with session.lock:
            if self._expired(session):
                self._expire_locked(session)
                raise Refused(404, "not_found")
            if session.status == PUBLISHED:
                return session, True
            if session.status != UPLOADING:
                raise Refused(409, "not_uploading", payload=session.to_status())
            if session.received != session.total:
                raise Refused(409, "incomplete",
                              headers={"Upload-Offset": str(session.received)},
                              payload={"received_bytes": session.received})
            session.status = VALIDATING
            session.changed.notify_all()
        stream, result, digest = None, None, None
        try:
            stream = HashingStream(session.path)
            result = self.fixture.uploads.receive(self.fixture.principal, session.id, stream)
            if result.outcome == "completed" and result.source:
                digest = stream.hasher.hexdigest()
        except Exception:
            result = None
        finally:
            if stream is not None:
                stream.close()
        with session.lock:
            if result is not None and result.outcome == "completed" and result.source \
                    and self._object_path(result.source) is not None:
                session.status = PUBLISHED
                session.object_id = result.source
                session.sha256 = digest
                session.received = session.total
            else:
                session.status = REJECTED
                session.reason = (result.reason if result is not None else None) or "upload_failed"
                session.guidance = (result.guidance if result is not None else None) or \
                    "Retry with a new upload when the service is available."
            self._remove_partial(session)
            session.changed.notify_all()
            return session, False

    def cancel(self, session):
        with session.lock:
            if self._expired(session):
                self._expire_locked(session)
                raise Refused(404, "not_found")
            if session.status == PUBLISHED:
                raise Refused(409, "not_uploading", payload=session.to_status())
            if session.status == VALIDATING:
                raise Refused(409, "in_progress", payload=session.to_status())
            if session.status == CANCELLED:
                return session
            if session.status == UPLOADING:
                try:
                    self.fixture.uploads.cleanup(self.fixture.principal, session.id)
                except Exception:
                    pass
                self._remove_partial(session)
                session.status = CANCELLED
            session.changed.notify_all()
            return session

    def wait_status(self, session, maximum):
        """Bounded long-poll: terminal at once, otherwise at most `maximum` seconds."""
        deadline = time.monotonic() + maximum
        with session.lock:
            while True:
                if session.status in TERMINAL:
                    return session.to_status()
                if self._stopped.is_set() or time.monotonic() >= deadline:
                    return session.to_status()
                if self._expired(session):
                    self._expire_locked(session)
                    raise Refused(404, "not_found")
                remaining = max(0.0, deadline - time.monotonic())
                if session.status == VALIDATING:
                    until_expiry = remaining
                else:
                    until_expiry = max(0.0, (session.expires_at - self._now()).total_seconds())
                session.changed.wait(min(remaining, until_expiry, 0.2))

    def object_for(self, object_id, token):
        session = self.lookup_for_token(token)
        if session is None or session.status != PUBLISHED or session.object_id != object_id:
            raise Refused(404, "not_found")
        with session.lock:
            if self._expired(session):
                self._expire_locked(session)
                raise Refused(404, "not_found")
            path = self._object_path(object_id)
            if path is None or path.stat().st_size != session.received:
                raise Refused(404, "not_found")
            return session, path

    def lookup_for_token(self, token):
        if not isinstance(token, str) or not token or len(token) > 128:
            return None
        with self._lock:
            return self._tokens.get(_digest(token))

    def sweep(self):
        with self._lock:
            sessions = tuple(self._sessions.values())
        for session in sessions:
            with session.lock:
                if self._expired(session):
                    self._expire_locked(session)

    def stop(self):
        self._stopped.set()
        with self._lock:
            sessions = tuple(self._sessions.values())
        for session in sessions:
            with session.lock:
                session.changed.notify_all()


class App:
    def __init__(self, fixture, page, *, wait_max=MAX_WAIT_SECONDS, log_requests=True):
        self.fixture = fixture
        self.sessions = Sessions(fixture)
        self.page = page
        self.wait_max = max(0.0, min(float(wait_max), MAX_WAIT_SECONDS))
        self.log_requests = log_requests
        self._sweeper = None
        self._stop = threading.Event()

    def start_sweeper(self, interval=5.0):
        if self._sweeper is not None:
            return

        def loop():
            while not self._stop.wait(interval):
                self.sessions.sweep()

        self._sweeper = threading.Thread(target=loop, name="upload-expiry", daemon=True)
        self._sweeper.start()

    def close(self):
        self._stop.set()
        self.sessions.stop()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "kembar-upload-spike"
    sys_version = ""

    @property
    def app(self):
        return self.server.app

    def log_message(self, fmt, *args):
        # Fixed fields only: never query strings, tokens, headers, bodies or exception text.
        if not self.app.log_requests:
            return
        path = urlsplit(self.path).path if isinstance(self.path, str) else "-"
        print(f"upload-path {self.command} {path}", file=sys.stderr)

    def _origin_ok(self):
        try:
            host = self.headers.get("Host", "")
            parsed = urlsplit("//" + host)
            if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
                return False
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            source = urlsplit(origin)
            return (source.scheme == "http" and source.hostname in ("127.0.0.1", "localhost", "::1")
                    and source.port == parsed.port)
        except ValueError:
            return False

    def _send(self, status, body=b"", content_type="application/json; charset=utf-8",
              headers=None, close=False, length=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body) if length is None else length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in (headers or {}).items():
            self.send_header(name, str(value))
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, payload, *, headers=None, close=False):
        body = json.dumps(payload, sort_keys=True, ensure_ascii=True).encode("utf-8") + b"\n"
        self._send(status, body, headers=headers, close=close)

    def _refuse(self, refused):
        payload = refused.payload if refused.payload is not None else {}
        if refused.code == "not_found":
            payload = {"error": "not_found"}
        else:
            payload = {**payload, "error": refused.code}
            if refused.message:
                payload["message"] = refused.message
        try:
            self._json(refused.status, payload, headers=refused.headers, close=True)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def _guard(self):
        if not self._origin_ok():
            self._json(403, {"error": "request_forbidden"}, close=True)
            return False
        return True

    def _query(self):
        return parse_qs(urlsplit(self.path).query, keep_blank_values=True)

    def _token(self):
        values = self._query().get("token", [])
        return values[0] if len(values) == 1 else None

    def _route(self):
        return urlsplit(self.path).path.rstrip("/") or "/"

    def _read_json(self):
        length = self.headers.get("Content-Length")
        if length is None or not length.isdigit() or int(length) > JSON_LIMIT:
            raise Refused(413, "invalid_request", message="A small JSON body is required.")
        raw = self.rfile.read(int(length))
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise Refused(400, "invalid_request", message="A JSON object is required.")
        if not isinstance(payload, dict):
            raise Refused(400, "invalid_request", message="A JSON object is required.")
        return payload

    # ------------------------------------------------------------ GET and HEAD
    def do_GET(self):
        if not self._guard():
            return
        path = self._route()
        if path in ("/", "/index.html"):
            self._send(200, self.app.page,
                       content_type="text/html; charset=utf-8",
                       headers={"Content-Security-Policy":
                                "default-src 'none'; style-src 'unsafe-inline'; "
                                "script-src 'unsafe-inline'; connect-src 'self'; "
                                "img-src data:; base-uri 'none'; form-action 'none'"})
            return
        try:
            if path.startswith("/api/uploads/"):
                upload_id = path[len("/api/uploads/"):]
                session = self.app.sessions.lookup(upload_id, self._token())
                wait = self._query().get("wait", [])
                if wait and wait[0] in ("1", "true"):
                    payload = self.app.sessions.wait_status(session, self.app.wait_max)
                else:
                    payload = session.to_status()
                self._json(200, payload)
                return
            if path.startswith("/api/objects/"):
                object_id = path[len("/api/objects/"):]
                session, source = self.app.sessions.object_for(object_id, self._token())
                size = source.stat().st_size
                # Same hardening as every other response, plus no-referrer: this URL
                # carries the token, so a later navigation must not leak it.
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(size))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Disposition", 'attachment; filename="raw-footage.bin"')
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Security-Policy", "default-src 'none'; sandbox")
                self.end_headers()
                with source.open("rb") as stream:
                    while True:
                        chunk = stream.read(BODY_CHUNK)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return
            raise Refused(404, "not_found")
        except Refused as refused:
            self._refuse(refused)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_HEAD(self):
        if not self._guard():
            return
        path = self._route()
        if path in ("/", "/index.html"):
            self._send(200, b"", content_type="text/html; charset=utf-8",
                       length=len(self.app.page))
            return
        try:
            if path.startswith("/api/uploads/"):
                upload_id = path[len("/api/uploads/"):]
                session = self.app.sessions.lookup(upload_id, self._token())
                with session.lock:
                    self._send(200, b"", headers={
                        "Upload-Offset": str(session.received),
                        "Upload-Length": str(session.total),
                        "Upload-Status": session.status,
                    })
                return
            if path.startswith("/api/objects/"):
                object_id = path[len("/api/objects/"):]
                session, source = self.app.sessions.object_for(object_id, self._token())
                self._send(200, b"", content_type="application/octet-stream",
                           length=source.stat().st_size)
                return
            raise Refused(404, "not_found")
        except Refused as refused:
            self._refuse(refused)

    # ---------------------------------------------------------------- mutations
    def do_POST(self):
        if not self._guard():
            return
        path = self._route()
        try:
            if path == "/api/uploads":
                payload = self._read_json()
                if set(payload) != {"bytes"}:
                    raise Refused(400, "invalid_request", message="Send only the declared byte length.")
                session, token = self.app.sessions.create(payload["bytes"])
                self._json(201, {"upload_id": session.id, "token": token,
                                 "total": session.total, "expires_at": _iso(session.expires_at)})
                return
            if path.startswith("/api/uploads/") and path.endswith("/complete"):
                upload_id = path[len("/api/uploads/"):-len("/complete")]
                session = self.app.sessions.lookup(upload_id, self._token())
                session, replay = self.app.sessions.complete(session)
                with session.lock:
                    if session.status == PUBLISHED:
                        self._json(200, {"status": PUBLISHED, "received_bytes": session.received,
                                         "object_id": session.object_id,
                                         "validation": session.validation,
                                         "sha256": session.sha256, "replay": replay})
                    else:
                        self._json(422, {"status": session.status,
                                         "received_bytes": session.received,
                                         "object_id": None,
                                         "validation": session.validation,
                                         "error": session.reason,
                                         "message": session.guidance})
                return
            if path.startswith("/api/uploads/") and path.endswith("/cancel"):
                upload_id = path[len("/api/uploads/"):-len("/cancel")]
                session = self.app.sessions.lookup(upload_id, self._token())
                session = self.app.sessions.cancel(session)
                with session.lock:
                    self._json(200, session.to_status())
                return
            raise Refused(404, "not_found")
        except Refused as refused:
            self._refuse(refused)
        except Exception:
            try:
                self._json(500, {"error": "server_error"}, close=True)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

    def do_PUT(self):
        if not self._guard():
            return
        path = self._route()
        try:
            if not path.startswith("/api/uploads/"):
                raise Refused(404, "not_found")
            upload_id = path[len("/api/uploads/"):]
            session = self.app.sessions.lookup(upload_id, self._token())
            content_range = self.headers.get("Content-Range")
            if content_range is None:
                raise Refused(400, "invalid_request",
                              message="Send Content-Range: bytes start-end/total.")
            match = re.fullmatch(r"bytes\s+(\d+)-(\d+)/(\*|\d+)", content_range.strip())
            if match is None:
                raise Refused(400, "invalid_request", message="A valid Content-Range is required.")
            start, end = int(match.group(1)), int(match.group(2))
            total = None if match.group(3) == "*" else int(match.group(3))
            # Fixed numbers only, so an acceptance run can prove where it resumed.
            if self.app.log_requests:
                print(f"upload-path PUT range={start}-{end}", file=sys.stderr, flush=True)
            length = self.headers.get("Content-Length")
            if length is None or not length.isdigit():
                raise Refused(400, "invalid_request", message="A request body length is required.")
            self.connection.settimeout(READ_TIMEOUT_SECONDS)
            session = self.app.sessions.append(session, start, end, total, int(length),
                                               self.rfile.read)
            with session.lock:
                payload = {"status": session.status, "offset": session.received,
                           "complete": session.received == session.total}
            self._json(200, payload, headers={"Upload-Offset": str(session.received)})
        except FaultDrop:
            self.close_connection = True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        except Refused as refused:
            self._refuse(refused)
        except (BrokenPipeError, ConnectionResetError, socket.timeout, OSError):
            try:
                self._json(400, {"error": "incomplete_body"}, close=True)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

    def do_DELETE(self):
        self._json(405, {"error": "method_not_allowed"}, close=True)

    def do_OPTIONS(self):
        self._json(405, {"error": "method_not_allowed"}, close=True)


class UploadServer:
    """Loopback-only HTTP server around one fixture and its session transport."""

    def __init__(self, fixture, page, *, host="127.0.0.1", port=0,
                 wait_max=MAX_WAIT_SECONDS, sweep_interval=5.0, log_requests=True,
                 fault_drop_at=None):
        if host not in ("127.0.0.1",):
            raise ValueError("the upload spike binds IPv4 loopback only")
        self.app = App(fixture, page, wait_max=wait_max, log_requests=log_requests)
        # The transport owns the transfer loop, so the hook lives there; the App copy
        # exists only so a caller can see whether the hook is armed.
        self.app.fault_drop_at = fault_drop_at
        self.app.sessions.fault_drop_at = fault_drop_at
        self.httpd = ThreadingHTTPServer((host, port), Handler)
        self.httpd.daemon_threads = True
        self.httpd.app = self.app
        self.host, self.port = self.httpd.server_address[:2]
        self._thread = None
        self.app.start_sweeper(sweep_interval)

    @property
    def url(self):
        return f"http://{self.host}:{self.port}/"

    def start(self):
        self._thread = threading.Thread(target=self.httpd.serve_forever,
                                        name="upload-path", daemon=True)
        self._thread.start()
        return self

    def serve_forever(self):
        try:
            self.httpd.serve_forever()
        finally:
            self.close()

    def close(self):
        # shutdown() blocks until serve_forever() returns, so never call it for a
        # server that was constructed but not started.
        if self._thread is not None:
            try:
                self.httpd.shutdown()
            except Exception:
                pass
        self._thread = None
        try:
            self.httpd.server_close()
        except Exception:
            pass
        self.app.close()

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.close()


def _page_bytes(path):
    page = Path(path).read_bytes()
    if not page:
        raise ValueError("the upload page is empty")
    return page


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", required=True,
                        help="exclusive private directory outside Git for staged and published bytes")
    parser.add_argument("--port", type=int, default=0, help="loopback port (0 chooses one)")
    parser.add_argument("--ttl-minutes", type=float, default=DEFAULT_TTL.total_seconds() / 60,
                        help="upload session lifetime in minutes")
    parser.add_argument("--page", default=str(Path(__file__).with_name("page.html")))
    parser.add_argument("--fault-drop-at", type=int, default=None,
                        help="TEST ONLY: drop the first transfer once this many bytes arrived")
    args = parser.parse_args(argv)
    if not args.ttl_minutes > 0:
        parser.error("--ttl-minutes must be positive")
    try:
        fixture = build_fixture(args.private_root, ttl=timedelta(minutes=args.ttl_minutes))
        page = _page_bytes(args.page)
        if args.fault_drop_at is not None and not 0 < args.fault_drop_at < MAX_BYTES:
            parser.error("--fault-drop-at must be between 1 and the raw limit")
        server = UploadServer(fixture, page, port=args.port, fault_drop_at=args.fault_drop_at)
    except (OSError, ValueError) as exc:
        print(f"upload path: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"url": server.url, "max_bytes": MAX_BYTES,
                      "media_policy": {"containers": list(SPIKE_MEDIA.containers),
                                       "video_codecs": list(SPIKE_MEDIA.video_codecs),
                                       "audio_codecs": list(SPIKE_MEDIA.audio_codecs),
                                       "require_audio": SPIKE_MEDIA.require_audio},
                      "scope": "Local qualification only; no provider or deployment selected."}))
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
