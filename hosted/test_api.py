"""The documented HTTP surface: origin rules, cookie identity, project journey and honest pages."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_api")

import json
import os
import shutil
import socket
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .admission import TEST_GRANT, GrantEvent
from .api.app import Application, Composition
from .api.http import KembarServer
from .config import Config
from .cut_worker import Worker
from .test_cuts import HAS_FFMPEG, FixtureEditorial, attach_fixture, fixture_engine, fixture_video
from .web import PAGE_TITLES

SECRET = "s" * 48
BANNED = (
    "cooked.", "donate", "donation", "stripe", "buttondown", "nextwork", "zelle",
    "api key", "api-key", "apikey", "terminal", "claude", "install", "self-update",
    "zernio", "trial reel", "trial-reel", "product video",
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class Response:
    def __init__(self, status, headers, body):
        self.status = status
        self.headers = headers
        self.body = body

    def json(self):
        return json.loads(self.body.decode("utf-8"))

    @property
    def text(self):
        return self.body.decode("utf-8")


class ServerFixture:
    def __init__(self, *, readiness_token=None):
        self.root = Path(tempfile.mkdtemp(prefix="kembar-api-"))
        self.state = self.root / "state"
        waitlist = self.root / "waitlist.json"
        waitlist.write_text(json.dumps(["creator@example.invalid", "other@example.invalid",
                                        "pending@example.invalid"]), encoding="utf-8")
        os.chmod(waitlist, 0o600)
        environ = {
            "KEMBAR_ENV": "development",
            "KEMBAR_STATE_DIR": str(self.state),
            "KEMBAR_CONFIRMATION_SECRET": SECRET,
            "KEMBAR_LINK_TTL_MINUTES": "15",
            "KEMBAR_WAITLIST_FILE": str(waitlist),
        }
        if readiness_token is not None:
            environ["KEMBAR_READINESS_TOKEN"] = readiness_token
        self.config = Config.from_env(environ)
        self.composition = Composition.build(self.config)
        self.application = Application(self.composition)
        self.server = KembarServer(self.composition, port=0).start()
        self.application.origin = self.server.url
        self.opener = build_opener(NoRedirect)

    def close(self):
        self.server.close()
        shutil.rmtree(self.root)

    def call(self, method, path, *, body=None, cookie=None, origin="default", headers=None):
        data = None
        request_headers = dict(headers or {})
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        if cookie:
            request_headers["Cookie"] = f"kembar_session={cookie}"
        if origin == "default":
            origin = self.server.url
        if origin is not None:
            request_headers["Origin"] = origin
        request = Request(self.server.url + path, data=data, headers=request_headers, method=method)
        try:
            with self.opener.open(request, timeout=10) as response:
                return Response(response.status, dict(response.headers), response.read())
        except HTTPError as error:
            with error:
                return Response(error.code, dict(error.headers), error.read())

    def request_link(self, email):
        return self.call("POST", "/api/access/request", body={"email": email})

    def outbox_token(self):
        record = self.composition.outbox.latest()
        link = record["link"]
        return link.split("#token=", 1)[1]

    def sign_in(self, email):
        response = self.request_link(email)
        assert response.status == 200, response.body
        verification = self.call("POST", "/api/access/verify", body={"token": self.outbox_token()})
        assert verification.status == 200, verification.body
        cookie = verification.headers["Set-Cookie"]
        return cookie.split(";", 1)[0].split("=", 1)[1]

    def grant(self, email, event_id):
        account = self.composition.access.accounts.by_address(email)
        result = self.composition.admission.accept(GrantEvent(
            event_id, TEST_GRANT, "development", account.id,
            datetime.now(timezone.utc)))
        assert result.outcome == "granted", result.outcome


@unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
class CutApiTests(unittest.TestCase):
    def test_non_admitted_owner_cannot_start_an_eligible_cut(self):
        fixture = ServerFixture()
        self.addCleanup(fixture.close)
        call = fixture.call
        parts = fixture.composition
        owner = fixture.sign_in("creator@example.invalid")
        fixture.grant("creator@example.invalid", "cut-admission-grant")
        project_id = call("POST", "/api/work", body={"command": "cut-admission-project"},
                          cookie=owner).json()["project"]["id"]
        principal = fixture.application.principal_for(owner)
        attach_fixture(parts, principal, parts.projects.open(principal, project_id),
                       fixture_video(fixture.root))
        with patch.object(parts.admission, "evaluate",
                          return_value=unittest.mock.Mock(allowed=False)):
            response = call("POST", f"/api/work/{project_id}/cut/start", body={}, cookie=owner)
        self.assertEqual(response.status, 403)
        self.assertEqual(response.json()["error"], "cut_not_allowed")

    def test_owned_review_and_video_ranges_with_durable_background_dispatch(self):
        fixture = ServerFixture()
        self.addCleanup(fixture.close)
        call = fixture.call
        parts = fixture.composition
        now = int(time.time())
        parts.cuts.store.clock = lambda: now
        owner = fixture.sign_in("creator@example.invalid")
        other = fixture.sign_in("other@example.invalid")
        fixture.grant("creator@example.invalid", "cut-api-grant")
        project_id = call("POST", "/api/work", body={"command": "cut-api-project"}, cookie=owner).json()["project"]["id"]
        base = f"/api/work/{project_id}/cut"
        self.assertEqual(call("GET", base).status, 401)
        self.assertEqual(call("GET", base, cookie=other).status, 404)
        self.assertEqual(call("POST", base + "/start", body={}, cookie=owner).json()["error"], "not_ready")
        principal = fixture.application.principal_for(owner)
        attach_fixture(parts, principal, parts.projects.open(principal, project_id), fixture_video(fixture.root))
        self.assertEqual(call("POST", base + "/start", body={}, cookie=other).status, 404)
        self.assertEqual(call("POST", base + "/start", body={}, cookie=owner, origin=None).status, 403)
        self.assertEqual(call("POST", base + "/start", body={"path": "/outside"}, cookie=owner).status, 400)
        request = call("POST", base + "/start", body={}, cookie=owner)
        self.assertEqual(request.status, 202)
        self.assertEqual(request.json()["outcome"], "queued")
        replay = call("POST", base + "/start", body={}, cookie=owner)
        self.assertEqual(replay.status, 200)
        self.assertEqual(replay.json(), {**request.json(), "outcome": "replayed"})
        self.assertEqual(call("GET", base, cookie=owner).json()["state"], "queued")

        # The worker opens the same file independently; nothing is passed in process memory.
        worker_parts = Composition.build(fixture.config)
        self.addCleanup(worker_parts.close)
        worker = Worker(worker_parts.cuts, FixtureEditorial(), fixture_engine(fixture.root))
        self.assertTrue(worker.run_once())
        response = call("GET", base, cookie=owner)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        review = response.json()["review"]
        self.assertEqual(set(review), {"id", "duration", "source_duration", "tokens", "playback"})
        self.assertNotIn(str(fixture.root), response.text)
        self.assertNotIn("raw_", response.text)
        revision_path = base + "/" + review["id"]
        query = "?playback=" + review["playback"]
        url = revision_path + "/video" + query
        captions = revision_path + "/captions" + query
        self.assertEqual(call("GET", revision_path + "/video", cookie=owner).status, 404)
        self.assertEqual(call("GET", url, headers={"Range": "bytes=0-19"}).status, 401)
        self.assertEqual(call("GET", url, cookie=other).status, 404)
        self.assertEqual(call("HEAD", url, cookie=other).status, 404)
        self.assertEqual(call("GET", captions, cookie=other).status, 404)
        vtt = call("GET", captions, cookie=owner)
        self.assertEqual(vtt.headers["Content-Type"], "text/vtt; charset=utf-8")
        self.assertIn("WEBVTT", vtt.text)
        self.assertIn("Terima kasih.", vtt.text)
        self.assertNotIn("Wait", vtt.text)
        self.assertRegex(vtt.text, r"\d{2}:\d{2}:\d{2}\.\d{3} --> ")
        self.assertEqual(call("GET", base + "/" + "0" * 32 + "/video", cookie=owner).status, 404)
        whole = call("GET", url, cookie=owner)
        self.assertEqual(whole.status, 200)
        self.assertEqual(whole.headers["Content-Type"], "video/mp4")
        self.assertEqual(whole.headers["Cache-Control"], "no-store")
        self.assertEqual(whole.body[4:8], b"ftyp")
        self.assertEqual(call("HEAD", url, cookie=owner).body, b"")
        partial = call("GET", url, cookie=owner, headers={"Range": "bytes=0-19"})
        self.assertEqual(partial.status, 206)
        self.assertEqual(partial.headers["Content-Range"], f"bytes 0-19/{len(whole.body)}")
        self.assertEqual(partial.body, whole.body[:20])
        self.assertEqual(call("GET", url, cookie=owner, headers={"Range": "bytes=-20"}).body, whole.body[-20:])
        self.assertEqual(call("GET", url, cookie=owner, headers={"Range": f"bytes={len(whole.body)}-"}).status, 416)

        correct = base + "/corrections"
        self.assertEqual(call("POST", correct, body={"text": None, "revision": None}, cookie=owner).status, 422)
        self.assertEqual(call("POST", correct, body={"text": "put it back", "revision": review["id"]},
                              cookie=owner).status, 422)
        self.assertEqual(call("POST", correct, body={"text": 'Keep "Wait, sorry."', "revision": "0" * 32},
                              cookie=owner).status, 409)
        pacing = {"text": "leave longer pauses", "revision": review["id"]}
        self.assertEqual(call("POST", correct, body=pacing, cookie=owner).json()["outcome"], "queued")
        competing = call("POST", correct, body={"text": 'Keep "Wait, sorry."', "revision": review["id"]},
                         cookie=owner)
        self.assertEqual(competing.status, 409)
        self.assertEqual(competing.json()["error"], "cut_in_progress")
        self.assertTrue(parts.cuts.store.fail(parts.cuts.store.claim(), "no_change"))
        unchanged = call("GET", base, cookie=owner).json()
        self.assertEqual((unchanged["state"], unchanged["error"], unchanged["review"]),
                         ("no_change", None, review))
        self.assertEqual(call("POST", correct, body={"text": 'Keep "Wait, sorry."', "revision": review["id"]},
                              cookie=owner).status, 202)
        sequence = call("POST", correct, body={"text": "Restore removal 1", "revision": review["id"]}, cookie=owner)
        self.assertEqual(sequence.status, 200)
        self.assertEqual(sequence.json()["outcome"], "replayed")
        self.assertEqual(call("GET", base, cookie=owner).json()["review"], review)
        self.assertTrue(worker.run_once())
        second = call("GET", base, cookie=owner).json()
        self.assertEqual(second["stage"], "cut_review")
        self.assertNotEqual(second["review"]["id"], review["id"])
        self.assertEqual(call("GET", url, cookie=owner).body, whole.body)
        new_path = base + "/" + second["review"]["id"]
        self.assertEqual(call("GET", new_path + "/video" + query, cookie=owner).status, 404)
        now += 600
        self.assertEqual(call("GET", url, cookie=owner).status, 410)
        self.assertEqual(call("HEAD", captions, cookie=owner).status, 410)
        renewed = call("GET", base, cookie=owner).json()["review"]
        self.assertEqual(call("GET", new_path + "/video?playback=" + renewed["playback"], cookie=owner).status, 200)
        preview = call("POST", f"/api/work/{project_id}/delete-preview", body={}, cookie=owner).json()
        self.assertEqual(call("POST", f"/api/work/{project_id}/delete",
                              body={k: preview[k] for k in ("contents", "token")}, cookie=owner).status, 200)
        self.assertEqual(call("GET", base, cookie=owner).status, 404)
        self.assertEqual(call("GET", url, cookie=owner).status, 404)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = ServerFixture()
        cls.cookie = cls.fixture.sign_in("creator@example.invalid")
        cls.other = cls.fixture.sign_in("other@example.invalid")

    @classmethod
    def tearDownClass(cls):
        cls.fixture.close()

    def call(self, *args, **kwargs):
        return self.fixture.call(*args, **kwargs)

    def test_refused_post_with_unread_body_closes_connection(self):
        host, port = self.fixture.server._httpd.server_address[:2]
        with socket.create_connection((host, port), timeout=5) as connection:
            connection.sendall(
                f"POST /api/access/request HTTP/1.1\r\nHost: {host}:{port}\r\n".encode()
                + b"Origin: https://not-the-app.example\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: 2\r\n\r\n{}")
            response = b""
            while b"\r\n\r\n" not in response:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                response += chunk
            head, _, body = response.partition(b"\r\n\r\n")
            self.assertIn(b"403", head.split(b"\r\n", 1)[0])
            length = int(next(line.split(b": ", 1)[1] for line in head.split(b"\r\n")
                              if line.lower().startswith(b"content-length:")))
            while len(body) < length:
                body += connection.recv(4096)
            # The early refusal must not reuse this stream for bytes sent after it.
            connection.settimeout(2)
            self.assertEqual(connection.recv(64), b"")

    def test_health_and_readiness(self):
        health = self.call("GET", "/api/health")
        self.assertEqual(health.status, 200)
        self.assertEqual(health.json()["status"], "ok")
        readiness = self.call("GET", "/api/readiness")
        self.assertEqual(readiness.status, 200)
        payload = readiness.json()
        self.assertTrue(payload["ready"])
        self.assertFalse(payload["production_ready"])
        self.assertNotIn(str(self.fixture.state), readiness.text)
        self.assertNotIn(SECRET, readiness.text)

    def test_same_origin_json_requests_only(self):
        self.assertEqual(self.call("POST", "/api/access/request",
                                   body={"email": "creator@example.invalid"}, origin=None).status, 403)
        self.assertEqual(self.call("POST", "/api/access/request",
                                   body={"email": "creator@example.invalid"},
                                   origin="https://elsewhere.example").status, 403)
        wrong_type = self.call("POST", "/api/access/request", body={"email": "creator@example.invalid"},
                               headers={"Content-Type": "text/plain"})
        self.assertEqual(wrong_type.status, 415)
        huge = self.call("POST", "/api/access/request",
                         body={"email": "creator@example.invalid", "pad": "x" * 20_000})
        self.assertEqual(huge.status, 413)

    def test_sign_in_journey_and_cookie(self):
        fixture = self.fixture
        cookie = fixture.sign_in("pending@example.invalid")
        self.assertTrue(cookie)
        response = self.call("GET", "/api/session", cookie=cookie)
        payload = response.json()
        self.assertTrue(payload["authenticated"])
        self.assertEqual(payload["admission"]["state"], "paid_access_pending")
        verification = self.call("POST", "/api/access/verify",
                                 body={"token": fixture.outbox_token()})
        self.assertEqual(verification.status, 400)
        self.assertEqual(verification.json()["error"], "link_invalid")

    def test_cookie_flags_and_no_token_in_link_response(self):
        response = self.fixture.request_link("pending@example.invalid")
        self.assertEqual(response.status, 200)
        self.assertEqual(set(response.json()), {"outcome", "expires_at"})
        link = self.fixture.composition.outbox.latest()["link"]
        self.assertTrue(link.startswith(self.fixture.server.url + "/access#token="), link)
        verification = self.call("POST", "/api/access/verify",
                                 body={"token": self.fixture.outbox_token()})
        header = verification.headers["Set-Cookie"]
        self.assertIn("HttpOnly", header)
        self.assertIn("SameSite=Lax", header)
        self.assertNotIn("Secure", header)  # a plain-http development origin

    def test_pending_account_cannot_start_work(self):
        fixture = self.fixture
        cookie = fixture.sign_in("pending@example.invalid")
        response = self.call("POST", "/api/work", body={"command": "pending-0001"}, cookie=cookie)
        self.assertEqual(response.status, 200)
        self.assertEqual(response.json()["outcome"], "denied")
        self.assertEqual(response.json()["reason"], "paid_access_pending")

    def test_project_journey(self):
        fixture = self.fixture
        cookie = fixture.sign_in("other@example.invalid")
        fixture.grant("other@example.invalid", "journey-1")

        empty = self.call("GET", "/api/work", cookie=cookie).json()
        self.assertEqual(empty["state"], "empty")
        self.assertEqual(empty["project_allowance"]["limit"], 1)

        created = self.call("POST", "/api/work", body={"command": "journey-0001"}, cookie=cookie)
        self.assertEqual(created.json()["outcome"], "created")
        project = created.json()["project"]
        self.assertEqual(project["stage"], "setup")
        self.assertFalse(project["has_source"])

        replay = self.call("POST", "/api/work", body={"command": "journey-0001"}, cookie=cookie)
        self.assertEqual(replay.json()["outcome"], "replayed")
        self.assertEqual(replay.json()["project"]["id"], project["id"])

        denied = self.call("POST", "/api/work", body={"command": "journey-0002"}, cookie=cookie)
        self.assertEqual(denied.json()["outcome"], "denied")
        self.assertIn("Delete", denied.json()["guidance"])

        opened = self.call("GET", f"/api/work/{project['id']}", cookie=cookie)
        self.assertEqual(opened.status, 200)
        self.assertEqual(opened.json()["id"], project["id"])

        saved = self.call("GET", "/api/work", cookie=cookie).json()
        self.assertEqual(saved["state"], "occupied")
        self.assertEqual(len(saved["projects"]), 1)

        preview = self.call("POST", f"/api/work/{project['id']}/delete-preview",
                            body={}, cookie=cookie)
        self.assertEqual(preview.status, 200)
        self.assertIn("render usage is unchanged", preview.json()["message"])
        deleted = self.call("POST", f"/api/work/{project['id']}/delete",
                            body={"contents": preview.json()["contents"],
                                  "token": preview.json()["token"]}, cookie=cookie)
        self.assertEqual(deleted.json()["outcome"], "deleted")

        after = self.call("GET", "/api/work", cookie=cookie).json()
        self.assertEqual(after["state"], "empty")
        self.assertEqual(after["master_allowance"]["used"], 0)
        self.assertEqual(self.call("GET", f"/api/work/{project['id']}", cookie=cookie).status, 404)

    def test_foreign_project_is_hidden(self):
        fixture = self.fixture
        owner = fixture.sign_in("creator@example.invalid")
        fixture.grant("creator@example.invalid", "owner-1")
        created = self.call("POST", "/api/work", body={"command": "owner-0001"}, cookie=owner)
        project_id = created.json()["project"]["id"]
        stranger = fixture.sign_in("other@example.invalid")
        fixture.grant("other@example.invalid", "stranger-1")
        self.assertEqual(self.call("GET", f"/api/work/{project_id}", cookie=stranger).status, 404)
        preview = self.call("POST", f"/api/work/{project_id}/delete-preview",
                            body={}, cookie=stranger)
        self.assertEqual(preview.status, 404)

    def test_sign_out_revokes_the_session(self):
        fixture = self.fixture
        cookie = fixture.sign_in("creator@example.invalid")
        response = self.call("POST", "/api/access/signout", body={}, cookie=cookie)
        self.assertEqual(response.status, 200)
        self.assertIn("Max-Age=0", response.headers["Set-Cookie"])
        self.assertIsNone(fixture.composition.sessions.by_id(cookie))
        self.assertFalse(self.call("GET", "/api/session", cookie=cookie).json()["authenticated"])

    def test_unauthorized_work(self):
        self.assertEqual(self.call("GET", "/api/work").status, 401)
        response = self.call("POST", "/api/work", body={"command": "no-session-1"})
        self.assertEqual(response.status, 401)
        self.assertEqual(response.json()["error"], "not_signed_in")

    def test_reference_capabilities_are_honest(self):
        response = self.call("GET", "/api/references", cookie=self.cookie)
        self.assertEqual(response.status, 200)
        payload = response.json()
        self.assertFalse(payload["analysis"]["connected"])
        self.assertIn("not connected", payload["analysis"]["message"].lower())
        upload = next(route for route in payload["routes"] if route["id"] == "upload")
        self.assertEqual((upload["minimum"], upload["maximum"]), (3, 6))
        instagram = next(route for route in payload["routes"] if route["id"] == "instagram")
        self.assertFalse(instagram["connected"])
        self.assertIn("10-15", instagram["requested"])

    def test_no_local_or_inherited_endpoints(self):
        for path in ("/api/install", "/api/update", "/api/keys", "/api/terminal",
                     "/api/donations", "/update", "/install", "/settings/keys"):
            self.assertEqual(self.call("GET", path).status, 404, path)
            self.assertEqual(self.call("POST", path, body={}).status, 404, path)

    def test_static_assets_and_brand(self):
        script = self.call("GET", "/assets/app.js")
        self.assertEqual(script.status, 200)
        self.assertIn("text/javascript", script.headers["Content-Type"])
        lockup = self.call("GET", "/brand/lockup-dark.svg")
        self.assertEqual(lockup.status, 200)
        self.assertIn("image/svg+xml", lockup.headers["Content-Type"])
        self.assertEqual(self.call("GET", "/assets/../brand/lockup-dark.svg").status, 404)
        self.assertEqual(self.call("GET", "/brand/../README.md").status, 404)

    def test_pages_are_kembar_and_clean(self):
        pages = {"access": False, "work": True, "references": True}
        for page, signed_in in pages.items():
            response = self.call("GET", f"/{page}", cookie=self.cookie if signed_in else None)
            self.assertEqual(response.status, 200, page)
            body = response.text
            self.assertIn('<html lang="en">', body)
            self.assertIn(PAGE_TITLES[page], body)
            self.assertIn('/brand/lockup-dark.svg', body)
            self.assertIn('/brand/favicon.svg', body)
            lowered = body.lower()
            for banned in BANNED:
                self.assertNotIn(banned, lowered, f"{banned} on /{page}")

    def test_redirects(self):
        root = self.call("GET", "/")
        self.assertEqual(root.status, 303)
        self.assertEqual(root.headers["Location"], "/access")
        signed = self.call("GET", "/", cookie=self.cookie)
        self.assertEqual(signed.headers["Location"], "/work")
        protected = self.call("GET", "/work")
        self.assertEqual(protected.status, 303)
        self.assertEqual(protected.headers["Location"], "/access")
        project_page = self.call("GET", "/work/" + "a" * 32, cookie=self.cookie)
        self.assertEqual(project_page.status, 200)

    def test_security_headers(self):
        response = self.call("GET", "/access")
        self.assertIn("default-src 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_unknown_host_is_refused(self):
        response = self.call("GET", "/api/health", headers={"Host": "attacker.example"})
        self.assertEqual(response.status, 403)

    def test_invalid_email_and_command_shapes(self):
        self.assertEqual(self.call("POST", "/api/access/request",
                                   body={"email": "not-an-address"}).status, 400)
        cookie = self.fixture.sign_in("creator@example.invalid")
        self.fixture.grant("creator@example.invalid", "shape-1")
        self.assertEqual(self.call("POST", "/api/work", body={"command": "x"}, cookie=cookie).status, 400)
        self.assertEqual(self.call("POST", "/api/work", body={}, cookie=cookie).status, 400)


class ReadinessTokenTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ServerFixture(readiness_token="r" * 40)

    def tearDown(self):
        self.fixture.close()

    def test_readiness_needs_its_token_when_configured(self):
        self.assertEqual(self.fixture.call("GET", "/api/readiness").status, 401)
        invalid = self.fixture.call("GET", "/api/readiness", headers={"Authorization": "Bearer wrong"})
        self.assertEqual(invalid.status, 401)
        allowed = self.fixture.call("GET", "/api/readiness",
                                    headers={"Authorization": "Bearer " + "r" * 40})
        self.assertEqual(allowed.status, 200)
