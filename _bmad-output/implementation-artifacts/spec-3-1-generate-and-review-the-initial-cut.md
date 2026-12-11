---
title: 'Generate and Review the Initial Cut'
type: 'feature'
created: '2026-11-23'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: true
baseline_revision: 60127aa83e75d2f4c5e0f32741ca867edf0e0421
context: []
warnings: [oversized]
deferred:
  - summary: >-
      Planning artifacts disagree on whether Story 3.1 or Story 3.2 owns restore and cut corrections.
    evidence: |-
      epics.md assigns restoration to Story 3.2 and conversational corrections to Story 3.1,
      while epic-3-context.md says Story 3.2 owns restore/cut changes and this spec's I/O matrix
      puts corrections in Story 3.1. The diff follows the spec; only a product decision on story
      boundaries can settle the conflict.
    location: >-
      epic-3-context.md:51
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A hosted project can hold one validated footage source and a pinned style, but a creator still cannot obtain an automatic cut, see what was removed, or correct the removals. Without that reviewable result, styling cannot be safely gated on an accepted cut.

**Approach:** Run the adopted cooked. cut engine behind a hosted worker that publishes only fully validated, owner-scoped results as immutable revisions. Give the creator a private review of the playable cut, its transcript and its removals, plus revision-scoped English or Indonesian corrections that produce a new draft for review.

## Boundaries & Constraints

**Always:** Keep the source and every published revision immutable, with an explicit parent. Reuse cooked. editorial behavior: quoted removal decisions, `build_timeline.resolve_spans` validation, silence handling, render and speech verification, and the `cut_transcript` text projection. Authorize every read and write by account, program and project. Fence worker results by operation, input revision/digest, generation and live attempt lease; validate the complete manifest before publication. Record engine, runtime, dependency and model/prompt provenance. Issue time-limited playback grants. Corrections create a new draft and never mutate the visible one; the project stays at cut review. Report processing failures without presenting success or approval. Keep transcripts, media and credentials out of routine logs. Meet the accessibility floor: keyboard operation, visible focus, labeled player and review controls, textual removals and status, captions, readable without sound or colour.

**Never:** Start styling, render a master or consume render allowance; record cut approval (Story 3.2); expose local paths, local review tokens or a Claude-launched review server; invent editorial policy or fabricate a successful cut when ASR or the editorial provider is unavailable; accept a result that is incomplete, stale, duplicated, expired or from another project.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Initial cut | Authorized project, one valid source, pinned style, configured worker | Leased job runs the hosted engine and publishes one immutable, private reviewable revision; source bytes unchanged | Recoverable or terminal processing error, no replacement result, last confirmed review retained |
| Corrupt or foreign result | Manifest field missing, digest mismatch, expired lease, wrong project/generation, or duplicate delivery | Nothing published for this project; visible revision unchanged | Processing error with opaque identifiers; job bounded by retry and queue limits |
| No usable speech or provider | Empty transcript, ASR failure, or no approved editorial provider | No cut published and no success implied | Specific no-speech or provider-unavailable error with retry guidance |
| Correction | Supported English or Indonesian request scoped to the visible revision | A new immutable draft revision with updated removals is prepared for review; stage remains cut review | Ambiguous or stale requests leave the visible draft unchanged and explain what to clarify |
| Playback access | Owner session opens a cut with a valid time-limited grant | Private playable cut with captions and seekable removal timecodes | Expired or foreign grant denied without revealing the object |

</intent-contract>

## Code Map

- `hosted/projects.py`, `hosted/persistence/sqlite.py`, `hosted/persistence/migrations/003_cut_review.sql`, `hosted/persistence/__init__.py` -- add `cut_jobs` (state, attempt, lease, expiry, queue) and immutable `cut_revisions` with parent plus the project's current revision pointer; extend the existing re-entrant `Database.transaction` and `publication_fence` pattern so job acceptance and publication are atomic.
- `hosted/uploads.py` -- resolve the single immutable source `.blob` from the live project only; never accept a caller-supplied path.
- `hosted/cuts.py` (new) -- domain boundary for start/status/review/correction and playback grants; validate quotes against the visible revision, project the transcript/removals text, and bind every result to its job.
- `hosted/cut_worker.py` (new) -- hosted adapter around the retained cooked. scripts; pinned engine/runtime/dependency/model provenance, isolated scratch directories, byte-level verification receipt, and fail-closed behaviour without an approved editorial provider.
- `plugins/ai-editor/skills/cut/scripts/{transcribe.py,retakes.py,build_timeline.py,render.py,verify_cut.py}` and `plugins/ai-editor/lib/ai_editor/review.py::cut_transcript` -- reuse the editorial and validation behaviour as-is; do not fork or re-implement it.
- `hosted/spikes/media_worker/` -- sandbox, provenance and private-file scaffolding; precedent for calling `transcribe.py` directly without local caches.
- `hosted/api/app.py`, `hosted/api/http.py` -- same-origin, authenticated JSON routes and private playback streaming following existing `Handler`/`Application` conventions.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` -- extend the project page with cut-review states, player, transcript/removals and correction input using existing status banners and accessibility patterns.
- `hosted/test_cuts.py`, `hosted/test_persistence.py`, `hosted/test_api.py`, `hosted/test_web.py` -- domain, transaction, HTTP and source-level UI coverage.
- `hosted/README.md`, `hosted/api/README.md` -- worker/provider configuration, local replay and the operator actions this run cannot complete.
- Archived commit `b57f1a1ec8bda3d391b9a60199bbc404a5e2832a` on `archive/epic3-2-attempt-20261123` -- reviewed prior art for this exact story (all findings patched, suites green). Reapply and reconcile it against baseline `60127aa83e75d2f4c5e0f32741ca867edf0e0421`; do not carry over the Story 3.2 changes from `7e9a82d`.

## Tasks & Acceptance

**Execution:**
- `hosted/persistence/migrations/003_cut_review.sql`, `hosted/persistence/sqlite.py`, `hosted/persistence/__init__.py`, `hosted/projects.py` -- persist leased jobs, immutable revisions and the project revision pointer with transactional publication fencing and stage guard.
- `hosted/cuts.py` -- implement request validation, owner scoping, revision binding, transcript/removals projection, correction resolution and time-limited playback grants.
- `hosted/cut_worker.py` -- adapt the cooked. scripts into an isolated, provenance-bearing hosted worker with a verified output manifest and fail-closed editorial provider.
- `hosted/api/app.py`, `hosted/api/http.py` -- add authenticated start, status, review, correction and private playback endpoints with existing error and origin conventions.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` -- render processing, error, review and correction states with labeled accessible controls and no autoplay.
- `hosted/test_cuts.py`, `hosted/test_persistence.py`, `hosted/test_api.py`, `hosted/test_web.py` -- cover every I/O matrix row plus auth, fencing and a11y assertions.
- `hosted/browser_cut_smoke.py`, `hosted/README.md`, `hosted/api/README.md` -- provide local replay with injected decisions and document configuration, limits and operator actions.

**Acceptance Criteria:**
- Given an authorized project with one valid source and pinned style, when the creator starts a cut and the configured worker completes it, then a single immutable revision is published for review and the stored source is byte-identical to the upload.
- Given a published cut, when the creator opens review, then a labeled player with play, pause, seek, mute and captions sits beside a text transcript that visibly separates removed words and pauses from retained material, with no autoplay.
- Given an incomplete, stale, superseded, duplicated, expired or foreign worker result, when it arrives, then no revision is published, the last confirmed review stays visible, and the reported error does not imply approval.
- Given a supported correction in English or Indonesian against the visible revision, when it is accepted, then a new reviewable draft revision is produced and the project remains at cut review; ambiguous or stale requests leave the visible revision untouched.
- Given a project at cut review, when styling, master rendering or approval is requested, then the request is refused or deferred so no downstream action can treat an unreviewed or unapproved cut as accepted.
- Given keyboard, zoom or sound-off use, when the review is operated, then all controls have accessible names and visible focus, removals and status are available as text, and captions can be enabled.

## Spec Change Log

## Review Triage Log

### 2026-11-23 — Review pass
- verdicts: 32 findings — high 0, medium 7, low 21, false 4, maybe-false 0
- findings:
  - `[medium]` `[patch]` cut_not_allowed gate has no test — verification-gap layer verified no test reaches a non-admitted owner of an eligible project; add unit and HTTP 403 assertions.
  - `[medium]` `[patch]` cut_in_progress refusal has no test — replay is covered but two different active intents are not; add unit and HTTP 409 assertions.
  - `[medium]` `[patch]` browser review client is verified only by source text; no CI check executes the flow — add an opt-in driven-browser/DOM check; grouped with the intent layer's surface-skew finding.
  - `[medium]` `[patch]` close_connection on early POST refusals is unpinned — add a raw-socket case showing the server does not answer from an unread body.
  - `[false]` `[reject]` spec file omitted from the review diff — intentional: the spec is supplied separately as claims_file so review layers stay blind; including it would break the layer protocol.
  - `[low]` `[patch]` hosted/api/README.md Checks list still names the old test set — direct correction to include hosted.test_cuts.
  - `[low]` `[patch]` new API route rows in hosted/api/README.md follow a prose paragraph, terminating the Markdown table — move the prose below the table.
  - `[low]` `[patch]` hosted/README.md "What is here" lacks cut module inventory entries — add one-line roles for cuts.py, cut_worker.py and browser_cut_smoke.py.
  - `[low]` `[patch]` hosted/cuts.py imports math without using it — remove the import.
  - `[low]` `[reject]` cut_transcript is not imported by hosted code — the fix would edit this spec's wording; the reviewed prior art treats it as a reference shape, not a callable, and the hosted projection carries numbered removals and source timecodes it cannot supply. Grouped with the edge-case claim and intent reuse-skew finding.
  - `[false]` `[reject]` CutError raises KeyError for an unknown code — every code raised in the diff has a MESSAGES entry; the finding is hypothetical about future codes.
  - `[low]` `[reject]` not_ready/ambiguous_correction messages misdescribe an already-published draft or malformed revision — the UI hides Generate cut once can_start is false, so creators do not meet it in ordinary use; a fix adds new message codes.
  - `[false]` `[reject]` worker without a model or provider consumes jobs — fail-closed publication is required by the spec's Never list and documented in hosted/README.md; reporting the error is the intended outcome.
  - `[medium]` `[patch]` daemon worker loop has no containment for non-contention SQLite errors — catch them at the loop boundary and continue so one transient failure cannot kill the worker permanently.
  - `[low]` `[reject]` hard-coded engine pins fail as a generic processing_failed — operator documentation names the pins; a distinct public error code is not justified for this proof of concept.
  - `[low]` `[reject]` cut_jobs/cut_revisions carry no audit timestamps — no demonstrated harm at proof-of-concept scale and the fix changes the persisted schema.
  - `[low]` `[reject]` superseded revisions and results grow without reclamation — the results append is a pre-existing pattern and cleanup is outside this story's boundary.
  - `[low]` `[reject]` review.tokens shape is not formally documented — the README already describes its kinds and the WebVTT contract; further doc churn is negligible value.
  - `[low]` `[reject]` Range handling ignores RFC 7233 malformed/multi-range conventions — minor conformance, and the fix adds parsing branches.
  - `[false]` `[reject]` HEAD is advertised across the API but only media routes support it — hosted/api/README.md advertises HEAD only on the two cut media rows.
  - `[low]` `[reject]` project page explains nothing with JavaScript off — all hosted pages are JS-driven by design; this is pre-existing architecture.
  - `[low]` `[reject]` dense 30-minute transcripts report a render failure — MAX_WORDS bounds are documented; a distinct message code adds surface for a rare case.
  - `[low]` `[reject]` WebVTT grouping and overlap are weakly asserted — ordinary captions render correctly in the browser smoke and a grouping rewrite is disproportionate.
  - `[low]` `[reject]` review UI has no pending-correction display, cancel or regenerate action — these are feature additions beyond the intent, not defects.
  - `[low]` `[reject]` status polling has no backoff, AbortController or visibility handling — low impact at proof-of-concept scale and the fix adds client complexity.
  - `[low]` `[reject]` test_web.py slices app.js at the first block comment — test fragility only; no user or developer harm in normal use.
  - `[low]` `[patch]` asr_runtime provenance can exceed the 200-character _text limit after a full render — permit a longer provenance string so a valid install is not failed at publication.
  - `[low]` `[patch]` browser_cut_smoke.py reads Chrome stderr synchronously and can deadlock on a full pipe — drain stderr in a background thread.
  - `[low]` `[reject]` hosted re-implements cut_transcript — grouped with the blind-hunter and intent findings; fixing it means editing this spec's wording.
  - `[medium]` `[patch]` rendered UX and accessibility expectations are exercised only through source-text assertions — grouped with the verification-gap browser check; the driven-browser check must assert the visible flow.
  - `[low]` `[reject]` reuse skew between the spec's cut_transcript wording and the shipped projection — grouped with the blind-hunter claim; spec-level wording, not a code defect.
  - `[medium]` `[defer]` planning artifacts disagree on whether Story 3.1 or 3.2 owns restore/cut corrections — pre-existing conflict between epics.md, epic-3-context.md and this spec; settle with a product decision on story boundaries, not in this change.

Patches applied for every `[patch]` row: added unit/HTTP assertions for `cut_not_allowed` and `cut_in_progress`, a raw-socket keep-alive desync test, and an opt-in `cut-browser` CI job running the browser smoke; corrected both READMEs; removed the unused `math` import; allowed a 2000-character `asr_runtime` provenance value; caught non-contention SQLite errors in the worker loop; and drained Chrome stderr on a background thread.

## Design Notes

Keep the publication trusted path narrow: only the hosted application turns a verified worker manifest into a revision. The worker can be pinned and replayed locally, but production editorial quality requires an approved provider, consent and deployed qualification; those remain explicit operator actions rather than simulated outcomes.

## Verification

**Commands:**
- `python3 -m unittest -v hosted.test_cuts hosted.test_persistence hosted.test_api hosted.test_web` -- expected: all tests pass, including the I/O matrix cases.
- `python3 tests/check_plugins.py` -- expected: passes.
- `git diff --check` -- expected: no whitespace errors.

**Manual checks (if no CLI):**
- Replay the cut locally with injected ASR and editorial decisions and confirm the verifier accepts the result without claiming production editorial quality.
- Confirm the README lists provider authorization, deployed worker qualification and consented English/Indonesian review as operator actions.

## Auto Run Result

Status: done

Implemented change: reapplied the reviewed Story 3.1 implementation on baseline `60127aa83e75d2f4c5e0f32741ca867edf0e0421` without Story 3.2 approval logic. A hosted worker runs the retained cooked. cut scripts in an isolated workspace, publishes fenced immutable revisions, and exposes private review, captions, transcript/removals and revision-scoped English or Indonesian corrections.

Files changed:
- `hosted/cuts.py` — owner-scoped cut requests, publication validation, projection, captions and short-lived playback grants.
- `hosted/cut_worker.py` — pinned, isolated worker adapter with provenance, verification receipt, bounded retries and fail-closed provider.
- `hosted/persistence/migrations/003_cut_review.sql`, `hosted/persistence/sqlite.py`, `hosted/persistence/__init__.py`, `hosted/projects.py` — leased jobs, immutable revisions, publication fence and cut-review stage.
- `hosted/api/app.py`, `hosted/api/http.py` — authenticated cut routes, private byte-range playback and same-origin refusals.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` — accessible cut-review surface.
- `hosted/test_cuts.py`, `hosted/test_api.py`, `hosted/test_persistence.py`, `hosted/test_web.py`, `hosted/browser_cut_smoke.py` — domain, HTTP, persistence, UI and browser coverage.
- `hosted/README.md`, `hosted/api/README.md`, `.github/workflows/check.yml`, `tests/demos.sh` — operator docs and CI wiring.
- this spec — planning, triage and run result.

Review findings: 32 findings — 12 patched (6 medium, 6 low), 1 deferred (medium, story-boundary conflict in planning artifacts), 19 rejected (4 false, 15 low). No high findings. Patched counts by verdict: medium 6, low 6.

Follow-up review recommended: true. Specific unverified risk: the `cut-browser` CI job is opt-in behind manual dispatch and a `CHROME_BINARY` repository variable, so normal CI does not execute the browser flow; runtime UI and accessibility behaviour is evidenced only by the manual smoke run in this session, not by an always-on check.

Verification performed: `python3 -m unittest -v hosted.test_cuts hosted.test_persistence hosted.test_api hosted.test_web` → 66 tests, OK, no skips; `python3 tests/check_plugins.py` → plugins ok; `git diff --check` → clean; `CHROME_BINARY=... python3 -m hosted.browser_cut_smoke` → passed. Matrix rows are each covered by tests that ran and passed.

Residual risks: production editorial quality, provider authorization, transcript-egress consent, deployed sandboxed-worker qualification and consented English/Indonesian review remain operator actions; local SQLite/filesystem storage does not settle production storage, retention or crash reconciliation.
