---
title: 'Revise Visuals and Audio Through Conversation (AI Interpretation)'
type: 'feature'
created: '2026-11-25'
status: 'done'
baseline_revision: 'bb40670bf65df566f254a281bee5c3d71815a894'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: [oversized]
deferred:
  - summary: >-
      Composer behavior is verified only by source-text assertions, not by executing the page.
    evidence: |-
      hosted/test_web.py reads project.html, app.js and app.css as text. No Node/DOM harness drives
      submitRevision, the generation guard or the lock state; adding one needs new test machinery
      beyond this proof of concept.
    location: >-
      hosted/web/static/app.js
    severity: medium
  - summary: >-
      Adding music cannot succeed in this environment because the engine bed needs numpy.
    evidence: |-
      apply_operation calls sfx.music and collapses the import failure into processing_failed; no
      test can publish a music_on revision here. The named failure leaves the previous preview intact.
    location: >-
      hosted/edit_worker.py
    severity: low
  - summary: >-
      The bounded action vocabulary has no inverse actions for hide/zoom-off/shorter-captions.
    evidence: |-
      ACTIONS has captions_hide, zoom_off and caption_words_down but no captions_show, zoom_on or
      caption_words_up. Expanding the vocabulary changes the public action surface and needs a
      product decision beyond this story.
    location: >-
      hosted/edits.py
    severity: medium
  - summary: >-
      Interpretation calls have no per-account rate limit or quota.
    evidence: |-
      Every accepted revise request calls the interpreter, including clarify/decline/no-change paths
      that create no job. There is no existing quota surface to reuse; a quota decision is required.
    location: >-
      hosted/edits.py
    severity: medium
  - summary: >-
      Caption size growth is clamped to 1-100, wider than the engine's usual caption range.
    evidence: |-
      guidance_with_operation scales size_pct by 1.5 up to 100. Repeated requests can reach values
      the renderer would not normally use; a usable-range decision is needed.
    location: >-
      hosted/edits.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** A creator with a styled preview under review cannot describe a change in everyday English or Indonesian. Story 4.1 bound free text as identity only; the earlier 4.2 attempt used a closed phrase grammar and was blocked because the story requires genuine AI interpretation of natural language into structured edit actions.

**Approach:** Add a hosted, consent-gated AI interpreter that turns one casual request into a typed, single-target edit action. The trusted application validates the model's decision, records the conversation turn, queues an immutable parent-linked revision, and reuses the pinned worker to publish a new reviewable preview while the current one stays available.

## Boundaries & Constraints

**Always:** A supported request must be interpreted by an AI provider into a closed action over `captions`, `visuals`, `music` or `sound`; the model may propose a clarification or a decline, and the application must honor it. Sending request text to a model requires explicit per-request consent; without consent, no provider call happens and a named refusal is returned. Model output is untrusted: exact key/type checks, closed enums, value bounds, asset-ownership checks and single-target enforcement happen in the trusted application before a job is queued. Model, prompt hash and decision digest are bound to the job and the published revision. Revision is allowed only on the current reviewable edit revision of an account-owned project, checked in one transaction. Each new revision carries the cumulative effective state of all earlier accepted actions, so a later revision never resets a trait changed earlier. The previous preview stays visible and labeled until a validated new manifest commits. Applying a revision is project-local: saved style, master allowance, cut approval, learning and approval are untouched (`review.approval` stays `None` for Story 4.3). Engine scripts stay read-only; the worker keeps isolated scratch/home and never reads local profile, taste, presets or a review server.

**Never:** Never call a model without explicit consent, and never promise a provider in the browser or leak a key. Never forward raw request text into a worker path, prompt or engine input, and never let model output decide authorization or identity. Never implicitly copy unrelated traits or turn a `style_reference` asset into output media. Never assume the local Claude-driven round is a hosted chat service. Never consume the master allowance or write a saved style, and never edit migrations 001-005.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Supported EN request | Current preview, consent given, "make the captions bigger" | AI proposes `caption_size_up`; validated job queues; new parent-linked preview with only caption size changed | None |
| Supported ID request | "matikan efek suara" | AI proposes `sfx_off`; new preview with sound off, other traits unchanged | None |
| Ambiguous request | "make it better" | AI proposes clarification; turn records the question; no job | `needs_clarification` 422 with targeted guidance |
| Unsupported request | "change the speaker's voice" | AI proposes decline; no job, no state change | `unsupported_revision` 422 with specific reason |
| Consent withheld | Supported request, no consent flag | Provider is never called; no job | `revision_egress_not_consented` 422 |
| Provider unavailable | Consent given, no configured interpreter | No job, preview unchanged | `interpretation_unavailable` 503 |
| Invalid model decision | Decision with two targets or out-of-range value | No job, preview unchanged | `provider_decision_invalid` 422 |
| No actual change | AI proposes current trait value | No job, preview unchanged | `no_change` 422 |
| Stale or foreign revision | Wrong revision id or other account | No job, preview unchanged | `stale_revision` 409 / `not_found` 404 |
| Chained revision | `sfx_off` then `caption_size_up` | Second preview keeps sound off; parent chain A → B | None |
| Failed or stale worker output | Expired lease, superseded cut, tampered manifest, deleted project | Prior preview remains visible and playable | Bounded retry, then named failure; creator can rephrase |
| Future preference hint | "make all my videos look like this" | Project-local revision only | Learning deferred to Epic 5 |

</intent-contract>

## Code Map

- `hosted/cut_worker.py:104-119, 121-170, 173-202, 338-348` -- opt-in provider pattern (`from_env` gates, minimal-env HTTP child, strict decision validation, provenance) to adapt for revision interpretation. Never select a provider from the browser or env without gates.
- `hosted/edit_interpretation.py` (new) -- prompt, interpreter port, `OpenAIInterpreter.from_env()`, strict `interpreted_action()` validator and `PROMPT_SHA256`. Pure validation; no store or engine access.
- `hosted/edits.py:23-41, 88-111, 122-226, 236-281, 305-417` -- trusted boundary: binding, digests, `StyleCatalog.resolve`, `snapshot_style`, `validate_manifest`, `Edits.request/status/publish`; add revision binding fields, `Edits.revise`, `can_revise` and conversation in `status`, keeping `approval: None`.
- `hosted/edits.py:44-76` -- `MESSAGES`/guidance; add `needs_clarification`, `unsupported_revision`, `revision_egress_not_consented`, `interpretation_unavailable`, `provider_decision_invalid`, `no_change`.
- `hosted/persistence/migrations/006_edit_revisions.sql` (new) -- additive columns on `edit_jobs`/`edit_revisions` (parent, target, request, request_digest, operation, decision_digest, model, prompt_sha256, detail, applied_operations) and an append-only `edit_revision_turns` table with cascade on project delete. Never edit 001-005 (`001_initial.sql:3`).
- `hosted/persistence/sqlite.py:51, 902-1065` -- `SCHEMA_VERSION`, `SqliteEdits.request/status/_expire/claim/_current/publish`; add transactional `revise`, turn persistence, replay equality including decision digest, parent-currency fencing, cumulative-state carry-forward and revision-aware stage restoration.
- `hosted/edit_worker.py:53-74, 83-193, 196-242` -- `style_from_snapshot`, `Engine.run`, `Worker.run_once`; reapply cumulative operations plus the new one to the rebuilt plan before `check.check_plan`, then publish provenance from job data only. Read-only engine scripts; no local profile/taste/presets.
- `plugins/ai-editor/skills/style-edit/scripts/plan.py:2512-2689, 369-378, 3926-3936`, `preview.py:100-188`, `edit.py:107-171` -- caption/card/zoom/music/SFX seams and the synthesised music bed; reuse only, never modify.
- `hosted/api/app.py:88-97, 264-315` -- `Application.edit` action switch and named error mapping; add `revise`, expose conversation in status, keep `project_view` identity.
- `hosted/api/http.py:46-57, 330-398` -- add `^/api/work/([0-9a-f]{32})/edit/revise$` with exact `{revision, text, consent}` body, 202 queued / 200 replayed, same-origin/JSON guards.
- `hosted/web/pages/project.html:50-79` -- add `#edit-conversation` with ordered `#edit-turns`, `#edit-revision` composer (`#edit-note`, `#edit-note-help`, `#edit-consent`, `#edit-send`), `#edit-clarification` live region and `#edit-interpreter` disclosure.
- `hosted/web/static/app.js:653-819`, `app.css:2-22, 143-152, 199-208, 258-282` -- extend `startEditReview` with turn rendering, consent-aware submit, generation guard, change-only announcements and unsent-input preservation; no `innerHTML`.
- `hosted/test_edits.py:32-174`, `hosted/test_cuts.py:56-62`, `hosted/test_api.py:696-791`, `hosted/test_persistence.py:47-116`, `hosted/test_web.py:73-165` -- fixtures for approved cut/style/preview, injected `FixtureInterpreter` (never env/HTTP), full HTTP journey, reopen durability and source assertions. Extend in place so `tests/demos.sh:31` and `.github/workflows/check.yml:25,73` keep covering them.
- `hosted/README.md:115-144`, `hosted/api/README.md:80-112` -- document the consent gate, interpreter port, bounded language, named refusals and the no-style/no-approval/no-master boundary.

## Tasks & Acceptance

**Execution:**

- `hosted/edit_interpretation.py` -- add the AI interpreter port, opt-in `from_env()`, strict decision validator and prompt hash. Rationale: genuine natural-language interpretation must be fail-closed and testable without network.
- `hosted/edits.py` -- extend revision binding/manifest validation with decision identity, add `Edits.revise`, `can_revise`, conversation and named refusals. Rationale: the trusted boundary alone decides authorization and what may be published.
- `hosted/persistence/migrations/006_edit_revisions.sql` -- additively add revision/conversation columns and the turns table. Rationale: immutable lineage and turn history need durable state.
- `hosted/persistence/sqlite.py` -- bump `SCHEMA_VERSION`, add transactional `revise`, persist turns, fence replay by decision digest, carry cumulative operations to child jobs and restore `edit_review` after revision failure. Rationale: serialize races and keep chained revisions correct.
- `hosted/edit_worker.py` -- reapply cumulative and new operations to the fresh plan before `check.check_plan`, publish validated detail and AI provenance from job data. Rationale: reuse the engine without letting model output or local state drift the result.
- `hosted/api/app.py` and `hosted/api/http.py` -- add the `revise` action and exact-body route with consent, plus named error mapping. Rationale: strict payloads prevent unintended interpretation or egress.
- `hosted/web/pages/project.html` -- add the conversation panel, composer with consent control, clarification region and interpreter disclosure. Rationale: feedback stays adjacent to the visible revision.
- `hosted/web/static/app.js` and `app.css` -- render turns, lock only in-flight submits, preserve unsent text on refusal, announce once, extend existing tokens. Rationale: keep review state trustworthy across asynchronous AI work.
- `hosted/test_edits.py` -- cover every matrix row with an injected fixture interpreter and at least one real-worker chained revision. Rationale: AI decisions and fences must be executed, not declared.
- `hosted/test_api.py` -- cover consent, named statuses, exact body keys, replay and media grants. Rationale: pin the outermost surface.
- `hosted/test_persistence.py` -- assert schema version, turn durability, parent columns and revision-versus-cut/deletion orderings. Rationale: protect durable state and races.
- `hosted/test_web.py` -- assert composer labels, live region, consent control and interpreter disclosure. Rationale: protect the review surface in normal CI.
- `hosted/README.md` and `hosted/api/README.md` -- document the consent gate, provider port, named refusals and boundaries. Rationale: operators need the contract and recovery path.

**Acceptance Criteria:**

- Given a current preview, consent and a supported English or Indonesian request, when the AI proposes a valid action, then a new reviewable preview is published with parent link, exact cut revision and style version, and the named trait changed only.
- Given the AI returns a clarification or decline, when the request is submitted, then the turn is recorded, a targeted question or specific reason is returned, no job is queued and the current preview remains available.
- Given consent is absent or no interpreter is configured, when a request is submitted, then no model is called, no job is queued and a named refusal explains what is needed.
- Given the model returns malformed, multi-target or out-of-range output, when it is validated, then it is refused by name, the previous preview stays visible and no worker result can be published from it.
- Given two revisions in sequence, when the second is published, then all traits changed by the first remain changed and the parent chain names both prior revisions.
- Given a revision job fails or returns stale, tampered or cross-account output, when it is reported, then the previous preview stays visible and playable, `can_revise` returns, and the creator can rephrase.
- Given keyboard, zoom or sound-off use, when the creator revises, then composer and live regions have accessible names, status is text, model disclosure is honest and announcements occur once.

## Review Triage Log

### 2026-11-25 — Review pass

- verdicts: 28 findings — high 0, medium 24, low 4, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` Intent auditor: the AI producer is exercised only through an exact-key fixture, so genuine interpretation is proven by prompt text and structure, not behavior — add an executed test of the opt-in gate and decision envelope with a mocked transport.
  - `[medium]` `[patch]` Edge-case hunter: caption actions after `captions_hide` merge into hidden guidance and raise `style_unavailable` — refuse by name before queueing and keep hidden guidance closed.
  - `[medium]` `[patch]` Edge-case hunter: playback refresh is guarded only by `submitting`, so a refresh during revision submit can restore an accepted note as unsent (`app.js:912`) — include `revisionSubmitting` in the guard.
  - `[medium]` `[patch]` Edge-case hunter: `cards_more` with zero cards is queued then fails — refuse before queueing.
  - `[medium]` `[patch]` Edge-case hunter: raw request text is copied into the worker-visible manifest, contradicting the boundary — keep text in turns only and bind by digest.
  - `[medium]` `[patch]` Verification gap: eight of ten actions have no executed coverage — add table-driven tests for the remaining actions.
  - `[medium]` `[patch]` Verification gap: revision failure/expiry stage restoration is untested — assert stage, `can_revise` and prior preview after a failed revision.
  - `[medium]` `[patch]` Verification gap: the operator egress gate has no test — mirror the cut provider gate test with `patch.dict(os.environ, ..., clear=True)`.
  - `[medium]` `[defer]` Verification gap: composer runtime behavior is source-asserted only; executing it needs a new Node/DOM harness beyond this proof of concept — residual risk recorded.
  - `[medium]` `[patch]` Verification gap "Other findings": `cards_more` on an empty plan — same root cause as the edge-case row.
  - `[medium]` `[patch]` Verification gap "Other findings": hidden-caption recovery — same root cause as the edge-case row.
  - `[low]` `[defer]` Verification gap "Other findings": `music_on` needs numpy, absent here; the named failure keeps the prior preview, so this is an environment limitation, not a broken invariant.
  - `[medium]` `[patch]` Blind hunter: raw request text reaches the worker — grouped with the edge-case row.
  - `[medium]` `[patch]` Blind hunter: `cards_more` appends a duplicate card — refuse when no distinct card can be produced.
  - `[medium]` `[patch]` Blind hunter: impossible `cards_more` is queued — grouped with the edge-case row.
  - `[medium]` `[defer]` Blind hunter: no inverse actions (`captions_show`, `zoom_on`, `caption_words_up`) — expanding the bounded vocabulary needs a product decision beyond this story.
  - `[medium]` `[defer]` Blind hunter: no rate limit on interpretation calls — a quota decision is needed; no existing quota surface to reuse.
  - `[medium]` `[patch]` Blind hunter: `OpenAIInterpreter.from_env` and transport are untested — grouped with the verification-gap gate row.
  - `[medium]` `[patch]` Blind hunter: operator docs omit the opt-in environment variables — document them.
  - `[medium]` `[patch]` Blind hunter: the provider-reported model is not checked against the configured model — verify or refuse by name.
  - `[medium]` `[patch]` Blind hunter: most actions lack executed coverage — grouped with the verification-gap row.
  - `[medium]` `[patch]` Blind hunter: failed/tampered revision recovery lacks an end-to-end test — grouped with the verification-gap row.
  - `[medium]` `[patch]` Blind hunter: conversation turns from earlier previews are shown on a new preview — scope turns to the visible revision lineage.
  - `[medium]` `[patch]` Blind hunter: untrusted model text is rendered as authoritative — add `aria-describedby` to the clarification region and keep text-only rendering.
  - `[medium]` `[patch]` Blind hunter: the composer is enabled when no interpreter is configured — gate on `data.interpreter.available`.
  - `[low]` `[defer]` Blind hunter: caption size is clamped to 1–100, wider than normal caption sizes — a usable-range decision is needed.
  - `[low]` `[patch]` Blind hunter: unused `conversation` binding in `app.js` — delete it.
  - `[low]` `[patch]` Blind hunter: unreachable `no_change` branch in `Edits.status` — remove it.

## Design Notes

The interpreter is a server-side, explicitly opt-in port modeled on the cut workflow's editorial provider: `from_env()` gates provider, model, key and a new revision-egress consent; a fixture provider is injected only in tests. The model sees the request text and minimal preview facts, never credentials, and returns a closed decision (`action` or `clarify`/`decline`). The application validates it with exact keys, enums and bounds, computes a canonical decision digest, and binds model, prompt hash and digest into job identity and the published manifest.

Cumulative state is the fix for the earlier attempt's broken chain: each job carries the ordered list of accepted operations and the parent's effective detail; the worker replays them on the freshly built plan in a fixed order before applying the new one, then validates the rendered plan against that detail. Impossible actions are declined before queueing when the current preview has no applicable asset. No engine file is modified, and no local profile, taste, credential or review-server state is read.

## Verification

**Commands:**

- `python3 -m unittest -v hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web` -- expected: all tests pass, including real-worker revision chains and every matrix row.
- `python3 tests/check_plugins.py` -- expected: repository checks pass.
- `git diff --check` -- expected: no whitespace errors.

**Manual checks (if no CLI):**

- With a consented interpreter, submit "make the captions bigger" and "matikan efek suara" in the edit panel and confirm each produces a distinct parent-linked preview with only the named change.
- With no consent configured, confirm the named refusal appears, no provider call is attempted and the preview is unchanged.

## Auto Run Result

Status: done

Implemented change: a consent-gated, server-side AI interpreter turns casual English or Indonesian change requests into a closed, single-target edit action. The trusted application validates the model's decision, records conversation turns, queues an immutable parent-linked revision with decision provenance, and the pinned worker replays cumulative operations so later revisions preserve earlier changes. Named refusals cover clarification, decline, missing consent, unavailable interpreter, invalid decision and no change; the previous preview stays visible until a validated manifest commits.

Files changed: `hosted/edit_interpretation.py` (interpreter port, opt-in env gate, strict validator) and `hosted/persistence/migrations/006_edit_revisions.sql` (additive revision/conversation state) are new; `hosted/edits.py`, `hosted/persistence/sqlite.py`, `hosted/edit_worker.py`, `hosted/api/app.py`, `hosted/api/http.py`, `hosted/web/pages/project.html`, `hosted/web/static/app.js`, `hosted/web/static/app.css`, `hosted/README.md` and `hosted/api/README.md` carry the boundary, dispatch, surface and docs; `hosted/test_edits.py`, `hosted/test_api.py`, `hosted/test_persistence.py` and `hosted/test_web.py` carry the matrix, worker-chain and surface coverage.

Review findings breakdown: 28 findings (high 0, medium 24, low 4, false 0, maybe-false 0). Patched: 23 rows processed as 12 grouped fixes, all at medium or low verdict — impossible-action guards, hidden-caption recovery, removal of raw text from worker-visible manifests, JS lock and refresh guards, interpreter-availability gating, model verification, opt-in gate and envelope tests, action coverage, failure-stage recovery, env documentation, turn scoping and dead-code removal. Rejected: none. Deferred: five items (source-only composer verification, numpy-dependent music bed, missing inverse actions, no interpretation quota, caption size range) recorded in frontmatter with evidence.

Follow-up review recommended: true. Patched medium entries exceeded the threshold. The specific unverified risk is that the live provider and the browser runtime are never executed: tests inject a fixture interpreter, so real inference, key handling and composer runtime behavior are covered only by structure and source assertions.

Verification performed: `python3 -m unittest -q hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web` — 89 tests OK after patches; `python3 tests/check_plugins.py` — plugins ok; `git diff --check` — clean. The earlier pre-patch run was 83 tests OK plus a full `hosted` discovery run of 229 tests OK.

Residual risks: no live OpenAI call was made, so transport and real bilingual interpretation remain unverified; `music_on` needs numpy and fails by name here; inverse actions and interpretation quotas await product decisions; browser behavior is source-asserted only.
