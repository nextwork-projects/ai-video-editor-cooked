---
title: kembar Hosted Video Editor
status: draft
created: 2026-11-17
updated: 2026-11-18
---

# PRD: kembar Hosted Video Editor

## 0. Document Purpose and Status

Define the first hosted editing experience for kembar for downstream UX, architecture, and implementation planning. This consolidated draft records the owner's confirmed early-access scope and separates unresolved product decisions from design details and launch conditions. It is not yet a finalized implementation or commercial-release specification.

Architecture evidence and implementation considerations are in [addendum.md](addendum.md). The journeys below assemble the workflow described and confirmed by the owner; they do not select a hosting stack, screen layout, or vendor. Requirement IDs remain stable as the draft develops.

### Source precedence

- The owner's latest explicit decisions in this PRD's `.memlog.md` take precedence over older decisions. The current allowance is one saved project and one successful master render per account throughout early access; older three-project and paid-expansion proposals are superseded.
- The landing specification's November 15 decision log supplies the earlier product direction and guardrails where not superseded.
- The November 11 market report is secondary research, not customer validation or a quality benchmark.
- Existing code establishes implemented local capabilities, not a deployed hosted service.
- The product brief is an unfinished draft. The landing specification defines a marketing project, not the editor's MVP.
- Previously documented decisions remain attributable to their source; this draft does not claim they were reapproved today.

## 1. Vision

kembar is a hosted AI video editor for solo talking-head creators. Its intended value is to turn raw footage into an edit that fits the creator's desired style, with word-timed captions, relevant real-world visuals, and meaningful control over automated editing decisions.

The latest product direction emphasizes the combination of style fidelity, real pages or logos appearing at the relevant spoken moment, and user approval. Style learning alone is not treated as a unique differentiator. The hosted experience is intended not to require the customer to install Claude Code.

Source: `_bmad-output/specs/spec-landing-page-waitlist/.memlog.md`, especially lines 34 and 68-74.

## 2. Target User and Intended Outcome

### 2.1 Documented audience

The documented v1 segment is solo talking-head creators. The earlier concierge qualification targeted frequent publishers already paying for editing, but that qualification is not yet an approved hosted-app eligibility rule.

### 2.2 Provisional job to be done

[ASSUMPTION: JTBD synthesis, awaiting owner confirmation] When preparing a talking-head video, I want to hand over my raw recording and communicate the editing style I want, then review and correct an exportable edit without assembling every element manually.

### 2.3 Captured user journeys

These journeys use the creator role rather than an invented customer biography. They capture the owner's answers, not evidence from an observed customer session.

**UJ-1: Create and save an editing style.** An eligible waitlist creator signs in using a link sent to their registered email. They provide an Instagram username or upload 3-6 reference videos, explain which editing traits to follow, and review the AI's analysis. If Instagram analysis cannot be completed, they can switch to uploaded references. They request corrections or approve the analysis, and save the style with a name they choose or the AI supplies. The outcome is a reusable named style; future videos do not require resubmitting its references. Realizes FR-4, FR-5, FR-15, FR-16, FR-17, and FR-20. Payment activation timing remains open.

**UJ-2: Finish one video through conversation and stage approvals.** The creator supplies one raw-footage file, selects a saved style, and optionally adds video-specific instructions. The AI presents the cut, revises it as requested, and waits for approval before styling. The creator then reviews the edited visuals/audio and requests changes in casual English or Indonesian until satisfied. After edit approval, kembar analyzes potential style learning and asks before saving preferences to the selected style. The creator explicitly authorizes the final master render after being shown the single-use account allowance; the resulting video is downloadable as a 9:16 MP4 up to 1080 x 1920. Ordering between the approved learning stage and master delivery remains a UX open item; edit approval is required for both, and saving a preference is a separate authorization. Realizes FR-1 to FR-3, FR-6 to FR-14, and FR-22.

**UJ-3: Reopen or replace the saved project without resetting rendering.** The creator can reopen their one saved project and continue reviewing/revising it. To create a different project, they delete the existing one first. The account's final-render usage persists across deletion and replacement. Once the one successful master has been generated, the creator can download that existing file again while available, but the early-access allowance does not include rendering another master, including a revised one. Realizes FR-18, FR-19, and FR-22. Named styles remain reusable; project deletion must not be presented as a render-quota reset.

## 3. Glossary

- **Creator**: an authenticated person eligible for kembar early access through the landing-page waitlist.
- **Account**: the creator's identity to which access, saved styles, project capacity, and master-render usage belong.
- **Project**: one saved, reopenable video-editing workspace containing one raw-footage file and the context/results needed to continue revising it. One account can save one project at a time during early access.
- **Raw footage**: the single source-video file being edited, distinct from style references and contextual editing assets.
- **Reference videos**: examples used to learn editing traits, supplied through the Instagram route or the alternative 3-6-video upload route. They are not footage to assemble into the output.
- **Named style**: an approved, reusable set of editing guidance and learned preferences with a user-chosen or AI-generated name. One account can maintain multiple named styles; no numeric style cap has been specified.
- **Preview**: a reviewable intermediate result used to assess a cut or edit. Preview processing is distinct from the single master-render allowance; unlimited compute is not implied.
- **Revision**: a requested change to an edit or style proposal. A revision does not itself authorize a persistent preference change or another master render.
- **Stage approval**: explicit creator approval of a presented stage result before proceeding; silence is not approval.
- **Learning**: analysis of requested style changes and a proposal to update the selected named style. Persistent changes require separate approval.
- **Master render**: generation of the approved final downloadable video. One successful master render is allowed per account for the entire early-access period.
- **Early access**: the waitlist-restricted release defined here. Paid access was confirmed, but price, billing, concession, and calendar dates are still open.

## 4. Features

### 4.1 Editing outcome, references, and conversational feedback

#### FR-1: Single finished-video outcome

The editing workflow must take one raw-footage file and deliver one finished video as its intended outcome, rather than merging multiple footage files or producing a batch of selected shorts. The 3-6 uploaded style-reference videos are separate from the single raw-footage input. Preview and revision counts are not determined by this decision.

#### FR-2: Visual and audio review and correction

The creator must be able to review and change the visual and audio aspects of the edit before considering the video finished. The owner specified conversational prompts to the AI as the correction mechanism (FR-6). Direct editing controls or a manual timeline have not been requested or ruled out; they are not implied MVP requirements.

#### FR-3: Desired-result and reference alignment

The edit must aim to satisfy the creator's stated wishes and the references they supply, with user instructions determining which aspects of a reference to follow (FR-5). The reference routes, retained editing capabilities, conversational revisions, and stage approvals are specified by FR-4 to FR-11. Fidelity is assessed against the requested traits and creator approval, not a guarantee of exact copying. A repeatable quality-evaluation method and thresholds still need definition.

#### FR-4: Reference intake by account or example videos

The creator can provide an Instagram account username or upload 3-6 example videos as editing-style references. The example-video count is not a limit on raw footage inputs. The owner's working scope for the Instagram route is approximately 10-15 of the account's latest videos/Reels, rather than every profile content type or the entire historical archive. Select by publication recency, not popularity. Photos, carousels, post captions, and the bio are not separately required analysis inputs. The 10-15 range is a target analysis set, not an exact user-selectable count or an approved minimum-account-size requirement. Access/completeness handling must be explicit. Reference-video links are not an approved alternative to uploads at this point.

**Consequences (testable):**
- Reference intake supports an Instagram username route and a 3-6 example-video route; the user is not required to provide both.
- The example-video route accepts uploaded reference videos.
- When enough videos/Reels are available, the account route targets approximately 10-15 of the most recently published videos/Reels. It does not inherit the 3-6 uploaded-reference count or substitute a selection of popular posts for the latest videos.
- The analysis discloses the actual number and coverage of videos analyzed and any inaccessible material. If fewer than the target are available, it does not claim to have analyzed 10-15; whether a smaller set is sufficient remains a design/validation detail, with the upload fallback available.
- If Instagram profile analysis cannot be completed, kembar explains the limitation and offers the reference-upload route. The creator can continue with 3-6 uploaded reference videos and their instructions, rather than being required to make the account public or provide Instagram credentials.
- Neither route removes the need for user instructions (FR-5).

#### FR-5: Instruction-scoped reference use

When creating a style, the creator provides instructions alongside either reference route to describe the desired edit and which reference traits to follow. Instructions may select only a particular aspect, such as captions, instead of requesting the entire reference style. Once the named style has been approved and saved, the creator can reuse it without resubmitting its references or repeating its original instructions; additional instructions for a new video are optional.

**Consequences (testable):**
- Both reference routes allow the creator to supply editing instructions.
- When the creator requests captions only, reference-driven styling changes are restricted to captions; the reference does not implicitly authorize copying its music, transitions, or other unrelated traits.
- A username or set of examples alone is not treated as a complete editing brief; behavior when instructions are missing or ambiguous still needs definition.

#### FR-6: Conversational visual and audio revisions

The creator can request changes to edited visuals and audio by prompting the AI in casual, natural language, as if talking to a human video editor. The experience must not require technical command syntax to express a revision.

**Consequences (testable):**
- The creator can submit visual and audio change requests through the conversation rather than having to operate a manual timeline.
- A supported, sufficiently specific instruction produces a revised edit reflecting the requested change.
- When timing, intent, or scope is unclear, clarification behavior must be defined before implementation; the PRD does not silently assume unlimited autonomous changes.

### 4.2 Cutting, stage approvals, and reusable learning

#### FR-7: Initial video and gap cutting

The AI begins the editing workflow by cutting the source video and gaps before the styling/editing stage. The owner explicitly chose the existing ai-video-editor-cooked cutting behavior in this repository as the baseline rather than requesting a newly invented cutting policy. The baseline is sourced from `plugins/ai-editor/skills/cut/` and its current behavior, with a readable behavioral summary and revision provenance maintained in the addendum. This decision adopts cutting behavior only, not a requirement for local terminal operation or every unrelated feature of the local app. Cutting remains subject to kembar's stage-result approval in FR-8; no destructive replacement of source footage is authorized.

**Consequences (testable):**
- The default cut tightens silence and removes abandoned starts, failed retakes, genuine hesitation fillers, and production-talk interruptions while preserving meaningful speech and purposeful pacing.
- Among repeated takes, the last complete take normally survives; an incomplete final retry does not displace a usable complete take.
- Deliberate repetition, unique details, names/numbers, and setup/payoff context are preserved; uncertainty is not sufficient reason to remove content.
- Content-shortening beyond cleanup is off by default unless requested or enabled by an approved saved preference.
- The cut review explains removals and allows the creator to request restoration of removed words or pauses through conversation. Restored material and approved corrections survive subsequent cut rebuilds.
- The opening hook and body remain coherent; trailing alternate hooks are not mistakenly kept as repeated endings or used to displace the initial valid hook. Multiple finished variants are not added to the single-output MVP by this baseline adoption.
- Kembar does not inherit the local skill's optional skip-wait path: FR-8 still requires cut approval before styling.

#### FR-8: User approval throughout the workflow

The creator's approval is required at every stage described by the owner: cutting, editing and feedback, and style-learning analysis. The owner confirmed that the AI performs a stage and presents its result for approval or revision before advancing. Approval gates control progression, rather than requiring permission before every computation. The AI must not treat silence as approval.

**Consequences (testable):**
- The AI presents the cut for review and does not begin styling until the creator approves the cut.
- A revision request keeps the project at its current stage; the revised result is presented for approval again.
- The AI does not begin post-edit style-learning analysis until the creator approves the edited result.
- The AI presents the learning result for approval before applying persistent preference changes.
- Missing approval does not advance the workflow. How the UI or conversation records an unambiguous approval and how errors, cancellation, or reopening an approved stage behave remain to be defined.

#### FR-9: Post-edit analysis for style learning

Once the creator approves the edit, kembar analyzes requested style changes to identify learning for future edits. The owner confirmed that a correction such as lowering overly loud music is intended as a preference for subsequent videos, not only a one-video fix. The system presents this reusable learning for approval under FR-8 before persisting it. This does not imply that every content-specific replacement is a permanent style preference.

**Consequences (testable):**
- The workflow includes an explicit post-edit analysis of requested style changes after the creator approves the edit.
- Potential learning can originate from the creator's conversational corrections to visuals and audio.
- If the creator approves learning from a music-volume correction, the saved preference informs subsequent video edits without requiring the creator to repeat that preference.
- Learning results are presented for approval before persistent preference changes are applied. Saved preferences belong to the named style selected for the video (FR-15), not a silently shared global preference. How users inspect or undo saved preferences remains to be defined. Conflicting new requests use FR-10.

#### FR-10: Ask before saving a changed preference

When a new editing request differs from a saved preference, kembar must ask the creator whether the change should also be saved as a preference for subsequent videos. A request for the current video does not, by itself, authorize replacing a persistent preference. Final export approval and approval to save a changed preference are distinct decisions.

**Consequences (testable):**
- If saved music preference is quiet music and a new instruction requests more prominent music, kembar asks whether that change should apply to future videos.
- If the creator approves saving, the changed preference is recorded through the approved learning flow and informs subsequent videos.
- If the creator declines saving, the current-video request does not overwrite the saved preference.
- If the creator has not answered, no persistent preference is changed. Exact timing of the question within the approval workflow remains a UX detail; save approval must precede the persistent change.

### 4.3 Core editing capabilities and delivery

#### FR-11: Retain existing core editing behavior

The owner confirmed retaining all existing cooked. behaviors for captions, visual selection, music, sound effects, and reference-style matching. Together with the separately adopted cutting baseline in FR-7, these capabilities form the existing editing behavior to preserve, rather than replacing them with a reduced placeholder editor.

**Consequences (testable):**
- Captions, visual selection, music, sound effects, and style matching remain available in the early-access AI editing workflow, subject to the creator's instructions and selected reference traits.
- A request to follow only one reference trait does not implicitly enable all the other traits; FR-5 still applies.
- Existing behavior is sourced from this repository's editing pipeline, not an assumed promise of exact reference duplication or support for every external media service.
- This decision preserves the named editing capabilities, not every local workflow or tool. It does not add autoclip, product-video generation, a mandatory manual timeline, local setup, or unrelated formats to early access.

#### FR-12: Portrait MP4 delivery up to FHD

The creator can download one finished video as an MP4 in 9:16 portrait orientation, with maximum resolution corresponding to portrait FHD, 1080 x 1920. Other aspect ratios, other output containers, and output above FHD are outside early access.

**Consequences (testable):**
- The completed workflow provides a downloadable `.mp4` file containing the approved video result.
- The output aspect ratio is 9:16, and neither output dimension exceeds the corresponding 1080 x 1920 portrait-FHD dimension.
- The maximum output quality is available as 1080 x 1920; default quality selection, any lower-resolution options, codec/frame-rate details, and low-resolution-source handling remain to be specified without implying that source quality can be recreated.
- These are delivery constraints, not an approved restriction on raw-footage input size or resolution.

#### FR-13: English and Indonesian interaction and captions

The early-access workflow supports English and Indonesian for conversational editing instructions and captions, as confirmed by the owner in response to the interaction/caption-language question.

**Consequences (testable):**
- The creator can give editing and revision instructions in English or Indonesian without using technical command syntax.
- Caption generation and correction support English and Indonesian speech.
- Automatic language detection, mixed-language speech, caption translation, and complete interface localization are not defined by this decision and must not be silently added as requirements.

#### FR-14: Single raw-footage file, up to 2 GB

The creator supplies one raw-footage file for each video-editing workflow during early access. The owner delegated the maximum file-size decision; the selected early-access limit is 2 GB per raw-footage file, defined as 2,000,000,000 bytes (decimal GB). This is a deliberate initial product boundary for bounded hosted upload/storage exposure, not a benchmark-derived processing guarantee or an existing engine-wide limit. It does not introduce a per-video duration cap. Multi-take file joining and multi-file footage assembly are outside early access. Uploaded reference videos remain a separate input serving style analysis, not additional footage to assemble into the output; their file-size and aggregate limits remain unspecified.

**Consequences (testable):**
- A video-editing workflow accepts one raw-footage file and clearly distinguishes it from reference-video uploads.
- The upload experience states the 2 GB raw-footage limit before submission. A supported valid file of exactly 2,000,000,000 bytes is within the size limit; a file above that size is rejected with an explanation and an option to choose a smaller file. Passing the size check does not bypass format or media-integrity validation.
- The size limit is enforced by the service as well as surfaced in the browser; bypassing a browser check does not permit oversized footage to be accepted for processing.
- Rejecting an oversized file does not overwrite an existing project, start an editing job, or consume the account's final-render allowance. The user can retry with a compliant file.
- Providing 3-6 reference videos does not count as submitting multiple raw-footage files.
- A multiple-footage-file submission is not silently split into jobs or joined into a single output; the creator is told that the workflow requires one footage file.
- The single-file boundary does not ban contextual visuals, music, or sound effects used by the approved editing capabilities.

### 4.4 Named-style creation, selection, and reuse

#### FR-15: Named, selectable styles

Every saved editing style has a name. The creator can maintain multiple named styles and choose which style should guide a video's edit. Reusable preferences are associated with the selected style rather than being unconditionally applied to every video.

**Consequences (testable):**
- Saved styles have names and can be distinguished when the creator selects a style for a video.
- Editing uses the selected style alongside the creator's current-video instructions and approved reference scope.
- If a creator has styles A and B, approved learning from an edit using style A updates style A; it does not silently change style B.
- Selecting style B for a subsequent video uses style B's preferences rather than automatically carrying over changes learned only for style A.
- The save-change question in FR-10 identifies which named style will change before the creator approves saving.
- A saved style can be reused for later videos without resubmitting the original references. Instructions specific to the new video are optional; the saved style already contains the approved editing guidance.
- The creator can supply a style name or let the AI name it. Either route still belongs to the approved style-creation workflow in FR-16.
- Duplicate names, rename/delete, and changing the selected style during an active edit remain to be defined. Requiring named styles does not by itself approve any particular style-management UI.

#### FR-16: Approved named-style creation and reuse

The creator can create a style by supplying references through FR-4 and instructions through FR-5. The AI analyzes the references and instructions and presents the resulting style for review. The creator can request corrections or approve the analysis; the named style is saved only after approval. Its name can be chosen by the creator or generated by the AI. For later videos, the creator selects the saved style and may add video-specific instructions without uploading references again.

**Consequences (testable):**
- Both the Instagram route and the uploaded-reference route can produce a reviewable style-analysis result before it is saved for reuse.
- The creator can revise the proposed style before approval, rather than receiving an unreviewed permanent style.
- Saving a style requires an approved analysis and a name; creator-provided and AI-generated names are supported.
- A subsequent video can use the saved style without a new reference submission or a repeated style-creation process.
- Reusing a style does not imply that Instagram is reanalyzed automatically. Refreshing references or updating an existing style from new examples remains unspecified.

### 4.5 Access, project capacity, and final-render entitlement

#### FR-17: Waitlist-restricted early access

Early access is limited to people who joined the waitlist through the kembar landing page. Being a member of the public generally is not sufficient eligibility. This establishes eligibility, not a particular authentication method or a promise that all waitlist members receive access simultaneously.

**Consequences (testable):**
- Hosted editing access is restricted to eligible kembar waitlist participants; it is not an unrestricted public editing service during early access.
- Eligibility is based on the actual landing-page waitlist records, not a self-declared claim of having joined.
- The owner confirmed passwordless login through a sign-in link sent to the email registered on the waitlist (FR-20).
- Invitation versus immediate access, synchronization with the production waitlist, and treatment of newly joined participants must be defined before implementing the access gate.
- Waitlist membership establishes early-access eligibility, not proof of payment. The previously confirmed paid-access direction remains in FR-21; a specific waitlist or payment-provider integration is not selected.

#### FR-18: One-project allowance for waitlist early access

The owner revised the waitlist early-access allowance to a maximum of one saved video project per user, with one successful master/final render per account for the entire early-access period (FR-22). This replaces the earlier three-project allowance. Paid expansion is not part of this revised early-access entitlement; any higher-capacity offer requires a separate product decision. The project can be reopened and revised, and retains the source footage and editing context needed to continue the work, including the conversation/instructions and edited result. One saved project is a concurrent storage limit; deleting and replacing it does not reset the account's single final-render allowance. The earlier paid-access direction remains in effect because the owner changed capacity, not explicitly payment status.

**Consequences (testable):**
- Each eligible waitlist user may have at most one saved video project during early access; the limit is not shared across all users.
- A saved project can be reopened to review and revise its video through the conversational workflow; access is not restricted to downloading its last export.
- Source footage, reference inputs, previews/revisions, and exports belonging to the same project do not consume separate project slots. This does not establish unlimited revision storage or unlimited media byte size.
- When the saved-project slot is occupied, the creator must delete that project before creating a new one. Kembar does not silently create a second saved project, evict the existing project, or overwrite it. Payment does not bypass this revised early-access limit without a separately approved offer.
- Once a project is successfully deleted, its slot is available for a new project. A failed deletion must not be reported as freeing a slot.
- Freeing the project slot does not by itself replenish render usage. Storage capacity and render usage are separate limits.
- This allowance does not define a retention period, byte-size quota, style-count cap, or deletion/recovery behavior. The exact point at which a newly created or interrupted project occupies a slot remains to be specified.

#### FR-19: User-directed project deletion to free capacity

The creator can delete their saved video project to make room for a new one. Deletion is an explicit user action, not automatic quota cleanup. [ASSUMPTION: deletion safety pending owner confirmation] The application identifies the project and asks for confirmation before deleting it; separately saved named styles survive video-project deletion.

**Consequences (testable):**
- When the user's single project slot is occupied, kembar explains the limit and allows the creator to delete that project before creating another.
- Cancelling deletion leaves the project and quota unchanged.
- Successful deletion removes that project from the creator's active project list and frees one slot; failed deletion leaves a clear failure state without claiming success.
- Under the proposed deletion-safety assumption, deleting a project preserves separately saved named styles. Effects on shared reference assets and approved learning must be specified before deletion behavior is finalized.
- Immediate versus delayed physical media erasure, retention windows, export-before-delete prompts, and whether deletion can be undone remain open. Freeing a project slot is not a claim that all backups have been physically erased immediately.

#### FR-20: Passwordless login using the waitlist email

The creator signs in through a link delivered to the email address registered on the kembar waitlist, without creating a password. The link verifies access to that mailbox; merely knowing an eligible email address is not authentication.

**Consequences (testable):**
- An eligible participant can request a sign-in link sent to their waitlist email and use it to establish a session without a password.
- Requesting a link or entering an email alone does not grant access to that person's projects or styles.
- Invalid or expired links do not establish a session; the creator can request a new link.
- Link expiry duration, reuse policy, session lifetime, sign-out, rate limiting, and recovery behavior need explicit security requirements before implementation. An authentication vendor is not selected here.
- Authenticated identity, early-access eligibility, and any applicable commercial entitlement are distinct checks; successful login alone does not imply a purchase.

#### FR-21: Paid, limited waitlist access; package terms unresolved

The latest owner decision provides waitlist participants with a maximum of one saved project and one successful master/final render per account for the entire early-access period. The earlier paid early-access direction and intent to offer a waitlist concession remain recorded; the latest change specifies capacity and does not explicitly authorize free access. Price, billing model, and concession terms remain unresolved.

Previous references to three base projects and paid capacity expansion are superseded for this early-access scope. No higher-capacity early-access package, unlimited rendering, subscription, free trial, or discount amount is approved. The form and duration of any waitlist concession also remain undecided.

**Consequences (testable):**
- Early access is restricted to eligible waitlist participants with the one-project allowance in FR-18 and one successful final/master render per account for all of early access under FR-22. The final-render allowance does not reset per project or month.
- The paid package's price, billing mechanism, and concession must be resolved before payment activation or commercial publication. The one-project and one-master-per-account entitlement is already defined; no free tier is inferred from the capacity change.
- Before payment, the offer must identify the applicable price, concession, included usage, and any renewal conditions that apply to the eventual billing model.
- Failed-render charging behavior must remain consistent with the existing failed-render-no-charge guardrail. The billing model and failure accounting must be resolved together rather than assuming a credit system.
- Payment-provider choice, checkout behavior, activation timing, payment failures, cancellation/refunds, and the concession's treatment on renewal remain open. No hosted launch should collect payments against undefined terms.
- Project storage and render usage are distinct: deleting the saved project frees storage capacity but does not implicitly refund or reset rendering allowance.
- Entitlement expiry or payment failure, if applicable, requires an explicit policy for access to existing work. No automatic deletion or retroactive loss of saved work is authorized.

#### FR-22: One final/master render per account throughout early access

The owner confirmed one master/final render per account for the entire early-access period. Combined with the existing failed-render-no-charge guardrail, this allows one successful final render, not just one attempt. It is an account-level allowance, not a per-project or recurring monthly allowance. Preview generation and editing revisions are distinct from final rendering. Final rendering uses the creator-approved edit and produces the MP4 delivery defined in FR-12.

**Consequences (testable):**
- Each account can consume at most one successful final/master render during early access, across all of its projects and revisions. There is no automatic project-based or periodic reset.
- Preview generation and conversational revisions do not consume the single final/master allowance. This distinction does not authorize unlimited preview compute or unlimited revisions.
- A failed final render does not consume the allowance, consistent with the existing failed-render-no-charge guardrail; the creator can retry the failed operation without losing the one successful final output.
- Downloading an already-generated master file does not perform another render and must not be counted as another final-render operation.
- Deleting or replacing a project does not grant a new final render; consumption remains recorded at the account level even if the project is deleted.
- Reopening a project for review and revision remains supported, but rendering a changed master after a successful final render is unavailable under this early-access entitlement. The application explains the exhausted allowance before attempting another master render; no paid top-up or exception is implied.
- Duplicate or concurrent final-render requests must not produce multiple successful master outputs against the single account allowance. The implementation must enforce account-level entitlement consistently rather than relying only on a disabled button.
- Before the creator authorizes the final master, kembar clearly states that successful rendering consumes the account's only final-render allowance for early access, that a revised master will not be included afterward, and that project deletion does not reset it.

## 5. Documented Product Guardrails

These commitments were recorded during landing development and must be reconciled with explicit application behavior before launch:

| Guardrail | Definition still required |
|---|---|
| No watermark | Which export surfaces and access conditions are covered. |
| No per-video duration cap | Raw footage has a disclosed 2 GB file-size limit, not a duration limit. Processing budgets and other quotas must be disclosed without implying arbitrary-duration processing is already validated. |
| Control over automatic choices | Which choices can be disabled, when they can be changed, and how manual corrections survive regeneration. |
| Failed render costs nothing | What counts as failure, what usage can be charged, and how retries or billing adjustments are handled. |
| User approval | The AI presents each stage's result for approval before advancing: cut before styling, edited result before learning analysis, and learning result before saving preferences. Approval interaction and recovery behavior still need definition. |

Reference-style learning concerns abstract editing traits, not permission to copy another creator's footage, voice, identity, or branding.

Source: `_bmad-output/specs/spec-landing-page-waitlist/SPEC.md` and its decision log. These guardrails are not claims that a hosted billing or approval system already exists.

## 6. Early-Access Scope

The core segment, editing workflow, delivery, named-style learning scope, and early-access account allowances are recorded in this draft. Instagram analysis has a working target of approximately 10-15 latest videos/Reels. Raw footage is limited to one file up to 2 GB. Supported media formats/codecs, reference-upload limits, and processing budgets remain boundaries to resolve; retrieval completeness and handling accounts with fewer videos require design and validation. Approval interaction details, style-management details, and technical vendor choices do not reopen the confirmed workflow.

Product-video and creator-teardown were removed from the landing page to focus its audience. That decision does not, by itself, exclude reference-style analysis from the application. Likewise, accounts and payments being out of scope for the landing project does not exclude them from the hosted application.

Existing local features are implementation candidates, not automatic MVP requirements. No hosting stack, provider, pricing model, or release date is selected by this PRD.

### 6.1 Included

The owner requires the basic AI editing workflow to function end to end inside kembar during early access. Early access is not merely a landing page, a nonfunctional demo, or an upload form awaiting a future editor. In the context of the confirmed requirements, this means the creator can supply one raw-footage file, instructions, and references; select a named style; obtain and approve a cut; receive and revise the visual/audio edit conversationally; approve the finished result; and approve reusable learning for that style. Existing caption, visual-selection, music, sound-effect, and style-matching behavior is retained. The intended outcome remains one downloadable 9:16 MP4 video, up to portrait FHD (1080 x 1920), with English and Indonesian instructions and captions supported.

The reference-upload path must allow this workflow to continue when Instagram analysis is unavailable. Early access remains paid and restricted to participants who joined the kembar landing-page waitlist; login uses a sign-in link sent to the waitlist email. Each user can save one reopenable and revisable video project and has one successful master/final render per account for the entire early-access period, excluding previews and revisions. They must delete the existing project before creating another; deletion does not reset the final-render allowance. A changed master cannot be rendered after that allowance is consumed, though an existing master can be downloaded again while available. The previous three-project and paid-expansion model no longer defines early-access capacity. Pricing and concession terms, entitlement lifecycle, invitation/rollout mechanics, authentication security parameters, project-slot lifecycle, media-erasure/recovery rules, input and processing limits, delivery-quality defaults, and operational readiness criteria still require definition.

### 6.2 Deferred and non-goals

- **Autoclip:** automatic selection/extraction of multiple clips from longer footage is deferred to a later release, not part of early access. This does not exclude the ordinary cutting and gap removal required to produce the single finished video in FR-7.
- **Other delivery modes:** non-9:16 aspect ratios, non-MP4 output, and output above portrait FHD are outside early access. Retaining the editing baseline does not override these explicit output constraints.
- **Multiple raw-footage files:** joining or assembling multiple footage files is outside early access. The supported 3-6 reference uploads are not raw footage for assembly.
- Other capabilities of the local engine do not enter early access solely because they already exist. This decision does not select or exclude unnamed future features.

## 7. Success and Acceptance Evidence

The owner's qualitative success criterion is that the finished edit matches the user's wishes and supplied references. The creator confirms satisfaction through edit approval before final rendering. Numerical quality thresholds and an acceptable correction-effort target have not been agreed; do not invent a style-match percentage or a completion-time promise.

[ASSUMPTION: proposed measurement definitions pending owner validation] The following are proposed measurement definitions for validation, not approved numerical targets or evidence that the app already meets them:

- **SM-1: Approved-result delivery.** Of eligible accounts that submit valid footage and start editing, measure how many approve an edit and successfully receive their master. Record abandonment and failure stages separately. Validates UJ-2, FR-3, FR-8, FR-12, and FR-22.
- **SM-2: Correction effort.** Record revision rounds and creator-reported satisfaction with requested visual/audio traits before master approval. Fewer revisions is not automatically better if the result is wrong. Validates FR-2, FR-3, FR-5, and FR-6.
- **SM-3: Approved-learning reuse.** Verify that approved changes affect only the selected named style, and that reuse applies those preferences without asking for the original references again. Under the single-master early-access allowance, reuse can be assessed through later previews rather than assuming repeat final exports. Validates FR-9, FR-10, FR-15, and FR-16.
- **SM-C1: Approval and quota violations.** Record unauthorized stage progression, unapproved preference writes, successful duplicate masters, and failed renders consuming the final allowance. These must not be traded for faster completion or higher throughput. Counterbalances SM-1 and SM-2; validates FR-8, FR-10, FR-18, and FR-22.
- **SM-C2: Cost and quality pressure.** Measure preview/analysis processing cost alongside creator satisfaction; do not silently shrink the agreed recent-video/Reels analysis set, remove meaningful speech, or add a duration cap to improve cost metrics without resolving the documented requirements.

Before hosted release, verification must demonstrate the confirmed journeys and requirement consequences, including saved-project reopening, reference-upload fallback, stage approvals, style-scoped learning, final-output format, successful-render accounting, and the non-resetting account allowance. Owner acceptance thresholds, input/compute budgets, and operational failure/recovery expectations remain open launch conditions.

The previous concierge plan and landing conversion target are validation plans, not recorded successful outcomes. The checked-in concierge tracking file contains sample entries, not evidence of paying customers. Research pricing suggestions are not approved kembar prices.

## 8. Open Items and Handoff Conditions

This register distinguishes decisions that affect product behavior from technical/design choices and commercial launch conditions. The PRD remains draft until the product-boundary decisions are resolved and a final reconciliation/reviewer pass is completed.

### 8.1 Product boundaries requiring owner decisions

- **Input and processing boundary (Q5):** The raw-footage size limit is now 2 GB per file, chosen under owner delegation. Define supported formats/codecs, reference-upload file/aggregate limits, processing budgets, and preview/revision budgets. These must remain consistent with the retained no-per-video-duration-cap promise; no completion-time guarantee is selected.

### 8.2 Design and architecture details

The following do not change the agreed one-file, one-project, one-final-master scope. They need explicit designs before their affected features are implemented: approval recording and stale-result handling; project-slot reservation/recovery; disclosure of actual Instagram analysis coverage and handling fewer than the target videos; interruption/retry behavior; style identity and duplicate-name handling; persistent-learning inspection/undo; account isolation; email-link security parameters; and race-safe final-render accounting. Any proposed deletion-safety behavior remains labeled as an assumption.

### 8.3 Commercial and launch conditions

Price, billing mechanism, waitlist concession, payment/refund handling, media retention/deletion, shared-reference assets, third-party processing disclosures, and release-evidence thresholds remain open. No price, provider, retention period, or numerical performance target has been selected. These are conditions for the relevant implementation or launch gate, not permission to invent terms.

### 8.4 Decision register

| Item | Status and controlling requirements | Remaining work |
|---|---|---|
| Q1: Core session | Captured in [UJ-1 to UJ-3](#23-captured-user-journeys). | Screen design and observed-customer validation. |
| Q2: Input/output unit | Resolved: FR-1 and FR-14. | Preview/revision budgets remain under Q5. |
| Q3: Style references | Scope captured in FR-4 to FR-5: approximately 10-15 latest Instagram videos/Reels, or 3-6 uploaded examples; approved style reuse under FR-16. No minimum account size is implied. | Retrieval completeness, fewer available videos, and changing-profile handling; see section 8.2. |
| Q4: Review/control | Stage approval and conversational revisions captured in FR-2, FR-6, and FR-8. | Ambiguous feedback, preservation of unrelated edits, approval/recovery interactions, and whether additional direct controls are needed. No manual timeline is assumed. |
| Q5: Input/delivery | FR-11 to FR-14 define retained editing, languages, output, and 2 GB raw footage. | Input formats/codecs/resolution, reference-file/aggregate limits, processing budgets, output quality defaults/frame rate/codec, mixed-language handling, and completion expectations. |
| Q6: Access/commercial | FR-17, FR-20 to FR-22 define waitlist access, email-link login, paid direction, and one successful master per account throughout early access. | Admission rollout, waitlist integration, authentication parameters, payment lifecycle, pricing/billing/concession; see sections 8.2-8.3. |
| Q7: Saved media | FR-18 to FR-19 define one revisable project and user-directed deletion without render reset. | Retention/recovery, shared assets, reference rights, third-party processing, and proposed deletion safeguards. |
| Q8: Release evidence | Proposed measurements and counter-metrics in [section 7](#7-success-and-acceptance-evidence). | Owner-agreed acceptance thresholds and operational evidence. |
| Q9: Learning/styles | FR-9 to FR-10 and FR-15 to FR-16 define named, reusable styles and consent before saving preferences. | Naming management, content-specific versus reusable changes, inspection/undo, and no-change learning outcomes. |
| Q10: Cutting | Existing behavior adopted in FR-7 and the [addendum](addendum.md#adopted-cutting-baseline). | Hosted review/restore design and explicit handling of future baseline changes. |

Q5's input/processing boundary remains a product-scope blocker for its affected features. Q3 now has a working count range; its retrieval/fewer-video handling still requires design and validation. Q4/Q9 contain remaining interaction and lifecycle details, while Q6/Q7/Q8 contain commercial and release conditions. Q10 is grounded in the explicitly selected cutting baseline. None may be silently answered by inheriting every local capability or by changing confirmed account quotas.

## 9. Assumptions Index

- Section 2.2: The provisional JTBD synthesizes prior planning; the owner has not yet confirmed its wording or full scope.
- FR-19: Deletion requires an explicit confirmation and preserves separately saved named styles; these safeguards are proposed rather than explicitly confirmed by the owner.
- Section 7: SM-1 to SM-C2 are proposed measurement definitions, not approved numerical targets. Thresholds must be agreed before launch.
