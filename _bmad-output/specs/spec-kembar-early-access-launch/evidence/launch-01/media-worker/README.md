# LAUNCH-01 media-worker candidate: measured evidence

Date: 2026-11-22. Local Docker Desktop, Linux arm64. Every number below comes
from `runs.json`, written by `run_candidate.py` during one sequence of runs
against the image named in `image.json`. Nothing here contains customer media,
a transcript, a prompt, a host path or an account.

## Candidate identity

| Item | Value |
|---|---|
| Local tag | `kembar-media-worker:candidate` (never pushed) |
| Image ID | `sha256:54e013fa249e2b4a8f66a40e47ff7c148ac804973fe5bbde7e21c2bbd6fe3739` |
| Size | 3,715,596,145 bytes (3,543.5 MiB) |
| Platform | linux/arm64 |
| Engine revision | `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263` |
| Python base | `python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df` |
| Node base | `node@sha256:e9f565d32859f0cbfb52125eafe8be39390f24dac302dc3cdf566e8ba3ab21ee` |
| Debian snapshot | `20261120T000000Z` |
| Python / Node / npm | 3.12.16 / v22.23.5 / 10.9.9 |
| Remotion / ctranslate2 / faster-whisper | 4.0.530 / 4.8.2 / 1.2.1 |
| Chromium / FFmpeg | 156.0.8078.79 / 5.1.9 |
| Model | original pinned `small`, commit `536b0662742c02347bc0e980a01041f333bce120` |

`image.json` also carries the 11 engine source hashes, the 7 worker source hashes,
the four model file hashes, the 27 installed Python distributions and hashes of
the apt/pip/npm/tool/requirements records. Its `worker_sources` equal the files in
`hosted/spikes/media_worker/`, which the run recorded as
`worker_sources_match_worktree: true`; only the seven runtime files are in the
image, so tests and tooling cannot ship.

## Measured runs

| Mode | Exit | Time | Result |
|---|---|---|---|
| `probe` | 0 | 0.65 s | ok; sandbox, provenance, exact file trees and model verified |
| `render-smoke` | 0 | 6.54 s | ok; real Remotion + Chromium render, validated and fully decoded |
| `asr` run 1 | 0 | 16.46 s | ok; 202 tokens validated (171 words, 31 spacing, 0 events) |
| `asr` run 2, fresh container | 0 | 15.84 s | ok; identical counts |
| Tampered expected digest | 1 | 0.48 s | `E_SOURCE`, no token artifact |
| Declared bytes above 2,000,000,000 | 1 | 0.39 s | `E_CONFIG`, no token artifact |
| Raw input absent | 1 | 0.40 s | `E_SOURCE`, no token artifact |

Each run's `stdout_was_single_json_line` is true: one allowlisted JSON line, with
status, mode, booleans, counts and version strings only.

Resource bounds are attested from `docker inspect` on each created container,
not merely declared: memory 6,442,450,944 bytes with swap pinned to the same
value, 4 CPUs (`nano_cpus` 4,000,000,000), 512 PIDs, 256 MiB `/dev/shm`, network
`none`, read-only root, all capabilities dropped, `no-new-privileges`, and
`--user` equal to the host uid. Every recorded `oom_killed` is false and every
container was removed by its own run label.

## Privacy evidence

- The successful `asr` log is 74 bytes on 2 lines (engine and model line only);
  the render log is 131 bytes on 1 line. Child stdout and stderr are redirected to
  that private file, never inherited.
- `ffprobe` output is projected before it is stored: streams keep codec, size,
  rate and duration fields, and the format keeps only container name and duration.
  Container tags (title, device, creation time, GPS) and paths are dropped.
- Output artifacts are `0600` in a `0700` directory the worker created. A rejected
  transcript is unlinked before the worker reports `E_TOKENS`, so a failed job
  cannot leave words behind.
- `engine_transcript_cache_created` is false for both ASR runs: calling the engine
  function directly bypasses the CLI's plaintext transcript cache.
- The transcript existed only in the private job directory; both job directories
  were deleted after counts were recorded, and the directory now contains only
  `report.json`. The fixture digest is not committed.
- Docker Desktop bind mounts do not enforce POSIX modes (a non-root process could
  write into a root-owned `0700` directory), so modes are checked on directories
  the worker created, and the host job directory itself stays `0700`.

## One deliberate deviation

The image installs the **ASR closure** of `requirements.lock`, not every line. The
full lock fails to install because its OCR branch ships
`antlr4-python3-runtime` as an sdist, which needs a build backend this runtime
image deliberately does not carry. `provision.py asr-requirements` derives
`/tmp/requirements-asr.txt` from the same lock at build time: 26 pinned
distributions with every `name==version` and `--hash` copied verbatim, failing if a
pin is missing. The lock file is untouched.

## Still not qualified

Hosted cut review and approval, style planning, a real styled preview, master
render or allowance accounting, browser upload of a genuinely valid 2 GB file,
durable queue/database, commercial model and runtime terms, production sizing and
per-operation cost, and the owner's editorial acceptance. Only footage was
supplied: no reference set, so no style analysis ran and the caption/pacing
instructions remain unevaluated. Nothing here closes LAUNCH-01.

`node-image.json` records the Node base image pulled for the build and
`node-image-pull.txt` its pull log; `image.json` supersedes any earlier record.

Reproduce with `run_candidate.py` in this folder and the build steps in
`hosted/spikes/media_worker/README.md`. The runner takes the raw path from
`RAWKEMBAR_RAW`, mints a random opaque fixture id, and never records a host path.
