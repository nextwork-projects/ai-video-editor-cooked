---
title: 'LAUNCH-01 pinned local media runtime and private offline ASR'
type: 'chore'
created: '2026-11-22'
status: 'done'
route: 'dispatch'
baseline_commit: 'b3f1f3192f89847efe1fdc5ed0aa3634b67cd263'
review_loop_iteration: 0
context:
  - '{project-root}/AGENTS.md'
  - '{project-root}/plugins/ai-editor/PRINCIPLES.md'
  - '{project-root}/plugins/ai-editor/skills/cut/SKILL.md'
---

<frozen-after-approval reason="authorized LAUNCH-01 continuation; owner confirmed local raw fixture">

## Intent

Qualify a pinned local Docker media-runtime candidate using unchanged engine
transcription and a synthetic renderer smoke. The owner supplied one raw fixture
and expressly authorized local testing. Build dependency/model assets before
mounting media, then exercise two fresh offline workers. References are absent;
caption/pacing instructions do not authorize reference copying or saved learning.

## Boundaries & Constraints

- Local Docker Desktop only: explicit desktop-linux builder, docker driver and
  local Unix endpoint. No cloud, paid providers, push/deploy/payment or commit.
  Preserve prior work and all adopted engine/product policies.
- Never put customer media, names, paths, hashes, words, prompts or logs in Git,
  build context, routine output, agent messages or external services. Parent
  alone handles the private source mapping. All ASR artifacts/logs stay outside
  Git in owner-private directories/files (0700/0600). Original input is read-only.
- Job network is none, home/cache/scratch fresh, no inherited credentials/home,
  non-root, all capabilities dropped, no-new-privileges and bounded resources.
  Model packages/downloads are public setup assets, never customer-data calls.
- Use the original hash-locked Python/npm dependencies and Remotion 4.0.530.
  Candidate bases: Python digest 935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
  and Node digest e9f565d32859f0cbfb52125eafe8be39390f24dac302dc3cdf566e8ba3ab21ee,
  both linux/arm64. Freeze Debian dependencies through snapshot 20261120T000000Z;
  preserve apt signature checks and source/package fingerprints.
- Explicit faster-whisper CPU/int8 only; original small-model commit
  536b0662742c02347bc0e980a01041f333bce120 and all four models.py hashes verified
  during provisioning and each ASR run. No Crisper/Torch/Scribe/automatic backend.
  Call existing transcribe.transcribe() directly with lang=None for this diagnostic;
  preserve inference/recheck settings and bypass CLI key lookup/plaintext cache.
  This does not add a product language-detection commitment.
- No human-footage cut/style/master progression, reference matching or quota use.
  Synthetic render only: one second, 1080x1920 H264 MP4, no external assets/fonts,
  using installed Chromium and pinned Remotion APIs. It is not engine-edit parity
  or an approved master. Production rights and full LAUNCH-01 stay unqualified.

## I/O & Edge-Case Matrix

| State | Expected behavior |
| --- | --- |
| Valid fixed model/source and raw input | Original engine writes private timed words; stdout contains only an allowlisted technical summary. |
| Changed/missing model, bad source hash/size, invalid timing schema | Fail closed with fixed public error codes; detailed errors stay private. No fallback or source mutation. |
| Child prints speech or fails | Both OS stdout/stderr captured to a private file; no text forwarded to public report. |
| Synthetic render | Actual local Remotion/Chromium MP4, then full decode/format validation; no customer media is referenced. |

</frozen-after-approval>

## Code Map

- `plugins/ai-editor/requirements/requirements.lock`: complete original wheel hashes/markers; do not edit or upgrade.
- `plugins/ai-editor/remotion/package*.json`: original locked dependencies; npm ci --ignore-scripts, no audit/fund.
- `plugins/ai-editor/lib/ai_editor/models.py`: small-model PINS and verified fetch; use a no-op progress hook during setup.
- `plugins/ai-editor/skills/cut/scripts/transcribe.py:150,440`: native CPU/int8/VAD/recheck function; CLI defaults to English and auto-provider/cache, so use the explicit function wrapper.
- `hosted/spikes/media_worker/`: new isolated prototype only, no production adapters.
- Existing release folder: parent-owned intake/evidence/checkpoint; fixture ID fixture-e977ade79cec has passed host decode, role raw_footage, reference count zero. Private mapping is never needed by the implementation agent.

## Tasks & Acceptance

- [x] Add Dockerfile plus provisioning helper: immutable bases/snapshot; original Python lock; Node/npm/Remotion lock and Chromium/FFmpeg/fonts; provision/verify small model, dependency/source/model manifest. Context contains only selected Git source and new spike code, never media/secret/home data.
- [x] Add worker.py and private transcribe_task.py: fixed probe/asr/render-smoke modes, /input/raw.mp4 read-only, /output private, /job/config.json with opaque fixture/expected digest/size. Reuse the inclusive 2,000,000,000-byte boundary. Capture child output at OS descriptors. Validate finite in-range word/spacing/event tokens without changing text/times; output only counts/status/version/provenance booleans.
- [x] Add render-smoke.mjs and a fixed synthetic composition: no network assets, bounded concurrency, Chromium executable explicit, temporary bundle/cache outside read-only source; validate the resulting MP4. No real input or transcript is used.
- [x] Add stdlib tests for integrity failures, malformed tokens and stdout privacy; register in tests/demos.sh. README states exact boundaries and commands. Parent performs image build, private jobs, measurement, verification and SESSION-LOG updates.

Acceptance: Given immutable dependencies and the authorized private mapping, two
fresh offline workers must produce validated private ASR artifacts and a playable
synthetic clip; reports never contain source text/paths. Given invalid inputs or
child output, tests must demonstrate rejection/privacy. Missing prerequisites
remain explicit blockers rather than substituted host caches or green claims.

## Implementation Notes

- Implementation delegation owns only hosted/spikes/media_worker and one new test
  registration line, preserving the existing demos edit. No Docker/build/model
  fetch, customer files/home, private logs/transcripts or public research by that
  agent. Parent owns local build/job execution and evidence. No routine approval
  pause is needed under the existing user authorization.
- Production stack/terms, references, editorial judgment, cut/edit approval,
  full engine render parity and browser/private-storage 2 GB qualification remain
  open. No external AI receives media or transcripts.

- Built and ran locally. Three defects found by running, not by review: Docker
  Desktop bind mounts do not enforce POSIX modes (so results are created by the
  worker itself on a job directory and only those modes are checked); Remotion
  emitted `yuvj420p`; and `faster-whisper` returns `numpy.float64`, which the
  first validator wrongly rejected because it used `type() is float`. Each is
  fixed and covered, and the renderer now takes its paths from the environment
  instead of the old hard-coded `/scratch/job`.
- The full Python lock could not be installed: the OCR branch needs an sdist build
  backend. The image installs the ASR closure derived from that same lock with
  every pin and hash copied verbatim (26 distributions); the lock itself is
  untouched. This is recorded in the spike README and evidence.
- Measured locally: probe ok, synthetic 1080x1920 clip rendered and decoded, two
  fresh ASR containers each validated 202 tokens (171 words) in ~17 s on the
  authorized footage, and three negative cases failed closed with no token
  artifact. No speech text, path or fixture digest entered the repository.
- Still unqualified: hosted cut/style/master flow, browser 2 GB upload, durability,
  commercial terms, production sizing/cost, reference analysis and owner quality
  acceptance. This spec's done state is only the bounded candidate.

## Review Triage Log

| Finding | Verdict | Evidence and disposition |
| --- | --- | --- |
| ffprobe artifact could keep container tags (GPS, device, title) and paths | medium | Real: the raw probe JSON was written whole. Fixed by projecting it (format name/duration, per-stream codec/size/rate fields) and writing only the projection; the raw file lives in scratch and is unlinked. Re-ran and inspected the projection: keys are `format`/`streams` only. |
| A rejected transcript survived an `E_TOKENS` failure | high | Real: the child wrote `words.raw.json` before the parent validated. The worker now unlinks it on validator failure, so a failed job leaves no words. |
| Host job paths embedded in evidence | medium | Real violation of the frozen constraint. Regenerated `runs.json` from a runner that never records host paths; only container IDs, labels, counts and modes remain. |
| Scratch actually on the host job directory, described as tmpfs | medium | Real ambiguity. Evidence now states that `/work/scratch` lives on the `0700` job directory and is deleted with it; `/tmp` is the tmpfs. |
| Claim about an engine transcript cache, untested | low | Real. Replaced with the measured fact: `engine_transcript_cache_created` is false for both ASR runs, because the worker calls the engine function directly. |
| Exact-tree provenance not asserted; whole spike/plugins tree could ship | medium | Real. The build context now lays runtime files under `worker/`, the image copies only that, and `verify_tree` requires the exact file set (ignoring installed `node_modules`) for both `/opt/engine` and `/opt/worker`. |
| `asr-requirements.json` missing from the integrity record | low | Real. Added to `provenance_files`. |
| `public_report` re-imported `common` on the one path that must not fail | low | Real. Uses the module-level `ERRORS` now. |
| Evidence claimed hashes/versions that were not committed | medium | Real. `image.json` now carries the engine, worker and model hashes plus installed distributions; `worker_sources_match_worktree` ties the image to the files in Git. |
| MiB vs MB, and render/log numbers absent from the record | medium | Real. Units corrected; the runner now records per-run seconds, log bytes/lines, artifact modes, single-line stdout and attested limits. |
| Resource limits declared but not attested | medium | Real. The runner creates, inspects, then starts each container, and records memory, swap, nano_cpus, pids, shm, user, network, caps, security options and `oom_killed` from `docker inspect`. |
| Negative cases recorded without their other fields | low | Real. Full public summaries are retained for every case. |
| Probe could not attest tool presence | low | Real. `provision.py` now puts bare Chromium and FFmpeg versions into the allowlisted `versions` map; the recorded probe reports `chromium 156.0.8078.79` and `ffmpeg 5.1.9`. |
| Build prerequisites (0700 parent, 0600 config) undocumented | low | Real. Both are now stated in the README, with `--shm-size` and the no-swap pin. |
| Chromium runs without its SUID sandbox under dropped capabilities | low | Real and inherent to the isolation. Documented, plus the `/dev/shm` requirement; it must be revisited before real-footage renders. |
| Context mixes Git revision with a possibly dirty worktree | low | Real. The manifest records `worktree_dirty`, and the README says so. |
| Middle sections of the evidence still named the earlier image/claims | medium | Real during the rewrite. `image.json`, `runs.json` and the evidence README were regenerated from the final image, and the superseded records were deleted. |

## Verification

- `python -m unittest discover -s hosted/spikes/media_worker -p 'test_*.py' -v`
- `bash -n tests/demos.sh`; unchanged baseline plugin findings; scoped whitespace.
- Parent: local pinned build, two clean bounded offline jobs; source/model/private
  artifact checks, actual synthetic MP4 decode, source unchanged, owned cleanup.
- Final measured run on image `sha256:54e013fa...`: probe 0.67 s, synthetic render
  6.67 s (1080x1920, 30 fps, 30 frames, 1.000 s, H264, full decode clean), two ASR
  containers at 16.24 s and 16.19 s with 202 validated tokens each, and three
  negative cases failing closed. Transcript-bearing directories were deleted after
  counts were recorded.
