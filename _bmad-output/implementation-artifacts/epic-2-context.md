# Epic 2 Context: Create, Approve and Reuse a Reference Style

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let eligible creators turn reference videos and instructions about which traits to follow into a reusable named editing style. Creators can correct what kembar learned, approve the exact analysis, and select the saved style for later videos without repeating the reference submission or analysis.

## Stories

- Story 2.1: Adapt Existing Reference Analysis for a Hosted Style Draft
- Story 2.2: Review and Approve a Style Analysis
- Story 2.3: Save and Select an Approved Named Style

## Requirements & Constraints

- Offer either an Instagram username or 3–6 uploaded reference videos; neither route requires the other. Instagram targets approximately 10–15 recently published videos/Reels, ordered by publication date rather than popularity. This is not a minimum account size, an exact user-selected count, or an analysis of the full profile or archive. Reference links are not a substitute for uploads.
- Disclose what was actually analyzed and what was inaccessible. On failed or below-target retrieval, explain the limitation and offer uploads rather than asking creators to make an account public or supply Instagram credentials. Whether a smaller accessible set is enough to proceed remains open.
- Require editing-trait instructions on both routes. A captions-only brief cannot enable reference-driven music, transitions, or other unrelated traits. References are evidence of abstract editing traits, not permission to reuse footage, audio, voice, identity, or branding. Evaluate alignment against the requested traits and creator review; no exact-copy promise or numeric similarity threshold has been approved.
- Support multiple private named styles; the creator can choose or accept a suggested name. Unapproved analysis cannot be selected. Reuse needs neither the original submission nor automatic reanalysis. Optional instructions for the next video affect that video only.
- Before production reference uploads, define and test accepted media, per-file and aggregate limits, server-side validation, partial-upload cleanup, retention ownership, and worker budgets. The raw-footage 2 GB limit does not apply. The upload fallback remains required for release. Resolve Instagram provider access and terms, partial-coverage policy, and reference rights, retention, deletion, and third-party handling before enabling the affected production paths.

## Technical Decisions

- Adapt the existing cooked. reference retrieval and measurement behind a hosted worker adapter. Replace popularity ranking with publication recency; do not depend on the creator's local browser session, filesystem, CLI, or job state. The hosted stack and Instagram access mechanism are not selected by this plan.
- In the proposed architecture, the application owns authorization, jobs, approvals, and style publication. Workers return validated analysis artifacts via a versioned contract carrying account, typed subject/generation, immutable input and output identities/checksums, attempt identity, and engine/model/configuration provenance. Engine artifacts are not the style catalog or approval ledger.
- Persist accepted work and dispatch together. Use a standalone style-proposal subject rather than requiring a project. Deduplicate retries and verify ownership, live proposal generation, matching input revision, and the current unexpired attempt lease before accepting results. Superseded, expired, duplicate, or deleted-subject work must not advance the proposal. Configure bounded retry and recovery behavior before production.
- Keep reference assets private, account-scoped, and purpose-labeled separately from raw footage and authorized output assets. Validate analysis results against the requested traits and asset purpose. Keep media, transcripts, prompts, and credentials out of routine logs.
- Bind approval to the current analysis revision and submitted references, and save only that approved result under a valid name. Revised proposals require new approval. Projects pin an approved style version; neither stale actions nor concurrent changes may silently substitute another version. An invalid or duplicate name must not overwrite a saved style.

## UX & Interaction Patterns

- Make the two input routes and required trait instructions clear. Give the reference picker a distinct label, show configured limits and transfer status, and offer an actionable retry or fallback on failure.
- Show persisted analysis status and a review summary with the proposed name, requested traits, and actual coverage. Make the current proposal revision visible and visibly distinct from a saved style. Corrections stay in review; a stale approval prompts review of the replacement.
- Offer approved styles at project setup and explain how to recover if a style is unavailable. Keep new-style approval distinct from consent to change an existing style. Use labeled keyboard-operable controls, visible focus, and textual status; announce significant changes without moving focus.

## Cross-Story Dependencies

- Reference analysis supplies the reviewable proposal; review approval is required before named saving and selection. Verify both intake routes, incomplete-coverage fallback, stale approval rejection, and reuse without resubmission in the hosted flow.
- Epic 1 supplies verified account access and ownership boundaries. Epic 4 consumes the pinned approved style and optional project-scoped instructions. Epic 5 may update only the selected style with separate explicit consent and a base-version check; conflicts require re-review rather than silent overwrite. Reference retention and project deletion must be resolved together where assets are shared.
