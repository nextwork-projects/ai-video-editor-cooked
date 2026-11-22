"""Configuration is explicit and fails closed. These tests pin the boundaries, not convenience."""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_config")

import json
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .config import Config, ConfigError, load_waitlist

SECRET = "k" * 48


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="kembar-config-"))
        self.state = self.root / "state"
        self.waitlist = self.root / "waitlist.json"
        self.waitlist.write_text(json.dumps(["creator@example.invalid"]), encoding="utf-8")
        os.chmod(self.waitlist, 0o600)

    def tearDown(self):
        shutil.rmtree(self.root)

    def env(self, **overrides):
        base = {
            "KEMBAR_ENV": "development",
            "KEMBAR_STATE_DIR": str(self.state),
            "KEMBAR_CONFIRMATION_SECRET": SECRET,
            "KEMBAR_LINK_TTL_MINUTES": "15",
            "KEMBAR_WAITLIST_FILE": str(self.waitlist),
        }
        base.update(overrides)
        return {key: value for key, value in base.items() if value is not None}

    def test_development_config_and_state_directory(self):
        config = Config.from_env(self.env())
        self.assertEqual(config.environment, "development")
        self.assertIsNone(config.origin)
        self.assertEqual(stat.S_IMODE(self.state.stat().st_mode), 0o700)
        self.assertEqual(config.link_ttl.total_seconds(), 900)
        self.assertTrue(config.public_view()["origin_configured"] is False)

    def test_missing_variable_is_named(self):
        with self.assertRaises(ConfigError) as caught:
            Config.from_env({key: value for key, value in self.env().items()
                             if key != "KEMBAR_CONFIRMATION_SECRET"})
        self.assertIn("KEMBAR_CONFIRMATION_SECRET", caught.exception.names)

    def test_environment_must_be_known(self):
        with self.assertRaises(ConfigError) as caught:
            Config.from_env(self.env(KEMBAR_ENV="prod"))
        self.assertIn("KEMBAR_ENV", caught.exception.names)

    def test_short_secret_is_refused(self):
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_CONFIRMATION_SECRET="short"))

    def test_link_ttl_has_no_default_and_is_bounded(self):
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_LINK_TTL_MINUTES=None))
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_LINK_TTL_MINUTES="0"))
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_LINK_TTL_MINUTES="1441"))
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_LINK_TTL_MINUTES="later"))

    def test_origin_shape(self):
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_ORIGIN="http://127.0.0.1:8787/path"))
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_ORIGIN="not-a-url"))
        config = Config.from_env(self.env(KEMBAR_ORIGIN="http://127.0.0.1:8787/"))
        self.assertEqual(config.origin, "http://127.0.0.1:8787")
        self.assertFalse(config.secure_cookies)

    def test_staging_requires_https_and_origin(self):
        with self.assertRaises(ConfigError) as caught:
            Config.from_env(self.env(KEMBAR_ENV="staging"))
        self.assertIn("KEMBAR_ORIGIN", caught.exception.names)
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_ENV="staging", KEMBAR_ORIGIN="http://kembar.example"))
        config = Config.from_env(self.env(KEMBAR_ENV="staging",
                                          KEMBAR_ORIGIN="https://kembar.example",
                                          KEMBAR_READINESS_TOKEN="r" * 40))
        self.assertTrue(config.secure_cookies)

    def test_production_is_blocked_on_real_adapters(self):
        env = self.env(KEMBAR_ENV="production", KEMBAR_ORIGIN="https://kembar.example",
                       KEMBAR_READINESS_TOKEN="r" * 40)
        with self.assertRaises(ConfigError) as caught:
            Config.from_env(env)
        self.assertIn("LAUNCH-03", caught.exception.message)
        self.assertIn("KEMBAR_WAITLIST_FILE", caught.exception.names)

    def test_waitlist_file_mode_is_enforced(self):
        os.chmod(self.waitlist, 0o644)
        with self.assertRaises(ConfigError) as caught:
            Config.from_env(self.env())
        self.assertIn("KEMBAR_WAITLIST_FILE", caught.exception.names)

    def test_waitlist_file_must_be_regular(self):
        link = self.root / "link.json"
        os.symlink(self.waitlist, link)
        with self.assertRaises(ConfigError):
            Config.from_env(self.env(KEMBAR_WAITLIST_FILE=str(link)))

    def test_state_directory_owner_only(self):
        self.state.mkdir(mode=0o755)
        Config.from_env(self.env())
        self.assertEqual(stat.S_IMODE(self.state.stat().st_mode), 0o700)

    def test_waitlist_normalises_and_rejects_junk(self):
        self.waitlist.write_text(json.dumps([" Creator@Example.INVALID "]), encoding="utf-8")
        self.assertEqual(load_waitlist(self.waitlist), ("creator@example.invalid",))
        self.waitlist.write_text(json.dumps(["not-an-address"]), encoding="utf-8")
        with self.assertRaises(ConfigError):
            load_waitlist(self.waitlist)
        self.waitlist.write_text(json.dumps({"address": "x@y.z"}), encoding="utf-8")
        with self.assertRaises(ConfigError):
            load_waitlist(self.waitlist)

    def test_custom_environ_is_read_not_process_environ(self):
        with patch.dict(os.environ, {}, clear=True):
            config = Config.from_env(self.env())
            self.assertEqual(config.environment, "development")
