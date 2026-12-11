#!/usr/bin/env python3
"""Build valid 1080x1920 H.264/AAC MOV files at the raw byte boundary.

    python3 hosted/spikes/upload_path/make_boundary_media.py /private/upload-media

The directory must not exist yet and must be outside every Git worktree. Two
files are produced: exactly the inclusive 2,000,000,000-byte limit and exactly
one byte over it. Both are structurally valid media, because each is a real
FFmpeg encode followed by one ISO-BMFF ``free`` box that pads it to the target
size, so the only difference an upload sees is the byte count.

FFmpeg and FFprobe are the only tools used. The built files stay outside Git, are
owner-only, and are validated with the same ``hosted.uploads.FFmpegValidator``
the upload server composes; this script does not implement media acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
for entry in (str(ROOT), str(HERE)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from hosted.uploads import MAX_BYTES, FFmpegValidator  # noqa: E402
from upload_common import SPIKE_MEDIA  # noqa: E402

ZERO_BLOCK = b"\x00" * (1024 * 1024)
TIMEOUT = 300


class BuildError(RuntimeError):
    """The boundary media could not be built or validated."""


def tools():
    found = {}
    for name in ("ffmpeg", "ffprobe"):
        path = shutil.which(name)
        if not path:
            raise BuildError(f"required local tool is missing: {name}; no network fallback")
        result = subprocess.run([path, "-version"], stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=TIMEOUT, check=False)
        if result.returncode:
            raise BuildError(f"{name} could not run")
        found[name] = {"executable": path,
                       "version": result.stdout.decode("utf-8", "replace").splitlines()[0]}
    return found


def run(command, cwd=None):
    try:
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BuildError(f"{Path(command[0]).name} could not run: {exc}") from exc
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()[-1200:]
        raise BuildError(f"{Path(command[0]).name} exited {result.returncode}: {detail}")
    return result


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def check_destination(path):
    destination = Path(path).expanduser().absolute()
    if os.path.lexists(destination):
        raise BuildError(f"destination already exists; nothing replaced: {destination}")
    resolved = destination.resolve()
    if any((parent / ".git").exists() for parent in (resolved, *resolved.parents)):
        raise BuildError("generated media must be outside every Git worktree")
    return destination


def encode_base(destination, programs, seconds, crf):
    command = [
        programs["ffmpeg"]["executable"], "-nostdin", "-hide_banner", "-v", "error", "-n",
        "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
        "-t", str(seconds), "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "96k",
        "-movflags", "+faststart", "-map_metadata", "-1",
        "-fflags", "+bitexact", "-flags:v", "+bitexact",
        destination.name,
    ]
    run(command, cwd=destination.parent)
    command[0] = "ffmpeg"
    return command


def free_box(size):
    """A legal ISO-BMFF free box: a 32-bit size, the 'free' type and zero payload."""
    if size < 8:
        raise BuildError("the base encode already exceeds the target; lower --seconds or raise --cap")
    if size > 0xFFFFFFFF:
        raise BuildError("the target size fits no 32-bit free box at this cap")
    return struct.pack(">I4s", size, b"free")


def build_target(base, target, size):
    payload = size - base.stat().st_size
    if payload < 8:
        raise BuildError("the base encode already exceeds the target; lower --seconds or raise --cap")
    box = free_box(payload)
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                         | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as output:
        with base.open("rb") as source:
            shutil.copyfileobj(source, output, 1024 * 1024)
        output.write(box)
        remaining = payload - len(box)
        while remaining:
            block = ZERO_BLOCK if remaining >= len(ZERO_BLOCK) else ZERO_BLOCK[:remaining]
            output.write(block)
            remaining -= len(block)
        output.flush()
        os.fsync(output.fileno())
    if target.stat().st_size != size:
        raise BuildError(f"{target.name} is {target.stat().st_size} bytes, expected {size}")


def probe(path, programs):
    restrictions = ["-protocol_whitelist", "file", "-format_whitelist", "mov"]
    result = run([programs["ffprobe"]["executable"], "-v", "error", *restrictions,
                  "-show_entries",
                  "format=format_name,duration,size:stream=codec_type,codec_name,width,height",
                  "-of", "json", str(path)])
    try:
        metadata = json.loads(result.stdout)
    except (ValueError, UnicodeDecodeError) as exc:
        raise BuildError(f"FFprobe returned invalid JSON for {path.name}") from exc
    streams = [{key: value for key, value in stream.items()
                if key in ("codec_type", "codec_name", "width", "height")}
               for stream in metadata.get("streams", [])]
    return {"streams": streams,
            "format": {key: metadata.get("format", {}).get(key)
                       for key in ("format_name", "duration", "size")}}


def check_streams(name, evidence, expected_height=1920):
    video = [stream for stream in evidence["streams"] if stream.get("codec_type") == "video"]
    audio = [stream for stream in evidence["streams"] if stream.get("codec_type") == "audio"]
    if len(video) != 1 or len(audio) != 1:
        raise BuildError(f"{name} must contain exactly one video and one audio stream")
    if video[0].get("codec_name") != "h264" or video[0].get("width") != 1080 \
            or video[0].get("height") != expected_height:
        raise BuildError(f"{name} must be 1080x1920 H.264 video")
    if audio[0].get("codec_name") != "aac":
        raise BuildError(f"{name} must be AAC audio")


def build(destination, *, cap=MAX_BYTES, seconds=6, crf=28, only="both"):
    destination = check_destination(destination)
    programs = tools()
    try:
        destination.mkdir(mode=0o700)
    except OSError as exc:
        raise BuildError(f"cannot create the private destination: {exc}") from exc
    validator = FFmpegValidator(SPIKE_MEDIA)
    manifest = {
        "schema_version": 1,
        "generator": "hosted/spikes/upload_path/make_boundary_media.py",
        "scope": "Local transport qualification only; not release acceptance media.",
        "cap_bytes": cap,
        "media_policy": {"containers": list(SPIKE_MEDIA.containers),
                         "video_codecs": list(SPIKE_MEDIA.video_codecs),
                         "audio_codecs": list(SPIKE_MEDIA.audio_codecs),
                         "require_audio": SPIKE_MEDIA.require_audio},
        "tools": programs,
        "commands": [],
        "files": [],
    }
    base = destination / "base.mp4"
    try:
        manifest["commands"].append(encode_base(base, programs, seconds, crf))
        if not base.is_file():
            raise BuildError("FFmpeg produced no base encode")
        base_evidence = probe(base, programs)
        check_streams(base.name, base_evidence)
        validator.validate(base)
        manifest["base"] = {"path": base.name, "bytes": base.stat().st_size,
                            "sha256": digest(base), "evidence": base_evidence}
        targets = []
        if only in ("both", "exact"):
            targets.append((f"exact-{cap}.mp4", cap, "exact_boundary"))
        if only in ("both", "over"):
            targets.append((f"over-{cap + 1}.mp4", cap + 1, "one_byte_over"))
        for name, size, role in targets:
            path = destination / name
            build_target(base, path, size)
            evidence = probe(path, programs)
            check_streams(name, evidence)
            validator.validate(path)
            item = {"path": name, "role": role, "bytes": path.stat().st_size,
                    "sha256": digest(path), "evidence": evidence}
            if item["bytes"] != size:
                raise BuildError(f"{name} disagrees with its target size")
            manifest["files"].append(item)
        expected = {"base.mp4"} | {name for name, _, _ in targets}
        if set(path.name for path in destination.iterdir()) != expected:
            raise BuildError("unrecorded files appeared in the media directory")
    except (BuildError, OSError, ValueError) as exc:
        failure = {"status": "incomplete", "error": str(exc),
                   "recovery": "Keep this private directory for diagnosis and choose a fresh one."}
        try:
            (destination / "failure.json").write_text(
                json.dumps(failure, indent=2) + "\n", encoding="utf-8")
            (destination / "failure.json").chmod(0o600)
        except OSError:
            pass
        raise
    for path in destination.iterdir():
        if path.is_file():
            path.chmod(0o600)
    manifest["directory"] = str(destination)
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (destination / "manifest.json").chmod(0o600)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--cap", type=int, default=MAX_BYTES,
                        help="exact boundary in bytes (default: the inclusive raw limit)")
    parser.add_argument("--seconds", type=int, default=6, help="base clip length before padding")
    parser.add_argument("--crf", type=int, default=28, help="H.264 quality of the base clip")
    parser.add_argument("--only", choices=("both", "exact", "over"), default="both")
    args = parser.parse_args(argv)
    if not 0 < args.cap <= MAX_BYTES:
        parser.error("--cap must be a positive size at or below 2,000,000,000")
    if args.seconds <= 0 or not 0 <= args.crf <= 51:
        parser.error("--seconds must be positive and --crf between 0 and 51")
    try:
        manifest = build(args.destination, cap=args.cap, seconds=args.seconds,
                         crf=args.crf, only=args.only)
    except (BuildError, OSError, ValueError) as exc:
        print(f"boundary media: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"directory": manifest["directory"],
                      "files": [{key: item[key] for key in ("path", "role", "bytes", "sha256")}
                                for item in manifest["files"]],
                      "scope": manifest["scope"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
