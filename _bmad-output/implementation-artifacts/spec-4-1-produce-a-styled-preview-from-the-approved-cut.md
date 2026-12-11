---
title: 'Produce a Styled Preview from the Approved Cut'
type: 'feature'
created: '2026-11-24'
status: 'done'
baseline_revision: ff0184cb5acf1f45f2dc32ac13b520efe6b04354
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: [oversized]
deferred:
  - summary: >-
      UX expectations are verified by source-text assertions rather than an executed browser.
    evidence: |-
      hosted/test_web.py reads project.html, app.js and app.css as text; cut review is verified the
      same way plus an opt-in CDP smoke. A live-browser check needs new smoke machinery beyond this
      proof of concept.
    location: hosted/test_web.py
    severity: low
  - summary: >-
      Creator instructions are bound as immutable identity but not reinterpreted into plan settings.
    evidence: |-
      The pinned cooked. planner has no instruction hook; applying free-text instructions requires
      an AI planning step absent from this proof of concept. Instructions remain in the job binding,
      digest and provenance, so a changed instruction set produces a distinct reviewed revision.
    location: hosted/edit_worker.py
    severity: medium
  - summary: >-
      The review player has no separate accessible caption track.
    evidence: |-
      Burned-in captions satisfy the story's "includes captions" expectation, but screen readers
      cannot read them. An accessible track needs a new edit-media route and DOM surface, beyond
      this proof of concept's cut-review verification boundary.
    location: hosted/web/pages/project.html
    severity: medium
  - summary: >-
      Edit-panel interaction flow is verified only by static source-text assertions.
    evidence: |-
      hosted/test_web.py pins snippets such as "request !== generation" but no test executes the
      polling or stale-response guard; an executed-browser check needs new browser-test machinery.
    location: hosted/web/static/app.js
    severity: medium
---

<intent-contract>

## Intent

**Problem:** After a creator approves a cut and selects an approved named style, the hosted service has no path that applies that style to the approved cut and returns a reviewable result. Without a revision-bound styled preview, the creator cannot see captions, visuals, music and sound effects before requesting changes, and later edit approval and final rendering have no trusted starting point.

**Approach:** Add a hosted styling stage that checks the current approved cut and the exact selected style version inside one transaction, snapshots the style guidance and cut inputs into an immutable job, reuses the cooked. style-plan and render pipeline behind the existing worker boundary, and publishes a revision-bound preview with provenance. Present it in the project workspace as an edit preview — never a master — without consuming the master allowance or changing the saved style.

## Boundaries & Constraints

**Always:** Check cut approval, cut currency, active-job absence, stage and style ownership/version in one serialized transaction on every start, using scope derived from the authenticated principal. Give every job and preview an immutable identity bound to account, program, project, cut revision, style id and version, guidance digest, instructions digest and attempt. Replay identical active starts, and fence worker results by live lease, current cut/style pin and subject generation; reject stale, duplicate, expired, tampered and deleted-subject results. Reuse `plan.py`, `check.py` and `edit.py` through a hosted worker adapter with isolated scratch space and account-scoped object references, and publish only a complete, validated manifest carrying engine, style and cut provenance. Keep raw, cut and edit objects in separate private roots, and digest and size-check every streamed artifact. Show the exact result version, cut revision and style version in the stage header, and show an accessible 9:16 player with no autoplay audio.

**Never:** Style an unapproved, superseded or in-progress cut; substitute a different style or silently repair a foreign, missing or unapproved one. Fork or modify the local cooked. engine, or carry its HOME paths, personal profile/taste files, local review server/token, local queue or browser login into the hosted worker. Publish a staged, incomplete or unverified result as a reviewable preview. Consume the final-render allowance, change the saved named style, write sprint status, or implement conversational revisions, edit approval, learning analysis or final rendering — those belong to later stories.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| First styled preview | Approved current cut, selected approved owned style, no active job | Worker produces a reviewable edit preview shown in the workspace with captions, visual cards, music/SFX behavior from the retained capability and the selected style; stage header identifies it as an edit preview with cut revision and style version | No error expected |
| Unapproved or superseded cut | Current cut has no approval, or a newer cut revision replaced the approved one | No job queued; refusal names the cut-recovery step and the creator stays at cut review | Named `cut_not_approved` or `stale_revision` refusal; no revision or stage change |
| Style unusable | Style pin missing, style unapproved, style version mismatched, or style owned by another account | No substitution and no preview; response identifies whether to select or approve the named style | Named style refusal with recovery text; cut untouched |
| Duplicate start | Identical active job for the same cut/style/instructions | Same job id returned, no second job or revision | Idempotent replay |
| Stale or tampered result | Worker result with superseded lease, changed input revision, foreign scope, mismatched digest, missing provenance or deleted project | Nothing published; the project keeps its previous stage and visible result | Result fenced and reported as a failed attempt, retryable within the bounded policy |
| Worker failure | Render or validation fails, times out, or exceeds attempts | No preview presented; workspace shows a specific failed state with retry guidance | Failure reported without success or approval implied |
| Concurrent commands | Styling start races a new cut publication or deletion | Only one serialized outcome commits; a losing stale start or result is rejected | Transactional currentness check and publication fence |
| Media access | Owner opens preview video through the project page; expired, foreign or wrong-revision grant | 9:16 preview plays for the owner only | Refuse with generic not-found; no object key or local path disclosed |
| Boundaries | Creator starts styling, or preview is displayed | Master allowance unchanged and saved named style unchanged; no edit approval or learning action exists | No allowance ledger write, no style save or correction, no approval event |

</intent-contract>

## Code Map

- `hosted/projects.py` -- stage constants at 21-22 (`setup`, `cut_review`); add `styling` and `edit_review` here, matching the raw `styling` value existing tests already use to block gates. `StylePin` at 68-81 (id, version, instructions) and `Project` at 84-117 carry the style pin. `ProjectStore.publication_fence` at 285-291 is the trusted write fence to reuse; `_contents_digest` at 151-165 already invalidates deletion previews on stage/result changes.
- `hosted/cuts.py` -- `Cuts.styling_eligibility` at 618-619 delegates to the store; `Cuts._scope` at 570-572 produces `(account, program, project_id)`; `Cuts.publish` at 662-707 is the precedent for streamed artifact storage, manifest shape and playback grants; `binding()` at 74-76, `JOB_FIELDS` at 31 and `validate_manifest()` at 445 are the contract pattern to mirror in a separate edit contract, not extend. `Cuts.playback()` and `_playback_grant()` at 627-656 are the grant precedent.
- `hosted/persistence/sqlite.py` -- `SCHEMA_VERSION` at 48; `require_styling_approval()` at 766-772 (call inside the caller's transaction, no reusable token); `_require_review()` at 727-742; `SqliteCuts.request/claim/work_input/_current/fail/publish` at 666-858 is the dispatch/fencing implementation to adapt. `Database.transaction` at 98-124 and migration loader at 126-145 are shared infrastructure.
- `hosted/persistence/migrations/003_cut_review.sql` and `004_cut_approvals.sql` -- additive migration precedent (tables with cascade on project delete, UTC ISO text, unique per project+revision). Add `005_styled_previews.sql` in the same style; never edit 003 or 004.
- `hosted/persistence/__init__.py` -- export the new store class beside `SqliteCuts`.
- `hosted/uploads.py` -- `PrivateLocalObjects` at 127-199 (opaque keys, `.part` staging, hardlink finalize, 0700/0400). Add a factory for a distinct `edit-objects` root next to the existing `objects` and `cut-objects` factories; do not reuse the cut root.
- `hosted/cut_worker.py` -- `Engine.run()` at 349-352, `Worker.run_once()` at 359-385 and `worker_step()` at 388-398 are the worker loop and failure-classification pattern; reuse the scratch-directory isolation and fail-closed provider behavior. `Engine.run()` at 267-271 shows pin checks before work.
- `hosted/edits.py` (new) -- domain boundary beside `cuts.py`: edit contract version, binding and digest helpers, manifest validation, `CutError`-style domain errors, and `Edits.request/status/publish/playback`. Read-only constraint: `plan.py`, `check.py` and `edit.py` stay untouched.
- `hosted/edit_worker.py` (new) -- hosted adapter: materialize the pinned cut artifact and caption/plan inputs from account-scoped objects into scratch, write a pinned `style.json` from the snapshotted guidance, invoke `plan.py build` and `edit.py stills/render` through an isolated `AI_EDITOR_HOME`, then publish the validated result. Never read `~/.ai-video-editor/profile.json`, `taste.json`, custom presets or a local review server.
- `plugins/ai-editor/skills/style-edit/scripts/plan.py` -- reuse only: `build()` at 2513-2689, `effective_style()` at 3814-3828, `main()` at 3874-3964, `probe()` at 2702-2716. `plan.json` carries no provenance of its own, so provenance must be added by the hosted manifest.
- `plugins/ai-editor/skills/style-edit/scripts/edit.py` -- reuse only: `stills` at 1509-1531, `render` at 1536-1549, `prepare_public()` at 136-171, `fingerprint()` at 120-133. Local renderer install (`sync_renderer()` at 47-60), local `node()`/credential loading at 244-264 and cloud CLI paths must stay inside the worker's isolated environment.
- `plugins/ai-editor/skills/style-edit/scripts/check.py` -- `check_plan()` at 193-390 and `main()` at 1106-1175 gate rendering on a valid plan; run the check before render and treat FAIL as a worker failure.
- `plugins/ai-editor/lib/ai_editor/presets.py` -- `apply()` at 155-172 and preset tables at 42-64 are how caption/zoom/cut/card settings reach the plan; keep the saved style guidance as the source, do not introduce hosted preset files.
- `plugins/ai-editor/lib/ai_editor/review.py` -- round/snapshot/approve semantics at 4312-4468 and 3965-4000 are the local precedent for immutable rounds; the hosted preview revision is the equivalent, but no local review token or page is carried over.
- `hosted/api/app.py` -- `Application.cut()` at 253-276 is the action-switch and `CutError` mapping precedent; add a sibling `Application.edit()` that authenticates and scopes before dispatch.
- `hosted/api/http.py` -- route regexes at 46-53, strict body keys at 52-53 and POST dispatch at 340-349; add edit status/request/media routes and include the preview state in the project response at 276-278.
- `hosted/web/pages/project.html` -- current page has only a `#cut-panel` (20-47); add a separate edit-preview panel with stage header, player and start action, leaving the cut panel intact.
- `hosted/web/static/app.js` -- `startCutReview()` at 411-647 provides the `draw`/`refresh`/`submit` pattern, generation fence, 2 s polling, "Previous draft" labeling and change-only live-region updates; mirror it for the edit stage. Page dispatch is at 759-763.
- `hosted/web/static/app.css` -- tokens at 2-22, `.panel` at 118-127, `.status[data-kind]` at 199-208, and the only wide side-by-side pattern `.reference-grid` at 274-275 (1fr to 1.35fr/1fr at 900px); extend these rather than adding a second visual language.
- `hosted/test_cuts.py`, `hosted/test_persistence.py`, `hosted/test_api.py`, `hosted/test_web.py` -- existing suites and fixtures that encode cut contracts; add edit coverage in the same files plus a new `hosted/test_edits.py`. `hosted/test_named_styles.py` and `hosted/test_style_review.py` already pin style pin/version/approval behavior; do not modify them.
- `hosted/README.md`, `hosted/api/README.md` -- operator and route documentation, including the existing Epic 4 boundary note; document that styling starts only from an approved cut and never consumes the master allowance.

## Tasks & Acceptance

**Execution:**

- `hosted/persistence/migrations/005_styled_previews.sql` -- add `edit_jobs`, `edit_revisions` and `projects.edit_revision` with cascade on project delete and a unique active-job index; leave earlier migrations untouched. Rationale: immutable revisions and dispatch need durable, project-scoped state.
- `hosted/projects.py` -- add `STAGE_STYLING` (`styling`) and `STAGE_EDIT_REVIEW` (`edit_review`) constants beside the existing stage constants, leaving cut-stage gates unchanged. Rationale: persistence and the workspace need shared names for the two new stage states.
- `hosted/persistence/sqlite.py` -- bump `SCHEMA_VERSION`, export and implement `SqliteEdits` with transactional start (reusing `require_styling_approval`), idempotent replay, lease-based claim/fence, validated publication that advances the stage to `STAGE_EDIT_REVIEW`, and deletion fencing. Rationale: approval and dispatch must be checked atomically, with no reusable token.
- `hosted/persistence/__init__.py` -- export `SqliteEdits`. Rationale: composition root must expose the new store.
- `hosted/uploads.py` -- add a factory for a distinct, private `edit-objects` root using the existing `PrivateLocalObjects` staging/finalize behavior, leaving the raw and cut roots untouched. Rationale: preview media must not share a key space with source or cut artifacts.
- `hosted/edits.py` -- define the edit contract version, immutable binding, manifest validation (artifact digest/size, provenance, cut/style identity), domain errors, and `Edits.request/status/publish/playback` with principal-derived scope. Rationale: one trusted boundary for revision-bound commands and media access.
- `hosted/edit_worker.py` -- implement the adapter that snapshots style guidance and cut inputs into an isolated scratch workspace, runs `plan.py`/`check.py`/`edit.py` with a worker-local home, streams artifacts to the edit object root, and submits a validated result with engine/style/cut provenance. Rationale: reuse the engine without inheriting local-machine assumptions.
- `hosted/api/app.py` -- add `Application.edit()` with an action switch for `start` and `status`, authentication/scoping and domain-error mapping. Rationale: the hosted API is the outermost surface the workspace calls.
- `hosted/api/http.py` -- add edit request/status/media route regexes, exact body-key maps, playback-grant media serving and project-response fields; keep same-origin and JSON guards. Rationale: strict payloads prevent unintended operations.
- `hosted/api/README.md` and `hosted/README.md` -- document routes, the approved-cut gate, immutable preview identity, provenance, the no-master/no-style-write boundary and worker rollout. Rationale: operators need the contract and recovery path.
- `hosted/web/pages/project.html` -- add the edit-preview panel with stage header, result identity, labeled player and Start styling action, plus a status live region. Rationale: the creator needs a visible preview surface and explicit command.
- `hosted/web/static/app.js` -- add the edit-stage flow: start action, generation-fenced polling, player/caption rendering from a scoped grant, change-only status announcements, pending-state disabling and a labeled previous preview during processing. Rationale: keep review state trustworthy across asynchronous work.
- `hosted/web/static/app.css` -- extend tokens with the stage header, preview player and wide side-by-side / narrow stacked layout using existing conventions. Rationale: the preview must stay legible and accessible across widths.
- `hosted/test_edits.py` -- cover every matrix row with domain and real-worker/FFmpeg tests, including manifest tampering, stale leases, duplicate starts and provenance. Rationale: the pipeline and fences must be executed, not merely declared.
- `hosted/test_persistence.py` -- add migration/version assertions and both write-orderings for styling start versus cut publication and deletion. Rationale: serialize the race that could style a superseded cut.
- `hosted/test_api.py` -- add authenticated HTTP coverage for start, status, media grants, named refusals and unchanged allowance/style. Rationale: pin the outer surface and boundaries.
- `hosted/test_web.py` -- assert the stage header, preview player, accessible controls and status copy in the page source. Rationale: protect the review surface in normal CI.

**Acceptance Criteria:**

- Given an approved current cut and a selected approved style owned by the account, when the creator starts styling from the workspace, then a reviewable edit preview appears with captions, visual cards and music/SFX behavior from the retained capability, labeled as an edit preview and showing the exact cut revision and style version in the stage header.
- Given the preview is displayed, when the creator opens its media through the project page, then a 9:16 player plays the preview with labeled controls and no autoplay audio, and the same preview is returned by the authenticated status API with its revision, input revisions and provenance.
- Given the cut is unapproved or a newer cut has replaced the approved one, when styling is requested, then no job is queued, the project stays at cut review, and the response names the approval or reload step needed to recover.
- Given the project's style is missing, unapproved, version-mismatched or owned by another account, when styling begins, then no different style is substituted, no preview is produced, and the response identifies what must be reselected or approved.
- Given an identical styling start is submitted twice while active, when both requests complete, then the same job id is returned once and only one preview revision is published.
- Given a worker result with an expired lease, superseded cut/style input, foreign scope, tampered artifact or deleted project, when it is submitted, then nothing is published, the prior stage and visible result remain unchanged, and the attempt is reported as failed under the bounded retry policy.
- Given styling starts while a cut publication or deletion commits, when the losing operation completes, then only the serialized outcome is visible and no preview is produced from a stale cut.
- Given a preview exists, when the creator inspects allowance and saved styles, then the master allowance is unchanged, the named style is unchanged, and no edit approval, learning action or final render has been created.
- Given a failed or processing styling request, when the workspace refreshes, then the previous preview or cut view remains labeled as the last confirmed version, pending state is distinguished from failure, and unsent input is preserved.
- Given keyboard, zoom or sound-off use, when the creator starts and reviews the preview, then controls have accessible names and visible focus, stage and status are text, and status changes are announced once.

## Spec Change Log

## Review Triage Log

### 2026-11-25 — Review pass
- verdicts: 25 findings — high 0, medium 16, low 7, false 2, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent auditor's "primary surface mismatch" — the spec is the sole source of truth by workflow design and the step-03 matrix audit confirmed every I/O row has a passing covering test; co-produced spec and code is mandated, not a defect.
  - `[medium]` `[patch]` Intent auditor's capability-fidelity divergence — `style_from_snapshot` reads only caption guidance, leaving validated `pacing.cuts_per_min` unused; patch maps pacing to the cards rate. The zoom/music/SFX portion is rejected separately because the saved-style model carries no such traits.
  - `[low]` `[defer]` Intent auditor's UX-verification divergence — the edit panel is covered by source-text assertions like the existing cut panel; an executed-browser check needs new smoke machinery beyond this proof of concept.
  - `[medium]` `[patch]` Blind hunter: a preview built from a cut later superseded is still served as the current "Edit preview" — `SqliteCuts.publish` leaves `projects.edit_revision` intact and `Edits.status` never compares cut revisions; patch marks such a preview stale in status and labels it in the UI.
  - `[medium]` `[patch]` Blind hunter: lease expiry fails jobs instead of retrying — `_expire()` marks expired running rows failed below `max_attempts`, making `claim()`'s retry branch unreachable; patch requeues expired attempts below the bound.
  - `[medium]` `[patch]` Blind hunter: `status()` rewrites expiry only in the returned dict while the DB still shows an active job, so `can_start` stays false forever; patch persists expiry inside the status transaction and re-reads the job.
  - `[low]` `[patch]` Blind hunter: `_text(value, limit)` uses a regex capped at 200 characters, so `limit=2000` callers reject legitimate long provenance strings; patch enforces the limit with `len()`.
  - `[medium]` `[defer]` Blind hunter: creator instructions are snapshotted and digested but not reinterpreted into plan settings — the pinned engine has no instruction hook and applying free-text instructions needs an AI planner absent from this proof of concept; instructions remain part of immutable identity and provenance.
  - `[medium]` `[patch]` Blind hunter: validated `pacing.cuts_per_min` never reaches the plan because cards rate is hardcoded; patch maps it to `cards.per_min`, preserving the retained default when absent.
  - `[false]` `[reject]` Blind hunter: "zoom/cards/music are fixed defaults, not the selected style" — `SavedStyle` guidance contains only captions and pacing; there are no zoom, music or SFX traits in the selected style to follow, so retained-engine defaults are the only available behavior. The cards/pacing part is kept as the preceding patch row.
  - `[low]` `[reject]` Blind hunter: `engine_commit` is a descriptive label, not a VCS id — real engine identity is carried by `engine_sha256` and `dependency_lock_sha256`; adding a runtime git dependency for a cosmetic field is not worth the manifest change.
  - `[medium]` `[defer]` Blind hunter: the review player has no separate caption track — burned-in captions satisfy "includes captions", but an accessible track needs a new media route and DOM surface, consistent with the cut panel's existing proof-of-concept verification boundary.
  - `[low]` `[patch]` Blind hunter: `Application.edit()` treats any unrecognized action as `start`; patch adds an explicit `start` guard.
  - `[medium]` `[patch]` Blind hunter and verification-gap: `hosted.test_edits` is absent from `tests/demos.sh` and `.github/workflows/check.yml`; patch adds it to both module lists.
  - `[low]` `[patch]` Blind hunter: `test_web.py` contains a tautological `replace("edit-video", "edit-video")` assertion, `edit_worker.py` has unused `re`/`CutError` imports, and `_expire()` labels a timed-out running job `queue_expired`; patch the assertion, drop the imports, and fix the label with the expiry change.
  - `[medium]` `[patch]` Edge-case hunter: a fenced `publish()` result is ignored by `Worker.run_once()`, leaving the attempt running; patch records a `processing_failed` failure when publication returns false.
  - `[medium]` `[patch]` Edge-case hunter: the stage header renders 8-character short ids while the spec requires exact result, cut and style versions; patch renders the full values.
  - `[medium]` `[patch]` Verification-gap: no test proves pinned caption guidance reaches the published plan; patch adds applied-guidance or plan-digest assertions to the real-worker and HTTP tests.
  - `[medium]` `[defer]` Verification-gap: edit-panel behavior is verified only by source-text assertions; an executed-browser check is reasonable but needs new browser-test machinery, matching the cut panel's opt-in smoke.
  - `[medium]` `[patch]` Verification-gap "Other findings": `status()` expires jobs in a local dict but computes `can_start` from raw DB rows; patch persists expiry before computing `can_start` (same fix as the status-expiry row).

## Design Notes

The saved style catalog is process-local in this proof of concept, so the dispatch transaction snapshots the pinned style id, version and guidance into the job input. The worker is therefore stateless with respect to that catalog and cannot drift to a different or later style. The local engine contributes planning, validation and rendering only; all identity, provenance, authorization and publication stay in the hosted workflow. A published preview revision is deliberately not an approval: approval, learning and final rendering remain later stories, and no reusable authorization token crosses the worker boundary. Staged worker output is never reviewable; only a complete manifest with matching binding, digests and provenance can advance the project.

## Verification

**Commands:**

- `python3 -m unittest -v hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web` -- expected: all tests pass, including real-worker rendering, transaction races and every matrix row.
- `python3 tests/check_plugins.py` -- expected: repository checks pass.
- `git diff --check` -- expected: no whitespace errors.

**Manual checks (if no CLI):**

- Run the hosted workspace locally with an approved cut and an approved style, start styling, and confirm the preview is labeled as an edit preview, plays at 9:16, and leaves the master allowance and saved style untouched.
- Confirm `hosted/README.md` states that styling is gated on cut approval and never authorizes learning, approval or final rendering.

## Auto Run Result

Status: done

Implemented change: a hosted styled-preview stage now starts only from an approved, current cut and an exact approved named style, snapshots that style's identity and guidance into an immutable job, reuses the unmodified cooked. planner/checker/renderer through an isolated worker, and publishes a revision-bound, provenance-bearing preview. The workspace shows the preview with exact result/cut/style identity, labels superseded previews stale, and keeps it distinct from an approval, master render, saved-style change, learning action or final render.

Files changed:
- `hosted/edits.py` (new) — edit contract, manifest validation, principal-scoped commands, playback grants, stale-preview detection and long-provenance validation.
- `hosted/edit_worker.py` (new) — isolated worker adapter that maps caption guidance and pacing into the pinned plan, runs `plan.py`/`check.py`/`edit.py`, and fails closed on fenced publication.
- `hosted/persistence/migrations/005_styled_previews.sql`, `hosted/persistence/sqlite.py`, `hosted/persistence/__init__.py` — edit jobs/revisions, schema bump, transactional start and approval gate, lease retry/fencing, publication and deletion cascade.
- `hosted/projects.py` — styling/edit-review stage constants and project edit-revision pointer.
- `hosted/uploads.py` — separate private `edit-objects` root.
- `hosted/api/app.py`, `hosted/api/http.py`, `hosted/api/README.md`, `hosted/README.md` — edit status/start/media routes, strict payloads, error mapping and operator docs.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` — edit-preview panel, stage header with full identities, 9:16 player, stale labeling and responsive layout.
- `hosted/test_edits.py` (new), `hosted/test_persistence.py`, `hosted/test_api.py`, `hosted/test_web.py` — matrix, real-worker, race, HTTP and source coverage.
- `.github/workflows/check.yml`, `tests/demos.sh` — normal-CI wiring for the new suite.
- `_bmad-output/implementation-artifacts/epic-4-context.md` (new) — compiled planning context for Epic 4.

Review findings breakdown: 25 findings — 18 patched (13 medium, 5 low), 4 deferred (3 medium, 1 low), 3 rejected (2 false, 1 low). Rejections: the "primary surface mismatch" finding was false because the spec is the sole source of truth and the matrix audit passed; the "fixed zoom/cards/music defaults" finding was false because saved-style guidance carries no such traits; the `engine_commit` literal was rejected as a cosmetic label because real identity is carried by the SHA fields. Deferred: source-text-only UX verification, creator instructions bound as identity but not reinterpreted by a deterministic planner, no separate caption track, and no executed-browser edit-panel check.

Follow-up review recommended: true. Specific unverified risk: the deferred items — creator instructions are bound as immutable identity but never reinterpreted into plan settings, and the player relies on burned-in captions without an accessible track; the edit panel is verified by source-text assertions rather than an executed browser, and the default Remotion renderer was not exercised because tests inject a real FFmpeg renderer.

Verification performed: `python3 -m unittest -v hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web` → 74 tests, OK; `python3 tests/check_plugins.py` → plugins ok; `git diff --check` and `git diff --cached --check` → clean; `bash -n tests/demos.sh` → ok. The step-03 matrix audit confirmed all nine I/O rows have covering tests that ran and passed.

Residual risks: the saved-style catalog and SQLite storage remain single-process proof-of-concept infrastructure; production object storage, worker deployment and multi-process locking are operator concerns. The injected FFmpeg renderer proves a playable 9:16 artifact but not the optional Remotion/Node render path.
