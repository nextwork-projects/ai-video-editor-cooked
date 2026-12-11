# LAUNCH-01 local Docker preflight evidence

Date: 2026-11-21. Scope: the independent local infrastructure preflight for the
existing stdlib domain core. This is not the pinned media-worker image or the
deployed browser/media acceptance required to close LAUNCH-01.
Closeout checks are dated 2026-11-22; execution records retain their original
timestamps rather than being relabelled as new runs.

Current evidence after review is
[reviewed/verification-summary.json](reviewed/verification-summary.json) and
[reviewed/replay-results.json](reviewed/replay-results.json). Two new real runs
each passed 3 demos and exactly 70 tests with zero skips/failures/errors. Four
separate fault cases verified rejection/reporting; they are not additional real
domain-suite passes. Earlier attempts below remain historical evidence.

## Copyable reconstruction and replay

From this repository on the recorded Mac with Docker Desktop running:

```sh
python3 _bmad-output/specs/spec-kembar-early-access-launch/evidence/launch-01/replay-core-preflight.py
```

The archived [fixed replay procedure](replay-core-preflight.py) checks the local
Unix-socket Linux ARM64 context and cached pinned image, reads
[source-snapshot-reviewed.json](source-snapshot-reviewed.json), reconstructs the
seven domain/test files from the recorded Git commit, and checks all eight
source hashes before use. It creates fresh private output/snapshot directories,
writes inputs.json, applies 0444 file/0555 directory modes, generates fresh run
labels/container IDs and executes the recorded bounded configuration. It prints
the new evidence directory; no old evidence is overwritten. There are no job,
account, media, provider or arbitrary-Docker-command parameters.

The runner never pulls an image automatically. If the cache was removed, restore
only the recorded public digest explicitly, then repeat the replay command:

```sh
docker --context desktop-linux pull --platform linux/arm64 python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
```

The reviewed parent starts Python with `-I -B`, inventories actual snapshot
entries and rejects extra files/symlinked directories before domain imports.
Native unittest result counters require exactly 70 tests and zero skips,
failures, errors, expected failures or unexpected successes. Failures produce
structured stage/error/partial-check output; timeouts retain partial stdout and
stderr. The runner persists each case and removes only its labelled container.

The replay is a fixed diagnostic recipe for this recorded target; its temporary
directory root is the session-approved Mac path embedded in the script. It is
not a cross-platform Docker management tool or application worker interface.

## Target and immutable input

The owner started Docker Desktop. `docker info` succeeds on the local Unix-socket
`desktop-linux` context: Docker 29.8.2, Linux aarch64, 10 VM CPUs and
8,319,504,384 bytes VM memory. These are observations, not production sizing.
See [docker-availability.json](docker-availability.json).

The public Python base was acquired for local diagnostics only, then executed by
repository digest rather than the floating discovery tag:

```text
python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
```

The selected image ID is the same sha256 value; its observed size is 210,796,894
bytes. The pull command, outcome and identity are in
[image-acquisition.json](image-acquisition.json), with the original
[pull log](image-pull.txt). This cache addition is local; no image was pushed and
no production dependency/model/license selection was made.

## Source snapshot and execution recipe

The host copies only these repository source files into a new private directory:
`hosted/access.py`, `admission.py`, `entitlements.py`, `projects.py`, `uploads.py`,
`test_projects.py`, `test_uploads.py`, plus the archived
[container-core-probe.py](container-core-probe.py). An inputs.json file records
canonical HEAD and SHA-256 for all eight files. No repository-wide build context,
host home, venv, media library, credentials or Docker socket is mounted.

The snapshot directories/files are made read-only and mounted at `/workspace`.
The recorded create/start/remove command arrays reproduce the exact invocation;
see the per-attempt results under `verified/`. Recreating a removed temporary
snapshot requires copying the same allowlist from the recorded revision and
checking the recorded source hashes; never copy a private user library instead.

Each of two sequential, distinct containers uses:

- the recorded immutable image and linux/arm64 platform;
- UID/GID 65534, read-only root and read-only snapshot;
- Docker network `none`, all capabilities dropped, no-new-privileges, no ports;
- 2 CPUs, 1 GiB memory with swap disabled, 128 PIDs;
- an isolated 128 MiB tmpfs at `/tmp`, with nosuid/nodev/noexec;
- a new HOME/cache path in scratch and no bytecode writes to source.

Docker inspection verifies the configured identity/isolation before execution.
The probe checks exact source hashes, non-root Linux execution, fresh scratch,
inactive non-loopback interfaces and no IPv4 routes. It then executes:

```sh
python -B hosted/entitlements.py demo
python -B hosted/access.py demo
python -B hosted/admission.py demo
python -B -m unittest -v hosted.test_projects hosted.test_uploads.UploadTests hosted.test_uploads.ValidatorTests
```

JSON runtime reports retain command exit codes, stdout/stderr, Python/kernel/
architecture, source identity, timings and cumulative child-process peak RSS.
That RSS is not cgroup/container peak memory; timings and configured limits are
not a production resource envelope or cost estimate.

Cleanup addresses only the exact newly created container ID after checking its
unique run label. No global prune, unrelated container removal, image removal,
volume cleanup, database mutation or production call is part of this procedure.

## First corrected results, before review

The corrected probe succeeded in two different fresh containers on Python
**3.12.16**, Linux 7.0.14-linuxkit aarch64. Each ran all three demos and all
**70 contract tests with no skips**, returning exit code zero without OOM.
Both configured isolation records were checked, both used identical source
hashes, and both started with new HOME/scratch state. The seven domain/test files
also match the recorded HEAD. Those four initial/pre-review task containers have
been removed; no unrelated containers were changed. Their exact successful probe
version is [container-core-probe-pre-review.py](container-core-probe-pre-review.py).

| Attempt | Demos | Contract tests | Cumulative child peak RSS |
| --- | --- | --- | --- |
| First corrected container | 3 passed | 70 passed | 31,300 KiB |
| Second corrected container | 3 passed | 70 passed | 31,456 KiB |

The RSS column is the Linux child-process high-water measurement described above,
not a full-worker memory requirement. No media/model/renderer was present.
Commands and actual results:

- [Verification summary](verification-summary.json)
- [Pinned source snapshot](source-snapshot-verified.json)
- [Corrected execution records](verified/execution-results.json)
- [First runtime and complete test output](verified/attempt-1-runtime.json)
- [Second runtime and complete test output](verified/attempt-2-runtime.json)
- [First container isolation](verified/attempt-1-isolation.json)
- [Second container isolation](verified/attempt-2-isolation.json)

## Reviewed results and reporting checks

The final probe/replay source hashes and complete inspected container commands,
isolation and outputs are in [reviewed/replay-results.json](reviewed/replay-results.json).
Final positive runs use the same Python/image/domain sources and isolated Python
startup; their native unit counters each report 70 tests and all other counts
zero. Observed cumulative child peaks were 31,244/31,072 KiB, with the same limited
measurement scope as the earlier table.

Four fault cases separately demonstrated: unrecorded __init__.py rejection before
import, symlinked source-directory rejection, timeout reporting that preserves
an earlier completed check and partial output, and refusal of a zero-exit result
with a skipped test. Expected process failures are labelled as such. All six
cases passed their respective validation and all six containers were removed.

The first review replay is retained at
[reviewed-first-replay/replay-results.json](reviewed-first-replay/replay-results.json).
Its two real domain runs and inventory fault cases passed, but its timeout/skip
simulators also intercepted a stdlib uname subprocess and failed their own
expectations. The simulator was restricted to the probe's Python commands and
all six cases rerun successfully. The exact earlier runner is archived at
[replay-core-preflight-initial.py](replay-core-preflight-initial.py).
No recorded failure was overwritten or relabelled as success.

## Retained initial failure

The top-level [execution-results.json](execution-results.json) and attempt logs
are the initial failed probe, not successful acceptance evidence. Both initial
containers exited before domain tests because the original probe incorrectly
required the interface list to contain literally only `lo`.
Its exact source is retained as
[container-core-probe-initial.py](container-core-probe-initial.py), matching the
original source-snapshot.json checksum. That file is historical evidence only;
use the corrected probe and `verified/` records for continuation.

LinuxKit also exposes inactive kernel tunnel interfaces under network `none`.
The [network diagnostic](network-diagnostic.json) confirmed that inventory and
an empty IPv4 route table. The corrected probe checks active interfaces/routes
instead of requiring a single interface name; Docker NetworkMode=none and all
other isolation flags were retained. Initial failure logs and original snapshot
hashes are preserved, and corrected runs have separate `verified/` evidence.

## Remaining qualification

This stage does not install or test Node, Chromium, FFmpeg, transcription/model
dependencies, real editorial orchestration, style planning, previews or masters.
The probe explicitly inventories those unavailable tools. It does not exercise
HTTP, database/queue durability, storage, actual browser 2 GB transfer, private
media retention or any production account/allowance.

Next technical work remains the complete pinned media-worker candidate and real
authorized EN/ID pipeline, followed by the private browser upload/recovery path.
Representative human footage/reference permission and quality review remain open.
Do not select a cloud provider, invent production limits, close D-01 to D-11,
start LAUNCH-02 or mark LAUNCH-01 accepted from this preflight.
