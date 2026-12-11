#!/usr/bin/env python3
"""Private fixed-mode worker; the only public channel is an allowlisted JSON line."""
import contextlib
import importlib.metadata
import json
import os
import re
import socket
import stat
import sys
import traceback
from pathlib import Path

from common import (CONFIG, ENGINE, ERRORS, MANIFEST, MODEL_COMMIT, MODEL_HASHES, OUTPUT,
                    RAW, REMOTION_VERSION, SCRATCH, WORKER, Failure, clean_environment,
                    digest, finite_number, network_is_isolated, private_directory,
                    private_json, private_open, regular, run_private, strict_json,
                    validate_config, validate_tokens, verify_input, verify_models,
                    verify_sources, verify_tree)

MODES = frozenset({"probe", "asr", "render-smoke"})
VERSION_FIELDS = frozenset({"python", "node", "npm", "remotion", "faster_whisper", "ctranslate2"})
BOOLEAN_FIELDS = frozenset({"source_verified", "source_unchanged", "model_verified", "provenance_verified",
                            "sandbox_verified", "tokens_validated", "render_validated", "synthetic_only"})
COUNT_FIELDS = frozenset({"token_count", "word_count", "spacing_count", "event_count", "frame_count"})


def public_report(report):
    """Project, don't redact: arbitrary fields/text can never enter the public output."""
    out = {"status": "error", "code": "E_INTERNAL"}
    if report.get("status") == "ok":
        out = {"status": "ok"}
    elif report.get("code") in ERRORS:
        out["code"] = report["code"]
    if report.get("mode") in MODES:
        out["mode"] = report["mode"]
    for name in BOOLEAN_FIELDS:
        if type(report.get(name)) is bool:
            out[name] = report[name]
    for name in COUNT_FIELDS:
        if type(report.get(name)) is int and 0 <= report[name] <= 10**9:
            out[name] = report[name]
    versions = report.get("versions")
    if isinstance(versions, dict):
        safe = {name: value for name, value in versions.items() if name in VERSION_FIELDS
                and isinstance(value, str) and re.fullmatch(r"v?\d+(?:\.\d+){1,3}", value)}
        if safe:
            out["versions"] = safe
    return out


@contextlib.contextmanager
def capture_descriptors(log):
    """Capture Python, native extensions, and any inherited child fd 1/fd 2 writes."""
    sys.stdout.flush()
    sys.stderr.flush()
    saved = [os.dup(1), os.dup(2)]
    try:
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
        yield
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        for fd in saved:
            os.close(fd)


def mount_readonly(path):
    """Find the longest enclosing mount; a read-only root alone cannot vouch for binds."""
    target = str(path)
    matches = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split()
        mount = fields[4].replace("\\040", " ").replace("\\134", "\\")
        if target == mount or target.startswith(mount.rstrip("/") + "/"):
            matches.append((len(mount), "ro" in fields[5].split(",")))
    return bool(matches) and max(matches)[1]


def read_network():
    names = [name for _, name in socket.if_nameindex()]
    flags = {name: int(Path("/sys/class/net", name, "flags").read_text().strip(), 16) for name in names}
    routes = Path("/proc/net/route").read_text().splitlines()[1:]
    return names, flags, routes


def sandbox(mode):
    try:
        status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
        if (os.getuid() == 0 or int(status["CapEff"].strip(), 16) != 0
                or status["NoNewPrivs"].strip() != "1"
                or not network_is_isolated(*read_network())
                or not mount_readonly(WORKER) or not mount_readonly(ENGINE)
                or not mount_readonly(Path("/opt/models"))):
            raise Failure("E_SANDBOX")
        if mode == "asr" and (not mount_readonly(RAW) or not mount_readonly(CONFIG)):
            raise Failure("E_SANDBOX")
    except (OSError, ValueError, KeyError) as exc:
        raise Failure("E_SANDBOX") from exc


def provenance():
    manifest = strict_json(MANIFEST, "E_PROVENANCE")
    if (manifest.get("schema") != 1 or manifest.get("model_commit") != MODEL_COMMIT
            or manifest.get("model_hashes") != MODEL_HASHES
            or manifest.get("versions", {}).get("remotion") != REMOTION_VERSION):
        raise Failure("E_PROVENANCE")
    # Exact trees: a file the manifest does not name must not be importable from /opt.
    verify_tree({name: sha for name, sha in manifest["sources"].items()}, ENGINE,
                ignore=("node_modules",))
    verify_tree({name: sha for name, sha in manifest["worker_sources"].items()}, WORKER)
    for name, want in manifest["provenance_files"].items():
        if Path(name).name != name:
            raise Failure("E_PROVENANCE")
        path = MANIFEST.parent / name
        regular(path, "E_PROVENANCE")
        if digest(path) != want:
            raise Failure("E_PROVENANCE")
    installed = sorted({(d.metadata["Name"], d.version) for d in importlib.metadata.distributions()})
    if [list(item) for item in installed] != manifest["python_installed"]:
        raise Failure("E_PROVENANCE")
    verify_models()
    return manifest


PROBE_FIELDS = ("codec_type", "codec_name", "width", "height", "sample_rate", "channels",
                "r_frame_rate", "avg_frame_rate", "pix_fmt", "nb_frames", "duration")


def media_probe(path, stem, log, env):
    """Probe into a projection: container tags (GPS, device, title) and paths never persist."""
    raw = SCRATCH / f"{stem}.ffprobe.json"
    with private_open(raw) as out:
        run_private(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                    log, env, timeout=120, stdout=out)
    data = strict_json(raw, "E_MEDIA")
    raw.unlink()
    try:
        duration = float(data["format"]["duration"])
        if not finite_number(duration) or duration <= 0:
            raise Failure("E_MEDIA")
        projected = {"format": {"format_name": data["format"].get("format_name"),
                                "duration": duration},
                     "streams": [{key: stream[key] for key in PROBE_FIELDS if key in stream}
                                 for stream in data.get("streams", []) if isinstance(stream, dict)]}
        private_json(OUTPUT / f"{stem}.probe.json", projected)
        return projected, duration
    except (KeyError, ValueError, TypeError) as exc:
        raise Failure("E_MEDIA") from exc


def validate_render(data, duration):
    try:
        streams = data["streams"]
        video = streams[0]
        if (len(streams) != 1 or video["codec_type"] != "video" or video["codec_name"] != "h264"
                or video["width"] != 1080 or video["height"] != 1920
                or video["pix_fmt"] not in ("yuv420p", "yuvj420p")
                or video["r_frame_rate"] != "30/1" or int(video["nb_frames"]) != 30
                or abs(duration - 1.0) > 0.001 or "mp4" not in data["format"]["format_name"].split(",")):
            raise Failure("E_RENDER")
    except (KeyError, TypeError, IndexError, ValueError) as exc:
        raise Failure("E_RENDER") from exc


def execute_mode(mode, log):
    sandbox(mode)
    SCRATCH.mkdir(mode=0o700)  # A reused scratch fails closed, including a second job in one container.
    env = clean_environment()
    for name in ("home", "tmp", "cache", "config", "editor", "hf", "npm"):
        (SCRATCH / name).mkdir(mode=0o700)
    os.environ.clear()
    os.environ.update(env)
    manifest = provenance()
    report = {"status": "ok", "mode": mode, "sandbox_verified": True,
              "provenance_verified": True, "model_verified": True, "versions": manifest["versions"]}
    if mode == "probe":
        for command in (["ffmpeg", "-version"], ["ffprobe", "-version"],
                        ["chromium", "--version"], ["node", "--version"]):
            run_private(command, log, env, timeout=30)
        return report
    if mode == "asr":
        st = regular(CONFIG, "E_CONFIG")
        if stat.S_IMODE(st.st_mode) != 0o600 or st.st_size > 4096:
            raise Failure("E_CONFIG")
        config = validate_config(strict_json(CONFIG, "E_CONFIG"))
        verify_input(RAW, config)
        data, duration = media_probe(RAW, "source", log, env)
        if not any(s.get("codec_type") == "audio" for s in data.get("streams", [])):
            raise Failure("E_MEDIA")
        private_json(OUTPUT / "timing.json", {"duration": duration})
        run_private([sys.executable, str(WORKER / "transcribe_task.py")], log, env)
        words_path = OUTPUT / "words.raw.json"
        regular(words_path, "E_TOKENS")
        tokens = strict_json(words_path, "E_TOKENS")
        try:
            counts = validate_tokens(tokens, duration)
        except Failure:
            # A rejected transcript must not survive the job that rejected it.
            words_path.unlink(missing_ok=True)
            raise
        verify_input(RAW, config)
        verify_models()
        return {**report, **counts, "source_verified": True, "source_unchanged": True,
                "tokens_validated": True}
    run_private(["node", str(WORKER / "render-smoke.mjs")], log, env, timeout=300)
    clip = OUTPUT / "synthetic.mp4"
    regular(clip, "E_RENDER")
    data, duration = media_probe(clip, "synthetic", log, env)
    validate_render(data, duration)
    # Full decode, not merely a metadata/open check. Decode diagnostics remain private.
    run_private(["ffmpeg", "-v", "error", "-xerror", "-err_detect", "explode", "-i", str(clip),
                 "-map", "0:v:0", "-f", "null", "-"], log, env, timeout=120)
    os.chmod(clip, 0o600)
    return {**report, "render_validated": True, "synthetic_only": True, "frame_count": 30}


def main(args=None):
    os.umask(0o077)
    args = sys.argv[1:] if args is None else args
    mode = args[0] if len(args) == 1 and args[0] in MODES else None
    report = {"status": "error", "code": "E_USAGE"}
    if mode:
        report["mode"] = mode
        try:
            OUTPUT.mkdir(mode=0o700)  # fresh job directory; an existing one is validated below
            private_directory(OUTPUT, empty=True)
            with private_open(OUTPUT / "worker.log") as log, capture_descriptors(log):
                try:
                    report = execute_mode(mode, log)
                    private_json(OUTPUT / "summary.json", public_report(report))
                except BaseException as exc:
                    traceback.print_exc()
                    report = {"status": "error", "mode": mode,
                              "code": exc.code if isinstance(exc, Failure) else "E_INTERNAL"}
                    # If summary creation itself failed, never overwrite an artifact.
                    if not (OUTPUT / "summary.json").exists():
                        private_json(OUTPUT / "summary.json", public_report(report))
        except BaseException as exc:
            report = {"status": "error", "mode": mode,
                      "code": exc.code if isinstance(exc, Failure) else "E_PRIVATE"}
    print(json.dumps(public_report(report), sort_keys=True), flush=True)
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
