---
title: 'LAUNCH-01 local Docker core preflight'
type: 'chore'
created: '2026-11-21'
completed: '2026-11-22'
status: 'done'
route: 'oneshot'
baseline_commit: 'b3f1f3192f89847efe1fdc5ed0aa3634b67cd263'
context: []
---

<frozen-after-approval reason="continued release preparation; user made local Docker available">

## Intent

Confirm the newly available Docker Desktop environment and begin the independent
local portion of LAUNCH-01. Run the existing three domain demos and 70 stdlib
contract tests in two fresh, bounded, non-root Linux containers using one
immutable Python image and a read-only allowlisted source snapshot. Record exact
runtime/image/source identity, outcomes, isolation, timings and cleanup evidence.

This is a small local infrastructure preflight, not acceptance of the full
LAUNCH-01 worker, stack or production runtime. Node/browser/FFmpeg/model pipeline,
authorized human/reference media, private browser upload and actual media-worker
retry remain unqualified. No engine/product-policy/UI edits, new cloud resources,
paid calls, production access, commits, pushes or unrelated container cleanup.
Preserve all prior working changes and append the new checkpoint.

</frozen-after-approval>

## Implementation Notes

- Docker info now succeeds: context desktop-linux, Linux aarch64, Docker 29.8.2,
  10 CPUs and 8,319,504,384 bytes VM memory. This is diagnostic capacity, not a
  selected production envelope.
- Intent gaps: none for this bounded preflight. Media/production decisions stay
  outside it. Local image caching and disposable containers are reversible;
  no cloud or production side effects are permitted.
- Footprint: a small archived probe and evidence/recipe under the existing release
  folder's evidence/launch-01, this implementation note, and current navigation/
  checkpoint updates. No new application API or general Docker-management tool.
- User authorization and the existing handoff allow ordinary reversible local
  preparation without another per-package approval or dirty-tree prompt.
- The public Python base was pulled successfully and pinned by repository digest.
  Initial two probes failed before tests because LinuxKit exposes inactive
  default tunnel interfaces even with Docker NetworkMode=none. Both containers
  were removed. Raw failed attempts are retained; a network diagnostic confirmed
  no IPv4 routes. Correct the probe to check inactive non-loopback interfaces and
  empty routes, while preserving the Docker network/isolation limits unchanged.
- Corrected probe passed in two new containers: each 3 demos and 70 contract
  tests without skips, Python 3.12.16, Linux aarch64. Both use identical source
  hashes matching HEAD and the same immutable image, with distinct identities
  and fresh HOME/scratch. Inspection verified isolation and all task containers
  were removed. The original failed evidence is retained separately.
- Updated current handoff/log status to LAUNCH-01 in progress, local core
  preflight verified; full media-worker and browser acceptance remain open.
- Review corrections added a fixed reconstruction/replay recipe, actual snapshot
  inventory checks and isolated Python startup, native unittest count enforcement,
  and structured failure/partial-output reporting. No general Docker management
  API or configurable job system was added.
- Final replay passed two real 3-demo/70-test runs and four explicit diagnostic
  fault cases. The first fault simulator was too broad and intercepted uname;
  its source/results were retained, targeting was corrected, and every case was
  rerun. Current probe/runner fingerprints match the reviewed execution record.
  All recorded task run labels have zero containers remaining.

## Review Triage Log

| Finding | Verdict | Evidence and disposition |
| --- | --- | --- |
| Missing snapshot reconstruction recipe | medium | Recorded argv alone relied on temporary paths. Patched with a fixed, copyable replay procedure that reconstructs committed allowlisted blobs, verifies hashes, writes inputs.json, sets modes, generates new IDs and preserves fresh output. Its actual execution was verified. |
| Undeclared files/ancestor symlinks can execute during imports | medium | The old code checked only declared paths; an added __init__.py was outside those checks. Patched actual root/hosted inventories and symlink rejection before imports; isolated Python startup excludes workspace startup modules. Extra-file and ancestor-symlink fault cases both reject before any domain check. |
| Exit code does not enforce 70 tests/no skips | medium | True for the initial probe. Patched native unittest counters requiring 70/0/0/0 plus zero expected failures/unexpected successes. Both actual suites satisfy them; a mocked zero-exit skipped result is rejected. |
| Failure can lose partial check output | medium | Initial precondition failure emitted only a traceback and a later timeout could lose completed checks. Patched structured stage/error reports and timeout output preservation; a focused timeout case confirms the completed first check and partial next output survive. Per-case runner evidence is persisted before later work. |
| Initial failed probe not durably archived | false | The archive was added while review ran: evidence/launch-01/container-core-probe-initial.py has SHA-256 1d6bb36c1c815813a33453e6982df0bc10f82e8872e564ded169edafb1f09eb0, exactly matching the initial snapshot. Pre-review successful probe and first replay sources are also archived. |
