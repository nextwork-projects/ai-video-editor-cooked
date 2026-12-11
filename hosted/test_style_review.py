import io
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from unittest import TestCase
from unittest.mock import Mock, patch

from hosted.access import new_access
from hosted.admission import DEVELOPMENT, PAYMENT, STAGING, GrantEvent, new_admission
from hosted.style_analysis import TEARDOWN, AnalysisReport, CaptionGuidance, PacingGuidance, TeardownAnalysis
from hosted.style_drafts import (STYLE_REFERENCE, DraftScope, InMemoryStyleDrafts, ReferenceObject,
                                 StyleDrafts, StyleDraftWorker)


_NOW = datetime(2026, 11, 22, tzinfo=timezone.utc)
_BRIEF = "private creator brief"
_HANDLE = "private.creator"
_CLIPS = ("private-id-newest", "private-id-next")
_CAPTIONS = CaptionGuidance(True, 70, 4, 3, 1, "sentence")


class StyleReviewTests(TestCase):
    def setUp(self):
        addresses = ("creator@example.com", "another@example.com")
        self.access = new_access(addresses)
        self.owner, self.other = (self.access.verify(
            self.access.request(address, timedelta(minutes=5), at=_NOW).token, at=_NOW)
            for address in addresses)
        self.admission = self.admit()
        self.scope = DraftScope(DEVELOPMENT, self.admission.program, self.owner.account)
        self.store = InMemoryStyleDrafts()
        self.api = StyleDrafts(self.store, self.admission)
        self.instagram = Mock()
        self.instagram.list_media.return_value = [
            {"id": id_, "media_type": "VIDEO", "timestamp": timestamp}
            for timestamp, id_ in zip((100, 200), reversed(_CLIPS))
        ]
        self.instagram.open_media.side_effect = lambda *_: io.BytesIO(b"media")
        self.analyzer = Mock()
        self.analyzer.analyze.return_value = AnalysisReport(
            captions=_CAPTIONS, pacing=PacingGuidance(4), caption_indices=(0, 1), pacing_indices=(0, 1))

    def admit(self, environment=DEVELOPMENT, program="early_access"):
        core = new_admission(environment, self.access.waitlist, self.access.accounts, program=program)
        for index, principal in enumerate((self.owner, self.other)):
            core.accept(GrantEvent(f"payment-{index}", PAYMENT, environment, principal.account, _NOW), at=_NOW)
        return core

    def submit(self, traits=("captions", "pacing")):
        return self.api.submit(self.owner, traits=traits, instructions=_BRIEF, instagram_handle=_HANDLE)

    def worker(self, analyzer=None):
        return StyleDraftWorker(self.store, self.admission, analyzer or self.analyzer, instagram=self.instagram)

    def measure(self, traits=("captions", "pacing")):
        pending = self.submit(traits)
        self.assertTrue(self.worker().run(pending.draft_id))
        return self.api.status(self.owner, pending.draft_id)

    def assert_proposal(self, status, *, approved):
        payload = status.to_dict()
        self.assertEqual(payload["kind"], "style_proposal")
        self.assertIs(payload["saved"], False)
        self.assertIs(payload["selectable"], False)
        self.assertIs(payload["approved"], approved)
        self.assertRegex(payload["version"], r"^[0-9a-f]{32}$")
        encoded = json.dumps(payload)
        for private in (*_CLIPS, _BRIEF, _HANDLE, self.owner.account, self.owner.address):
            self.assertNotIn(private, encoded)

    def test_typed_correction_changes_real_adapter_result_without_new_selection_or_approval(self):
        from hosted.test_style_drafts import DraftTests

        pending = self.submit(("pacing",))
        adapter = TeardownAnalysis(validate_media=Mock(return_value=None), max_bytes=5)
        tools = DraftTests.load_tools()
        look = tools[f"{TEARDOWN}.look"]
        visual = tools[f"{TEARDOWN}.visual"]
        look_row = {
            "captions": {"present": True, "y_pct": 70, "x_pct": 50, "size_pct": 4,
                         "words_per_caption": 3, "lines": 1, "case": "sentence", "stack_pct": 0},
            "face": {"present_pct": 80, "x_pct": 50, "y_pct": 30, "height_pct": 25, "framing": "close"},
            "graphics": {"share_pct": 0, "per_min": 0, "hold_s": None, "ease_in_s": None, "palette": []},
        }
        visual_row = {"width": 720, "height": 1280, "duration_s": 30, "cuts": [2.0, 4.0],
                      "cut_kinds": ["hard", "hard"], "median_shot_s": 15.0, "cuts_per_10s": 0.67,
                      "zooms": [], "camera": {"pan_per_min": 0.0, "shake_pct": 0}}
        with patch("hosted.style_analysis.import_module", side_effect=tools.__getitem__), \
                patch.object(look, "ocr_engine", return_value=("vision", Mock())), \
                patch.object(look, "face_detector", return_value=None), \
                patch.object(look, "measure_video", return_value=look_row), \
                patch.object(visual, "measure_video", return_value=visual_row) as visual_measure:
            self.assertTrue(self.worker(adapter).run(pending.draft_id))
        first = self.api.status(self.owner, pending.draft_id)
        # Full quick-mode measurement completes on both clips even though only pacing was
        # requested (traits no longer limit measurement); coverage still gates pacing only.
        self.assertEqual(first.outcome, "complete")
        self.assert_proposal(first, approved=False)
        self.assertEqual(first.draft.pacing, PacingGuidance(4))
        self.assertEqual(first.coverage.pacing_analyzed, 2)
        self.assertEqual(first.corrected_traits, ())
        self.assertEqual([call.args for call in self.instagram.open_media.call_args_list],
                         [(self.scope, _HANDLE, id_) for id_ in _CLIPS])

        binding = self.store._records[first.draft_id].reference_set
        self.assertEqual((binding.handle, binding.ids), (_HANDLE, _CLIPS))
        with self.assertRaises(FrozenInstanceError):
            binding.ids = ("another-clip",)
        self.instagram.list_media.return_value = [{"id": "replacement", "media_type": "VIDEO", "timestamp": 300}]

        approved = self.api.approve(self.owner, first.draft_id, version=first.version)
        self.assert_proposal(approved, approved=True)
        self.assertEqual(approved, self.api.approve(self.owner, first.draft_id, version=first.version))
        revised = self.api.correct(self.owner, first.draft_id, version=first.version, pacing=PacingGuidance(9))
        self.assert_proposal(revised, approved=False)
        self.assertNotEqual(revised.version, first.version)
        self.assertEqual((revised.outcome, revised.coverage, revised.references),
                         (first.outcome, first.coverage, first.references))
        self.assertEqual(revised.draft.pacing, PacingGuidance(9))
        self.assertEqual(revised.corrected_traits, ("pacing",))
        self.assertIs(self.store._records[first.draft_id].reference_set, binding)
        self.assertEqual(self.api.approve(self.owner, first.draft_id, version=first.version).reason,
                         "stale_version")
        self.assertEqual(self.api.status(self.owner, first.draft_id), revised)
        self.assert_proposal(self.api.approve(self.owner, first.draft_id, version=revised.version), approved=True)
        self.assertIs(self.store._records[first.draft_id].reference_set, binding)
        self.assertEqual(self.worker().pending_ids(), ())
        self.instagram.list_media.assert_called_once_with(self.scope, _HANDLE)
        self.assertEqual(self.instagram.open_media.call_count, 2)
        self.assertEqual(visual_measure.call_count, 2)

    def test_private_reference_binding_is_exact_ordered_and_never_returned(self):
        ids = ("upload-secret-a", "upload-secret-c", "upload-secret-b")
        references = Mock()
        references.resolve.side_effect = lambda scope, id_: ReferenceObject(id_, scope, STYLE_REFERENCE, True)
        references.open_media.side_effect = lambda *_: io.BytesIO(b"media")
        api = StyleDrafts(self.store, self.admission, private_references=references)
        pending = api.submit(self.owner, traits=["captions"], instructions=_BRIEF, reference_ids=list(ids))

        def analyze(sources, *_):
            for source in sources:
                with source():
                    pass
            return AnalysisReport(captions=_CAPTIONS, caption_indices=(0, 1, 2))

        self.analyzer.analyze.side_effect = analyze
        worker = StyleDraftWorker(self.store, self.admission, self.analyzer, private_references=references)
        self.assertTrue(worker.run(pending.draft_id))
        first = api.status(self.owner, pending.draft_id)
        self.assertEqual(first.outcome, "complete")
        binding = self.store._records[first.draft_id].reference_set
        self.assertEqual((binding.kind, binding.ids), (STYLE_REFERENCE, ids))
        self.assertEqual([call.args[0].id for call in references.open_media.call_args_list], list(ids))
        revised = api.correct(self.owner, first.draft_id, version=first.version, captions=CaptionGuidance(False))
        self.assertEqual(revised.draft.captions, CaptionGuidance(False))
        self.assertEqual(revised.corrected_traits, ("captions",))
        approved = api.approve(self.owner, first.draft_id, version=revised.version)
        self.assert_proposal(approved, approved=True)
        self.assertIs(self.store._records[first.draft_id].reference_set, binding)
        self.assertEqual(references.resolve.call_count, 6)
        self.assertEqual(references.open_media.call_count, 3)
        for id_ in ids:
            self.assertNotIn(id_, json.dumps(approved.to_dict()))

    def test_review_is_owner_environment_program_and_result_scoped(self):
        first, second = self.measure(), self.measure()
        self.assertNotEqual(first.version, second.version)
        expected = self.api.status(self.owner, "0" * 32)
        for api, principal in ((self.api, self.other),
                               (StyleDrafts(self.store, self.admit(STAGING)), self.owner),
                               (StyleDrafts(self.store, self.admit(program="other")), self.owner)):
            with self.subTest(account=principal.account, program=api._program, environment=api._environment):
                self.assertEqual(api.approve(principal, first.draft_id, version=first.version), expected)
                self.assertEqual(api.correct(principal, first.draft_id, version=first.version,
                                             pacing=PacingGuidance(9)), expected)
                self.assertEqual(api.correct(principal, first.draft_id, version=None), expected)
        forged = replace(self.owner, address=self.other.address)
        for principal in (None, forged):
            self.assertEqual(self.api.approve(principal, first.draft_id, version=first.version).reason,
                             "no_identity_context")
            self.assertEqual(self.api.correct(principal, first.draft_id, version=first.version,
                                              pacing=PacingGuidance(9)).reason, "no_identity_context")
        self.assertEqual(self.api.approve(self.owner, second.draft_id, version=first.version).reason, "stale_version")
        self.assertEqual(self.api.status(self.owner, first.draft_id), first)
        self.assertEqual(self.api.status(self.owner, second.draft_id), second)

    def test_unpublished_pending_running_and_failed_states_cannot_be_approved_or_corrected(self):
        pending = self.submit()
        entered, release = Event(), Event()

        def analyze(*_):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("worker test timed out")
            return AnalysisReport()

        def assert_unpublished(outcome):
            current = self.api.status(self.owner, pending.draft_id)
            self.assertEqual(current.outcome, outcome)
            self.assertIsNone(current.version)
            self.assertFalse(current.approved)
            self.assertEqual(current.kind, "style_draft")
            self.assertEqual(self.api.approve(self.owner, pending.draft_id, version="a" * 32).reason, "not_reviewable")
            self.assertEqual(self.api.correct(self.owner, pending.draft_id, version="a" * 32,
                                              pacing=PacingGuidance(9)).reason, "not_reviewable")

        self.analyzer.analyze.side_effect = analyze
        assert_unpublished("pending")
        with ThreadPoolExecutor(1) as pool:
            running = pool.submit(self.worker().run, pending.draft_id)
            try:
                self.assertTrue(entered.wait(5))
                assert_unpublished("running")
            finally:
                release.set()
            self.assertTrue(running.result(timeout=5))
        assert_unpublished("failed")

    def test_invalid_unchanged_unmeasured_and_stale_corrections_do_not_mutate(self):
        first = self.measure(("captions",))
        approved = self.api.approve(self.owner, first.draft_id, version=first.version)
        for version in (None, True, 1, {}, "", "a" * 33):
            self.assertEqual(self.api.approve(self.owner, first.draft_id, version=version).reason, "invalid_version")
        for changes, reason in (
            ({}, "invalid_correction"),
            ({"captions": {"case": "upper"}}, "invalid_correction"),
            ({"pacing": "quicker"}, "invalid_correction"),
            ({"captions": replace(_CAPTIONS, words_per_caption=2 ** 53)}, "invalid_correction"),
            ({"captions": _CAPTIONS}, "unchanged_correction"),
            ({"captions": CaptionGuidance(False), "pacing": PacingGuidance(9)}, "unmeasured_trait"),
        ):
            with self.subTest(changes=changes):
                self.assertEqual(self.api.correct(self.owner, first.draft_id, version=first.version, **changes).reason,
                                 reason)
        self.assertEqual(self.api.status(self.owner, first.draft_id), approved)
        revised = self.api.correct(self.owner, first.draft_id, version=first.version, captions=CaptionGuidance(False))
        stale = self.api.correct(self.owner, first.draft_id, version=first.version, captions=_CAPTIONS)
        self.assertEqual(stale.reason, "stale_version")
        self.assertEqual(self.api.status(self.owner, first.draft_id), revised)

    def test_independent_corrections_preserve_other_guidance_and_measurement_evidence(self):
        first = self.measure()
        captions = replace(_CAPTIONS, case="upper")
        first_revision = self.api.correct(self.owner, first.draft_id, version=first.version, captions=captions)
        self.assertEqual(first_revision.draft.pacing, first.draft.pacing)
        self.assertEqual(first_revision.corrected_traits, ("captions",))
        next_revision = self.api.correct(self.owner, first.draft_id, version=first_revision.version,
                                         pacing=PacingGuidance(7))
        self.assertEqual(next_revision.draft.captions, captions)
        self.assertEqual(next_revision.corrected_traits, ("captions", "pacing"))
        self.assertEqual((next_revision.coverage, next_revision.references), (first.coverage, first.references))
        self.assertNotIn(next_revision.version, (first.version, first_revision.version))
        self.assert_proposal(next_revision, approved=False)

    def test_concurrent_corrections_to_the_same_version_have_one_winner(self):
        first = self.measure()
        ready = Barrier(2, timeout=5)

        def correct(value):
            ready.wait()
            return self.api.correct(self.owner, first.draft_id, version=first.version, pacing=PacingGuidance(value))

        with ThreadPoolExecutor(2) as pool:
            results = tuple(pool.map(correct, (7, 9)))
        self.assertCountEqual([result.reason for result in results], [None, "stale_version"])
        current = self.api.status(self.owner, first.draft_id)
        self.assertIn(current, results)
        self.assert_proposal(current, approved=False)
        self.assertIn(current.draft.pacing.cuts_per_min, (7, 9))

    def test_approval_racing_a_correction_cannot_approve_the_replacement(self):
        first = self.measure()
        ready = Barrier(2, timeout=5)

        def run(operation, **changes):
            ready.wait()
            return operation(self.owner, first.draft_id, version=first.version, **changes)

        with ThreadPoolExecutor(2) as pool:
            approval = pool.submit(run, self.api.approve)
            correction = pool.submit(run, self.api.correct, pacing=PacingGuidance(9))
            approved, revised = approval.result(timeout=5), correction.result(timeout=5)
        if approved.approved:
            self.assertEqual(approved.version, first.version)
        else:
            self.assertEqual(approved.reason, "stale_version")
        self.assert_proposal(revised, approved=False)
        self.assertEqual(self.api.status(self.owner, first.draft_id), revised)
        self.assertNotEqual(revised.version, first.version)
