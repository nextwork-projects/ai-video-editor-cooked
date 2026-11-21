---
title: 'Story 1.6: Delete a project without resetting render usage'
type: feature
created: '2026-11-21'
status: done
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: [oversized]
deferred: []
baseline_revision: '76248e6ab27de53b850f547f38106648a3af62ff'
---

<intent-contract>

## Intent

**Problem:** An authenticated creator cannot explicitly remove saved work to make room for another project. Deletion must preserve account-level render usage and prevent late work from reviving the project.

**Approach:** Add owner-scoped confirmation and deletion to the callable hosted service. Commit the removal and permanent project identity fence under the same store lock as claims and publication.

## Boundaries & Constraints

**Always:** Use the authenticated owner and composed admission program, as for `saved` and `open`. Preview confirmation without mutation. Identify the project by its ID because project names do not exist in this core. Explain loss of access to the project's source and results through that project, unchanged account render usage, and no change to separately saved styles. Require an explicit confirmation bound to the same owner, program, project and displayed project contents. Reconfirm if those contents changed. Keep existing owner control available after editing admission lapses. An unsuccessful transition preserves the saved record and capacity and returns actionable recovery guidance. Commit tombstone and slot release together. Never reuse a retired project ID or let a retried create command for that record silently create a replacement. A fresh create still resolves effective capacity. Run project-scoped publication under the same fence, so an earlier committed result can precede deletion and a later attempt cannot publish or consume. Already recorded master events survive unchanged.

**Never:** Imply physical erasure, change saved styles, promise post-deletion access to a master elsewhere, change a grant or entitlement rule, or implement the render pipeline. This iteration implements logical deletion in the same callable, process-local core as 1.4/1.5. DEP-4 explicitly leaves production asset/master retention, physical erasure and backup handling unresolved. The service can state what it actually does without picking those policies. HTTP/session boundaries, accessible browser confirmation and pending/retry UI, durable transactions/tombstones and real worker/master integration are production gates. Retain previously attached bytes for the unresolved retention decision. A late upload that never attached follows existing retryable partial cleanup.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Preview or dismissal | Owner with saved work | Confirmation identifies project and effects. Dismissal leaves project, slot and usage untouched | No implicit approval |
| Confirmed removal | Current confirmation for owned project | `saved` loses one record, `open` hides it, and a fresh claim can use freed capacity subject to policy | Same confirmed retry has a stable outcome |
| Refused or failed | Foreign, missing, wrong-scope, stale confirmation or store failure before commit | Preserve state and usage | Generic unavailable for foreign/missing, retry or reconfirm for owner failure |
| Old traffic | Replay of deleted create, retired ID collision or late upload/publication | No recreation or stale write. Late unattached upload is cleaned or remains retryable | Reject old work without affecting replacement |
| Concurrent publication | Project write or deletion wins the same lock | Earlier committed project write is respected and can stale a confirmation. Later write cannot publish or consume | No slot or usage change reported falsely |

</intent-contract>

## Code Map

- `hosted/projects.py:42` immutable `Project`; `:97` `SavedWork`; `:107` `ProjectStore`; `:142` `InMemoryProjects`. Its `RLock` protects record reads, slot counts, create replay and `attach_source_if_empty` (`:218`). Add a scoped deletion contract and prepare its outcome before publication, following `create_if_allowed` at `:180`. Use the same lock for a narrow trusted publication fence for subsequent project writers. The live/tombstone decision must remain authoritative across claim, open and attachment. Check scoped ownership via `Projects._authenticated` (`:266`) and the composition-bound program. Keep master history delegation (`:165`) and quota resolution (`:200`) intact.
- `hosted/uploads.py:249` denies missing records, `:289` distinguishes attached data from failed attempts, `:318` rechecks ownership, and `:371` conditionally attaches. Verify genuine upload/delete contention. If upload handling needs a change, preserve any source that already attached before deletion and clean only the losing unattached candidate. Do not add a request-accessible erasure path.
- `hosted/test_projects.py:38` and `hosted/test_uploads.py` have compose-and-test patterns, including barriers, real temporary storage and injected failures. Add regression tests in the existing suites so their CI commands remain valid. `hosted/README.md:198` documents project store composition and the deferred master-publication contract.

## Tasks & Acceptance

**Execution:**

- [x] `hosted/projects.py`: implement explicit owner-confirmed deletion, typed outcomes and atomic project fencing. Keep tombstone identity/replay metadata free of saved working content. Ensure fault and retry semantics agree with actual commit state.
- [x] `hosted/uploads.py`: adjust deletion-sensitive cleanup only where needed to distinguish an unattached candidate from a committed source. Keep existing size, validation and authorization behavior.
- [x] `hosted/test_projects.py` and `hosted/test_uploads.py`: verify the matrix through public service calls, real project and upload composition, and deterministic concurrent/fault cases. Exercise the trusted publication fence with a test publisher that would append usage only if its current project can still publish.
- [x] `hosted/README.md`: document callable confirmation, completion and recovery behavior, identity fences, and unresolved deployment/retention work. Update sprint tracking only on verified completion.

**Acceptance Criteria:**

- Given an authenticated owner and saved project, when the callable confirmation is requested or dismissed, then it identifies the project, explains the implemented source, result, style and usage effects, and shares the same saved capacity and records before and after dismissal.
- Given a confirmed deletion commits, when the owner returns to Saved work and makes a fresh claim, then the deleted project is unavailable, the replacement can use freed capacity under the effective policy, and the entire account master history and allowance are preserved.
- Given denial, stale confirmation or an interrupted precommit transition, when the caller returns to Saved work, then the original work and occupied slot remain visible to the owner, failure gives a recovery path, and usage is preserved.
- Given project work is underway at deletion, when its late result attempts publication, then it cannot attach to the old project, affect a replacement, or append usage after deletion. A publication that committed first keeps its recorded consumption.

## Spec Change Log

## Review Triage Log

### 2026-11-21 - Review pass

- Verdicts: 19 findings; high 0, medium 9, low 4, false 6, maybe-false 0. Nine grouped patch entries (six medium, three low); seven rejected findings. Grouped duplicates retain individual rows below.
- Findings, in layer order:
  - `[false]` `[reject]` I1, displayed confirmation/cancellation surface: the auditor describes the full product and callable-service readings without a demonstrated defect in the implemented service. Existing completed 1.4/1.5 foundation, the unselected transport/UI stack, and this session's explicit continuation of the disclosed callable scope establish the iteration being completed. Preview identifies the project and consequences; dismissal makes no mutation. Browser interaction is an explicit remaining deployment gate, not a claimed verified feature.
  - `[false]` `[reject]` I2, rendered Saved work/pending/recovery: callable Saved work and honest recovery outcomes are exercised, including contending replacement claims. No browser surface exists or is claimed. This is the same independently disclosed integration boundary as I1, not evidence that the service returns incorrect capacity or recovery.
  - `[false]` `[reject]` I3, actual master-worker publication absent: the project supplies the shared publication fence and tests actual upload/deletion races; the test publisher explicitly exercises the future composition contract. Epic 6 owns real rendering and master registration. No real worker integration is claimed. The separate concrete reentrant test-publisher defect is E2 and remains actionable.
  - `[false]` `[reject]` I4, restart durability absent: the callable in-memory adapter is explicitly process-local, consistent with the existing stores. The unselected durable adapter is documented as a deployment gate; the code makes no restart-persistence claim. Within-process interruption and lost replies have actual tests.
  - `[false]` `[reject]` I5, retained sources and separate master/style integration: DEP-4 already leaves physical erasure and post-deletion master retention unresolved. The service accurately describes loss of project access and does not mutate account-level usage or independently saved styles. No nonexistent download/style integration is claimed.
  - `[false]` `[reject]` I6, lost postcommit reply versus failed deletion: an unknown reply after a successful store transition is not a failed transition. The uncertain outcome explicitly instructs checking Saved work, and exact replay resolves the commit. Precommit failures preserve the record and capacity, as the story requires.
  - `[medium]` `[patch]` V1, retired-command scope regression gap: the verification reviewer demonstrated an unscoped-tombstone mutation survives all 71 original tests and blocks other account/program claims. Grouped with B6; added public-service cross-scope retirement regression. The parent confirmed the new test rejects that mutation.
  - `[medium]` `[patch]` V2, live publication scope regression gap: the verification reviewer demonstrated removing fence scope checks survives all 71 original tests. Grouped with B7; added live-project wrong-account/wrong-program assertions with unchanged histories. The parent confirmed the new test rejects that mutation.
  - `[medium]` `[patch]` E1, successful late attachment reply exposes deleted source: parent reproduction returned completed/source after deletion while status denied access. Grouped with B1; added final admission/live-ownership checks after attachment and a delayed-success regression. The reproduction now returns denied with no source while committed bytes survive.
  - `[low]` `[patch]` E2, test publisher consumes after same-thread callback deletion: parent reproduction observed one consumption after callback deletion. Added a current-record recheck after the callback and regression; the reproduction now refuses publication and consumes nothing. This changes only the test helper.
  - `[medium]` `[patch]` B1, successful late attachment reply: same parent-reproduced defect as E1; the final ownership check and delayed-success regression fix both reports, with attached bytes retained.
  - `[medium]` `[patch]` B2, caller loses cleanup-pending truth: deletion during validation plus failed removal returned a false pending flag. The authorized in-flight denial now preserves the known pending flag without a source or intent identifier; an explicit foreign-caller regression verifies no cleanup-state disclosure.
  - `[medium]` `[patch]` B3, identity-store exceptions bypass recovery: accounts.by_id failure previously leaked OSError from both deletion methods. Moved identity lookup into their existing exception translation and added no-mutation/recovery regressions; ordinary authentication errors remain intact.
  - `[low]` `[patch]` B4, committed retry unnecessarily reads clock: exact committed retries previously failed during clock outages. The existing store operation now receives the bound clock and evaluates it only for live confirmed deletion. Exact committed retry succeeds without clock access; precommit clock failure still preserves work.
  - `[low]` `[reject]` B5, growing linear scans across tombstones: the scans are present, but no ordinary-use performance defect or measured threshold is demonstrated in this process-local foundation. Adding multiple transactional indexes and maintenance obligations exceeds a direct correction for an unlikely present-day defect. Durable indexing and resource qualification remain production adapter concerns.
  - `[medium]` `[patch]` B6, retired-command isolation tests: same verified gap as V1; the new cross-account/program regression covers both reports and rejects the unscoped mutation.
  - `[medium]` `[patch]` B7, live publication scope tests: same verified gap as V2; the new live-project scope regression covers both reports and rejects the unscoped mutation.
  - `[low]` `[patch]` B8, concurrent deletion test need not overlap: replaced fast submissions with a paused tombstone publication and observed lock contention. The test now verifies exactly one tombstone write and two stable results.
  - `[medium]` `[patch]` B9, conditional attachment lock regression gap: added deterministic tests of both critical-section lock orders, preserving committed bytes and rejecting late attachment without resurrection or replacement mutation. The parent independently confirmed that splitting attachment locking makes the new regression fail.

Parent reproductions are saved in the temporary `story-1-6-review-reproductions.py` artifact. All nine grouped patch entries were completed by the original implementation agent, then independently verified by the parent. No review findings were deferred.

## Design Notes

The project record is the slot hold. Replace its live authority with a tombstone in the store transition so an upload intent or idempotency key cannot bind to a replacement. The master history is account-scoped and independent of that transition. Composition and deployment of real workers must use this same publication fence transaction when their story lands.

Implementation: previews return an immutable displayed snapshot and stateless signed binding. Tombstones retain only identity, deletion time and opaque replay metadata. The trusted `publication_fence` context holds the same re-entrant store lock across publication and consumption. Unknown postcommit replies return recovery guidance without asserting a still-occupied slot. An uncertain attachment followed by deletion retains bytes and stays pending for trusted reconciliation/retention policy; absence of a live project is not proof that its source never attached.

## Verification

- `python3 -m unittest -v hosted.test_projects hosted.test_uploads`: all callable regressions and deletion cases pass, including the media suite when tools are available.
- `/usr/bin/python3 -m unittest -v hosted.test_projects hosted.test_uploads.UploadTests hosted.test_uploads.ValidatorTests`: verify the installed minimum Python 3.9 if present.
- `python3 -m hosted.test_uploads --require-media`, existing hosted demos, and `git diff --check`: pass.
- `python3 tests/check_plugins.py`: compare output against the story 1.5 baseline of 217 findings.

Executed on 2026-11-21: the full project/upload suite passed 71 tests with no skips; the Python 3.9.6 stdlib invocation passed 61 tests. Required media invocation passed all 10 real-media tests. All three hosted demos and `git diff --check` passed. Plugin checks exited 1 with exactly 217 findings, matching the specified pre-existing baseline.

Matrix coverage: preview/dismissal and confirmed removal have dedicated service tests; refusal/recovery tests cover identity, scope, stale and tampered confirmations, clock/preparation/store failures and lost postcommit replies. Retired-command replay, ID collisions, real upload/delete races and retryable partial cleanup cover old traffic. Deterministic contending-lock tests cover both publication/deletion orders and deletion/replacement claim serialization.

Parent verification independently passed all 71 project/upload tests without skips, all 61 minimum-Python contract tests, all 10 required-media tests, the three hosted demos, shell syntax and staged whitespace checks. Plugin output retains the 217-finding baseline. Matrix audit matched each row to executed tests: confirmation preview/dismissal; confirmed removal/history; refusal/recovery and precommit faults; retired create/ID collisions and actual upload/delete contention; and both publication/deletion lock orders. The unrelated full editor demo runner was not executed.

Final verification after review repairs: 80 project/upload tests passed on Python 3.15.0, with no skips; 70 contract tests passed on Python 3.9.6; the required-media command passed all 10 tests. All three hosted demos, shell syntax and whitespace checks passed. Plugin output is identical to the recorded 217-finding baseline. The five parent fault/race reproductions now show the intended outcomes. Independent mutations removing tombstone scope, removing live publication scope, or splitting attachment locking each fail the corresponding new regression.

## Auto Run Result

Status: done for the callable hosted-service iteration. An authenticated owner can preview and explicitly confirm logical project deletion, free its slot, preserve all account master history, and safely retry a committed deletion. Retired IDs and create commands cannot resurrect deleted work. Conditional upload publication and trusted later writers use the same live-project fence.

Files changed:

- `hosted/projects.py`: bound confirmation, typed recovery, atomic tombstones/slot release, retired-command replay, and trusted publication fence.
- `hosted/uploads.py`: deletion-safe ownership checks, retained committed/uncertain sources, and truthful in-flight cleanup state.
- `hosted/test_projects.py`: confirmation, failure/retry, scope, publication, and deterministic contention regressions.
- `hosted/test_uploads.py`: upload/deletion races, committed-source retention, cleanup recovery, and attachment-lock regressions.
- `hosted/README.md`: callable composition, logical-deletion semantics, and deployment/retention limits.
- Story specification and `sprint-status.yaml`: reviewed completion evidence and story status.

Review: 19 reported findings, each individually triaged above. Nine grouped entries were patched: high 0, medium 6, low 3. No findings were deferred. Six descriptive intent-surface observations were rejected because they did not demonstrate a defect in the explicitly disclosed service iteration; full browser, durable and worker integration remain release gates. The linear-scan observation was rejected as a low present-day impact for which multiple new indexes would add disproportionate adapter complexity.

Follow-up review recommended: true, because six medium entries were patched in the first pass. Specific remaining review risk: the new successful-reply authorization checks and denial/cleanup-state propagation have regression and reproduction coverage but have not received a fresh independent review after repair. Cross-process/durable transactions, real worker/master integration, browser/session delivery, and physical-retention/erasure behavior remain unverified deployment work.

Verification: all final commands and mutation checks above pass except the unchanged plugin baseline of 217 findings (exit 1). The full unrelated editor demo runner and hosted CI on other operating systems were not executed. Nothing is pushed or deployed.

Residual limits: in-memory/process-local state and signing keys, retained historical tombstones, no HTTP/browser UI, no production worker transaction, and unresolved DEP-4 source/master retention and physical erasure. An uncertain attachment hidden by deletion deliberately retains bytes pending trusted reconciliation and that retention policy. Logical removal is not a claim of physical erasure or guaranteed master access elsewhere.
