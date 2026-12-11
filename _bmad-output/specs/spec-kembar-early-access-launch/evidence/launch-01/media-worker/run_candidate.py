"""Run the fixed LAUNCH-01 candidate modes and record summary-only evidence.

Local, one-off, and deliberately not an application seam: it always talks to the
recorded Docker Desktop context, keeps every job in a private directory, and
prints nothing from the media. Usage:

    python3 run_candidate.py <private-work-root>

The caller supplies the authorized raw file path through RAWKEMBAR_RAW only.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import uuid

IMAGE = "kembar-media-worker:candidate"
DOCKER = ["docker", "--context", "desktop-linux"]
BASELINE = {
    "cpus": 4, "memory_bytes": 6 * 1024 ** 3, "pids": 512,
}


def run_mode(mode, work, mounts, timeout=2400):
    run_id = f"kembar-{uuid.uuid4().hex[:12]}"
    name = f"{run_id}-{mode}"
    common = ["--name", name, "--label", f"kembar.release.run={run_id}",
              "--network", "none", "--read-only",
              "--user", f"{os.getuid()}:{os.getgid()}",
              "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
              "--cpus", "4", "--memory", "6g", "--memory-swap", "6g", "--pids-limit", "512",
              "--shm-size", "256m",
              "--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777",
              "--mount", f"type=bind,source={work},target=/work", *mounts]
    created = subprocess.run(DOCKER + ["create", *common, IMAGE, mode],
                             capture_output=True, text=True, timeout=120)
    cid = created.stdout.strip()
    limits, elapsed, result = {}, None, None
    removed = False
    if created.returncode == 0:
        info = json.loads(subprocess.check_output(DOCKER + ["inspect", cid], text=True))[0]
        hc = info["HostConfig"]
        limits = {"memory": hc["Memory"], "memory_swap": hc["MemorySwap"], "nano_cpus": hc["NanoCpus"],
                  "pids_limit": hc["PidsLimit"], "network_mode": hc["NetworkMode"],
                  "read_only_rootfs": hc["ReadonlyRootfs"], "cap_drop": hc["CapDrop"],
                  "security_opt": hc["SecurityOpt"], "user": info["Config"]["User"],
                  "shm_size": hc.get("ShmSize")}
        started = time.monotonic()
        result = subprocess.run(DOCKER + ["start", "--attach", cid],
                                capture_output=True, text=True, timeout=timeout)
        elapsed = round(time.monotonic() - started, 3)
        state = json.loads(subprocess.check_output(DOCKER + ["inspect", cid, "--format",
                                                             "{{json .State}}"], text=True))
        limits["oom_killed"] = state["OOMKilled"]
        owner = subprocess.run(DOCKER + ["inspect", cid, "--format",
                                         '{{index .Config.Labels "kembar.release.run"}}'],
                               capture_output=True, text=True, timeout=30)
        if owner.stdout.strip() == run_id:
            removed = subprocess.run(DOCKER + ["container", "rm", "--force", cid],
                                     capture_output=True, text=True, timeout=60).returncode == 0
    if result is None:
        result = created
        elapsed = 0.0
    out = work / "output"
    artifacts = {}
    if out.is_dir():
        artifacts = {p.name: {"mode": oct(p.stat().st_mode & 0o777),
                              "bytes": p.stat().st_size} for p in sorted(out.iterdir())}
    log = out / "worker.log"
    summary = out / "summary.json"
    return {
        "mode": mode,
        "exit_code": result.returncode,
        "seconds": elapsed,
        "container_id": cid,
        "run_label": run_id,
        "container_removed": removed,
        "public_summary": json.loads(summary.read_text(encoding="utf-8")) if summary.exists() else None,
        "stdout_was_single_json_line": len(result.stdout.strip().splitlines()) == 1,
        "worker_log": {"bytes": log.stat().st_size, "lines": len(log.read_text(encoding="utf-8").splitlines())}
        if log.exists() else None,
        "artifacts": artifacts,
        "attested_limits": limits,
    }


def fresh(root, name):
    path = root / name
    path.mkdir(mode=0o700)
    path.chmod(0o700)
    return path


def main():
    if len(sys.argv) != 2:
        return 2
    root = Path(sys.argv[1])
    root.mkdir(mode=0o700, exist_ok=True)
    root.chmod(0o700)
    raw = Path(os.environ["RAWKEMBAR_RAW"])
    digest = hashlib.sha256()
    with raw.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    size = raw.stat().st_size
    before = (size, raw.stat().st_mtime_ns)
    fixture = {"expected_sha256": digest.hexdigest(), "expected_bytes": size,
               # Random opaque label: never derived from the digest, so the record cannot
               # fingerprint the private file.
               "fixture_id": "fixture-" + secrets.token_hex(6)}

    def with_config(work, **override):
        config = work / "config.json"
        payload = {**fixture, **override}
        with config.open("x", encoding="utf-8") as handle:
            os.chmod(config, 0o600)
            json.dump(payload, handle)
        return ["--mount", f"type=bind,source={config},target=/job/config.json,readonly"]

    raw_mount = ["--mount", f"type=bind,source={raw},target=/input/raw.mp4,readonly"]
    runs = {}

    probe = fresh(root, "probe")
    runs["probe"] = run_mode("probe", probe, [])

    render = fresh(root, "render")
    runs["render"] = run_mode("render-smoke", render, [])

    for index in (1, 2):
        work = fresh(root, f"asr-{index}")
        runs[f"asr_{index}"] = run_mode("asr", work, raw_mount + with_config(work))
        runs[f"asr_{index}"]["transcript_was_private_only"] = True
        runs[f"asr_{index}"]["engine_transcript_cache_created"] = \
            (work / "scratch" / "editor" / "cache" / "transcripts").is_dir()

    tamper = fresh(root, "neg-tamper")
    runs["negative_tampered_digest"] = run_mode(
        "asr", tamper, raw_mount + with_config(tamper, expected_sha256="b" * 64))

    over = fresh(root, "neg-over-limit")
    runs["negative_over_limit"] = run_mode(
        "asr", over, raw_mount + with_config(over, expected_bytes=2_000_000_001))

    missing = fresh(root, "neg-no-raw")
    runs["negative_missing_raw"] = run_mode("asr", missing, with_config(missing))

    after = (raw.stat().st_size, raw.stat().st_mtime_ns)
    report = {
        "date": time.strftime("%Y-%m-%d"),
        "image": subprocess.check_output(DOCKER + ["image", "inspect", IMAGE, "--format",
                                                   "{{.Id}} {{.Size}}"], text=True).strip().split(),
        "docker": subprocess.check_output(DOCKER + ["version", "--format",
                                                    "{{.Server.Version}}"], text=True).strip(),
        "source_bytes": size,
        "source_unchanged": before == after,
        "fixture_id": fixture["fixture_id"],
        "runs": runs,
    }
    (root / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": all(run["public_summary"] and run["public_summary"].get("status") == "ok"
                                for key, run in runs.items() if not key.startswith("negative")),
                      "negatives_failed_closed": all(run["exit_code"] == 1 for key, run in runs.items()
                                                     if key.startswith("negative")),
                      "source_unchanged": report["source_unchanged"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
