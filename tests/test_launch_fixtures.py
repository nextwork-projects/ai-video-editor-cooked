"""Safety and actual media evidence for the standalone LAUNCH-00 generator."""

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
from unittest.mock import patch

import launch_fixtures as fixtures


class OutputSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="launch-fixture-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_occupied_destination_refuses_before_tools_and_preserves_contents(self):
        for contents in (None, b"keep the original bytes"):
            with self.subTest(contents=contents):
                output = self.root / ("empty" if contents is None else "occupied")
                output.mkdir()
                if contents:
                    (output / "sentinel").write_bytes(contents)
                with patch.object(fixtures, "tools") as tools, contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(fixtures.main(["generate", str(output)]), 1)
                    tools.assert_not_called()
                self.assertEqual(list(output.iterdir()), [] if contents is None else [output / "sentinel"])
                if contents:
                    self.assertEqual((output / "sentinel").read_bytes(), contents)

    def test_dangling_destination_symlink_is_not_replaced(self):
        output = self.root / "symlink"
        output.symlink_to(self.root / "missing", target_is_directory=True)
        with self.assertRaisesRegex(fixtures.FixtureError, "already exists"):
            fixtures.generate(output)
        self.assertTrue(output.is_symlink())

    def test_git_worktree_and_symlinked_git_parent_refused(self):
        repo = self.root / "repo"
        repo.mkdir()
        (repo / ".git").write_text("gitdir: /not-used\n", encoding="utf-8")
        alias = self.root / "alias"
        alias.symlink_to(repo, target_is_directory=True)
        for parent in (repo, alias):
            with self.subTest(parent=parent), self.assertRaisesRegex(fixtures.FixtureError, "outside git"):
                fixtures.generate(parent / "media")
        self.assertFalse((repo / "media").exists())

    def test_missing_tools_fail_without_network_or_destination(self):
        for missing in ("ffmpeg", "ffprobe"):
            output = self.root / missing
            which = lambda name: None if name == missing else f"/local/{name}"
            with patch.object(fixtures.shutil, "which", side_effect=which), \
                    patch.object(fixtures, "run") as run:
                run.return_value.stdout = b"test local tool\n"
                with self.assertRaisesRegex(fixtures.FixtureError, f"missing: {missing}"):
                    fixtures.generate(output)
            self.assertFalse(output.exists())

    def test_voice_parser_preserves_multiword_voice_names(self):
        result = fixtures.subprocess.CompletedProcess([], 0, stdout=(
            b"Samantha (English (US)) en_US # Hello\n"
            b"Damayanti (Indonesian (Indonesia)) id_ID # Halo\n"
        ))
        with patch.object(fixtures, "run", return_value=result):
            self.assertEqual(fixtures.listed_voices("/local/say"), {
                "en": ["Samantha (English (US))"], "id": ["Damayanti (Indonesian (Indonesia))"],
            })


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Local FFmpeg/ffprobe required")
class MediaEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="launch-fixture-media-")
        cls.root = Path(cls.temp.name)
        cls.pack = cls.root / "pack"
        cls.manifest = fixtures.generate(cls.pack)
        cls.speech_pack = cls.root / "speech-pack"
        cls.synthesis_calls = []
        original_run, original_which = fixtures.run, shutil.which
        ffmpeg = original_which("ffmpeg")

        def synthesize_locally(command, **kwargs):
            if command[0] != "/local/say":
                return original_run(command, **kwargs)
            cls.synthesis_calls.append(command)
            # Deterministic test substitute only; never invoke a system voice or API.
            return original_run([ffmpeg, "-nostdin", "-v", "error", "-n", "-f", "lavfi", "-i",
                                 "sine=frequency=330:sample_rate=16000:duration=3.5", "-c:a", "pcm_s16be",
                                 "-map_metadata", "-1", command[-1]], cwd=kwargs["cwd"])

        with patch.object(fixtures.platform, "system", return_value="Darwin"), \
                patch.object(fixtures.shutil, "which", side_effect=lambda name: "/local/say" if name == "say" else original_which(name)), \
                patch.object(fixtures, "listed_voices", return_value={"en": ["test English"], "id": ["test Indonesian"]}), \
                patch.object(fixtures, "run", side_effect=synthesize_locally):
            cls.speech_manifest = fixtures.generate(cls.speech_pack, speech=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def copy_manifest(self, name, speech=False):
        output = self.root / name
        shutil.copytree(self.speech_pack if speech else self.pack, output)
        manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
        return output, manifest

    def test_pack_digests_probe_decode_audio_and_original_scripts(self):
        result = fixtures.verify(self.pack)
        self.assertEqual(result["verified_files"], 7)
        by_role = {item["role"]: item for item in self.manifest["files"]}
        self.assertNotIn("audio_samples", by_role["video_without_audio"]["evidence"])
        self.assertEqual(by_role["silent_audio"]["evidence"]["audio_peak_s16"], 0)
        self.assertGreater(by_role["tone_audio"]["evidence"]["audio_peak_s16"], 0)
        for role in ("invalid_bytes", "truncated_transfer"):
            self.assertEqual(by_role[role]["evidence"], {"probe_ok": False, "decode_ok": False})
        truncated = by_role["truncated_transfer"]
        self.assertEqual(truncated["bytes"], 64)
        self.assertLess(truncated["actual_bytes"], truncated["declared_bytes"])
        self.assertFalse(truncated["transport_evidence"])
        self.assertEqual(self.manifest["speech"], {language: {"status": "not_requested"} for language in ("en", "id")})
        for language, script in fixtures.SCRIPTS.items():
            self.assertEqual((self.pack / f"script-{language}.txt").read_text(encoding="utf-8"), script)
        if os.name == "posix":
            self.assertEqual(self.pack.stat().st_mode & 0o777, 0o700)
            for path in self.pack.iterdir():
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_manifest_rights_provenance_and_existing_size_test_scope(self):
        self.assertIn("local diagnostic", self.manifest["rights"]["purpose"])
        self.assertTrue(self.manifest["runtime"]["python"])
        self.assertIn("version", self.manifest["tools"]["ffmpeg"])
        self.assertTrue(self.manifest["commands"])
        self.assertIn("not a valid 2 GB", self.manifest["boundary_tests"]["scope"])
        source = (Path(__file__).resolve().parents[1] / "hosted/test_uploads.py").read_text(encoding="utf-8")
        for key in ("exact_bytes", "interruption"):
            self.assertIn("def " + self.manifest["boundary_tests"][key].rsplit(".", 1)[-1] + "(", source)

    def test_digest_tamper_is_rejected(self):
        copy = self.root / "digest-tamper"
        shutil.copytree(self.pack, copy)
        with (copy / "tone-audio.mp4").open("ab") as target:
            target.write(b"tampered")
        with self.assertRaisesRegex(fixtures.FixtureError, "SHA-256 mismatch"):
            fixtures.verify(copy)

    def test_recorded_media_evidence_tamper_is_rejected(self):
        copy = self.root / "evidence-tamper"
        shutil.copytree(self.pack, copy)
        manifest = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
        item = next(item for item in manifest["files"] if item["role"] == "silent_audio")
        item["evidence"]["audio_peak_s16"] = 100
        (copy / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(fixtures.FixtureError, "evidence changed"):
            fixtures.verify(copy)

    def test_claimed_speech_without_files_and_unrecorded_files_are_rejected(self):
        copy = self.root / "coverage-tamper"
        shutil.copytree(self.pack, copy)
        manifest_path = copy / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["speech"]["en"]["status"] = "generated"
        manifest["speech"]["en"]["language_verified_by_asr"] = False
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(fixtures.FixtureError, "pack is incomplete"):
            fixtures.verify(copy)
        manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        (copy / "unrecorded").write_bytes(b"not in evidence")
        with self.assertRaisesRegex(fixtures.FixtureError, "Unrecorded files"):
            fixtures.verify(copy)

    def test_manifest_unsafe_paths_and_symlinked_media_are_rejected(self):
        copy = self.root / "path-tamper"
        shutil.copytree(self.pack, copy)
        manifest_path = copy / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = "../outside.txt"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(fixtures.FixtureError, "Unsafe or repeated"):
            fixtures.verify(copy)
        manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        media = copy / "no-audio.mp4"
        media.unlink()
        media.symlink_to(self.pack / "no-audio.mp4")
        with self.assertRaisesRegex(fixtures.FixtureError, "symlink"):
            fixtures.verify(copy)

    def test_missing_speech_tools_keep_required_pack_and_mark_unavailable(self):
        output = self.root / "no-speech-tool"
        with patch.object(fixtures.platform, "system", return_value="Linux"):
            manifest = fixtures.generate(output, speech=True)
        self.assertEqual({item["status"] for item in manifest["speech"].values()}, {"unavailable"})
        self.assertEqual({item["path"]: item["sha256"] for item in manifest["files"]},
                         {item["path"]: item["sha256"] for item in self.manifest["files"]})
        self.assertEqual(fixtures.verify(output)["verified_files"], 7)

    def test_speech_failure_is_explicit_and_not_replaced_with_transcripts(self):
        output = self.root / "speech-failure"
        original = fixtures.run

        def fail_say(command, **kwargs):
            if command[0] == "/local/say":
                if "-o" in command:
                    (output / command[-1]).write_bytes(b"partial audio")
                raise fixtures.FixtureError("speech synthesis failed")
            return original(command, **kwargs)

        which = fixtures.shutil.which
        with patch.object(fixtures.platform, "system", return_value="Darwin"), \
                patch.object(fixtures.shutil, "which", side_effect=lambda name: "/local/say" if name == "say" else which(name)), \
                patch.object(fixtures, "listed_voices", return_value={"en": ["test English"], "id": ["test Indonesian"]}), \
                patch.object(fixtures, "run", side_effect=fail_say):
            manifest = fixtures.generate(output, speech=True)
        self.assertEqual({item["status"] for item in manifest["speech"].values()}, {"failed"})
        self.assertFalse(list(output.glob("speech-*")))
        self.assertEqual(fixtures.verify(output)["verified_files"], 7)
        self.assertFalse(list(output.glob("*transcript*")))

    def test_unsafe_later_source_is_rejected_without_external_or_media_reads(self):
        output, manifest = self.copy_manifest("unsafe-source")
        external = self.root / "external.mp4"
        external.write_bytes((self.pack / "tone-audio.mp4").read_bytes())
        truncated = next(item for item in manifest["files"] if item["role"] == "truncated_transfer")
        truncated["source"] = "../external.mp4"
        manifest["files"].remove(truncated)
        manifest["files"].insert(0, truncated)
        source = next(item for item in manifest["files"] if item["role"] == "tone_audio")
        manifest["files"].append({**source, "path": "../external.mp4"})
        (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        original_open = Path.open

        def guard_external(path, *args, **kwargs):
            if path.resolve() == external.resolve():
                self.fail("Verifier tried to open an unvalidated external source")
            return original_open(path, *args, **kwargs)

        with patch.object(Path, "open", guard_external), patch.object(fixtures, "digest") as digest, \
                patch.object(fixtures, "media_evidence") as media:
            with self.assertRaisesRegex(fixtures.FixtureError, "Unsafe or repeated"):
                fixtures.verify(output)
            digest.assert_not_called()
            media.assert_not_called()

    def test_symlinked_manifest_is_rejected_before_external_json_is_opened(self):
        output, _ = self.copy_manifest("symlinked-manifest")
        external = self.root / "external-manifest.json"
        (output / "manifest.json").rename(external)
        (output / "manifest.json").symlink_to(external)
        with patch.object(Path, "open", side_effect=AssertionError("Manifest must not be opened")) as opened:
            with self.assertRaisesRegex(fixtures.FixtureError, "regular file.*no symlink"):
                fixtures.verify(output)
            opened.assert_not_called()

    def test_all_file_properties_and_literal_source_are_checked_before_content_reads(self):
        for case in ("late-role", "late-symlink", "late-directory", "missing-entry", "extra-file", "wrong-source"):
            with self.subTest(case=case):
                output, manifest = self.copy_manifest("preflight-" + case)
                truncated = next(item for item in manifest["files"] if item["role"] == "truncated_transfer")
                manifest["files"].remove(truncated)
                manifest["files"].insert(0, truncated)
                source = next(item for item in manifest["files"] if item["role"] == "tone_audio")
                manifest["files"].remove(source)
                manifest["files"].append(source)
                if case == "late-role":
                    source["role"] = "invalid_bytes"
                elif case in ("late-symlink", "late-directory"):
                    path = output / "tone-audio.mp4"
                    path.unlink()
                    if case == "late-symlink":
                        path.symlink_to(self.pack / "tone-audio.mp4")
                    else:
                        path.mkdir(mode=0o700)
                elif case == "missing-entry":
                    manifest["files"].pop()
                elif case == "extra-file":
                    (output / "extra").write_bytes(b"not recorded")
                else:
                    truncated["source"] = "no-audio.mp4"
                (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                with patch.object(fixtures, "digest") as digest, patch.object(fixtures, "media_evidence") as media:
                    with self.assertRaises(fixtures.FixtureError):
                        fixtures.verify(output)
                    digest.assert_not_called()
                    media.assert_not_called()

    def test_every_media_input_has_direct_format_and_protocol_restrictions(self):
        programs = fixtures.tools()
        with patch.object(fixtures, "run", wraps=fixtures.run) as run:
            fixtures.media_evidence(self.pack / "tone-audio.mp4", programs)
        self.assertEqual(run.call_count, 3)  # Probe, full decode and PCM decode.
        for call in run.call_args_list:
            command = call.args[0]
            self.assertEqual(command[command.index("-format_whitelist") + 1], "mov,aiff")
            self.assertEqual(command[command.index("-protocol_whitelist") + 1], "file")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX FIFO observes secondary-input access")
    def test_indirect_manifests_are_refused_before_secondary_media_access(self):
        directory = self.root / "indirect-media"
        directory.mkdir(mode=0o700)
        # Opening this secondary input would block: no writer exists.
        os.mkfifo(directory / "secondary.mp4", mode=0o600)
        programs = fixtures.tools()
        manifests = {
            "concat": "ffconcat version 1.0\nfile 'secondary.mp4'\n",
            "hls": "#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2,\nsecondary.mp4\n#EXT-X-ENDLIST\n",
        }
        original_run = fixtures.run
        for kind, content in manifests.items():
            with self.subTest(kind=kind):
                path = directory / (kind + (".m3u8" if kind == "hls" else ".mp4"))
                path.write_text(content, encoding="utf-8")
                results = []

                def observe(command, **kwargs):
                    result = original_run(command, **kwargs)
                    results.append(result)
                    return result

                with patch.object(fixtures, "TIMEOUT", 2), patch.object(fixtures, "run", side_effect=observe):
                    evidence = fixtures.media_evidence(path, programs)
                self.assertEqual(evidence, {"probe_ok": False, "decode_ok": False})
                self.assertEqual(len(results), 2)
                for result in results:
                    self.assertIn(b"whitelist", result.stderr.lower())
                with self.assertRaisesRegex(fixtures.FixtureError, "must probe and fully decode"):
                    fixtures.check_media("tone_audio", evidence)

    def test_malformed_manifest_structures_return_nonzero_without_tracebacks(self):
        cases = [
            ("root-list", [], "Manifest must be a JSON object"),
            ("root-null", None, "Manifest must be a JSON object"),
            ("speech-null", {**self.manifest, "speech": None}, "Manifest speech must be an object"),
            ("speech-list", {**self.manifest, "speech": []}, "Manifest speech must be an object"),
            ("entry-null", {**self.manifest, "speech": {"en": None, "id": {"status": "not_requested"}}}, "speech.en must be an object"),
            ("entry-list", {**self.manifest, "speech": {"en": [], "id": {"status": "not_requested"}}}, "speech.en must be an object"),
            ("files-null", {**self.manifest, "files": None}, "Manifest files must be a list"),
            ("files-object", {**self.manifest, "files": {}}, "Manifest files must be a list"),
            ("file-null", {**self.manifest, "files": [None]}, "files[0] must be an object"),
            ("file-list", {**self.manifest, "files": [[]]}, "files[0] must be an object"),
            ("file-empty", {**self.manifest, "files": [{}]}, "Unsafe or repeated fixture path"),
        ]
        for name, manifest, diagnostic in cases:
            with self.subTest(name=name):
                output, _ = self.copy_manifest("malformed-" + name)
                (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                error = io.StringIO()
                with contextlib.redirect_stderr(error):
                    self.assertEqual(fixtures.main(["verify", str(output)]), 1)
                self.assertIn(diagnostic, error.getvalue())
                self.assertNotIn("Traceback", error.getvalue())

    def test_swapped_script_content_and_language_metadata_are_rejected(self):
        output, manifest = self.copy_manifest("swapped-scripts")
        for item in manifest["files"]:
            if item["role"] == "synthesis_script":
                item["language"] = "id" if item["language"] == "en" else "en"
                path = output / item["path"]
                path.write_text(fixtures.SCRIPTS[item["language"]], encoding="utf-8")
                item.update(bytes=path.stat().st_size, sha256=fixtures.digest(path))
        (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(fixtures.FixtureError, "language must be en"):
            fixtures.verify(output)

    def test_semantic_false_flags_and_speech_language_bindings_are_enforced(self):
        flags = (("synthesis_script", "transcript"), ("tone_audio", "speech"),
                 ("truncated_transfer", "transport_evidence"), ("synthetic_speech", "transcript_verified"),
                 ("status", "language_verified_by_asr"))
        for role, flag in flags:
            for value in (True, 0, None):
                with self.subTest(flag=flag, value=value):
                    output, manifest = self.copy_manifest(f"flag-{flag}-{value}", speech=True)
                    entry = (manifest["speech"]["en"] if role == "status" else
                             next(item for item in manifest["files"] if item["role"] == role))
                    entry[flag] = value
                    (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                    with self.assertRaisesRegex(fixtures.FixtureError, flag + " must be false"):
                        fixtures.verify(output)
        for role in ("speech_source", "synthetic_speech"):
            with self.subTest(role=role):
                output, manifest = self.copy_manifest("language-" + role, speech=True)
                entry = next(item for item in manifest["files"] if item["role"] == role and item["language"] == "en")
                entry["language"] = "id"
                (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaisesRegex(fixtures.FixtureError, "language must be en"):
                    fixtures.verify(output)

    @unittest.skipUnless(os.name == "posix", "POSIX modes only; Windows ACL isolation is not assessed")
    def test_lost_privacy_modes_are_rejected_without_changing_permissions(self):
        for name, mode in ((".", 0o755), ("manifest.json", 0o644), ("tone-audio.mp4", 0o644), ("script-en.txt", 0o700)):
            with self.subTest(name=name):
                output, _ = self.copy_manifest("privacy-" + name.replace(".", "_"))
                path = output if name == "." else output / name
                path.chmod(mode)
                with self.assertRaisesRegex(fixtures.FixtureError, "private .* envelope"):
                    fixtures.verify(output)
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), mode)

    def test_required_encoder_failure_retains_private_evidence_and_requires_fresh_destination(self):
        output = self.root / "required-encoder-failure"
        original_run = fixtures.run

        def fail_encoder(command, **kwargs):
            if command[-1] == "no-audio.mp4":
                (output / "no-audio.mp4").write_bytes(b"partial diagnostic encoding")
                raise fixtures.FixtureError("injected required encoder failure")
            return original_run(command, **kwargs)

        error = io.StringIO()
        with patch.object(fixtures, "run", side_effect=fail_encoder), contextlib.redirect_stderr(error):
            self.assertEqual(fixtures.main(["generate", str(output)]), 1)
        self.assertIn("failure.json", error.getvalue())
        self.assertIn("choose a fresh destination", error.getvalue())
        failure = json.loads((output / "failure.json").read_text(encoding="utf-8"))
        self.assertEqual(failure["status"], "incomplete")
        self.assertIn("injected required encoder failure", failure["error"])
        self.assertIn("choose a fresh destination", failure["recovery"])
        self.assertFalse((output / "manifest.json").exists())
        self.assertEqual((output / "no-audio.mp4").read_bytes(), b"partial diagnostic encoding")
        snapshot = {path.name: path.read_bytes() for path in output.iterdir()}
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(fixtures.main(["generate", str(output)]), 1)
        self.assertEqual({path.name: path.read_bytes() for path in output.iterdir()}, snapshot)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o700)
            for path in output.iterdir():
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_successful_local_speech_substitute_keeps_full_audio_duration_for_both_languages(self):
        self.assertEqual(len(self.synthesis_calls), 2)
        by_name = {item["path"]: item for item in self.speech_manifest["files"]}
        mux_tolerance_seconds = 0.15  # AAC frame padding and mux rounding at the fixture sample rate.
        for language in fixtures.SCRIPTS:
            with self.subTest(language=language):
                self.assertEqual(self.speech_manifest["speech"][language]["status"], "generated")
                source = by_name[f"speech-{language}.aiff"]["evidence"]["audio_samples"] / 8000
                output = by_name[f"speech-{language}.mp4"]["evidence"]["audio_samples"] / 8000
                self.assertAlmostEqual(source, 3.5, delta=1 / 8000)
                self.assertAlmostEqual(output, source, delta=mux_tolerance_seconds)
        self.assertEqual(fixtures.verify(self.speech_pack)["verified_files"], 11)


if __name__ == "__main__":
    unittest.main()
