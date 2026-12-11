---
title: 'LAUNCH-00 release baseline and diagnostic fixtures'
type: 'chore'
created: '2026-11-21'
status: 'done'
route: 'dispatch'
baseline_commit: 'b3f1f3192f89847efe1fdc5ed0aa3634b67cd263'
review_loop_iteration: 0
context:
  - '{project-root}/AGENTS.md'
  - '{project-root}/docs/UPSTREAM-SYNC.md'
  - '{project-root}/_bmad-output/specs/spec-kembar-early-access-launch/START-HERE.md'
  - '{project-root}/_bmad-output/specs/spec-kembar-early-access-launch/SPEC.md'
  - '{project-root}/_bmad-output/specs/spec-kembar-early-access-launch/execution-plan.md'
  - '{project-root}/_bmad-output/specs/spec-kembar-early-access-launch/ui-cleanup.md'
---

<frozen-after-approval reason="user authorized LAUNCH-00 implementation and conditional LAUNCH-01">

## Intent

**Problem:** Release planning exists but its current baseline, available resources,
fixture provenance and decision readiness have not been qualified. A fresh session
must distinguish implemented callable behavior from hosted release evidence.

**Approach:** Complete LAUNCH-00's independent evidence preparation using local,
nonbillable checks and reproducible synthetic diagnostic fixtures. Record all
unresolved owner decisions and resource gates honestly. Start LAUNCH-01 only when
its dependencies/resources are available and authorized; otherwise record the
specific next task without inventing a stack or production approval.

## Boundaries & Constraints

**Always:** Preserve confirmed FR-1 to FR-23, engine behavior, notices, original
planning documents and unrelated work. Keep synthetic diagnostic media separate
from representative human-footage and commercial-rights acceptance. Existing
untracked release documents are authorized context, not disposable work. Current
user authorization overrides routine workflow approval pauses and branch prompts.

**Never:** Deploy, activate payments, incur cloud costs, create repositories,
commit/push, expose local editor servers, weaken tests, globally rebrand, alter
sprint completion, or claim LAUNCH-01 from local tests. Leave creator UI changes
for LAUNCH-02 as required by ui-cleanup.md. Do not download models or use keys.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
| --- | --- | --- | --- |
| Synthetic pack | Explicit new output directory; local FFmpeg/ffprobe | Private reproducible media, original EN/ID scripts, manifest with purpose, digest, rights scope and limitations | Missing tools fail clearly; no network fallback |
| Occupied output | Existing output directory | Refuse without replacing files | Nonzero exit, original contents unchanged |
| Negative fixtures | Invalid bytes, video without audio, silent audio, truncated transfer | Distinct manifest roles and verified intended media properties | Never label these speech-quality or real-browser evidence |
| Size cases | Existing hosted exact-boundary/interruption tests | Link the actual tests and synthetic scope in the fixture record | Do not create/claim a valid 2 GB browser fixture from sparse bytes |

</frozen-after-approval>

## Code Map

- `hosted/README.md`: callable-service boundaries and current test commands.
- `hosted/test_uploads.py`: existing boundary, interrupted-stream and real-media tests; reuse as evidence without editing domain code.
- `plugins/ai-editor/PRINCIPLES.md`: engine/privacy baseline; preserve it.
- `tests/check_plugins.py`: existing static check; classify findings without changing its rules.
- `tests/launch_fixtures.py`: new standalone diagnostic generator, outside product runtime.
- `tests/test_launch_fixtures.py`: narrow regression checks for output safety and fixture evidence.
- `_bmad-output/specs/spec-kembar-early-access-launch/`: add dated baseline/decisions, fixture record, check logs and SESSION-LOG.md alongside the unchanged release contract.

## Tasks & Acceptance

**Execution:**
- [x] `tests/launch_fixtures.py`, `tests/test_launch_fixtures.py` -- generate/check synthetic diagnostic media using local FFmpeg and optionally installed macOS speech; keep all generated media outside git and refuse occupied destinations. Speech failures must remain explicit, not replaced with fake transcripts. Record runtime/tool provenance and local-test-only rights scope. Required negative pack works without speech tools. Avoid copying private caches, profile data, credentials or customer files.
- [x] `_bmad-output/specs/spec-kembar-early-access-launch/LAUNCH-00-baseline.md` -- reconcile confirmed and proposed D-01 to D-11, current code/tests, local resources, ready/blocked packages and first acceptance/evaluator proposal.
- [x] `_bmad-output/specs/spec-kembar-early-access-launch/fixtures.md`, `evidence/launch-00/` -- record commands, checksums, actual fixture coverage, limitations and unrun checks. No customer media or secret values.
- [x] `_bmad-output/specs/spec-kembar-early-access-launch/SESSION-LOG.md` -- record package status, canonical HEAD, changed/untracked paths, outcomes, blockers and exact next task.

**Acceptance Criteria:**
- Given baseline checks, when reported, then each has its actual command/result/log and baseline failures are classified without claiming green CI.
- Given the fixture pack, when verified, then generated valid/invalid/audio cases match their manifest, occupied output is protected, and missing representative footage or speech is explicit.
- Given unresolved production choices and unavailable worker/storage resources, when selecting the next package, then LAUNCH-01 remains gated and no unrelated epic is started.
- Given ui-cleanup.md, when recording dispositions, then all UI-01 to UI-14 remain assigned to hosted client implementation and local engine identifiers/controls are preserved.

## Implementation Notes

- User authorized this bounded package directly. No extra spec-approval pause is needed.
- Baseline checks run using the installed editor Python 3.12.15; system Python is 3.15.0. Docker daemon is unavailable; no resource was started or provisioned.
- Delegate only fixture tooling and its tests; parent session owns the dated evidence and checkpoint. This file states the complete implementation boundary for that delegation.
- Fixture tooling implemented and inspected. Parent reran all 13 new tests with no skips and independently verified the 11-file EN/ID speech pack. A missing UTF-8 issue in new tests was corrected; the plugin check remains exactly the original 217 findings.
- The requested LAUNCH-00 acceptance-material intake is not fully closed: representative authorized human footage/reference sets and genuine valid 2 GB browser media remain unavailable. This implementation spec covers the completed local diagnostic portion, not approval of the overall release package or LAUNCH-01.
- Final review routes bounded verifier/coverage fixes to the same implementation agent, including registration in tests/demos.sh. Parent adds only a current-checkpoint navigation note to START-HERE.md; no product contract is changed. Final checks distinguish that intentional handoff update from the six byte-preserved original source files.
- Review patches completed and read back: complete preflight before content reads, manifest-file checks, fixed direct formats, explicit structure/language/false-flag/private-mode checks, private incomplete-generation recovery evidence, and CI-runner registration. Parent reran all 24 fixture tests without skips, verified the unchanged real 11-file speech pack, generated/verified a fresh seven-file pack, and checked bash syntax. Final exact commands and fingerprints are in ../specs/spec-kembar-early-access-launch/evidence/launch-00/final-checks.json. This done status applies only to this bounded diagnostic implementation; LAUNCH-00 acceptance and LAUNCH-01 remain gated as recorded in SESSION-LOG.md.

## Review Triage Log

| Finding | Verdict | Evidence and route |
| --- | --- | --- |
| Blind 1: unsafe later source reference | medium | verify resolves a referenced item before that item's path/role checks. A crafted later entry can reach an external open. Patch: prevalidated index and fixed tone source; add no-external-read test. |
| Blind 2: malformed manifest structures | low | Root [] and null speech entries call .get on non-objects, escaping the CLI's controlled exception set. Patch: small explicit structural checks and CLI regressions. |
| Blind 3: EN/ID filename/language swap | medium | Script contents are checked against manifest language instead of filename identity; swapping both contents and metadata can pass. Patch fixed language bindings and mutation tests. |
| Blind 4: contradictory evidence flags | medium | Diagnostic-only false flags are emitted but not revalidated. Patch role-specific flags so a later modified manifest cannot claim transcript/transport/speech evidence incorrectly. |
| Blind 5: lost private permissions | low | The verifier never checks file/directory modes after generation. Patch POSIX-only exposure detection with no permission mutation; Windows ACL qualification remains unclaimed. |
| Blind 6: required encode failure recovery | low | Required encoding can leave a newly owned incomplete directory with no manifest or recovery record. Patch explicit private failure evidence and fresh-destination guidance; retain existing-output refusal. |
| Blind 7: missing automated invocation | medium | The existing demos runner and CI omit the new suite. Patch one invocation in tests/demos.sh; do not run the unrelated whole media suite to verify this registration. |
| Blind 8: untracked whitespace unchecked | false | The staged diff predates artifact-checks.json, which explicitly scans each new untracked text file for trailing whitespace/final newlines. The tracked-only diff command is labeled as such; the separate full-addition check resolves the alleged omission. Final checks will refresh both. |
| Blind 9: stale handoff progress | low | The existing read order mentions a checkpoint, but the prominent progress instructions remain historical. Parent patch adds a top checkpoint link/status qualification while preserving the original contract text. |
| Blind 10: tested implementation not fingerprinted | false | artifact-checks.json records SHA-256 for both tested new Python files and is linked from SESSION-LOG.md; it was added after the review diff snapshot. Final evidence will include refreshed fingerprints alongside final checks. Baseline HEAD is not represented as including untracked code. |
| Edge 1: indirect media demuxers | medium | Only file/pipe protocols are limited; automatic format probing can follow secondary media references before role rejection. Patch generated mov/aiff format whitelist for probe and both decode paths, with a focused indirect-manifest regression. |
| Edge 2: unsafe truncated source | medium | Same demonstrated reference-resolution defect as Blind 1. Group under its prevalidated index/fixed-source patch, without dropping this finding. |
| Edge 3: false-flag mutations | medium | Same ignored semantic flags as Blind 4. Group with its role-flag patch and regression coverage. |
| Edge 4: null speech object | low | Same uncaught .get path as Blind 2. Group with structural checks and CLI diagnostics. |
| Gap 1: safety tests absent from CI | medium | Reviewer traced check.yml to the explicit demos command list and demonstrated the suite is absent. Group with Blind 7's invocation patch. |
| Gap 2: successful speech length untested | medium | All 13 tests pass when shortest=True is mutated to False; success encoding is never reached by current speech mocks. Patch a deterministic >2s local synthesis substitute exercising real mux/decode and source/output duration assertions for both languages. |
| Parent: manifest-file symlink before JSON load | medium | verify reads manifest.json before checking that path's file identity. Include the manifest itself in no-symlink/regular-file/private-mode checks before JSON is read, grouped with the no-external-read correction. |

## Verification

- `~/.ai-video-editor/venv/bin/python -m unittest discover -s tests -p test_launch_fixtures.py -v`
- Generate a fresh pack in the approved session temp directory; verify FFprobe metadata, FFmpeg decode and manifest digests. Test optional EN/ID speech if available.
- Three hosted demos; 70 hosted project/upload/validator tests; required real-media suite; cut timeline/retake checks; plugin check.
- `git diff --check`; verify new document links and read back final checkpoint.
