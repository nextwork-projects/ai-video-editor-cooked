"""Hosted application configuration: explicit values only, and critical gaps fail closed.

    python3 -m hosted.config check

Every value comes from the environment; nothing has a production default. A missing or malformed
value is a `ConfigError` naming the variable, never a guessed fallback. Development and staging may
use the local mailbox outbox and a waitlist file; production may not, because real mail delivery and
the landing-page waitlist binding belong to LAUNCH-03. That is a deliberate stop, not a todo: this
build cannot start in production.

No provider, region, cloud account or budget is chosen here. The local stack (stdlib HTTP, SQLite,
static pages) is a staging foundation only; D-02 remains open and no production cost is implied.

    KEMBAR_ENV=development
    KEMBAR_STATE_DIR=/private/tmp/kembar-state
    KEMBAR_CONFIRMATION_SECRET=<at least 32 characters>
    KEMBAR_LINK_TTL_MINUTES=15
    KEMBAR_WAITLIST_FILE=/private/tmp/waitlist.json

`KEMBAR_ORIGIN` is optional in development and required in staging; it must be an http(s) origin
with no path, and https outside development. `KEMBAR_READINESS_TOKEN` protects the readiness report;
production requires it.
"""
from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

DEVELOPMENT = "development"
STAGING = "staging"
PRODUCTION = "production"
ENVIRONMENTS = (DEVELOPMENT, STAGING, PRODUCTION)

MIN_SECRET_LENGTH = 32
MAX_LINK_TTL_MINUTES = 24 * 60

# Addresses are normalised exactly as `hosted.access` normalises a request, so a configured
# waitlist entry always matches the address a creator types.
_SHAPE = re.compile(r"^[^@\s]+@[^@\s]+$")


class ConfigError(Exception):
    """Configuration that must stop startup. `names` lists the variables at fault."""

    def __init__(self, message, names=()):
        super().__init__(message)
        self.message = message
        self.names = tuple(names)


def _required(environ, name):
    value = environ.get(name)
    if value is None or not value.strip():
        raise ConfigError(f"{name} is required", (name,))
    return value.strip()


def _state_dir(environ, name):
    raw = _required(environ, name)
    path = Path(raw).expanduser()
    if path.is_symlink():
        raise ConfigError(f"{name} must not be a symlink", (name,))
    try:
        path.mkdir(mode=0o700, parents=False, exist_ok=True)
    except FileNotFoundError:
        raise ConfigError(f"{name} parent directory does not exist", (name,)) from None
    except PermissionError:
        raise ConfigError(f"{name} is not writable", (name,)) from None
    if not path.is_dir():
        raise ConfigError(f"{name} must be a directory", (name,))
    info = path.stat()
    if info.st_uid != os.getuid():
        raise ConfigError(f"{name} must be owned by the current user", (name,))
    if stat.S_IMODE(info.st_mode) & 0o077:
        os.chmod(path, 0o700)
    return path


def _secret(environ, name):
    value = _required(environ, name)
    if len(value) < MIN_SECRET_LENGTH:
        raise ConfigError(f"{name} must be at least {MIN_SECRET_LENGTH} characters", (name,))
    return value.encode("utf-8")


def _ttl(environ, name):
    raw = _required(environ, name)
    try:
        minutes = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number of minutes", (name,)) from None
    if not 1 <= minutes <= MAX_LINK_TTL_MINUTES:
        raise ConfigError(f"{name} must be between 1 and {MAX_LINK_TTL_MINUTES}", (name,))
    return timedelta(minutes=minutes)


def _origin(environ, name, environment):
    raw = environ.get(name)
    if raw is None or not raw.strip():
        if environment == DEVELOPMENT:
            return None
        raise ConfigError(f"{name} is required outside development", (name,))
    value = raw.strip().rstrip("/")
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ConfigError(f"{name} must be an http(s) origin", (name,))
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.username:
        raise ConfigError(f"{name} must be an origin with no path, query or user info", (name,))
    if environment != DEVELOPMENT and parsed.scheme != "https":
        raise ConfigError(f"{name} must use https outside development", (name,))
    return value


def _optional(environ, name):
    raw = environ.get(name)
    if raw is None or not raw.strip():
        return None
    return raw.strip()


def _waitlist_file(environ, name, environment):
    raw = environ.get(name)
    if environment == PRODUCTION:
        raise ConfigError(
            "production needs the landing-page waitlist adapter, which LAUNCH-03 has not built; "
            f"do not run production with {name}",
            (name,),
        )
    if raw is None or not raw.strip():
        raise ConfigError(f"{name} is required", (name,))
    path = Path(raw).expanduser()
    if path.is_symlink() or not path.is_file():
        raise ConfigError(f"{name} must be a regular file", (name,))
    if stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise ConfigError(f"{name} must not be readable by other users", (name,))
    return path


def load_waitlist(path):
    """Read the configured addresses once. Invalid entries are a configuration error, not skipped."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ConfigError("the waitlist file must be readable JSON", ("KEMBAR_WAITLIST_FILE",)) from None
    if not isinstance(payload, list) or not all(isinstance(item, str) for item in payload):
        raise ConfigError("the waitlist file must be a JSON array of addresses",
                          ("KEMBAR_WAITLIST_FILE",))
    addresses = []
    for item in payload:
        address = item.strip().casefold()
        if not _SHAPE.match(address):
            raise ConfigError("the waitlist file contains an address that is not a mailbox",
                              ("KEMBAR_WAITLIST_FILE",))
        addresses.append(address)
    return tuple(dict.fromkeys(addresses))


@dataclass(frozen=True)
class Config:
    """One validated configuration. `origin` may be None only in development."""

    environment: str
    state_dir: Path
    confirmation_secret: bytes
    link_ttl: timedelta
    waitlist_file: Path
    origin: str | None = None
    readiness_token: str | None = None

    @property
    def production(self):
        return self.environment == PRODUCTION

    @property
    def secure_cookies(self):
        return bool(self.origin and self.origin.startswith("https://"))

    @property
    def database_path(self):
        return self.state_dir / "kembar.sqlite3"

    @property
    def outbox_path(self):
        return self.state_dir / "mail-outbox.jsonl"

    @classmethod
    def from_env(cls, environ=None):
        environ = os.environ if environ is None else environ
        environment = _required(environ, "KEMBAR_ENV")
        if environment not in ENVIRONMENTS:
            raise ConfigError(f"KEMBAR_ENV must be one of {', '.join(ENVIRONMENTS)}", ("KEMBAR_ENV",))
        state_dir = _state_dir(environ, "KEMBAR_STATE_DIR")
        secret = _secret(environ, "KEMBAR_CONFIRMATION_SECRET")
        ttl = _ttl(environ, "KEMBAR_LINK_TTL_MINUTES")
        origin = _origin(environ, "KEMBAR_ORIGIN", environment)
        waitlist_file = _waitlist_file(environ, "KEMBAR_WAITLIST_FILE", environment)
        readiness_token = _optional(environ, "KEMBAR_READINESS_TOKEN")
        if environment == PRODUCTION and readiness_token is None:
            raise ConfigError("KEMBAR_READINESS_TOKEN is required in production",
                              ("KEMBAR_READINESS_TOKEN",))
        if readiness_token is not None and len(readiness_token) < MIN_SECRET_LENGTH:
            raise ConfigError(f"KEMBAR_READINESS_TOKEN must be at least {MIN_SECRET_LENGTH} characters",
                              ("KEMBAR_READINESS_TOKEN",))
        return cls(environment, state_dir, secret, ttl, waitlist_file, origin, readiness_token)

    def public_view(self):
        """What the readiness report may disclose: no secrets, paths, addresses or tokens."""
        return {
            "environment": self.environment,
            "origin_configured": self.origin is not None,
            "secure_cookies": self.secure_cookies,
            "link_ttl_minutes": int(self.link_ttl.total_seconds() // 60),
            "production_adapters": "not_implemented" if not self.production else "blocked",
        }


def main(argv=None):
    """`check` validates the current environment and prints the public view; it starts nothing."""
    import sys

    argv = sys.argv[1:] if argv is None else list(argv)
    if argv not in (["check"], []):
        print("usage: python3 -m hosted.config check", file=sys.stderr)
        return 2
    try:
        config = Config.from_env()
    except ConfigError as error:
        print(json.dumps({"ok": False, "error": error.message, "names": list(error.names)}))
        return 1
    print(json.dumps({"ok": True, **config.public_view()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
