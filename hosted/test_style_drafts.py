import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import ModuleType
from unittest import TestCase
from unittest.mock import Mock, patch

from hosted import style_analysis
from hosted.access import InMemoryWaitlist, new_access
from hosted.admission import DEVELOPMENT, PAYMENT, PRODUCTION, GrantEvent, new_admission
from hosted.style_analysis import AnalysisReport, CaptionGuidance, PacingGuidance, TeardownAnalysis
from hosted.style_drafts import (STYLE_REFERENCE, Coverage, DraftScope, InMemoryStyleDrafts,
                                 ReferenceCoverage, ReferenceObject, StyleDrafts, StyleDraftWorker)


LEAK = "secret-provider-error secret.mov /private/path raw-transcript private-caption"


def video(id_, timestamp, kind="VIDEO", views=0):
    return {"id": id_, "timestamp": timestamp, "media_type": kind, "views": views, "caption": LEAK}


class DraftTests(TestCase):
    def setUp(self):
        now = datetime(2026, 11, 22, tzinfo=timezone.utc)
        addresses = ("creator@example.com", "other@example.com")
        self.access = new_access(addresses)
        self.owner, self.other = [self.access.verify(
            self.access.request(address, timedelta(minutes=5), at=now).token, at=now)
            for address in addresses]
        self.now = now
        self.store = InMemoryStyleDrafts()
        self.admission = self.admit()
        self.scope = DraftScope(DEVELOPMENT, self.admission.program, self.owner.account)
        self.api = StyleDrafts(self.store, self.admission)

    def admit(self, environment=DEVELOPMENT, program="early_access", pay=True):
        core = new_admission(environment, self.access.waitlist, self.access.accounts, program=program)
        if pay:
            core.accept(GrantEvent("payment", PAYMENT, environment, self.owner.account, self.now), at=self.now)
        return core

    def submit(self, traits=("captions",), instructions=LEAK):
        return self.api.submit(self.owner, traits=traits, instructions=instructions, instagram_handle="@Sample.Creator")

    def worker(self, analyzer, **kwargs):
        return StyleDraftWorker(self.store, self.admission, analyzer, **kwargs)

    def assert_no_leak(self, status, *extra):
        payload = json.dumps(status.to_dict())
        for secret in (*LEAK.split(), *extra, self.owner.account, self.owner.address):
            self.assertNotIn(secret, payload)

    def test_latest_nine_only_and_pending_before_worker(self):
        older = [video(f"post-{i}", 100 + i, views=10000 - i) for i in range(15)]
        rows = [older[i] for i in (5, 2, 12, 14, 0, 4, 11, 7, 1, 10, 3, 13, 6, 8, 9)]
        rows += [video("post-14", 95), video("undated-id", None), video("undated-id", "112"),
                  video("photo-id", 400, "IMAGE"), video("album-id", 500, "CAROUSEL_ALBUM"),
                  video("extra-reel", 125, "REEL"), video("bad-timestamp", float("inf")),
                  video("unpublished", 253402300799)]
        instagram = Mock()
        instagram.list_media.return_value = iter(rows)
        instagram.open_media.side_effect = lambda *_: io.BytesIO(b"media")
        analyzer = Mock()

        def analyze(sources, traits, instructions):
            self.assertEqual(traits, ("captions",))
            self.assertEqual(instructions, LEAK)
            for source in sources:
                with source() as stream:
                    self.assertEqual(stream.read(), b"media")
            # Unrequested data must never leave the worker, even from a trusted adapter.
            return AnalysisReport(CaptionGuidance(True, 60, 4, 3, 1, "upper"), PacingGuidance(7),
                                  tuple(range(len(sources))), (0,))

        analyzer.analyze.side_effect = analyze
        worker = self.worker(analyzer, instagram=instagram)
        pending = self.submit()
        self.assertEqual(pending.outcome, "pending")
        self.assertEqual(pending.coverage, Coverage(9, captions_analyzed=0))
        self.assertEqual(self.api.status(self.owner, pending.draft_id), pending)
        self.assertEqual(worker.pending_ids(), (pending.draft_id,))
        self.assertEqual(instagram.mock_calls, [])
        analyzer.analyze.assert_not_called()
        self.assertFalse(hasattr(self.api, "run"))
        self.assertFalse(hasattr(self.api, "pending_ids"))
        self.assertTrue(worker.run(pending.draft_id))
        instagram.list_media.assert_called_once_with(self.scope, "sample.creator")
        self.assertEqual([call.args for call in instagram.open_media.call_args_list],
                         [(self.scope, "sample.creator", id_) for id_ in
                          ["extra-reel", *[f"post-{i}" for i in range(14, 6, -1)]]])
        status = self.api.status(self.owner, pending.draft_id)
        self.assertEqual(status.outcome, "complete")
        self.assertEqual(status.coverage, Coverage(9, 9, 9, 9))
        self.assertEqual(status.draft.captions.case, "upper")
        self.assertIsNone(status.draft.pacing)
        self.assertEqual(set(status.to_dict()["draft"]), {"captions"})
        self.assert_no_leak(status, "post-14", "sample.creator", "extra-reel")
        self.assertFalse(worker.run(pending.draft_id))
        self.assertEqual(worker.pending_ids(), ())

    def test_admission_recheck_and_scope_isolation(self):
        pending = self.submit()
        result = self.api.submit(self.other, traits=["pacing"], instructions="", instagram_handle="same")
        self.assertEqual(result.reason, "paid_access_pending")
        self.assertEqual(self.api.submit(None, traits=["pacing"], instructions="", instagram_handle="same").reason,
                         "no_identity_context")
        self.admission.waitlist = InMemoryWaitlist()
        self.assertEqual(self.submit().reason, "eligibility_denied")
        self.assertEqual(self.api.status(self.owner, pending.draft_id), pending)
        self.assertEqual(self.api.status(None, pending.draft_id).reason, "no_identity_context")
        forged = replace(self.owner, address=self.other.address)
        self.assertEqual(self.api.status(forged, pending.draft_id).reason, "no_identity_context")
        outside = self.api.status(self.other, pending.draft_id)
        self.assertEqual(outside, self.api.status(self.owner, "0" * 32))
        self.assertEqual(outside.reason, "unknown_draft")
        for admission in (self.admit(program="other-program"), self.admit(PRODUCTION)):
            self.assertEqual(StyleDrafts(self.store, admission).status(self.owner, pending.draft_id), outside)
            worker = StyleDraftWorker(self.store, admission, Mock())
            self.assertEqual(worker.pending_ids(), ())
            self.assertFalse(worker.run(pending.draft_id))

    def test_only_one_worker_can_claim_a_pending_job(self):
        pending = self.submit()
        instagram = Mock()
        instagram.list_media.return_value = [video("one", 10)]
        entered, release = Event(), Event()
        analyzer = Mock()

        def analyze(*_):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("claim test timed out")
            return AnalysisReport()

        analyzer.analyze.side_effect = analyze
        first = self.worker(analyzer, instagram=instagram)
        second = self.worker(analyzer, instagram=instagram)
        with ThreadPoolExecutor(1) as pool:
            running = pool.submit(first.run, pending.draft_id)
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(self.api.status(self.owner, pending.draft_id).outcome, "running")
                self.assertFalse(second.run(pending.draft_id))
            finally:
                release.set()
            self.assertTrue(running.result(timeout=5))
        self.assertEqual(analyzer.analyze.call_count, 1)
        self.assertFalse(second.run(pending.draft_id))

    def test_input_is_a_handle_or_opaque_reference_ids_not_a_url_or_path(self):
        for handle in ("https://instagram.com/name", "/private/path", "@", "..", "a..b", "a/../b", 3):
            with self.subTest(handle=handle):
                result = self.api.submit(self.owner, traits=["captions"], instructions="Study captions",
                                         instagram_handle=handle)
                self.assertEqual(result.reason, "invalid_handle")
                self.assertNotIn(str(handle), result.guidance)
        for traits in ([], ["captions", "captions"], ["audio"], "captions", [{}]):
            with self.subTest(traits=traits):
                self.assertEqual(self.submit(traits=traits).reason, "invalid_traits")
        for instructions in ("", " \t\n", {"script": LEAK}, "a" * 4001):
            self.assertEqual(self.submit(instructions=instructions).reason, "invalid_instructions")
        self.assertEqual(self.api.submit(self.owner, traits=["pacing"], instructions="Study pacing").reason,
                         "invalid_source")
        self.assertEqual(self.worker(Mock()).pending_ids(), ())

    def test_failed_listing_and_empty_measurements_report_truthful_coverage(self):
        listing_error, no_videos, one_video = Mock(), Mock(), Mock()
        listing_error.list_media.side_effect = RuntimeError(LEAK)
        no_videos.list_media.return_value = [video("undated", None), video("photo", 200, "IMAGE")]
        one_video.list_media.return_value = [video("one", 200)]
        analyzer = Mock()
        analyzer.analyze.side_effect = RuntimeError(LEAK)
        for instagram, reason, coverage in ((None, "source_unavailable", Coverage(9, 0, 0, 0)),
                                            (listing_error, "source_unavailable", Coverage(9, 0, 0, 0)),
                                            (no_videos, "no_dated_videos", Coverage(9, 0, 0, 0)),
                                            (one_video, "no_measurements", Coverage(1, 1, 0, 0))):
            with self.subTest(reason=reason):
                pending = self.submit()
                self.assertTrue(self.worker(analyzer, instagram=instagram).run(pending.draft_id))
                status = self.api.status(self.owner, pending.draft_id)
                self.assertEqual(status.outcome, "failed")
                self.assertEqual(status.coverage, coverage)
                self.assertEqual(status.reason, reason)
                self.assertIsNone(status.draft)
                self.assertIn("reference", status.guidance.lower())
                self.assert_no_leak(status)
        self.assertEqual(analyzer.analyze.call_count, 1)

    def test_complete_clip_count_is_complete_when_a_requested_trait_is_unmeasured(self):
        instagram, analyzer = Mock(), Mock()
        instagram.list_media.return_value = [video(f"post-{i}", i + 1) for i in range(9)]
        analyzer.analyze.return_value = AnalysisReport(pacing=PacingGuidance(4), pacing_indices=tuple(range(9)))
        pending = self.submit(traits=["captions", "pacing"])
        self.assertTrue(self.worker(analyzer, instagram=instagram).run(pending.draft_id))
        status = self.api.status(self.owner, pending.draft_id)
        # Completion is analyzed == selected; the unmeasured captions trait shows in coverage.
        self.assertEqual(status.outcome, "complete")
        self.assertEqual(status.coverage, Coverage(9, 9, 9, 0, 9))
        self.assertEqual(set(status.to_dict()["draft"]), {"pacing"})

    def test_interrupted_listing_retains_yielded_clips_but_cannot_claim_complete(self):
        def interrupted():
            yield from (video(f"post-{i}", i + 1) for i in range(9))
            raise RuntimeError(LEAK)

        instagram, analyzer = Mock(), Mock()
        instagram.list_media.return_value = interrupted()
        analyzer.analyze.return_value = AnalysisReport(pacing=PacingGuidance(4), pacing_indices=tuple(range(9)))
        pending = self.submit(traits=["pacing"])
        self.assertTrue(self.worker(analyzer, instagram=instagram).run(pending.draft_id))
        status = self.api.status(self.owner, pending.draft_id)
        self.assertEqual(status.outcome, "partial")
        self.assertEqual(status.coverage, Coverage(9, 9, 9, pacing_analyzed=9))
        self.assertEqual(status.reason, "listing_incomplete")
        self.assert_no_leak(status)

    def test_reference_only_accepts_distinct_validated_objects_in_scope(self):
        port = Mock()
        ids = ("first", "second", "third")
        refs = {id_: ReferenceObject(id_, self.scope, STYLE_REFERENCE, True) for id_ in ids}
        refs["foreign"] = ReferenceObject("foreign", replace(self.scope, account=self.other.account), STYLE_REFERENCE, True)
        refs["otherprogram"] = ReferenceObject("otherprogram", replace(self.scope, program="other"), STYLE_REFERENCE, True)
        refs["otherenvironment"] = ReferenceObject("otherenvironment", replace(self.scope, environment=PRODUCTION),
                                                   STYLE_REFERENCE, True)
        refs["raw"] = ReferenceObject("raw", self.scope, "raw_footage", True)
        refs["unvalidated"] = ReferenceObject("unvalidated", self.scope, STYLE_REFERENCE, False)
        refs["alias"] = refs["third"]
        port.resolve.side_effect = lambda _, id_: refs.get(id_)
        port.open_media.side_effect = lambda _: io.BytesIO(b"media")
        api = StyleDrafts(self.store, self.admission, private_references=port)
        self.assertEqual(api.submit(self.owner, traits=["pacing"], instructions=" ", reference_ids=ids).reason,
                         "invalid_instructions")
        port.resolve.assert_not_called()

        def submit(api, ids):
            return api.submit(self.owner, traits=["pacing"], instructions=LEAK, reference_ids=ids)

        for invalid in (ids[:2], ids + tuple(f"name{i}" for i in range(4)),
                        ids[:2] + ("second",), ids[:2] + ("/private/path",), ids[:2] + ("https://remote",),
                        *(ids[:2] + (key,) for key in ("foreign", "otherprogram", "otherenvironment", "raw",
                                                      "unvalidated", "absent", "alias"))):
            with self.subTest(invalid=invalid):
                self.assertEqual(submit(api, invalid).reason, "invalid_references")
        self.assertEqual(submit(self.api, ids).reason, "reference_route_unavailable")
        prod = StyleDrafts(self.store, self.admit(PRODUCTION), private_references=port)
        port.resolve.reset_mock()
        self.assertEqual(submit(prod, ids).reason, "reference_route_unavailable")
        port.resolve.assert_not_called()
        self.assertEqual(self.worker(Mock()).pending_ids(), ())

        pending = submit(api, ids)
        self.assertEqual((pending.outcome, pending.source_kind), ("pending", STYLE_REFERENCE))
        self.assertEqual(pending.coverage, Coverage(3, pacing_analyzed=0))
        self.assertEqual([call.args for call in port.resolve.call_args_list], [(self.scope, id_) for id_ in ids])
        port.open_media.assert_not_called()
        analyzer = Mock()

        def analyze(sources, *_):
            for source in sources:
                with source() as stream:
                    self.assertEqual(stream.read(), b"media")
            return AnalysisReport(pacing=PacingGuidance(8), pacing_indices=(0, 1, 2))

        analyzer.analyze.side_effect = analyze
        self.assertTrue(self.worker(analyzer, private_references=port).run(pending.draft_id))
        self.assertEqual([call.args for call in port.open_media.call_args_list], [(refs[id_],) for id_ in ids])
        status = api.status(self.owner, pending.draft_id)
        self.assertEqual(status.outcome, "complete")
        self.assertEqual(status.coverage, Coverage(3, 3, 3, pacing_analyzed=3))
        self.assertEqual(status.draft.pacing.cuts_per_min, 8)
        self.assert_no_leak(status, *ids)

        stale = submit(api, ids)
        refs["third"] = refs["raw"]
        self.assertTrue(self.worker(analyzer, private_references=port).run(stale.draft_id))
        self.assertEqual(api.status(self.owner, stale.draft_id).outcome, "failed")
        self.assertEqual(port.open_media.call_count, 5, "the third object failed authorization again on access")

    @staticmethod
    def load_tools():
        """Import the actual modules without requiring their optional numeric/image tools on CI."""
        fetch = import_module(f"{style_analysis.TEARDOWN}.fetch")
        numpy = ModuleType("numpy")
        numpy.array, numpy.float32 = Mock(), object()
        pillow = ModuleType("PIL")
        pillow.Image = pillow.ImageDraw = pillow.ImageFont = object()
        with patch.dict(sys.modules, {"numpy": numpy, "PIL": pillow}):
            look = import_module(f"{style_analysis.TEARDOWN}.look")
            visual = import_module(f"{style_analysis.TEARDOWN}.visual")
        return {f"{style_analysis.TEARDOWN}.{module.__name__.split('.')[-1]}": module
                 for module in (fetch, look, visual)}

    def test_hosted_decoder_reaps_on_failure_and_early_close(self):
        look = self.load_tools()[f"{style_analysis.TEARDOWN}.look"]
        for close_early in (False, True):
            with self.subTest(close_early=close_early):
                process = Mock()
                process.stdout = io.BytesIO(bytes(3))
                process.poll.return_value = None
                process.wait.return_value = 1
                with patch.object(look.subprocess, "Popen", return_value=process), \
                        patch.object(look.np, "frombuffer", create=True), \
                        patch.object(look.np, "uint8", create=True):
                    frames = look.decode(Path("fixture.mp4"), 1, 1)
                    next(frames)
                    if close_early:
                        frames.close()
                        process.kill.assert_called_once()
                    else:
                        with self.assertRaisesRegex(ValueError, "video decode failed"):
                            next(frames)
                        process.kill.assert_not_called()
                self.assertTrue(process.stdout.closed)
                process.wait.assert_called_once()

    def test_real_adapter_calls_teardown_and_never_exports_source_data(self):
        tools = self.load_tools()
        look, visual = (tools[f"{style_analysis.TEARDOWN}.{module}"] for module in ("look", "visual"))
        ocr = Mock()
        look_row = {"captions": {"present": True, "y_pct": 75, "x_pct": 50, "size_pct": 4,
                                 "words_per_caption": 3, "lines": 1, "case": "sentence", "stack_pct": 0},
                    "face": {"present_pct": None},
                    "graphics": {"share_pct": 0, "per_min": 0, "hold_s": None, "ease_in_s": None, "palette": []},
                    "samples": [{"text": LEAK}]}
        instagram = Mock()
        instagram.list_media.return_value = [video("bad", 400), video("oversized", 300),
                                             video("unvalidated", 250), video("good", 200)]

        def open_media(_, __, id_):
            if id_ == "bad":
                raise RuntimeError(LEAK)
            return io.BytesIO({"oversized": b"abcde", "unvalidated": b"no", "good": b"abcd"}[id_])

        def validate(path):
            self.assertIn(path.name, ("v2.mp4", "v3.mp4"))
            if path.read_bytes() == b"no":
                return False
            self.assertEqual(path.read_bytes(), b"abcd")

        instagram.open_media.side_effect = open_media
        faces = Mock(name="faces")
        visual_row = {"width": 720, "height": 1280, "duration_s": 30, "cuts": [2.0, 4.0],
                      "cut_kinds": ["hard", "hard"], "median_shot_s": 15.0, "cuts_per_10s": 0.67,
                      "zooms": [], "camera": {"pan_per_min": 0.0, "shake_pct": 0}, "sheets": [LEAK]}
        with TemporaryDirectory() as directory, \
                patch("hosted.style_analysis.import_module", side_effect=tools.__getitem__), \
                patch.object(look, "ocr_engine", return_value=("vision", ocr)) as engine, \
                patch.object(look, "face_detector", return_value=faces) as face_detector, \
                patch.object(look, "measure_video", return_value=look_row) as caption, \
                patch.object(look, "merge", wraps=look.merge) as merge, \
                patch.object(visual, "measure_video", return_value=visual_row) as pacing:
            root = Path(directory).resolve()
            validator = Mock(side_effect=validate)
            worker = self.worker(TeardownAnalysis(validate_media=validator, max_bytes=4, workspace_root=root),
                                 instagram=instagram)
            pending = self.submit(traits=["captions", "pacing"])
            self.assertTrue(worker.run(pending.draft_id))
            self.assertEqual(validator.call_count, 2)
            path = validator.call_args.args[0]
            self.assertEqual(path.parent.parent, root)
            engine.assert_called_once_with()
            face_detector.assert_called_once_with()
            caption.assert_called_once_with(path, [], ocr=ocr, faces=faces, engine="vision")
            self.assertEqual(merge.call_args.args[0], [look_row])
            self.assertEqual(len(merge.call_args.args[1]), 1)
            self.assertEqual(merge.call_args.args[1][0]["duration_s"], 30)
            self.assertIn("pace", merge.call_args.args[2])
            pacing.assert_called_once()
            self.assertEqual(pacing.call_args.args[0], path)
            self.assertEqual(pacing.call_args.args[1].name, "sheets")
            self.assertEqual(pacing.call_args.kwargs, {})
            self.assertEqual(list(root.iterdir()), [])
        status = self.api.status(self.owner, pending.draft_id)
        self.assertEqual(status.outcome, "partial")
        self.assertEqual(status.coverage, Coverage(4, 4, 1, 1, 1))
        self.assertEqual(status.references, (ReferenceCoverage(1, False, False, True),
                                            ReferenceCoverage(2, False, False, True),
                                            ReferenceCoverage(3, False, False, True),
                                            ReferenceCoverage(4, True, True)))
        self.assertEqual(status.draft.captions.y_pct, 75)
        self.assertEqual(status.draft.pacing.cuts_per_min, 4)
        self.assertEqual(status.draft.style["pace"]["cuts_per_10s"], 0.67)
        self.assert_no_leak(status, "v3.mp4", "sample.creator")

    def test_ocr_absent_unknown_and_measured_absence_are_distinct(self):
        tools = self.load_tools()
        look = tools[f"{style_analysis.TEARDOWN}.look"]
        visual = tools[f"{style_analysis.TEARDOWN}.visual"]
        instagram = Mock()
        instagram.list_media.return_value = [video("one", 200)]
        instagram.open_media.side_effect = lambda *_: io.BytesIO(b"clip")
        face = {"present_pct": None}
        graphics = {"share_pct": 0, "per_min": 0, "hold_s": None, "ease_in_s": None, "palette": []}
        unknown_row = {"captions": {"present": None}, "face": face, "graphics": graphics}
        absent_row = {"captions": {"present": False}, "face": face, "graphics": graphics}
        visual_row = {"width": 720, "height": 1280, "duration_s": 30, "cuts": [3.0],
                      "cut_kinds": ["hard"], "median_shot_s": 30.0, "cuts_per_10s": 0.33,
                      "zooms": [], "camera": {"pan_per_min": 0.0, "shake_pct": 0}}
        adapter = TeardownAnalysis(validate_media=Mock(return_value=None), max_bytes=5)
        # With no OCR engine look.py itself reports present=None; the full pipeline still
        # measures the clip visually, so the draft completes, but captions stay unmeasured
        # (None) rather than measured-absent (CaptionGuidance(False)).
        for engine_result, row, expected_captions, expected_coverage in (
                ((None, None), unknown_row, None, Coverage(1, 1, 1, 0)),
                (("vision", Mock()), unknown_row, None, Coverage(1, 1, 1, 0)),
                (("vision", Mock()), absent_row, CaptionGuidance(False), Coverage(1, 1, 1, 1))):
            with (patch("hosted.style_analysis.import_module", side_effect=tools.__getitem__),
                  patch.object(look, "ocr_engine", return_value=engine_result),
                  patch.object(look, "face_detector", return_value=None),
                  patch.object(visual, "measure_video", return_value=visual_row),
                  patch.object(look, "measure_video", return_value=row) as measure):
                draft = self.submit()
                self.assertTrue(self.worker(adapter, instagram=instagram).run(draft.draft_id))
                status = self.api.status(self.owner, draft.draft_id)
                self.assertEqual(status.outcome, "complete")
                self.assertEqual(measure.call_count, 1)
                self.assertIs(measure.call_args.kwargs["ocr"], engine_result[1])
                self.assertEqual(status.coverage, expected_coverage)
                self.assertEqual(status.draft.captions, expected_captions)
                self.assertEqual(status.draft.pacing, PacingGuidance(2))
