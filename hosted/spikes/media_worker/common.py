"""Fixed contracts for the isolated LAUNCH-01 candidate. No product adapters."""
import hashlib
import json
import math
import os
import re
import stat
import subprocess
from pathlib import Path

MAX_BYTES = 2_000_000_000  # Same inclusive decimal boundary as hosted/uploads.py.
REMOTION_VERSION = "4.0.530"
MODEL_COMMIT = "536b0662742c02347bc0e980a01041f333bce120"
MODEL_HASHES = {
    "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
    "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}
ENGINE = Path("/opt/engine")
MODEL = Path("/opt/models/faster-whisper-small")
WORKER = Path("/opt/worker")
MANIFEST = Path("/opt/provenance/manifest.json")
RAW = Path("/input/raw.mp4")
CONFIG = Path("/job/config.json")
# The worker creates these itself on the job directory: a Docker Desktop bind
# mount does not enforce POSIX modes, so mode/owner checks are only meaningful
# on directories this process made.
WORK = Path("/work")
OUTPUT = WORK / "output"
SCRATCH = WORK / "scratch"
ERRORS = frozenset({"E_USAGE", "E_PRIVATE", "E_SANDBOX", "E_CONFIG", "E_SOURCE",
                    "E_MODEL", "E_PROVENANCE", "E_MEDIA", "E_TOKENS", "E_CHILD",
                    "E_TIMEOUT", "E_RENDER", "E_INTERNAL"})


class Failure(Exception):
    def __init__(self, code):
        if code not in ERRORS:
            raise ValueError("Unknown public error code")
        self.code = code
        super().__init__(code)


def regular(path, code):
    try:
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode):
            raise Failure(code)
        return st
    except OSError as exc:
        raise Failure(code) from exc


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def strict_json(path, code):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))
    except (OSError, UnicodeError, ValueError) as exc:
        raise Failure(code) from exc


def private_open(path, mode="wb"):
    """Exclusive creation: never follow or overwrite an existing private artifact."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    return os.fdopen(fd, mode)


def private_json(path, data):
    with private_open(path, "w") as stream:
        json.dump(data, stream, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def private_directory(path, empty=False):
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o700:
        raise Failure("E_PRIVATE")
    if empty and any(path.iterdir()):
        raise Failure("E_PRIVATE")


def validate_config(data):
    if (not isinstance(data, dict)
            or set(data) != {"fixture_id", "expected_sha256", "expected_bytes"}
            or not isinstance(data["fixture_id"], str)
            or not re.fullmatch(r"fixture-[0-9a-f]{12}", data["fixture_id"])
            or not isinstance(data["expected_sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", data["expected_sha256"])
            or type(data["expected_bytes"]) is not int
            or not 0 < data["expected_bytes"] <= MAX_BYTES):
        raise Failure("E_CONFIG")
    return data


def verify_input(path, config):
    st = regular(path, "E_SOURCE")
    if not 0 < st.st_size <= MAX_BYTES or st.st_size != config["expected_bytes"]:
        raise Failure("E_SOURCE")
    if digest(path) != config["expected_sha256"]:
        raise Failure("E_SOURCE")


def verify_models(folder=MODEL, hashes=None):
    hashes = MODEL_HASHES if hashes is None else hashes
    try:
        if folder.is_symlink() or {p.name for p in folder.iterdir()} != set(hashes):
            raise Failure("E_MODEL")
        for name, want in hashes.items():
            path = folder / name
            regular(path, "E_MODEL")
            if digest(path) != want:
                raise Failure("E_MODEL")
    except OSError as exc:
        raise Failure("E_MODEL") from exc


def verify_sources(manifest, root=ENGINE):
    try:
        sources = manifest["sources"]
        if not isinstance(sources, dict) or not sources:
            raise Failure("E_PROVENANCE")
        for rel, want in sources.items():
            path = Path(rel)
            if path.is_absolute() or ".." in path.parts or not re.fullmatch(r"[0-9a-f]{64}", want):
                raise Failure("E_PROVENANCE")
            target = root / path
            regular(target, "E_PROVENANCE")
            if digest(target) != want:
                raise Failure("E_PROVENANCE")
    except (KeyError, TypeError, OSError) as exc:
        raise Failure("E_PROVENANCE") from exc


def verify_tree(manifest_sources, root, ignore=()):
    """The named files must match AND be the only files under root, minus installed deps.

    ``ignore`` names dependency directories (node_modules) that the build installs;
    everything else must be accounted for, so stray or edited code cannot ride along.
    """
    on_disk = set()
    for current, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if d not in ignore]
        for name in files:
            path = Path(current, name)
            if path.is_symlink() or path.is_file():
                on_disk.add(str(path.relative_to(root)))
    if on_disk != set(manifest_sources):
        raise Failure("E_PROVENANCE")
    verify_sources({"sources": manifest_sources}, root)


def finite_number(value):
    """Real numbers only: faster-whisper returns numpy.float64, a float subclass."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def validate_tokens(tokens, duration):
    """Validate only; never normalize speech, re-time, or drop an engine token."""
    if not finite_number(duration) or duration <= 0 or not isinstance(tokens, list):
        raise Failure("E_TOKENS")
    counts = {"word": 0, "spacing": 0, "audio_event": 0}
    previous = -1.0
    for token in tokens:
        if (not isinstance(token, dict) or not {"text", "start", "end", "type"} <= set(token)
                or set(token) - {"text", "start", "end", "type", "unheard_s"}):
            raise Failure("E_TOKENS")
        kind, text = token["type"], token["text"]
        start, end = token["start"], token["end"]
        if (not isinstance(kind, str) or kind not in counts or not isinstance(text, str) or not text
                or "\x00" in text or not finite_number(start) or not finite_number(end)
                or not 0 <= start <= end <= duration or start < previous):
            raise Failure("E_TOKENS")
        if (kind == "spacing" and not text.isspace()) or (kind != "spacing" and not text.strip()):
            raise Failure("E_TOKENS")
        if "unheard_s" in token and (not finite_number(token["unheard_s"])
                                      or not 0 <= token["unheard_s"] <= end - start):
            raise Failure("E_TOKENS")
        previous = start
        counts[kind] += 1
    return {"token_count": len(tokens), "word_count": counts["word"],
            "spacing_count": counts["spacing"], "event_count": counts["audio_event"]}


def network_is_isolated(interfaces, flags, routes):
    """No route out, and no interface but loopback is up.

    Docker Desktop's LinuxKit kernel keeps inactive default tunnel devices
    (tunl0, gre0, ...) even under network "none", so the names alone cannot
    prove isolation: an interface counts only while IFF_UP is set.
    """
    if not isinstance(interfaces, (list, tuple)) or "lo" not in interfaces:
        return False
    if set(flags) != set(interfaces):
        return False
    if any(flags[name] & 1 for name in interfaces if name != "lo"):
        return False
    return all(not line.strip() for line in routes)


def clean_environment(scratch=SCRATCH):
    return {
        "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "TZ": "UTC",
        "HOME": str(scratch / "home"), "TMPDIR": str(scratch / "tmp"),
        "XDG_CACHE_HOME": str(scratch / "cache"), "XDG_CONFIG_HOME": str(scratch / "config"),
        "AI_EDITOR_HOME": str(scratch / "editor"), "SCRATCH_DIR": str(scratch),
        "OUTPUT_DIR": str(OUTPUT), "AI_EDITOR_WHISPER_MODEL": str(MODEL),
        "HF_HOME": str(scratch / "hf"), "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1", "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "4",
        "MKL_NUM_THREADS": "4", "NUMBA_NUM_THREADS": "4", "npm_config_offline": "true",
        "npm_config_cache": str(scratch / "npm"),
    }


def run_private(command, log, env, timeout=1800, stdout=None):
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=stdout or log,
                                stderr=log, env=env, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        raise Failure("E_TIMEOUT") from exc
    except OSError as exc:
        raise Failure("E_CHILD") from exc
    if result.returncode:
        raise Failure("E_CHILD")
