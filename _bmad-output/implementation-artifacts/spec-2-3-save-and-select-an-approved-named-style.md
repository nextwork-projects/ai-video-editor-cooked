---
title: 'Save and Select an Approved Named Style'
type: 'feature'
created: '2026-11-22'
status: 'done'
baseline_revision: c1389ab9dfb015267a51b3e387a8f5b024393052
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: []
deferred:
  - summary: >-
      Carry the callable catalog into the creator-facing Styles and Project setup flow.
    evidence: |-
      The Story 2.2 baseline exposes callable services only; this branch has no hosted transport or UI. Browser recovery, suggested names, and restart persistence are not verified by this change.
    location: >-
      hosted/README.md
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A proposal can be approved but cannot yet be saved or reused on a video.

**Approach:** Expose a private named catalog on the hosted callable surface. Save a snapshot of the exact approved proposal and pin an exact saved version during project setup.

## Boundaries & Constraints

**Always:** Scope the catalog to the verified account, program and environment. Compare and save approval and its reference binding under the draft lock. Keep guidance and reference bindings immutable after saving. Select only the explicit catalog ID and version; store per-video instructions on the project, not the style.

**Never:** Expose private references, rerun reference analysis, substitute a style, change render usage or require a new project to save. No provider changes, style-update workflow, HTTP/UI, durable adapter or engine rendering in this callable slice. A creator-entered and an accepted suggested name use the same save input; suggestion generation is not required by the save precondition.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Save name | Owned current approved proposal + explicit name | Trim name, save immutable snapshot with a new opaque ID and the exact approved version; multiple unique names allowed | Reject blank, control characters or names over 100 characters |
| Duplicate | Same scoped name after Unicode normalization and case folding | Preserve existing entry | Ask for another name; an exact retry of the same source and normalized display name returns the saved result |
| Approval lost | New revision or unapproved proposal | No new catalog entry | Review and approve the current proposal |
| Missing or foreign | Caller requests an unknown or other account's draft/style/project | No disclosure or write | Return the same recovery for missing and foreign within each resource type |
| Style changed | Requested version differs from catalog entry | No pin or substitution | Reload saved styles and review the version |
| Setup pin | Owned setup project and owned saved version | One atomic write; identical repeat is safe | Conflicting pin or non-setup project is rejected; recover by opening the project |

</intent-contract>

## Code Map

- `hosted/style_drafts.py` -- `InMemoryStyleDrafts.review` fences proposals; `_DraftRecord` retains `_ReferenceSet`; `StyleDrafts` is the principal-bound surface. Retain the private binding in the catalog and project only safe public style fields.
- `hosted/projects.py` -- immutable `Project`, `Projects._authenticated`, and `InMemoryProjects.publication_fence` share existing scope/deletion behavior. Pin by replacing the live record under the project lock and include new setup state in `_contents_digest`.
- `hosted/test_style_review.py` -- reference and approval fixtures; `hosted/test_projects.py` -- project composition and deletion checks.

## Tasks & Acceptance

**Execution:**
- [x] `hosted/projects.py` -- add immutable style pin fields and scoped, fenced setup publication for the trusted style service.
- [x] `hosted/style_drafts.py` -- add named save/list/select with typed, recoverable results. Compose with the same `Admission` as `Projects`; use draft/catalog lock before project lock, with no reverse acquisition.
- [x] `hosted/test_named_styles.py` -- exercise the acceptance scenarios and edge-case matrix through the callable interfaces, including concurrent collisions and correction/save ordering.
- [x] `hosted/README.md`, `tests/demos.sh`, `.github/workflows/check.yml` -- document composition and wire the tests into existing checks.

**Acceptance Criteria:**
- Given a current approved proposal, when the owner saves it under a valid name, then it appears in their catalog with the exact approved guidance and immutable reference linkage, and proposals alone remain unselectable.
- Given an owned setup project, when the owner selects a saved ID and its version, then reopening the project shows that exact pin and its own optional instructions, with no reference retrieval or analysis and no changes to the catalog.
- Given an unavailable or stale style selection, when the owner attempts to pin it, then the project is unchanged and the result explains what to do next.
- Given a saved style pinned on a project, when the project is confirmed deleted, then the standalone style remains available for another project.

## Spec Change Log

## Review Triage Log

### 2026-11-22: Review pass

- verdicts: 15 findings; high 0, medium 9, low 6, false 0, maybe-false 0
- findings:
  - `[medium]` `[defer]` The creator-facing reading covers more than the callable slice. The Story 2.2 baseline does not have a transport or durable storage; the verified completion boundary is the callable service.
  - `[medium]` `[patch]` Sharing a project store across environments originally allowed a cross-environment pin. The store now refuses composition with a different environment.
  - `[medium]` `[patch]` Admission lapse did not prevent saves and selections. Both writes now check current admission; owner reads remain available.
  - `[low]` `[reject]` No targeted pin-to-guidance lookup. There is no editing-stage consumer on this branch, and an owner can already resolve the exact pair from their catalog without substituting another version.
  - `[low]` `[defer]` AI suggestion generation is absent. Saving an accepted name uses the same input, but producing and offering the suggestion remains part of the creator-facing integration.
  - `[low]` `[patch]` Invisible-only names and bidi controls could pass. Validation now checks visible content and rejects bidi controls while allowing ordinary joiners.
  - `[medium]` `[patch]` Unbounded per-video instructions could inflate stored state and the deletion digest. The service now applies the existing 4,000-character precedent.
  - `[low]` `[reject]` Name checks and listing scan the process-local store. No scale or contention evidence justifies another mutable index in this adapter.
  - `[medium]` `[patch]` No direct selection-versus-deletion contention test. Tests now verify both orders against the public callables.
  - `[medium]` `[patch]` A test mutation removed the old-version check while tests passed. A stale save after reapproval now checks both the denial and unchanged catalog.
  - `[medium]` `[patch]` A test mutation removed the publication fence while tests passed. The deterministic contention tests exercise that fence through actual style selection.
  - `[medium]` `[patch]` The project lookup did not distinguish two environments sharing a store. The composition guard now prevents that configuration.
  - `[medium]` `[patch]` Project instructions were retained and hashed without a bound. Boundary tests cover acceptance at and rejection beyond 4,000 characters.
  - `[low]` `[patch]` Whitespace plus format-only names could appear blank. A visible-content check now rejects them.
  - `[low]` `[patch]` Canonically equivalent retries at the name length boundary failed before normalization. NFC normalization now precedes length validation.

## Verification

**Commands:**
- `python3 -m unittest discover -s hosted -v` -- named-style and existing hosted suites pass.
- `python3 tests/check_plugins.py` -- no new violations relative to the baseline.
- `bash -n tests/demos.sh` -- demo wrapper parses.

## Auto Run Result

Status: done on the hosted callable surface.

- `hosted/style_drafts.py`: save and list private named styles, and validate an exact version before selecting it.
- `hosted/projects.py`: publish an immutable style pin and video-specific instructions under the project fence; prevent cross-environment store composition.
- `hosted/test_named_styles.py`: verify approval binding, name validation, scope, admission, concurrent publication, and reuse after deletion.
- `hosted/test_projects.py` and `hosted/test_uploads.py`: use package imports so repository-wide hosted discovery includes both suites.
- `hosted/README.md`, `.github/workflows/check.yml`, and `tests/demos.sh`: document and register the callable contract.

The review applied six independent patch groups (five medium, one low), deferred the creator-facing integration, and rejected a dedicated lookup and catalog indexing for this slice. A follow-up review is recommended when integrating a persistent project or catalog adapter: callable tests cannot verify that the two adapters preserve the environment boundary and atomic pin-versus-delete behavior after a restart.

All 113 hosted tests passed, including the media tests. The demo wrapper shell syntax and `git diff --check` passed. The repository plugin checker remains nonzero for existing lint and generated workflow snapshots; it reported no violations in the changed feature files.

The catalog is in-memory. No HTTP/UI, durable storage, AI name generation, style-update workflow, or rendering was implemented.
