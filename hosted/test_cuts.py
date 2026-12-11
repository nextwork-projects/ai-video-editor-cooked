"""Cut integration with actual cooked. render/verification code and fixture-only ASR/editorial."""
import copy
import hashlib
import json
import math
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
import wave
from array import array
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from .access import Principal
from .admission import TEST_GRANT, GrantEvent
from .api.app import Composition
from .config import Config
from .cut_worker import (MODEL_FILES, Engine, LocalEditorial, OpenAIEditorial, Worker,
                         editorial_plan, load, splices_inside_words, worker_step)
from .cuts import (CutError, binding, corrected_plan, correction_for, file_digest, media_duration,
                   projection, source_duration, verification_receipt)
from .projects import StylePin
from .uploads import FFmpegValidator, MediaConfig, Uploads

HAS_FFMPEG = os.name != "nt" and shutil.which("ffmpeg") and shutil.which("ffprobe")
WORDS = [
    {"type": "word", "text": word, "start": start, "end": start + 0.24}
    for word, start in (
        ("Today", 0.5), ("we", 0.76), ("begin.", 1.02), ("Wait,", 2.3), ("sorry.", 2.56),
        ("Keep", 3.8), ("the", 4.06), ("detail.", 4.32), ("Terima", 5.15), ("kasih.", 5.41),
    )
]


def fixture_video(directory, words=WORDS, fps=30):
    """Silent gaps and voiced-tone analogues; no user or repository media."""
    audio = directory / "fixture.wav"
    rate = 16000
    audio_samples = array("h", [0]) * (rate * 7)
    for word in words:
        for n in range(int(word["start"] * rate), int(word["end"] * rate)):
            audio_samples[n] = int(9000 * math.sin(2 * math.pi * 440 * n / rate))
    with wave.open(str(audio), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(audio_samples.tobytes())
    video = directory / "fixture.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=s=160x120:r={fps}",
                    "-i", str(audio), "-shortest", "-c:v", "libx264", "-c:a", "aac", str(video)],
                   check=True, timeout=30)
    return video


class FixtureEditorial:
    name = "fixture-provider"

    def decide(self, transcript, candidates, timeout):
        if "Terima kasih" not in transcript or not candidates or timeout <= 0:
            raise RuntimeError("bad editorial evidence")
        return {"spans": [{"text": "Wait, sorry.", "kind": "meta"}]}, "fixture-model"


def fixture_engine(directory, transcriber=None):
    model = directory / "fixture-model"
    model.mkdir(exist_ok=True)
    for name in MODEL_FILES:
        (model / name).write_text("fixture only", encoding="utf-8")

    def asr(media):
        # Inject deterministic ASR only. The render and verifier actually run. This is not speech
        # accuracy evidence; the fixture's audio is synthetic, and intended words are used as labels.
        return load(media.parent / "words.json") if media.name == "cut.mp4" else WORDS

    return Engine(model, transcriber=asr if transcriber is None else transcriber)


def attach_fixture(parts, principal, project, video):
    uploads = Uploads(parts.store, parts.admission, parts.cuts.sources,
                      FFmpegValidator(MediaConfig(("mov",), ("h264",), ("aac",), True, 5, 10)),
                      ttl=timedelta(minutes=2))
    intent = uploads.begin(principal, project.id, video.stat().st_size)
    with video.open("rb") as stream:
        result = uploads.receive(principal, intent.intent_id, stream)
    if result.outcome != "completed":
        raise RuntimeError(result)
    return parts.store.pin_setup_style(project.account, project.program, project.id, StylePin("style", "1"))


class CutsTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        waitlist = self.directory / "waitlist.json"
        waitlist.write_text('["owner@example.invalid"]', encoding="utf-8")
        self.parts = Composition.build(Config("development", self.directory, b"s" * 32,
                                              timedelta(minutes=15), waitlist))
        self.addCleanup(self.parts.close)
        now = datetime.now(timezone.utc)
        account = self.parts.access.accounts.account_for("owner@example.invalid", now)
        self.parts.admission.accept(GrantEvent("test-grant", TEST_GRANT, "development", account.id, now))
        self.owner = Principal(account.id, account.address, "test-session", now)
        self.project = self.parts.projects.claim(self.owner, "test-creation").project
        self.cuts = self.parts.cuts
        self.store = self.cuts.store
        self.now = 1000
        self.store.clock = lambda: self.now

    def attach_bytes(self):
        key = "a" * 64
        with self.cuts.sources.create(key) as stream:
            stream.write(b"synthetic bytes for queue-only tests")
        self.cuts.sources.finalize(key)
        p = self.project
        self.parts.store.attach_source_if_empty(p.account, p.program, p.id, "raw_" + key)
        self.project = self.parts.store.pin_setup_style(p.account, p.program, p.id, StylePin("style", "1"))

    def state(self):
        return self.cuts.status(self.owner, self.project.id)

    def start(self):
        return self.cuts.request(self.owner, self.project.id)

    def test_missing_source_and_provider_fail_closed(self):
        with self.assertRaisesRegex(CutError, "not_ready"):
            self.start()
        self.attach_bytes()
        self.start()
        worker = Worker(self.cuts, None, None)
        self.assertTrue(worker.run_once())
        result = self.state()
        self.assertEqual(result["state"], "failed")
        self.assertIn("editorial service", result["error"])
        self.assertIsNone(result["review"])
        self.assertEqual(result["stage"], "setup")
        self.assertTrue(result["can_start"])

    def test_non_admitted_owner_cannot_start_an_eligible_cut(self):
        self.attach_bytes()
        with patch.object(self.cuts.admission, "evaluate",
                          return_value=unittest.mock.Mock(allowed=False)):
            with self.assertRaisesRegex(CutError, "cut_not_allowed"):
                self.start()
        self.assertIsNone(self.state()["review"])

    def test_expired_attempt_is_fenced_and_retries_are_bounded(self):
        self.attach_bytes()
        now = 1000
        self.store.clock = lambda: now
        self.store.lease_seconds = 10
        job, replay = self.start()
        self.assertFalse(replay)
        self.assertEqual(self.start(), (job, True))
        first = self.store.claim()
        self.assertFalse(self.cuts.publish({**first, "account": "other"}, {}, Path("absent")))
        self.assertFalse(self.cuts.publish({**first, "source": "other"}, {}, Path("absent")))
        self.assertFalse(self.cuts.publish({**first, "parent": "stale"}, {}, Path("absent")))
        now += 10
        self.assertFalse(self.cuts.publish(first, {}, Path("absent")))
        second = self.store.claim()
        self.assertNotEqual(first["lease"], second["lease"])
        self.assertEqual(second["attempt"], 2)
        self.assertFalse(self.cuts.publish(first, {}, Path("absent")))
        now += 10
        self.assertEqual(self.state()["state"], "failed")
        self.assertIsNone(self.store.claim())
        self.assertEqual(self.state()["state"], "failed")
        self.assertIsNone(self.state()["review"])

    def test_deletion_fences_in_flight_work(self):
        self.attach_bytes()
        self.start()
        job = self.store.claim()
        preview = self.parts.projects.delete_confirmation(self.owner, self.project.id)
        self.assertEqual(self.parts.projects.delete_project(self.owner, preview).outcome, "deleted")
        self.assertFalse(self.cuts.publish(job, {}, Path("unused")))
        self.assertIsNone(self.store.claim())
        with patch("hosted.persistence.sqlite.secrets.token_hex", return_value=self.project.id):
            with self.assertRaisesRegex(ValueError, "duplicate project id"):
                self.parts.projects.claim(self.owner, "replacement")

    def test_unusable_provider_config_and_malformed_decisions(self):
        env = {"KEMBAR_CUT_EDITORIAL_PROVIDER": "openai", "KEMBAR_CUT_EDITORIAL_MODEL": "gpt-test-2026-01-01",
               "KEMBAR_CUT_OPENAI_API_KEY": "sk-test-not-a-real-credential"}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(CutError, "provider_unavailable"):
                OpenAIEditorial.from_env()
        with patch.dict(os.environ, {**env, "KEMBAR_CUT_ALLOW_TRANSCRIPT_EGRESS": "yes"}, clear=True):
            self.assertEqual(OpenAIEditorial.from_env().model, env["KEMBAR_CUT_EDITORIAL_MODEL"])
        invalid = ({}, {"spans": [{"text": "not in source", "kind": "meta"}]},
                   {"spans": [{"text": "Today", "kind": "manual"}]},
                   {"spans": [{"text": "Today", "kind": "meta", "after": 0}]})
        for decision in invalid:
            with self.subTest(decision=decision), self.assertRaisesRegex(CutError, "provider_decision_invalid"):
                editorial_plan(decision, WORDS)
        repeated = [*WORDS, *WORDS]
        with self.assertRaisesRegex(CutError, "provider_decision_invalid"):
            editorial_plan({"spans": [{"text": "Today", "kind": "retake"}]}, repeated)
        self.assertEqual(editorial_plan({"spans": []}, WORDS), [])

    def test_local_editorial_provider_selects_without_credentials_and_decides_from_candidates(self):
        with patch.dict(os.environ, {"KEMBAR_CUT_EDITORIAL_PROVIDER": "local"}, clear=True):
            provider = LocalEditorial.from_env()
        self.assertIsNotNone(provider)
        self.assertEqual(provider.name, "local")
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(LocalEditorial.from_env())
        transcript = ("# clip 10 tokens\n"
                      "[0.50-1.26] Today we begin.\n"
                      "[2.30-2.80] Wait, sorry.\n"
                      "[3.80-4.56] Keep the detail.\n"
                      "[5.15-5.65] Terima kasih.\n")
        candidates = ("# Candidates found in code\n\n"
                      "- 0.50s `retake` \"Today we\" -> said again: \"Today we begin.\"\n"
                      "- 2.30s `meta` \"Wait, sorry.\"\n")
        decision, model = provider.decide(transcript, candidates, 5)
        self.assertEqual(model, "local-heuristic-1")
        plan = editorial_plan(decision, WORDS)
        self.assertEqual([(span["kind"], span["quote"]) for span in plan],
                         [("retake", "Today we"), ("meta", "Wait, sorry.")])

    def test_correction_requires_disambiguation_for_repeated_quote(self):
        parent = {
            "raw": [*WORDS, *WORDS], "fitted": [*WORDS, *WORDS], "source_s": 7.0,
            "plan": [{"first": 3, "last": 4, "kind": "meta", "quote": "Wait, sorry."}],
            "provenance": {"settings": {"pause": None}},
        }
        with self.assertRaisesRegex(CutError, "ambiguous_correction"):
            correction_for('Keep "Wait, sorry."', parent)
        self.assertEqual(correction_for('Keep "Wait, sorry." occurrence 1', parent), {"restore": [3, 4]})
        self.assertEqual(correction_for('Hapus "Wait, sorry." kemunculan 2', parent), {"cut": [13, 14]})
        self.assertEqual(correction_for('Kembalikan potongan 1', parent), {"restore": [3, 4]})
        parent["raw"] = [{**WORDS[0], "unheard_s": 1}, *WORDS[1:]]
        with self.assertRaisesRegex(CutError, "ambiguous_correction"):
            correction_for('Remove "Today"', parent)

    def test_flip_correction_toggles_render_state_without_changing_plan(self):
        parent = {
            "raw": WORDS, "fitted": WORDS, "source_s": 7.0,
            "plan": [{"first": 3, "last": 4, "kind": "meta", "quote": "Wait, sorry."}],
            "provenance": {"settings": {"pause": None}, "mirror": {"suspected": True, "flipped": False}},
        }
        self.assertEqual(correction_for("flip", parent), {"flip": True})
        self.assertEqual(correction_for("Balikkan", parent), {"flip": True})
        with self.assertRaisesRegex(CutError, "no_change"):
            correction_for("unflip", parent)
        plan, pause, keeps, restored = corrected_plan(parent, {"flip": True})
        self.assertEqual(plan, parent["plan"])
        self.assertIsNone(pause)
        parent["provenance"]["mirror"]["flipped"] = True
        self.assertEqual(correction_for("unflip", parent), {"flip": False})
        with self.assertRaisesRegex(CutError, "no_change"):
            correction_for("flip", parent)

    def test_restore_subspan_splits_both_sides_without_mutating_parent(self):
        parent = {
            "raw": WORDS, "fitted": WORDS, "source_s": 7.0,
            "plan": [{"first": 0, "last": 2, "kind": "meta", "quote": "Today we begin."}],
            "provenance": {"settings": {"pause": None}},
        }
        change = correction_for('Keep "we"', parent)
        plan, _, keeps, restored = corrected_plan(parent, change)
        self.assertEqual(plan, [{"first": 0, "last": 0, "kind": "meta", "quote": "Today"},
                                {"first": 2, "last": 2, "kind": "meta", "quote": "begin."}])
        self.assertEqual(restored, [1])
        self.assertEqual(keeps, [])
        self.assertEqual(parent["plan"][0]["quote"], "Today we begin.")

    def test_pause_selectors_skip_internal_gaps_and_clamp_legacy_slots(self):
        words = [{"text": text, "start": start, "end": end}
                 for text, start, end in (("one", .2, .3), ("two", .55, .65),
                                         ("three", 1.00, 1.10), ("four", 1.35, 1.45))]
        parent = {"fitted": words, "timeline": [[0, .1], [.7, .8]], "source_s": 2.0,
                  "plan": [{"first": 0, "last": 1, "kind": "meta"}]}
        tokens = projection(words, parent["timeline"], parent["source_s"], parent["plan"])
        pauses = [token for token in tokens if token["kind"] == "pause"]
        # Edge and internal gaps reserve ordinals 1 and 2 but are never selectable.
        self.assertEqual([token["pause"] for token in pauses], [3, 4])
        for selector in (1, 2, 5):
            with self.assertRaisesRegex(CutError, "ambiguous_correction"):
                correction_for(f"Restore pause {selector}", parent)
        self.assertEqual(correction_for("Restore pause 3", parent), {"restore_pause": [.65, 1.00]})

        # Labels that run past the source cannot create a pause the renderer can emit.
        beyond = [{**word} for word in words]
        beyond[2].update(end=2.5)
        beyond[3].update(start=2.7, end=3.0)
        clamped = {**parent, "fitted": beyond}
        pauses = [token for token in projection(beyond, clamped["timeline"], 2.0, clamped["plan"])
                  if token["kind"] == "pause"]
        self.assertEqual([token["pause"] for token in pauses], [3])
        with self.assertRaisesRegex(CutError, "ambiguous_correction"):
            correction_for("Restore pause 5", clamped)

    def test_legacy_manifest_reprojects_numbered_pauses_without_mutation(self):
        words = copy.deepcopy(WORDS)
        plan = [{"first": 3, "last": 4, "kind": "meta", "quote": "Wait, sorry."}]
        timeline = [[0.45, 1.32], [3.72, 4.62], [5.06, 5.72]]
        manifest = {
            "id": "c" * 32, "video_s": 2.43, "source_s": 7.0,
            "fitted": words, "timeline": timeline, "plan": plan,
            "tokens": [{"kind": "pause", "seconds": 0.4},
                       {"kind": "removed", "text": "Wait,", "reason": "meta",
                        "removal": 1, "source_time": 2.3}],
        }
        scope = (self.project.account, self.project.program, self.project.id)
        with self.parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, NULL, ?)",
                (manifest["id"], self.project.id, json.dumps(manifest)))
            connection.execute("UPDATE projects SET stage = 'cut_review', cut_revision = ? WHERE id = ?",
                               (manifest["id"], self.project.id))
        review = self.state()["review"]
        expected = projection(words, timeline, 7.0, plan)
        self.assertEqual(review["tokens"], expected)
        self.assertTrue([t for t in expected if t["kind"] == "pause" and "pause" in t])
        stored = self.store.revision(scope, manifest["id"])
        self.assertEqual(stored, manifest)
        self.assertNotIn("pause", stored["tokens"][0])

    def test_overlapping_pause_restore_is_refused_before_queueing(self):
        words = [
            {"type": "word", "text": "One", "start": 0.2, "end": 0.3},
            {"type": "word", "text": "two", "start": 0.6, "end": 0.7},
            {"type": "word", "text": "three", "start": 0.5, "end": 0.9},
            {"type": "word", "text": "four", "start": 1.2, "end": 1.3},
        ]
        manifest = {
            "id": "e" * 32, "source_s": 2.0, "video_s": 0.21,
            "raw": words, "fitted": words, "timeline": [[0.2, 0.3], [1.2, 1.3]],
            "plan": [{"first": 1, "last": 2, "kind": "meta", "quote": "two three"}],
            "tokens": [],
        }
        self.attach_bytes()
        scope = (self.project.account, self.project.program, self.project.id)
        with self.parts.database.transaction() as connection:
            connection.execute(
                "INSERT INTO cut_revisions (id, project_id, parent, manifest) VALUES (?, ?, NULL, ?)",
                (manifest["id"], self.project.id, json.dumps(manifest)))
            connection.execute("UPDATE projects SET stage = 'cut_review', cut_revision = ? WHERE id = ?",
                               (manifest["id"], self.project.id))
        with self.assertRaises(CutError) as caught:
            self.cuts.request(self.owner, self.project.id, manifest["id"], "Restore pause 2")
        self.assertEqual(caught.exception.code, "overlapping_removal")
        self.assertIn("Removal 1", caught.exception.message)
        self.assertIsNone(self.store.claim())

    def test_overlapping_and_unrestorable_restores_are_refused_before_queueing(self):
        words = copy.deepcopy(WORDS)
        # Overlapping fitted labels: neither word can be kept without the other.
        words[4].update(start=2.35, end=2.5)
        parent = {
            "raw": words, "fitted": words, "source_s": 7.0,
            "plan": [{"first": 3, "last": 4, "kind": "meta", "quote": "Wait, sorry."}],
            "provenance": {"settings": {"pause": None}},
        }
        with self.assertRaises(CutError) as caught:
            correction_for('Keep "Wait,"', parent)
        self.assertEqual(caught.exception.code, "overlapping_removal")
        self.assertIn("Removal 1", caught.exception.message)
        self.assertIn("Restore Removal 1", caught.exception.guidance)
        self.assertEqual(correction_for("Restore removal 1", parent), {"restore": [3, 4]})

        point = copy.deepcopy(words)
        point[4].update(start=2.56, end=2.56)
        point_parent = {**parent, "raw": point, "fitted": point}
        with self.assertRaises(CutError) as caught:
            correction_for('Keep "sorry."', point_parent)
        self.assertEqual(caught.exception.code, "unrestorable_span")
        self.assertIn("measurable length", caught.exception.message)

        punctuation = copy.deepcopy(WORDS)
        punctuation[4]["text"] = "!!"
        punctuation_parent = {
            "raw": punctuation, "fitted": punctuation,
            "plan": [{"first": 3, "last": 4, "kind": "meta", "quote": "Wait, !!"}],
            "provenance": {"settings": {"pause": None}},
        }
        with self.assertRaises(CutError) as caught:
            correction_for('Keep "Wait,"', punctuation_parent)
        self.assertEqual(caught.exception.code, "unrestorable_span")

    def test_unclaimed_queue_expires_and_accepts_fresh_request(self):
        self.attach_bytes()
        first, _ = self.start()
        self.now += self.store.queue_seconds
        self.assertEqual(self.state()["state"], "failed")
        self.assertIn("No worker picked up", self.state()["error"])
        self.assertIsNone(self.store.claim())
        second, replay = self.start()
        self.assertFalse(replay)
        self.assertNotEqual(first, second)

    def test_lease_expiring_during_sql_writes_rolls_back_publication(self):
        self.attach_bytes()
        self.start()
        job = self.store.claim()
        revision = "0" * 32
        scope = self.project.account, self.project.program, self.project.id
        with patch.object(self.store, "clock", side_effect=(job["expires"] - 1, job["expires"])):
            self.assertFalse(self.store.publish(job, {"id": revision, "binding": binding(job)}))
        self.assertIsNone(self.store.revision(scope, revision))
        self.assertIsNone(self.state()["review"])
        self.assertEqual(self.state()["state"], "running")

    def test_worker_loop_retries_only_sqlite_contention(self):
        busy = sqlite3.OperationalError()
        busy.sqlite_errorcode = sqlite3.SQLITE_BUSY | (2 << 8)
        worker = unittest.mock.Mock()
        worker.run_once.side_effect = [busy, busy, True]
        waits = []
        self.assertTrue(worker_step(worker, wait=waits.append))
        self.assertEqual(waits, [0.1, 0.2])
        worker.run_once.side_effect = sqlite3.OperationalError("not contention")
        with self.assertRaises(sqlite3.OperationalError):
            worker_step(worker, wait=self.fail)

    def test_source_reports_multi_track_and_duration_errors(self):
        for duration, tracks, error in (("2", 2, "multiple_audio_tracks"), ("1800.01", 1, "source_too_long")):
            media = {"format": {"duration": duration}, "streams": [{"codec_type": "audio"}] * tracks}
            with patch("hosted.cuts.subprocess.run", return_value=unittest.mock.Mock(stdout=json.dumps(media))):
                with self.assertRaisesRegex(CutError, error):
                    source_duration(Path("unused"))

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_restored_pause_survives_a_later_pacing_rebuild(self):
        video = fixture_video(self.directory)
        self.project = attach_fixture(self.parts, self.owner, self.project, video)
        worker = Worker(self.cuts, FixtureEditorial(), fixture_engine(self.directory))
        self.start()
        self.assertTrue(worker.run_once())
        first = self.state()["review"]
        scope = self.project.account, self.project.program, self.project.id
        original = self.store.revision(scope, first["id"])
        self.assertEqual(original["keeps"], [])
        index = next(i for i, token in enumerate(first["tokens"]) if token.get("text") == "Terima")
        pause = first["tokens"][index - 1]
        self.assertEqual(set(pause), {"kind", "seconds", "pause"})
        keep = correction_for(f"Kembalikan jeda {pause['pause']}", original)["restore_pause"]
        self.assertEqual(keep, [WORDS[7]["end"], WORDS[8]["start"]])
        with self.assertRaisesRegex(CutError, "ambiguous_correction"):
            correction_for("Restore pause 99999", original)

        self.cuts.request(self.owner, self.project.id, first["id"], f"Restore pause {pause['pause']}")
        self.assertTrue(worker.run_once())
        restored = self.state()["review"]
        self.assertNotEqual(restored["id"], first["id"], self.state())
        self.assertGreater(restored["duration"], first["duration"])
        self.assertEqual(restored["tokens"][index - 1]["text"], "Terima")
        parent = self.store.revision(scope, restored["id"])
        self.assertEqual(parent["keeps"], [keep])
        self.assertEqual(self.store.revision(scope, first["id"]), original)

        # The leading and trailing source gaps cannot be emitted by keep ranges,
        # so they are never offered as selectors. Their ordinals stay reserved.
        self.assertEqual(restored["tokens"][0]["text"], "Today")
        with self.assertRaisesRegex(CutError, "ambiguous_correction"):
            self.cuts.request(self.owner, self.project.id, restored["id"], "Restore pause 1")
        self.cuts.request(self.owner, self.project.id, restored["id"], "Restore pause 2")
        self.assertTrue(worker.run_once())
        restored = self.state()["review"]
        index = next(i for i, token in enumerate(restored["tokens"]) if token.get("text") == "Wait,")
        self.assertEqual(restored["tokens"][index - 1]["text"], "begin.")
        parent = self.store.revision(scope, restored["id"])
        self.assertEqual(parent["keeps"], [[WORDS[2]["end"], WORDS[3]["start"]], keep])

        self.cuts.request(self.owner, self.project.id, restored["id"], "Tighten pauses")
        job = self.store.claim()
        with self.cuts.workspace() as attempt:
            data, render = worker.engine.run(job, video, parent, Path(attempt), worker.provider, 60)
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(job, {**data, "keeps": []}, render)
            # Even a matching receipt cannot make a re-trimmed timeline acceptable.
            retrimmed = copy.deepcopy(data["timeline"])
            interval = next(i for i, (start, end) in enumerate(retrimmed)
                            if start <= keep[0] and end >= keep[1])
            start, end = retrimmed[interval]
            retrimmed[interval:interval + 1] = [[start, 4.8], [4.9, end]]
            receipt = verification_receipt(job, data["source_sha256"], data["source_fps"],
                                           retrimmed, data["artifact"])
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(job, {**data, "timeline": retrimmed, "verification": receipt}, render)
            self.assertEqual(self.state()["review"], restored)
            self.assertTrue(self.cuts.publish(job, data, render))
        tightened = self.state()["review"]
        self.assertNotEqual(tightened["id"], restored["id"])
        index = next(i for i, token in enumerate(tightened["tokens"]) if token.get("text") == "Terima")
        self.assertEqual(tightened["tokens"][index - 1]["text"], "detail.")
        self.assertEqual(tightened["tokens"][0]["text"], "Today")
        self.assertEqual(self.store.revision(scope, tightened["id"])["keeps"], parent["keeps"])

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_guarded_keep_does_not_reintroduce_a_short_adjacent_removal(self):
        words = copy.deepcopy(WORDS)
        words[4].update(start=2.90, end=2.94)
        video = fixture_video(self.directory, words, 100)
        self.project = attach_fixture(self.parts, self.owner, self.project, video)
        engine = fixture_engine(self.directory,
                                lambda media: load(media.parent / "words.json")
                                if media.name == "cut.mp4" else words)
        worker = Worker(self.cuts, FixtureEditorial(), engine)
        scope = self.project.account, self.project.program, self.project.id
        self.start()
        self.assertTrue(worker.run_once())
        first = self.state()["review"]
        self.cuts.request(self.owner, self.project.id, first["id"], 'Keep "sorry."')
        self.assertTrue(worker.run_once())
        partial = self.state()["review"]
        self.assertNotEqual(partial["id"], first["id"], self.state())
        self.assertEqual([t["text"] for t in partial["tokens"] if t["kind"] == "removed"], ["Wait,"])
        self.cuts.request(self.owner, self.project.id, partial["id"], 'Keep "Wait,"')
        self.assertTrue(worker.run_once())
        restored = self.state()["review"]
        self.assertNotEqual(restored["id"], partial["id"], self.state())
        index = next(i for i, token in enumerate(restored["tokens"]) if token.get("text") == "sorry.")
        pause = restored["tokens"][index - 1]
        self.assertEqual(pause["kind"], "pause")
        self.cuts.request(self.owner, self.project.id, restored["id"],
                          f"Restore pause {pause['pause']}")
        self.assertTrue(worker.run_once())
        with_pause = self.state()["review"]
        self.assertNotEqual(with_pause["id"], restored["id"], self.state())
        restored = with_pause
        parent = self.store.revision(scope, restored["id"])
        self.assertEqual(parent["restored_words"], [3, 4])
        self.assertEqual(parent["keeps"], [[words[3]["end"], words[4]["start"]]])
        self.cuts.request(self.owner, self.project.id, restored["id"], 'Remove "sorry."')
        job = self.store.claim()
        with self.cuts.workspace() as attempt:
            data, render = engine.run(job, video, parent, Path(attempt), worker.provider, 60)
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(job, {**data, "restored_words": []}, render)
            # Ordinary projection still marks Wait as retained; verified restorations
            # must reject the same timeline even though the receipt is intact.
            clipped = copy.deepcopy(data["timeline"])
            i = next(i for i, (a, b) in enumerate(clipped) if a <= 2.3 and b >= 2.54)
            a, b = clipped[i]
            clipped[i:i + 1] = [[a, 2.4], [2.49, b]]
            tokens = projection(words, clipped, parent["source_s"], data["plan"])
            self.assertIn("Wait,", [t["text"] for t in tokens if t["kind"] == "retained"])
            receipt = verification_receipt(job, data["source_sha256"], data["source_fps"],
                                           clipped, data["artifact"])
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(job, {**data, "timeline": clipped, "verification": receipt}, render)
            self.assertTrue(self.cuts.publish(job, data, render))
        final = self.state()["review"]
        self.assertNotEqual(final["id"], restored["id"], self.state())
        self.assertEqual([t["text"] for t in final["tokens"] if t["kind"] == "removed"], ["sorry."])
        published = self.store.revision(scope, final["id"])
        self.assertEqual(published["restored_words"], [3])
        self.assertEqual(published["keeps"], parent["keeps"])

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_real_encoding_private_revisions_and_correction_matrix(self):
        video = fixture_video(self.directory)
        self.project = attach_fixture(self.parts, self.owner, self.project, video)
        worker = Worker(self.cuts, FixtureEditorial(), fixture_engine(self.directory))
        self.start()
        self.assertTrue(worker.run_once())
        first_state = self.state()
        self.assertIsNone(first_state["error"], first_state)
        first = first_state["review"]
        self.assertEqual(first_state["stage"], "cut_review")
        self.assertEqual({t["kind"] for t in first["tokens"]}, {"retained", "removed", "pause"})
        self.assertEqual([t["text"] for t in first["tokens"] if t["kind"] == "removed"], ["Wait,", "sorry."])
        stored = self.cuts.source_path(self.project.source)
        self.assertEqual(video.read_bytes(), stored.read_bytes())

        def play(draft):
            revision = draft["id"]
            stream, size = self.cuts.playback(self.owner, self.project.id, revision, draft["playback"])
            with stream:
                self.assertEqual(media_duration(stream.name), self.state()["review"]["duration"]
                                 if revision == self.state()["review"]["id"] else first["duration"])
                b = stream.read()
                self.assertEqual(size, len(b))
                return hashlib.sha256(b).hexdigest()

        first_video = play(first)
        for text in ("put it back", 'Remove “not found”', 'Keep "Wait, sorry. Keep"', 'Keep "Today"'):
            with self.subTest(text=text), self.assertRaisesRegex(CutError, "ambiguous_correction"):
                self.cuts.request(self.owner, self.project.id, first["id"], text)
        self.assertEqual(self.state()["review"], first)
        correction, _ = self.cuts.request(self.owner, self.project.id, first["id"], 'Tolong kembalikan “Wait, sorry.”')
        self.assertEqual(self.cuts.request(self.owner, self.project.id, first["id"], 'Restore removal 1'),
                         (correction, True))
        with self.assertRaisesRegex(CutError, "cut_in_progress"):
            self.cuts.request(self.owner, self.project.id, first["id"], 'Tighten pauses')
        self.assertEqual(self.state()["review"], first)
        self.assertTrue(Worker(self.cuts, None, worker.engine).run_once())
        second = self.state()["review"]
        self.assertNotEqual(second["id"], first["id"], self.state())
        self.assertNotIn("removed", {t["kind"] for t in second["tokens"]})
        self.assertNotEqual(play(second), first_video)
        self.assertEqual(play(first), first_video)
        with self.assertRaisesRegex(CutError, "stale_revision"):
            self.cuts.request(self.owner, self.project.id, first["id"], 'Remove "Wait, sorry."')

        self.cuts.request(self.owner, self.project.id, second["id"], 'Remove "Terima kasih."')
        third_job = self.store.claim()
        current, parent = self.store.work_input(third_job)
        self.assertTrue(current)
        self.assertEqual(parent["id"], second["id"])
        with tempfile.TemporaryDirectory(dir=self.directory) as attempt:
            data, render = worker.engine.run(third_job, stored, parent, Path(attempt), worker.provider, 60)
            for field in ("provenance", "verification", "timeline", "source_sha256", "binding", "artifact"):
                bad = copy.deepcopy(data)
                del bad[field]
                with self.subTest(field=field), self.assertRaisesRegex(CutError, "processing_failed"):
                    self.cuts.publish(third_job, bad, render)
                self.assertEqual(self.state()["review"], second)
            bad = {**data, "artifact": {**data["artifact"], "sha256": "0" * 64}}
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(third_job, bad, render)
            # Frame rate is bound to the unchanged parent and to the receipt: a
            # correction cannot relax the edge tolerance by reporting a finer grid.
            tighter = data["source_fps"] * 2
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(third_job, {**data, "source_fps": tighter}, render)
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(third_job, {**data, "keeps": [[0.0, 0.1]]}, render)
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(third_job, {**data, "restored_words": [0]}, render)
            shifted = copy.deepcopy(data["fitted"])
            shifted[0]["start"] += 0.01
            shifted[0]["end"] += 0.01
            same_receipt = verification_receipt(third_job, data["source_sha256"], data["source_fps"],
                                                data["timeline"], data["artifact"])
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(third_job, {**data, "fitted": shifted, "verification": same_receipt}, render)
            replacement = render.with_name("replacement.mp4")
            replacement.write_bytes(render.read_bytes() + b"substituted")
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(third_job, data, replacement)
            changed_artifact = {"sha256": file_digest(replacement), "bytes": replacement.stat().st_size}
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(third_job, {**data, "artifact": changed_artifact}, replacement)
            existing = set(self.cuts.videos._root.glob("*.blob"))

            def expire_during_publication(path):
                value = media_duration(path)
                self.now = third_job["expires"]
                return value

            with patch("hosted.cuts.media_duration", side_effect=expire_during_publication):
                self.assertFalse(self.cuts.publish(third_job, data, render))
            self.assertEqual(set(self.cuts.videos._root.glob("*.blob")), existing)
            self.assertEqual(self.state()["review"]["id"], second["id"])
            self.assertFalse(self.cuts.publish(third_job, data, render))
        self.assertTrue(Worker(self.cuts, None, worker.engine).run_once())
        self.assertEqual([t["text"] for t in self.state()["review"]["tokens"] if t["kind"] == "removed"],
                         ["Terima", "kasih."])
        third = self.state()["review"]
        self.cuts.request(self.owner, self.project.id, third["id"], "Panjangkan jeda")
        self.assertTrue(Worker(self.cuts, None, None).run_once())  # Missing engine is still terminal.
        self.assertEqual(self.state()["state"], "failed")
        self.assertEqual(self.state()["review"], third)
        self.cuts.request(self.owner, self.project.id, third["id"], "Panjangkan jeda")
        self.assertTrue(worker.run_once())
        fourth = self.state()["review"]
        self.assertNotEqual(fourth["id"], third["id"], self.state())
        self.assertGreater(fourth["duration"], third["duration"])
        self.assertEqual(self.parts.store.masters_consumed(self.owner.account), 0)
        self.assertEqual(video.read_bytes(), stored.read_bytes())

    @unittest.skipUnless(HAS_FFMPEG, "Unix FFmpeg runtime required")
    def test_worker_rejects_additional_audio_before_asr(self):
        source = fixture_video(self.directory)
        dual = self.directory / "dual.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), "-map", "0:v:0",
                        "-map", "0:a:0", "-map", "0:a:0", "-c", "copy", str(dual)], check=True, timeout=15)
        self.project = attach_fixture(self.parts, self.owner, self.project, dual)
        self.start()
        asr = unittest.mock.Mock(side_effect=RuntimeError("ASR should not run"))
        self.assertTrue(Worker(self.cuts, FixtureEditorial(), fixture_engine(self.directory, asr)).run_once())
        asr.assert_not_called()
        self.assertIn("single audio track", self.state()["error"])
        self.assertIsNone(self.state()["review"])

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_no_speech_and_failed_verification_do_not_publish(self):
        video = fixture_video(self.directory)
        self.project = attach_fixture(self.parts, self.owner, self.project, video)
        self.start()
        self.assertTrue(Worker(self.cuts, FixtureEditorial(), fixture_engine(self.directory, lambda path: [])).run_once())
        self.assertIn("usable speech", self.state()["error"])
        self.assertIsNone(self.state()["review"])

        def bad_verification(media):
            if media.name == "cut.mp4":
                return load(media.parent / "words.json")[:1]
            return WORDS

        self.start()
        self.assertTrue(Worker(self.cuts, FixtureEditorial(), fixture_engine(self.directory, bad_verification)).run_once())
        self.assertIn("could not be finished", self.state()["error"])
        self.assertIn("No new draft was published", self.state()["error"])
        self.assertIsNone(self.state()["review"])

    def test_splices_inside_words_only_flags_mid_word_edges(self):
        words = [{"start": 1.0, "end": 1.5}, {"start": 1.5, "end": 2.0}]
        # A join at the boundary of two phrases said back to back, and edges
        # within one frame of a boundary, are not inside a word.
        self.assertEqual(splices_inside_words([1.5, 1.51, 1.47], words, 30), [])
        self.assertEqual(splices_inside_words([1.25], words, 30), [1.25])

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg runtime required")
    def test_worker_reports_progress_and_publish_validates_splices(self):
        video = fixture_video(self.directory)
        self.project = attach_fixture(self.parts, self.owner, self.project, video)
        self.start()
        job = self.store.claim()
        stale = copy.deepcopy(job)
        self.assertTrue(self.store.progress(job, "timeline"))
        self.assertEqual(self.state()["progress"], "timeline")
        self.assertFalse(self.store.progress(stale, "rendering"))
        live, parent = self.store.work_input(job)
        self.assertTrue(live)
        self.assertIsNone(parent)
        stored = self.cuts.source_path(self.project.source)
        steps = []
        with tempfile.TemporaryDirectory(dir=self.directory) as attempt:
            data, render = fixture_engine(self.directory).run(
                job, stored, parent, Path(attempt), FixtureEditorial(), 60, progress=steps.append)
            self.assertEqual(steps, ["transcribing", "choosing", "timeline", "rendering", "verifying"])
            with self.assertRaisesRegex(CutError, "processing_failed"):
                self.cuts.publish(job, {**data, "splices_in_speech": [data["source_s"] + 1]}, render)
            self.assertTrue(self.cuts.publish(
                job, {**data, "splices_in_speech": [WORDS[0]["start"]]}, render))
        self.assertEqual(self.state()["review"]["splices_in_speech"], [WORDS[0]["start"]])
