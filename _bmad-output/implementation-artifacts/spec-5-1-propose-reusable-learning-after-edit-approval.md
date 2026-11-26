---
title: 'Propose Reusable Learning After Edit Approval'
type: 'feature'
created: '2026-11-25'
status: 'done'
baseline_revision: '9c3e156ad5c61a4497133245835e3707115c5e20'
baseline_commit: '9c3e156ad5c61a4497133245835e3707115c5e20'
review_loop_iteration: 1
followup_review_recommended: true
context: []
warnings: [oversized]
deferred:
  - summary: >-
      Define retention, pruning and audit timestamps for stored learning evidence and proposals before production.
    evidence: |-
      Migration 008 retains the creator's original correction text in learning_jobs.evidence and keeps proposals indefinitely; no timestamps or retention job exist. The intent requires durable evidence but leaves retention policy to launch prerequisites, so no pruning behavior is invented here.
    location: >-
      hosted/persistence/migrations/008_learning_proposals.sql
    severity: medium
---

<intent-contract>

## Intent

**Problem:** An approved styled edit has no durable learning analysis explaining which applied corrections could improve its selected named style. Existing process-local style resolvers cannot identify the authoritative current named-style version after reconnect or detect conflicting updates.

**Approach:** After exact edit approval, enqueue account-scoped learning from immutable applied correction evidence, then present revision-bound reusable candidates and content-specific exclusions without changing a saved preference. Provide durable named-style identity/base/current-version reads, bounded analysis jobs, retry and continuation without saving.

## Boundaries & Constraints

**Always:** Require the exact usable edit approval inside the transaction creating analysis work. Repeated approval/request replays existing work; explicit retry/reanalysis creates a fresh generation and review identity. Persist evidence, proposal and job state across service/database reopening. Bind account/program/project, approval, cut/edit revisions, selected style/base version, evidence/config digests and attempt/lease. Extract successful published ancestor operations and original correction requests; consolidate changes against baseline and cancel reversals. Honor explicit current-video-only scope; exclude content-specific replacements and video-local instructions. Use conservative local analysis over supported effective operations; do not send correction history to an external provider under correction-only consent. Report no reusable preference honestly. Show the actual owned style name, base version, current version and any conflict. Reject stale/malformed/foreign/expired/superseded/deleted results. Serialize with deletion and replacements; never block ordinary corrections behind learning. Keep style contents and master allowance unchanged. Preserve usable edit preview and existing approval/master-prerequisite contracts.

**Never:** Do not implement preference saving, consent ledger or future preference consumption (story 5.2). Do not call local taste/styleskill writers or use their files as hosted storage. Never invent names from IDs, treat process-local catalog state as durable authority, silently rebase proposals, infer consent from edit approval or silence, reserve a master, introduce a master prerequisite/order, select production providers, change landing pages or claim production readiness. Never edit migrations 001–007. Production remains blocked by existing configuration.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|---------------|----------------------------|----------------|
| Approved corrections | Exact approved current edit with applied caption/audio/visual corrections | Durable analysis and evidence-linked candidates; identify style name and base version; no style mutation | Named failure if catalog unavailable |
| No reusable change | No operations, explicit video-only request, content-specific choice, or net reversal | Explain empty result and exclusions without invented guidance | Continue without saving |
| Duplicate/reopen | Repeat approval/request or reopen database/service | Same logical current analysis; persisted status/proposal restored | No duplicate work |
| Failed/incomplete | Queued/running/failed analysis | Truthful state; retry after failure or continue without saving | No save eligibility |
| Stale source | Changed/pending cut/edit, mismatched approval, foreign/deleted project | No accepted late proposal or future write authorization | Named stale/private refusal |
| Worker fencing | Expired lease, superseded generation, altered manifest/evidence/settings | Reject publication; bounded recovery; no private errors logged | Named failure |
| Style conflict | Catalog head advanced beyond edit's pinned version | Preserve exact base provenance, identify base/current versions and conflict requiring new review | Never silently apply/rebase |
| Retry/recompute | Explicit retry of failed/stale analysis against eligible source | Fresh generation/proposal identity; old identity cannot authorize saving | Re-review required |

</intent-contract>

## Code Map

- `hosted/edits.py:527,646` — `Edits._scope`, `learning_prerequisite` and exact approval API; prerequisite remains informational. `resolve_action:238` / `guidance_for_operations:286` define bounded applied operations; `guidance_dict:295` currently supports captions/pacing only.
- `hosted/persistence/sqlite.py:104,1062,1109,1126` — `Database.transaction` uses `BEGIN IMMEDIATE`; `SqliteEdits._require_current`, `approve`, `require_edit_approval` authorize exact current revision in caller transaction. Preserve approval ledger and failed replacement recovery.
- `hosted/persistence/sqlite.py:929,1003,1184,1281` — durable edit dispatch/revise/status/publication patterns. UI turns are parent-filtered; query successful ancestry for learning rather than reading only current UI status. Revision `request` is not populated; original request is in jobs/turns.
- `hosted/persistence/sqlite.py:439,569` — environment binding and permanent project tombstone/deletion fence. Project-bound learning must cascade and reject deleted work.
- `hosted/persistence/migrations/006_edit_revisions.sql`, `007_edit_approvals.sql` — immutable ancestor operations/provenance and exact edit approval; additive learning/catalog migration starts at 008; update schema version.
- `hosted/edits.py:361`, `hosted/style_drafts.py:203,293` — two separate process-local catalogs. Preserve named-style ownership and approved-save semantics, introduce an authoritative durable catalog read/store adapter for name/history/head and connect existing registration/selection seams; existing development fixture registration must remain usable. No learning style-update command in this story.
- `hosted/api/app.py:128,154,307`, `hosted/api/http.py` — stdlib composition and strict same-origin account-scoped action routing. Catalog is currently empty on every restart. Wire learning service and dedicated status/retry commands here.
- `hosted/edit_worker.py:255`, `hosted/edits.py:133,409` — attempt/lease binding and strict result manifest pattern; build separate learning contracts/worker, keeping workers unable to mutate styles.
- `hosted/web/pages/project.html:50`, `hosted/web/static/app.js:680`, `app.css` — approved player/review context, stale-request suppression, polling, polite status, wrapping and preview grid. Extend existing design, no ornamental shell redesign.
- `hosted/test_edits.py:658`, `hosted/test_persistence.py:677`, `hosted/test_api.py`, `hosted/test_named_styles.py`, `hosted/browser_edit_smoke.py` — correction isolation, independent-connection races, HTTP and browser fixtures. Extend meaningful behavior coverage.
- `plugins/ai-editor/lib/ai_editor/taste.py:178,379`, `review.py:710,5240`, `styleskill.py:415` — read-only scoped rule/deduplication/empty-proposal semantics. Hosted analysis must not invoke their persistence.

## Tasks & Acceptance

**Execution:**

- `hosted/persistence/migrations/008_learning_proposals.sql`, `hosted/persistence/sqlite.py` — add durable named-style version reads and immutable learning proposals/jobs; transactional approval-bound enqueue, ancestry/evidence snapshot, retries, leases and publication fences. Keep catalog content immutable and current-head updates explicit in existing catalog registration, never learning publication.
- `hosted/learning.py`, `hosted/learning_worker.py` — implement injectable conservative analysis and strict versioned request/result validation, bounded attempts, evidence-linked candidates/exclusions, empty result, base/current conflict and transactional proposal-validity guard for 5.2. Derive concrete caption settings and supported audio/visual rules from applied effects; content-dependent counts stay one-off.
- `hosted/edits.py`, `hosted/style_drafts.py`, `hosted/api/app.py`, `hosted/api/http.py` — connect durable catalog and learning composition; successful approval starts/replays analysis as stated in PRD FR-9; preserve standalone prerequisite-only route. Add owner-scoped status/retry endpoints with exact identity and strict bodies. Refuse unavailable catalog truthfully instead of substituting names or guidance.
- `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` — present learning beneath approved preview with exact revision/style/base/current identity, change summary, candidates/exclusions, pending/failed/empty/stale/conflict recovery. Retry is real; continue without saving dismisses review without style mutation or master dependency. No save control claiming unsupported behavior. Restore status after reload; disable uncertain actions and discard out-of-order replies. Reuse tokens, visible focus, keyboard controls, wrapping and polite announcements.
- `hosted/test_learning.py`, `hosted/test_persistence.py`, `hosted/test_api.py`, `hosted/test_named_styles.py`, `hosted/test_web.py` — cover matrix through actual service/API commands, independent database connections and reopen. Assert unchanged saved style and master usage, scope isolation, evidence validation and generation/lease/deletion/replacement fences.
- `hosted/browser_edit_smoke.py` or adjacent learning browser smoke, `.github/workflows/check.yml`, `tests/demos.sh` — execute approved edit → learning/reload/retry/empty/conflict UI behavior, keyboard and narrow viewport; register new checks in existing CI.
- `hosted/README.md`, `hosted/api/README.md` — document commands/worker, approval-triggered analysis, honest conservative coverage, catalog migration/registration and proposal-only boundary.

**Acceptance Criteria:**

- Given an exact current edit approval, when analysis completes, then the project page shows its selected named style/base version, applied changes and evidence-linked reusable guidance separately from one-off choices, with no saved-style mutation.
- Given no reusable net preference, when learning completes, then the page explains that outcome and supports continuation without saving.
- Given failed/incomplete/stale/mismatched analysis, when future-save validity is checked, then authorization fails, and the creator can retry eligible analysis or continue without saving.
- Given a changed named-style head, when a proposal is prepared or reopened, then its original base and current versions are visible and conflict requires fresh review rather than silent application.
- Given competing retries/replacements/deletion and worker completions, when publication executes across independent database connections, then only live exact-source/current-generation/unexpired-attempt results commit.
- Given reconnect, keyboard use or failed status refresh, when the learning panel updates, then it preserves the preview and exact review context, announces state, rejects stale replies and never claims an unsaved preference was saved.

## Spec Change Log

### 2026-11-26 — Re-derive after review 1

Original attempt preserved in `story-5-1-attempt-review-20261126.patch`. Review found direct implementation deviations requiring coherent repair outside the unchanged intent contract. Re-derive from the recorded baseline using the execution refinements below. KEEP: additive migration 008, exact-approval transactional enqueue/replay, proposal-only local analysis, durable style/history/head, immutable cut/edit provenance, existing prerequisite-only routes, preview availability, no style/usage mutation and responsive plain-text review.

Execution refinements (these supplement the tasks above):

1. `hosted/persistence/sqlite.py` — Snapshot the original request from the completed edit job/turn bound to each published ancestor, including pre-008 rows whose revision request column is NULL; optionally populate that column for new publication. Do not guess text or infer scope from empty provenance. Published revision rows already exclude failed/unpublished jobs. Include the initial published preview's effective baseline and final effective state in immutable evidence; verify nested operation target/action/detail/guidance types, bounds and consistency before analysis. Missing/unbound provenance fails safely rather than inventing reusable guidance.
2. `hosted/learning.py` — Compare baseline and final values per setting, independent of operation order or interleaving. Process all operations for final state even when their scope is excluded; an excluded later reversal must not resurrect an earlier candidate. Retain all relevant contributing revision evidence for cumulative caption changes. Handle obvious English video/edit-only phrasings and Indonesian current-video intent conservatively, with explicit exclusions and no global inference. Validate nested evidence and analyzer results using domain errors, not incidental KeyError/TypeError or retryable provider failures.
3. `hosted/persistence/sqlite.py`, `hosted/learning_worker.py` — Validate the exact usable edit approval in the SAME transaction for both initial dispatch and retry, including active cut/edit replacements and current cut approval. Never return queued/202 for failed catalog-unavailable work; return actual durable state with named recovery. Fence latest generation and attempt/lease across request, failure and publication. Mark invalid-source work stale and release its lease immediately; malformed results fail promptly with a safe code; a false publish return must not strand an active attempt. Expired/superseded attempts cannot clear a newer lease. Recheck lease immediately before commit.
4. `hosted/persistence/sqlite.py` — Future-save guard must use the full supplied account/program/project, exact proposal identity, latest analysis generation, live source approval and matching approved catalog head inside a caller-owned transaction. Status must expose the proposal ID for future review identity; empty proposals cannot authorize a preference write. Return no reviewable candidates for stale/unconfirmed/deleted sources. Keep immutable stored proposals for audit without presenting them as current.
5. `hosted/style_drafts.py`, `hosted/persistence/sqlite.py`, `hosted/api/app.py` — Connect the EXISTING approved StyleDrafts save/list/select flow to the durable named catalog through a composable adapter/port, and exercise that real flow. Do not invent production adapters or reference providers. Registration of an unapproved version cannot advance the approved selectable head. Resolve owned exact immutable historical pins from durable rows without requiring `_entries` or a same-process registration; catalog head changes are learning conflicts, not retroactive pin substitution. Preserve existing ownership/name validation, approved-save checks, replay and concurrency guarantees; do not allow another owner's duplicate IDs to deny a valid owned version. Reopening must retain saved named identity and selection capability through the bridge.
6. `hosted/web/static/app.js`, `project.html` — Clear/hide candidate lists and ready claims on stale source, outer status failure, deletion and pending source replacement. Only confirmed exact-current proposals can appear reviewable. Retry enabled state must be computed from current state/identity and flags after every await, including finally; queued/running work cannot be retried and late replies must not repaint another revision. Continue without saving remains functional and leaves preview/style unchanged. Use concise creator-facing copy rather than internal job/config terminology.
7. `hosted/test_learning.py`, `hosted/test_api.py`, `hosted/test_named_styles.py`, `hosted/test_persistence.py` — Add real caller-path regressions for original request scope (including old NULL revision text), interleaved and excluded reversals, cumulative evidence, nested malformed payloads, full-project validity, no-change validity refusal, missing/current approval and active-replacement retry guards, unavailable-catalog response truth, stale attempts, late generations, malformed result cleanup, expiry, deletion cascades and both orderings across independent database connections. Exercise real named-style save/select → edit approval → learning and reopened/cold-cache catalog reads. Import fixture modules without making unittest discover imported TestCase classes twice.
8. `hosted/browser_edit_smoke.py` (or adjacent registered learning smoke), `.github/workflows/check.yml`, `tests/demos.sh` — Actually run the learning worker in the browser fixture and assert queued/ready/empty/candidate/exclusion/conflict/failure/retry/reload/continue outcomes, status-failure and stale-reply locks, keyboard control and narrow layout. Register `hosted.test_learning` in explicit normal test lists and the executed browser smoke in CI. Add HTTP assertions for session/origin/strict bodies/owner privacy, foreign project/analysis identities, retries/replay, stale approval and no changes to styles/usage.

Known-bad states avoided: empty request provenance treated as reusable, adjacent-only cancellation, cross-project guard acceptance, stale/running jobs abandoned, catalog cache as authority, fixture-only style creation, stale visible candidates and passing tests that never observe new API/browser behavior.

## Review Triage Log

### 2026-11-26 — Review pass 1

- verdicts: 41 findings — high 6, medium 34, low 0, false 1, maybe-false 0
- findings (in report arrival order; repeated defects retain separate rows):
  - `[high]` `[bad_spec]` Story alignment: original requests lost — revision INSERT omits request and learning reads NULL; refinement 1 binds completed-job/turn provenance.
  - `[high]` `[bad_spec]` Verification: project component ignored — proposal_valid queries only account/program; refinement 4 requires caller-transaction full-scope guard.
  - `[medium]` `[bad_spec]` Verification: interleaved reversals — stack compares only the preceding item; refinement 2 compares effective baseline/final per setting.
  - `[medium]` `[bad_spec]` Verification: video-only phrase variants missed — regex lacks only-this-video/for-this-edit-only; refinement 2 broadens conservative scope handling.
  - `[medium]` `[bad_spec]` Verification: malformed results strand running work — publish False is ignored; refinement 3 requires prompt safe terminal/retry recovery.
  - `[medium]` `[bad_spec]` Verification: new tests absent from explicit CI/demo lists — inspected both lists; refinement 8 registers learning tests.
  - `[medium]` `[bad_spec]` Verification: new HTTP/browser behavior unasserted — smoke does not run learning worker and API tests never call routes; refinement 8 requires executed surface assertions.
  - `[high]` `[bad_spec]` Correctness: correction provenance missing — same NULL request publication path confirmed; refinement 1 recovers historical and new requests.
  - `[medium]` `[bad_spec]` Correctness: reversal only adjacent — per-setting baseline comparison in refinement 2.
  - `[medium]` `[bad_spec]` Correctness: rejected result leaves running job — refinement 3 repairs publication/worker failure protocol.
  - `[high]` `[bad_spec]` Correctness: proposal guard omits project — refinement 4 includes project and current generation.
  - `[medium]` `[bad_spec]` Correctness: unapproved registration advances head — unconditional head UPSERT confirmed; refinement 5 restricts approved head changes.
  - `[medium]` `[bad_spec]` Correctness: existing saved-style flow disconnected — StyleDrafts never calls durable catalog; refinement 5 requires save/list/select bridge.
  - `[medium]` `[bad_spec]` Edge: retry permits active replacements — retry checks stage/pointer but no active cut/edit jobs; refinement 3 reuses exact approval guard.
  - `[medium]` `[bad_spec]` Edge: failed catalog retry reported queued — enqueue persists failed while service reports queued; refinement 3 returns actual durable outcome.
  - `[medium]` `[bad_spec]` Edge: invalid claimed source keeps lease — request None returns without state cleanup; refinement 3 marks stale promptly.
  - `[medium]` `[bad_spec]` Edge: false publication return ignored — refinement 3 requires attempt-safe cleanup.
  - `[medium]` `[bad_spec]` Edge: stale proposals still rendered — status returns proposal after stale and UI draws all results; refinements 4/6 suppress current presentation.
  - `[medium]` `[bad_spec]` Edge: outer status failure/deletion preserves ready panel — catch only disables buttons; refinement 6 clears claims and candidates.
  - `[medium]` `[bad_spec]` Edge: only-this-video not recognized — refinement 2 conservatively excludes obvious phrasing.
  - `[false]` `[reject]` Intent audit: absent published-status filter and request truncation — edit_revisions are created only by successful publish, and Edits.revise already limits accepted requests to 200 characters. Missing request provenance is separately upheld above.
  - `[medium]` `[bad_spec]` Intent audit: no baseline consolidation — effective baseline absent and inverses adjacent only; refinement 2 requires baseline/final comparison.
  - `[medium]` `[bad_spec]` Intent audit: weak scope inference — limited English regex and no caller-path tests; refinements 1/2/7 cover preserved scope and bilingual exclusions.
  - `[medium]` `[bad_spec]` Intent audit: cache remains authority — resolve refuses cached None despite durable owned row; refinement 5 resolves durable exact snapshots.
  - `[medium]` `[bad_spec]` Intent audit: project binding absent from guard — refinement 4 requires full scope.
  - `[medium]` `[bad_spec]` Intent audit: stale rejection only authorization — refinement 4/6 also suppress reviewable stale display.
  - `[medium]` `[bad_spec]` Intent audit: surface verification concentrated internally — refinement 7/8 exercises actual HTTP/browser/concurrent consumers.
  - `[high]` `[bad_spec]` Blind: request column remains NULL — refinement 1 binds original request to published revision.
  - `[medium]` `[bad_spec]` Blind: interleaved inverse remains candidate — refinement 2 per-setting comparison.
  - `[medium]` `[bad_spec]` Blind: excluded reversal leaves earlier guidance — exclusion currently skips state processing; refinement 2 folds all final effects.
  - `[medium]` `[bad_spec]` Blind: cumulative evidence overwritten — latest dictionary keeps one revision; refinement 2 preserves contributing provenance.
  - `[medium]` `[bad_spec]` Blind: nested malformed operation not validated — only top-level key set checked; refinement 1/2 validates nested types/bounds with domain errors.
  - `[medium]` `[bad_spec]` Blind: stale claimed job not transitioned — refinement 3 releases stale attempt promptly.
  - `[medium]` `[bad_spec]` Blind: swallowed validation leaves running lease — refinement 3 handles failed publication.
  - `[high]` `[bad_spec]` Blind: proposal guard accepts other project scope — refinement 4 checks exact project.
  - `[medium]` `[bad_spec]` Blind: catalog has fixture-only registration — refinement 5 integrates existing approved save/select service; production deployment remains explicitly blocked.
  - `[medium]` `[bad_spec]` Blind: independent durable registration misses cache — refinement 5 removes cache requirement.
  - `[medium]` `[bad_spec]` Blind: retry finally re-enables queued/running action — final assignment ignores state; refinement 6 derives enabled state after awaits.
  - `[medium]` `[bad_spec]` Blind: HTTP routes have no new behavior tests — refinement 8 adds private/strict/replay/stale route matrix.
  - `[medium]` `[bad_spec]` Blind: browser smoke never checks learning — refinement 8 executes worker and visible flow assertions.
  - `[medium]` `[bad_spec]` Blind: no learning race/expiry/deletion tests — refinement 7 exercises independent connections and publication fencing.

All surviving groups route to bad_spec because the captured intent already requires these behaviors and the implementation directions need explicit source/state/consumer boundaries. No intent gap; no findings deferred. Attempt archived before restoring only this run's implementation files to baseline. Original intent contract preserved verbatim.

### 2026-11-26 — Review pass 2

- verdicts: 24 findings — high 0, medium 17, low 7, false 0, maybe-false 0 (intent layer returned descriptive readings only; no actionable findings)
- findings (report arrival order; duplicates share the routed patch):
  - `[medium]` `[patch]` Blind: API route docs advertise nonexistent `/<revision>/learning` paths and omit `/learning/request` — corrected to the implemented `/learning`, `/learning/request`, `/learning/retry`.
  - `[medium]` `[patch]` Blind: API storage table names a nonexistent `named_style_heads` and omits `named_styles` — corrected.
  - `[medium]` `[patch]` Blind: hosted README instructs unsupported `--once` — corrected to positional `once`.
  - `[medium]` `[patch]` Blind/edge: approve branch can raise `LearningError` after commit and return 500 — response now tolerates that error; approval stays successful.
  - `[low]` `[patch]` Blind: approve `learning` payload is project-scoped and unused by the client — response now carries the revision it describes and tolerates absence.
  - `[medium]` `[patch]` Blind: learning enqueue insert can raise `sqlite3.Error` inside the approval transaction — enqueue is now savepoint-protected so approval cannot roll back.
  - `[low]` `[patch]` Blind: learning store attached post-construction — becomes an explicit optional constructor argument.
  - `[medium]` `[patch]` Blind/intent: stored-proposal revalidation recomputes `LocalAnalyzer`, so analyzer evolution retroactively invalidates history and the injectable hook can only fail — stored proposals now get binding/shape validation; publication keeps the strict recompute check.
  - `[medium]` `[patch]` Blind/edge: `fail(retry=True)` requeue does not refresh `queued_until` — retries now receive a fresh queue deadline.
  - `[medium]` `[patch]` Blind: missing state index on `learning_jobs` — additive index added in migration 008.
  - `[medium]` `[defer]` Blind: no retention/pruning or audit timestamps for stored evidence/proposals — launch prerequisite documented; not required by this intent.
  - `[medium]` `[patch]` Blind: no populated migration-007 → 008 upgrade test — added coverage that preserves preview/approval and enqueues after upgrade.
  - `[medium]` `[patch]` Blind/edge/verification: failed or dismissed panel retains proposal identity and identity facts — clearing now resets identity and dataset; deletion/404 hides the panel.
  - `[medium]` `[patch]` Blind: candidate summaries omit the before→after transition — copy now names both values.
  - `[low]` `[patch]` Blind: panel prints raw revision ids and underscored actions — replaced with plain creator-facing language.
  - `[low]` `[patch]` Blind: proposal guard reads private `Database` internals and `proposal_valid` loses the conflict distinction — public transaction introspection added.
  - `[low]` `[patch]` Blind: malformed revision yields different codes and idle status lacks revision identity — idle/error shape now includes revision identity and consistent invalid identity handling.
  - `[medium]` `[patch]` Edge: `clearResult()` leaves stale identity facts visible — grouped with the panel-clearing patch.
  - `[medium]` `[patch]` Edge: an approved re-registration of an older/other version rolls the selectable head backward — only a newly inserted approved version advances the head.
  - `[medium]` `[patch]` Edge: requeue after lease expiry is immediately expired — grouped with the queue-deadline patch.
  - `[medium]` `[patch]` Edge: learning status can fail the whole approve response — grouped with the approve-response patch.
  - `[medium]` `[patch]` Verification: cross-environment catalog save/select denial untested — added durable denial coverage.
  - `[medium]` `[patch]` Verification: durable duplicate-name denial untested — added through the catalog-backed save flow.
  - `[medium]` `[patch]` Verification: deleted project leaves the stale learning panel and pre-008 approvals report a false mismatch — panel hides on deletion; idle approvals explain how to start analysis.
- intent layer: readings R1–R7 all implemented; divergences are elevation/weight observations (persistence-weight tests, regex surface, conflict resolution wording) already addressed or intentionally bounded. No new work ordered.

## Design Notes

PRD FR-9 says analysis follows edit approval; approval gates computation, while separate consent gates saving. Automatic enqueue therefore follows the documented progression and does not settle learning/master branch order. Local deterministic inference avoids expanding external-provider processing consent. The durable catalog is a necessary dependency for the story's existing named-style/conflict AC, not permission to implement learning writes. Original edit provenance stays pinned even if the catalog head advances.

## Verification

- `python3 -m unittest -v hosted.test_learning hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web hosted.test_named_styles` — focused learning and existing workflow checks pass.
- `python3 -m unittest discover -s hosted -t . -q` — hosted regression suite passes.
- Existing Chromium/FFmpeg browser smoke extended for learning — actual DOM/action/reload/recovery and narrow-layout checks pass; report limitations.
- `python3 tests/check_plugins.py` — repository checks pass.
- `node --check hosted/web/static/app.js` and `git diff --check` — syntax/whitespace clean.

### Re-derived implementation verification — 2026-11-26

Parent-executed checks: focused suite 150 tests passed; full hosted discovery 282 tests passed. Chromium edit/learning smoke passed queued, empty, candidate/exclusion, failure/retry, conflict/reload, continue, delayed reply, unconfirmed-status/deletion, keyboard, recut and narrow-layout assertions. Plugin checks and JavaScript syntax passed. The archived attempt is a standard unified diff whose blank context lines contain the required space prefix; whitespace checking of executable/source changes excludes that archival data file.

| Matrix row | Executed passing evidence |
|---|---|
| Approved corrections | `LearningTests.test_approval_enqueues_once_reopen_and_no_style_or_usage_mutation`; real named save/list/select bridge; `LearningApiTests.test_learning_http_owner_origin_strict_bodies_replay_and_no_mutation`; browser candidate/exclusion assertions |
| No reusable change | `test_no_change_empty_cannot_authorize_preference_write`, `test_interleaved_and_excluded_reversals_never_resurrect_preferences`, `test_reversal_and_content_specific_counts_are_excluded`, `test_bilingual_scope_phrases_and_content_replacements`; browser empty/continue assertions |
| Duplicate/reopen | `test_approval_enqueues_once_reopen_and_no_style_or_usage_mutation`, `test_competing_exact_approvals_create_one_analysis_across_connections`, `test_real_approved_named_save_list_select_bridge_survives_reopen`; HTTP replay and browser reload |
| Failed/incomplete | `test_worker_bounds_failures_and_malformed_return_cleanup`, `test_failed_catalog_response_is_honest_and_retry_has_new_identity`; HTTP failure state and browser retry/recovery |
| Stale source | `test_retry_requires_exact_live_approval_and_no_active_replacement`, `test_retry_checks_current_edit_approval_and_active_cut_replacement`, `test_claimed_source_invalidated_releases_lease_and_preserves_preview`, `test_delete_first_rejects_independent_late_publication`; browser stale reply/deletion |
| Worker fencing | `test_expired_old_attempt_cannot_publish_or_clear_new_lease`, `test_queue_expiry_and_latest_generation_fence`, `test_altered_manifest_evidence_or_settings_cannot_publish`, `test_nested_malformed_evidence_and_result_are_domain_errors_and_release_lease`, `test_lease_expiring_during_publication_rolls_back_and_releases_attempt`; independent-connection publication/deletion tests |
| Style conflict | `test_conflict_retains_base_and_approved_head_and_historical_pin`; browser exact base/current conflict display |
| Retry/recompute | `test_failed_catalog_response_is_honest_and_retry_has_new_identity`, `test_queue_expiry_and_latest_generation_fence`, `test_independent_connections_serialize_retries_and_publish_delete_both_orders`; HTTP new analysis ID and browser new proposal identity |

Browser fixtures inject ASR/interpreter decisions and use FFmpeg; these checks do not establish production inference or Remotion quality.

## Auto Run Result

Status: done

Implemented change: exact approved-edit revisions now enqueue one durable, account/project-scoped local learning analysis whose immutable evidence is rebuilt from successful published ancestors and their original correction requests. The durable catalog supplies the real owned style name, base version, approved head and exact historical pin resolution; approved StyleDrafts save/list/select operations now bridge to it. Learning exposes approval-gated status/request/retry commands, bounded attempts with leases and generations, structural plus evidence validation, conflict detection without rebasing, and a future-save guard that requires the caller's transaction and an unambiguous conflict-free proposal. The project page shows revision/style identity, applied changes, reusable candidates, one-off exclusions, pending/failed/empty/stale/conflict states, a working retry or start action, honest uncertainty/deletion handling and continuation without saving. No preference is saved and no style, master allowance or prerequisite contract changes.

Files changed: `hosted/persistence/migrations/008_learning_proposals.sql` adds durable named styles, versions, jobs, proposals and the queue index; `hosted/persistence/sqlite.py` adds the catalog, savepoint-isolated approval enqueue, ancestry evidence, leases/generations/publication fences, proposal guard and public transaction introspection; `hosted/learning.py` and `hosted/learning_worker.py` add the local analyzer, nested contracts, stored-result validation and the bounded worker; `hosted/edits.py`, `hosted/style_drafts.py`, `hosted/api/app.py`, `hosted/api/http.py` wire the catalog/learning services, routes and the approval response; `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css` add the review panel; tests in `hosted/test_learning.py`, `hosted/test_api.py`, `hosted/test_named_styles.py`, `hosted/test_persistence.py`, `hosted/test_web.py`, `hosted/test_edits.py` and `hosted/browser_edit_smoke.py` plus CI/demo registration and both READMEs cover and document the contract.

Review findings breakdown: review pass 1 = 41 findings (6 high, 34 medium, 1 false) → all surviving groups `bad_spec`, code re-derived; review pass 2 = 24 findings (17 medium, 7 low) → 23 patched, 1 deferred (retention/audit policy), 0 rejected. Patched items: API route/storage docs, `once`/`serve` wording check, approval-response error tolerance and revision identity, savepoint-isolated learning enqueue, retry queue-deadline refresh, approved-head rollback, stored-vs-fresh validation split, before→after candidate copy, public transaction helper, explicit learning constructor argument, queue index, panel identity/dataset clearing and hide-on-deletion, plain creator copy, idle/legacy start-learning path, consistent invalid-identity handling, cross-environment and duplicate-name durable catalog tests, and populated 007→008 upgrade coverage.

Follow-up review recommendation: true. Unverified risks: the browser smoke still uses a fixture analyzer and FFmpeg rather than production inference; conflict resolution is demonstrated only as "new review required" at the current head; retention/pruning of stored evidence remains a documented launch prerequisite.

Verification performed: focused suite 154 tests passed; full hosted discovery 286 tests passed; Chromium edit/learning smoke passed (queued, empty, candidate/exclusion, failure/retry, conflict, reload, continue, stale-reply/status-failure/deletion locks, keyboard, recut, mobile); plugin checks, JavaScript syntax and source whitespace checks passed. The repository has no production adapters, so production remains blocked by configuration and no production readiness is claimed.
