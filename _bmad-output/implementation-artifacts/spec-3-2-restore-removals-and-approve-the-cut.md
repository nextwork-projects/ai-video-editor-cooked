---
title: 'Restore Removals and Approve the Cut'
type: 'feature'
created: '2026-11-24'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: true
baseline_revision: 2a940852fd8a3e19e28b04026da16c25fa0c614f
context: []
warnings: [oversized]
deferred:
  - summary: >-
      The review banner shows the refusal message but not its recovery guidance.
    evidence: |-
      hosted/web/static/app.js passes error.message to refresh() and ignores error.guidance, so the
      "Restore Removal N first" text asserted in the HTTP response is not visible in the browser.
    location: hosted/web/static/app.js
    severity: low
  - summary: >-
      The transaction-race regression test is coupled to one SQLite synchronization implementation.
    evidence: |-
      hosted/test_persistence.py detects the competing writer via a literal "BEGIN IMMEDIATE" trace
      callback and 5-second Event waits; a different but correct serialization would fail the test.
    location: hosted/test_persistence.py
    severity: low
  - summary: >-
      The browser smoke can swallow a genuine assertion error that mentions navigation.
    evidence: |-
      waitFor() in hosted/browser_cut_smoke.py retries any evaluate error matching navigation text,
      which can mask a real page-side failure until the timeout.
    location: hosted/browser_cut_smoke.py
    severity: low
  - summary: >-
      Keyboard, zoom and screen-reader behavior is not verified in normal CI.
    evidence: |-
      Accessibility is asserted through source text in hosted/test_web.py plus an opt-in CDP smoke;
      no always-on test drives focus order or assistive technology.
    location: hosted/test_web.py
    severity: low
  - summary: >-
      Planning artifacts still disagree on whether Story 3.1 or 3.2 owns restore/cut corrections.
    evidence: |-
      epics.md, epic-3-context.md and spec-3-1 disagree on story boundaries; this change follows the
      resolved 3.2 contract, but the conflict is already deferred in spec-3-1 and remains open.
    location: epic-3-context.md:51
    severity: low
---

<intent-contract>

## Intent

**Problem:** A creator can review an automatic cut and request corrections, but cannot put back an individual removed word or pause with certainty that it will survive later rebuilds, and cannot record an explicit, version-bound acceptance. Without that, styling has no trustworthy starting point.

**Approach:** Extend the hosted cut-review flow with quoted, revision-scoped restorations whose state is carried by immutable revisions through worker rebuilds, plus a transactional approval event bound to the exact reviewed revision and a server-side styling prerequisite. Publish or refuse each request explicitly; never infer acceptance or silently change the reviewed result.

## Boundaries & Constraints

**Always:** Keep the source and published revisions immutable, with explicit parents. Scope every restore, approval and eligibility check to the authenticated account, program, project, cut-review stage and visible revision. Treat restoration and approval as quoted, revision-bound commands, never raw media timestamps. Verify restored material in the rebuilt timeline and persist the restoration state so later rebuilds cannot undo it. Record at most one approval per revision, idempotently, and compare the submitted revision against current state inside one transaction. A newer revision invalidates prior approval. Keep a clearly labeled previous preview available while a replacement processes. Bind the reported frame rate to the unchanged source and parent in the manifest and receipt checks. Preserve unsent correction text across UI refreshes and announce status changes only when they change. Keep media, transcript text and credentials out of logs; use opaque identifiers.

**Never:** Start styling, render a master, reserve allowance, or write `sprint-status.yaml`. Never accept an approval while a cut job is pending, never treat silence or a reload as approval, and never let another revision inherit an earlier approval. Never restore a neighboring removed word to satisfy a request, never widen a restoration beyond the quoted word or pause, and never report a refused or failed restoration as applied. Never expose local paths, local review servers or unscoped object access. Do not fork or modify the local cooked. cut engine.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Restore a removed word or quoted subspan | Visible revision; `Restore removal N` or quoted word inside a longer removal | New immutable draft revision whose playable review contains the restored words, verified in the timeline | Ambiguous quote, out-of-range ordinal, point-length label or punctuation-only span is refused before queueing with a specific reason |
| Restore a pause | Visible revision; numbered removed-pause selector | New revision keeping that source gap; restoration survives a later unrelated rebuild | Internal gaps inside one editorial removal and gaps the renderer cannot emit are not offered or are refused with a reason; out-of-range selector refused |
| Overlapping removal | Restore range would necessarily retain audio from an adjacent still-removed word | No job queued; current revision and any approval unchanged; response names the overlapping removal and suggests a recovery step | Deterministic named refusal (not `processing_failed`); never restore the neighbor |
| Exact approval | Current revision, no pending job, authorized owner at cut review | One approval event bound to account, program, project, stage and exact revision; survives reload; repeated approval returns the same event | Stale, foreign, wrong-stage or pending-job request refused with a named reason and no approval |
| Revision after approval | New draft published from an approved revision | Prior approval no longer authorizes styling; new revision needs its own approval | Eligibility check refuses with `cut_not_approved`; project stays at cut review |
| Styling prerequisite | Owner asks whether styling may start | Gate confirms only the current approved revision; starts no work and reserves no quota | Missing, stale or unapproved revision refused without advancing the project |
| Concurrent requests | Correction and eligibility/approval race on the same project | Only outcomes consistent with one serialized revision state are committed | Transactional currentness check rejects the loser; both write orderings covered by tests |
| Stale or foreign input | Old revision, other project or expired/short-lived grant | No correction, approval or styling authorization | Refuse and prompt reload; no object or revision disclosed |
| Processing failure | Worker rebuild fails verification or times out | Last confirmed review and approval stay visible and labeled as the previous version | Processing error with recovery text; no success or approval implied |

</intent-contract>

## Code Map

- `hosted/cuts.py` -- domain boundary. `MESSAGES` 33-52 (add approval and overlap refusals); `CutError` 55-59; `correction_for` 95-143 (ordinal restore, pause presets, quoted keep/restore/cut) and `quote_hits` 146-153 (extend to quoted subspan and pause selectors); `corrected_plan` 156-167 (returns plan/pause; extend to carry explicit restoration state); `projection` 170-212 (number removed pauses with stable selectors, suppress internal gaps); `validate_manifest` 273-344 (manifest field set 275-276, parent plan/pause checks 316-327, verification receipt 67-71, coverage 338-343); `Cuts.request` 401-408, `Cuts.status` 410-423 (add approval state), `Cuts.publish` 460-505. Approval methods belong here beside status/publish.
- `hosted/cut_worker.py` -- `Engine.run` 193-311 reuses the parent manifest at 244-250; writes `plan.json` 264-265 and calls `build_timeline.py` 269. Emit the explicit keep ranges into the attempt workspace and carry them in the manifest 349; keep the source-frame-rate and parent checks bound to the unverifiable source; preserve the isolated scratch and fail-closed provider behavior.
- `plugins/ai-editor/skills/cut/scripts/build_timeline.py` -- already reads `keep.json` at 10 and 643-651; reuse as-is. Hosted keep padding must be clipped at removed speech so a restored word cannot pull neighboring removed audio into the timeline.
- `hosted/persistence/migrations/003_cut_review.sql` -- additive migration precedent (`cut_jobs`, `cut_revisions`, `projects.cut_revision`). Add `004_cut_approvals.sql` in the same style (`CREATE TABLE IF NOT EXISTS`, UTC ISO text, unique per project+revision, cascade on project delete); bump `SCHEMA_VERSION` at `sqlite.py:48`.
- `hosted/persistence/sqlite.py` -- `Database.transaction` 98-124, migration loader 126-145; `SqliteCuts.request` 666-695 (stage/revision fences), `status` 697-715, `_current` 752-761, `publish` 779-801. Approval state and the transactional styling gate belong here; reuse the re-entrant transaction and publication fence 597-600. `hosted/persistence/__init__.py:3-11` exports.
- `hosted/projects.py` -- stage constants 21-22 and `Project.stage` 83-117; approval is a revision property, not a new stage.
- `hosted/api/app.py` -- `Application.cut` 253-271 maps `CutError` codes to HTTP; add exact-revision approve and styling-eligibility actions and map the new codes. `api/http.py` -- route regexes 46-51, strict body keys 338-346, error envelope 105-109; add the two POST commands and include approval in review responses. Document both in `hosted/api/README.md:73-92`.
- `hosted/web/pages/project.html` -- cut review panel 20-44, status banner 23, video 27, transcript 32, correction help 33-42; add numbered restore controls, approval status and `Approve cut` inside this panel.
- `hosted/web/static/app.js` -- `startCutReview` 411-567: `draw` 435-488 builds transcript tokens (removal label 461), `refresh` 490-530 computes states and polls every 2 s, `submit` 532-552. Add restore buttons, approval state handling, previous-version labels, change-only live-region updates and pending-state disabling. Keep `app.css` focus/status conventions 45-54, 199-208.
- `hosted/test_cuts.py` -- fixtures 28-106, correction parsing 200-213, FFmpeg matrix 257-352; `hosted/test_persistence.py` -- migration tuple 101-106; `hosted/test_api.py` 125-251; `hosted/test_web.py` 108-121; `hosted/browser_cut_smoke.py` 15-151 (keep the main-branch stderr-draining thread and opt-in CI job; extend the CDP flow).
- `hosted/README.md:56-93,313-318`, `hosted/api/README.md:148-152` -- document approval, the Epic 4 contract, worker/provider rollout and verification.
- Archived prior art: commit `7e9a82dfad43b64ca60cf2f120ab965865d7971b` and its corrected spec at `a17e22d349507b1d2e047c689ce485a8f9c4db4a` on `archive/epic3-loop-20261123`. Consult as a cautionary reference only: that attempt was blocked on overlapping restores and has known unfixed findings. Implement against this spec on current `main`; do not copy it wholesale or port its sprint-status/docs changes.

## Tasks & Acceptance

**Execution:**
- `hosted/cuts.py` -- extend correction resolution for quoted subspans and numbered pauses, add named refusals for overlap, internal gaps, point-length labels and punctuation-only spans; carry restoration state through `corrected_plan`, `projection` and `validate_manifest`; add owner/stage/revision-bound approval, status fields and the styling prerequisite. Rationale: one trusted boundary for all revision-scoped commands.
- `hosted/cut_worker.py` -- emit and verify explicit keep ranges from the parent plan, carry them in the published manifest, and clip hosted keep padding at removed speech. Rationale: restored material must survive a real rebuild without changing the local engine.
- `hosted/persistence/migrations/004_cut_approvals.sql`, `hosted/persistence/sqlite.py`, `hosted/persistence/__init__.py` -- add the approval table, version bump, idempotent approval write and transactional currentness/styling gate. Rationale: approval cannot be inferred from a later state check.
- `hosted/api/app.py`, `hosted/api/http.py`, `hosted/api/README.md` -- add authenticate-and-scope approve and styling-eligibility commands, strict payloads, response fields and error mapping. Rationale: the hosted API is the outermost surface Epic 4 calls.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` -- present selectable restore controls and approval state on the visible revision, disable approval while loading/failed/pending, preserve typed notes, label the previous version and update the live region only on change. Rationale: the creator must be able to exercise and understand acceptance at the browser surface.
- `hosted/test_cuts.py`, `hosted/test_persistence.py`, `hosted/test_api.py`, `hosted/test_web.py`, `hosted/browser_cut_smoke.py`, `.github/workflows/check.yml` -- cover every matrix row with domain, real-worker/FFmpeg, transaction-race, HTTP, source-level UI and driven-browser checks; fold the smoke assertions into the existing opt-in `cut-browser` job. Rationale: matrix coverage must be executed, not merely declared.
- `hosted/README.md` -- update the cut/approval contract, the Epic 4 integration boundary and local replay instructions. Rationale: operators must know what approval does and does not authorize.

**Acceptance Criteria:**
- Given a removed word or a word inside a longer removal is shown in cut review, when the creator restores it and the worker completes, then the playable new revision contains it and a later unrelated rebuild still contains it, as observed through the review transcript and rendered timeline.
- Given a removed pause is numbered in the visible review, when the creator restores it and a later correction rebuilds the cut, then the restored gap remains in the new playable revision and no internal editorial gap is offered as a pause.
- Given a restore request whose keep range would retain audio from an adjacent still-removed word, when the creator submits it, then no draft is queued, the response names the overlapping removal with a recovery suggestion, and the current revision and any approval stay unchanged.
- Given the current reviewed revision with no pending job, when the creator approves it, then the review shows an approval event bound to that exact revision that survives reload, and repeating approval returns the same event.
- Given an approved revision is later corrected and displayed, when styling eligibility is checked, then it is refused with `cut_not_approved` and the project remains at cut review until the new revision is approved.
- Given no approval exists, when styling eligibility is requested through the hosted API, then the service rejects advancement without starting a styling job or reserving master quota.
- Given a stale, foreign, wrong-stage or pending-job request, when approve or a restore is submitted, then no approval or draft is produced and the visible revision stays labeled as the last confirmed version.
- Given keyboard, zoom or sound-off use with a replacement processing, when the creator reviews and approves, then controls have accessible names and visible focus, removals and approval state are text, the previous preview is labeled, pending actions are disabled, and status changes are announced once.

## Spec Change Log

## Review Triage Log

### 2026-11-24 — Review pass
- verdicts: 27 findings — high 0, medium 9, low 9, false 8, maybe-false 1
- findings:
  - `[medium]` `[patch]` Pause restore bypasses the pre-queue overlap/unrestorable guards — `correction_for` returns `restore_pause` directly while word restores call `_restoration_change`; an overlapping pause queues a job that fails later as `processing_failed`, contradicting the matrix's named pre-queue refusal. Patched by applying the same guards to pause ranges.
  - `[false]` `[reject]` Approval event lacks stored owner/program/stage fields — `004_cut_approvals.sql` stores project+revision, and `_require_review` re-checks live scope, stage and current revision on every approval and eligibility call; the binding is enforced behaviorally, so no writable state diverges.
  - `[low]` `[patch]` `approved_at` uses wall-clock `datetime.now` instead of the injected `self.clock()` while the rest of the cut lifecycle uses the fixture clock — real nondeterminism in the persisted event; patched to use the injected clock.
  - `[medium]` `[patch]` In-flight jobs queued before schema 004 carry a receipt computed without `source_fps` and would be rejected after upgrade — signature change in `verification_receipt`; patched with a coordinated worker-drain rollout note in the operator README.
  - `[medium]` `[patch]` Legacy-manifest token re-projection is untested through `Cuts.status` — the migration test calls `SqliteCuts.status` with `{"tokens":[]}` and never reaches `cuts.py:589`; grouped with the verification-gap finding below, patched by adding a realistic v3-manifest test.
  - `[low]` `[patch]` `KEEP_PAD_S` in `cuts.py` is unused — the guarded wrapper reads `engine.KEEP_PAD_S`; patched by deleting the dead constant.
  - `[false]` `[reject]` Server allows approval after a failed rebuild while the UI disables it — a failed job publishes nothing, so the visible revision is still the last confirmed reviewed cut; explicitly approving it is valid and no bad outcome was shown.
  - `[low]` `[defer]` UI shows `error.message` but not `error.guidance` — the API response carries the recovery suggestion asserted by HTTP tests; displaying it in the review banner is a UI enhancement beyond the matrix's response surface.
  - `[medium]` `[patch]` No HTTP assertion for `unrestorable_span` 422 — grouped with verification-gap finding below; patched by adding an HTTP case that also asserts no job is queued and the revision is unchanged.
  - `[low]` `[patch]` No test for a foreign or other-project revision submitted to approve/eligibility — `_require_review` scopes through `_live` and compares `cut_revision`, so behavior is correct but unpinned; patched with an HTTP test.
  - `[low]` `[defer]` Transaction-race test keys on the literal SQL `BEGIN IMMEDIATE` and 5-second `Event.wait` calls — timing-sensitive and coupled to one transaction implementation; a behavior-level synchronization needs more than a direct correction.
  - `[low]` `[defer]` Browser `waitFor` swallows any error whose text mentions navigation — a genuine assertion error containing that word can be retried until timeout; narrowing the matcher needs added browser-test machinery.
  - `[false]` `[reject]` New 200/202 status mapping has no regression assertion — `test_api.py` already asserts 202 for `start` and `corrections` at lines 159, 204, 301, 321 and 328.
  - `[maybe-false]` `[reject]` Approval behavior across a `no_change` rebuild is unspecified — the request is rejected before publication, so the visible revision and its approval cannot be displaced; no failure demonstrated, and the if-true impact would be low.
  - `[false]` `[reject]` Composite-FK mismatch approval is untested — `cut_approvals` has a composite foreign key to `cut_revisions (project_id, id)` with `PRAGMA foreign_keys` enabled by the store, so a mismatched pair cannot be inserted.
  - `[false]` `[reject]` Approval cleanup on single-revision deletion is untested — no route or adapter deletes an individual cut revision; approvals cascade on whole-project deletion, which `test_api` asserts.
  - `[low]` `[patch]` `api/README.md` says a foreign approval request returns 409 — `app.py` maps `not_found` to 404; patched by correcting the documented status.
  - `[medium]` `[patch]` Overlap guidance numbers removals from the post-restore plan — a neighbor's displayed ordinal can change after the requested span is removed, so "Restore Removal N" can point at the wrong control; patched to use the displayed parent ordinals.
  - `[medium]` `[patch]` Legacy `{"tokens":[]}` migration test never exercises public token re-projection — same root cause as the finding above; patched with a realistic pre-upgrade manifest asserted through the API surface.
  - `[medium]` `[patch]` `fitted` labels are newly parent-bound but the publish tamper loop never shifts them — a receipt-preserving fitted shift could forge restoration coverage; patched by adding the case to the tamper loop.
  - `[medium]` `[patch]` `unrestorable_span` maps to 422 but no HTTP test pins it — same root cause as the finding above; patched by adding the HTTP assertion.
  - `[medium]` `[patch]` New hosted suites are not in any normal CI job — `check.yml:25` runs only the older suites and the browser smoke is opt-in; patched by adding the cut suites to a normal check job.
  - `[false]` `[reject]` Intent reading "styling cannot start" at the Epic 4 dispatch surface — the intent contract explicitly assigns dispatch to Epic 4 and limits 3.2 to a gate; the diff implements that gate.
  - `[false]` `[reject]` Restoration verified at manifest/token rather than rendered-media surface — the real-worker/FFmpeg tests assert rendered duration, captions and transcript, and the browser smoke asserts video duration.
  - `[low]` `[defer]` Accessibility exercised by source-text assertions plus an opt-in browser smoke — a keyboard/zoom/screen-reader check is not wired into normal CI; beyond this proof-of-concept's verification surface.
  - `[low]` `[defer]` Story 3.1/3.2 ownership of restore/cut corrections is still disputed across planning artifacts — pre-existing and already deferred in the Story 3.1 spec; this change follows the resolved 3.2 contract.
  - `[false]` `[reject]` Task list names `app.css` and `persistence/__init__.py` but the diff does not touch them — `__init__.py` already exports `SqliteCuts` and the CSS conventions were preserved; no behavioral difference.

## Design Notes

Numbered pause selectors and restoration state derive from the displayed immutable manifest, never from caller-supplied media times. Older manifests without explicit restoration state mean no selected pause restores; they must still project and play correctly. A group restore that would also restore a conflicting neighbor is deliberately out of scope: the request is refused with guidance rather than silently widening the edit. Approvals are historical events, never authority for a newer revision. Use the archived patch and its recorded review findings as a checklist, not as code to copy.

## Verification

**Commands:**
- `python3 -m unittest -v hosted.test_cuts hosted.test_persistence hosted.test_api hosted.test_web` -- expected: all tests pass, including real-worker FFmpeg rebuilds, transaction races and the I/O matrix rows.
- `python3 tests/check_plugins.py` -- expected: repository checks pass.
- `git diff --check` -- expected: no whitespace errors.

**Manual checks (if no CLI):**
- Run the opt-in browser smoke with a local Chrome binary (`CHROME_BINARY=<path> python3 -m hosted.browser_cut_smoke`) and confirm restore, replacement, stale-approval recovery and approval occur on the real hosted page.
- Confirm `hosted/README.md` states that approval authorizes styling only and that production provider authorization and qualification remain operator actions.

## Auto Run Result

Status: done

Implemented change: a hosted cut-review revision can now restore an individual removed word/subspan or a numbered pause, with the keep state carried in immutable manifests and re-verified on every rebuild. The same command path refuses overlapping or unrestorable keeps before queueing. Approval is an idempotent, revision-bound transactional event exposed in review status and guarded by a styling-eligibility endpoint that starts no work.

Files changed:
- `hosted/cuts.py` — pre-queue restoration refusals with displayed ordinals, continuous-coverage verification, frame-rate-bound receipt, legacy token re-projection, approval and eligibility domain methods.
- `hosted/cut_worker.py` — guarded keep emission, parent restoration state in manifests, fps binding.
- `hosted/persistence/migrations/004_cut_approvals.sql`, `hosted/persistence/sqlite.py` — approval table, idempotent transactional approval and the styling prerequisite.
- `hosted/api/app.py`, `hosted/api/http.py`, `hosted/api/README.md` — approve and styling-eligibility routes, strict payloads, error mapping and docs.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js` — restore buttons, approval state, previous-version labels, pending-state disabling and note preservation.
- `hosted/test_cuts.py`, `hosted/test_persistence.py`, `hosted/test_api.py`, `hosted/test_web.py`, `hosted/browser_cut_smoke.py`, `.github/workflows/check.yml` — matrix, race, HTTP, UI and browser coverage plus normal-CI wiring.
- `hosted/README.md` — approval/Epic 4 contract and coordinated worker-drain rollout note.

Review findings: 27 findings — 13 patch rows (11 grouped entries: 7 medium, 4 low), 5 deferred, 9 rejected (8 false, 1 maybe-false). No high findings. Patched entries by verdict: medium 7, low 4. Rejected findings were refused with their recorded reasons in the triage log; deferred items are in frontmatter.

Follow-up review recommended: true. Specific unverified risk: browser and accessibility behavior is covered by an opt-in CDP smoke and source-text assertions, not an always-on check, and the transaction-race test synchronizes on a literal SQLite trace with timed waits; the coordinated worker-drain rollout is an operator action that tests cannot exercise.

Verification performed: `python3 -m unittest -v hosted.test_cuts hosted.test_persistence hosted.test_api hosted.test_web` → 78 tests, OK; `python3 tests/check_plugins.py` → plugins ok; `git diff --check` → clean. The opt-in browser smoke passed in the implementation session with local Chromium; it was not rerun after the review patches, which did not touch the browser flow.

Residual risks: production editorial-provider authorization, consent and deployed sandboxed-worker qualification remain operator actions; local SQLite/filesystem storage does not settle production locking, retention or crash reconciliation; a group restore that would also restore a conflicting neighbor remains explicitly out of scope.
