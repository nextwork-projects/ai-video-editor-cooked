"""The documented HTTP surface: origin rules, cookie identity, project journey and honest pages."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_api")

import copy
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
from .edits import canonical, guidance_dict
from .cut_worker import Worker
from .style_analysis import CaptionGuidance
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

    def test_batch_cuts_and_restores_on_one_revision_and_keeps_history(self):
        fixture = ServerFixture()
        self.addCleanup(fixture.close)
        call = fixture.call
        parts = fixture.composition
        owner = fixture.sign_in("creator@example.invalid")
        other = fixture.sign_in("other@example.invalid")
        fixture.grant("creator@example.invalid", "batch-http-grant")
        principal = fixture.application.principal_for(owner)
        project = parts.projects.claim(principal, "batch-http-project").project
        attach_fixture(parts, principal, project, fixture_video(fixture.root))
        worker = Worker(parts.cuts, FixtureEditorial(), fixture_engine(fixture.root))
        base = f"/api/work/{project.id}/cut"
        self.assertEqual(call("POST", base + "/start", body={}, cookie=owner).status, 202)
        self.assertTrue(worker.run_once())
        previous = call("GET", base, cookie=owner).json()["review"]
        unsafe = {"revision": previous["id"], "selection": {"cut": [0, 8, 9], "restore": [3, 4]}}
        self.assertEqual(call("POST", base + "/batch", body=unsafe, cookie=owner).status, 202)
        self.assertTrue(worker.run_once())
        failed = call("GET", base, cookie=owner).json()
        self.assertEqual(failed["review"]["id"], previous["id"])
        self.assertIn("inside speech", failed["error"])
        batch = {"revision": previous["id"], "selection": {"cut": [8, 9, 0, 1, 2], "restore": [3, 4]}}
        queued = call("POST", base + "/batch", body=batch, cookie=owner)
        self.assertEqual(queued.status, 202, queued.body)
        self.assertEqual(call("POST", base + "/batch", body=batch, cookie=owner).status, 200)
        self.assertTrue(worker.run_once())
        status = call("GET", base, cookie=owner).json()
        self.assertEqual(status["state"], "completed", status)
        current = status["review"]
        self.assertIsNone(current["approval"])
        self.assertEqual([word["text"] for word in current["tokens"] if word["kind"] == "removed"],
                         ["Today", "we", "begin.", "Terima", "kasih."])
        self.assertTrue(current["segments"])
        self.assertEqual(call("GET", base + "/history", cookie=other).status, 404)
        history = call("GET", base + "/history", cookie=owner).json()["drafts"]
        self.assertEqual([(item["id"], item["current"]) for item in history],
                         [(current["id"], True), (previous["id"], False)])
        old = history[1]
        self.assertEqual(call("GET", base + f"/{old['id']}/video?playback={old['playback']}", cookie=owner).status, 200)
        self.assertEqual(call("POST", base + "/batch", body=batch, cookie=owner).status, 409)

    def test_overlapping_restore_is_refused_over_http_without_queueing(self):
        fixture = ServerFixture()
        self.addCleanup(fixture.close)
        call = fixture.call
        parts = fixture.composition
        owner = fixture.sign_in("creator@example.invalid")
        fixture.grant("creator@example.invalid", "overlap-http-grant")
        project_id = call("POST", "/api/work", body={"command": "overlap-http-project"},
                          cookie=owner).json()["project"]["id"]
        principal = fixture.application.principal_for(owner)
        project = parts.projects.open(principal, project_id)
        attach_fixture(parts, principal, project, fixture_video(fixture.root))
        worker = Worker(parts.cuts, FixtureEditorial(), fixture_engine(fixture.root))
        self.assertEqual(call("POST", f"/api/work/{project_id}/cut/start", body={}, cookie=owner).status, 202)
        self.assertTrue(worker.run_once())
        base = f"/api/work/{project_id}/cut"
        first = call("GET", base, cookie=owner).json()["review"]
        scope = (project.account, project.program, project.id)
        manifest = copy.deepcopy(parts.cuts.store.revision(scope, first["id"]))
        # Overlapping fitted labels: restoring one word would retain the other.
        manifest["fitted"][4].update(start=manifest["fitted"][3]["start"] + 0.05,
                                     end=manifest["fitted"][3]["end"] - 0.05)
        revision = "b" * 32
        manifest["id"] = revision
        with parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, ?, ?)",
                (revision, project.id, first["id"], json.dumps(manifest)))
            connection.execute("UPDATE projects SET cut_revision = ? WHERE id = ?", (revision, project.id))
        denied = call("POST", base + "/corrections",
                      body={"revision": revision, "text": 'Keep "Wait,"'}, cookie=owner)
        self.assertEqual((denied.status, denied.json()["error"]), (409, "overlapping_removal"))
        self.assertIn("Removal 1", denied.json()["message"])
        self.assertIn("Restore Removal 1", denied.json()["guidance"])
        self.assertIsNone(parts.cuts.store.claim())
        self.assertEqual(call("GET", base, cookie=owner).json()["review"]["id"], revision)

    def test_unrestorable_span_is_refused_over_http_without_queueing(self):
        fixture = ServerFixture()
        self.addCleanup(fixture.close)
        call = fixture.call
        parts = fixture.composition
        owner = fixture.sign_in("creator@example.invalid")
        fixture.grant("creator@example.invalid", "unrestorable-http-grant")
        project_id = call("POST", "/api/work", body={"command": "unrestorable-http-project"},
                          cookie=owner).json()["project"]["id"]
        principal = fixture.application.principal_for(owner)
        project = parts.projects.open(principal, project_id)
        attach_fixture(parts, principal, project, fixture_video(fixture.root))
        worker = Worker(parts.cuts, FixtureEditorial(), fixture_engine(fixture.root))
        self.assertEqual(call("POST", f"/api/work/{project_id}/cut/start", body={}, cookie=owner).status, 202)
        self.assertTrue(worker.run_once())
        base = f"/api/work/{project_id}/cut"
        first = call("GET", base, cookie=owner).json()["review"]
        scope = (project.account, project.program, project.id)
        manifest = copy.deepcopy(parts.cuts.store.revision(scope, first["id"]))
        manifest["fitted"][4].update(end=manifest["fitted"][4]["start"])  # point-length label
        revision = "d" * 32
        manifest["id"] = revision
        with parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, ?, ?)",
                (revision, project.id, first["id"], json.dumps(manifest)))
            connection.execute("UPDATE projects SET cut_revision = ? WHERE id = ?", (revision, project.id))
        denied = call("POST", base + "/corrections",
                      body={"revision": revision, "text": 'Keep "sorry."'}, cookie=owner)
        self.assertEqual((denied.status, denied.json()["error"]), (422, "unrestorable_span"))
        self.assertIsNone(parts.cuts.store.claim())
        self.assertEqual(call("GET", base, cookie=owner).json()["review"]["id"], revision)

    def test_approval_rejects_a_revision_owned_by_another_project(self):
        fixture = ServerFixture()
        self.addCleanup(fixture.close)
        call = fixture.call
        parts = fixture.composition
        owner = fixture.sign_in("creator@example.invalid")
        fixture.grant("creator@example.invalid", "foreign-revision-grant")
        project_id = call("POST", "/api/work", body={"command": "revision-owner-project"},
                          cookie=owner).json()["project"]["id"]
        principal = fixture.application.principal_for(owner)
        project = parts.projects.open(principal, project_id)
        attach_fixture(parts, principal, project, fixture_video(fixture.root))
        worker = Worker(parts.cuts, FixtureEditorial(), fixture_engine(fixture.root))
        self.assertEqual(call("POST", f"/api/work/{project_id}/cut/start", body={}, cookie=owner).status, 202)
        self.assertTrue(worker.run_once())
        revision = call("GET", f"/api/work/{project_id}/cut", cookie=owner).json()["review"]["id"]
        other = fixture.sign_in("other@example.invalid")
        fixture.grant("other@example.invalid", "foreign-revision-other-grant")
        other_id = call("POST", "/api/work", body={"command": "revision-other-project"},
                        cookie=other).json()["project"]["id"]
        other_revision = "e" * 32
        with parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, NULL, '{}')",
                (other_revision, other_id))
            connection.execute("UPDATE projects SET stage = 'cut_review', cut_revision = ? WHERE id = ?",
                               (other_revision, other_id))
        other_base = f"/api/work/{other_id}/cut"
        for action in ("approve", "styling-eligibility"):
            denied = call("POST", other_base + "/" + action,
                          body={"revision": revision}, cookie=other)
            self.assertEqual((denied.status, denied.json()["error"]), (409, "stale_revision"))
        with parts.database.transaction() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM cut_approvals WHERE project_id = ?", (other_id,)).fetchone()[0], 0)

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
        self.assertEqual(set(review), {"id", "duration", "source_duration", "segments", "tokens", "playback",
                                       "approval", "splices_in_speech"})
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
        approve, eligible = base + "/approve", base + "/styling-eligibility"
        exact = {"revision": review["id"]}
        self.assertIsNone(review["approval"])
        for route in (approve, eligible):
            self.assertEqual(call("POST", route, body=exact).status, 401)
            self.assertEqual(call("POST", route, body=exact, cookie=other).status, 404)
            self.assertEqual(call("POST", route, body=exact, cookie=owner, origin=None).status, 403)
            self.assertEqual(call("POST", route, body={**exact, "start": 0}, cookie=owner).status, 400)
        denied = call("POST", eligible, body=exact, cookie=owner)
        self.assertEqual((denied.status, denied.json()["error"]), (409, "cut_not_approved"))
        self.assertEqual(call("GET", base, cookie=owner).json()["stage"], "cut_review")
        approved = call("POST", approve, body=exact, cookie=owner)
        self.assertEqual(approved.status, 200)
        approval = approved.json()["approval"]
        self.assertEqual(approval["revision"], review["id"])
        self.assertEqual(call("POST", approve, body=exact, cookie=owner).body, approved.body)
        self.assertEqual(call("POST", eligible, body=exact, cookie=owner).json(),
                         {"eligible": True, "approval": approval})
        with parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET stage = 'styling' WHERE id = ?", (project_id,))
        for route in (approve, eligible):
            denied = call("POST", route, body=exact, cookie=owner)
            self.assertEqual((denied.status, denied.json()["error"]), (409, "not_ready"))
        with parts.database.transaction() as connection:
            connection.execute("UPDATE projects SET stage = 'cut_review' WHERE id = ?", (project_id,))
        self.assertIsNone(parts.cuts.store.claim())
        with parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM cut_approvals").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM master_consumptions").fetchone()[0], 0)
        review = call("GET", base, cookie=owner).json()["review"]
        self.assertEqual(review["approval"], approval)
        self.assertEqual(call("POST", correct, body={**exact, "start": 2, "end": 3}, cookie=owner).status, 400)
        self.assertEqual(call("POST", correct, body={**exact, "text": "2.0–3.0"}, cookie=owner).status, 422)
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
        for route in (approve, eligible):
            denied = call("POST", route, body=exact, cookie=owner)
            self.assertEqual((denied.status, denied.json()["error"]), (409, "cut_in_progress"))
        self.assertTrue(worker.run_once())
        second = call("GET", base, cookie=owner).json()
        self.assertEqual(second["stage"], "cut_review")
        self.assertNotEqual(second["review"]["id"], review["id"])
        self.assertIsNone(second["review"]["approval"])
        for route in (approve, eligible, correct):
            stale = call("POST", route, body=exact if route != correct else {
                **exact, "text": 'Remove "Wait, sorry."'}, cookie=owner)
            self.assertEqual((stale.status, stale.json()["error"]), (409, "stale_revision"))
        exact = {"revision": second["review"]["id"]}
        self.assertEqual(call("POST", eligible, body=exact, cookie=owner).json()["error"], "cut_not_approved")
        pending = call("POST", correct, body={**exact, "text": "Tighten pauses"}, cookie=owner)
        self.assertEqual(pending.status, 202)
        self.assertEqual(call("POST", approve, body=exact, cookie=owner).json()["error"], "cut_in_progress")
        self.assertTrue(Worker(parts.cuts, None, None).run_once())
        failed = call("GET", base, cookie=owner).json()
        self.assertEqual(failed["state"], "failed")
        self.assertEqual(failed["review"], second["review"])
        self.assertIn("No new draft was published", failed["error"])
        self.assertEqual(call("POST", correct, body={**exact, "text": "Tighten pauses"}, cookie=owner).status, 202)
        self.assertTrue(worker.run_once())
        third = call("GET", base, cookie=owner).json()["review"]
        self.assertNotEqual(third["id"], second["review"]["id"])
        self.assertIsNone(third["approval"])
        self.assertEqual(call("POST", approve, body={"revision": third["id"]}, cookie=owner).status, 200)
        self.assertEqual(call("POST", correct, body={"revision": third["id"],
                                                      "text": 'Remove "Terima kasih."'}, cookie=owner).status, 202)
        self.assertTrue(worker.run_once())
        fourth = call("GET", base, cookie=owner).json()["review"]
        self.assertIsNone(fourth["approval"])
        self.assertEqual([token["text"] for token in fourth["tokens"] if token["kind"] == "removed"],
                         ["Terima", "kasih."])
        self.assertNotEqual(third["id"], fourth["id"])
        self.assertEqual(call("GET", url, cookie=owner).body, whole.body)
        new_path = base + "/" + second["review"]["id"]
        self.assertEqual(call("GET", new_path + "/video" + query, cookie=owner).status, 404)
        now += 600
        self.assertEqual(call("GET", url, cookie=owner).status, 410)
        self.assertEqual(call("HEAD", captions, cookie=owner).status, 410)
        renewed = call("GET", base, cookie=owner).json()["review"]
        self.assertEqual(call("GET", base + "/" + renewed["id"] + "/video?playback=" + renewed["playback"],
                              cookie=owner).status, 200)
        preview = call("POST", f"/api/work/{project_id}/delete-preview", body={}, cookie=owner).json()
        self.assertEqual(call("POST", f"/api/work/{project_id}/delete",
                              body={k: preview[k] for k in ("contents", "token")}, cookie=owner).status, 200)
        self.assertEqual(call("GET", base, cookie=owner).status, 404)
        self.assertEqual(call("GET", url, cookie=owner).status, 404)
        with parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM cut_approvals").fetchone()[0], 0)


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

        route = f"/work/{project_id}/editor"
        anonymous = self.call("GET", route)
        self.assertEqual((anonymous.status, anonymous.headers["Location"]), (303, "/access"))
        self.assertEqual(self.call("GET", route, cookie=stranger).status, 404)
        editor = self.call("GET", route, cookie=owner)
        self.assertEqual(editor.status, 200)
        self.assertIn('data-page="editor"', editor.text)
        self.assertIn('id="edit-timeline"', editor.text)
        self.assertIn('id="setup-panel"', editor.text)
        self.assertIn('id="master-panel"', editor.text)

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
        self.assertTrue(payload["analysis"]["connected"])
        message = payload["analysis"]["message"].lower()
        self.assertIn("instagram", message)
        self.assertIn("not connected", message)
        upload = next(route for route in payload["routes"] if route["id"] == "upload")
        self.assertTrue(upload["connected"])
        self.assertNotIn("selection_only", upload)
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
            self.assertIn('/brand/lockup-light.svg', body)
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


class EditApprovalApiTests(unittest.TestCase):
    """Approval routes are fast: their published fixture needs no FFmpeg or provider."""

    def setUp(self):
        from .projects import StylePin
        from .test_edits import synthetic_manifest, FixtureInterpreter
        self.fixture = ServerFixture()
        self.addCleanup(self.fixture.close)
        self.owner = self.fixture.sign_in("creator@example.invalid")
        self.other = self.fixture.sign_in("other@example.invalid")
        self.fixture.grant("creator@example.invalid", "approval-http")
        self.principal = self.fixture.application.principal_for(self.owner)
        self.parts = self.fixture.composition
        self.project = self.parts.projects.claim(self.principal, "approval-project").project
        self.parts.store.pin_setup_style(self.project.account, self.project.program, self.project.id,
                                         StylePin("style", "1"))
        self.cut = "a" * 32
        with self.parts.database.transaction() as connection:
            connection.execute("INSERT INTO cut_revisions (id, project_id, manifest) VALUES (?, ?, '{}')",
                               (self.cut, self.project.id))
            connection.execute("UPDATE projects SET cut_revision = ?, stage = 'cut_review' WHERE id = ?",
                               (self.cut, self.project.id))
        self.parts.cuts.approve(self.principal, self.project.id, self.cut)
        self.parts.style_catalog.add(self.project.account, self.project.program, "style", "1", {}, approved=True)
        # Only setup artifacts are synthetic; approval and prerequisites use the real public commands.
        with patch.object(self.parts.edits, "_cut_media", return_value=None):
            self.parts.edits.request(self.principal, self.project.id, self.cut)
        job = self.parts.edits.store.claim()
        self.preview = "d" * 32
        self.assertTrue(self.parts.edits.store.publish(job, {**synthetic_manifest(job), "id": self.preview}))
        self.parts.edits._interpreter = FixtureInterpreter({"no sound": {"action": "sfx_off"}})
        self.base = f"/api/work/{self.project.id}/edit"

    def post(self, action, revision=None, **kwargs):
        return self.fixture.call("POST", self.base + "/" + action,
                                 body={"revision": revision or self.preview}, cookie=self.owner, **kwargs)

    def test_exact_approval_and_honest_prerequisites_are_private_strict_and_durable(self):
        before = self.parts.store.snapshot(self.principal.account)
        entries = dict(self.parts.style_catalog._entries)
        for action in ("approve", "learning-prerequisite", "master-prerequisite"):
            route = self.base + "/" + action
            self.assertEqual(self.fixture.call("POST", route, body={"revision": self.preview}).status, 401)
            self.assertEqual(self.fixture.call("POST", route, body={"revision": self.preview},
                                               cookie=self.other).status, 404)
            self.assertEqual(self.post(action, origin=None).status, 403)
            self.assertEqual(self.post(action, origin="https://foreign.invalid").status, 403)
            self.assertEqual(self.post(action, headers={"Content-Type": "text/plain"}).status, 415)
            self.assertEqual(self.fixture.call("GET", route, cookie=self.owner).status, 404)
            for body in ({}, {"revision": self.preview, "extra": True}, {"revision": None},
                         {"revision": 1}, {"revision": []}):
                self.assertEqual(self.fixture.call("POST", route, body=body,
                                                   cookie=self.owner).status, 400, body)
            for revision in ("bad", "0" * 32, self.preview + "\n"):
                response = self.post(action, revision)
                self.assertEqual((response.status, response.json()["error"]), (409, "stale_revision"))
        for action in ("learning-prerequisite", "master-prerequisite"):
            response = self.post(action)
            self.assertEqual((response.status, response.json()["error"]), (409, "edit_not_approved"))
        saved = self.post("approve")
        self.assertEqual(saved.status, 200)
        approval = saved.json()["approval"]
        self.assertEqual(saved.json()["learning"]["revision"], self.preview)
        self.assertEqual(saved.json()["learning"]["approval_id"], approval["id"])
        self.assertEqual(self.post("approve").json()["approval"], approval)
        status = self.fixture.call("GET", self.base, cookie=self.owner).json()
        self.assertEqual(status["review"]["approval"], approval)
        self.assertTrue(status["approval_usable"])
        self.assertFalse(status["can_approve"])
        for action in ("learning-prerequisite", "master-prerequisite"):
            response = self.post(action)
            self.assertEqual(response.status, 200)
            result = response.json()
            self.assertEqual(result["approval"], approval)
            self.assertTrue(result["prerequisite_only"])
            self.assertFalse(result["dispatched"])
            self.assertIn("No downstream action", result["message"])
        self.assertEqual(self.parts.store.snapshot(self.principal.account), before)
        self.assertEqual(self.parts.style_catalog._entries, entries)

    def test_learning_status_failure_does_not_turn_committed_approval_into_http_500(self):
        from .learning import LearningError
        with patch.object(self.parts.learning, "status", side_effect=LearningError("not_found")):
            response = self.post("approve")
        self.assertEqual(response.status, 200)
        self.assertEqual(response.json()["approval"]["revision"], self.preview)
        self.assertNotIn("learning", response.json())
        with self.parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_approvals WHERE revision = ?",
                                                (self.preview,)).fetchone()[0], 1)

    def test_pending_replacement_failure_and_deleted_subject_refuse_by_name(self):
        saved = self.post("approve").json()["approval"]
        queued = self.fixture.call("POST", self.base + "/revise", cookie=self.owner,
                                    body={"revision": self.preview, "text": "no sound", "consent": True})
        self.assertEqual(queued.status, 202)
        for running in (False, True):
            job = self.parts.edits.store.claim() if running else None
            for action in ("approve", "learning-prerequisite", "master-prerequisite"):
                response = self.post(action)
                self.assertEqual((response.status, response.json()["error"]), (409, "edit_in_progress"))
        self.assertTrue(self.parts.edits.store.fail(job, "processing_failed"))
        self.assertEqual(self.post("approve").json()["approval"], saved)
        self.assertEqual(self.post("master-prerequisite").status, 200)
        preview = self.fixture.call("POST", f"/api/work/{self.project.id}/delete-preview",
                                     body={}, cookie=self.owner).json()
        self.assertEqual(self.fixture.call("POST", f"/api/work/{self.project.id}/delete",
                                           body={"contents": preview["contents"], "token": preview["token"]},
                                           cookie=self.owner).json()["outcome"], "deleted")
        for action in ("approve", "learning-prerequisite", "master-prerequisite"):
            self.assertEqual(self.post(action).status, 404)


class LearningApiTests(unittest.TestCase):
    def setUp(self):
        EditApprovalApiTests.setUp(self)
        self.learning_base = f"/api/work/{self.project.id}/learning"
        self.parts.style_catalog.add(self.project.account, self.project.program, "style", "1", {},
                                     name="Documentary")

    def post(self, action, **kwargs):
        return EditApprovalApiTests.post(self, action, **kwargs)

    def learning(self, action=None, body=None, **kwargs):
        return self.fixture.call("POST" if action else "GET", self.learning_base + ("/" + action if action else ""),
                                 body=body, cookie=kwargs.pop("cookie", self.owner), **kwargs)

    def apply_sound_change(self, text="no sound"):
        from .test_edits import FixtureInterpreter, synthetic_revision_manifest
        self.parts.edits._interpreter = FixtureInterpreter({text: {"action": "sfx_off"}})
        response = self.fixture.call("POST", self.base + "/revise", cookie=self.owner,
                                     body={"revision": self.preview, "text": text, "consent": True})
        self.assertEqual(response.status, 202)
        job = self.parts.edits.store.claim()
        self.preview = job["id"]
        self.assertTrue(self.parts.edits.store.publish(job, {**synthetic_revision_manifest(job), "id": self.preview}))

    def test_learning_http_owner_origin_strict_bodies_replay_and_no_mutation(self):
        from .learning_worker import Worker as LearningWorker
        before = self.parts.store.snapshot(self.principal.account)
        self.apply_sound_change()
        body = {"revision": self.preview}
        for route in (self.learning_base, self.learning_base + "/request", self.learning_base + "/retry"):
            method = "GET" if route == self.learning_base else "POST"
            supplied = None if method == "GET" else {**body, **({"analysis_id": "a" * 32} if route.endswith("retry") else {})}
            self.assertEqual(self.fixture.call(method, route, body=supplied).status, 401)
            self.assertEqual(self.fixture.call(method, route, body=supplied, cookie=self.other).status, 404)
        self.assertEqual(self.learning("request", body).json()["error"], "edit_not_approved")
        for action, fields in (("request", body), ("retry", {**body, "analysis_id": "a" * 32})):
            self.assertEqual(self.learning(action, fields, origin=None).status, 403)
            self.assertEqual(self.learning(action, fields, origin="https://foreign.invalid").status, 403)
            self.assertEqual(self.learning(action, fields, headers={"Content-Type": "text/plain"}).status, 415)
            for bad in ({}, {**fields, "extra": True}, {**fields, "revision": None}, {**fields, "revision": []}):
                self.assertEqual(self.learning(action, bad).status, 400)
        approved = self.post("approve").json()
        queued = approved["learning"]
        self.assertEqual(queued["state"], "queued")
        self.assertEqual(self.post("approve").json()["learning"]["analysis_id"], queued["analysis_id"])
        replay = self.learning("request", body)
        self.assertEqual(replay.status, 200)
        self.assertTrue(replay.json()["replayed"])
        self.assertEqual(self.learning("retry", {**body, "analysis_id": queued["analysis_id"]}).json()["error"], "not_retryable")
        self.assertEqual(self.learning("retry", {**body, "analysis_id": "0" * 32}).status, 404)
        self.assertTrue(LearningWorker(self.parts.learning).run_once())
        ready = self.learning().json()
        self.assertTrue(ready["reviewable"])
        self.assertEqual(ready["style"]["name"], "Documentary")
        self.assertEqual(ready["result"]["candidates"][0]["setting"], "sound")
        self.assertEqual(len(ready["proposal_id"]), 32)
        retried = self.learning("retry", {**body, "analysis_id": ready["analysis_id"]})
        self.assertEqual(retried.status, 202)
        self.assertNotEqual(retried.json()["analysis_id"], ready["analysis_id"])
        self.assertEqual(self.learning("retry", {**body, "analysis_id": ready["analysis_id"]}).status, 404)
        self.assertEqual(self.parts.store.snapshot(self.principal.account), before)
        self.assertEqual(self.parts.style_catalog.resolve((self.project.account, self.project.program, self.project.id),
                         self.parts.projects.open(self.principal, self.project.id).style_pin).guidance, {})

    def test_http_empty_scope_stale_approval_and_catalog_failure_truth(self):
        from .learning_worker import Worker as LearningWorker
        self.apply_sound_change("no sound for this edit only")
        queued = self.post("approve").json()["learning"]
        self.assertTrue(LearningWorker(self.parts.learning).run_once())
        empty = self.learning().json()
        self.assertFalse(empty["reviewable"])
        self.assertEqual(empty["result"]["candidates"], [])
        self.assertEqual(empty["result"]["exclusions"][0]["reason"], "current_video_only")
        with patch.object(self.parts.style_catalog.store, "version", side_effect=RuntimeError("private history")):
            response = self.learning("retry", {"revision": self.preview, "analysis_id": queued["analysis_id"]})
        self.assertEqual(response.status, 200)
        self.assertEqual((response.json()["state"], response.json()["error"]), ("failed", "catalog_unavailable"))
        failed = response.json()
        # A still-visible old preview cannot retry while an edit replacement is queued.
        from .test_edits import FixtureInterpreter
        self.parts.edits._interpreter = FixtureInterpreter({"no zoom": {"action": "zoom_off"}})
        self.parts.edits.revise(self.principal, self.project.id, self.preview, "no zoom", True)
        refusal = self.learning("retry", {"revision": self.preview, "analysis_id": failed["analysis_id"]})
        self.assertEqual((refusal.status, refusal.json()["error"]), (409, "edit_in_progress"))
        stale = self.learning().json()
        self.assertEqual(stale["state"], "stale")
        self.assertIsNone(stale["result"])
        self.assertIsNone(stale["proposal_id"])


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


@unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
class EditApiTests(unittest.TestCase):
    """The authenticated HTTP surface for starting, reading and playing a styled preview."""

    def setUp(self):
        self.fixture = ServerFixture()
        self.addCleanup(self.fixture.close)
        parts = self.fixture.composition
        self.owner = self.fixture.sign_in("creator@example.invalid")
        self.other = self.fixture.sign_in("other@example.invalid")
        self.fixture.grant("creator@example.invalid", "edit-http-grant")
        principal = self.fixture.application.principal_for(self.owner)
        self.project = parts.projects.claim(principal, "edit-http-journey").project
        attach_fixture(parts, principal, self.project, fixture_video(self.fixture.root))
        self.guidance = {"captions": CaptionGuidance(True, 70, 6.0, 3, 2, "sentence")}
        parts.style_catalog.add(self.project.account, self.project.program, "style", "1",
                                self.guidance, approved=True)
        worker = Worker(parts.cuts, FixtureEditorial(), fixture_engine(self.fixture.root))
        parts.cuts.request(principal, self.project.id)
        self.assertTrue(worker.run_once())
        self.revision = parts.cuts.status(principal, self.project.id)["review"]["id"]
        parts.cuts.approve(principal, self.project.id, self.revision)
        from .test_edits import FixtureInterpreter
        self.interpreter = FixtureInterpreter({
            "matikan efek suara": {"action": "sfx_off"},
            "make it better": {"clarify": "Which aspect should change?"},
            "change the speaker's voice": {"decline": "I cannot change the speaker's voice."},
            "captions and music": {"action": "sfx_off", "target": "sound"},
            "no music": {"action": "music_off"},
        })
        parts.edits._interpreter = self.interpreter
        self.base = f"/api/work/{self.project.id}/edit"

    def test_authenticated_status_start_media_and_boundaries(self):
        call = self.fixture.call
        parts = self.fixture.composition
        before = parts.store.snapshot(parts.access.accounts.by_address(
            "creator@example.invalid").id)

        self.assertEqual(call("GET", self.base).status, 401)
        self.assertEqual(call("GET", self.base, cookie=self.other).status, 404)
        status = call("GET", self.base, cookie=self.owner).json()
        self.assertEqual(status["stage"], "cut_review")
        self.assertTrue(status["can_start"])
        self.assertIsNone(status["review"])

        start = self.base + "/start"
        self.assertEqual(call("POST", start, body={"revision": self.revision}).status, 401)
        self.assertEqual(call("POST", start, body={"revision": self.revision},
                              cookie=self.owner, origin=None).status, 403)
        self.assertEqual(call("POST", start, body={}, cookie=self.owner).status, 400)
        self.assertEqual(call("POST", start, body={"revision": "0" * 32},
                              cookie=self.owner).json()["error"], "stale_revision")
        queued = call("POST", start, body={"revision": self.revision}, cookie=self.owner)
        self.assertEqual((queued.status, queued.json()["outcome"]), (202, "queued"))
        replay = call("POST", start, body={"revision": self.revision}, cookie=self.owner)
        self.assertEqual((replay.status, replay.json()["outcome"]), (200, "replayed"))
        self.assertEqual(replay.json()["job_id"], queued.json()["job_id"])
        self.assertEqual(call("GET", self.base, cookie=self.owner).json()["state"], "queued")

        from .edit_worker import Engine as EditEngine, Worker as EditWorker
        from .test_edits import ffmpeg_renderer
        self.assertTrue(EditWorker(parts.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        preview = call("GET", self.base, cookie=self.owner).json()
        self.assertEqual(preview["stage"], "edit_review")
        self.assertEqual(preview["review"]["cut_revision"], self.revision)
        self.assertIsNone(preview["review"]["approval"])
        self.assertEqual(preview["review"]["aspect"], "9:16")
        self.assertEqual(preview["review"]["provenance"]["guidance_digest"], canonical(
            {"style_id": "style", "version": "1", "guidance": guidance_dict(self.guidance)}))

        media = f"{self.base}/{preview['review']['id']}/video"
        self.assertEqual(call("GET", media, cookie=self.other).status, 404)
        self.assertEqual(call("GET", media, cookie=self.owner).status, 404)
        url = media + "?playback=" + preview["review"]["playback"]
        whole = call("GET", url, cookie=self.owner)
        self.assertEqual(whole.status, 200)
        self.assertEqual(whole.body[4:8], b"ftyp")
        self.assertEqual(call("HEAD", url, cookie=self.owner).body, b"")
        partial = call("GET", url, cookie=self.owner, headers={"Range": "bytes=0-19"})
        self.assertEqual((partial.status, partial.headers["Content-Range"]),
                         (206, f"bytes 0-19/{len(whole.body)}"))
        self.assertEqual(partial.body, whole.body[:20])

        opened = call("GET", f"/api/work/{self.project.id}", cookie=self.owner).json()
        self.assertEqual(opened["edit_revision"], preview["review"]["id"])
        self.assertEqual(opened["preview"]["review"]["id"], preview["review"]["id"])
        after = parts.store.snapshot(parts.access.accounts.by_address(
            "creator@example.invalid").id)
        self.assertEqual(after["masters_consumed"], before["masters_consumed"])
        self.assertEqual(after["projects_held"], before["projects_held"])
        self.assertEqual(len(parts.style_catalog._entries), 1)
        with parts.database.transaction() as connection:
            self.assertEqual(connection.execute(
                "SELECT count(*) FROM edit_revisions WHERE project_id = ?",
                (self.project.id,)).fetchone()[0], 1)

    def test_master_requires_approval_retries_and_consumes_once_at_publication(self):
        import io
        import subprocess
        import zipfile
        from .edit_worker import Engine, Worker as EditWorker
        from .master_worker import Worker as MasterWorker
        from .test_edits import ffmpeg_renderer

        call = self.fixture.call
        parts = self.fixture.composition
        base = f"/api/work/{self.project.id}/master"
        self.assertEqual(call("GET", base, cookie=self.other).status, 404)
        self.assertEqual(call("POST", base, body={"revision": "a" * 32}, cookie=self.owner).status, 409)
        call("POST", self.base + "/start", body={"revision": self.revision}, cookie=self.owner)
        self.assertTrue(EditWorker(parts.edits, Engine(renderer=ffmpeg_renderer)).run_once())
        preview = call("GET", self.base, cookie=self.owner).json()["review"]["id"]
        body = {"revision": preview}
        self.assertEqual(call("POST", base, body=body, cookie=self.owner).json()["error"], "edit_not_approved")
        self.assertEqual(call("POST", self.base + "/approve", body=body, cookie=self.owner).status, 200)
        pending = call("POST", base, body=body, cookie=self.owner)
        self.assertEqual(pending.status, 202, pending.body)
        job = pending.json()["id"]
        usage = parts.store.masters_consumed
        self.assertEqual(usage(self.project.account), 0)
        with patch("hosted.master_worker.subprocess.run", side_effect=subprocess.SubprocessError):
            self.assertTrue(MasterWorker(parts.masters).run_once())
        self.assertEqual(usage(self.project.account), 0)
        self.assertEqual(call("GET", base, cookie=self.owner).json()["renders"][0]["state"], "failed")
        retried = call("POST", base, body=body, cookie=self.owner)
        self.assertEqual((retried.status, retried.json()["id"]), (202, job))
        self.assertTrue(MasterWorker(parts.masters).run_once())
        self.assertEqual(usage(self.project.account), 1)
        self.assertEqual(call("POST", base, body=body, cookie=self.owner).status, 200)
        self.assertFalse(MasterWorker(parts.masters).run_once())
        self.assertEqual(usage(self.project.account), 1)
        url = f"{base}/{job}/video"
        self.assertEqual(call("GET", url, cookie=self.other).status, 404)
        video = call("GET", url, cookie=self.owner, headers={"Range": "bytes=0-23"})
        self.assertEqual(video.status, 206)
        self.assertEqual(video.body[4:8], b"ftyp")
        self.assertIn("attachment", video.headers["Content-Disposition"])
        self.assertEqual(call("HEAD", url, cookie=self.owner).body, b"")
        exported = call("GET", f"{base}/{job}/export", cookie=self.owner)
        with zipfile.ZipFile(io.BytesIO(exported.body)) as archive:
            self.assertTrue(archive.read("cut.edl").startswith(b"TITLE:"))
        self.assertEqual(usage(self.project.account), 1)
        project_base = base.removesuffix("/master")
        confirmation = call("POST", project_base + "/delete-preview", body={}, cookie=self.owner).json()
        removed = call("POST", project_base + "/delete", body={
            "contents": confirmation["contents"], "token": confirmation["token"]}, cookie=self.owner)
        self.assertEqual(removed.status, 200)
        self.assertEqual(call("GET", url, cookie=self.owner).status, 404)
        self.assertEqual(usage(self.project.account), 1)

    def test_master_fences_an_edit_changed_after_queueing(self):
        from .edit_worker import Engine, Worker as EditWorker
        from .master_worker import Worker as MasterWorker
        from .test_edits import ffmpeg_renderer

        call = self.fixture.call
        parts = self.fixture.composition
        call("POST", self.base + "/start", body={"revision": self.revision}, cookie=self.owner)
        self.assertTrue(EditWorker(parts.edits, Engine(renderer=ffmpeg_renderer)).run_once())
        revision = call("GET", self.base, cookie=self.owner).json()["review"]["id"]
        call("POST", self.base + "/approve", body={"revision": revision}, cookie=self.owner)
        base = f"/api/work/{self.project.id}/master"
        self.assertEqual(call("POST", base, body={"revision": revision}, cookie=self.owner).status, 202)
        call("POST", self.base + "/revise", body={
            "revision": revision, "text": "matikan efek suara", "consent": True}, cookie=self.owner)
        self.assertTrue(MasterWorker(parts.masters).run_once())
        status = call("GET", base, cookie=self.owner).json()
        self.assertEqual(status["renders"][0]["error"], "master_stale")
        self.assertEqual(parts.store.masters_consumed(self.project.account), 0)

    def test_named_style_refusal_does_not_queue_or_change_state(self):
        parts = self.fixture.composition
        parts.style_catalog._entries.clear()
        with parts.database.transaction() as connection:
            connection.execute("DELETE FROM named_styles")
        refused = self.fixture.call("POST", self.base + "/start",
                                    body={"revision": self.revision}, cookie=self.owner)
        self.assertEqual(refused.status, 409)
        self.assertEqual(refused.json()["error"], "style_not_selected")
        self.assertIn("style", (refused.json()["guidance"] or "").lower())
        with parts.database.transaction() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM edit_jobs").fetchone()[0], 0)
        self.assertEqual(self.fixture.call("GET", self.base,
                                           cookie=self.owner).json()["stage"], "cut_review")

    def test_revise_route_is_consent_gated_named_and_publishes_a_parent_link(self):
        call = self.fixture.call
        parts = self.fixture.composition
        from .edit_worker import Engine as EditEngine, Worker as EditWorker
        from .test_edits import ffmpeg_renderer

        self.assertEqual(call("POST", self.base + "/start", body={"revision": self.revision},
                              cookie=self.owner).status, 202)
        self.assertTrue(EditWorker(parts.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        preview = call("GET", self.base, cookie=self.owner).json()["review"]
        route = self.base + "/revise"
        body = {"revision": preview["id"], "text": "matikan efek suara", "consent": True}

        self.assertEqual(call("POST", route, body=body).status, 401)
        self.assertEqual(call("POST", route, body=body, cookie=self.owner, origin=None).status, 403)
        self.assertEqual(call("POST", route, body={}, cookie=self.owner).status, 400)
        self.assertEqual(call("POST", route, body={**body, "extra": 1}, cookie=self.owner).status, 400)

        no_consent = {**body, "consent": False}
        answer = call("POST", route, body=no_consent, cookie=self.owner)
        self.assertEqual((answer.status, answer.json()["error"]), (422, "revision_egress_not_consented"))
        self.assertTrue(answer.json()["guidance"])
        self.assertEqual(self.interpreter.calls, [])
        parts.edits._interpreter = None
        unavailable = call("POST", route, body=body, cookie=self.owner)
        self.assertEqual((unavailable.status, unavailable.json()["error"]),
                         (503, "interpretation_unavailable"))
        parts.edits._interpreter = self.interpreter
        for text, status, code in (("make it better", 422, "needs_clarification"),
                                   ("change the speaker's voice", 422, "unsupported_revision"),
                                   ("captions and music", 422, "provider_decision_invalid"),
                                   ("no music", 422, "no_change")):
            answer = call("POST", route, body={**body, "text": text}, cookie=self.owner)
            self.assertEqual((answer.status, answer.json()["error"]), (status, code), text)
            self.assertTrue(answer.json().get("guidance"), text)
        stale = call("POST", route, body={**body, "revision": "0" * 32}, cookie=self.owner)
        self.assertEqual((stale.status, stale.json()["error"]), (409, "stale_revision"))

        queued = call("POST", route, body=body, cookie=self.owner)
        self.assertEqual((queued.status, queued.json()["outcome"]), (202, "queued"))
        replay = call("POST", route, body=body, cookie=self.owner)
        self.assertEqual((replay.status, replay.json()["outcome"]), (200, "replayed"))
        self.assertEqual(replay.json()["job_id"], queued.json()["job_id"])
        status = call("GET", self.base, cookie=self.owner).json()
        self.assertFalse(status["can_revise"])
        self.assertTrue(status["revision_guidance"])
        self.assertTrue(status["interpreter"]["available"])
        self.assertEqual(status["interpreter"]["name"], "fixture")
        self.assertEqual(status["review"]["id"], preview["id"])
        self.assertEqual([turn["kind"] for turn in status["conversation"]],
                         ["clarification", "decline", "no_change", "revision"])

        self.assertTrue(EditWorker(parts.edits, EditEngine(renderer=ffmpeg_renderer)).run_once())
        after = call("GET", self.base, cookie=self.owner).json()
        self.assertTrue(after["can_revise"])
        self.assertEqual(after["review"]["parent"], preview["id"])
        self.assertEqual(after["review"]["target"], "sound")
        self.assertEqual(after["review"]["sfx"], "off")
        self.assertEqual(after["review"]["cut_revision"], self.revision)
        self.assertEqual(after["review"]["approval"], None)
        self.assertEqual(after["review"]["model"], "fixture")
        for revision, grant in ((preview["id"], preview["playback"]),
                                (after["review"]["id"], after["review"]["playback"])):
            media = call("GET", f"{self.base}/{revision}/video?playback={grant}", cookie=self.owner)
            self.assertEqual(media.status, 200)
        account_id = parts.access.accounts.by_address("creator@example.invalid").id
        self.assertEqual(parts.store.snapshot(account_id)["masters_consumed"], 0)
        with parts.database.transaction() as connection:
            self.assertEqual(connection.execute(
                "SELECT count(*) FROM edit_revisions WHERE project_id = ?",
                (self.project.id,)).fetchone()[0], 2)


@unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
class SetupApiTests(unittest.TestCase):
    """Browser source upload and named-style pinning over the documented HTTP surface."""

    STYLE = "style_" + "a" * 32
    OTHER_STYLE = "style_" + "b" * 32

    def setUp(self):
        self.fixture = ServerFixture()
        self.addCleanup(self.fixture.close)
        parts = self.fixture.composition
        self.owner = self.fixture.sign_in("creator@example.invalid")
        self.other = self.fixture.sign_in("other@example.invalid")
        self.fixture.grant("creator@example.invalid", "setup-http")
        self.fixture.grant("other@example.invalid", "setup-http-other")
        self.principal = self.fixture.application.principal_for(self.owner)
        self.project = parts.projects.claim(self.principal, "setup-project").project
        self.video = fixture_video(self.fixture.root)
        account = parts.access.accounts.by_address("creator@example.invalid").id
        for style_id, name in ((self.STYLE, "Documentary"), (self.OTHER_STYLE, "Punchy")):
            parts.style_catalog.add(account, self.project.program, style_id, "1", {},
                                    approved=True, name=name)
        self.base = f"/api/work/{self.project.id}"

    def raw(self, path, data, *, cookie=None, origin="default"):
        headers = {}
        if cookie:
            headers["Cookie"] = f"kembar_session={cookie}"
        if origin == "default":
            origin = self.fixture.server.url
        if origin is not None:
            headers["Origin"] = origin
        request = Request(self.fixture.server.url + path, data=data, headers=headers, method="POST")
        try:
            with self.fixture.opener.open(request, timeout=10) as response:
                return Response(response.status, dict(response.headers), response.read())
        except HTTPError as error:
            with error:
                return Response(error.code, dict(error.headers), error.read())

    def test_upload_is_private_owner_only_and_one_source(self):
        data = self.video.read_bytes()
        self.assertEqual(self.fixture.call("POST", self.base + "/source").status, 401)
        self.assertEqual(self.raw(self.base + "/source", b"x", cookie=self.owner, origin=None).status, 403)
        self.assertEqual(self.raw(self.base + "/source", b"", cookie=self.owner).status, 400)
        self.assertEqual(self.raw("/api/work/" + "f" * 32 + "/source", b"x", cookie=self.owner).status, 404)
        self.assertEqual(self.raw(self.base + "/source", b"x", cookie=self.other).status, 404)
        rejected = self.raw(self.base + "/source", b"not a video", cookie=self.owner)
        self.assertEqual(rejected.status, 422)
        self.assertEqual(rejected.json()["error"], "media_rejected")
        uploaded = self.raw(self.base + "/source", data, cookie=self.owner)
        self.assertEqual(uploaded.status, 200, uploaded.body)
        self.assertEqual(uploaded.json()["outcome"], "completed")
        self.assertTrue(uploaded.json()["project"]["has_source"])
        self.assertTrue(self.fixture.call("GET", self.base, cookie=self.owner).json()["has_source"])
        self.assertEqual(self.raw(self.base + "/source", b"x", cookie=self.owner).status, 409)

    def test_style_list_pin_and_start_cut(self):
        parts = self.fixture.composition
        account = parts.access.accounts.by_address("creator@example.invalid").id
        parts.style_catalog.add(account, self.project.program, "style_" + "c" * 32, "1", {})
        parts.style_catalog.add(account, self.project.program, "style_" + "d" * 32, "1", {},
                                approved=False, name="Hidden")
        self.assertEqual(self.fixture.call("GET", "/api/styles").status, 401)
        styles = self.fixture.call("GET", "/api/styles", cookie=self.owner).json()["styles"]
        self.assertEqual({style["id"] for style in styles}, {self.STYLE, self.OTHER_STYLE})
        self.assertEqual({style["name"] for style in styles}, {"Documentary", "Punchy"})
        self.assertEqual({style["version"] for style in styles}, {"1"})

        self.assertEqual(self.fixture.call("POST", self.base + "/style",
                                           body={"style_id": self.STYLE},
                                           cookie=self.owner).status, 400)
        pinned = self.fixture.call("POST", self.base + "/style",
                                   body={"style_id": self.STYLE, "version": "1",
                                         "instructions": "Keep it tight."}, cookie=self.owner)
        self.assertEqual(pinned.status, 200, pinned.body)
        self.assertEqual(pinned.json()["project"]["style"],
                         {"id": self.STYLE, "version": "1", "has_instructions": True})
        self.assertEqual(self.fixture.call("POST", self.base + "/style",
                                           body={"style_id": self.STYLE, "version": "1",
                                                 "instructions": "Keep it tight."},
                                           cookie=self.owner).status, 200)
        self.assertEqual(self.fixture.call("POST", self.base + "/style",
                                           body={"style_id": self.STYLE, "version": "0" * 32},
                                           cookie=self.owner).status, 409)
        self.assertEqual(self.fixture.call("POST", self.base + "/style",
                                           body={"style_id": self.OTHER_STYLE, "version": "1"},
                                           cookie=self.owner).status, 409)
        self.assertEqual(self.fixture.call("POST", self.base + "/style",
                                           body={"style_id": self.STYLE, "version": "1",
                                                 "instructions": "x" * 4001},
                                           cookie=self.owner).status, 422)
        self.assertEqual(self.fixture.call("POST", self.base + "/style",
                                           body={"style_id": self.STYLE, "version": "1"},
                                           cookie=self.other).status, 404)

        self.assertEqual(self.raw(self.base + "/source", self.video.read_bytes(),
                                  cookie=self.owner).status, 200)
        started = self.fixture.call("POST", self.base + "/cut/start", body={}, cookie=self.owner)
        self.assertEqual(started.status, 202, started.body)


@unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
class ReferenceStyleApiTests(unittest.TestCase):
    """Private reference intake, local analysis review and named style creation over HTTP."""

    def setUp(self):
        from .style_drafts import StyleDraftWorker
        self.fixture = ServerFixture()
        self.addCleanup(self.fixture.close)
        parts = self.fixture.composition
        self.owner = self.fixture.sign_in("creator@example.invalid")
        self.other = self.fixture.sign_in("other@example.invalid")
        self.fixture.grant("creator@example.invalid", "reference-http")
        self.fixture.grant("other@example.invalid", "reference-http-other")
        self.video = fixture_video(self.fixture.root)
        self.worker = StyleDraftWorker(parts.style_drafts._store, parts.admission,
                                      FixtureReferenceAnalyzer(), private_references=parts.references)
        self.fixture.server.application.style_dispatch = lambda draft_id: self.worker.run(draft_id)

    def raw(self, path, data, *, cookie=None, origin="default"):
        headers = {}
        if cookie:
            headers["Cookie"] = f"kembar_session={cookie}"
        if origin == "default":
            origin = self.fixture.server.url
        if origin is not None:
            headers["Origin"] = origin
        request = Request(self.fixture.server.url + path, data=data, headers=headers, method="POST")
        try:
            with self.fixture.opener.open(request, timeout=10) as response:
                return Response(response.status, dict(response.headers), response.read())
        except HTTPError as error:
            with error:
                return Response(error.code, dict(error.headers), error.read())

    def references(self, cookie, count=3):
        data = self.video.read_bytes()
        return [self.raw("/api/references", data, cookie=cookie).json()["reference_id"]
                for _ in range(count)]

    def test_reference_intake_is_private_and_bounded(self):
        data = self.video.read_bytes()
        self.assertEqual(self.fixture.call("POST", "/api/references").status, 401)
        self.assertEqual(self.raw("/api/references", b"x", cookie=self.owner, origin=None).status, 403)
        self.assertEqual(self.raw("/api/references", b"", cookie=self.owner).status, 400)
        rejected = self.raw("/api/references", b"not a video", cookie=self.owner)
        self.assertEqual(rejected.status, 422)
        self.assertEqual(rejected.json()["error"], "media_rejected")
        stored = self.raw("/api/references", data, cookie=self.owner)
        self.assertEqual(stored.status, 200, stored.body)
        self.assertEqual(stored.json()["outcome"], "stored")
        self.assertRegex(stored.json()["reference_id"], r"^ref_[0-9a-f]{32}$")

    def test_builtin_styles_are_listed_added_and_pinnable(self):
        from .builtin_styles import get as builtin_get

        parts = self.fixture.composition
        self.assertEqual(self.fixture.call("POST", "/api/styles/builtins/sample-card-edit",
                                           body={}).status, 401)
        catalog = self.fixture.call("GET", "/api/styles", cookie=self.owner).json()
        builtins = {entry["handle"]: entry for entry in catalog["builtin_styles"]}
        self.assertEqual(set(builtins), {"sample-50-50", "sample-card-edit", "sample-motion-design"})
        self.assertEqual({entry["name"] for entry in builtins.values()},
                         {"Card edit", "50/50", "Motion design"})
        for entry in builtins.values():
            self.assertRegex(entry["style_id"], r"^style_[0-9a-f]{32}$")
            self.assertFalse(entry["added"])
            self.assertNotIn("guidance", entry)
        unknown = self.fixture.call("POST", "/api/styles/builtins/no-such-style",
                                    body={}, cookie=self.owner)
        self.assertEqual(unknown.status, 404, unknown.body)
        self.assertEqual(unknown.json()["error"], "unknown_style")

        # A name the account already owns refuses the built-in copy, without hiding the other two.
        account = parts.access.accounts.by_address("creator@example.invalid").id
        parts.style_catalog.add(account, parts.admission.program, "style_" + "e" * 32, "1", {},
                                approved=True, name="Card edit")
        refused = self.fixture.call("POST", "/api/styles/builtins/sample-card-edit",
                                    body={}, cookie=self.owner)
        self.assertEqual(refused.status, 409, refused.body)
        self.assertEqual(refused.json()["error"], "duplicate_name")

        fifty = builtins["sample-50-50"]
        added = self.fixture.call("POST", "/api/styles/builtins/sample-50-50",
                                  body={}, cookie=self.owner)
        self.assertEqual(added.status, 200, added.body)
        self.assertEqual(added.json()["style"],
                         {"id": fifty["style_id"], "name": "50/50", "version": fifty["version"]})
        again = self.fixture.call("POST", "/api/styles/builtins/sample-50-50",
                                  body={}, cookie=self.owner)
        self.assertEqual(again.json()["style"]["id"], fifty["style_id"])

        catalog = self.fixture.call("GET", "/api/styles", cookie=self.owner).json()
        self.assertIn(fifty["style_id"], {style["id"] for style in catalog["styles"]})
        listed = {entry["handle"]: entry for entry in catalog["builtin_styles"]}
        self.assertTrue(listed["sample-50-50"]["added"])
        self.assertFalse(listed["sample-card-edit"]["added"])
        other = self.fixture.call("GET", "/api/styles", cookie=self.other).json()
        self.assertFalse({entry["handle"]: entry for entry in other["builtin_styles"]}
                         ["sample-50-50"]["added"])

        # The added built-in pins to a project through the ordinary setup route.
        project = parts.projects.claim(
            self.fixture.application.principal_for(self.owner), "builtin-edit").project
        pinned = self.fixture.call("POST", f"/api/work/{project.id}/style", cookie=self.owner,
                                   body={"style_id": fifty["style_id"], "version": fifty["version"]})
        self.assertEqual(pinned.status, 200, pinned.body)
        self.assertEqual(pinned.json()["project"]["style"]["id"], fifty["style_id"])
        self.assertEqual(builtin_get("sample-50-50").style_id, fifty["style_id"])

    def test_reference_analysis_review_and_saved_style(self):
        ids = self.references(self.owner)
        other_ids = self.references(self.other, count=1)
        draft = {"traits": ["captions", "pacing"], "instructions": "Study captions and pace.",
                 "reference_ids": ids}
        self.assertEqual(self.fixture.call("POST", "/api/styles/drafts", cookie=self.owner,
                                           body={**draft, "reference_ids": ids[:2]}).status, 400)
        self.assertEqual(self.fixture.call("POST", "/api/styles/drafts", cookie=self.owner,
                                           body={**draft, "reference_ids": ids[:2] + other_ids}).status, 400)
        created = self.fixture.call("POST", "/api/styles/drafts", cookie=self.owner, body=draft)
        self.assertEqual(created.status, 200, created.body)
        draft_id = created.json()["draft_id"]
        base = f"/api/styles/drafts/{draft_id}"
        status = self.fixture.call("GET", base, cookie=self.owner).json()
        self.assertEqual(status["outcome"], "complete", status)
        self.assertEqual(status["draft"]["captions"],
                         {"present": True, "y_pct": 59.4, "size_pct": 2.95,
                          "words_per_caption": 4, "lines": 1, "case": "lower"})
        self.assertEqual(status["draft"]["pacing"], {"cuts_per_min": 7.8})
        self.assertEqual(status["coverage"]["analyzed"], 3)
        self.assertFalse(status["approved"])
        self.assertRegex(status["version"], r"^[0-9a-f]{32}$")
        self.assertEqual(self.fixture.call("GET", base, cookie=self.other).status, 404)

        approve = {"version": status["version"]}
        self.assertEqual(self.fixture.call("POST", base + "/approve", cookie=self.owner,
                                           body={"version": "0" * 32}).status, 409)
        approved = self.fixture.call("POST", base + "/approve", cookie=self.owner, body=approve)
        self.assertEqual(approved.status, 200, approved.body)
        self.assertTrue(approved.json()["approved"])
        saved = self.fixture.call("POST", base + "/save", cookie=self.owner,
                                  body={**approve, "name": "Reference captions"})
        self.assertEqual(saved.status, 200, saved.body)
        style = saved.json()["style"]
        self.assertEqual(style["name"], "Reference captions")
        self.assertRegex(style["id"], r"^style_[0-9a-f]{32}$")
        listed = self.fixture.call("GET", "/api/styles", cookie=self.owner).json()["styles"]
        self.assertIn(style["id"], {entry["id"] for entry in listed})
        project = self.fixture.composition.projects.claim(
            self.fixture.application.principal_for(self.owner), "reference-edit").project
        pinned = self.fixture.call("POST", f"/api/work/{project.id}/style", cookie=self.owner,
                                   body={"style_id": style["id"], "version": style["version"]})
        self.assertEqual(pinned.status, 200, pinned.body)


class FixtureReferenceAnalyzer:
    """Fast deterministic measurements; it opens every private source like the real adapter."""

    def analyze(self, sources, traits, instructions):
        from .style_analysis import AnalysisReport, CaptionGuidance, PacingGuidance
        for source in sources:
            with source() as stream:
                assert stream.read(4)
        return AnalysisReport(CaptionGuidance(True, 59.4, 2.95, 4, 1, "lower"),
                              PacingGuidance(7.8),
                              tuple(range(len(sources))), tuple(range(len(sources))))
