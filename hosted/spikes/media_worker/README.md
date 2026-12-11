# LAUNCH-01 media-worker candidate

A local, throwaway candidate for the hosted media worker. It exists to answer one
question with evidence: can the unchanged engine transcribe real footage offline
and render a clip, on a pinned Linux/ARM64 image, without sending anything out?

It is **not** the hosted application, a production adapter, or an approved media
policy. Nothing here is imported by the editor at runtime, and no media, model
cache, key or home directory may enter the build context.

## What it proves, and what it does not

Proves, when the recorded jobs pass: the original hash-locked Python and npm
dependencies install on the pinned image; the original pinned `small` Whisper
model transcribes authorized footage offline; the output validates against the
engine's own token contract; and Remotion 4.0.530 renders a synthetic vertical
clip through the image's Chromium.

Does not prove: that a hosted cut, style or master equals a local one; reference
analysis; editorial quality; browser upload; durability or quotas. Those stay in
LAUNCH-01/02 and later packages.

## Files

| File | Role |
|---|---|
| `prepare_context.py` | Builds a private tar from a fixed Git allowlist plus this folder. Refuses a destination inside the repository. |
| `Dockerfile` | Pinned Python and Node bases, Debian snapshot, original locks, model and provenance manifests. |
| `provision.py` | Build-time public provisioning and provenance: apt snapshot, pip report, npm tree, model pins. |
| `common.py` | Fixed contracts: inclusive 2,000,000,000-byte input check, token validation, private artifacts, sandbox checks. |
| `worker.py` | Fixed modes `probe`, `asr`, `render-smoke`. Only an allowlisted JSON line leaves the process. |
| `transcribe_task.py` | Calls the unchanged engine function directly; no CLI provider lookup and no plaintext transcript cache. |
| `render-smoke.mjs`, `synthetic.jsx` | One second, 1080x1920, 30 fps synthetic clip. No customer media, assets or fonts. |
| `test_media_worker.py` | Stdlib contracts for the validation and privacy boundaries. |

## Build

The build needs only public sources and the working tree:

```sh
mkdir -p /path/to/private && chmod 700 /path/to/private   # must exist, 0700, owned by you
python3 hosted/spikes/media_worker/prepare_context.py /path/to/private/context.tar
docker --context desktop-linux build --platform linux/arm64 \
  -f worker/Dockerfile \
  -t kembar-media-worker:candidate - < /path/to/private/context.tar
```

The tar lays the seven runtime files out under `worker/`, which is all the image
copies; tests, this README and `prepare_context.py` stay out. It refuses an
existing destination, so use a fresh path for each build. Its manifest records the
engine revision from Git, the worker bytes from the working tree, and
`worktree_dirty`, because those two sources can differ. An interrupted first
build can also fail on a transient `npm ci` network reset; rebuilding is enough.

The context tar is private (`0600`, outside the repository) and holds public
source only. No lockfile is edited and no dependency is upgraded.

The image installs the **ASR closure** of `requirements.lock`, not the whole lock:
the OCR/YouTube branch ships an sdist that needs a compiler the runtime image does
not carry. `provision.py asr-requirements` derives `/tmp/requirements-asr.txt` from
the lock at build time, copying every `name==version` and every `--hash` verbatim,
and failing if a pin is missing. Measured: 26 pinned distributions.

## Run

Run one of the fixed modes with the customer media mounted read-only, a private
output directory, and no network:

```sh
docker --context desktop-linux run --rm \
  --network none --read-only --user "$(id -u):$(id -g)" \
  --cap-drop ALL --security-opt no-new-privileges:true \
  --cpus 4 --memory 6g --memory-swap 6g --pids-limit 512 --shm-size 256m \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777 \
  --mount type=bind,source=/private/job,target=/work \
  --mount type=bind,source=/private/job/raw.mp4,target=/input/raw.mp4,readonly \
  --mount type=bind,source=/private/job/config.json,target=/job/config.json,readonly \
  kembar-media-worker:candidate asr
```

The worker creates `/work/output` and `/work/scratch` itself with mode `0700`, so
results land in `/private/job/output` on the host. Docker Desktop bind mounts do
not enforce POSIX modes (a non-root process can write into a root-owned `0700`
directory), so the mode and owner of every result are checked on directories this
process created, and the host keeps the job directory `0700` as the real boundary.

`probe` and `render-smoke` need neither `/input` nor `/job`. `config.json` carries
only `fixture_id` (opaque), `expected_sha256` and `expected_bytes`; it never
carries a filename, transcript or prompt, and it must be mode `0600` or the worker
returns `E_CONFIG`. Add `--shm-size 256m`: Chromium runs without its SUID sandbox
under `--cap-drop ALL`, and the default 64 MiB `/dev/shm` is only enough for one
concurrent frame.

The single line on stdout is a projection: status, a fixed error code, the mode,
booleans, counts and version strings. Speech, paths and child output go to
`/work/output/worker.log` (mode `0600`) and stay there. Delete the whole private job
directory when the evidence is no longer needed. `/work/scratch` lives on that
directory too, so the Remotion bundle and any temporary audio go with it; the
recorded runs left no engine transcript cache, because the worker calls the engine
function directly instead of the CLI that writes one.

## Rejected/parked by design

- Host model caches or a developer venv standing in for a cold worker.
- CrisperWhisper, Torch, Scribe or any automatic provider selection.
- Real customer media in a build context, a Git object, a public log or an agent
  message.
- Treating a synthetic render, a passing unit test or this README as release
  acceptance.

## Check

```sh
python3 -m unittest discover -s hosted/spikes/media_worker -p 'test_*.py' -v
```
