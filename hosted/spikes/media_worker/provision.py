#!/usr/bin/env python3
"""Build-time public dependency/model provisioning. Never run with media mounted."""
import hashlib
import importlib.metadata
import json
import os
import re
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from common import (ENGINE, MODEL, MODEL_COMMIT, MODEL_HASHES, REMOTION_VERSION,
                    WORKER, digest, verify_models, verify_sources)

PROVENANCE = Path("/opt/provenance")
SNAPSHOT = "20261120T000000Z"
PYTHON_BASE = "sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df"
NODE_BASE = "sha256:e9f565d32859f0cbfb52125eafe8be39390f24dac302dc3cdf566e8ba3ab21ee"
LOCK = Path("/opt/engine/plugins/ai-editor/requirements/requirements.lock")
CONT = chr(92)  # requirements-file line continuation; avoids escape ambiguity
# faster-whisper's CPU path and nothing else: the lock's OCR/YouTube branches pull
# source distributions that need a compiler in the runtime image, and this worker
# never OCRs or downloads. No pin or hash is changed: every line is copied verbatim
# from the lock, and the list is checked against that lock at build time.
ASR_CLOSURE = (
    "faster-whisper", "ctranslate2", "av", "onnxruntime", "numpy", "tokenizers",
    "huggingface-hub", "tqdm", "anyio", "certifi", "click", "filelock", "flatbuffers",
    "fsspec", "h11", "hf-xet", "httpcore", "httpx", "idna", "packaging", "protobuf",
    "pyyaml", "typing-extensions", "requests", "charset-normalizer", "urllib3",
)


def lock_entries():
    """name -> (spec line, marker, hash lines) exactly as the lock writes them."""
    entries, current = {}, None
    for raw in LOCK.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if not raw.startswith((" ", "\t")) and "==" in line:
            spec = line.split(" ; ", 1)[0]
            name, _, version = spec.partition("==")
            version = version.strip().removesuffix(CONT).strip()
            marker = line.split(" ; ", 1)[1].strip().removesuffix(CONT).strip() if " ; " in line else ""
            current = name.strip().lower()
            entries[current] = (f"{current}=={version.strip()}", marker.strip(), [])
        elif line.startswith("--hash=") and current:
            entries[current][2].append(line)
    return entries


def derive_asr_requirements(destination=Path("/tmp/requirements-asr.txt")):
    entries = lock_entries()
    missing = [name for name in ASR_CLOSURE if name not in entries]
    if missing:
        raise RuntimeError("Lock lacks ASR dependency: " + ", ".join(missing))
    lines = ["# Derived line-for-line from requirements.lock; ASR closure only. Do not edit."]
    for name in ASR_CLOSURE:
        spec, marker, hashes = entries[name]
        if not hashes:
            raise RuntimeError("Lock entry has no hashes: " + name)
        lines.append(spec + (f" ; {marker}" if marker else "") + " " + CONT)
        lines.extend("    " + item + ((" " + CONT) if index < len(hashes) - 1 else "")
                     for index, item in enumerate(hashes))
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    write("asr-requirements.json", {"destination": str(destination), "packages": list(ASR_CLOSURE),
                                    "source_lock_sha256": digest(LOCK), "pins_verbatim": True})
    return {"packages": list(ASR_CLOSURE), "destination": str(destination)}


def write(name, data):
    (PROVENANCE / name).write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def apt_sources():
    if platform.machine() != "aarch64" or sys.platform != "linux":
        raise RuntimeError("Candidate requires linux/arm64")
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    codename = release.get("VERSION_CODENAME", "").strip('"')
    if codename not in {"bookworm", "trixie"}:
        raise RuntimeError("Unsupported immutable candidate distribution")
    sources = Path("/etc/apt/sources.list.d")
    for path in sources.iterdir():
        if path.suffix in {".sources", ".list"}:
            path.unlink()
    Path("/etc/apt/sources.list").write_text("", encoding="ascii")
    source = (
        f"deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] "
        f"https://snapshot.debian.org/archive/debian/{SNAPSHOT}/ {codename} main\n"
        f"deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] "
        f"https://snapshot.debian.org/archive/debian/{SNAPSHOT}/ {codename}-updates main\n"
        f"deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] "
        f"https://snapshot.debian.org/archive/debian-security/{SNAPSHOT}/ {codename}-security main\n"
    )
    (sources / "snapshot.list").write_text(source, encoding="ascii")
    # Historical metadata expires; this disables only expiry, never signatures.
    Path("/etc/apt/apt.conf.d/99-media-snapshot").write_text(
        'Acquire::Check-Valid-Until "false";\nAcquire::AllowInsecureRepositories "false";\n'
        'Acquire::AllowDowngradeToInsecureRepositories "false";\nAPT::Get::AllowUnauthenticated "false";\n',
        encoding="ascii")
    write("apt-sources.json", {"snapshot": SNAPSHOT, "codename": codename, "sources": source,
                               "signatures_required": True,
                               "keyring_sha256": digest(Path("/usr/share/keyrings/debian-archive-keyring.gpg"))})


def apt_record():
    fingerprints = {path.name: digest(path) for path in sorted(Path("/var/lib/apt/lists").iterdir()) if path.is_file()}
    if not any(name.endswith("InRelease") for name in fingerprints):
        raise RuntimeError("Missing signed APT metadata")
    packages = subprocess.check_output(["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Architecture}\n"], text=True)
    write("apt-packages.json", {"packages": packages.splitlines(), "index_sha256": fingerprints})


def installed_python():
    return sorted({(d.metadata["Name"], d.version) for d in importlib.metadata.distributions()})


def assets():
    context = json.loads((PROVENANCE / "context-manifest.json").read_text())
    sources = {name: sha for name, sha in context["sources"].items() if name.startswith("plugins/")}
    worker_sources = {Path(name).name: sha for name, sha in context["sources"].items()
                      if name.startswith("worker/")}
    verify_sources({"sources": sources})
    verify_sources({"sources": worker_sources}, WORKER)
    python = installed_python()
    if any(name.lower().replace("_", "-") in {"torch", "crisperwhisper"} for name, _ in python):
        raise RuntimeError("Disallowed transcription dependency")
    sys.path.insert(0, str(ENGINE / "plugins/ai-editor/lib"))
    from ai_editor import models
    if models.WHISPER["small"] != (MODEL_COMMIT, MODEL_HASHES):
        raise RuntimeError("Original model pins changed")
    for name, sha in MODEL_HASHES.items():
        url, want = models.PINS[f"faster-whisper-small/{name}"]
        if want != sha or f"/resolve/{MODEL_COMMIT}/{name}" not in url:
            raise RuntimeError("Original model download pins changed")
    models.DIR = MODEL.parent
    models.whisper("small", check=True, hook=lambda *args: None)
    verify_models()
    remotion = ENGINE / "plugins/ai-editor/remotion"
    package = json.loads((remotion / "package.json").read_text())
    for name in package["dependencies"]:
        if name == "remotion" or name.startswith("@remotion/"):
            version = json.loads((remotion / "node_modules" / name / "package.json").read_text())["version"]
            if version != REMOTION_VERSION:
                raise RuntimeError("Wrong installed Remotion version")
    npm = subprocess.check_output(["npm", "ls", "--all", "--json"], cwd=remotion, text=True)
    write("npm-installed.json", json.loads(npm))
    versions = {
        "python": platform.python_version(),
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "npm": subprocess.check_output(["npm", "--version"], text=True).strip(),
        "remotion": REMOTION_VERSION,
        "faster_whisper": importlib.metadata.version("faster-whisper"),
        "ctranslate2": importlib.metadata.version("ctranslate2"),
    }
    tools = {}
    for name, command in {"chromium": ["chromium", "--version"], "ffmpeg": ["ffmpeg", "-version"],
                          "ffprobe": ["ffprobe", "-version"]}.items():
        tools[name] = subprocess.check_output(command, text=True).splitlines()[0]
    write("tool-versions.json", tools)
    # Bare version numbers only: the allowlisted public summary can then attest them.
    for name in ("chromium", "ffmpeg"):
        found = re.search(r"\d+(?:\.\d+){1,3}", tools[name])
        versions[name] = found.group(0) if found else "unavailable"
    # This manifest is public setup provenance only. No job data ever enters it.
    write("manifest.json", {
        "schema": 1, "revision": context["revision"], "sources": sources, "worker_sources": worker_sources,
        "model_commit": MODEL_COMMIT, "model_hashes": MODEL_HASHES, "versions": versions,
        "python_installed": python, "snapshot": SNAPSHOT,
        "bases": {"python": PYTHON_BASE, "node": NODE_BASE},
        "provenance_files": {name: digest(PROVENANCE / name) for name in (
            "context-manifest.json", "apt-sources.json", "apt-packages.json", "pip-install.json",
            "npm-installed.json", "tool-versions.json", "asr-requirements.json")},
    })


if __name__ == "__main__":
    {"apt-sources": apt_sources, "apt-record": apt_record, "asr-requirements": derive_asr_requirements,
     "assets": assets}[sys.argv[1]]()
