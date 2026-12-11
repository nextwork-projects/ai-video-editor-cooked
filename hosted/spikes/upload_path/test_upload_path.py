#!/usr/bin/env python3
"""Stdlib contracts for the local upload transport. No browser, FFmpeg or network beyond loopback.

    python3 -m unittest discover -s hosted/spikes/upload_path -p 'test_*.py' -v

The media validator is a fixture: the contracts cover the transport boundary,
the cap, resume, expiry, replay, atomic publish and the bounded long poll. Real
H.264/AAC media and a real browser belong to the parent acceptance run.
"""
import hashlib
import http.client
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import threading
import time
import unittest
from datetime import timedelta
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import server  # noqa: E402
from hosted.uploads import MAX_BYTES, UploadError  # noqa: E402
from upload_common import FIXTURE_PROJECT_CAPACITY as FIXTURE_CAPACITY  # noqa: E402

PAGE = Path(__file__).with_name("page.html").read_bytes()
STATUS_KEYS = {"status", "received_bytes", "object_id", "validation"}


class AcceptVideo:
    """Fixture validator: records exactly what the callable core staged."""

    def __init__(self):
        self.seen = []

    def validate(self, path):
        path = Path(path)
        if not path.is_file():
            raise AssertionError("the validator must receive staged bytes")
        self.seen.append(path.read_bytes())


class RejectVideo:
    def validate(self, path):
        raise UploadError("media_rejected", "Upload a complete video supported by this service.")


class BlockingVideo:
    """Holds validation open so a concurrent cancel and poll can be observed."""

    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()

    def validate(self, path):
        self.entered.set()
        if not self.release.wait(10):
            raise AssertionError("validation was never released")


class Harness(unittest.TestCase):
    max_bytes = 8192
    ttl = timedelta(minutes=15)
    reject_media = False
    wait_max = 2.0

    def make_validator(self):
        return RejectVideo() if self.reject_media else AcceptVideo()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.clock = server.Clock()
        self.validator = self.make_validator()
        self.fixture = server.build_fixture(
            Path(self.temp.name) / "private", validator=self.validator, clock=self.clock,
            ttl=self.ttl, max_bytes=self.max_bytes)
        self.server = server.UploadServer(self.fixture, PAGE, wait_max=self.wait_max,
                                          sweep_interval=3600, log_requests=False)
        self.addCleanup(self.server.close)
        self.server.start()

    # -------------------------------------------------------------- HTTP helper
    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=15)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            raw = response.read()
            return response.status, {key.lower(): value for key, value in response.getheaders()}, raw
        finally:
            connection.close()

    def body(self, method, path, payload=None, headers=None):
        status, response_headers, raw = self.request(method, path, payload, headers)
        try:
            decoded = json.loads(raw) if raw else {}
        except ValueError:
            decoded = {"raw": raw}
        return status, response_headers, decoded

    # ------------------------------------------------------------ domain helper
    def create(self, size):
        status, _, body = self.body("POST", "/api/uploads",
                                    json.dumps({"bytes": size}).encode("utf-8"),
                                    {"Content-Type": "application/json"})
        self.assertEqual(status, 201, body)
        self.assertRegex(body["upload_id"], r"^[0-9a-f]{64}$")
        self.assertIsInstance(body["token"], str)
        self.assertGreaterEqual(len(body["token"]), 32)
        self.assertEqual(body["total"], size)
        return body

    @staticmethod
    def path(session, suffix="", *, wait=""):
        query = f"?token={session['token']}"
        if wait:
            query += f"&wait={wait}"
        return f"/api/uploads/{session['upload_id']}{suffix}{query}"

    def put(self, session, start, end, payload, total=None):
        header = f"bytes {start}-{end}/{session['total'] if total is None else total}"
        return self.request("PUT", self.path(session), payload,
                            {"Content-Range": header,
                             "Content-Type": "application/octet-stream"})

    def upload(self, payload):
        session = self.create(len(payload))
        split = max(1, len(payload) // 2)
        for start in range(0, len(payload), split):
            end = min(len(payload), start + split) - 1
            status, _, raw = self.put(session, start, end, payload[start:end + 1])
            self.assertEqual(status, 200, raw)
        return session

    def complete(self, session):
        return self.body("POST", self.path(session, "/complete"))

    def status_of(self, session):
        status, _, body = self.body("GET", self.path(session))
        self.assertEqual(status, 200, body)
        return body

    def blobs(self):
        return sorted(self.fixture.objects_root.glob("*.blob"))

    def parts(self):
        return sorted(self.fixture.transport_root.glob("*.part"))


class LifecycleTests(Harness):
    def test_exact_boundary_publishes_once_with_hash_and_download(self):
        payload = (b"video-byte-" * 800)[: self.max_bytes]
        self.assertEqual(len(payload), self.max_bytes)
        session = self.upload(payload)
        status, headers, complete = self.complete(session)
        self.assertEqual(status, 200, complete)
        self.assertEqual(complete["status"], "published")
        self.assertEqual(complete["validation"], "accepted")
        self.assertEqual(complete["received_bytes"], self.max_bytes)
        self.assertRegex(complete["object_id"], r"^raw_[0-9a-f]{64}$")
        self.assertEqual(complete["sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(self.validator.seen, [payload])
        self.assertEqual(len(self.blobs()), 1)
        self.assertEqual(self.parts(), [])

        status, download_headers, raw = self.request(
            "GET", f"/api/objects/{complete['object_id']}?token={session['token']}")
        self.assertEqual(status, 200)
        self.assertEqual(raw, payload)
        self.assertEqual(int(download_headers["content-length"]), self.max_bytes)

        status, _, replay = self.complete(session)
        self.assertEqual(status, 200, replay)
        self.assertTrue(replay["replay"])
        self.assertEqual(replay["object_id"], complete["object_id"])
        self.assertEqual(len(self.blobs()), 1)
        self.assertEqual(len(self.validator.seen), 1)

        projected = self.status_of(session)
        self.assertEqual(set(projected), STATUS_KEYS)
        self.assertEqual(projected, {"status": "published", "received_bytes": self.max_bytes,
                                     "object_id": complete["object_id"],
                                     "validation": "accepted"})

    def test_one_byte_over_the_cap_is_refused_and_removes_partial(self):
        session = self.create(self.max_bytes)
        payload = b"x" * (self.max_bytes + 1)
        status, headers, body = self.body(
            "PUT", self.path(session), payload,
            {"Content-Range": f"bytes 0-{self.max_bytes}/*",
             "Content-Type": "application/octet-stream"})
        self.assertEqual(status, 413, body)
        self.assertEqual(body["error"], "file_too_large")
        self.assertEqual(self.parts(), [])
        self.assertEqual(self.blobs(), [])
        self.assertEqual(self.status_of(session), {
            "status": "rejected", "received_bytes": 0, "object_id": None,
            "validation": "rejected"})
        status, _, after = self.body("PUT", self.path(session), b"x",
                                     {"Content-Range": "bytes 0-0/*"})
        self.assertEqual(status, 409, after)

    def test_declared_length_over_the_cap_is_refused_before_any_bytes(self):
        status, _, body = self.body("POST", "/api/uploads",
                                    json.dumps({"bytes": self.max_bytes + 1}).encode("utf-8"),
                                    {"Content-Type": "application/json"})
        self.assertEqual(status, 422, body)
        self.assertEqual(body["error"], "invalid_length")
        self.assertEqual(self.parts(), [])
        self.assertEqual(self.blobs(), [])

    def test_resume_continues_from_the_server_offset(self):
        payload = bytes(range(256)) * 12
        self.assertGreater(len(payload), 2000)
        session = self.create(len(payload))
        status, _, raw = self.put(session, 0, 999, payload[:1000])
        self.assertEqual(status, 200, raw)
        status, headers, body = self.body(
            "PUT", self.path(session), payload[:1000],
            {"Content-Range": f"bytes 0-999/{session['total']}"})
        self.assertEqual(status, 409, body)
        self.assertEqual(body["error"], "offset_mismatch")
        self.assertEqual(headers["upload-offset"], "1000")
        status, headers, raw = self.request("HEAD", self.path(session))
        self.assertEqual(status, 200)
        self.assertEqual(headers["upload-offset"], "1000")
        self.assertEqual(headers["upload-length"], str(len(payload)))
        status, _, raw = self.put(session, 1000, len(payload) - 1, payload[1000:])
        self.assertEqual(status, 200, raw)
        status, _, complete = self.complete(session)
        self.assertEqual(status, 200, complete)
        self.assertEqual(complete["status"], "published")
        self.assertEqual(self.validator.seen, [payload])
        self.assertEqual(len(self.blobs()), 1)

    def test_completion_before_all_bytes_is_refused(self):
        session = self.create(10)
        self.assertEqual(self.put(session, 0, 4, b"video")[0], 200)
        status, headers, body = self.complete(session)
        self.assertEqual(status, 409, body)
        self.assertEqual(body["error"], "incomplete")
        self.assertEqual(headers["upload-offset"], "5")
        self.assertEqual(self.status_of(session)["status"], "uploading")

    def test_cancel_removes_partial_and_refuses_more_bytes(self):
        session = self.create(100)
        self.assertEqual(self.put(session, 0, 49, b"v" * 50)[0], 200)
        status, _, body = self.body("POST", self.path(session, "/cancel"))
        self.assertEqual(status, 200, body)
        self.assertEqual(body["status"], "cancelled")
        self.assertEqual(self.parts(), [])
        status, _, body = self.body("PUT", self.path(session), b"v",
                                    {"Content-Range": "bytes 50-50/100"})
        self.assertEqual(status, 409, body)
        self.assertEqual(self.status_of(session)["status"], "cancelled")
        self.assertEqual(self.blobs(), [])

    def test_invalid_media_is_not_lifecycle_success(self):
        """Invalid media is covered by RejectedMediaTests; a successful validator never rejects."""
        session = self.upload(b"valid fixture bytes")
        status, _, body = self.complete(session)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["validation"], "accepted")
        self.assertEqual(self.validator.seen, [b"valid fixture bytes"])

    def test_each_accepted_upload_uses_a_fresh_fixture_project_and_publishes_one_object(self):
        first = self.upload(b"first accepted upload")
        status, _, body = self.complete(first)
        self.assertEqual(status, 200, body)
        second = self.upload(b"second accepted upload")
        status, _, body = self.complete(second)
        self.assertEqual(status, 200, body)
        self.assertNotEqual(first["upload_id"], second["upload_id"])
        self.assertEqual(len(self.blobs()), 2)
        self.assertEqual(self.parts(), [])

    def test_failed_publication_leaves_no_object_and_a_later_upload_publishes(self):
        payload = b"recoverable" * 40
        session = self.upload(payload)
        with patch("hosted.uploads.os.link", side_effect=OSError("publish failed")):
            status, _, body = self.complete(session)
        self.assertEqual(status, 422, body)
        self.assertEqual(body["status"], "rejected")
        self.assertEqual(self.blobs(), [])
        self.assertEqual(self.parts(), [])

        again = self.upload(payload)
        status, _, body = self.complete(again)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["status"], "published")
        self.assertEqual(len(self.blobs()), 1)
        self.assertEqual(self.validator.seen[-1], payload)


class RejectedMediaTests(Harness):
    reject_media = True

    def test_invalid_media_at_the_byte_boundary_is_size_accepted_media_rejected(self):
        payload = b"x" * self.max_bytes
        session = self.upload(payload)
        status, _, body = self.complete(session)
        self.assertEqual(status, 422, body)
        self.assertEqual(body["status"], "rejected")
        self.assertEqual(body["error"], "media_rejected")
        self.assertEqual(body["received_bytes"], self.max_bytes)
        self.assertEqual(self.blobs(), [])


class ValidationRaceTests(Harness):
    def make_validator(self):
        return BlockingVideo()

    def test_cancel_and_long_poll_during_validation_never_create_two_objects(self):
        payload = b"one publish only"
        session = self.upload(payload)
        answer = {}

        def finish():
            answer["status"], _, answer["body"] = self.complete(session)

        poll = {}

        def observe():
            poll["status"], _, poll["body"] = self.body("GET", self.path(session, wait="1"))

        worker = threading.Thread(target=finish, daemon=True)
        watcher = threading.Thread(target=observe, daemon=True)
        worker.start()
        watcher.start()
        self.assertTrue(self.validator.entered.wait(5))
        status, _, body = self.body("POST", self.path(session, "/cancel"))
        self.assertEqual(status, 409, body)
        self.assertEqual(body["error"], "in_progress")
        self.validator.release.set()
        worker.join(10)
        watcher.join(10)
        self.assertFalse(worker.is_alive())
        self.assertFalse(watcher.is_alive())
        self.assertEqual(answer["status"], 200, answer)
        self.assertEqual(answer["body"]["status"], "published")
        self.assertEqual(set(poll["body"]), STATUS_KEYS)
        self.assertEqual(poll["body"]["status"], "published")
        self.assertEqual(poll["body"]["object_id"], answer["body"]["object_id"])
        self.assertEqual(len(self.blobs()), 1)


class ExpiryAndTokenTests(Harness):
    ttl = timedelta(minutes=5)

    def test_unknown_wrong_token_and_expired_are_indistinguishable(self):
        session = self.create(100)
        self.assertEqual(self.put(session, 0, 49, b"v" * 50)[0], 200)
        missing = "0" * 64
        status, _, unknown = self.body("GET", f"/api/uploads/{missing}?token={session['token']}")
        self.assertEqual(status, 404)
        status, _, wrong = self.body("GET", f"/api/uploads/{session['upload_id']}?token=wrong")
        self.assertEqual(status, 404)
        self.assertEqual(unknown, wrong)

        self.clock.at += self.ttl + timedelta(seconds=1)
        status, _, expired = self.body("GET", self.path(session))
        self.assertEqual(status, 404)
        self.assertEqual(expired, wrong)
        self.assertEqual(self.parts(), [])
        self.assertEqual(self.blobs(), [])
        status, _, late = self.body("PUT", self.path(session), b"v",
                                    {"Content-Range": "bytes 50-50/100"})
        self.assertEqual(status, 404, late)

    def test_expiry_after_publish_stops_the_token_and_keeps_the_object(self):
        session = self.upload(b"published")
        status, _, body = self.complete(session)
        self.assertEqual(status, 200, body)
        self.assertEqual(len(self.blobs()), 1)
        self.clock.at += self.ttl + timedelta(seconds=1)
        status, _, gone = self.body("GET", self.path(session))
        self.assertEqual(status, 404)
        self.assertEqual(len(self.blobs()), 1)
        status, _, gone = self.body(
            "GET", f"/api/objects/{body['object_id']}?token={session['token']}")
        self.assertEqual(status, 404)


class LongPollTests(Harness):
    def test_long_poll_wakes_on_terminal_state_with_only_the_projection(self):
        payload = b"terminal-state"
        session = self.create(len(payload))
        self.assertEqual(self.put(session, 0, len(payload) - 1, payload)[0], 200)
        answer = {}

        def poll():
            answer["status"], _, answer["body"] = self.body(
                "GET", self.path(session, wait="1"))

        thread = threading.Thread(target=poll, daemon=True)
        started = time.monotonic()
        thread.start()
        time.sleep(0.15)
        self.assertEqual(self.complete(session)[0], 200)
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertLess(time.monotonic() - started, 1.5)
        self.assertEqual(answer["status"], 200)
        self.assertEqual(set(answer["body"]), STATUS_KEYS)
        self.assertEqual(answer["body"]["status"], "published")
        self.assertEqual(answer["body"]["validation"], "accepted")
        self.assertEqual(answer["body"]["received_bytes"], len(payload))
        self.assertRegex(answer["body"]["object_id"], r"^raw_[0-9a-f]{64}$")

    def test_long_poll_is_bounded(self):
        self.server.app.wait_max = 0.3
        session = self.create(100)
        started = time.monotonic()
        status, _, body = self.body("GET", self.path(session, wait="1"))
        elapsed = time.monotonic() - started
        self.assertEqual(status, 200)
        self.assertGreaterEqual(elapsed, 0.25)
        self.assertLess(elapsed, 2.0)
        self.assertEqual(set(body), STATUS_KEYS)
        self.assertEqual(body["status"], "uploading")
        self.assertEqual(body["received_bytes"], 0)

    def test_long_poll_unknown_id_and_wrong_token_are_identical(self):
        status, _, unknown = self.body("GET", f"/api/uploads/{'a' * 64}?token=missing&wait=1")
        self.assertEqual(status, 404)
        session = self.create(10)
        status, _, wrong = self.body(
            "GET", f"/api/uploads/{session['upload_id']}?token=missing&wait=1")
        self.assertEqual(status, 404)
        self.assertEqual(unknown, wrong)
        self.assertEqual(unknown, {"error": "not_found"})

    def test_long_poll_expiry_during_the_wait_is_not_found(self):
        session = self.create(100)
        self.assertEqual(self.put(session, 0, 49, b"v" * 50)[0], 200)
        answer = {}

        def poll():
            answer["status"], _, answer["body"] = self.body(
                "GET", self.path(session, wait="1"))

        thread = threading.Thread(target=poll, daemon=True)
        thread.start()
        time.sleep(0.15)
        self.clock.at += self.ttl + timedelta(seconds=1)
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(answer["status"], 404)
        self.assertEqual(answer["body"], {"error": "not_found"})
        self.assertEqual(self.parts(), [])

    def test_wait_bound_is_at_most_ten_minutes(self):
        self.assertEqual(server.MAX_WAIT_SECONDS, 600.0)
        self.assertLessEqual(self.server.app.wait_max, server.MAX_WAIT_SECONDS)


class PageAndSafetyTests(Harness):
    def test_page_is_self_contained_and_vanilla(self):
        status, headers, raw = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertTrue(headers["content-type"].startswith("text/html"))
        self.assertIn("default-src 'none'", headers["content-security-policy"])
        text = raw.decode("utf-8", "replace")
        self.assertIn("Content-Range", text)
        self.assertIn("Resume", text)
        self.assertIn("Cancel", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)
        self.assertNotIn("<script src", text)
        for framework in ("react", "vue", "jquery", "svelte", "angular", "bootstrap"):
            self.assertNotIn(framework, text.lower())

    def test_foreign_host_or_origin_is_refused(self):
        status, _, body = self.body("GET", "/", headers={"Host": "evil.example"})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "request_forbidden")
        status, _, body = self.body(
            "GET", "/", headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)
        status, _, body = self.body(
            "POST", "/api/uploads", b"{}",
            {"Origin": "http://evil.example", "Content-Type": "application/json"})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "request_forbidden")

    def test_object_ids_are_opaque_and_traversal_is_not_found(self):
        session = self.create(10)
        for path in ("/api/objects/../../etc/passwd", "/api/objects/raw_../x",
                     f"/api/objects/raw_{'a' * 64}", "/api/uploads/not-an-id"):
            status, _, body = self.body("GET", f"{path}?token={session['token']}")
            self.assertEqual(status, 404, path)
            self.assertEqual(body, {"error": "not_found"})

    def test_server_binds_ipv4_loopback_only(self):
        with self.assertRaises(ValueError):
            server.UploadServer(self.fixture, PAGE, host="0.0.0.0")
        with self.assertRaises(ValueError):
            server.UploadServer(self.fixture, PAGE, host="::1")

    def test_cap_is_imported_not_redefined(self):
        self.assertIs(server.MAX_BYTES, MAX_BYTES)
        self.assertEqual(MAX_BYTES, 2_000_000_000)

    def test_private_root_is_owner_only_and_refuses_a_git_worktree(self):
        with self.assertRaises(ValueError):
            server.private_root(ROOT / "should-not-exist-upload-root")
        self.assertFalse((ROOT / "should-not-exist-upload-root").exists())
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(self.fixture.private_root.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(self.fixture.objects_root.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(self.fixture.transport_root.stat().st_mode), 0o700)


class PublisherContractTests(Harness):
    def test_published_file_is_immutable_on_posix(self):
        session = self.upload(b"immutable-object")
        status, _, body = self.complete(session)
        self.assertEqual(status, 200, body)
        source = self.blobs()[0]
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(source.stat().st_mode), 0o400)
        self.assertEqual(source.stat().st_size, len(b"immutable-object"))


class RequestShapeTests(unittest.TestCase):
    """The refusals the adapter implements must stay refusals."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.fixture = server.build_fixture(Path(self.temp.name) / "root",
                                            validator=AcceptVideo())
        self.app = server.App(self.fixture, b"<html></html>", log_requests=False)
        self.httpd = server.UploadServer(self.fixture, b"<html></html>", port=0,
                                         log_requests=False)
        self.addCleanup(self.httpd.close)
        self.httpd.start()
        self.base = f"http://{self.httpd.host}:{self.httpd.port}"

    def call(self, method, path, body=None, headers=None):
        import urllib.request, urllib.error
        request = urllib.request.Request(self.base + path, data=body, method=method)
        request.add_header("Origin", self.base)
        for key, value in (headers or {}).items():
            request.add_header(key, value)
        try:
            with urllib.request.urlopen(request, timeout=20) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def new_session(self):
        status, body = self.call("POST", "/api/uploads", json.dumps({"bytes": 16}).encode(),
                                 {"Content-Type": "application/json"})
        self.assertEqual(status, 201)
        return json.loads(body)

    def test_range_and_length_refusals(self):
        created = self.new_session()
        path = f"/api/uploads/{created['upload_id']}?token={created['token']}"
        cases = [
            ("bytes 5-3/16", b"", 416),          # end before start
            ("bytes 0-15/32", b"x" * 16, 400),   # total disagrees with the declaration
            ("bytes 0-17/16", b"x" * 18, 400),   # range past the declared total
            ("bytes 0-3/16", b"xx", 400),        # body length disagrees with the range
            ("not a range", b"x", 400),
        ]
        for content_range, body, expected in cases:
            with self.subTest(content_range=content_range):
                status, _ = self.call("PUT", path, body,
                                      {"Content-Range": content_range,
                                       "Content-Length": str(len(body))})
                self.assertEqual(status, expected)

    def test_token_and_shape_refusals(self):
        created = self.new_session()
        long_token = "x" * 200
        statuses = [
            self.call("GET", f"/api/uploads/{created['upload_id']}?token={long_token}")[0],
            self.call("GET", "/api/uploads/not-an-id?token=x")[0],
            self.call("DELETE", "/api/uploads")[0],
            self.call("OPTIONS", "/api/uploads")[0],
        ]
        self.assertEqual(statuses, [404, 404, 405, 405])
        for body, expected in ((b"not json", 400), (b"[]", 400), (b'{"bytes": true}', 422)):
            with self.subTest(body=body):
                status, _ = self.call("POST", "/api/uploads", body,
                                      {"Content-Type": "application/json"})
                self.assertEqual(status, expected)

    def test_cap_uses_one_ceiling(self):
        status, _ = self.call("POST", "/api/uploads", json.dumps({"bytes": MAX_BYTES + 1}).encode(),
                              {"Content-Type": "application/json"})
        self.assertEqual(status, 422)
        self.assertEqual(self.app.sessions.ceiling, MAX_BYTES)


class SessionAccountingTests(unittest.TestCase):
    def test_fixture_capacity_bounds_sessions_and_is_reported(self):
        """Each session claims one fixture project, so the fixture capacity is the limit."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = server.build_fixture(Path(tmp) / "root", validator=AcceptVideo())
            self.assertEqual(fixture.projects.saved(fixture.principal).projects, ())
            app = server.App(fixture, b"<html></html>", log_requests=False)
            for index in range(FIXTURE_CAPACITY):
                session, _token = app.sessions.create(8)
                self.assertEqual(len(session.id), 64, index)
            with self.assertRaises(server.Refused) as caught:
                app.sessions.create(8)
            self.assertEqual(caught.exception.code, "upload_unavailable")


class FaultDropTests(unittest.TestCase):
    """The test-only hook the acceptance run uses must be inert unless asked for."""

    def test_fault_hook_is_off_by_default_and_close_is_safe_without_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = server.build_fixture(Path(tmp) / "root")
            httpd = server.UploadServer(fixture, b"<html></html>", port=0)
            try:
                self.assertIsNone(httpd.app.fault_drop_at)
            finally:
                httpd.close()   # must not block when serve_forever never started

    def test_fault_drop_refuses_out_of_range_values(self):
        for value in ("0", "-1", str(MAX_BYTES), str(MAX_BYTES + 1)):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(SystemExit) as caught:
                    server.main(["--private-root", str(Path(tmp) / "root"),
                                 "--fault-drop-at", value])
                self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
