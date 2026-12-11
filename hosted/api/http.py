"""Stdlib HTTP adapter for the hosted application. Loopback development/staging only.

    python3 -m hosted.api.http serve --host 127.0.0.1 --port 8787

The adapter does four things and nothing else: it maps a documented route to an `Application`
operation, resolves the session cookie to a trusted `Principal`, enforces same-origin JSON requests,
and sets conservative response headers. It does not evaluate entitlements, admission or ownership;
those stay in the callable cores.

Security boundaries are explicit and narrow:

* Session cookies are `HttpOnly`, `SameSite=Lax`, and `Secure` when the configured origin is https.
* A POST must carry an `Origin` equal to this server's origin and a JSON content type. There is no
  token in a URL except the one-time sign-in link fragment, which the browser never sends to the
  server.
* Request logging records the method and path only: no query string, header, body, token or address.
* Unexpected exceptions return a generic error and record nothing but the exception type.

This is not production infrastructure: TLS, a reverse proxy, rate limits, durable multi-process
locking, and real mail delivery remain open (LAUNCH-03/D-04, D-02).
"""
from __future__ import annotations

import argparse
import hmac
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from ..config import Config, ConfigError
from ..private_references import MAX_REFERENCE_BYTES
from ..style_analysis import CaptionGuidance, PacingGuidance
from ..uploads import MAX_BYTES
from ..web import PAGES, asset, render
from .app import Application, ApiError, BRAND_ASSETS, Composition, SESSION_COOKIE

JSON_LIMIT = 16 * 1024
MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}
CSP = ("default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; "
       "img-src 'self' data:; media-src 'self'; font-src 'self'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'none'")
ASSET_NAMES = ("app.css", "app.js", "fonts/archivo-latin.woff2")
PROJECT_ROUTE = re.compile(r"^/work/([0-9a-f]{32})$")
EDITOR_ROUTE = re.compile(r"^/work/([0-9a-f]{32})/editor$")
DELETE_PREVIEW = re.compile(r"^/api/work/([0-9a-f]{32})/delete-preview$")
DELETE_PROJECT = re.compile(r"^/api/work/([0-9a-f]{32})/delete$")
CUT_STATUS = re.compile(r"^/api/work/([0-9a-f]{32})/cut$")
CUT_REQUEST = re.compile(r"^/api/work/([0-9a-f]{32})/cut/(start|corrections|batch|approve|styling-eligibility)$")
CUT_MEDIA = re.compile(r"^/api/work/([0-9a-f]{32})/cut/([0-9a-f]{32})/(video|captions)$")
CUT_BODY_FIELDS = {"start": set(), "corrections": {"revision", "text"},
                   "approve": {"revision"}, "styling-eligibility": {"revision"},
                   "batch": {"revision", "selection"}}
DRAFT_HISTORY = re.compile(r"^/api/work/([0-9a-f]{32})/(cut|edit)/history$")
EDIT_TIMELINE = re.compile(r"^/api/work/([0-9a-f]{32})/edit/([0-9a-f]{32})/timeline$")
EDIT_COMPOSITION = re.compile(r"^/api/work/([0-9a-f]{32})/edit/([0-9a-f]{32})/composition$")
EDIT_COMPOSITION_MEDIA = re.compile(EDIT_COMPOSITION.pattern[:-1] + r"/media/([^?]+)$")
PLAYER_BUNDLE = re.compile(r"^/assets/editor-player/(live\.js|chunks/[\w-]+\.js)$")
PLAYER_FONT = re.compile(r"^/assets/editor-fonts/(s/[a-z0-9]+/v[0-9]+/[\w-]+\.(woff2|woff|ttf|otf))$")
SOUND_SAMPLE = re.compile(r"^/assets/editor-sounds/([a-z-]{2,16})\.wav$")
EDIT_OVERLAY = re.compile(r"^/api/work/([0-9a-f]{32})/edit/overlay$")
EDIT_OPTIONS = re.compile(r"^/api/work/([0-9a-f]{32})/edit/options$")
MASTER = re.compile(r"^/api/work/([0-9a-f]{32})/master$")
MASTER_DOWNLOAD = re.compile(r"^/api/work/([0-9a-f]{32})/master/([0-9a-f]{32})/(video|export)$")
EDIT_STATUS = re.compile(r"^/api/work/([0-9a-f]{32})/edit$")
EDIT_START = re.compile(r"^/api/work/([0-9a-f]{32})/edit/start$")
EDIT_REVISE = re.compile(r"^/api/work/([0-9a-f]{32})/edit/revise$")
EDIT_APPROVAL = re.compile(r"^/api/work/([0-9a-f]{32})/edit/(approve|learning-prerequisite|master-prerequisite|stills-approve|stills-reject)$")
STILLS_SHEET = re.compile(r"^/api/work/([0-9a-f]{32})/edit/stills/sheet$")
EDIT_MEDIA = re.compile(r"^/api/work/([0-9a-f]{32})/edit/([0-9a-f]{32})/video$")
EDIT_BODY_FIELDS = {"start": {"revision"}, "revise": {"revision", "text", "consent"}}
LEARNING_STATUS = re.compile(r"^/api/work/([0-9a-f]{32})/learning$")
LEARNING_COMMAND = re.compile(r"^/api/work/([0-9a-f]{32})/learning/(request|retry)$")
TASTE = re.compile(r"^/api/work/([0-9a-f]{32})/learning/preferences(?:/(save|forget))?$")
SOURCE_UPLOAD = re.compile(r"^/api/work/([0-9a-f]{32})/source$")
STYLE_PIN = re.compile(r"^/api/work/([0-9a-f]{32})/style$")
STYLE_BODY_FIELDS = {"style_id", "version", "instructions"}
STYLE_BUILTIN = re.compile(r"^/api/styles/builtins/([a-z0-9][a-z0-9-]{0,63})$")
STYLE_DRAFTS = re.compile(r"^/api/styles/drafts$")
STYLE_DRAFT = re.compile(r"^/api/styles/drafts/([0-9a-f]{32})$")
STYLE_DRAFT_COMMAND = re.compile(r"^/api/styles/drafts/([0-9a-f]{32})/(approve|save|correct|cancel)$")
STYLE_DRAFT_FIELDS = {"traits", "instructions", "reference_ids"}


class Refused(Exception):
    def __init__(self, status, code, message="", *, headers=None):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers or {}


class BoundedBody:
    """Read exactly the declared request length; never wait for bytes beyond it."""

    def __init__(self, stream, length):
        self.stream, self.remaining = stream, length

    def read(self, size=-1):
        if self.remaining <= 0:
            return b""
        if not isinstance(size, int) or size < 0:
            size = self.remaining
        chunk = self.stream.read(min(size, self.remaining))
        self.remaining -= len(chunk)
        return chunk



class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "kembar-hosted-shell"
    sys_version = ""

    @property
    def app(self):
        return self.server.app

    def log_message(self, fmt, *args):
        # Method and path only: never query strings, headers, tokens, addresses or bodies.
        path = urlsplit(self.path).path if isinstance(self.path, str) else "-"
        print(f"kembar {self.command} {path}", file=sys.stderr)

    # ------------------------------------------------------------------ helpers
    def _send(self, status, body=b"", *, content_type="application/octet-stream", headers=None,
              length=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body) if length is None else length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        for name, value in (headers or {}).items():
            self.send_header(name, str(value))
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, payload, headers=None):
        body = json.dumps(payload, sort_keys=True, ensure_ascii=True).encode("utf-8") + b"\n"
        self._send(status, body, content_type="application/json; charset=utf-8", headers=headers)

    def _html(self, page, *, status=200):
        body = render(page, signed_in=self._principal() is not None).encode("utf-8")
        self._send(status, body, content_type="text/html; charset=utf-8")

    def _redirect(self, location, headers=None):
        self._send(303, b"", headers={"Location": location, **(headers or {})})

    def _error(self, error):
        payload = {"error": error.code}
        if error.message:
            payload["message"] = error.message
        self._json(error.status, payload, headers=error.headers)

    def _host_allowed(self):
        host = self.headers.get("Host", "")
        return host in self.server.allowed_hosts

    def _origin_ok(self):
        expected = self.app.origin
        if not expected:
            return False
        return self.headers.get("Origin") == expected

    def _cookie(self):
        header = self.headers.get("Cookie")
        if not header:
            return None
        for part in header.split(";"):
            name, separator, value = part.strip().partition("=")
            if separator and name == SESSION_COOKIE:
                return value
        return None

    def _principal(self):
        return self.app.principal_for(self._cookie())

    def _read_json(self):
        content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if content_type != "application/json":
            raise Refused(415, "invalid_request", "A JSON request is required.")
        length = self.headers.get("Content-Length")
        if length is None or not length.isdigit():
            raise Refused(411, "invalid_request", "A request length is required.")
        try:
            length = int(length)
        except ValueError:
            raise Refused(400, "invalid_request", "A valid request length is required.") from None
        if length > JSON_LIMIT:
            raise Refused(413, "invalid_request", "That request is too large.")
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise Refused(400, "invalid_request", "A JSON object is required.") from None
        if not isinstance(payload, dict):
            raise Refused(400, "invalid_request", "A JSON object is required.")
        return payload

    def _session_cookie(self, session_id):
        tail = "; Path=/; HttpOnly; SameSite=Lax" + ("; Secure" if self.app.config.secure_cookies else "")
        return f"{SESSION_COOKIE}={session_id}{tail}"

    def _expired_cookie(self):
        tail = "; Path=/; Max-Age=0; HttpOnly; SameSite=Lax" + (
            "; Secure" if self.app.config.secure_cookies else "")
        return f"{SESSION_COOKIE}={tail}"

    def _require_principal(self):
        principal = self._principal()
        if principal is None:
            raise Refused(401, "not_signed_in", "Sign in to continue.")
        return principal

    def _content_length(self, limit=MAX_BYTES):
        value = self.headers.get("Content-Length")
        if value is None or not value.isdigit():
            raise Refused(411, "invalid_request", "A request length is required.")
        length = int(value)
        if length == 0:
            raise Refused(400, "invalid_request", "Choose a non-empty footage file.")
        if length > limit:
            raise Refused(413, "invalid_request", "That file is too large.")
        return length

    def _upload_source(self, project_id):
        # The body is binary, not JSON, and may be refused before it is read: never reuse
        # this connection for another request.
        self.close_connection = True
        principal = self._require_principal()
        length = self._content_length()
        self._json(200, self.app.upload_source(principal, project_id, length, BoundedBody(self.rfile, length)))

    def _upload_reference(self):
        self.close_connection = True
        principal = self._require_principal()
        length = self._content_length(MAX_REFERENCE_BYTES)
        self._json(200, self.app.intake_reference(principal, length, BoundedBody(self.rfile, length)))

    def _readiness_allowed(self):
        token = self.app.config.readiness_token
        if token is None:
            return True
        header = self.headers.get("Authorization", "")
        scheme, _, presented = header.partition(" ")
        return (scheme.lower() == "bearer"
                and hmac.compare_digest(presented.strip().encode("utf-8"), token.encode("utf-8")))

    def _cut_video(self, stream, size, download_name=None, content_type="video/mp4"):
        with stream:
            start, end, status = 0, size - 1, 200
            headers = {"Accept-Ranges": "bytes", "Cross-Origin-Resource-Policy": "same-origin"}
            if download_name:
                headers["Content-Disposition"] = f'attachment; filename="{download_name}"'
            if (value := self.headers.get("Range")) is not None:
                match = re.fullmatch(r"bytes=([0-9]{0,19})-([0-9]{0,19})", value)
                if match:
                    if match[1]:
                        start = int(match[1])
                        if match[2]:
                            end = min(end, int(match[2]))
                    elif match[2]:
                        start = max(0, size - int(match[2]))
                if not match or not any(match.groups()) or start > end:
                    raise Refused(416, "invalid_range", headers={"Content-Range": f"bytes */{size}"})
                status = 206
                headers["Content-Range"] = f"bytes {start}-{end}/{size}"
            remaining = end - start + 1
            self._send(status, content_type=content_type, headers=headers, length=remaining)
            if self.command == "HEAD":
                return
            stream.seek(start)
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    self.close_connection = True
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    # --------------------------------------------------------------------- GET
    def do_HEAD(self):
        path = urlsplit(self.path).path
        if (CUT_MEDIA.fullmatch(path) or EDIT_MEDIA.fullmatch(path) or MASTER_DOWNLOAD.fullmatch(path)
                or EDIT_COMPOSITION_MEDIA.fullmatch(path)):
            self.do_GET()
        else:
            self._error(Refused(404, "not_found"))

    def do_GET(self):
        if not self._host_allowed():
            self._error(Refused(403, "request_forbidden", "This host is not allowed."))
            return
        path = urlsplit(self.path).path
        try:
            if path == "/":
                self._redirect("/work" if self._principal() is not None else "/access")
                return
            if path in ("/access", "/work", "/references"):
                page = {"/access": "access", "/work": "work", "/references": "references"}[path]
                if page != "access" and self._principal() is None:
                    self._redirect("/access")
                    return
                self._html(page)
                return
            if PROJECT_ROUTE.match(path):
                if self._principal() is None:
                    self._redirect("/access")
                    return
                self._html("project")
                return
            if match := EDITOR_ROUTE.fullmatch(path):
                principal = self._principal()
                if principal is None:
                    self._redirect("/access")
                    return
                self.app.open_project(principal, match[1])
                self._html("editor")
                return
            if match := PLAYER_BUNDLE.fullmatch(path):
                from ..editor_preview import player_bundle
                try:
                    body = player_bundle(match[1])
                except OSError:
                    raise Refused(404, "not_found") from None
                self._send(200, body, content_type=MIME[".js"])
                return
            if match := PLAYER_FONT.fullmatch(path):
                self._require_principal()
                from ..editor_preview import player_font
                try:
                    body = player_font(match[1])
                except FileNotFoundError:
                    raise Refused(404, "not_found") from None
                self._send(200, body, content_type="font/" + match[2])
                return
            if match := SOUND_SAMPLE.fullmatch(path):
                self._require_principal()
                from ..editor_options import sound_sample
                from ..edits import EditError
                try:
                    body = sound_sample(match[1])
                except EditError:
                    raise Refused(404, "not_found") from None
                self._send(200, body, content_type="audio/wav")
                return
            if path.startswith("/assets/"):
                name = path[len("/assets/"):]
                if name not in ASSET_NAMES:
                    raise Refused(404, "not_found")
                suffix = "." + name.rsplit(".", 1)[-1]
                self._send(200, asset(name), content_type=MIME[suffix])
                return
            if path.startswith("/brand/"):
                name = path[len("/brand/"):]
                if name not in BRAND_ASSETS:
                    raise Refused(404, "not_found")
                brand = self.server.brand_root / name
                if not brand.is_file():
                    raise Refused(404, "not_found")
                self._send(200, brand.read_bytes(), content_type=MIME[".svg"])
                return
            if path == "/api/health":
                self._json(200, {"status": "ok", "service": "kembar-hosted-shell"})
                return
            if path == "/api/readiness":
                if not self._readiness_allowed():
                    raise Refused(401, "not_authorized")
                self._json(200, self.app.readiness())
                return
            if path == "/api/session":
                self._json(200, self.app.session_state(self._principal()))
                return
            if path in ("/api/work", "/api/references"):
                if path == "/api/references":
                    self._require_principal()
                    self._json(200, self.app.references())
                    return
                principal = self._require_principal()
                self._json(200, self.app.saved_work(principal))
                return
            if path == "/api/styles":
                self._json(200, self.app.saved_styles(self._require_principal()))
                return
            if match := STYLE_DRAFT.fullmatch(path):
                self._json(200, self.app.style_draft(self._require_principal(), match[1]))
                return
            if match := CUT_STATUS.fullmatch(path):
                self._json(200, self.app.cut(self._require_principal(), match[1], "status"))
                return
            if match := EDIT_STATUS.fullmatch(path):
                self._json(200, self.app.edit(self._require_principal(), match[1], "status"))
                return
            if (match := TASTE.fullmatch(path)) and match[2] is None:
                self._json(200, self.app.learning(self._require_principal(), match[1], "preferences"))
                return
            if match := LEARNING_STATUS.fullmatch(path):
                self._json(200, self.app.learning(self._require_principal(), match[1], "status"))
                return
            if match := STILLS_SHEET.fullmatch(path):
                principal = self._require_principal()
                try:
                    query = parse_qs(urlsplit(self.path).query, max_num_fields=8)
                except ValueError:
                    raise Refused(404, "not_found") from None
                job_ids, grants = query.get("job", []), query.get("playback", [])
                if len(job_ids) != 1 or len(grants) != 1 or not re.fullmatch(r"[0-9a-f]{32}", job_ids[0]):
                    raise Refused(404, "not_found")
                stream, size = self.app.stills_sheet(principal, match[1], job_ids[0], grants[0])
                with stream:
                    self._send(200, stream.read(), content_type="image/png",
                               headers={"Cross-Origin-Resource-Policy": "same-origin"})
                return
            if match := DRAFT_HISTORY.fullmatch(path):
                principal = self._require_principal()
                try:
                    before = parse_qs(urlsplit(self.path).query, max_num_fields=8).get("before", [])
                except ValueError:
                    raise Refused(400, "invalid_request") from None
                if len(before) > 1 or (before and not re.fullmatch(r"[0-9a-f]{32}", before[0])):
                    raise Refused(400, "invalid_request")
                command = self.app.cut if match[2] == "cut" else self.app.edit
                self._json(200, command(principal, match[1], "history", before=before[0] if before else None))
                return
            if match := EDIT_TIMELINE.fullmatch(path):
                self._json(200, self.app.edit(self._require_principal(), match[1], "timeline", revision=match[2]))
                return
            if match := EDIT_COMPOSITION.fullmatch(path):
                self._json(200, self.app.edit(self._require_principal(), match[1], "composition",
                                              revision=match[2]))
                return
            if match := EDIT_COMPOSITION_MEDIA.fullmatch(path):
                stream, size, kind = self.app.edit(self._require_principal(), match[1], "composition",
                                                  revision=match[2], asset_name=unquote(match[3]))
                self._cut_video(stream, size, content_type=kind)
                return
            if match := MASTER.fullmatch(path):
                self._json(200, self.app.master(self._require_principal(), match[1], "status"))
                return
            if match := MASTER_DOWNLOAD.fullmatch(path):
                principal = self._require_principal()
                if match[3] == "export":
                    data = self.app.master(principal, match[1], "export", job_id=match[2])
                    self._send(200, data, content_type="application/zip",
                               headers={"Content-Disposition": f'attachment; filename="kembar-edit-{match[2][:8]}.zip"'})
                else:
                    media = self.app.master(principal, match[1], "download", job_id=match[2])
                    self._cut_video(*media, download_name=f"kembar-master-{match[2][:8]}.mp4")
                return
            if match := EDIT_MEDIA.fullmatch(path):
                principal = self._require_principal()
                try:
                    query = parse_qs(urlsplit(self.path).query, max_num_fields=8)
                except ValueError:
                    raise Refused(404, "not_found") from None
                grant = query.get("playback", [])
                download = query.get("download", [])
                if len(grant) != 1 or len(download) > 1 or (download and download != ["1"]):
                    raise Refused(404, "not_found")
                media = self.app.edit(principal, match[1], "video", revision=match[2], playback=grant[0])
                name = f"kembar-edit-{match[2][:8]}.mp4" if download else None
                self._cut_video(*media, download_name=name)
                return
            if match := CUT_MEDIA.fullmatch(path):
                principal = self._require_principal()
                try:
                    grant = parse_qs(urlsplit(self.path).query, max_num_fields=8).get("playback", [])
                except ValueError:
                    raise Refused(404, "not_found") from None
                if len(grant) != 1:
                    raise Refused(404, "not_found")
                media = self.app.cut(principal, match[1], match[3], revision=match[2], playback=grant[0])
                if match[3] == "video":
                    self._cut_video(*media)
                else:
                    self._send(200, media.encode("utf-8"), content_type="text/vtt; charset=utf-8",
                               headers={"Cross-Origin-Resource-Policy": "same-origin"})
                return
            match = re.match(r"^/api/work/([0-9a-f]{32})$", path)
            if match:
                principal = self._require_principal()
                self._json(200, self.app.open_project(principal, match.group(1)))
                return
            raise Refused(404, "not_found")
        except ApiError as error:
            self._json(error.status, error.to_dict())
        except Refused as refused:
            self._error(refused)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as error:  # noqa: BLE001 - never leak request data or a traceback
            print(f"kembar error {type(error).__name__}", file=sys.stderr)
            self._json(500, {"error": "server_error", "message": "The request could not be completed."})

    # -------------------------------------------------------------------- POST
    def do_POST(self):
        # Several refusals below happen before consuming a request body. In that case, never
        # reuse the stream: unread request bytes cannot become the next request.
        if not self._host_allowed():
            self.close_connection = True
            self._error(Refused(403, "request_forbidden", "This host is not allowed."))
            return
        path = urlsplit(self.path).path
        try:
            if not self._origin_ok():
                raise Refused(403, "request_forbidden", "This request is not from the application.")
            if match := SOURCE_UPLOAD.fullmatch(path):
                self._upload_source(match[1])
                return
            if path == "/api/references":
                self._upload_reference()
                return
            payload = self._read_json()
            if path == "/api/access/request":
                self._json(200, self.app.request_link(payload.get("email")))
                return
            if path == "/api/access/verify":
                principal = self.app.verify(payload.get("token"))
                self._json(200, {"authenticated": True},
                           headers={"Set-Cookie": self._session_cookie(principal.session)})
                return
            if path == "/api/access/signout":
                self.app.sign_out(self._cookie())
                self._json(200, {"authenticated": False},
                           headers={"Set-Cookie": self._expired_cookie()})
                return
            if path == "/api/work":
                principal = self._require_principal()
                self._json(200, self.app.claim(principal, payload.get("command")))
                return
            if match := STYLE_BUILTIN.fullmatch(path):
                principal = self._require_principal()
                if payload != {}:
                    raise Refused(400, "invalid_request",
                                  "Send an empty request to add a built-in style.")
                self._json(200, self.app.add_builtin_style(principal, match[1]))
                return
            if match := STYLE_PIN.fullmatch(path):
                principal = self._require_principal()
                if (not {"style_id", "version"} <= set(payload) <= STYLE_BODY_FIELDS
                        or any(type(payload[name]) is not str for name in ("style_id", "version"))
                        or ("instructions" in payload and type(payload["instructions"]) is not str)):
                    raise Refused(400, "invalid_request",
                                  "Send only the style id, version and optional instructions.")
                self._json(200, self.app.select_style(
                    principal, match[1], style_id=payload["style_id"],
                    version=payload["version"], instructions=payload.get("instructions")))
                return
            if STYLE_DRAFTS.fullmatch(path):
                principal = self._require_principal()
                if set(payload) != STYLE_DRAFT_FIELDS:
                    raise Refused(400, "invalid_request",
                                  "Send the traits, the instructions and the reference ids.")
                self._json(200, self.app.submit_style_draft(
                    principal, traits=payload.get("traits"),
                    instructions=payload.get("instructions"),
                    reference_ids=payload.get("reference_ids")))
                return
            if match := STYLE_DRAFT_COMMAND.fullmatch(path):
                principal = self._require_principal()
                action = match[2]
                if action == "cancel":
                    if payload != {}:
                        raise Refused(400, "invalid_request",
                                      "Send an empty request to cancel the analysis.")
                    self._json(200, self.app.cancel_style_draft(principal, match[1]))
                    return
                if action == "correct":
                    if (not {"version"} <= set(payload) <= {"version", "captions", "pacing"}
                            or type(payload["version"]) is not str
                            or not any(payload.get(name) is not None for name in ("captions", "pacing"))):
                        raise Refused(400, "invalid_request",
                                      "Send the exact proposal version and adjusted caption or pacing settings.")
                    captions = pacing = None
                    if payload.get("captions") is not None:
                        cap = payload["captions"]
                        if type(cap) is not dict or set(cap) != {"present", "y_pct", "size_pct",
                                                                 "words_per_caption", "lines", "case"}:
                            raise Refused(400, "invalid_request",
                                          "Provide adjusted caption or pacing settings.")
                        try:
                            captions = CaptionGuidance(cap["present"], cap["y_pct"], cap["size_pct"],
                                                       cap["words_per_caption"], cap["lines"], cap["case"])
                        except (ValueError, TypeError):
                            raise Refused(400, "invalid_request",
                                          "Provide adjusted caption or pacing settings.") from None
                    if payload.get("pacing") is not None:
                        pac = payload["pacing"]
                        if type(pac) is not dict or set(pac) != {"cuts_per_min"}:
                            raise Refused(400, "invalid_request",
                                          "Provide adjusted caption or pacing settings.")
                        try:
                            pacing = PacingGuidance(pac["cuts_per_min"])
                        except (ValueError, TypeError):
                            raise Refused(400, "invalid_request",
                                          "Provide adjusted caption or pacing settings.") from None
                    self._json(200, self.app.correct_style_draft(
                        principal, match[1], version=payload["version"], captions=captions, pacing=pacing))
                    return
                fields = {"version"} if action == "approve" else {"version", "name"}
                if (set(payload) != fields
                        or any(type(payload[name]) is not str for name in fields)):
                    raise Refused(400, "invalid_request",
                                  "Send only the exact proposal version" +
                                  ("" if action == "approve" else " and a style name") + ".")
                if action == "approve":
                    self._json(200, self.app.approve_style_draft(principal, match[1], payload["version"]))
                else:
                    self._json(200, self.app.save_style_draft(
                        principal, match[1], payload["version"], payload["name"]))
                return
            if match := CUT_REQUEST.fullmatch(path):
                principal = self._require_principal()
                project, action = match.groups()
                if set(payload) != CUT_BODY_FIELDS[action]:
                    raise Refused(400, "invalid_request", "Send only the fields for this cut request.")
                answer = self.app.cut(principal, project, action,
                                      revision=payload.get("revision"), text=payload.get("text"),
                                      selection=payload.get("selection"))
                status = 202 if "outcome" in answer and answer["outcome"] == "queued" else 200
                self._json(status, answer)
                return
            if match := EDIT_OPTIONS.fullmatch(path):
                principal = self._require_principal()
                if (set(payload) != {"revision", "option", "values"}
                        or type(payload["option"]) is not str or type(payload["values"]) is not dict):
                    raise Refused(400, "invalid_request", "Send the revision and its editor settings.")
                answer = self.app.edit(principal, match[1], "options", **payload)
                self._json(202 if answer["outcome"] == "queued" else 200, answer)
                return
            if match := EDIT_OVERLAY.fullmatch(path):
                principal = self._require_principal()
                if set(payload) == {"revision", "changes"}:
                    answer = self.app.edit(principal, match[1], "overlay_batch", **payload)
                    self._json(202 if answer["outcome"] == "queued" else 200, answer)
                    return
                fields = {"revision", "index", "width", "top"}
                if set(payload) not in (fields, fields | {"start", "end"}):
                    raise Refused(400, "invalid_request", "Send the overlay size and position with both times or neither.")
                timing = (payload.pop("start"), payload.pop("end")) if "start" in payload else None
                answer = self.app.edit(principal, match[1], "overlay", timing=timing, **payload)
                self._json(202 if answer["outcome"] == "queued" else 200, answer)
                return
            if match := MASTER.fullmatch(path):
                principal = self._require_principal()
                if set(payload) != {"revision"}:
                    raise Refused(400, "invalid_request", "Send only the approved edit revision.")
                result = self.app.master(principal, match[1], "start", revision=payload["revision"])
                self._json(200 if result["replayed"] else 202, result)
                return
            if match := EDIT_START.fullmatch(path):
                principal = self._require_principal()
                visual_consent = payload.get("visual_consent", False)
                visual_endpoint = payload.get("visual_endpoint")
                if (set(payload) - {"visual_consent", "visual_endpoint"} != EDIT_BODY_FIELDS["start"]
                        or type(visual_consent) is not bool
                        or (visual_consent and (not isinstance(visual_endpoint, str) or not visual_endpoint))
                        or (not visual_consent and "visual_endpoint" in payload)):
                    raise Refused(400, "invalid_request", "Send the cut revision and an optional visual consent choice.")
                answer = self.app.edit(principal, match[1], "start", revision=payload.get("revision"),
                                       consent=visual_consent, visual_endpoint=visual_endpoint)
                status = 202 if answer["outcome"] == "queued" else 200
                self._json(status, answer)
                return
            if (match := TASTE.fullmatch(path)) and match[2] is not None:
                principal = self._require_principal()
                fields = ({"proposal_id", "base_version", "preference_scope", "settings"}
                          if match[2] == "save" else {"preference_id"})
                if set(payload) != fields:
                    raise Refused(400, "invalid_request", "Send only the fields for this preference request.")
                self._json(200, self.app.learning(principal, match[1], match[2], **payload))
                return
            if match := LEARNING_COMMAND.fullmatch(path):
                principal = self._require_principal()
                fields = {"revision", "analysis_id"} if match[2] == "retry" else {"revision"}
                if set(payload) != fields or any(type(payload[k]) is not str for k in fields):
                    raise Refused(400, "invalid_request", "Send only the exact edit and learning review identity.")
                answer = self.app.learning(principal, match[1], match[2], **payload)
                self._json(202 if answer["state"] == "queued" and not answer["replayed"] else 200, answer)
                return
            if match := EDIT_APPROVAL.fullmatch(path):
                principal = self._require_principal()
                if set(payload) != {"revision"} or type(payload["revision"]) is not str:
                    raise Refused(400, "invalid_request", "Send only the exact edit revision.")
                self._json(200, self.app.edit(principal, match[1], match[2], revision=payload["revision"]))
                return
            if match := EDIT_REVISE.fullmatch(path):
                principal = self._require_principal()
                if set(payload) != EDIT_BODY_FIELDS["revise"]:
                    raise Refused(400, "invalid_request", "Send only the revision, the request and your consent.")
                answer = self.app.edit(principal, match[1], "revise", revision=payload.get("revision"),
                                       text=payload.get("text"), consent=payload.get("consent"))
                status = 202 if answer["outcome"] == "queued" else 200
                self._json(status, answer)
                return
            match = DELETE_PREVIEW.match(path)
            if match:
                principal = self._require_principal()
                self._json(200, self.app.delete_preview(principal, match.group(1)))
                return
            match = DELETE_PROJECT.match(path)
            if match:
                principal = self._require_principal()
                self._json(200, self.app.delete_project(
                    principal, match.group(1), payload.get("contents"), payload.get("token")))
                return
            raise Refused(404, "not_found")
        except ApiError as error:
            self._json(error.status, error.to_dict())
        except Refused as refused:
            self.close_connection = True
            self._error(refused)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as error:  # noqa: BLE001
            print(f"kembar error {type(error).__name__}", file=sys.stderr)
            self._json(500, {"error": "server_error", "message": "The request could not be completed."})

    def do_PUT(self):
        self._error(Refused(405, "method_not_allowed", "This route accepts GET or POST."))

    do_DELETE = do_PUT
    do_PATCH = do_PUT


class KembarServer:
    """A bound loopback server around one composed application."""

    def __init__(self, composition, *, host="127.0.0.1", port=0):
        self.composition = composition
        self.application = Application(composition)
        self.application.origin = composition.config.origin
        self._httpd = ThreadingHTTPServer((host, port), Handler)
        self._httpd.daemon_threads = True
        self._httpd.app = self.application
        self._httpd.brand_root = (PAGES.parents[2] / "brand")
        self._started = False
        actual_host, actual_port = self._httpd.server_address[:2]
        if self.application.origin is None:
            display = "127.0.0.1" if actual_host in ("0.0.0.0", "::") else actual_host
            self.application.origin = f"http://{display}:{actual_port}"
        origin = urlsplit(self.application.origin)
        allowed = {f"{origin.hostname}:{actual_port}"}
        allowed.update({f"127.0.0.1:{actual_port}", f"localhost:{actual_port}", f"[::1]:{actual_port}"})
        if origin.netloc:
            allowed.add(origin.netloc)
        self._httpd.allowed_hosts = frozenset(allowed)

    @property
    def url(self):
        return self.application.origin

    def start(self):
        import threading
        self._thread = threading.Thread(target=self._httpd.serve_forever, name="kembar-http", daemon=True)
        self._thread.start()
        self._started = True
        return self

    def serve_forever(self):
        self._httpd.serve_forever()

    def close(self):
        if self._started:
            self._httpd.shutdown()
            self._started = False
        self._httpd.server_close()
        self.composition.close()

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m hosted.api.http")
    parser.add_argument("command", choices=("serve", "readiness"), nargs="?", default="serve")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args(argv)
    try:
        config = Config.from_env()
    except ConfigError as error:
        print(json.dumps({"ok": False, "error": error.message, "names": list(error.names)}))
        return 1
    composition = Composition.build(config)
    server = KembarServer(composition, host=args.host, port=args.port)
    if args.command == "readiness":
        try:
            print(json.dumps(server.application.readiness(), indent=2, sort_keys=True, ensure_ascii=True))
        finally:
            server.close()
        return 0
    print(f"kembar hosted shell listening on {server.url}", flush=True)
    print("press Ctrl+C to stop", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
