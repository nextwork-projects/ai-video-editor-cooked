---
title: 'Approve the Styled Edit'
type: 'feature'
created: '2026-11-25'
status: 'done'
baseline_revision: 'd073cbd30684233682ed76eeb219f31e00781765'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Creators can review and revise styled previews but cannot explicitly approve one. Later learning and master actions therefore lack a trustworthy accepted edit identity.

**Approach:** Record account-scoped, idempotent approval of the exact current published edit, expose it beside the reviewed player, and enforce a shared transactional prerequisite for future learning and master commands. Support returning to cut review so changed cuts make old edits stale and require regenerated styling.

## Boundaries & Constraints

**Always:** Approval names the exact displayed revision and its immutable cut/style identity. Authorize within the same transaction as the approval or downstream consumer's dispatch. Require live account-owned project, current published edit, current approved cut, matching project style pin, and no active cut/edit replacement job. Repeated approval returns the same approval event. Preserve historical approval for audit; a new published edit is unapproved and a changed cut makes the previous edit stale. Pause approval/downstream authorization while replacement work is pending. Failed or declined revisions keep the previous usable preview and its historical approval when the inputs remain current. Enable the real approve-edit → change-cut → approve-cut → regenerate-style journey with mutual exclusion between cut/edit work. Keep exact revision identity visible, identify selected style/version, and disable actions on stale/unknown status. Existing consent, cumulative revision operations, previous-preview retention, signed account-private media and cut approval behavior remain intact.

**Never:** Never infer approval from playback, worker completion, historical rows alone, or entitlement allowance. Never issue reusable authorization tokens across transactions. Never mutate engine scripts, old migrations 001–006, saved named style, or master usage. Do not build Epic 5 learning workers/proposals or Epic 6 rendering/reservations: the exposed learning/master checks only verify prerequisites and must explicitly report that no downstream action was dispatched. Never present a preview as an approved master or claim unexecuted browser checks passed.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Exact approval | Current published preview and current approved cut | Persist stable approval bound to exact edit/cut/style; show approved revision | None |
| Duplicate approval | Same revision, including independent connections | Return same event without distinct approved edit | Idempotent response |
| Stale/foreign/deleted | Wrong current edit, wrong account/project, deleted project | No approval or downstream dispatch; retain correct preview | Named conflict or private 404 |
| Replacement pending | Queued/running cut or edit replacement | Refuse approval and downstream use until work settles | Named in-progress refusal |
| Revised edit | Approved parent, successful child publication | Child requires approval; parent history never authorizes child | Named unapproved refusal |
| Refused/failed revision | Clarification, unsupported, no-change or exhausted worker failure | Prior preview and matching approval remain available after work settles | Existing named outcome |
| Changed cut | Approved edit, creator changes and approves cut | Previous edit visibly stale; cannot authorize; regenerate from current cut and review again | Named stale refusal |
| Downstream prerequisite | Learning analysis or master confirmation requested before approval | Shared server guard refuses; no learning/render/style/usage writes | Named edit-not-approved refusal |
| Approved prerequisite | Explicit learning/master prerequisite check | Exact approved identity returned; explicitly no downstream dispatch | None |
| Uncertain browser status | Refresh fails or another tab changes revision | Approval disabled until fresh authoritative state; preserve unsent note | Adjacent status/recovery message |

</intent-contract>

## Code Map

- `hosted/edits.py:508-617` — `Edits.request/revise/status` own project scoping and admission; status currently hardcodes `approval: None`. Add approval and separate learning/master prerequisite methods using the common store guard.
- `hosted/persistence/sqlite.py:104, 734-774` — `Database.transaction` uses `BEGIN IMMEDIATE`; `SqliteCuts._require_review/approve/require_styling_approval` supply stable approval history and caller-connection authorization pattern. Reuse that boundary.
- `hosted/persistence/sqlite.py:872-1210` — `SqliteEdits` request, revise, status, `_current`, publish; add approval persistence, exact-current guard and cut/edit active-job checks. Approval stays in `edit_review`, no invented future stage.
- `hosted/persistence/sqlite.py:673,816` and `hosted/cuts.py` — correction request/publication currently require cut review. Add deliberate, transactional return to cut review with pending-work exclusion; preserve worker fences and current cut identity.
- `hosted/persistence/migrations/004_cut_approvals.sql:4` and `005_styled_previews.sql:28` — ledger/composite FK pattern; add migration 007, never modify old migrations. Bump `SCHEMA_VERSION`.
- `hosted/api/app.py:307`, `hosted/api/http.py:54,370` — edit action dispatch and exact-body, same-origin JSON routes. Add `{revision}` approval and separate learning/master prerequisite routes with honest no-dispatch semantics.
- `hosted/web/pages/project.html:50-79`, `hosted/web/static/app.js:551,582,653-912`, `app.css` — exact visible revision, cut and edit controllers, request locks and recovery. Replace obsolete approval-later text; display exact style id/version and approval button/status. Cross-panel state changes need fresh authoritative refresh.
- `hosted/test_edits.py:159,495,671,807` — fast seed/publish helpers, stale SQL proxy, revision chains and failure recovery. Replace proxy-only stale proof with real recut/regenerate coverage.
- `hosted/test_persistence.py:111,133,164` — migration/reopen and independent-connection transaction ordering patterns; update schema assertions and cover guarded downstream consumer writes.
- `hosted/test_api.py:322,692`, `hosted/test_web.py:131`, `hosted/browser_cut_smoke.py:84` — approval HTTP matrix, edit journey, source checks and executable browser precedent. Prefer fast non-FFmpeg approval cases; browser source assertions alone do not prove runtime behavior.
- `hosted/README.md:133,174`, `hosted/api/README.md:104` — obsolete no-approval claims; document approval, invalidation, recovery and prerequisite-only future seams.
- `plugins/ai-editor/lib/ai_editor/review.py:3965,4351,5240` — read-only local exact-round semantics, not hosted authority or dispatch.

## Tasks & Acceptance

**Execution:**

- `hosted/persistence/migrations/007_edit_approvals.sql`, `hosted/persistence/sqlite.py` — add historical exact-revision approval ledger and version bump; implement transactional approval and shared caller-connection downstream guard, with stable replay and live input/job checks.
- `hosted/persistence/sqlite.py`, `hosted/cuts.py` — support returning from styled review to current-cut correction and regeneration; exclude simultaneous cut/edit replacement work transactionally and preserve existing completion fences.
- `hosted/edits.py` — expose approval/current eligibility and named blocking reasons; add approval and learning/master prerequisite checks that share the transactional guard.
- `hosted/api/app.py`, `hosted/api/http.py` — add exact-body account-scoped approval and prerequisite routes, strict validation, same-origin rules and named errors. Return explicit prerequisite-only/no-dispatch status for future command checks.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` — add visible style identity and exact-revision approval action/status; handle pending/stale/error/replay and cross-panel refresh without losing unsent revisions. Keep keyboard names, focus and responsive existing tokens.
- `hosted/test_edits.py`, `hosted/test_api.py` — exercise every matrix row through actual public commands, including approved-parent/new-child, failed revision restoration, account privacy, strict bodies, pending jobs and real cut-change/regenerate journey. Assert style/master usage unchanged.
- `hosted/test_persistence.py` — verify additive migration/reopen, duplicate approval, deletion and both independent-connection orderings of approval/replacement and guarded consumer dispatch/replacement; consumer writes must share the authorization transaction.
- `hosted/test_web.py`, `hosted/browser_cut_smoke.py` or adjacent edit browser smoke — execute approval/reload/stale/status-failure behavior with existing browser machinery where available; record exact limits if runtime unavailable.
- `hosted/README.md`, `hosted/api/README.md` — describe implemented approval and recut flows, invalidation and honest future prerequisites.

**Acceptance Criteria:**

- Given a styled preview with exact revision and selected style identified, when its approval action is invoked, then only that current revision receives a durable stable approval, including repeat calls and reload.
- Given approval followed by replacement work, when the replacement is pending or a new preview is published, then downstream use is refused during work and the new preview requires its own approval.
- Given an approved edit, when the creator changes and approves the cut through supported commands, then the old preview is marked stale and a newly generated styled preview from the approved current cut requires review and approval.
- Given no usable edit approval, when either learning or master prerequisites are requested, then the service rejects by name with no dispatch or usage mutation; given usable approval, when checked, then exact input identity is returned without claiming downstream work ran.
- Given competing transactions, when approval or a guarded consumer races replacement/deletion, then either the prior valid action commits before invalidation or authorization fails after invalidation; no stale action crosses the transaction boundary.
- Given keyboard use, reconnect or failed status refresh, when the review page changes state, then approval stays tied to the displayed revision, uncertainty disables it, and accessible text describes approval or the blocking reason.

## Spec Change Log

## Review Triage Log

### 2026-11-25 — Review pass
- verdicts: 11 findings — high 0, medium 8, low 3, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` Independent cut stores must not invent a two-attempt edit retry policy — fallback expiry now queries without applying an unconfigured retry policy, with a three-attempt regression.
  - `[medium]` `[patch]` Cut status polling must not expire edit jobs in unrelated projects — expiry is scoped to the requested project and covered by a cross-project regression.
  - `[low]` `[patch]` Long style identities must wrap in the stage header — added `overflow-wrap: anywhere` and a source assertion; browser mobile smoke also uses a long style identity.
  - `[medium]` `[patch]` A failed cut correction must leave the unchanged current cut approvable — removed the failed-job exclusion and added recovery coverage.
  - `[low]` `[patch]` Cut-review messaging must explain that corrections remain available during edit review — replaced the contradictory inactive-review message.
  - `[medium]` `[patch]` Persistence coverage must exercise real cut/edit dispatch races, not only synthetic dispatch rows — added both independent-connection orderings and admission assertions.
  - `[medium]` `[patch]` Approval guards need executed coverage for missing cut approval and cleared style pin — added named-refusal and no-insertion tests.
  - `[medium]` `[patch]` Browser smoke must not claim another-tab coverage while using one page and a synthetic focus event — narrowed the comment and assertion to same-page publication plus focus-event refresh.
  - `[medium]` `[patch]` The edit browser smoke must run in the configured browser job — CI installs Chromium and runs both cut and edit smokes.
  - `[low]` `[patch]` Style-pin staleness must not be described as an older-cut problem — status carries `stale_reason`, the UI distinguishes style recovery, and focused coverage asserts the reason.
  - `[medium]` `[patch]` The approval button needs an automated runtime gate — the edit browser smoke now runs in the browser job and exercises approval, replay and reload.

## Design Notes

Approval is a historical event plus live validity checks, following the cut ledger. Keeping history avoids rewriting an accepted revision while preventing history from becoming authority for a child or stale cut. Pending replacement temporarily blocks downstream use; failure restores eligibility only if all current inputs still match. Future consumers must call the guard inside their own dispatch transaction; HTTP prerequisite results are informational, never reusable capabilities.

## Verification

**Commands:**

- `python3 -m unittest -v hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web hosted.test_cuts` — approval, matrix, migration, transaction orderings, public API and existing flow checks pass.
- `python3 -m unittest discover -s hosted -t . -q` — hosted regression suite passes.
- Existing executable browser smoke adapted for edit approval — approval/reload/stale/refresh-failure cases pass when browser available; otherwise record limitation.
- `python3 tests/check_plugins.py` — repository plugin checks pass.
- `git diff --check` — no whitespace errors.

### Implementation Verification and Matrix Audit

Parent verification: targeted suite 120 tests passed; hosted discovery 246 tests passed; Chrome edit and cut smokes passed; plugin checks, JS syntax and staged whitespace check passed. Browser smokes use fixture ASR/interpreter and an FFmpeg preview renderer, not production inference or Remotion.

| Matrix row | Executed passing coverage |
|---|---|
| Exact approval | `EditsTests.test_exact_edit_approval_and_prerequisites_do_not_dispatch_or_change_style_or_usage`; edit browser keyboard approval/reload |
| Duplicate approval | `StyledPreviewPersistenceTests.test_duplicate_edit_approval_uses_one_event_across_independent_connections`; HTTP repeat equality |
| Stale/foreign/deleted | `EditsTests.test_edit_approval_privacy_stale_style_and_deleted_subject`; `EditApprovalApiTests` privacy/deletion matrix |
| Replacement pending | `EditsTests.test_approved_parent_pending_replacement_and_unapproved_child`; real recut journey; API queued/running checks |
| Revised edit | `EditsTests.test_approved_parent_pending_replacement_and_unapproved_child`; browser concurrent publication |
| Refused/failed revision | `EditsTests.test_declined_clarified_and_no_change_requests_preserve_usable_approval`; `test_failed_and_expired_revision_jobs_keep_the_previous_preview` |
| Changed cut | `EditsTests.test_real_approved_edit_recut_reapprove_and_regenerate_journey`; edit browser recut/regenerate |
| Downstream prerequisite | `EditsTests.test_exact_edit_approval_and_prerequisites_do_not_dispatch_or_change_style_or_usage`; HTTP prerequisite matrix |
| Approved prerequisite | Same domain/HTTP tests plus `StyledPreviewPersistenceTests.test_edit_approval_and_guarded_dispatch_serialize_with_replacement_and_deletion` |
| Uncertain browser status | Edit browser failed-refresh lock, note retention, concurrent publication/stale approval recovery |

## Auto Run Result

Status: done

Implemented change: added durable, idempotent approval for the exact current styled edit revision, with immutable cut/style identity and transactional live-input guards. New previews require separate approval; stale cuts, style changes, replacement jobs, foreign projects and deleted projects cannot authorize downstream use. The supported recut flow returns through cut review, cut approval, regenerated styling and a fresh edit approval. Learning/master routes are explicit prerequisite checks only and report `prerequisite_only: true` and `dispatched: false`.

Files changed: `hosted/persistence/migrations/007_edit_approvals.sql` adds the approval ledger; `hosted/persistence/sqlite.py` adds migration, approval, scoped job expiry, transaction guards and dispatch race handling; `hosted/edits.py`, `hosted/cuts.py`, `hosted/api/app.py` and `hosted/api/http.py` add domain/API behavior; `hosted/web/pages/project.html`, `hosted/web/static/app.js` and `hosted/web/static/app.css` add exact identity, approval UI, recovery messaging and responsive wrapping; tests and browser smokes cover persistence, API, UI, recut and concurrency; README files document the contract; CI runs both browser smokes.

Review findings breakdown: 11 patch findings applied — 8 medium and 3 low; no high, false or maybe-false findings. The patch pass covered retry-policy and expiry scoping, failed-cut recovery, truthful UI state, style-specific stale messaging, real dispatch races, missing guard cases, long identity wrapping and automated edit-browser execution.

Follow-up review recommendation: false. No high findings were patched; the remaining browser limitation is explicit: smokes use fixture ASR/interpreter decisions and an FFmpeg preview renderer rather than production inference or Remotion.

Verification performed: targeted hosted suite passed with 125 tests; full hosted discovery passed with 251 tests; Chrome edit and cut browser smokes passed; `python3 tests/check_plugins.py` passed; `node --check hosted/web/static/app.js` passed; `git diff --check` passed.

Residual risks: production AI inference, production Remotion rendering and true multi-tab browser coordination remain outside the deterministic smoke environment. The edit browser smoke intentionally verifies same-page publication plus focus-event refresh, and does not claim multi-tab execution.
