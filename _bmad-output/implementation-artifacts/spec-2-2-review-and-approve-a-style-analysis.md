---
title: 'Review and Approve a Style Analysis'
type: feature
status: done
baseline_revision: 793356ffc3ba6134b21e0f6b37d348fe059331cb
---

# Story 2.2: Review and Approve a Style Analysis

As a creator, I want to review and correct what kembar learned from my references so
only an analysis I approve can become a reusable style.

## Scope

Extend the callable hosted service from Story 2.1. Keep private reference identifiers
and worker details out of the public projection. No HTTP/UI, durable storage, named-style
save or project selection in this slice. Story 2.3 owns naming, saving and selection.

## Code Map

- `hosted/style_drafts.py`: `StyleDrafts` is the principal-bound application surface.
  `InMemoryStyleDrafts` owns atomic state changes, and `StyleDraftWorker` owns initial
  reference selection and analysis.
- `hosted/style_analysis.py`: `CaptionGuidance`, `PacingGuidance`, and `AnalysisReport`
  define typed guidance and measurement evidence. The analyzer does not interpret
  free-text instructions.
- `hosted/README.md`: document the callable contract and the deployment boundary.

## Tasks & Acceptance

- [x] Extend `hosted/style_drafts.py` with a versioned proposal, correction and explicit
  approval. Bind approval to the account-scoped proposal and its immutable references.
- [x] Exercise the review lifecycle in `hosted/test_style_review.py`, including stale and
  cross-scope mutations.
- [x] Wire the suite into `.github/workflows/check.yml` and `tests/demos.sh`.

**Given** the worker publishes measured guidance, **when** the owner reads the draft,
**then** it is identified as a proposal and shows analyzed traits and coverage, not a
saved or selectable style.

**Given** the owner corrects the current proposal, **when** the revised result is
available, **then** it retains the same reference binding, requires explicit approval
of its own version, and rejects an approval targeting the superseded result.

**Given** a draft has no published proposal or is unauthorized, **when** approval is attempted,
**then** the service does not create an approval for an unpublished result or disclose
another account's result. A partial proposal with measured guidance remains reviewable
in the callable fixture; the production smaller-set policy is not decided here.

**Given** the owner explicitly approves the current result, **when** the service
records the approval, **then** it binds the exact result and references without making
the proposal selectable or saving a named style.

## Verification

- Python 3.9: 99 hosted tests passed, including version races and reference-set binding.
- Required FFmpeg upload suite: 10 tests passed.
- Fetch, look and visual demos passed. The full demos run reported a failure in the
  unrelated editor home demo; the plugin checker reported existing em-dash violations.

## Result

Done on the callable hosted surface. No deployed browser flow or durable storage.
The correction path applies typed overrides to existing guidance rather than rerunning
analysis; it preserves the original measurements and reference selection.
