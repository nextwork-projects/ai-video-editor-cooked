"""Upload contracts use real identity/admission/projects and private filesystem objects.

Run stdlib contracts: python3 -m unittest hosted.test_uploads.UploadTests
Run required media checks: python3 -m hosted.test_uploads --require-media
"""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Barrier, Event
from unittest.mock import patch

from hosted import test_projects as project_contract
from hosted.access import InMemoryWaitlist, Principal
from hosted.admission import PRODUCTION, new_admission
from hosted.entitlements import PROGRAM, Entitlements
from hosted.projects import DELETED, DeleteResult, InMemoryProjects, Projects, STALE_CONFIRMATION
from hosted.uploads import (
    MAX_BYTES, FFmpegValidator, MediaConfig, PrivateLocalObjects, UploadError, UploadResult, Uploads,
)

NOW = project_contract.NOW


class AcceptVideo:
    """Contract fixture only. Real media suite below uses FFprobe and FFmpeg."""

    def validate(self, path):
        if not Path(path).is_file():
            raise AssertionError("validator must receive staged bytes")


class Unreadable:
    def read(self, size):
        raise AssertionError("unauthorized/replayed requests must not read bytes")


class Fixture:
    sign_in = project_contract.ProjectsTests.sign_in
    grant = project_contract.ProjectsTests.grant
    policy = project_contract.ProjectsTests.policy

    def setUp(self):
        project_contract.ProjectsTests.setUp(self)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private"
        self.objects = PrivateLocalObjects(self.root)
        self.validator = AcceptVideo()
        claimed = self.projects.claim(self.creator, "upload-target").project
        self.project = replace(claimed, stage="cut", instructions=("saved instruction",),
                               results=("existing-result",))
        self.masters.append_master_consumption(self.creator.account, at=NOW, reference="prior-master")
        self.store = InMemoryProjects([self.project], master_history=self.masters)
        self.projects = Projects(self.store, self.admission, Entitlements(self.policies, self.store), clock=self.clock)
        self.uploads = self.service()
        self.before = self.store.snapshot(self.creator.account)

    def service(self, *, admission=None, validator=None, objects=None):
        return Uploads(self.store, admission or self.admission, objects or self.objects,
                       validator or self.validator, ttl=timedelta(minutes=15), clock=self.clock)

    def begin(self, length=5):
        result = self.uploads.begin(self.creator, self.project.id, length)
        self.assertEqual(result.outcome, "ready")
        return result.intent_id

    def send(self, data=b"video"):
        return self.uploads.receive(self.creator, self.begin(len(data)), io.BytesIO(data))

    def unchanged(self):
        self.assertEqual(self.projects.open(self.creator, self.project.id), self.project)
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)
        self.assertEqual(tuple(self.root.iterdir()), ())


class UploadTests(Fixture, unittest.TestCase):
    def test_failed_descriptor_wrap_and_unlink_remain_pending_until_reconcile(self):
        with patch("hosted.uploads.os.fdopen", side_effect=OSError("wrap failed")), \
                patch.object(Path, "unlink", side_effect=OSError("unlink failed")):
            result = self.send()
            self.assertTrue(result.cleanup_pending)
            self.assertEqual(self.uploads.pending_cleanup(), (result.intent_id,))
            self.assertEqual([p.suffix for p in self.root.iterdir()], [".part"])
        self.assertFalse(self.uploads.reconcile()[0].cleanup_pending)
        self.assertEqual(self.uploads.pending_cleanup(), ())
        self.unchanged()

    def test_eof_expiry_does_not_start_validation(self):
        source = io.BytesIO(b"video")

        class LateEOF:
            def read(inner, size):
                value = source.read(size)
                if not value:
                    self.clock.at += timedelta(minutes=15)
                return value

        with patch.object(self.validator, "validate") as validate:
            result = self.uploads.receive(self.creator, self.begin(), LateEOF())
            self.assertEqual(result.reason, "upload_expired")
            validate.assert_not_called()
        self.unchanged()

    def test_clock_failure_is_unavailable_and_maintenance_can_retry(self):
        first, second = self.begin(), self.begin()
        clock = self.uploads._clock
        with patch.object(self.uploads, "_clock", side_effect=OSError("clock failed")):
            self.assertEqual(self.uploads.status(self.creator, first).reason, "upload_unavailable")
            self.assertEqual([r.reason for r in self.uploads.reconcile()],
                             ["upload_unavailable", "upload_unavailable"])
        self.clock.at += timedelta(minutes=15)
        # A transient clock error on one intent does not stop the second one expiring.
        with patch.object(self.uploads, "_clock", side_effect=[OSError("first failed"), clock()]):
            results = self.uploads.reconcile()
            self.assertEqual([r.reason for r in results], ["upload_unavailable", "upload_expired"])
        self.assertEqual(self.uploads.reconcile()[0].intent_id, first)
        self.assertEqual(self.uploads.reconcile(), ())
        self.unchanged()

    def test_success_reopen_stable_retry_preserves_work_and_usage(self):
        intent = self.begin()
        result = self.uploads.receive(self.creator, intent, io.BytesIO(b"video"))
        self.assertEqual(result.outcome, "completed")
        self.assertRegex(result.source, r"^raw_[0-9a-f]{64}$")
        self.assertEqual(self.projects.open(self.creator, self.project.id), replace(self.project, source=result.source))
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)
        for operation in (self.uploads.status, self.uploads.cleanup):
            self.assertEqual(operation(self.creator, intent), result)
        self.clock.at += timedelta(days=1)
        self.assertEqual(self.uploads.receive(self.creator, intent, Unreadable()), result)
        self.assertEqual(len(tuple(self.root.iterdir())), 1)
        final = next(self.root.iterdir())
        self.assertEqual(final.read_bytes(), b"video")
        if os.name != "nt":
            self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)
            self.assertEqual(final.stat().st_mode & 0o777, 0o400)
        self.assertEqual(self.uploads.pending_cleanup(), ())

    def test_invalid_count_purpose_length_and_occupied_source(self):
        for kwargs in ({"file_count": 0}, {"file_count": 2}, {"file_count": True}, {"purpose": "reference"}):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.uploads.begin(self.creator, self.project.id, 5, **kwargs).outcome, "denied")
        for length in (None, 0, -1, MAX_BYTES + 1, True, "5"):
            self.assertEqual(self.uploads.begin(self.creator, self.project.id, length).reason, "invalid_length")
        self.unchanged()
        self.send()
        self.assertEqual(self.uploads.begin(self.creator, self.project.id, 5).reason, "source_occupied")

    def test_missing_and_foreign_projects_intents_and_programs_are_indistinguishable(self):
        self.grant(self.admission, self.other)
        intent = self.begin()
        missing = self.uploads.begin(self.other, "missing", 5)
        self.assertEqual(self.uploads.begin(self.other, self.project.id, 5), missing)
        for operation in (self.uploads.status, self.uploads.cleanup):
            self.assertEqual(operation(self.other, intent), operation(self.other, "missing"))
        self.assertEqual(self.uploads.receive(self.other, intent, Unreadable()),
                         self.uploads.receive(self.other, "missing", Unreadable()))
        beta = new_admission(PRODUCTION, self.access.waitlist, self.access.accounts, program="beta")
        self.grant(beta, self.creator)
        application = self.service(admission=beta)
        self.assertEqual(application.begin(self.creator, self.project.id, 5).reason, "unknown_project")
        # The same intent inventory still cannot be accessed from a different bound program.
        application._intents = self.uploads._intents
        self.assertEqual(application.receive(self.creator, intent, Unreadable()).reason, "unknown_upload")
        self.unchanged()

    def test_invalid_identity_and_lost_admission_deny_before_read_and_completed_replay(self):
        intent = self.begin()
        for principal in (None, "creator", Principal("unknown", self.creator.address, "s", NOW),
                          Principal(self.creator.account, self.other.address, "s", NOW)):
            self.assertEqual(self.uploads.receive(principal, intent, Unreadable()).reason, "no_identity_context")
        pending = self.service(admission=new_admission(PRODUCTION, self.access.waitlist, self.access.accounts))
        self.assertEqual(pending.begin(self.creator, self.project.id, 5).reason, "paid_access_pending")
        completed = self.uploads.receive(self.creator, intent, io.BytesIO(b"video"))
        self.admission.waitlist = InMemoryWaitlist([])
        for result in (self.uploads.begin(self.creator, self.project.id, 5),
                       self.uploads.receive(self.creator, intent, Unreadable()),
                       self.uploads.status(self.creator, intent), self.uploads.cleanup(self.creator, intent)):
            self.assertEqual(result.outcome, "denied")
            self.assertIsNone(result.source)
            self.assertIsNone(result.intent_id)
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, completed.source)

    def test_admission_loss_during_validation_cleans_without_attachment(self):
        with patch.object(self.validator, "validate", side_effect=lambda path: setattr(
                self.admission, "waitlist", InMemoryWaitlist([]))):
            result = self.send()
        self.assertEqual(result.outcome, "denied")
        self.unchanged()

    def test_exact_completion_and_read_errors_never_attach(self):
        class Broken:
            def __init__(self):
                self.first = True

            def read(self, size):
                if self.first:
                    self.first = False
                    return b"v"
                raise OSError("interrupted")

        for stream, reason in ((io.BytesIO(b"vid"), "length_mismatch"),
                               (io.BytesIO(b"videos"), "length_mismatch"),
                               (Broken(), "upload_failed"), (io.BytesIO(), "length_mismatch")):
            with self.subTest(reason=reason):
                intent = self.begin()
                result = self.uploads.receive(self.creator, intent, stream)
                self.assertEqual(result.reason, reason)
                self.assertFalse(result.cleanup_pending)
                self.assertEqual(self.uploads.receive(self.creator, intent, Unreadable()), result)
                self.unchanged()

    def test_nonbinary_and_unbounded_streams_rejected(self):
        class IgnoresBound:
            def read(self, size):
                return b"x" * (size + 1)

        for stream in (io.StringIO("video"), IgnoresBound()):
            self.assertEqual(self.uploads.receive(self.creator, self.begin(), stream).reason, "invalid_stream")
            self.unchanged()

    def test_decimal_boundary_streams_use_server_read_bytes(self):
        # Sparse sink avoids writing 2 GB of allocated disk blocks. All bytes still pass
        # through receive's real bounded read/count loop and filesystem finalization.
        original = self.objects.create

        class SparseSink:
            def __init__(self, key):
                self.file = original(key)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.file.close()

            def write(self, chunk):
                self.file.seek(len(chunk), 1)
                self.file.truncate()
                return len(chunk)

            def flush(self):
                self.file.flush()

            def fileno(self):
                return self.file.fileno()

        class SizedStream:
            def __init__(self, remaining):
                self.remaining, self.read_bytes, self.largest = remaining, 0, 0

            def read(self, bound):
                self.largest = max(self.largest, bound)
                count = min(bound, self.remaining)
                self.remaining -= count
                self.read_bytes += count
                return b"x" * count

        with patch.object(self.objects, "create", side_effect=SparseSink):
            too_large = SizedStream(MAX_BYTES + 1)
            result = self.uploads.receive(self.creator, self.begin(MAX_BYTES), too_large)
            self.assertEqual(result.reason, "file_too_large")
            self.assertEqual(too_large.read_bytes, MAX_BYTES + 1)
            self.unchanged()
            exact = SizedStream(MAX_BYTES)
            result = self.uploads.receive(self.creator, self.begin(MAX_BYTES), exact)
            self.assertEqual(result.outcome, "completed")
            self.assertEqual(exact.read_bytes, MAX_BYTES)
            self.assertLessEqual(exact.largest, 1024 * 1024)
            self.assertEqual(next(self.root.iterdir()).stat().st_size, MAX_BYTES)

    def test_expiry_before_receive_during_read_and_after_validation(self):
        intent = self.begin()
        self.clock.at += timedelta(minutes=15)
        self.assertEqual(self.uploads.receive(self.creator, intent, Unreadable()).reason, "upload_expired")
        self.unchanged()
        original_read = io.BytesIO(b"video")

        class SlowRead:
            def read(inner, size):
                self.clock.at += timedelta(minutes=15)
                return original_read.read(size)

        self.assertEqual(self.uploads.receive(self.creator, self.begin(), SlowRead()).reason, "upload_expired")
        self.unchanged()
        with patch.object(self.validator, "validate", side_effect=lambda path: setattr(
                self.clock, "at", self.clock.at + timedelta(minutes=15))):
            self.assertEqual(self.send().reason, "upload_expired")
        self.unchanged()

    def test_abandoned_expiry_status_cancellation_and_repeated_cleanup(self):
        cancelled = self.begin()
        self.assertEqual(self.uploads.cleanup(self.creator, cancelled).reason, "upload_cancelled")
        self.assertEqual(self.uploads.cleanup(self.creator, cancelled).reason, "upload_cancelled")
        expired, status_expired = self.begin(), self.begin()
        self.clock.at += timedelta(minutes=15)
        self.assertEqual(self.uploads.status(self.creator, status_expired).reason, "upload_expired")
        self.assertEqual(self.uploads.reconcile()[0].intent_id, expired)
        self.assertEqual(self.uploads.reconcile(), ())
        self.unchanged()

    def test_media_storage_finalize_and_attach_failures_cleanup(self):
        faults = ((self.validator, "validate"), (self.objects, "create"),
                  (self.objects, "finalize"), (self.store, "attach_source_if_empty"))
        for adapter, method in faults:
            with self.subTest(method=method), patch.object(adapter, method, side_effect=OSError("private detail")):
                result = self.send()
                self.assertEqual(result.reason, "upload_failed")
                self.assertNotIn("private detail", repr(result))
            self.unchanged()
        with patch.object(self.validator, "validate", side_effect=UploadError("media_rejected", "Use supported video.")):
            self.assertEqual(self.send().reason, "media_rejected")
        self.unchanged()

    def test_partial_finalization_and_cleanup_failure_remain_discoverable_retryable(self):
        finalize = self.objects.finalize

        def fail_after_finalize(key):
            finalize(key)
            raise OSError("reply failed")

        with patch.object(self.objects, "finalize", side_effect=fail_after_finalize), \
                patch.object(self.objects, "remove", side_effect=OSError("removal failed")):
            result = self.send()
            self.assertTrue(result.cleanup_pending)
            self.assertEqual(self.uploads.pending_cleanup(), (result.intent_id,))
            self.assertEqual(len(tuple(self.root.iterdir())), 1)
            self.assertTrue(self.uploads.cleanup(self.creator, result.intent_id).cleanup_pending)
        self.admission.waitlist = InMemoryWaitlist([])
        repaired = self.uploads.reconcile()
        self.assertEqual(len(repaired), 1)
        self.assertFalse(repaired[0].cleanup_pending)
        self.assertEqual(self.uploads.pending_cleanup(), ())
        self.assertEqual(self.uploads.reconcile(), ())
        self.unchanged()

    def test_attachment_committed_then_exception_keeps_winner(self):
        attach = self.store.attach_source_if_empty

        def fail_after_attach(*args):
            attach(*args)
            raise RuntimeError("delivery failed")

        with patch.object(self.store, "attach_source_if_empty", side_effect=fail_after_attach), \
                patch.object(self.objects, "remove", side_effect=AssertionError("must retain winner")):
            result = self.send()
            self.assertEqual(result.outcome, "completed")
            self.assertEqual(self.uploads.cleanup(self.creator, result.intent_id), result)
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, result.source)
        self.assertEqual(len(tuple(self.root.iterdir())), 1)
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)

    def test_cleanup_can_resume_after_removing_only_the_staging_half(self):
        unlink = Path.unlink
        failures = set()

        def fail_once_per_suffix(path, *args, **kwargs):
            if path.suffix not in failures:
                failures.add(path.suffix)
                raise OSError("partial filesystem failure")
            return unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", autospec=True, side_effect=fail_once_per_suffix):
            # Finalization links the blob, then fails to unlink the staging half.
            # Cleanup removes staging, then fails to remove the blob.
            result = self.send()
            self.assertTrue(result.cleanup_pending)
            self.assertEqual([path.suffix for path in self.root.iterdir()], [".blob"])
        self.assertFalse(self.uploads.cleanup(self.creator, result.intent_id).cleanup_pending)
        self.assertFalse(self.uploads.cleanup(self.creator, result.intent_id).cleanup_pending)
        self.unchanged()

    def test_uncertain_attachment_retains_object_until_safe_reconciliation(self):
        attach, lookup = self.store.attach_source_if_empty, self.store.by_id
        uncertain = [False]

        def commit_then_fail(*args):
            attach(*args)
            uncertain[0] = True
            raise OSError("unknown commit")

        def unavailable(*args):
            if uncertain[0]:
                raise OSError("lookup unavailable")
            return lookup(*args)

        with patch.object(self.store, "attach_source_if_empty", side_effect=commit_then_fail), \
                patch.object(self.store, "by_id", side_effect=unavailable):
            result = self.send()
            self.assertEqual(result.reason, "upload_unavailable")
            self.assertIsNone(result.source)
        self.assertEqual(len(self.uploads.pending_cleanup()), 1)
        self.assertEqual(len(tuple(self.root.iterdir())), 1)
        repaired = self.uploads.reconcile()[0]
        self.assertEqual(repaired.outcome, "completed")
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, repaired.source)
        self.assertEqual(self.uploads.pending_cleanup(), ())

    def test_existing_source_wins_before_bytes_are_read(self):
        intent = self.begin()
        self.assertIsNotNone(self.store.attach_source_if_empty(self.creator.account, PROGRAM, self.project.id, "existing"))
        result = self.uploads.receive(self.creator, intent, Unreadable())
        self.assertEqual(result.reason, "source_occupied")
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, "existing")
        self.assertEqual(tuple(self.root.iterdir()), ())

    def test_storage_collision_does_not_remove_objects_this_intent_did_not_create(self):
        for index, suffix in enumerate((".part", ".blob")):
            key = str(index) * 64
            original = self.root / (key + suffix)
            original.write_bytes(b"prior private object")
            with patch("hosted.uploads.secrets.token_hex", side_effect=[str(index + 2) * 64, key]):
                intent = self.begin()
            result = self.uploads.receive(self.creator, intent, Unreadable())
            self.assertEqual(result.reason, "upload_failed")
            self.assertFalse(result.cleanup_pending)
            self.assertEqual(original.read_bytes(), b"prior private object")
            original.unlink()
            self.unchanged()

    def test_cleanup_after_finalization_collision_preserves_prior_object(self):
        finalize = self.objects.finalize
        prior = []

        def collide(key):
            final = self.root / (key + ".blob")
            final.write_bytes(b"prior private object")
            prior.append(final)
            finalize(key)

        with patch.object(self.objects, "finalize", side_effect=collide):
            result = self.send()
        self.assertEqual(result.reason, "upload_failed")
        self.assertEqual(tuple(self.root.iterdir()), (prior[0],))
        self.assertEqual(prior[0].read_bytes(), b"prior private object")
        prior[0].unlink()
        self.unchanged()

    def test_adapter_lookup_failure_is_safe_and_reads_no_bytes(self):
        intent = self.begin()
        with patch.object(self.store, "by_id", side_effect=OSError("private storage path")):
            for result in (self.uploads.begin(self.creator, self.project.id, 5),
                           self.uploads.receive(self.creator, intent, Unreadable()),
                           self.uploads.status(self.creator, intent), self.uploads.cleanup(self.creator, intent)):
                self.assertEqual(result.reason, "upload_unavailable")
                self.assertNotIn("private storage path", repr(result))
                self.assertIsNone(result.source)
        self.unchanged()

    def test_competing_intents_have_at_most_one_winner_and_cleanup_losers(self):
        barrier = Barrier(6, timeout=10)
        intents = [self.begin() for _ in range(6)]

        def validate(path):
            barrier.wait()

        with patch.object(self.validator, "validate", side_effect=validate), ThreadPoolExecutor(max_workers=6) as pool:
            results = tuple(pool.map(lambda intent: self.uploads.receive(self.creator, intent, io.BytesIO(b"video")), intents))
        winners = [result for result in results if result.outcome == "completed"]
        self.assertEqual(len(winners), 1)
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, winners[0].source)
        self.assertEqual(len(tuple(self.root.iterdir())), 1)
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)
        self.assertEqual(self.uploads.pending_cleanup(), ())

    def test_same_intent_serializes_and_replays_without_second_read(self):
        entered, release = Event(), Event()
        intent = self.begin()

        def validate(path):
            entered.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test did not release validator")

        with patch.object(self.validator, "validate", side_effect=validate), ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.uploads.receive, self.creator, intent, io.BytesIO(b"video"))
            try:
                self.assertTrue(entered.wait(timeout=5))
                self.assertEqual(self.uploads.reconcile(), ())
                second = pool.submit(self.uploads.receive, self.creator, intent, Unreadable())
            finally:
                release.set()
            self.assertEqual(first.result(timeout=5), second.result(timeout=5))
        self.assertEqual(len(tuple(self.root.iterdir())), 1)

    def test_atomic_attachment_scope_and_prepare_before_publication(self):
        self.assertIsNone(self.store.attach_source_if_empty(self.other.account, PROGRAM, self.project.id, "foreign"))
        self.assertIsNone(self.store.attach_source_if_empty(self.creator.account, "beta", self.project.id, "foreign"))
        with patch("hosted.projects.replace", side_effect=RuntimeError("preparation failure")):
            result = self.send()
            self.assertEqual(result.reason, "upload_failed")
        self.unchanged()

    def test_configuration_is_required_and_private_paths_are_not_request_values(self):
        for config in (None, {}, "video/mp4"):
            with self.assertRaises(ValueError):
                FFmpegValidator(config)
        for kwargs in ({"ttl": timedelta(0)}, {"ttl": None}, {"ttl": timedelta(minutes=1), "validator": None}):
            args = dict(ttl=timedelta(minutes=1), validator=self.validator)
            args.update(kwargs)
            with self.assertRaises(ValueError):
                Uploads(self.store, self.admission, self.objects, args.pop("validator"), **args)
        for key in ("../escape", "bad", "A" * 64):
            with self.assertRaises(ValueError):
                self.objects.staged_path(key)

    def test_upload_on_a_deleted_project_is_rejected_and_its_candidate_cleans(self):
        intent = self.begin()
        confirmation = self.projects.delete_confirmation(self.creator, self.project.id)
        self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
        self.assertEqual(tuple(self.root.iterdir()), ())

        result = self.uploads.receive(self.creator, intent, io.BytesIO(b"video"))
        self.assertEqual(result.reason, "unknown_project")
        self.assertFalse(result.cleanup_pending)
        self.assertEqual(tuple(self.root.iterdir()), ())
        self.assertEqual(self.uploads.pending_cleanup(), ())
        self.assertEqual(self.uploads.status(self.creator, intent).reason, "unknown_project")
        self.assertEqual(self.uploads.cleanup(self.creator, intent).reason, "unknown_project")
        self.assertEqual(self.uploads.begin(self.creator, self.project.id, 5).reason, "unknown_project")
        self.assertIsNone(self.store.by_id(self.creator.account, PROGRAM, self.project.id))
        self.assertEqual(self.projects.saved(self.creator).state, "empty")
        self.assertEqual(self.store.snapshot(self.creator.account)["projects_held"], 0)

    def test_attachment_before_deletion_stales_the_confirmation_and_keeps_the_source(self):
        intent = self.begin()
        confirmation = self.projects.delete_confirmation(self.creator, self.project.id)
        completed = self.uploads.receive(self.creator, intent, io.BytesIO(b"video"))
        self.assertEqual(completed.outcome, "completed")
        attached = self.store.snapshot(self.creator.account)
        self.assertEqual([path.suffix for path in self.root.iterdir()], [".blob"])

        result = self.projects.delete_project(self.creator, confirmation)
        self.assertEqual(result.outcome, STALE_CONFIRMATION)
        self.assertIsNotNone(result.guidance)
        # The attached source survives the refusal: the project and usage are unchanged.
        self.assertEqual(self.store.snapshot(self.creator.account), attached)
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, completed.source)
        self.assertEqual([path.suffix for path in self.root.iterdir()], [".blob"])
        self.assertEqual(self.uploads.status(self.creator, intent), completed)

        # Recovery: a fresh confirmation of the changed project commits the deletion.
        fresh = self.projects.delete_confirmation(self.creator, self.project.id)
        self.assertEqual(self.projects.delete_project(self.creator, fresh), DeleteResult(DELETED))
        self.assertEqual(self.projects.saved(self.creator).state, "empty")
        # Logical deletion does not choose a retention/erasure policy for attached bytes.
        self.assertEqual(next(self.root.iterdir()).read_bytes(), b"video")
        self.assertEqual(self.uploads.cleanup(self.creator, intent).reason, "unknown_project")
        self.clock.at += timedelta(days=1)
        self.assertEqual(self.uploads.reconcile(), ())
        self.assertEqual(next(self.root.iterdir()).read_bytes(), b"video")

    def test_delete_during_validation_fences_attachment_and_cleans_only_the_loser(self):
        entered, release = Event(), Event()
        intent = self.begin()
        confirmation = self.projects.delete_confirmation(self.creator, self.project.id)
        events = self.masters.consumptions(self.creator.account)

        def validate(path):
            self.assertTrue(Path(path).is_file())
            entered.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test did not release validation")

        with patch.object(self.validator, "validate", side_effect=validate), \
                ThreadPoolExecutor(max_workers=1) as pool:
            upload = pool.submit(self.uploads.receive, self.creator, intent, io.BytesIO(b"video"))
            try:
                self.assertTrue(entered.wait(timeout=5))
                self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
                replacement = self.projects.claim(self.creator, "replacement").project
                self.assertIsNotNone(replacement)
                self.assertNotEqual(replacement.id, self.project.id)
            finally:
                release.set()
            result = upload.result(timeout=5)
        self.assertEqual(result.reason, "unknown_project")
        self.assertIsNone(result.source)
        self.assertEqual(tuple(self.root.iterdir()), ())
        self.assertEqual(self.uploads.pending_cleanup(), ())
        self.assertEqual(self.projects.open(self.creator, replacement.id), replacement)
        self.assertEqual(self.masters.consumptions(self.creator.account), events)
        self.assertEqual(self.projects.saved(self.creator).project_allowance.used, 1)

    def test_deleted_losing_upload_partial_cleanup_is_retryable_by_maintenance(self):
        intent = self.begin()
        confirmation = self.projects.delete_confirmation(self.creator, self.project.id)

        def delete_while_validating(path):
            self.assertTrue(Path(path).is_file())
            self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))

        with patch.object(self.validator, "validate", side_effect=delete_while_validating), \
                patch.object(self.objects, "remove", side_effect=OSError("retry removal")):
            result = self.uploads.receive(self.creator, intent, io.BytesIO(b"video"))
        self.assertEqual(result.reason, "unknown_project")
        self.assertIsNone(result.source)
        self.assertTrue(result.cleanup_pending)
        self.assertEqual(self.uploads.pending_cleanup(), (intent,))
        self.assertEqual(len(tuple(self.root.iterdir())), 1)
        self.assertEqual(self.uploads.cleanup(self.creator, intent).reason, "unknown_project")
        self.grant(self.admission, self.other)
        foreign = self.uploads.receive(self.other, intent, Unreadable())
        self.assertEqual(foreign.reason, "unknown_upload")
        self.assertIsNone(foreign.source)
        self.assertIsNone(foreign.intent_id)
        self.assertFalse(foreign.cleanup_pending)
        repaired = self.uploads.reconcile()
        self.assertEqual(len(repaired), 1)
        self.assertFalse(repaired[0].cleanup_pending)
        self.assertEqual(self.uploads.pending_cleanup(), ())
        self.assertEqual(tuple(self.root.iterdir()), ())
        self.assertEqual(self.store.snapshot(self.creator.account)["consumptions"], self.before["consumptions"])

    def test_committed_attachment_then_delete_and_lost_reply_never_erases_source(self):
        intent = self.begin()
        attached, release = Event(), Event()
        attach = self.store.attach_source_if_empty

        def commit_then_lose_reply(*args):
            project = attach(*args)
            self.assertIsNotNone(project)
            attached.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test did not release attachment reply")
            raise OSError("attachment committed; reply lost")

        with patch.object(self.store, "attach_source_if_empty", side_effect=commit_then_lose_reply), \
                patch.object(self.objects, "remove", side_effect=AssertionError("must retain attached bytes")), \
                ThreadPoolExecutor(max_workers=1) as pool:
            upload = pool.submit(self.uploads.receive, self.creator, intent, io.BytesIO(b"video"))
            try:
                self.assertTrue(attached.wait(timeout=5))
                confirmation = self.projects.delete_confirmation(self.creator, self.project.id)
                self.assertIsNotNone(confirmation.project.source)
                self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
                replacement = self.projects.claim(self.creator, "replacement").project
            finally:
                release.set()
            result = upload.result(timeout=5)
            self.assertEqual(result.reason, "unknown_project")
            self.assertIsNone(result.source)
            self.assertEqual(self.uploads.pending_cleanup(), (intent,))
            repaired = self.uploads.reconcile()[0]
            self.assertTrue(repaired.cleanup_pending)
        self.assertEqual(next(self.root.iterdir()).read_bytes(), b"video")
        self.assertEqual(self.projects.open(self.creator, replacement.id), replacement)
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)
        self.assertEqual(self.uploads.status(self.creator, intent).reason, "unknown_project")

    def test_successful_attachment_reply_after_deletion_does_not_disclose_or_erase_source(self):
        intent = self.begin()
        attached, release = Event(), Event()
        attach = self.store.attach_source_if_empty

        def delayed_success(*args):
            project = attach(*args)
            self.assertIsNotNone(project)
            attached.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test did not release successful attachment reply")
            return project

        with patch.object(self.store, "attach_source_if_empty", side_effect=delayed_success), \
                patch.object(self.objects, "remove", wraps=self.objects.remove) as remove, \
                ThreadPoolExecutor(max_workers=1) as pool:
            upload = pool.submit(self.uploads.receive, self.creator, intent, io.BytesIO(b"video"))
            try:
                self.assertTrue(attached.wait(timeout=5))
                confirmation = self.projects.delete_confirmation(self.creator, self.project.id)
                self.assertIsNotNone(confirmation.project.source)
                self.assertEqual(self.projects.delete_project(self.creator, confirmation), DeleteResult(DELETED))
                replacement = self.projects.claim(self.creator, "replacement").project
            finally:
                release.set()
            result = upload.result(timeout=5)
            self.assertEqual(result.reason, "unknown_project")
            self.assertIsNone(result.source)
            self.assertIsNone(result.intent_id)
            self.assertFalse(result.cleanup_pending)
            self.assertEqual(self.uploads.status(self.creator, intent).reason, "unknown_project")
            self.assertEqual(self.uploads.reconcile(), ())
            remove.assert_not_called()
        self.assertEqual(next(self.root.iterdir()).read_bytes(), b"video")
        self.assertEqual(self.projects.open(self.creator, replacement.id), replacement)
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)

    def test_admission_loss_before_successful_attachment_reply_hides_source_and_retains_bytes(self):
        attach = self.store.attach_source_if_empty

        def lose_admission(*args):
            project = attach(*args)
            self.admission.waitlist = InMemoryWaitlist([])
            return project

        with patch.object(self.store, "attach_source_if_empty", side_effect=lose_admission), \
                patch.object(self.objects, "remove", wraps=self.objects.remove) as remove:
            result = self.send()
            self.assertEqual(result.reason, "eligibility_denied")
            self.assertIsNone(result.source)
            remove.assert_not_called()
        self.assertIsNotNone(self.projects.open(self.creator, self.project.id).source)
        self.assertEqual(next(self.root.iterdir()).read_bytes(), b"video")
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)

    def test_conditional_attachment_holds_lock_from_live_lookup_through_replacement(self):
        intent = self.begin()
        confirmation = self.projects.delete_confirmation(self.creator, self.project.id)
        prepared, release = Event(), Event()
        waiting = project_contract.observe_contention(self.store)

        def prepare(record, **changes):
            if isinstance(record, project_contract.Project) and "source" in changes:
                # attach_source_if_empty already read a live record; deletion must still
                # contend while this immutable replacement is prepared and published.
                prepared.set()
                if not release.wait(timeout=5):
                    raise RuntimeError("test did not release conditional attachment")
            return replace(record, **changes)

        with patch("hosted.projects.replace", side_effect=prepare), ThreadPoolExecutor(max_workers=2) as pool:
            upload = pool.submit(self.uploads.receive, self.creator, intent, io.BytesIO(b"video"))
            try:
                self.assertTrue(prepared.wait(timeout=5))
                deletion = pool.submit(self.projects.delete_project, self.creator, confirmation)
                self.assertTrue(waiting.wait(timeout=5))
            finally:
                release.set()
            completed = upload.result(timeout=5)
            self.assertEqual(completed.outcome, "completed")
            self.assertEqual(deletion.result(timeout=5).reason, STALE_CONFIRMATION)
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, completed.source)
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)
        fresh = self.projects.delete_confirmation(self.creator, self.project.id)
        self.assertEqual(self.projects.delete_project(self.creator, fresh), DeleteResult(DELETED))
        replacement = self.projects.claim(self.creator, "replacement").project
        self.assertEqual(self.uploads.receive(self.creator, intent, Unreadable()).reason, "unknown_project")
        self.assertIsNone(self.store.by_id(self.creator.account, PROGRAM, self.project.id))
        self.assertEqual(self.projects.open(self.creator, replacement.id), replacement)
        self.assertEqual(self.uploads.reconcile(), ())
        self.assertEqual(next(self.root.iterdir()).read_bytes(), b"video")
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)

    def test_deletion_holds_lock_against_a_waiting_conditional_attachment(self):
        intent = self.begin()
        confirmation = self.projects.delete_confirmation(self.creator, self.project.id)
        ready_to_attach, attempt_attachment, deleting, release_deletion = (Event() for _ in range(4))
        waiting = project_contract.observe_contention(self.store)
        attach = self.store.attach_source_if_empty

        def pending_attachment(*args):
            ready_to_attach.set()
            if not attempt_attachment.wait(timeout=5):
                raise RuntimeError("test did not start conditional attachment")
            return attach(*args)

        def deletion_clock():
            deleting.set()
            if not release_deletion.wait(timeout=5):
                raise RuntimeError("test did not release deletion")
            return NOW

        with patch.object(self.store, "attach_source_if_empty", side_effect=pending_attachment), \
                patch.object(self.projects, "_clock", side_effect=deletion_clock), \
                ThreadPoolExecutor(max_workers=2) as pool:
            upload = pool.submit(self.uploads.receive, self.creator, intent, io.BytesIO(b"video"))
            try:
                self.assertTrue(ready_to_attach.wait(timeout=5))
                self.assertEqual([path.suffix for path in self.root.iterdir()], [".blob"])
                deletion = pool.submit(self.projects.delete_project, self.creator, confirmation)
                self.assertTrue(deleting.wait(timeout=5))
                attempt_attachment.set()
                self.assertTrue(waiting.wait(timeout=5))
            finally:
                attempt_attachment.set()
                release_deletion.set()
            self.assertEqual(deletion.result(timeout=5), DeleteResult(DELETED))
            result = upload.result(timeout=5)
            self.assertEqual(result.reason, "unknown_project")
            self.assertIsNone(result.source)
            self.assertFalse(result.cleanup_pending)
        replacement = self.projects.claim(self.creator, "replacement").project
        self.assertIsNone(self.store.by_id(self.creator.account, PROGRAM, self.project.id))
        self.assertEqual(self.projects.open(self.creator, replacement.id), replacement)
        self.assertEqual(self.projects.claim(self.creator, self.project.command).outcome, DELETED)
        self.assertEqual(tuple(self.root.iterdir()), ())
        self.assertEqual(self.uploads.pending_cleanup(), ())
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)


def media_config(**overrides):
    values = dict(containers=("mov",), video_codecs=("mpeg4",), audio_codecs=("aac",),
                  require_audio=False, probe_timeout=10, decode_timeout=10)
    values.update(overrides)
    return MediaConfig(**values)


class ValidatorTests(unittest.TestCase):
    def test_indirect_demuxers_cannot_be_configured(self):
        for name in ("concat", "hls", "dash", "image2", "sdp"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                media_config(containers=(name, "mov"))

    def test_missing_policy_rejected(self):
        for values in ({"containers": ()}, {"video_codecs": ()}, {"require_audio": None},
                       {"require_audio": True, "audio_codecs": ()}, {"probe_timeout": 0},
                       {"decode_timeout": float("inf")}, {"containers": ("mov,mp4",)}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                media_config(**values)


MEDIA_AVAILABLE = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


@unittest.skipUnless(MEDIA_AVAILABLE, "FFmpeg and FFprobe required for real-media fixtures")
class RealMediaTests(Fixture, unittest.TestCase):
    def metadata(self, data, *args):
        path = Path(self.temp.name) / "inspect.mp4"
        path.write_bytes(data)
        return json.loads(subprocess.run(
            ["ffprobe", "-v", "error", *args, "-of", "json", str(path)],
            check=True, timeout=10, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout)

    def test_indirect_manifest_is_rejected_without_secondary_file_access(self):
        external = Path(self.temp.name) / "external.mp4"
        external.write_bytes(self.video())
        manifest = ("ffconcat version 1.0\nfile '" + str(external) + "'\n").encode()
        self.uploads = self.service(validator=FFmpegValidator(media_config()))
        self.assertEqual(self.send(manifest).reason, "media_rejected")
        self.assertEqual(external.read_bytes(), self.video())
        self.unchanged()

    def test_late_corruption_requires_decoding_beyond_first_frame(self):
        data = bytearray(self.generate("long.mp4", ["-f", "lavfi", "-i",
            "testsrc2=s=32x32:r=5:d=2", "-c:v", "mpeg4", "-g", "1"]))
        packets = self.metadata(data, "-select_streams", "v:0", "-show_packets")["packets"]
        self.assertGreater(len(packets), 2)
        packet = packets[-1]
        start, size = int(packet["pos"]), int(packet["size"])
        data[start:start + size] = b"\x00" * size
        path = Path(self.temp.name) / "late-corrupt.mp4"
        path.write_bytes(data)
        # Prove the opening still decodes. A first-frame-only validator misses this defect.
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path),
                        "-frames:v", "1", "-f", "null", "-"], check=True, timeout=10,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.uploads = self.service(validator=FFmpegValidator(media_config()))
        self.assertEqual(self.send(bytes(data)).reason, "media_rejected")
        self.unchanged()

    def test_disallowed_secondary_video_and_audio_codecs(self):
        cases = [
            (["-f", "lavfi", "-i", "color=s=32x32:r=5:d=0.4",
              "-map", "0:v", "-map", "0:v", "-c:v:0", "mpeg4", "-c:v:1", "mjpeg"],
             media_config()),
            (["-f", "lavfi", "-i", "color=s=32x32:r=5:d=0.4",
              "-f", "lavfi", "-i", "sine=duration=0.4", "-map", "0:v", "-map", "1:a", "-map", "1:a",
              "-c:v", "mpeg4", "-c:a:0", "aac", "-c:a:1", "alac"], media_config()),
        ]
        for args, config in cases:
            data = self.generate("multi.mp4", args)
            self.uploads = self.service(validator=FFmpegValidator(config))
            self.assertEqual(self.send(data).reason, "media_rejected")
            self.unchanged()

    def test_cover_art_is_supplemental_and_cannot_replace_real_video(self):
        cover = Path(self.temp.name) / "cover.jpg"
        self.generate("cover.jpg", ["-f", "lavfi", "-i", "color=s=32x32", "-frames:v", "1"])
        self.video()
        original = Path(self.temp.name) / "fixture.mp4"
        data = self.generate("with-cover.mp4", ["-i", str(original), "-i", str(cover),
            "-map", "0:v", "-map", "1:v", "-c", "copy", "-disposition:v:1", "attached_pic"])
        config = media_config(video_codecs=("mpeg4", "mjpeg"))
        self.uploads = self.service(validator=FFmpegValidator(config))
        self.assertEqual(self.send(data).outcome, "completed")
        data = self.generate("cover-only.mp4", ["-i", str(cover), "-map", "0:v", "-c", "copy",
            "-disposition:v:0", "attached_pic"])
        # A fresh empty project fixture isolates the cover-only rejection.
        self.setUp()
        self.uploads = self.service(validator=FFmpegValidator(config))
        self.assertEqual(self.send(data).reason, "media_rejected")
        self.unchanged()

    def test_required_audio_must_contain_decodable_samples(self):
        data = bytearray(self.video(audio=True))
        # Empty the audio track's sample-table counts without removing its metadata.
        audio = data.index(b"soun")
        for kind, offset in ((b"stts", 8), (b"stsc", 8), (b"stsz", 12), (b"stco", 8)):
            position = data.index(kind, audio) + offset
            data[position:position + 4] = b"\x00" * 4
        streams = self.metadata(data, "-show_streams")["streams"]
        self.assertTrue(any(s["codec_type"] == "audio" and s["codec_name"] == "aac" for s in streams))
        FFmpegValidator(media_config()).validate(Path(self.temp.name) / "inspect.mp4")
        self.uploads = self.service(validator=FFmpegValidator(media_config(require_audio=True)))
        self.assertEqual(self.send(bytes(data)).reason, "media_rejected")
        self.unchanged()

    def generate(self, name, arguments):
        path = Path(self.temp.name) / name
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *arguments, str(path)],
                       check=True, timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return path.read_bytes()

    def video(self, *, audio=False, codec="mpeg4"):
        args = ["-f", "lavfi", "-i", "color=c=blue:s=32x32:r=5:d=0.4"]
        if audio:
            args += ["-f", "lavfi", "-i", "sine=frequency=440:duration=0.4", "-c:a", "aac", "-shortest"]
        return self.generate("fixture.mp4", [*args, "-c:v", codec])

    def test_configured_video_upload_decodes_and_reopens(self):
        self.uploads = self.service(validator=FFmpegValidator(media_config(require_audio=True)))
        result = self.send(self.video(audio=True))
        self.assertEqual(result.outcome, "completed")
        self.assertEqual(self.projects.open(self.creator, self.project.id).source, result.source)
        self.assertEqual(self.store.snapshot(self.creator.account), self.before)

    def test_audio_optional_and_no_duration_policy(self):
        self.uploads = self.service(validator=FFmpegValidator(media_config()))
        self.assertEqual(self.send(self.video()).outcome, "completed")

    def test_invalid_audio_only_unsupported_codec_container_and_required_audio(self):
        good = self.video()
        audio_only = self.generate("audio.m4a", ["-f", "lavfi", "-i", "sine=duration=0.2", "-c:a", "aac"])
        for data, config in ((b"fake video/mp4 bytes", media_config()), (audio_only, media_config()),
                             (good, media_config(video_codecs=("h264",))),
                             (good, media_config(containers=("matroska",))),
                             (good, media_config(require_audio=True)),
                             (self.video(audio=True), media_config(audio_codecs=()))):
            with self.subTest(config=config):
                self.uploads = self.service(validator=FFmpegValidator(config))
                result = self.send(data)
                self.assertEqual(result.reason, "media_rejected")
                self.unchanged()

    def test_probe_metadata_is_insufficient_without_actual_decode(self):
        data = bytearray(self.video())
        start = data.index(b"mdat") + 4
        end = data.index(b"moov") - 4
        data[start:end] = b"\x00" * (end - start)
        self.uploads = self.service(validator=FFmpegValidator(media_config()))
        self.assertEqual(self.send(bytes(data)).reason, "media_rejected")
        self.unchanged()

    def test_missing_tools_and_probe_or_decode_timeout_fail_closed(self):
        data = self.video()
        for validator in (FFmpegValidator(media_config(), ffprobe="/missing/ffprobe"),
                          FFmpegValidator(media_config(), ffmpeg="/missing/ffmpeg"),
                          FFmpegValidator(media_config(probe_timeout=0.000001)),
                          FFmpegValidator(media_config(decode_timeout=0.000001))):
            with self.subTest(validator=validator):
                self.uploads = self.service(validator=validator)
                self.assertEqual(self.send(data).reason, "validation_unavailable")
                self.unchanged()


if __name__ == "__main__":
    if "--require-media" in sys.argv:
        sys.argv.remove("--require-media")
        if not MEDIA_AVAILABLE:
            raise SystemExit("FFmpeg and FFprobe are required; real-media checks must not skip")
        unittest.main(defaultTest="RealMediaTests", verbosity=2)
    else:
        unittest.main()
