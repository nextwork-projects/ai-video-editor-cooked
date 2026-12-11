# Kembar release preparation session log

Latest status: LAUNCH-00's local baseline/diagnostic work is verified; overall
package acceptance remains open. LAUNCH-01 has started: Docker is available and
the local domain-core preflight passed; full media-worker/browser qualification
remains open. Entries below are chronological;
the first baseline checkpoint is historical. Read the final verified checkpoint
at the end before repeating any work.

## 2026-11-21: LAUNCH-00 baseline checkpoint

Package status at this checkpoint: **LAUNCH-00 in progress**. Baseline and
decision reconciliation are complete; diagnostic fixture tooling is being
implemented and must be independently verified before the final checkpoint.
**LAUNCH-01 has not started.**

### Version control and scope

- HEAD: `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263`.
- Branch: `feat/1-6-delete-project-preserve-render-usage`.
- Entry worktree: untracked `_bmad-output/specs/spec-kembar-early-access-launch/`
  and `docs/KEMBAR-LAUNCH.md`; no tracked modifications.
- Existing untracked work and the original release contract are preserved.
- New paths so far: implementation spec
  `_bmad-output/implementation-artifacts/spec-launch-00-release-evidence.md`,
  this session log, `LAUNCH-00-baseline.md`, and `evidence/launch-00/`.
- No commit, push, deploy, payment activation, new repository, cloud provisioning
  or production account/master use. No sprint-status change.

### Decisions and findings

- No D-01 through D-11 is fully closed. Existing confirmed policy remains;
  proposed learning/checkout deferrals and provider choices remain proposals.
- D-04 source discovery: both actual landing form locales point to Buttondown.
  Membership API/read access, real eligibility and mail delivery are unverified.
- D-02 resource check: local Docker CLI is present but its daemon is unreachable.
  No authorized staging worker/private-storage stack was established. Existing
  local editor dependencies do not establish fresh-worker portability.
- UI-01 through UI-14 dispositions are recorded for hosted implementation from
  LAUNCH-02 onward. Supplied lockups/favicon match the separate landing masters.
  No branding or local control was changed in engine/local clients.
- The separate landing checkout remained clean at
  `467a0742f55cead3119edbee8818306a45f49c49` after read-only inspection.

### Checks completed

Using the installed editor Python 3.12.15:

- Three hosted demos passed.
- 70 project/upload/validator contract tests passed.
- 10 required real-media tests passed with FFmpeg/ffprobe; no skip.
- Cut timeline and retake checks passed.
- Plugin check failed with 217 em-dash findings: 164 `.agents`, 31 `_bmad`,
  17 `_bmad-output`, 4 `.opencode`, 1 `brand`. No other category failed in that
  check. Existing findings are carried forward; repository CI is not green.

Commands, outcomes and complete logs:
[evidence/launch-00/results.json](evidence/launch-00/results.json).
Source hashes/assets: [inventory.json](evidence/launch-00/inventory.json).
Read-only local environment: [resources.json](evidence/launch-00/resources.json).
Decision sheet and limitations: [LAUNCH-00-baseline.md](LAUNCH-00-baseline.md).

### Remaining work and exact continuation

Finish the diagnostic fixture generator/tests, generate into a new private
directory outside git, independently verify properties/checksums and document
coverage in fixtures.md. Then append a final checkpoint with actual changed
paths and checks. Generated media must not enter git or become a claim of
representative human/editorial, commercial-rights or deployed-browser acceptance.

LAUNCH-01 needs a runnable, authorized isolated worker/storage/browser candidate.
The next first task after this package is to resolve that environment against
actual available resources; do not provision billable cloud resources or bypass
the spike by starting LAUNCH-02. Production commercial, retention, quality and
operating questions remain gated at their affected packages.

Unrun: fixture tooling verification at this checkpoint, full demos/smoke/golden,
actual transcription/cut/style/preview/master worker pipeline, browser upload of
valid exact 2 GB video, clean-worker retry, provider/model terms, email/payment
integration, durable DB/queue, production deploy, rendered hosted UI acceptance.

## 2026-11-21: Verified local implementation checkpoint

Current package status: **LAUNCH-00 local baseline and diagnostic tooling
verified; full package acceptance remains open** for representative authorized
human footage/reference intake and quality evaluator/criteria confirmation.
**LAUNCH-01 remains not started, blocked on a ready authorized isolated
worker/storage/browser environment and the relevant fixtures.** Do not interpret
completion of the small implementation spec as acceptance of LAUNCH-00 or 01.

### Implemented and verified

- Added standalone `tests/launch_fixtures.py` with `generate`/`verify`, original
  EN/ID scripts, valid/tone/no-audio/silent/invalid/truncated diagnostic roles,
  optional local system speech, SHA-256, actual decode/metadata/audio evidence,
  runtime/tool provenance and explicit rights/acceptance limits.
- It refuses existing output, symlinks and destinations inside Git; no model,
  credential, customer media or network service is used. The required pack works
  without a speech tool, recording unavailable/failed speech truthfully.
- Added `tests/test_launch_fixtures.py`: all **13 tests passed, none skipped**.
  Independent inspection caught 11 new text calls lacking explicit UTF-8;
  they were fixed and the suite rerun. Plugin findings stayed at baseline 217.
- Generated and independently reverified **11 files** including actual EN/ID
  system speech sources and portrait diagnostic MP4s. Checksums, full decode,
  metadata, silent/non-silent audio and coverage all agree. These are synthesis
  inputs/outputs, not ASR transcripts or human/editorial acceptance.
- The exact-byte-boundary and interrupted-stream tests also passed in a focused
  two-test rerun. Their full 70-test suite had already passed in the baseline.
- Rechecked current UI source and recorded a further dynamic title at
  `review.html:1291`, in addition to home polling. It must be replaced if the
  review behavior is adapted to the hosted client.

Private media directory (temporary, outside git):

```text
/private/var/folders/8y/c5tr4l3x2ds7l25n67tfv7mw0000gn/T/opencode/launch-00-fixtures-verified-9ddpuk6r/pack
```

Manifest SHA-256:
`44810cd1db8e9b7719cc058ed9536c195af1c943a45b5cea0838700588999c5c`.
The manifest/commands/provenance are copied into evidence; media is not.
The directory can be regenerated if temporary cleanup removes it.

### Actual session paths

All session additions are untracked; no tracked source changed at this checkpoint:

- `_bmad-output/implementation-artifacts/spec-launch-00-release-evidence.md`
- `tests/launch_fixtures.py`
- `tests/test_launch_fixtures.py`
- This release folder: `LAUNCH-00-baseline.md`, `fixtures.md`, `SESSION-LOG.md`
  and the new `evidence/launch-00/` records/logs.

Original untracked release files (`SPEC.md`, `START-HERE.md`, execution/UI/runbook
companions, `.memlog.md`) and `docs/KEMBAR-LAUNCH.md` remain prior work. Hashes in
inventory.json distinguish them from this session's additions. No original
contract, engine, domain policy, local client, notice, lockfile, sprint status,
landing source or deployment was changed.

Evidence index:

- [Baseline commands and results](evidence/launch-00/results.json)
- [Post-change checks](evidence/launch-00/post-change-checks.json)
- [Fixture manifest](evidence/launch-00/fixture-manifest.json)
- [Independent fixture verification](evidence/launch-00/fixture-verification.json)
- [Fixture ledger and regeneration](fixtures.md)
- [Engine comparison to adopted baseline](evidence/launch-00/engine-preservation.json)
- [Current UI source observations](evidence/launch-00/ui-inventory.json)
- [Decision/readiness record](LAUNCH-00-baseline.md)
- [Source/link/whitespace checks](evidence/launch-00/artifact-checks.json)
- [Implementation and review record](../../implementation-artifacts/spec-launch-00-release-evidence.md)

The artifact check confirmed all seven original untracked plan/source hashes
were preserved, all new document links resolve, no new whitespace findings or
generated media exist in the worktree, no tracked source changed, and the exact
plugin failure set (not merely its count) is unchanged at 217. The new Python
file hashes are recorded for subsequent-session drift detection.

### Open gates and next exact task

No D-ID was newly approved. D-04's configured form source was discovered, not
verified as real subscriber eligibility. D-02 has Docker.app installed but its
daemon is stopped/unreachable; no alternative local VM CLI was found, and no
actual staged DB/queue/private-store/worker binding or budget was established.
No daemon was started and no cloud account configuration was consumed.

Next first task: resolve the LAUNCH-01 execution target using the owner's actual
available resources. For an authorized local-only candidate, make the existing
Docker environment available and first confirm `docker info` succeeds; then
prepare the pinned isolated worker/private-storage/browser spike against the
unchanged engine and record real runs. For existing staging resources, record
their environment, ownership and cost authorization before use. Do not ask for
secret values in chat. Obtain explicitly authorized representative EN/ID takes
and reference sets privately; the fixture ledger states the required coverage.

No hosted shell/rebrand/other epic began. All original production constraints
remain: no deployment, production payments or additional cloud costs without
authorization. Full demos/smoke/golden, ASR/editorial pipeline, real valid-2-GB
browser upload/recovery, cold second worker, durable infrastructure, dependency
commercial terms, real email/payment, retention/restore/rollback and rendered UI
remain unrun/unqualified. Existing static failures still prevent green CI.

## 2026-11-21: Final review corrections in progress

Three independent review lenses inspected the staged full diff without staging
files in Git. Their findings are being resolved before closeout: strict manifest
path/format/structure/language/evidence checks, private-mode verification, explicit
generation failure recovery, successful speech-duration regression coverage and
registration of fixture tests in the existing self-check runner.

The handoff now has a prominent current-checkpoint link above its historical
planning text. This is an intentional navigation update to `START-HERE.md`, not a
product-contract change. Earlier seven-file preservation checks remain historical
evidence; final checks must allow exactly this recorded handoff update while
confirming the other six original files and all policy/engine content remain
unchanged. `tests/demos.sh` is the sole additional tracked-source target, only to
register the new fixture suite. No broad engine demos or cloud work is authorized
by that registration.

## 2026-11-21: Final verified checkpoint

**LAUNCH-00: local baseline, decision reconciliation and diagnostic implementation
verified. Full package acceptance remains open for representative authorized
EN/ID footage/reference intake and owner quality review. LAUNCH-01: not started;
its ready authorized execution environment and acceptance inputs are missing.**

HEAD remains `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263`; no commit or push was made.
No D-01 to D-11 was silently closed, and no production policy, offer or deferral
was invented. The exact continuation remains the resource/fixture task in the
preceding verified checkpoint, starting with a real runnable isolated target
and `docker info` for a local Docker candidate. Commercial/retention questions
that do not affect that isolated spike need not block its independent work.

### Final corrections and verification

- All routed verifier issues were corrected: validate manifest/file identity and
  index before content reads, restrict direct input formats, reject malformed
  structures, enforce EN/ID bindings and false evidence flags, detect lost POSIX
  privacy, and preserve private failure/recovery evidence. No customer/media
  service or new public API was added.
- The final suite includes **24 passing tests, zero skips** on this Mac, including
  no-external-read/indirect-format cases and deterministic successful speech-path
  checks preserving 3.5-second source audio. The real 11-file system-speech pack
  verifies unchanged; an additional new seven-file pack was generated and verified
  through the CLI. No ASR/editorial-quality claim is made.
- `tests/demos.sh` has exactly one added command registering this suite; `bash -n`
  passed and the same discovery command ran successfully. Full engine demos and
  remote CI remain unrun.
- Plugin check still fails with the same **217** baseline em-dash findings.
  No new fixture failure is waived, and repository CI is not represented as green.
- Baseline evidence remains 3 passing hosted demos, 70 passing callable contract
  tests, 10 passing real-media tests and passing cut timeline/retake checks.
- Final commands, results, private pack location and SHA-256 fingerprints for the
  exact tested generator, tests and runner:
  [final-checks.json](evidence/launch-00/final-checks.json).
- Reviewer findings and their dispositions are recorded individually in the
  [implementation/review record](../../implementation-artifacts/spec-launch-00-release-evidence.md).

### Final footprint and remaining boundaries

The only tracked modification is `tests/demos.sh` (one verification command).
New untracked implementation files are `tests/launch_fixtures.py`,
`tests/test_launch_fixtures.py`, the bounded implementation spec, and this release
folder's baseline, ledger, session log and evidence records. Among the seven
original untracked sources, only START-HERE.md gained the documented navigation
note; its original body and the other six source files are preserved.
The complete final path inventory and preservation/whitespace/link checks are in
[artifact-checks-final.json](evidence/launch-00/artifact-checks-final.json) and
[worktree-status-final.txt](evidence/launch-00/worktree-status-final.txt).

The engine, adopted behavior, local clients/branding controls, hosted domain,
licenses/notices, policy values, sprint status and separate landing checkout are
unchanged. UI-01 through UI-14 remain assigned to hosted-client implementation
from LAUNCH-02, including the newly identified dynamic review title. Their source
inventory is not rendered UI acceptance.

No new cloud resource, paid API/model call, repository, production payment,
admission, deployment or master consumption occurred. Representative customer
intake, browser-valid-2-GB upload, cold/second worker, actual editorial/model
orchestration, durable hosted integrations, commercial terms, operating/retention
qualification and all production acceptance gates remain unrun/unresolved.
Stop at this bounded checkpoint; do not start another epic or the hosted shell
to bypass LAUNCH-01.

## 2026-11-21: Docker available and LAUNCH-01 local preflight

The owner confirmed Docker Desktop was started. **Docker availability is no
longer a blocker. LAUNCH-01 is now in progress, with its local stdlib-core preflight
verified.** LAUNCH-00's representative authorized media/quality intake remains
open; the media-worker image/pipeline and browser/private-storage acceptance for
LAUNCH-01 are not completed by this preflight.

HEAD remains `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263` on the same branch.
Prior working changes were preserved; no commit, push or sprint-status change.

### Resource and checks

- Local Docker context `desktop-linux` is reachable through a Unix socket. Engine
  29.8.2 reports Linux aarch64, 10 VM CPUs and 8,319,504,384 bytes VM memory.
- A public Python base was pulled for local diagnostics, then used by immutable
  digest `python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df`.
  Its observed runtime is Python 3.12.16. This is not a production runtime choice.
- Two initial probes stopped before tests because a probe assertion assumed only
  the literal `lo` interface existed. LinuxKit also exposes inactive tunnel
  interfaces with network disabled. A separate diagnostic confirmed no IPv4
  routes; the check was corrected to inspect active interfaces/routes while
  retaining Docker network `none` and all isolation settings. Failures are kept.
- Two corrected, distinct containers each passed **3 hosted demos and 70 stdlib
  contract tests, no skips**. Source hashes match each other and current HEAD;
  both started with fresh HOME/scratch state. No host home, venv, media, keys or
  Docker socket was mounted.
- Inspection confirmed non-root UID/GID 65534, read-only root/source, network
  `none`, no capabilities/privilege escalation, 2 CPUs, 1 GiB memory, no swap,
  128 PIDs and 128 MiB isolated scratch per sequential container.
- Observed child-process peak RSS was 31,300/31,456 KiB. These stdlib test
  measurements are not container peak, media-worker sizing, cloud cost or SLA.
- All four task containers were removed, with no task-labelled containers left.
  No unrelated workloads, images or volumes were removed. The public base image
  remains in the local cache (observed image size 210,796,894 bytes).

Evidence and reproduction:

- [Local preflight recipe and limitations](evidence/launch-01/README.md)
- [Docker availability](evidence/launch-01/docker-availability.json)
- [Image acquisition/digest](evidence/launch-01/image-acquisition.json)
- [Successful verification summary](evidence/launch-01/verification-summary.json)
- [Successful command/execution records](evidence/launch-01/verified/execution-results.json)
- [Initial failed attempts, retained](evidence/launch-01/execution-results.json)
- [Bounded implementation record](../../implementation-artifacts/spec-launch-01-local-docker-preflight.md)

### Footprint and exact next task

Only this log's latest-status/navigation, START-HERE.md's current-checkpoint note,
the new bounded implementation record and evidence/launch-01 were added/updated
in this phase. All previous log entries, fixture tools/runner, original release
contract, engine, domain code, notices and separate landing remain preserved.
No billable service, paid model/API, production admission/payment, quota use,
deployment, repository, cloud resource, commit or push was introduced.

Next independent technical task: inspect the engine's dependency/renderer setup
and prepare the full pinned media-worker candidate (Python, Node, browser,
FFmpeg/ffprobe and an explicit diagnostic transcription/model path). This base
image contains none of that media stack. Use synthetic fixtures only within
their local-diagnostic scope while waiting for explicitly authorized EN/ID raw
takes, 3-6 reference videos and trait instructions at a private folder location.
Do not infer permission to use media from an existing local customer library.

Before closing LAUNCH-01, run the actual transcription/cut/style/preview/master
candidate path and a second clean media worker, and qualify real browser upload
of valid exact-2-GB media, over-limit rejection, interruption and private final
validation. Stack/providers, production terms/model rights and customer-facing
quality acceptance remain open; no new D-ID is silently closed. LAUNCH-02 and
actual hosted UI cleanup remain gated on that qualification.

## 2026-11-21: Reviewed Docker preflight checkpoint

**Current status: Docker Desktop is ready and LAUNCH-01's local domain-core
preflight is verified after review. LAUNCH-01 overall remains in progress.**
This supersedes earlier progress statements that Docker was unavailable or
LAUNCH-01 had not started. LAUNCH-00's real-media/quality intake remains open.

The reviewed replay rebuilds only pinned source blobs, verifies the actual
snapshot inventory before imports, uses isolated non-root Python startup and
checks native unittest counters. It also retains structured failure stages,
completed checks and partial timeout output. Reconstruction is copyable from
[the preflight recipe](evidence/launch-01/README.md).

Final verification:

- Two new distinct containers each passed **3 real hosted demos and exactly
  70 real contract tests**. Native counters report zero skips, failures, errors,
  expected failures and unexpected successes; both exit successfully.
- Four additional fault cases pass their validation: an unrecorded source file,
  a symlinked ancestor, partial-output timeout, and zero-exit skipped-test result.
  These fault cases are simulations, not extra real domain-suite passes.
- All task-owned containers from the initial, pre-review and reviewed runs were
  removed. Label-scoped inspection confirmed zero remaining; unrelated
  containers, volumes and images were not pruned or removed.
- Final positive-run child-process peak RSS was 31,244/31,072 KiB. The CPU/memory
  limits and timings remain local diagnostic settings, not media-worker sizing.
- Two initial probe executions and two first-replay fault simulations failed during
  development; their exact sources/results remain separate historical evidence.
  The final six-case replay passes. No failed outcome was overwritten.

Current evidence:

- [Reviewed verification summary](evidence/launch-01/reviewed/verification-summary.json)
- [Complete reviewed replay results and source fingerprints](evidence/launch-01/reviewed/replay-results.json)
- [Copyable replay procedure](evidence/launch-01/replay-core-preflight.py)
- [Per-finding review dispositions](../../implementation-artifacts/spec-launch-01-local-docker-preflight.md)
- [Preservation and artifact checks](evidence/launch-01/artifact-checks.json)

The bounded preflight implementation record is done; that status does not close
the LAUNCH-01 package. Next technical work is still the complete pinned media
worker (Node/browser/FFmpeg/model dependencies and actual pipeline), alongside
authorized EN/ID raw/reference intake and then the private browser upload path.
No cloud resource, paid API/model operation, production deployment/payment,
real account/master allowance, commit or push was used. All previous policy,
engine, fixture-tooling and original checkpoint entries remain preserved.

## 2026-11-22: Local Docker preflight closeout

The preflight work started on 2026-11-21 and its closeout is dated 2026-11-22.
Original execution timestamps, initial failures and source versions remain
unchanged. Current state is **Docker ready; reviewed local core preflight
verified; LAUNCH-01 overall in progress**. No production readiness is claimed.

The final replay validates two actual 3-demo/70-test runs with zero skipped or
failed tests, plus four separately labelled fault cases. The complete snapshot
recipe is executable and records fresh IDs/paths; all task-labelled containers
are removed. Image/source/probe/replay identities are recorded in
[the reviewed evidence](evidence/launch-01/reviewed/verification-summary.json).

Closeout preservation, source fingerprints, Markdown links, whitespace and the
unchanged plugin finding set are recorded in
[artifact-checks.json](evidence/launch-01/artifact-checks.json).
Only the current navigation/status notes, the bounded preflight record and
evidence/launch-01 changed in this phase. Prior fixture code/runner, all earlier
checkpoint entries and the product/engine contracts remain preserved.

Next: prepare the complete pinned media-worker candidate and obtain the private
folder location/authorization for representative English and Indonesian takes,
3-6 reference videos and requested traits. Continue independent local setup
without treating missing commercial answers as a blanket blocker. Actual
media/model orchestration, clean media-worker repeat, browser/private-storage
2 GB upload/recovery, production terms and owner quality acceptance remain open.
No production deploy/payment, cloud purchase, account master use, commit or push.

## 2026-11-22: Media-worker candidate runs end to end offline

The owner supplied one local file and authorized local Kembar testing; it is
recorded as **raw footage**, and requested traits are captions and pacing with
music and transitions explicitly excluded. No reference set was supplied, so no
style analysis ran and those instructions stay unevaluated.

**LAUNCH-01 status: media worker candidate qualified for offline ASR and synthetic
render only. Still in progress.** Browser upload, hosted cut/style/master flow,
durability, commercial terms and owner quality acceptance remain open.

### What ran

A pinned local image (`kembar-media-worker:candidate`, 3,543.5 MB, linux/arm64,
engine `b3f1f319...`, Debian snapshot `20261120T000000Z`, Python 3.12.16, Node
22.23.5, Remotion 4.0.530, faster-whisper 1.2.1, ctranslate2 4.8.2) ran three
fixed modes with network `none`, read-only root, non-root user, all capabilities
dropped, 4 CPUs and 6 GiB:

- `probe`: sandbox, provenance and the four model hashes verified.
- `render-smoke`: real Remotion + Chromium render, 1080x1920, 30 fps, 1.000 s,
  full decode clean (7.5 s).
- `asr`, twice in two fresh containers: the unchanged engine transcribed the
  authorized footage with the original pinned `small` model, CPU/int8, and both
  runs validated 202 tokens (171 words, 31 spacing, 0 events) in about 17 s.
  The source hash and byte count were re-verified before and after each run.

Negative cases fail closed with no token artifact: a tampered expected digest and
an absent raw input return `E_SOURCE`; declared bytes above 2,000,000,000 return
`E_CONFIG`.

### Privacy

Public stdout carried only status, mode, booleans, counts and versions. A
successful ASR run's private log was 74 characters (engine and model banner).
Transcripts existed only in a `0700` job directory and were deleted after counts
were recorded; no word, path, prompt or fixture digest entered the repository, and
no external service received the media.

### Findings that changed the implementation

1. Docker Desktop bind mounts do not enforce POSIX modes (a non-root process wrote
   into a root-owned `0700` directory). The worker now creates its own `0700`
   output and scratch inside the job directory and checks those; the host job
   directory stays `0700` and is the real boundary. This limitation is recorded,
   not assumed away.
2. Remotion emitted `yuvj420p`; the validator now accepts `yuv420p`/`yuvj420p`
   and still requires 1080x1920, 30 fps, 30 frames and a full decode.
3. `faster-whisper` returns `numpy.float64`, a `float` subclass; the first
   validator used `type(x) is float` and rejected every token. Fixed to accept
   float subclasses while still refusing booleans.
4. The full `requirements.lock` cannot install without a build backend because its
   OCR branch ships an sdist. The image installs the ASR closure derived from that
   same lock with every pin and hash copied verbatim (26 distributions); the lock
   file is untouched.

### Footprint

New: `hosted/spikes/media_worker/` (candidate, tests, README) and
`evidence/launch-01/media-worker/`. `tests/demos.sh` gained one line registering
the candidate's tests. The engine, hosted domain, product policy, local clients,
notices and separate landing remain unchanged. No commit, push, deploy, payment,
cloud purchase, production account or master allowance was used. The local Docker
image stays cached; the two base images were pulled for local builds.

Evidence: [measured results](evidence/launch-01/media-worker/README.md),
[image and provenance](evidence/launch-01/media-worker/image.json),
[run summaries](evidence/launch-01/media-worker/runs.json).

Next: with a reference set (3-6 videos plus traits) the style path can be
exercised, and the remaining LAUNCH-01 work is the hosted cut/style/master run and
the real browser 2 GB upload path. Production provider terms, sizing/cost and
owner acceptance stay open; no D-ID is closed.

## 2026-11-22: Media-worker evidence corrected after review

An independent review of the candidate raised 22 findings. The substantive ones
were real and are fixed; the measured numbers below come from one final image, and
the superseded evidence records were deleted rather than left to disagree.

### Corrections

- **Probe projection.** The stored ffprobe output used to keep container tags
  (title, device, creation time, GPS) and paths. It now keeps only the format name,
  duration and per-stream codec/size/rate fields; the raw probe file is unlinked.
- **No transcript after a rejection.** A child used to write `words.raw.json`
  before the parent validated it. The worker now unlinks it when validation fails.
- **Exact provenance.** The build context lays the seven runtime files under
  `worker/`, the image copies only that subtree, and both `/opt/engine` and
  `/opt/worker` must contain exactly the manifest's files (installed
  `node_modules` excepted). The derived ASR requirements file joined the integrity
  record.
- **Attested limits.** The runner creates, inspects, then starts each container and
  records memory, swap, CPUs, PIDs, `/dev/shm`, user, network, capabilities,
  security options and `oom_killed` from `docker inspect`, instead of asserting
  them in prose.
- **Evidence hygiene.** No host path is recorded. `image.json` carries the engine,
  worker and model hashes, the installed distributions and a
  `worker_sources_match_worktree` check. Units, timings and log sizes are recorded
  per run.

### Final measured run

Image `sha256:54e013fa249e2b4a8f66a40e47ff7c148ac804973fe5bbde7e21c2bbd6fe3739`
(linux/arm64, 3,715,596,145 bytes) at engine `b3f1f319...`:

| Mode | Exit | Time | Result |
| --- | --- | --- | --- |
| probe | 0 | 0.65 s | ok; sandbox, provenance and exact trees verified; Chromium 156.0.8078.79, FFmpeg 5.1.9 |
| render-smoke | 0 | 6.54 s | 1080x1920, 30 fps, 30 frames, 1.000 s H264, full decode clean |
| asr 1 | 0 | 16.46 s | 202 tokens (171 words), source unchanged |
| asr 2 (fresh container) | 0 | 15.84 s | identical counts |
| tampered digest / over-limit / no raw | 1 | ~0.4 s | `E_SOURCE` / `E_CONFIG` / `E_SOURCE`, no token artifact |

Every run printed exactly one allowlisted JSON line; the successful ASR log was 74
bytes on two lines. Limits were attested at 6 GiB memory with swap pinned to the
same value, 4 CPUs, 512 PIDs and 256 MiB `/dev/shm`, with `oom_killed` false. Both
ASR runs created no engine transcript cache; their job directories, which held the
transcripts, were deleted after counts were recorded.

One deliberate deviation is unchanged: the image installs the ASR closure derived
from `requirements.lock` (26 pins, every hash verbatim) because the lock's OCR
branch needs an sdist build backend. The lock itself is untouched.

### Still open

Hosted cut/style/master flow, browser upload of a genuinely valid 2 GB file,
durability, commercial terms, production sizing/cost, reference analysis (no
reference set was supplied) and owner editorial acceptance. LAUNCH-01 remains in
progress and no D-ID is closed.

The fixture id in the record is random, not digest-derived, so the evidence cannot
fingerprint the private file. Final checks: 24 candidate tests, 24 fixture tests, 70
hosted contract tests, 10 real-media tests, both cut checks, `bash -n tests/demos.sh`,
and the unchanged 217 static findings. No host path, fixture digest or transcript is
in the repository.

Closeout after the corrections: zero task-labelled containers remain, no transcript
file exists anywhere under the session temp root, and the single kept run directory
holds only `report.json`. The committed evidence was cross-checked mechanically
against `runs.json` for every exit code, elapsed time, log size and version string:
no mismatch. The image in `image.json` is the one that produced those runs.
An independent read-only check of the same evidence also reported no mismatch between the README and the recorded JSON.

## 2026-11-22: Browser upload path qualified locally

The owner asked to take the upload path next and to test references manually in the
web UI later. There is still **no hosted web UI** to test references in: the shell
arrives in LAUNCH-02 and reference analysis in LAUNCH-06. That has been said plainly
rather than implied ready.

**Upload path: local qualification passed; LAUNCH-01 remains in progress.**

- A real Chromium session uploaded valid 2,000,000,000-byte media, published once
  with the source SHA-256, mode `0400`, and no transport leftovers.
- With the connection dropped at 600,834,048 bytes, the page resumed from the
  server's offset 587,202,560 and published the same object. A clean run takes 120
  requests; the resumed run took 121, so it did not restart from zero.
- A 2,000,000,001-byte file is refused by the page before any request; a client that
  declares 2,000,000,000 and then sends one byte past it is refused by the server
  with `413 file_too_large`, `rejected`, no object, zero bytes kept.
- The server reuses the core's `MAX_BYTES` and `FFmpegValidator`; it does not restate
  policy. 27 spike tests pass, registered in `tests/demos.sh`; the plugin check still
  reports the same 217 baseline findings.

Running it found three real defects, all fixed: a fault hook wired to the wrong
object, a fault path that cancelled the resumable session (so the page stopped
instead of resuming), and a `close()` that hung when the server had not started.

Evidence: [upload-path report](evidence/launch-01/upload-path/report.json) and
[its README](evidence/launch-01/upload-path/README.md). The 4 GB of generated
boundary media and every run directory were deleted after the numbers were
recorded. Provider choice, TLS, durable sessions, multi-tenant authorization,
retention, production media policy and deployment stay open; no D-ID is closed.

### Upload path: corrections after review

An independent review raised 22 findings. The substantive ones are fixed and the
acceptance was re-run on the corrected server; numbers below come from that run.

- One ceiling: `Sessions.ceiling` feeds both session creation and the append check,
  with a test pinning it to the core's `MAX_BYTES`.
- Terminal states: a `409 not_uploading` with a terminal status, and a non-`uploading`
  `Upload-Status` on HEAD, now stop the page instead of retrying forever.
- File selection is refused while a transfer runs, so an in-flight session cannot
  lose its token; Cancel keeps its handle unless the server confirms.
- The object download now sends `Referrer-Policy: no-referrer` and the same policy
  headers as every other response, and is named `raw-footage.bin`.
- A reload cannot resume, so the README says "an interrupted connection in the same
  page session" and a `beforeunload` warning protects an active transfer.
- The evidence now records the baseline commit, TTL, both ports, the fault value, the
  media policy and each file's validator outcome; request-shape refusals gained tests
  (416, 400 mismatches, 404 token shapes, 405, malformed JSON, wrong types).
- Two completion requests per upload were observed with exactly one object. The
  replay identity is asserted by the tests rather than inferred from that count.
- Recorded, not fixed: one fixture project per session means a process serves at most
  100 sessions before `503 upload_unavailable`; a `validating` session is exempt from
  expiry, safe only because the fixture validator's timeouts are bounded.

Re-run results: 120 requests uninterrupted, 121 with the connection dropped at
600,834,048 and resumed at 587,202,560, one object of 2,000,000,000 bytes each with
the source SHA-256, transport empty, and a clean-run chunk count of 120 versus 156
for a hypothetical restart. 31 spike tests pass. Generated media (4 GB) and every run
directory were deleted after the counts were recorded; no server is running.

## 2026-11-22: LAUNCH-02 local foundation and Kembar shell

**LAUNCH-02 status: in progress, local foundation verified.** The configuration, SQLite adapters, JSON
API and four-page Kembar shell work on this Mac and survive a restart. Package acceptance is not closed:
D-02 (stack, database, providers, region, budget) is still open, the stack chosen here is for local
verification only, and production startup is refused until LAUNCH-03 supplies real identity adapters.
LAUNCH-01 remains in progress with its own open items.

HEAD is still `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263` on
`feat/1-6-delete-project-preserve-render-usage`. No commit, push, deploy, payment, cloud purchase,
new repository or production account was used.

### What was built

- `hosted/config.py`: explicit environment configuration with no production defaults. Unknown
  environment, short secret, absent or world-readable waitlist file, bad origin, missing production
  readiness token, or any production start are `ConfigError`s. The state directory is created `0700`.
- `hosted/persistence/`: SQLite bindings for `PolicyStore`, project store/master history, accounts,
  links, sessions, grants and the event log, with file migrations and a `schema_migrations` record.
  One re-entrant transaction covers create, deletion, attachment and publication; a confirmed deletion
  moves the row to `project_tombstones` and releases the slot in the same transaction.
- `hosted/api/`: a documented stdlib JSON API over the existing cores, session-cookie identity,
  exact-origin JSON POSTs, a 16 KiB body limit, method/path-only logging, and readiness that never
  prints a path or secret. `hosted/api/README.md` documents routes, configuration and gates.
- `hosted/web/`: the Kembar shell (access, saved work, one project, references) using the supplied
  lockup/favicon, the draft tokens, explicit loading/empty/error/blocked states and a real deletion
  dialog. No installation, update, terminal/agent, provider-key, donation or social controls exist,
  and no endpoint for them exists either.
- `hosted/mailbox.py` (local outbox CLI), `hosted/waitlist.py` (read-only file adapter) and
  `hosted/admin.py` (`status`, and a controlled `test_grant` for an already verified account).
- `hosted/test_config.py`, `test_persistence.py`, `test_api.py`, `test_web.py`: 58 tests. The
  project-store confirmation key now comes from configuration, so a preview still validates after a
  restart; that is a durable secret, not a pending-approval record.

### Decisions actually taken

- The local foundation uses the Python standard library, SQLite and static HTML/CSS/JS. This is a
  local/staging choice made without cost or providers; **it does not close D-02** and claims no
  production runtime.
- Production is refused rather than degraded: the file waitlist and local outbox are development and
  staging adapters. Real mail and the landing waitlist remain LAUNCH-03/D-04.
- Sign-out deletes the server-side session row as well as expiring the cookie. Session lifetime,
  rotation, recovery and rate limits are still LAUNCH-03/D-04 and were not invented.
- The reference page is a **selection check only**. It shows the agreed 3-6 upload route and the
  latest 10-15 Instagram route with actual coverage, states that no files are uploaded or saved, and
  offers no analysis or style action. Reference intake, validation and analysis remain LAUNCH-06.
- Deletion copy, messages and confirmation binding come from `hosted/projects.py`; the API does not
  restate policy. Upload intents are not yet bound to the durable store (LAUNCH-04).

### Checks and evidence

New suites, 58 tests, all passing: `hosted.test_config`, `hosted.test_persistence`, `hosted.test_api`,
`hosted.test_web`. Existing checks were re-run unchanged: 70 project/upload/validator tests, 10
required real-media tests, 24 fixture tests, 24 media-worker tests, 31 upload-path tests, and
`bash -n tests/demos.sh`. `tests/check_plugins.py` still reports the same 217 baseline findings.

```sh
# with the editor environment, ~/.ai-video-editor/venv/bin/python (3.12.15)
python3 -m unittest hosted.test_config hosted.test_persistence hosted.test_api hosted.test_web  # 58 OK
python3 -m unittest hosted.test_projects hosted.test_uploads.UploadTests hosted.test_uploads.ValidatorTests  # 70 OK
python3 -m hosted.test_uploads --require-media            # 10 OK
python3 -m unittest discover -s tests -p test_launch_fixtures.py   # 24 OK
python3 -m unittest discover -s hosted/spikes/media_worker -p 'test_*.py'  # 24 OK
python3 -m unittest discover -s hosted/spikes/upload_path -p 'test_*.py'   # 31 OK
bash -n tests/demos.sh                                     # OK
python3 tests/check_plugins.py                             # 217, unchanged
```

A real Chromium session (Playwright, 1280 px and 390 px) ran the journey: sign-in link, verification,
pending access, operator test grant, empty work, project creation, project page, deletion dialog
(Cancel/Escape focus return), confirmed deletion with success copy, reference selection of three
synthetic files, coverage table, narrow layouts with no horizontal overflow, keyboard tab order, a
3 px Sky focus ring, sign-out, and a server restart that kept the grant and the empty project
collection. Console messages: zero. Network: same origin only. The request log held no token.

Evidence: [browser report](evidence/launch-02/browser-report.json),
[README](evidence/launch-02/README.md) and ten screenshots in `evidence/launch-02/screens/`.

Three defects were found by the browser run and fixed before the final pass: the local outbox link
lacked the bound port, a successful deletion message was cleared by the reload that followed it, and
the capacity guidance appeared twice on the occupied Saved-work page. The tests and screenshots above
come from the corrected build.

### Footprint

New: `hosted/config.py`, `hosted/persistence/`, `hosted/api/`, `hosted/web/`, `hosted/waitlist.py`,
`hosted/mailbox.py`, `hosted/admin.py`, the four new test modules and `evidence/launch-02/`.
`hosted/README.md` gained a truthful local-foundation section and an updated "deliberately absent"
paragraph. `tests/demos.sh` gained exactly one command registering the new suites. The engine, domain
policy, local clients, notices, landing checkout and prior evidence are unchanged. The private state
directory, outbox, generated reference files and test database were deleted after the run; no token,
media or host path is in the repository.

UI dispositions: UI-01 to UI-03 (titles, marks, no dynamic rebrand), UI-04 to UI-08 and UI-10 to
UI-12 (no local setup, keys, terminal/agent, install/update, donation or social extras) are satisfied
for the shell and asserted in `hosted/test_web.py` and `hosted/test_api.py`. The shell is dark-only, so
it uses the supplied dark lockup; `lockup-light.svg` is served but no light surface was introduced.
UI-09 is partly covered (reference trait copy); the project instruction step arrives with media
intake. UI-13 covers access, pending access, empty/occupied work and recovery copy. UI-14 covers the
deletion confirmation; master and support confirmations wait for later packages and D-03.

### Open gates and next exact task

Not run or not qualified: production startup (refused by design), real mail delivery, the landing
waitlist binding, payment/activation, browser footage upload through this UI, reference intake and
analysis, hosted cut/style/master/download, retention/erasure, TLS/reverse proxy, multi-process
durability and production sizing/cost. D-02/03/04/05/06/07 and the rest of D-01 to D-11 remain open.

Next exact task, without buying a provider: implement LAUNCH-03's mail and waitlist **contracts** with
a local mail sink and a read-only landing adapter interface behind configuration, so the sign-in
journey has a real delivery boundary while campaign senders and provider terms stay undecided. The
alternative owner-priority task is LAUNCH-04's durable project/upload binding; either way, do not
start reference analysis until LAUNCH-06's contract work is ready.



