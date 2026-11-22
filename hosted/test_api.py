"""The documented HTTP surface: origin rules, cookie identity, project journey and honest pages."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_api")

import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .admission import TEST_GRANT, GrantEvent
from .api.app import Application, Composition
from .api.http import KembarServer
from .config import Config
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
