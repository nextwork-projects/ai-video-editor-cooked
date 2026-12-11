---
title: 'Story 1.5: Upload and validate one raw footage file'
type: feature
created: '2026-11-21'
status: done
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: [oversized]
deferred: []
baseline_commit: '77c8be40bf77405cc5cc503bc9bfba1b2751cc8e'
baseline_revision: '77c8be40bf77405cc5cc503bc9bfba1b2751cc8e'
---

<intent-contract>

## Intent

**Problem:** Saved projects have no safe raw-video intake. A creator must be able to associate one validated source without losing saved work or changing account usage.

**Approach:** Extend the callable hosted application foundation with owner-scoped upload intents, bounded streaming to private local storage, configured validation of actual media, conditional source attachment, and retryable partial cleanup.

## Boundaries & Constraints

**Always:** Derive account/program from trusted identity and admission composition. Authorize ownership and active admission before reading bytes and recheck before attachment. Fixed purpose is `raw_footage`; references cannot enter this path. Receive exactly one file, counting server-read bytes against the inclusive decimal maximum of 2,000,000,000. Require declared length and exact completion so truncated transfers cannot finalize. Stage privately under server-generated opaque identifiers. Finalize immutable content before atomically attaching it only if the owner-scoped project's source is still empty. Preserve all other project fields and usage. A completed retry returns its existing outcome while authorized. Upload expiry and media acceptance/timeouts are supplied at composition. Reject missing validation configuration and unavailable tools safely. Remove rejected/interrupted/unattached objects or retain an explicit cleanup-pending state and allow cleanup retry. Cleanup must never remove an attached source.

**Completion surface:** Callable `hosted/uploads.py` service with real filesystem staging and configured FFprobe/FFmpeg validation, integrated with the actual project store and exercised through that public service. Configuration explicitly selects accepted containers/codecs and whether audio is required; fixtures demonstrate configuration without choosing production media policy. Validate metadata and decode actual video with bounded subprocess execution. No duration limit is introduced. HTTP/session adapters, browser controls/progress, deployed private object storage, durable intents/restart reconciliation, deletion generations and production resource qualification remain documented gates under AR-1, AR-9, AR-10, DEP-1 and DEP-2, consistent with story 1.4's callable completion surface.

**Never:** Replace an existing source, create projects, start jobs, mutate stages/instructions/results, consume master usage, treat filenames/MIME/declared length as media proof, expose paths as public object references, inherit local editor auto-start behavior, or claim deployed end-to-end upload verification.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Success / retry | One accepted complete video, empty owned project | One source association and stable completed outcome | No second object on completed retry |
| Size / count | Exactly maximum; maximum plus one; zero/multiple files; misleading length | Equality permitted; invalid count/oversize/truncation rejected | Recovery guidance; no source/work/usage changes |
| Access / purpose | Foreign account/program/project/intent, admission lost, reference purpose | Denial before reading or publishing | Foreign and absent identifiers reveal no private data |
| Existing / competing | Occupied source or simultaneous intents | Existing source preserved; at most one winner | Losing attempt's object cleaned |
| Media failure | Invalid/audio-only/rejected codec, missing tool, timeout | Fail closed on actual bytes | Retry with supported video/configured service |
| Interruption / expiry | Read error, incomplete transfer, abandoned intent | Unattached bytes removed or cleanup-pending | Explicit retry; repeated cleanup safe |
| Publication / cleanup fault | Storage, validator, attachment or removal failure | No dangling published reference; attached winner retained | Failed cleanup stays discoverable and retryable |

</intent-contract>

## Code Map

- `hosted/projects.py:42` immutable `Project.source`; `ProjectStore` at 107, `InMemoryProjects` at 135, `by_id` at 201. Add conditional source association under its existing `RLock`; follow `create_if_allowed`'s prepare-before-publication pattern. Project records remain slot authority.
- `hosted/projects.py:241` `Projects.open` hides foreign IDs; `_authenticated` validates `Principal` against accounts. `hosted/access.py:244` provides trusted `Principal`, with account directory at 279.
- `hosted/admission.py:398` composition-bound program; `Admission.evaluate` at 436 supplies editing denial/guidance. `hosted/entitlements.py:197` supplies usage audit snapshots. Upload is not a new quota action.
- `hosted/test_projects.py:38` real composition and fault/concurrency testing patterns; `.github/workflows/check.yml:13` minimum Python 3.9 hosted job and line 59 media-tool jobs; `tests/demos.sh:24` registers hosted checks.
- Read-only evidence: `plugins/ai-editor/lib/ai_editor/home.py:2953` starts local work after upload and must not be reused. `assets.py:37` uses binary 2 GiB and is not this story's limit. Do not alter the local editor or landing site.

## Tasks & Acceptance

**Execution:**

- [x] `hosted/projects.py`: add owner/program-scoped atomic attach-if-empty operation, preserving every other field and preventing concurrent overwrites.
- [x] `hosted/uploads.py`: implement upload service, typed outcomes/configuration, bounded streaming, private local object adapter, actual-media validator, expiry and retryable cleanup using existing identity/admission boundaries.
- [x] `hosted/test_uploads.py`: exercise every matrix row through real composition, exact boundary streams, fault injection and thread contention; add required real-media fixtures using FFmpeg where available.
- [x] `.github/workflows/check.yml` and `tests/demos.sh`: register stdlib contract checks and real-media checks on supported media-equipped jobs.
- [x] `hosted/README.md`: document composition, supported configured fixture behavior, transaction/cleanup invariants, and remaining production gates. Update sprint tracking and run record.

**Acceptance Criteria:**

- Given an admitted owner and an empty saved project, when the public upload service receives one complete accepted video at or below 2,000,000,000 bytes, then reopening restores its one source and reports completion without dispatching editing.
- Given rejected, interrupted, expired or competing uploads, when the public service and cleanup finish, then prior project data and account usage remain identical and every unattached object is removed or explicitly pending retry.
- Given a foreign or no-longer-admitted caller, when intake or completion is attempted, then private source data is not exposed and no source is attached.

## Spec Change Log

## Review Triage Log

### 2026-11-21 - Review pass

- Verdicts: 14 findings; high 0, medium 9, low 3, false 2, maybe-false 0. Nine grouped patch entries (seven medium, two low); three rejected findings; no deferred review findings.
- Findings, in report order:
  - `[false]` `[reject]` I1, callable versus complete creator-facing upload: the report describes two possible delivery surfaces rather than a demonstrated defect. The story's service ACs and the completed story 1.4 callable foundation establish this iteration's service surface; UX, durable/deployed transport and production qualification remain explicit integration gates. No claim of browser or deployed end-to-end completion is made. The report's broader product observations are retained as residual limits.
  - `[medium]` `[patch]` V1, late-corruption regression gap: the reviewer inserted first-frame-only decoding and all 40 tests still passed. Add a public-service fixture whose valid opening and corrupt later frames distinguish complete decoding; require preserved work/usage and cleanup. Patch requested.
  - `[medium]` `[patch]` V2, secondary-stream codec regression gap: the reviewer restricted both codec loops to first streams and all 40 tests still passed. Add valid-first/disallowed-second video and audio cases through the upload service. Patch requested.
  - `[medium]` `[patch]` E1, allocation ownership lost when descriptor wrapping and unlink fail: source inspection and parent fault injection confirm exclusive creation precedes intent ownership. Grouped with E2/B4; preserve ownership and repeatable cleanup without touching collisions. Patch requested.
  - `[medium]` `[patch]` E2, false cleanup completion after allocation failure: the parent reproduced `upload_failed`, `cleanup_pending=False`, one orphan `.part` and an empty cleanup inventory. Same root as E1/B4; add the failure-and-recovery regression. Patch requested.
  - `[medium]` `[patch]` B1, indirect format reads outside the uploaded object: configured `concat` is passed to both subprocess whitelists, and `file` permits the manifest's second local video. Restrict the existing container configuration to supported self-contained formats and regress indirect inputs. Patch requested.
  - `[medium]` `[patch]` B2, metadata-only required audio: acceptance checks `bool(audio)` while decoded validation checks video frame counters only, so an empty audio track satisfies the configured policy. Require actual decoded audio and cover the empty-track case. Patch requested.
  - `[medium]` `[patch]` B3, supplemental artwork wrongly excludes supported video: `all(... and not attached_pic for stream in videos)` rejects every file containing artwork despite a real supported video stream. Separate the real-video requirement from all-stream codec validation, preserving rejection of artwork alone. Patch requested.
  - `[medium]` `[patch]` B4, orphaned staging allocation: same independently verified root/outcome as E1/E2; one ownership/cleanup correction and regression cover all three findings. Patch requested.
  - `[low]` `[reject]` B5, retained terminal intents and linear collision scans: records are retained in this process-local foundation, and completed retries are explicitly stable after expiry. The reviewer supplied no ordinary-use exhaustion or measured performance failure. A new retention window/index lifecycle would add policy and complexity beyond a direct correction; production resource and durable-state qualification remains open.
  - `[medium]` `[patch]` B6, expired EOF still runs media validation: the parent advanced the clock only on EOF and reproduced `upload_expired` after one validator call. Move/check expiry across EOF and validation boundaries so expired bytes do not trigger expensive work. Patch requested.
  - `[low]` `[patch]` B7, clock failures escape status/maintenance: parent fault injection reproduces uncaught `OSError` in both calls. Extend existing unavailable handling and isolate per-intent reconciliation failure while retaining later retry. Patch requested.
  - `[low]` `[patch]` B8, duplicate mandatory real-media CI execution: the explicit workflow step and the subsequent demo entry run the same suite. Remove the standalone duplicate and preserve the demo runner's mandatory check. Patch requested.
  - `[false]` `[reject]` B9, structured deferrals claimed inconsistent: `deferred` is the workflow's append-only list of deferred review findings, not a catalog of all product integration gates. Those gates are explicitly documented in the intent, README and run results. Editing the build spec to relabel them is also excluded by review routing.

Patch completion: the original implementation subagent could not reconnect to its provider (`ENOTFOUND api.xingchiapi.com`) and left no partial repair edits. The parent applied the requested corrections, as permitted by step-04 when re-engagement is unavailable.

- V1: added valid-opening/late-corruption media; a first-frame-only mutation now fails the new test.
- V2: added accepted-first/disallowed-second video/audio fixtures; a first-stream-only mutation now fails the new test.
- E1, E2, B4: allocation ownership is recorded inside the object adapter immediately after exclusive creation. Cleanup removes only allocated/finalized objects, including wrapping failures. The fdopen-plus-unlink regression reports pending cleanup and reconciles successfully; collision tests still pass.
- B1: container configuration permits only the adapter's explicit self-contained demuxers; concat/HLS/DASH/image-sequence configuration is rejected, and an ffconcat upload is rejected. Product media acceptance still requires explicit composition.
- B2: required-audio decoding uses FFmpeg's empty-output-stream failure condition. A real MP4 with AAC metadata but no samples is rejected, while the same video validates when audio is optional.
- B3: at least one genuine video is required independently of supplemental artwork. Supported video plus cover art succeeds, cover-only input fails, and every codec remains checked.
- B6: expiry is checked after reads including EOF, and before validation/finalization. The late-EOF test verifies no validator invocation.
- B7: status catches clock failure as unavailable; reconciliation isolates failed intents and successfully retries later, without preventing other intents from expiring.
- B8: removed the duplicate standalone CI media step. The demo runner still requires media tools and executes the real-media suite once per matrix job.

## Design Notes

User explicitly authorized continuing with the available background subagents, overriding the workflow's synchronous-only restriction. All dependent steps still wait for subagent results. The prior halted-run artifact is historical and is not a blocked story specification.

Separate object and project stores cannot promise a cross-store transaction. Complete immutable objects first, conditionally attach once, and reconcile only unattached objects. Keep cleanup authority distinct from response delivery so a post-publication exception cannot delete the winner.

Implementation uses process-local intent locks and the actual project store's conditional source publication. Host maintenance inventories pending cleanup and retries expiry/removal independently of admission. Opaque-key collisions preserve prior objects; uncertain attachment reads retain bytes until reconciliation. Exact-boundary checks stream all 2,000,000,000 bytes through the service while using sparse filesystem writes to avoid allocating 2 GB of blocks. Rejection fixtures contain saved instructions/results and prior master consumption to verify preservation.

## Verification

- `python3 -m unittest hosted.test_projects hosted.test_uploads`: existing project regressions and upload matrix pass, including minimum Python 3.9.
- Real-media upload suite with FFmpeg and FFprobe installed: generated valid, invalid and unsupported video behavior verified through the public service.
- Existing hosted access/admission/entitlement demos: pass.
- `python3 tests/check_plugins.py`: compare with recorded baseline of 217 findings.
- `bash -n tests/demos.sh` and `git diff --check`: pass on changed artifacts.

Implementation verification on 2026-11-21: all 40 project/upload tests passed on Python 3.15.0
and Python 3.9.6, including all five real-media tests without skips. The separate
`python3 -m hosted.test_uploads --require-media` command passed. Entitlement/access/admission
demos and shell/diff checks passed. Plugin checks reported the unchanged baseline of 217
pre-existing findings. The full unrelated demo runner was not executed; hosted commands were
verified directly. Parent workflow review remains pending; all production gates above remain open.

Parent verification independently passed all 40 tests on Python 3.9 and 3.15, the five required-media checks, all three hosted demos, shell syntax and staged whitespace checks. Plugin output is identical to the 217-finding baseline. Matrix audit: success/retry is covered by `test_success_reopen_stable_retry_preserves_work_and_usage`; size/count by `test_decimal_boundary_streams_use_server_read_bytes` and invalid-count/exact-completion tests; access/purpose by identity, foreign-scope and admission-loss tests; competing sources by competing-intent/same-intent tests; media failure by all five real-media checks; interruption/expiry by read-error, expiry and abandoned-intent tests; publication/cleanup faults by finalization, committed-then-exception and uncertain-attachment tests. Every covering test ran and passed without skips.

## Auto Run Result

Status: done for the callable service iteration. One owned raw source is streamed, counted, validated and atomically attached without changing existing saved context, project slots or master usage. Rejected and interrupted attempts have safe retryable cleanup.

Files changed:

- `hosted/uploads.py`: upload intents, authorization, streaming/expiry, media policy/decoding, private objects and cleanup.
- `hosted/projects.py`: conditional owner-scoped source attachment under the store lock.
- `hosted/test_uploads.py`: contract, fault, concurrency, exact-byte and real-media coverage.
- `.github/workflows/check.yml`, `tests/demos.sh`: minimum-Python contracts and mandatory media checks.
- `hosted/README.md`: composition, adapter constraints, state/cleanup guarantees and production gates.
- Story spec, run record and `sprint-status.yaml`: workflow evidence and completion tracking.

Review: 14 findings triaged individually above. Nine grouped entries patched (high 0, medium 7, low 2); none deferred. I1 was rejected because it described the explicitly disclosed service/product integration boundary without a demonstrated service defect. B5 was rejected as a low-impact process-local retention observation whose proposed lifecycle policy added complexity without an ordinary-use failure. B9 was rejected because structured `deferred` contains review findings, while integration gates are documented separately; its proposed fix edited this build's spec.

Verification after repairs: 49 project/upload tests pass on Python 3.9.6 and 3.15.0, including ten real-media tests without skips. The required-media command also passes. First-frame-only and first-stream-only mutations are caught by the new regression cases. All three hosted demos, shell syntax and whitespace checks pass. Plugin check retains exactly the 217 baseline findings. The complete unrelated demo runner was not executed.

Follow-up review recommended: true, because seven medium entries were patched in this first pass. Specific remaining validation risk: the new required-audio/cover-art behavior and demuxer restrictions were exercised on local macOS FFmpeg 9.0.2, but portability across CI operating systems and their FFmpeg builds has not been observed. A focused follow-up should inspect those policy interactions and platform results.

Residual limits: this is callable foundation completion, not a deployed creator-facing upload feature. HTTP/session/multipart enforcement, accessible browser controls and progress, durable intents/restart cleanup, deployed private storage, deletion coordination, bounded terminal-state retention, production media policy and resource qualification remain open integration/release gates. Exact byte-boundary streaming uses sparse local fixtures; no deployed 2 GB network transfer or production-sized full-media decoding was verified. No push or deployment is part of this run.
