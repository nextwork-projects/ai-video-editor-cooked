#!/usr/bin/env python3
"""Make an exclusive private tar from a fixed Git-source allowlist and spike code.

No directory walk, media, working-tree engine changes, home, secrets, or Git history.
"""
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

from common import digest, private_directory, private_open

ROOT = Path(__file__).resolve().parents[3]
SPIKE = "hosted/spikes/media_worker"
GIT_SOURCES = (
    "plugins/ai-editor/requirements/requirements.lock",
    "plugins/ai-editor/remotion/package.json",
    "plugins/ai-editor/remotion/package-lock.json",
    "plugins/ai-editor/lib/ai_editor/__init__.py",
    "plugins/ai-editor/lib/ai_editor/keys.py",
    "plugins/ai-editor/lib/ai_editor/models.py",
    "plugins/ai-editor/lib/ai_editor/net.py",
    "plugins/ai-editor/lib/ai_editor/progress.py",
    "plugins/ai-editor/skills/cut/scripts/transcribe.py",
    "plugins/ai-editor/skills/cut/scripts/build_timeline.py",
    "plugins/ai-editor/skills/cut/scripts/textnorm.py",
)
SPIKE_SOURCES = ("Dockerfile", "common.py", "provision.py", "worker.py",
                 "transcribe_task.py", "render-smoke.mjs", "synthetic.jsx")


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], stderr=subprocess.DEVNULL)


def create(destination):
    import hashlib
    destination = destination.resolve()
    if destination.is_relative_to(ROOT):
        raise ValueError("Build context must be outside the repository")
    private_directory(destination.parent)
    revision = git("rev-parse", "HEAD").decode("ascii").strip()
    blobs = {name: git("show", f"{revision}:{name}") for name in GIT_SOURCES}
    from_git = set(blobs)
    for name in SPIKE_SOURCES:
        path = ROOT / SPIKE / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing spike source")
        # worker/<name>: the image copies this subtree, so tooling and tests cannot ship.
        blobs[f"worker/{name}"] = path.read_bytes()
    dirty = bool(git("status", "--porcelain", "--", SPIKE).strip())
    manifest = {"revision": revision, "worktree_dirty": dirty, "sources": {
        name: hashlib.sha256(value).hexdigest() for name, value in blobs.items()},
        "from_git": sorted(from_git)}
    blobs["context-manifest.json"] = json.dumps(manifest, sort_keys=True).encode("utf-8")
    with private_open(destination) as output, tarfile.open(fileobj=output, mode="w") as archive:
        for name, data in sorted(blobs.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            archive.addfile(info, io.BytesIO(data))
    # Context contains public source only; do not print destinations or fingerprints.
    return {"status": "ok", "file_count": len(blobs), "allowlisted_context": True}


def main():
    os.umask(0o077)
    try:
        if len(sys.argv) != 2:
            raise ValueError("One destination required")
        report = create(Path(sys.argv[1]))
    except Exception:
        report = {"status": "error", "code": "E_CONTEXT"}
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
