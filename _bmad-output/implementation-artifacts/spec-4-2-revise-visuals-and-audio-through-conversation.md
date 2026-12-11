---
title: 'Revise Visuals and Audio Through Conversation'
type: 'feature'
created: '2026-11-25'
status: 'blocked'
baseline_revision: 'bb40670bf65df566f254a281bee5c3d71815a894'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** A creator with a styled preview under review cannot ask for a change in everyday English or Indonesian. Story 4.1 deliberately bound free-text instructions to identity only and deferred interpretation, so the epic's promise of refining captions, visuals, music and sound through conversation has no hosted path yet.

**Approach:** Add one bounded revision action on the current edit review: resolve a casual request into a typed, single-target operation, queue it against the exact visible revision, and reuse the pinned worker to publish a new immutable, parent-linked preview while the current one stays available until the new manifest verifies.

## Boundaries & Constraints

**Always:** A supported request must be specific, name exactly one target (`captions`, `visuals`, `music`, `sound`), and need no command syntax. English and Indonesian phrasing follow the existing `correction_for` precedent in `hosted/cuts.py:172-232`. Revision is allowed only on the current reviewable edit revision of an account-owned project, checked inside one transaction with no reusable token. Each published revision is immutable, parent-linked and bound to the same cut revision, style pin/guidance digests and engine identity; the previous preview stays labeled and visible until validated publication. Ambiguous, multi-target, unsupported, no-change, stale or unauthorized requests return a named, specific clarification or decline and change nothing. Applying a revision is project-local: the saved named style, master allowance, cut approval and learning state are unchanged, and `review.approval` remains `None` for Story 4.3. Engine scripts are read-only; the worker keeps isolated scratch/home and never reads a local profile, taste, presets or review server. No new LLM or transcript egress is introduced.

**Never:** Never forward raw request text into a worker path, prompt or engine input. Never implicitly copy or replace unrelated traits (music, transitions, graphics, zooms) when only one aspect is named, and never treat a `style_reference` asset as output footage or audio. Never assume the local Claude-driven review round is a hosted chat service. Never consume the master allowance or write a saved style, and never edit migrations 001-005.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Supported EN change | `edit_review`, current preview, "make the captions bigger" | New job, then new reviewable preview with only caption size changed; parent is the prior revision | None |
| Supported ID change | `edit_review`, current preview, "matikan efek suara" | New preview with sound effects off; captions/cards/zooms/music unchanged | None |
| Single aspect only | "only captions, please" while style has cards/music traits | Unrelated behavior counters and style pin unchanged | None |
| Ambiguous or no target | "make it better" | No job, current preview unchanged | `ambiguous_revision` 422 with one-target guidance |
| Two targets | "captions and music" | No job, no partial change | `ambiguous_revision` 422 naming the single-target rule |
| Unsupported request | "change the speaker's voice" | No job, no style or media change | `unsupported_revision` 422 with specific reason |
| No actual change | "hide captions" when already hidden | No job, preview unchanged | `no_change` 422 |
| Stale / foreign revision | Supplied revision is not current, or project belongs to another account | No job, current preview unchanged | `stale_revision` 409 / `not_found` 404 |
| Processing revision | Active revision job, previous preview visible | `can_revise` false, previous preview labeled, unsent input preserved | Replay notice on duplicate submission |
| Failed / stale worker output | Expired lease, superseded cut, tampered manifest, deleted project | Prior preview remains the visible result; new result not accepted | Bounded retry, then named failure; creator can retry or rephrase |
| Future preference hint | "make all my videos look like this" | Project revision applied; saved style and allowances untouched | Learning deferred to Epic 5 |

</intent-contract>

## Code Map

- `hosted/cuts.py:172-232, 34-57` -- the bilingual, deterministic `correction_for` grammar, named refusals and HTTP mapping to mirror for edit requests; ambiguity guidance at `:48-50`. Do not import cut logic into edits.
- `hosted/edit_requests.py` (new) -- closed resolver returning a typed operation dict or a named `EditError`; mirror `correction_for` scope/length validation and `_text` bounds (`cuts.py:98-100`), with no paths, media or engine calls.
- `hosted/edits.py:23-41, 88-111, 122-226, 236-281, 305-417` -- contract/binding/digest, `StyleCatalog.resolve`, `snapshot_style`, `validate_manifest`, `_scope` and `request/status/publish/playback`; add `revise` beside `request` (`:309`) and extend validation to accept new parent/target fields **without invalidating stored 4.1 manifests**.
- `hosted/edits.py:317-343` -- `Edits.status` review map; add `can_revise` and request guidance, keep `approval: None` at `:341` and preserve behavior keys `captions/cards/zooms/sfx/music/aspect` (`:333-338`) for target-isolation assertions.
- `hosted/edits.py:44-66` -- `MESSAGES` and style recovery copy; add named refusal strings in plain English/Indonesian-friendly guidance.
- `hosted/persistence/migrations/005_styled_previews.sql:1-35` -- existing `edit_jobs` / `edit_revisions` shape; add `006_edit_revisions.sql` additively (parent revision, target, request text/digest columns and a parent index). Never edit 001-005 (`001_initial.sql:3`).
- `hosted/persistence/sqlite.py:51, 902-970, 978-1065` -- `SCHEMA_VERSION`, `SqliteEdits.request/status`, `_expire/claim/work_input/fail/publish`; extend replay equality with parent/target/request digests at `:919-923`, add `can_revise` beside `can_start` at `:960-968`, and insert parent columns while moving `projects.edit_revision` at `:1044-1065`. Reuse `Database.transaction` (`:101-127`) and `require_styling_approval` (`:766-776`).
- `hosted/projects.py:21-24, 69-117, 157-172` -- stage constants, `StylePin`, `Project`, `_contents_digest`; revision advances `edit_revision` only, never the style pin or saved style.
- `hosted/api/app.py:275-315, 88-97` -- `Application.cut`'s `corrections` action and named error mapping are the precedent for `Application.edit`'s `revise` action; `project_view` already carries `edit_revision`.
- `hosted/api/http.py:46-57, 330-398` -- route regexes, exact `EDIT_BODY_FIELDS` key checks and POST dispatch; add `^/api/work/([0-9a-f]{32})/edit/revise$` with exact body `{revision, text}` and 202 queued / 200 replayed.
- `hosted/edit_worker.py:53-74, 83-193, 196-242` -- `style_from_snapshot`, `Engine.run`, `Worker.run_once`; consume the validated operation, apply only the named target to the freshly built plan in scratch, then run `check.check_plan` before render. Read-only engine scripts; no local profile/taste/presets (`edit_worker.py:86-91, 132-137`).
- `plugins/ai-editor/skills/style-edit/scripts/plan.py:2512-2689, 369-378, 3926-3936` -- caption/pacing inputs and the synthesised music-bed seam; `preview.py:100-188` `apply_overrides` and `edit.py:107-171` `public_rels/prepare_public` are library seams for closed plan-level changes. Reuse only; never modify.
- `hosted/uploads.py:127-204` -- private object roots and opaque keys; a new revision gets a new artifact key in `edit-objects`, never the source or cut root.
- `hosted/web/pages/project.html:50-79` -- `#edit-panel`, `#edit-stage-header`, `#edit-review`, `#edit-video`, `#edit-status`; add a labeled composer and clarification live region inside this panel, leaving the cut panel's note form (`:35-44`) intact.
- `hosted/web/static/app.js:653-819` -- `startEditReview` `draw`/`refresh`/`submit` with generation guard, 2 s polling, previous-version labeling and change-only `live()` (`:677-684`); extend with a locked revision submit that preserves unsent text on failure and shows 422 guidance. No `innerHTML`.
- `hosted/web/static/app.css:2-22, 143-152, 199-208, 258-282` -- tokens, textarea, status kinds and preview grid; extend in place, no second visual language.
- `hosted/test_edits.py:32-138, 141-174, 421-454` -- fixtures for approved cut, registered style, real worker and provenance; add matrix rows and target-isolation assertions here.
- `hosted/test_api.py:696-791`, `hosted/test_persistence.py:47-116`, `hosted/test_web.py:73-165` -- authenticated HTTP, reopen/version and source-inventory patterns; extend in place, so `tests/demos.sh:31` and `.github/workflows/check.yml:73` keep covering them.
- `hosted/README.md:115-144`, `hosted/api/README.md:80-112` -- operator/route docs; state that revision is project-local, never an approval, never a style write or master render.

## Tasks & Acceptance

**Execution:**

- `hosted/edit_requests.py` -- add a closed bilingual resolver mapping one specific request to a typed operation over `captions`, `visuals`, `music` or `sound`, with named `ambiguous_revision`, `unsupported_revision` and `no_change` errors and no side effects. Rationale: casual requests must be resolved before anything is queued, matching the cut-correction precedent.
- `hosted/edits.py` -- extend the contract with parent revision, target and request-digest fields using backward-compatible validation, add refusal messages, implement `Edits.revise` reusing `_scope`, `StyleCatalog.resolve` and `snapshot_style`, and expose `can_revise` in `status`. Rationale: one trusted boundary for revision-bound commands and media.
- `hosted/persistence/migrations/006_edit_revisions.sql` -- additively add parent/target/request columns to `edit_jobs` and `edit_revisions` plus a parent index; leave earlier migrations untouched. Rationale: immutable parent links and replay identity need durable state.
- `hosted/persistence/sqlite.py` -- bump `SCHEMA_VERSION`, add a transactional revision request with parent/target-aware replay, `can_revise`, and publication that moves the current revision pointer without rewriting history. Rationale: serialize the race between a revision and cut publication/deletion.
- `hosted/edit_worker.py` -- read the validated operation from job input, apply only the named target to the rebuilt plan via existing library seams, and publish only after `check.check_plan` passes. Rationale: reuse the engine without letting free text reach it or changing unrelated traits.
- `hosted/api/app.py` -- add the `revise` action with authentication, scoping and named error mapping. Rationale: the hosted API is the outermost surface the workspace calls.
- `hosted/api/http.py` -- add the revise route, exact `{revision, text}` body keys and POST dispatch with queued/replayed semantics. Rationale: strict payloads prevent unintended operations.
- `hosted/web/pages/project.html` -- add a labeled multiline composer, help text and a clarification live region in the edit panel. Rationale: feedback stays adjacent to the visible revision.
- `hosted/web/static/app.js` -- add locked revision submit, 422 guidance, replay notices, preserved unsent input and change-only announcements while reusing generation-guarded polling. Rationale: keep review state trustworthy across asynchronous work.
- `hosted/web/static/app.css` -- extend existing tokens/status kinds for the composer and its clarification state. Rationale: legible, accessible layout across widths.
- `hosted/test_edits.py` -- cover every matrix row with domain tests and at least one real-worker revision proving target isolation, parent linkage, unchanged cut/style and fenced failures. Rationale: the resolver and fences must be executed.
- `hosted/test_api.py` -- cover authenticated revise requests, exact body keys, named error statuses, replay and media grants for the new revision. Rationale: pin the outer surface and boundaries.
- `hosted/test_persistence.py` -- assert the new schema version, reopen durability, parent columns and the revision-versus-cut/deletion write orderings. Rationale: protect durable state and races.
- `hosted/test_web.py` -- assert the composer's labels, live region and JS conventions in page source. Rationale: protect the review surface in normal CI.
- `hosted/README.md` and `hosted/api/README.md` -- document the revise route, bounded language, named refusals and the no-style/no-approval/no-master boundary. Rationale: operators need the contract and recovery path.

**Acceptance Criteria:**

- Given a current styled preview under review, when a supported English or Indonesian request is submitted, then a new reviewable preview is published whose identity and parent link name the exact prior revision, cut revision and style version.
- Given a request naming only one aspect, when the new preview is published, then its provenance shows the named trait changed and the unrelated behavior counters, style pin and saved named style remain unchanged.
- Given an ambiguous, multi-target, unsupported or no-change request, when it is submitted, then a targeted clarification or specific decline is returned, no job is queued and the current preview remains available.
- Given a revision job that fails or returns incomplete, stale, tampered or cross-account output, when it is reported, then the previous preview stays visible as the last confirmed version and the creator can retry or rephrase.
- Given a successful revision, when the creator inspects allowances, saved styles and approval, then the master allowance, saved style and learning state are unchanged and the new revision carries no approval.
- Given a revision is processing, when the workspace refreshes, then the previous preview is labeled as previous, `can_revise` is false and unsent request text is preserved.
- Given keyboard, zoom or sound-off use, when the creator submits a revision, then the composer and clarification region have accessible names, status is text and announcements occur once per change.

## Review Triage Log

### 2026-11-25 — Review pass

- verdicts: 29 findings — high 3, medium 17, low 7, false 2, maybe-false 0
- findings:
  - `[high]` `[intent_gap]` Intent auditor: intent lives at the AI-conversation surface, diff implements a closed single-shot grammar — PRD FR-6 asks for "prompting the AI in casual, natural language, as if talking to a human video editor"; the narrowing is authored inside the intent contract (`Approach` resolves a request to a typed operation; `Boundaries` points at `correction_for`), not in the invocation. Attempted change saved at `_bmad-output/implementation-artifacts/story-4-2-attempt-20261125.patch`.
  - `[medium]` `[bad_spec]` Intent auditor: intent's "preview reflects the change" lives at rendered media, but tests assert plan/manifest metadata and source text — real-worker tests never compare rendered frames/audio; moot under the intent gap.
  - `[medium]` `[intent_gap]` Intent auditor: the reconciling narrow reading was authored inside the diff's own spec — grouped with the first finding; root cause is the scope decision inside the intent contract.
  - `[high]` `[bad_spec]` Edge-case hunter: chained revisions discard parent plan-level traits — after `matikan efek suara`, a caption revision rebuilds the plan with `sfx: True` while `validate_manifest` still demands `sound: off`, so the second job fails with `processing_failed`; contradicts the single-aspect AC; moot under the intent gap.
  - `[medium]` `[patch]` Edge-case hunter: `more cards` on a zero-card preview raises `processing_failed` because `apply_operation` refuses an empty `plan["cards"]` instead of adding one; moot.
  - `[medium]` `[patch]` Edge-case hunter: after `hide captions`, later caption requests merge traits into `{"present": False}` guidance and `guidance_dict` raises `style_unavailable`; moot.
  - `[medium]` `[patch]` Edge-case hunter: `_normalize` strips only one polite prefix, so "could you please make the captions bigger" is declined; moot.
  - `[false]` `[reject]` Edge-case hunter claim that `Edits.revise` must call `StyleCatalog.resolve` — `Edits.revise` (`edits.py:359-367`) does not resolve, but it preserves the already-approved exact pin and snapshots its guidance in the store; no foreign, stale or unapproved style can be substituted, so the claimed bad outcome does not occur.
  - `[medium]` `[patch]` Verification gap: only `caption_size_up` and `sfx_off` run through the real worker; `captions_hide`, `zoom_off`, `cards_more`, `cards_fewer`, `music_on`, `music_off`, `sfx_on` are resolver-only; moot.
  - `[medium]` `[patch]` Verification gap: revision `fail`/expiry stage restoration is untested — a regression to `STAGE_CUT_REVIEW` would hide the still-valid preview and disable `can_revise` without failing any test; moot.
  - `[medium]` `[patch]` Verification gap: composer behavior is pinned only by source-text assertions; no executed test proves input preservation, guidance display or lock state; moot.
  - `[medium]` `[patch]` Verification gap "Other findings": `more cards` fails on an initially card-free plan in the real worker; same defect as the edge-case row; moot.
  - `[medium]` `[patch]` Verification gap "Other findings": hidden-caption recovery raises `style_unavailable`; same defect as the edge-case row; moot.
  - `[high]` `[bad_spec]` Blind hunter: chained revisions are broken — grouped with the edge-case row; the job persists only guidance, never parent plan-level operations; moot.
  - `[medium]` `[patch]` Blind hunter: canonical `add music` fails because `sfx.music` needs numpy and the exception collapses to generic `processing_failed`; moot.
  - `[medium]` `[patch]` Blind hunter: `sqlite.py:974` reads `parent.get("revision_detail")` while manifests publish `detail`, so published trait detail is never read back; moot.
  - `[low]` `[reject]` Blind hunter: "make all my videos look like this" is declined as ambiguous — the phrase names no target, so the matrix row itself is ambiguous; adding new grammar is more than a direct correction and everyday harm is negligible.
  - `[medium]` `[patch]` Blind hunter: "only captions, please" resolves to `unsupported_revision` instead of a single-aspect change; grouped with the prefix row; moot.
  - `[medium]` `[patch]` Blind hunter: `cards_more` appends a copy of the last card with identical `start`, `end`, `trigger_word` and `box`, publishing a duplicate overlay; moot.
  - `[medium]` `[patch]` Blind hunter: real-worker coverage covers only two actions; grouped with the verification-gap row; moot.
  - `[medium]` `[patch]` Blind hunter: no test covers worker failure/retry for a revision; grouped with the verification-gap row; moot.
  - `[low]` `[patch]` Blind hunter: migration `006` adds `request` to `edit_jobs` but not `edit_revisions`, so published history cannot show the asked text — small direct correction, moot.
  - `[medium]` `[patch]` Blind hunter: `stale_revision` still carries the cut message "Reload the current draft and approve it before styling again", wrong recovery guidance for an edit preview (`edits.py:58`); moot.
  - `[low]` `[patch]` Blind hunter: `unsupported_revision` says "Try one of the suggested requests" but the error payload includes none; moot.
  - `[low]` `[patch]` Blind hunter: the clarification live region is not cleared after a successful change or when the note is edited; moot.
  - `[low]` `[reject]` Blind hunter: composer stays in the DOM and the note stays editable while processing — preserving unsent input is intended and disabling the note would add complexity for negligible harm.
  - `[low]` `[patch]` Blind hunter: `refresh()` calls `lockRevision(false)` unconditionally, so a poll can show the send button enabled during an in-flight submission; `revisionSubmitting` still blocks the request, moot.
  - `[false]` `[reject]` Blind hunter's one-direction complaint — the vocabulary is a documented bounded PoC boundary and unsupported asks get named declines, so this is not a defect.
  - `[low]` `[patch]` Blind hunter: `request_digest` digests the resolved operation, not the raw text as the docs imply; replay-by-intent is desirable but the documentation should be corrected; moot.

## Design Notes

This proof of concept has no hosted chat service or LLM planner: Story 4.1 bound free-text instructions as identity only, and the cut workflow already interprets casual bilingual requests with a closed deterministic grammar (`cuts.correction_for`). Revisions therefore use the same bounded approach: a request that names one supported target resolves to a typed operation; everything else gets a named clarification or decline. This is a deliberate product boundary, not a disguised command syntax.

Canonical supported phrasings (polite words and punctuation may vary; each maps to one typed operation):

| Target | English examples | Indonesian examples |
|--------|------------------|---------------------|
| captions | "make the captions bigger", "hide captions", "fewer words per caption" | "perbesar teks", "sembunyikan teks", "kurangi kata per teks" |
| visuals | "no zoom", "more visuals", "fewer cards" | "matikan zoom", "tambah kartu", "kurangi kartu" |
| music | "add music", "no music" | "tambahkan musik", "matikan musik" |
| sound | "no sound effects", "sound effects on" | "matikan efek suara", "nyalakan efek suara" |

The worker applies the operation at two narrow seams only: caption and pacing traits go through a fresh pinned `style.json` snapshot (`edit_worker.style_from_snapshot`), while cards, zoom, music and sound effects are closed plan-level operations applied after `plan.build` and before `check.check_plan`. A music bed, if requested and supported, uses the engine's existing synthesised bed seam; if the worker cannot produce it, the named failure leaves the prior preview intact. No engine file is modified, and no local profile, taste, preset, credential or review-server state is read.

New revision manifests extend the 4.1 contract while old manifests remain valid and reviewable. `projects.edit_revision` moves to the new id; the prior `edit_revisions` row is never rewritten, so a later Story 4.3 approval keyed to an exact revision is automatically no longer current after a further revision. Approval, learning and final rendering stay out of this story.

## Verification

**Commands:**

- `python3 -m unittest -v hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web` -- expected: all tests pass, including the real-worker revision, transaction races and every matrix row.
- `python3 tests/check_plugins.py` -- expected: repository checks pass.
- `git diff --check` -- expected: no whitespace errors.

**Manual checks (if no CLI):**

- Run the hosted workspace with an approved cut and preview, submit "make the captions bigger" and "matikan efek suara" from the edit panel, and confirm each produces a distinct reviewable preview with the named change only.
- Confirm an ambiguous request returns guidance, leaves the preview unchanged, and that the saved style, approval and master allowance are untouched.

## Auto Run Result

Status: blocked

Blocking condition: intent gap

Unresolved questions: Does story 4.2 require genuine AI interpretation of casual natural language into structured edit actions (PRD FR-6: "prompting the AI in casual, natural language, as if talking to a human video editor"; epic-4-context technical decision: "The AI proposes structured edit actions"), or is a bounded deterministic bilingual phrase grammar an accepted proof-of-concept stand-in? The answer changes the outermost surface, the request-storage model, and the verification target, and cannot be inferred from the bare invocation `story 4.2`.

Attempted change: saved at `_bmad-output/implementation-artifacts/story-4-2-attempt-20261125.patch` before code was reverted to `bb40670bf65df566f254a281bee5c3d71815a894`. The attempted implementation added a closed bilingual resolver, parent-linked revision jobs and manifests, a hosted `/edit/revise` route, a composer in the edit panel, tests and docs.

Review findings breakdown: 29 findings (high 3, medium 17, low 7, false 2, maybe-false 0). Patches applied: none — all lower entries were moot once the intent gap was confirmed. Items deferred: none. Rejected: the `Edits.revise`/`StyleCatalog.resolve` claim (no style substitution path exists), the one-direction complaint (bounded vocabulary is the documented boundary), the "make all my videos look like this" phrasing (no named target; ambiguous matrix row), and the always-visible note during processing (preserving unsent input is intended).

Verification performed before revert: `python3 -m unittest -v hosted.test_edits hosted.test_persistence hosted.test_api hosted.test_web` — 81 tests OK; `python3 tests/check_plugins.py` — plugins ok; `git diff --check` — clean. These results describe the reverted attempt, not the current tree.

Residual risks: the code tree is back at the baseline commit; no part of the attempted implementation remains applied.
