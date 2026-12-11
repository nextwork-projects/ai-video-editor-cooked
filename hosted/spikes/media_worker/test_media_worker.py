#!/usr/bin/env python3
"""Contract tests for the isolated media candidate. Stdlib only.

    python3 -m unittest discover -s hosted/spikes/media_worker -p 'test_*.py' -v

Docker, FFmpeg, Node, models and customer media are not required: these test the
validation and privacy boundaries the container relies on.
"""
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import prepare_context  # noqa: E402
import worker  # noqa: E402

FIXTURE = "fixture-0123456789ab"
SHA = "a" * 64
CONFIG = {"fixture_id": FIXTURE, "expected_sha256": SHA, "expected_bytes": 10}


def token(text, start, end, kind="word", **extra):
    return {"text": text, "start": start, "end": end, "type": kind, **extra}


def failure_code(call, *args, **kwargs):
    """The public code raised, or None. Keeps assertions independent of unittest internals."""
    try:
        call(*args, **kwargs)
    except common.Failure as exc:
        return exc.code
    return None


class ConfigTests(unittest.TestCase):
    def test_valid_config_passes_unchanged(self):
        self.assertEqual(common.validate_config(dict(CONFIG)), CONFIG)

    def test_every_bad_shape_fails_closed(self):
        cases = [
            None, [], "config",
            {**CONFIG, "extra": 1},
            {key: value for key, value in CONFIG.items() if key != "fixture_id"},
            {**CONFIG, "fixture_id": "fixture-XYZ"},
            {**CONFIG, "fixture_id": "../fixture-0123456789ab"},
            {**CONFIG, "expected_sha256": "A" * 64},
            {**CONFIG, "expected_sha256": "a" * 63},
            {**CONFIG, "expected_bytes": 0},
            {**CONFIG, "expected_bytes": -1},
            {**CONFIG, "expected_bytes": common.MAX_BYTES + 1},
            {**CONFIG, "expected_bytes": True},
            {**CONFIG, "expected_bytes": "10"},
        ]
        for data in cases:
            with self.subTest(data=data):
                self.assertEqual(failure_code(common.validate_config, data), "E_CONFIG")

    def test_boundary_bytes_are_inclusive(self):
        config = {**CONFIG, "expected_bytes": common.MAX_BYTES}
        self.assertEqual(common.validate_config(config)["expected_bytes"], 2_000_000_000)


class TokenTests(unittest.TestCase):
    def test_valid_tokens_report_counts_without_rewriting(self):
        tokens = [token("Halo", 0.0, 0.4),
                  token(" ", 0.4, 0.5, "spacing"),
                  token("dunia", 0.5, 0.9, unheard_s=0.1)]
        before = json.loads(json.dumps(tokens))
        counts = common.validate_tokens(tokens, 1.0)
        self.assertEqual(counts, {"token_count": 3, "word_count": 2,
                                  "spacing_count": 1, "event_count": 0})
        self.assertEqual(tokens, before)

    def test_float_subclass_from_the_engine_is_accepted(self):
        class NumpyLikeFloat(float):
            pass

        tokens = [token("Halo", NumpyLikeFloat(0.0), NumpyLikeFloat(0.4))]
        self.assertEqual(common.validate_tokens(tokens, 1.0)["word_count"], 1)
        for bad in (True, False):
            with self.subTest(bad=bad):
                self.assertEqual(failure_code(common.validate_tokens, [token("a", bad, 0.1)], 1.0),
                                 "E_TOKENS")

    def test_empty_token_list_is_valid(self):
        self.assertEqual(common.validate_tokens([], 1.0)["token_count"], 0)

    def test_malformed_tokens_fail_closed(self):
        bad = [
            None, {}, "tokens",
            [{"text": "a", "start": 0.0, "end": 0.1}],
            [token("a", 0.0, 0.1, extra=1)],
            [token("", 0.0, 0.1)],
            [token("  ", 0.0, 0.1)],
            [token("a", 0.5, 0.2)],
            [token("a", 0.0, 1.5)],
            [token("a", 0.0, 0.1), token("b", -0.1, 0.2)],
            [token("a", float("nan"), 0.1)],
            [token("a", 0.0, 0.1, "unknown")],
            [token("not spacing", 0.0, 0.1, "spacing")],
            [token("a\x00", 0.0, 0.1)],
            [token("a", 0.0, 0.1, unheard_s=-0.1)],
            [token("a", 0.0, 0.1, unheard_s=0.2)],
        ]
        for tokens in bad:
            with self.subTest(tokens=tokens):
                self.assertEqual(failure_code(common.validate_tokens, tokens, 1.0), "E_TOKENS")
        for duration in (0, -1, None, "1", float("inf")):
            with self.subTest(duration=duration):
                self.assertEqual(failure_code(common.validate_tokens, [], duration), "E_TOKENS")


class PrivacyTests(unittest.TestCase):
    def test_public_report_never_carries_arbitrary_text(self):
        report = {
            "status": "error", "code": "E_TOKENS", "mode": "asr",
            "token_count": 3, "word_count": "3", "sandbox_verified": True,
            "versions": {"remotion": "4.0.530", "python": "3.12.16", "node": "v22.0.0",
                         "evil": "../../etc/passwd", "ctranslate2": "4.8.2 (built)"},
            "text": "a spoken sentence", "path": "/home/creator/a.mp4",
            "error": "traceback with words", "stdout": "speech",
            "source_sha256": SHA, "fixture_id": FIXTURE,
        }
        out = worker.public_report(report)
        self.assertEqual(out["status"], "error")
        self.assertEqual(out["code"], "E_TOKENS")
        self.assertEqual(out["token_count"], 3)
        self.assertNotIn("word_count", out)
        self.assertEqual(out["versions"], {"remotion": "4.0.530", "python": "3.12.16",
                                           "node": "v22.0.0"})
        serialized = json.dumps(out)
        for secret in ("spoken", "someone", "traceback", "speech", SHA, FIXTURE):
            self.assertNotIn(secret, serialized)

    def test_public_report_downgrades_unknown_status_and_counts(self):
        for report in ({}, {"status": "ok", "code": "E_INTERNAL"}, {"status": "ok", "mode": "dance"},
                       {"status": "ok", "token_count": -1}, {"status": "ok", "token_count": True},
                       {"status": "ok", "sandbox_verified": 1}):
            with self.subTest(report=report):
                out = worker.public_report(report)
                self.assertNotIn("text", out)
                self.assertNotIn("error", out)
                self.assertNotEqual(out.get("mode"), "dance")
                self.assertNotEqual(out.get("token_count"), -1)
                self.assertNotEqual(out.get("sandbox_verified"), 1)

    def test_private_artifacts_are_exclusive_and_owner_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "words.raw.json"
            common.private_json(target, {"ok": True})
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"ok": True})
            with self.assertRaises(FileExistsError):
                common.private_open(target)
            link = Path(tmp) / "link.json"
            link.symlink_to(target)
            with self.assertRaises(OSError):
                common.private_open(link)

    def test_private_directory_requires_owner_and_0700(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "output"
            folder.mkdir(mode=0o700)
            common.private_directory(folder, empty=True)
            (folder / "x").write_text("x", encoding="utf-8")
            with self.assertRaises(common.Failure):
                common.private_directory(folder, empty=True)
            (folder / "x").unlink()
            folder.chmod(0o755)
            with self.assertRaises(common.Failure):
                common.private_directory(folder)


class IntegrityTests(unittest.TestCase):
    def test_verify_input_checks_real_bytes_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.mp4"
            raw.write_bytes(b"0123456789")
            config = {**CONFIG, "expected_sha256": common.digest(raw)}
            common.verify_input(raw, config)
            for bad in ({**config, "expected_bytes": 9}, {**config, "expected_bytes": 11},
                        {**config, "expected_sha256": "b" * 64},
                        {**config, "expected_bytes": common.MAX_BYTES + 1}):
                with self.subTest(bad=bad):
                    self.assertEqual(failure_code(common.verify_input, raw, bad), "E_SOURCE")

    def test_verify_input_rejects_symlinks_and_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "raw.mp4"
            real.write_bytes(b"0123456789")
            link = Path(tmp) / "link.mp4"
            link.symlink_to(real)
            for path in (link, Path(tmp)):
                with self.subTest(path=path):
                    self.assertEqual(failure_code(common.verify_input, path, CONFIG), "E_SOURCE")

    def test_verify_models_requires_exactly_the_four_pinned_files(self):
        hashes = {"config.json": "1" * 64, "model.bin": "2" * 64,
                  "tokenizer.json": "3" * 64, "vocabulary.txt": "4" * 64}
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "model"
            model.mkdir()
            for name in hashes:
                (model / name).write_text(name, encoding="utf-8")
            written = {name: common.digest(model / name) for name in hashes}
            common.verify_models(model, written)
            (model / "extra.bin").write_text("x", encoding="utf-8")
            with self.assertRaises(common.Failure):
                common.verify_models(model, written)
            (model / "extra.bin").unlink()
            (model / "model.bin").write_text("changed", encoding="utf-8")
            with self.assertRaises(common.Failure):
                common.verify_models(model, written)
            (model / "model.bin").unlink()
            with self.assertRaises(common.Failure):
                common.verify_models(model, written)

    def test_strict_json_rejects_duplicate_keys_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            path.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaises(common.Failure):
                common.strict_json(path, "E_CONFIG")
            path.write_text('{"a": NaN}', encoding="utf-8")
            with self.assertRaises(common.Failure):
                common.strict_json(path, "E_CONFIG")
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(common.Failure):
                common.strict_json(path, "E_CONFIG")

    def test_private_child_failures_are_public_codes_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "worker.log"
            with log.open("wb") as handle:
                env = {"PATH": "/usr/bin:/bin"}
                self.assertEqual(failure_code(common.run_private, [sys.executable, "-c", "raise SystemExit(3)"],
                                              handle, env, timeout=30), "E_CHILD")
                self.assertEqual(failure_code(common.run_private,
                                              [sys.executable, "-c", "import time; time.sleep(30)"],
                                              handle, env, timeout=0.5), "E_TIMEOUT")
                self.assertEqual(failure_code(common.run_private, ["/nonexistent/binary"], handle, env),
                                 "E_CHILD")
            self.assertEqual(log.read_text(encoding="utf-8").strip(), "")


class SandboxTests(unittest.TestCase):
    UP = 0x1000 | 0x1

    def test_loopback_only_is_isolated(self):
        self.assertTrue(common.network_is_isolated(["lo"], {"lo": self.UP}, ["", ""]))

    def test_lazykernel_tunnels_are_accepted_only_while_down(self):
        names = ["lo", "tunl0", "gre0", "sit0"]
        down = {"lo": self.UP, "tunl0": 0x80, "gre0": 0x80, "sit0": 0x80}
        self.assertTrue(common.network_is_isolated(names, down, ["", ""]))
        up = {**down, "tunl0": 0x80 | 0x1}
        self.assertFalse(common.network_is_isolated(names, up, ["", ""]))

    def test_any_route_or_missing_loopback_is_not_isolated(self):
        route = ["Iface\tDestination\tGateway\tFlags", "eth0\t00000000\t0100000A\t0003"]
        self.assertFalse(common.network_is_isolated(["lo"], {"lo": self.UP}, route))
        self.assertFalse(common.network_is_isolated(["eth0"], {"eth0": 0x80}, [""]))
        self.assertFalse(common.network_is_isolated(["lo"], {}, [""]))
        self.assertFalse(common.network_is_isolated([], {}, [""]))

    def test_clean_environment_keeps_no_inherited_values(self):
        env = common.clean_environment()
        self.assertNotIn("ELEVENLABS_API_KEY", env)
        self.assertNotIn("GEMINI_API_KEY", env)
        self.assertNotIn("ANTHROPIC_API_KEY", env)
        self.assertEqual(env["HF_HUB_OFFLINE"], "1")
        self.assertEqual(env["AI_EDITOR_WHISPER_MODEL"], str(common.MODEL))
        self.assertNotIn(str(Path.home()), json.dumps(env))


class TreeTests(unittest.TestCase):
    def test_verify_tree_requires_an_exact_file_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("x", encoding="utf-8")
            hashes = {"a.py": common.digest(root / "a.py")}
            common.verify_tree(hashes, root)
            (root / "extra.py").write_text("y", encoding="utf-8")
            self.assertEqual(failure_code(common.verify_tree, hashes, root), "E_PROVENANCE")
            (root / "extra.py").unlink()
            (root / "a.py").write_text("changed", encoding="utf-8")
            self.assertEqual(failure_code(common.verify_tree, hashes, root), "E_PROVENANCE")

    def test_verify_tree_ignores_only_named_dependency_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("x", encoding="utf-8")
            (root / "node_modules" / "pkg").mkdir(parents=True)
            (root / "node_modules" / "pkg" / "index.js").write_text("x", encoding="utf-8")
            hashes = {"a.py": common.digest(root / "a.py")}
            common.verify_tree(hashes, root, ignore=("node_modules",))
            (root / "other").mkdir()
            (root / "other" / "stray.py").write_text("x", encoding="utf-8")
            self.assertEqual(failure_code(common.verify_tree, hashes, root, ("node_modules",)),
                             "E_PROVENANCE")


class BuildContextTests(unittest.TestCase):
    def test_context_inside_repository_is_refused(self):
        with self.assertRaises(ValueError):
            prepare_context.create(prepare_context.ROOT / "context.tar")

    def test_spike_sources_exist_and_are_plain_files(self):
        for name in prepare_context.SPIKE_SOURCES:
            path = prepare_context.ROOT / prepare_context.SPIKE / name
            with self.subTest(name=name):
                self.assertTrue(path.is_file(), name)
                self.assertFalse(path.is_symlink(), name)


if __name__ == "__main__":
    unittest.main()
