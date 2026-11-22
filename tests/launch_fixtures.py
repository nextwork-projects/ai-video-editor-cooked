"""Generate private, synthetic LAUNCH-00 diagnostics, never release acceptance media.

Run ``python tests/launch_fixtures.py generate /new/private/directory [--speech]``
or ``python tests/launch_fixtures.py verify /existing/fixture/directory``.
Only local FFmpeg/ffprobe and, optionally, locally listed macOS say voices run.
No models, accounts, credentials, network services or customer files are used.
"""

import argparse
from array import array
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys


SCRIPTS = {
    "en": (
        "This is an original synthetic diagnostic, not a customer recording. "
        "Keep this intentional repetition: very, very clear. "
        "The box is blue. Let me correct that: the box is green. "
        "A short pause belongs before this final sentence.\n"
    ),
    "id": (
        "Ini diagnostik sintetis asli, bukan rekaman pelanggan. "
        "Pertahankan pengulangan yang disengaja ini: sangat, sangat jelas. "
        "Kotaknya biru. Saya koreksi: kotaknya hijau. "
        "Jeda singkat ada sebelum kalimat terakhir ini.\n"
    ),
}
RIGHTS = {
    "purpose": "Private local diagnostic testing only; not customer or public media.",
    "sources": "Original EN/ID scripts, FFmpeg test patterns, silence and sine wave.",
    "speech": (
        "Optional system-synthesized speech is local-test-only. Availability is not "
        "commercial clearance of system voices, runtime dependencies or models."
    ),
    "limitations": [
        "Synthetic patterns and speech are not representative human-footage acceptance.",
        "Scripts are synthesis inputs, not measured transcripts or word timings.",
        "No speech recognition, editorial quality, reference analysis or rights review ran.",
        "No deployed browser upload, storage, worker, rendering or 2 GB media was qualified.",
        "Tool commands reproduce the recipe; byte identity across tool/voice versions is not promised.",
    ],
}
BOUNDARY_TESTS = {
    "exact_bytes": "hosted.test_uploads.UploadTests.test_decimal_boundary_streams_use_server_read_bytes",
    "interruption": "hosted.test_uploads.UploadTests.test_exact_completion_and_read_errors_never_attach",
    "scope": (
        "Callable stream tests only. The exact 2,000,000,000-byte test uses a sparse "
        "sink and synthetic bytes, not a valid 2 GB video or real browser transfer."
    ),
}
TIMEOUT = 60


class FixtureError(RuntimeError):
    """A diagnostic could not be generated or its recorded evidence disagrees."""


def run(command, cwd=None, check=True):
    try:
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FixtureError(f"{Path(command[0]).name} could not run: {exc}") from exc
    if check and result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()[-1500:]
        raise FixtureError(f"{Path(command[0]).name} exited {result.returncode}: {detail}")
    return result


def tools():
    found = {}
    for name in ("ffmpeg", "ffprobe"):
        path = shutil.which(name)
        if not path:
            raise FixtureError(f"Required local tool is missing: {name}; no network fallback.")
        result = run([path, "-version"])
        found[name] = {"executable": path, "version": result.stdout.decode().splitlines()[0]}
    return found


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def private_text(path, text):
    with path.open("x", encoding="utf-8") as target:
        path.chmod(0o600)
        target.write(text)


def media_evidence(path, programs):
    restrictions = ["-protocol_whitelist", "file", "-format_whitelist", "mov,aiff"]
    probe = run([programs["ffprobe"]["executable"], "-v", "error",
                 *restrictions, "-show_streams", "-show_format",
                 "-of", "json", str(path)], check=False)
    decode = run([programs["ffmpeg"]["executable"], "-nostdin", "-v", "error", "-xerror",
                  *restrictions, "-i", str(path),
                  "-map", "0:v?", "-map", "0:a?", "-f", "null", "-"], check=False)
    evidence = {"probe_ok": probe.returncode == 0, "decode_ok": decode.returncode == 0}
    if probe.returncode:
        return evidence
    try:
        metadata = json.loads(probe.stdout)
    except (ValueError, UnicodeDecodeError) as exc:
        raise FixtureError(f"Invalid FFprobe JSON for {path.name}") from exc
    fields = ("codec_type", "codec_name", "width", "height", "sample_rate", "channels", "duration")
    evidence["streams"] = [{key: stream[key] for key in fields if key in stream}
                           for stream in metadata.get("streams", [])]
    evidence["format"] = {key: metadata.get("format", {}).get(key)
                          for key in ("format_name", "duration", "size")}
    if any(stream.get("codec_type") == "audio" for stream in evidence["streams"]):
        audio = run([programs["ffmpeg"]["executable"], "-nostdin", "-v", "error", "-xerror",
                     *restrictions, "-i", str(path), "-map", "0:a:0",
                     "-ac", "1", "-ar", "8000", "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"])
        samples = array("h")
        samples.frombytes(audio.stdout)
        if sys.byteorder != "little":
            samples.byteswap()
        evidence["audio_samples"] = len(samples)
        evidence["audio_peak_s16"] = max((abs(value) for value in samples), default=0)
    return evidence


def check_media(role, evidence):
    if role in ("invalid_bytes", "truncated_transfer"):
        if evidence["probe_ok"] or evidence["decode_ok"]:
            raise FixtureError(f"{role} unexpectedly probed or decoded successfully")
        return
    if not evidence["probe_ok"] or not evidence["decode_ok"]:
        raise FixtureError(f"{role} must probe and fully decode")
    streams = evidence.get("streams", [])
    video = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio = [stream for stream in streams if stream.get("codec_type") == "audio"]
    if role == "speech_source":
        if video or len(audio) != 1 or not evidence.get("audio_samples") or not evidence.get("audio_peak_s16"):
            raise FixtureError("Speech source must contain decoded non-silent audio without video")
        return
    if len(video) != 1 or video[0].get("width") != 180 or video[0].get("height") != 320:
        raise FixtureError(f"{role} must have one 180 x 320 diagnostic video stream")
    if video[0].get("codec_name") != "mpeg4":
        raise FixtureError(f"{role} must use the diagnostic MPEG-4 codec")
    if role == "video_without_audio":
        if audio:
            raise FixtureError("No-audio diagnostic unexpectedly has audio")
    elif role in ("silent_audio", "tone_audio", "synthetic_speech"):
        if len(audio) != 1 or audio[0].get("codec_name") != "aac" or not evidence.get("audio_samples"):
            raise FixtureError(f"{role} must contain decoded AAC samples")
        if (evidence["audio_peak_s16"] == 0) != (role == "silent_audio"):
            raise FixtureError(f"{role} has the wrong silence/non-silence property")
    else:
        raise FixtureError(f"Unknown fixture role: {role}")


def listed_voices(say):
    listing = run([say, "-v", "?"]).stdout.decode("utf-8", errors="replace")
    voices = {}
    for line in listing.splitlines():
        match = re.match(r"^(.*?)\s+([a-z]{2}_[A-Z]{2})\s+#", line)
        if match:
            voices.setdefault(match[2][:2], []).append(match[1].strip())
    return voices


def generate(output, speech=False):
    output = Path(output).expanduser().absolute()
    # Check before tool invocations, including dangling symlinks and empty directories.
    if os.path.lexists(output):
        raise FixtureError(f"Destination already exists; nothing replaced: {output}")
    resolved = output.resolve()
    if any((parent / ".git").exists() for parent in (resolved, *resolved.parents)):
        raise FixtureError("Generated media must be outside git worktrees.")
    programs = tools()
    try:
        output.mkdir(mode=0o700)
    except OSError as exc:
        raise FixtureError(f"Cannot create new private destination: {exc}") from exc
    try:
        return populate(output, speech, programs)
    except (FixtureError, OSError) as exc:
        recovery = "Keep this incomplete directory for diagnostics and choose a fresh destination; do not overwrite it."
        failure = {"status": "incomplete", "error": str(exc), "recovery": recovery}
        try:
            # This directory was exclusively created above; retain only our partial outputs.
            for path in output.iterdir():
                if stat.S_ISREG(path.lstat().st_mode):
                    path.chmod(0o600)
            private_text(output / "failure.json", json.dumps(failure, indent=2) + "\n")
            detail = f"Failure evidence: {output / 'failure.json'}."
        except OSError as record_error:
            detail = f"Could not write failure evidence in {output}: {record_error}."
        raise FixtureError(f"{exc}. {detail} {recovery}") from exc


def populate(output, speech, programs):
    manifest = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "generator": "tests/launch_fixtures.py",
        "runtime": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                    "system": platform.system(), "release": platform.release(), "machine": platform.machine()},
        "tools": programs,
        "rights": RIGHTS,
        "boundary_tests": BOUNDARY_TESTS,
        "files": [],
        "speech": {language: {"status": "not_requested"} for language in SCRIPTS},
        "commands": [],
    }

    def record(path, role, **extra):
        path.chmod(0o600)
        item = {"path": path.name, "role": role, "bytes": path.stat().st_size,
                "sha256": digest(path), **extra}
        if role != "synthesis_script":
            item["evidence"] = media_evidence(path, programs)
            check_media(role, item["evidence"])
        manifest["files"].append(item)

    def encode(name, inputs, audio=True, shortest=False):
        command = [programs["ffmpeg"]["executable"], "-nostdin", "-v", "error", "-n", *inputs]
        command += ["-map", "0:v:0"]
        command += ["-map", "1:a:0"] if audio else ["-an"]
        command += ["-c:v", "mpeg4", "-q:v", "5", "-threads", "1", "-pix_fmt", "yuv420p"]
        if audio:
            command += ["-c:a", "aac", "-b:a", "64k"]
        command += ["-shortest"] if shortest else ["-t", "2"]
        command += ["-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", name]
        manifest["commands"].append(["ffmpeg", *command[1:]])
        run(command, cwd=output)
        return output / name

    for language, script in SCRIPTS.items():
        path = output / f"script-{language}.txt"
        private_text(path, script)
        record(path, "synthesis_script", language=language, transcript=False)
    video = ["-f", "lavfi", "-i", "testsrc2=size=180x320:rate=12"]
    record(encode("no-audio.mp4", video, audio=False), "video_without_audio")
    record(encode("silent-audio.mp4", [*video, "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono"]),
           "silent_audio")
    tone = encode("tone-audio.mp4", [*video, "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000"])
    record(tone, "tone_audio", speech=False)
    invalid = output / "invalid.bin"
    with invalid.open("xb") as target:
        target.write(b"LAUNCH-00 synthetic invalid media\x00\xff\x00\xff\n")
    record(invalid, "invalid_bytes")
    truncated = output / "interrupted-transfer.mp4"
    with tone.open("rb") as source, truncated.open("xb") as target:
        target.write(source.read(64))
    record(truncated, "truncated_transfer", source="tone-audio.mp4", declared_bytes=tone.stat().st_size,
           actual_bytes=truncated.stat().st_size, transport_evidence=False)

    if speech:
        say = shutil.which("say") if platform.system() == "Darwin" else None
        try:
            voices = listed_voices(say) if say else {}
            listing_error = None
        except FixtureError as exc:
            voices, listing_error = {}, str(exc)
        for language in SCRIPTS:
            candidates = voices.get(language, [])
            if not candidates:
                manifest["speech"][language] = {
                    "status": "unavailable", "reason": listing_error or "No locally listed macOS voice.",
                }
                continue
            preferred = "Samantha" if language == "en" else "Damayanti"
            voice = next((name for name in candidates if name.startswith(preferred)), candidates[0])
            audio = output / f"speech-{language}.aiff"
            movie = output / f"speech-{language}.mp4"
            command = [say, "-v", voice, "-f", f"script-{language}.txt", "-o", audio.name]
            manifest["commands"].append(["say", *command[1:]])
            previous_files = len(manifest["files"])
            try:
                run(command, cwd=output)
                encode(movie.name, [*video, "-i", audio.name], shortest=True)
                record(audio, "speech_source", language=language)
                record(movie, "synthetic_speech", language=language, transcript_verified=False)
            except (FixtureError, OSError) as exc:
                # Only these two newly owned optional outputs can be removed.
                for path in (audio, movie):
                    if path.is_file():
                        path.unlink()
                del manifest["files"][previous_files:]
                manifest["speech"][language] = {"status": "failed", "voice": voice, "reason": str(exc)}
                continue
            manifest["speech"][language] = {"status": "generated", "voice": voice, "executable": say,
                                             "language_verified_by_asr": False}
    private_text(output / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def check_private(path, directory=False):
    info = path.lstat()
    expected_kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected_kind(info.st_mode):
        raise FixtureError(f"Expected a {'directory' if directory else 'regular file'} (no symlink): {path.name}")
    # These POSIX mode checks do not assess Windows ACL isolation.
    if os.name == "posix" and stat.S_IMODE(info.st_mode) & ~(0o700 if directory else 0o600):
        raise FixtureError(f"Permissions exceed the private {'0700' if directory else '0600'} envelope: {path.name}")
    return info


def verify(output):
    output = Path(output).expanduser().absolute()
    check_private(output, directory=True)
    check_private(output / "manifest.json")
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise FixtureError("Manifest must be a JSON object")
    if manifest.get("schema_version") != 1:
        raise FixtureError("Unsupported fixture manifest schema")
    if manifest.get("rights") != RIGHTS or manifest.get("boundary_tests") != BOUNDARY_TESTS:
        raise FixtureError("Diagnostic rights or boundary-test scope changed")
    expected = {
        "script-en.txt": "synthesis_script", "script-id.txt": "synthesis_script",
        "no-audio.mp4": "video_without_audio", "silent-audio.mp4": "silent_audio",
        "tone-audio.mp4": "tone_audio", "invalid.bin": "invalid_bytes",
        "interrupted-transfer.mp4": "truncated_transfer",
    }
    speech = manifest.get("speech")
    if not isinstance(speech, dict):
        raise FixtureError("Manifest speech must be an object naming English and Indonesian")
    if set(speech) != set(SCRIPTS):
        raise FixtureError("Speech coverage must name English and Indonesian")
    for language, entry in speech.items():
        if not isinstance(entry, dict):
            raise FixtureError(f"Manifest speech.{language} must be an object with a status")
        if entry.get("status") == "generated":
            expected[f"speech-{language}.aiff"] = "speech_source"
            expected[f"speech-{language}.mp4"] = "synthetic_speech"
            if entry.get("language_verified_by_asr") is not False:
                raise FixtureError(f"Speech {language}: language_verified_by_asr must be false")
        elif entry.get("status") not in ("not_requested", "unavailable", "failed"):
            raise FixtureError(f"Unknown speech coverage status: {language}")
    entries = manifest.get("files")
    if not isinstance(entries, list):
        raise FixtureError("Manifest files must be a list of file objects")
    files = {}
    for index, item in enumerate(entries):
        if not isinstance(item, dict):
            raise FixtureError(f"Manifest files[{index}] must be an object")
        name = item.get("path")
        if not isinstance(name, str) or not name or "\x00" in name or Path(name).name != name or name in files:
            raise FixtureError("Unsafe or repeated fixture path in manifest")
        if name not in expected or expected[name] != item.get("role"):
            raise FixtureError(f"Unexpected fixture name or role: {name}")
        if (type(item.get("bytes")) is not int or item["bytes"] < 0
                or not isinstance(item.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
            raise FixtureError(f"Manifest {name} must record a nonnegative byte count and SHA-256 digest")
        if item["role"] != "synthesis_script" and not isinstance(item.get("evidence"), dict):
            raise FixtureError(f"Manifest {name} must record an evidence object")
        files[name] = item
    if set(files) != set(expected):
        raise FixtureError("Required negative/diagnostic pack is incomplete")
    if set(path.name for path in output.iterdir()) != set(files) | {"manifest.json"}:
        raise FixtureError("Unrecorded files in fixture directory")
    # Validate every file and binding before any digest, media or reference read.
    false_flags = {"synthesis_script": "transcript", "tone_audio": "speech",
                   "truncated_transfer": "transport_evidence", "synthetic_speech": "transcript_verified"}
    for name, item in files.items():
        check_private(output / name)
        role = item["role"]
        if role in ("synthesis_script", "speech_source", "synthetic_speech"):
            language = name.rsplit("-", 1)[1].split(".", 1)[0]
            if item.get("language") != language:
                raise FixtureError(f"Manifest {name}: language must be {language}")
        flag = false_flags.get(role)
        if flag and item.get(flag) is not False:
            raise FixtureError(f"Manifest {name}: {flag} must be false")
        if role == "truncated_transfer":
            source = files["tone-audio.mp4"]
            if item.get("source") != "tone-audio.mp4":
                raise FixtureError("Truncated-transfer source must be the validated tone-audio.mp4")
            if (type(item.get("declared_bytes")) is not int or type(item.get("actual_bytes")) is not int
                    or item["declared_bytes"] != source["bytes"] or item["actual_bytes"] != item["bytes"]
                    or item["bytes"] >= source["bytes"]):
                raise FixtureError("Truncated-transfer lengths disagree")
    programs = tools()
    for name, item in files.items():
        path = output / name
        if path.stat().st_size != item["bytes"] or digest(path) != item["sha256"]:
            raise FixtureError(f"Size or SHA-256 mismatch: {name}")
        role = item["role"]
        if role != "synthesis_script":
            evidence = media_evidence(path, programs)
            check_media(role, evidence)
            if evidence != item["evidence"]:
                raise FixtureError(f"Probe/decode evidence changed: {name}")
        if role == "synthesis_script":
            if path.read_text(encoding="utf-8") != SCRIPTS[item["language"]]:
                raise FixtureError(f"Original synthesis script changed: {name}")
        if role == "truncated_transfer":
            with (output / "tone-audio.mp4").open("rb") as original:
                if path.read_bytes() != original.read(item["bytes"]):
                    raise FixtureError("Truncated-transfer bytes disagree with the source prefix")
    return {"verified_files": len(files), "speech": manifest["speech"],
            "scope": "Synthetic local diagnostics only; not release acceptance.", "tools": programs}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate_parser = commands.add_parser("generate", help="Create a new directory outside git")
    generate_parser.add_argument("output", type=Path)
    generate_parser.add_argument("--speech", action="store_true", help="Try only locally listed macOS voices")
    verify_parser = commands.add_parser("verify", help="Recheck every digest, probe and full decode")
    verify_parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            manifest = generate(args.output, speech=args.speech)
            result = {"manifest": str(args.output / "manifest.json"), "files": len(manifest["files"]),
                      "speech": manifest["speech"], "scope": RIGHTS["purpose"]}
        else:
            result = verify(args.output)
    except (FixtureError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"launch fixtures: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
