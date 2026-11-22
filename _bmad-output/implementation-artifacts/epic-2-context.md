# Epic 2 Context: Create, Approve and Reuse a Reference Style

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let an eligible creator tell kembar which editing traits to learn from references, inspect and correct what the analysis found, and save an approved named style. They can then use that guidance on another video without resubmitting references or running the local editor workflow.

## Stories

- Story 2.1: Adapt Existing Reference Analysis for a Hosted Style Draft
- Story 2.2: Review and Approve a Style Analysis
- Story 2.3: Save and Select an Approved Named Style

## Requirements & Constraints

- Accept either an Instagram username or 3–6 uploaded example videos, with trait instructions on both paths. Target approximately 10–15 latest videos/Reels by publication date, not popularity. This is neither a minimum account size nor a promise to analyze the entire profile or archive. Photos, carousels, post text, and bio are not separate analysis inputs; reference links are not an approved third route.
- Report how many videos were actually analyzed, what could not be accessed or analyzed, and the upload fallback when retrieval fails or falls short. Whether a smaller disclosed set may proceed without uploads is unresolved. Hosted Instagram provider/access and partial-coverage policy must be settled before enabling that production route. Do not require the creator to supply Instagram credentials or make an account public.
- References teach only the requested abstract traits. For captions-only instructions, do not apply reference music, transitions, or other unrequested traits. Reference analysis is not permission to use anyone else's footage, audio, voice, identity, or branding in output. An input set without instructions is not a complete brief; handling missing or ambiguous instructions still needs definition.
- Reuse requires explicit approval of the current analysis tied to its submitted reference set and a non-empty creator-chosen or AI-suggested name. A revised draft needs fresh approval. Invalid or duplicate names must not overwrite another style. Reuse neither reanalyzes the account nor requires the creator to repeat the original instructions; optional new instructions apply only to the current video.
- Keep reference media private and separate from raw footage. Production reference uploads require defined and tested per-file and aggregate limits, media validation, partial-upload cleanup, and worker resource budgets; the raw-footage limit is not a reference policy. Resolve reference rights, third-party processing, and retention/deletion for assets linked to reusable styles before production. Verify supported hosted model/runtime configurations and commercial rights before enabling production processing.

## Technical Decisions

- Reuse cooked. retrieval and measurement behind a hosted worker adapter, changing selection to publication recency. Translate compatible, account-scoped inputs and analysis artifacts at the boundary; do not make the browser login, local credentials, desktop tooling, local paths, or launcher job state part of the hosted contract. The hosted stack and reference provider are not selected.
- The hosted application owns access checks, workflow status, approvals, and publication; workers analyze and return candidates, not authoritative styles. Use private account- and purpose-scoped storage and server-side media validation. Carry the distinction between style references, raw footage, and separately authorized output assets through the worker contract. Keep credentials, media, transcripts, and prompts out of routine logs.
- The proposed job contract persists dispatch with accepted work and reuses logical job identity on redelivery. Standalone analysis is scoped to a style proposal, not a project. Fence duplicate, expired, superseded, or deleted-subject results with attempt, lease, subject generation, and input revision checks. Publish only validated complete results; use versioned manifests with immutable artifact IDs/checksums and engine/config/model provenance. Configure retry, lease recovery, and fair per-account/global concurrency bounds before production submissions.
- The account-owned named-style record, not engine `style.json`, is authoritative for approvals and reuse. Under the proposed versioning model, check current revision transactionally at approval and pin an approved style version when editing starts. No silent substitution of an unapproved, changed, or other-account style.

## UX & Interaction Patterns

- Make Styles reachable from Saved work and Project setup. Distinguish style references from source footage; use a labeled file picker, disclose applicable limits upfront, show transfer/analysis status, and provide a recovery action on interruption or incomplete retrieval. Do not show determinate progress without evidence.
- In review, show requested traits, actual coverage, the proposed name, and the current result's status/version. Visibly distinguish a proposal from an approved saved style. Scope corrections to the visible proposal; a stale action should surface the current result for review, not approve it. Use explicit, clearly labeled approval and save actions; silence does not advance the workflow.
- Keep essential status and recovery information textual, not color-only. The proposed accessibility baseline includes keyboard operation, visible focus, accessible status announcements, and reflow for narrow or zoomed layouts.

## Cross-Story Dependencies

- Epic 1 supplies verified, eligible account access and private ownership boundaries; a style draft need not consume a project slot. Within Epic 2, analysis supplies the reviewable draft and coverage, review authorizes the exact revision, and only then can the style be saved and selected.
- Epic 3 takes an authorized project with validated single-source footage and an approved named style. Later learning in Epic 5 targets only the selected style and its base version; saving a reusable change requires separate consent and conflict checks, never a side effect of current-video instructions.
