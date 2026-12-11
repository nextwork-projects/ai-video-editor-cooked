---
id: SPEC-ai-video-editor-cooked
companions:
  - ../../planning-artifacts/prds/prd-ai-video-editor-cooked-2026-11-17/prd.md
  - ../../planning-artifacts/prds/prd-ai-video-editor-cooked-2026-11-17/addendum.md
  - ../../planning-artifacts/architecture/architecture-ai-video-editor-cooked-2026-11-19/ARCHITECTURE-SPINE.md
sources: []
---

# kembar Hosted AI Video Editor

## Why

Realize kembar's hosted-editor vision for solo talking-head creators: turn one raw recording into a reference-aligned finished video through a conversational, reviewable workflow. The experience should retain the cooked. editing behavior selected by the owner while removing the need for customers to install Claude Code. This is an early-access product contract; customer demand, production capacity, and commercial package details are not yet validated.

## Capabilities

- **CAP-1: Create a reusable named style**
  - **intent:** A creator supplies an Instagram account or 3-6 uploaded reference videos, explains which traits to follow, and creates a reusable named style.
  - **success:** Instagram analysis targets approximately 10-15 latest videos/Reels and reports actual coverage. The creator can revise and approve the analysis before saving; the style has a user- or AI-provided name and can be reused without resubmitting references. If Instagram analysis cannot be completed, uploaded references are offered.

- **CAP-2: Start one-video project**
  - **intent:** A creator starts an edit from one raw-footage file, selects a saved style, and can add video-specific instructions.
  - **success:** The service accepts one valid raw-footage file up to 2,000,000,000 bytes, associates it with the creator's saved project, and keeps style-reference files distinct from footage.

- **CAP-3: Cut and approve footage**
  - **intent:** A creator receives a cut that follows the adopted cooked. cutting behavior and can inspect or correct removals.
  - **success:** The cut preserves meaningful content under the adopted baseline, exposes removals for review/restoration, and cannot advance to styling until the creator approves that cut revision.

- **CAP-4: Create and revise the styled edit**
  - **intent:** A creator uses conversational instructions to review and change the video's style, visuals, captions, and audio.
  - **success:** English and Indonesian instructions/captions are supported; existing caption, visual-selection, music, sound-effect, and reference-style behaviors remain available; revisions are reviewable and follow the requested reference scope.

- **CAP-5: Approve each stage**
  - **intent:** A creator controls progression from cut through styled edit and final output.
  - **success:** The workflow presents stage results for explicit approval before advancing; silence or a stale approval cannot authorize a changed revision. Ambiguous requests receive defined clarification or safe-decline behavior before production editing.

- **CAP-6: Learn preferences with consent**
  - **intent:** A creator can make approved editing corrections reusable for later videos without silently changing a saved style.
  - **success:** After edit approval, kembar proposes lessons for the selected named style. The creator separately approves saving; a declined or unanswered proposal does not change persistent preferences.

- **CAP-7: Produce the final master**
  - **intent:** A creator obtains one downloadable final video from the approved edit.
  - **success:** A successful master is watermark-free MP4, 9:16, up to 1080 x 1920. One successful master render is allowed per account across the entire early-access period. The allowance is disclosed before confirmation; a failed final render neither consumes it nor charges the creator. Previews and revisions are separate, and a second changed master is not included.

- **CAP-8: Access early access and manage saved work**
  - **intent:** A waitlist participant can sign in, reopen the saved project, and replace it when starting a different video.
  - **success:** Production editing requires landing-page waitlist eligibility, mailbox-verified email-link identity, and paid entitlement. Each account has one reopenable project at a time and must delete it before creating another. Project deletion does not reset master-render usage.

## Constraints

- Hosted customer workflow; no customer-side Claude Code installation or local editor runtime is required.
- Early access is waitlist-restricted, uses passwordless sign-in to the registered email, and remains paid. Price, billing model, invitation policy, and waitlist concession remain undecided.
- One raw-footage file per project, at most 2,000,000,000 bytes. No per-video duration cap is selected. This upload limit does not prove every in-limit file is processable within unmeasured worker resources.
- Early access allows one saved project per account and one successful master render per account for the whole early-access period. Failed renders, previews, revisions, downloads, and project deletion do not create/reset a successful master allowance.
- Stage progression requires explicit approval. Persistent preference changes require separate consent and are scoped to the selected named style.
- References guide abstract editing traits only; their footage, sound, voice, identity, and branding are not output assets unless separately authorized.
- Output is one 9:16 MP4 up to 1080 x 1920. English and Indonesian are supported for editing instructions and captions.
- Autoclip, multiple raw-footage assembly, other aspect ratios, and output above FHD are outside early access.
- Existing local cooked. behavior is an editing baseline, not evidence that its local dashboard, filesystem, Claude launcher, cloud credentials, or dependencies already form a hosted multi-user service.
- Hosted framework/provider, media and preview budgets, production model selection, retention rules, and dependency/license fit remain subject to the adopted architecture gates.

## Non-goals

- Automatically finding or exporting multiple clips (autoclip).
- Joining multiple raw-footage files into one project output.
- Landscape/square delivery, non-MP4 containers, or output above 1080 x 1920.
- Requiring a CapCut-like manual timeline or customer-installed local editor.
- Copying reference footage, audio, voice, identity, or branding into output without separate authorization.
- Automatically saving every project correction as a persistent preference.
- Treating a login, waitlist entry, preview, failed render, or project deletion as a successful final-render entitlement.

## Success signal

In a hosted early-access demonstration, an eligible creator creates and approves a named style, edits one raw-footage file through reviewed cut and conversational style revisions, explicitly approves any reusable learning, and obtains one valid final master. The system preserves the one-project and one-successful-master-per-account limits, never advances without required approval, and does not charge for a failed master render.

## Assumptions

- Solo talking-head creators remain the initial audience as documented in the landing-product decision log; this segment is not independently validated by completed customer research.
- The proposed modular-monolith control plane with asynchronous media workers is an architecture proposal, not an owner-approved provider or deployed implementation.
- Project deletion confirmation and survival of separately saved styles are proposed safeguards pending owner confirmation.
- Approximately 10-15 Instagram videos/Reels is a target analysis set, not an exact count or minimum account size. Behavior when fewer are available remains unresolved.

## Open Questions

- If fewer than approximately 10-15 recent Instagram videos/Reels are accessible, may analysis proceed with disclosed coverage or must the creator upload 3-6 references?
- Which raw-footage formats/codecs and reference-video formats are supported? What per-file and aggregate reference-upload limits apply?
- What worker, storage, preview, revision, time, and cost budgets make the 2 GB file-size limit operable without adding an undisclosed duration cap?
- What are the price, billing model, waitlist concession, access-invitation policy, expiry, cancellation, and refund rules?
- What is the production waitlist identity integration and the email-link/session security policy?
- What happens to a registered master and style-referenced source media when a project or style is deleted? What physical-erasure and backup policy applies?
- Does the no-watermark promise cover previews and other creator-visible exports, or only the final master?
- What repeatable style-alignment and output-quality evaluation method and owner-approved release criteria will be used?
- When should the AI clarify, safely interpret, or decline an ambiguous conversational instruction?
- Which terminal/retryable render failures permit retry without consuming the allowance or charging, and how does interrupted work recover?
- Must style-learning approval occur before or after master rendering? May approved learning be saved if the creator declines or cannot render a master?
- Which transcription/model and renderer licenses cover commercial deployment and generated outputs? What worker runtime/provider and operating costs are acceptable?
- Can users inspect/undo saved preferences, rename/delete styles, or change a selected style during an active project?
