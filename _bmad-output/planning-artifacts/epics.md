---
status: final
stepsCompleted:
  - step-01-validate-prerequisites
  - step-02-design-epics
currentStep: step-03-create-stories
requirementsStatus: confirmed
epicStructureStatus: approved
storyStatus: all-epics-approved
completedStories:
  - 1.1
  - 1.2
  - 1.3
  - 1.4
  - 1.5
  - 1.6
  - 2.1
  - 2.2
  - 2.3
  - 3.1
  - 3.2
  - 4.1
  - 4.2
  - 4.3
  - 5.1
  - 5.2
  - 6.1
  - 6.2
completedEpics:
  - 1
  - 2
  - 3
  - 4
  - 5
  - 6
approvedEpicStructure: true
sourceSelectionConfirmed: true
created: 2026-11-20
updated: 2026-11-20
inputDocuments:
  - _bmad-output/specs/spec-ai-video-editor-cooked/SPEC.md
  - _bmad-output/planning-artifacts/prds/prd-ai-video-editor-cooked-2026-11-17/prd.md
  - _bmad-output/planning-artifacts/prds/prd-ai-video-editor-cooked-2026-11-17/addendum.md
  - _bmad-output/planning-artifacts/architecture/architecture-ai-video-editor-cooked-2026-11-19/ARCHITECTURE-SPINE.md
  - _bmad-output/planning-artifacts/ux-designs/ux-ai-video-editor-cooked-2026-11-19/DESIGN.md
  - _bmad-output/planning-artifacts/ux-designs/ux-ai-video-editor-cooked-2026-11-19/EXPERIENCE.md
  - _bmad-output/planning-artifacts/ux-designs/ux-ai-video-editor-cooked-2026-11-19/.working/review-layout.html
conversationInputs:
  - User confirmed use of all seven documents and the clarification that project/render limits must remain configurable.
  - Current early-access values remain one saved project and one successful master render per account throughout early access; no future values or reset schedule are selected.
---

# kembar - Epic Breakdown

## Overview

Requirements inventory for the hosted kembar early-access editor. The owner confirmed the seven inputs and selected C to confirm the extraction. Epic grouping is being proposed in Step 2; stories have not been created. The proposed structure and coverage are in [epics-proposal.md](epics-proposal.md) pending explicit approval before replacing the template sections below.

PRD FR-1 to FR-22 retain their source identifiers. FR-23 records the subsequently confirmed configurability requirement. NFR, AR, and UX-DR identifiers below are extraction identifiers, not pre-existing PRD IDs. Items labeled proposed or unresolved keep that status: selecting documents is not blanket approval of their assumptions, stack, visual direction, or production readiness.

### Source and decision precedence

- Latest explicit owner decisions govern product policy. Early-access defaults are one saved project and one successful final/master render per account across the entire early-access period. Older three-project/paid-expansion proposals and all-history Instagram analysis are superseded.
- Configurability changes how limits are represented and enforced; it does not change these defaults, add a paid expansion offer, or authorize periodic quota resets.
- SPEC provides CAP-1 to CAP-8; PRD carries detailed behavior and open items; the addendum supplies the adopted engine baseline; architecture supplies proposed technical contracts; DESIGN and EXPERIENCE supply draft visual and behavioral contracts.
- The layout study is illustrative. Its demo media, fictional project name/revision, 48rem breakpoint, and nonfunctional render-button example are not production data, approved browser requirements, or proof of implementation. The UX spines take precedence over the mock.
- Draft inputs exist and are sufficient for extraction. Missing final stack decisions, media limits, and commercial/retention rules remain dependencies, not silently satisfied prerequisites for development or launch.

## Requirements Inventory

### Functional Requirements

FR-1: Produce one finished video from one raw-footage file in a project. Do not join multiple raw footage files or produce a batch of shorts. Reference videos are separate analysis inputs. [PRD FR-1; CAP-2, CAP-7]

FR-2: Let creators review and request corrections to visuals and audio before considering the video finished. Conversational correction is required; a full manual timeline is not an implied early-access requirement. [PRD FR-2; CAP-4]

FR-3: Align editing with the creator's wishes and specifically requested reference traits. Creator edit approval establishes satisfaction; exact copying and an invented style-similarity score are not promised. A repeatable quality evaluation remains to be agreed. [PRD FR-3; CAP-1, CAP-4]

FR-4: Accept an Instagram username targeting approximately 10-15 latest videos/Reels by publication recency, or 3-6 uploaded reference videos. Disclose actual coverage and inaccessible material. Offer uploads when Instagram analysis cannot complete. The range is not a minimum account size; insufficient accessible videos and reference upload limits remain unresolved. [PRD FR-4; CAP-1]

FR-5: Require trait/editing instructions at style creation for either reference route. A captions-only reference request must not copy unrelated music/transitions. Saved styles can later be reused without references or repeated creation instructions; new video-specific instructions are optional. [PRD FR-5; CAP-1, CAP-4]

FR-6: Accept casual natural-language visual/audio revision requests through conversation, without technical command syntax. Produce a revised reviewable result for supported specific requests; clarify/interpret/decline behavior for ambiguous or unsupported requests must be defined. [PRD FR-6; CAP-4]

FR-7: Preserve the adopted cooked. cutting behavior: tighten silence, handle abandoned starts/failed retakes, genuine hesitation fillers and production talk, normally retain the last complete take, preserve meaning/unique details/context/deliberate repetition/hook coherence, and keep content-shortening off unless requested or enabled by an approved preference. Explain removals and support word/pause restoration that survives rebuilds. Require cut approval before styling even if the local engine supports a skip-wait path. [PRD FR-7; addendum Adopted cutting baseline; CAP-3]

FR-8: Present each stage result for explicit approval before progression. Cut approval precedes styling; edit approval precedes learning analysis; learning approval precedes persistent preference changes. Revision requests remain in the current review stage. Silence and stale approvals must not authorize a changed result. The interface and recovery policy for approvals remain to be specified. [PRD FR-8; CAP-5]

FR-9: After edit approval, analyze requested style corrections for reusable learning and present the proposed changes. Save approved learning only to the selected named style, so subsequent edits can apply it without repeated instructions. Content-specific replacements are not automatically permanent preferences. [PRD FR-9; CAP-6]

FR-10: Ask whether a change that differs from a saved preference should also be saved for future videos. Applying a current-project change or approving a final video is not approval to overwrite the saved style. A declined or unanswered save leaves persistent preferences unchanged. [PRD FR-10; CAP-6]

FR-11: Retain existing cooked. caption, visual-selection, music, sound-effect, and reference-style matching behavior alongside cutting, subject to instructions and selected traits. This adopts the named editing capabilities, not every local plugin, setup requirement, cloud route, or product-video/autoclip workflow. [PRD FR-11; CAP-4]

FR-12: Deliver the approved final video as a downloadable 9:16 MP4, at up to portrait FHD 1080 x 1920, with 1080 x 1920 available as the maximum quality. Output codec/frame rate, lower-quality options and low-resolution-source handling remain open. Re-downloading an available master must not initiate another render. [PRD FR-12, FR-22; CAP-7]

FR-13: Support English and Indonesian conversational editing/revision instructions and speech caption generation/correction. Automatic detection, mixed-language handling, translation and full interface localization are not implicitly required. [PRD FR-13; CAP-4]

FR-14: Accept one valid raw-footage file up to exactly 2,000,000,000 bytes (decimal 2 GB), with disclosure before upload and service-side enforcement. Reject oversized, invalid, or multiple raw files without overwriting existing data, starting editing, or consuming master allowance; allow correction/retry. Reference uploads and authorized editing assets are distinct. This is a file-size limit, not a duration cap or proven resource envelope. [PRD FR-14; CAP-2]

FR-15: Provide multiple named styles selectable for a video. The creator or AI may supply the name. Reuse does not require resubmitting original references. Learning on style A must not silently change style B. Naming conflicts and rename/delete or changing style during an edit remain open. [PRD FR-15; CAP-1, CAP-6]

FR-16: Create a style through references plus instructions, AI analysis, creator review/revision, explicit analysis approval, and named saving. Unapproved style analysis is a proposal, not a reusable style. Reuse does not imply automatic Instagram reanalysis; refreshing references is unspecified. [PRD FR-16; CAP-1]

FR-17: Restrict early-access editing to actual participants of the kembar landing-page waitlist. A self-declared waitlist email is insufficient. Waitlist membership, authenticated identity and commercial access are distinct; immediate versus invitation-based admission and source synchronization remain open. [PRD FR-17; CAP-8]

FR-18: Under the current early-access policy, allow one saved project per account, reopenable for review/revision with footage, conversation/instructions and edit context retained. Artifacts/revisions within it do not count as extra projects. At the effective project limit, delete the existing project before another is created; no automatic eviction or overwrite. A failed deletion does not free capacity. The limit must support FR-23 rather than hard-coded single-project assumptions. [PRD FR-18; CAP-8; latest owner clarification]

FR-19: Let the creator explicitly delete saved project work to free a slot; cancellation/failure leaves the project/capacity intact. Never reset account render usage through project deletion. Deletion confirmation and preservation of separately saved styles are proposed safeguards; master availability, source-asset effects, recovery and physical-erasure timing remain unresolved. [PRD FR-19; CAP-8]

FR-20: Sign in without a password using a link sent to the registered waitlist email. Merely entering/knowing an email or requesting a link does not establish a session. Invalid/expired links do not authenticate; creators may request a fresh link. Security/session and recovery parameters remain to be defined. [PRD FR-20; CAP-8]

FR-21: Provide paid early access for eligible waitlist participants, with a waitlist concession whose form/value/duration is undecided. Do not invent a free tier, subscription, discount, price or higher-capacity package. Before payment activation/publication, resolve the offer, included usage, any renewal conditions, verified grant lifecycle and refund/failure rules. [PRD FR-21; CAP-8]

FR-22: Under the current early-access policy, allow one successful final/master render per account across all projects for the entire early-access period, without project/monthly resets. Disclose the consequence before final confirmation and render the approved revision. Preview/revision processing and repeat download do not consume that allowance; failed final rendering neither consumes it nor incurs a render charge. Reject duplicate/concurrent successful masters, explain exhausted allowance, and preserve preview/revision access after usage. No second revised master or top-up is included under current policy. Future values follow FR-23. [PRD FR-22; CAP-7]

FR-23: Keep project capacity and render allowance independently configurable as product policies rather than constants scattered through application/worker/UI code. Maintain usage separately so changing limits does not erase consumption history. Service enforcement and visible allowances must use the same effective policy. Current defaults remain one saved project and one successful master per account throughout early access. Future values, affected accounts, effective dates, reset semantics and treatment of already-over-limit work require explicit decisions; no new admin console, public tier or upgrade offer is implied. [Latest conversation clarification, explicitly included by the owner during source confirmation]

### NonFunctional Requirements

The PRD has no separately numbered NFR catalogue. The following are extracted quality constraints from the PRD, proposed architecture and draft UX, with qualifications preserved.

NFR-1: Enforce account-level privacy and authorization for projects, styles, media and commands. Verify identity, eligibility, resource ownership and relevant paid access separately; entering an email, worker result or checkout redirect must not independently grant access. [PRD FR-17, FR-20 to FR-21; AD-5]

NFR-2: Validate raw-footage size and media server-side through the complete upload path, including the inclusive 2,000,000,000-byte boundary. Failed or rejected uploads must preserve existing project data and master allowance; rejected/abandoned partials need cleanup. Reference limits remain a separate prerequisite. [PRD FR-14; AD-6]

NFR-3: Enforce effective project and master-render limits under concurrent requests and retried commands; neither UI checks alone nor project deletion may bypass quota. Reserve/release/publish consistently and preserve account usage under policy changes. [PRD FR-18, FR-22; FR-23; AD-4, AD-6]

NFR-4: Persist accepted workflow/job state so restart, redelivery, connection loss or worker replacement does not lose accepted work, apply stale results or double-publish. Surface pending, retrying, terminal and successful outcomes from stored state. Retry/lease/recovery bounds are unresolved production requirements. [AD-2 to AD-4, AD-9; EXPERIENCE State Patterns]

NFR-5: Preserve original footage, meaningful speech, exact approved revision identity and restored/approved cut corrections across rebuilds. Do not claim exact reference copying or bit-identical renders. [PRD FR-3, FR-7; AD-2, AD-8]

NFR-6: Require explicit stage and preference consent with traceable subject/revision scope. A stale approval or model response is not authorization. Unrelated styles and previously approved changes must not silently change. [PRD FR-8 to FR-10, FR-15; AD-2, AD-7]

NFR-7: Keep media private and routine logs free of media/transcript/prompt content and sign-in credentials. Define retention, reference rights, third-party processing, deletion/backup/provider-copy handling and completion reporting before production use of affected features. [PRD section 8.3; AD-6, AD-7, AD-9]

NFR-8: Bound per-account and global work resources, queues and retry costs using measured workloads. A 2 GB file limit is not a duration restriction or proof of processing capacity; do not silently introduce a duration cap or fabricated completion SLA to meet unmeasured budgets. [PRD guardrails, Q5; AD-6, AD-9]

NFR-9: Verify retained caption/visual/music/SFX/style/cut behavior, reference-trait alignment and output integrity in the hosted path. Obtain owner-approved evaluation criteria before release; proposed satisfaction/revision/cost metrics are not approved numeric targets or customer validation. [PRD FR-3, FR-11, section 7; architecture verification slice]

NFR-10: Verify commercial model/renderer/runtime/dependency rights and supported configurations before production processing. Existing MIT repository licensing does not establish rights to every model or rendering dependency. Do not inherit local automatic model selection or treat a pinned package as commercial clearance. [Addendum Repository and licensing boundaries; architecture Deferred]

NFR-11: Demonstrate isolated development/staging/production state, credentials and integrations; backup restoration, alert ownership, rollback and app/worker schema compatibility before launch. Recovery objectives and response targets remain to be set. [AD-9; architecture Operational launch criteria]

NFR-12: Proposed accessibility baseline: WCAG 2.2 AA, keyboard-operable core flows, visible focus, labeled fields/player/actions, nonintrusive screen-reader state announcements, caption/transcript access, zoom/reflow, reduced motion, and information independent of audio/color. Target text contrast 4.5:1 normal/3:1 large; relevant control/focus contrast 3:1. This draft UX target still requires acceptance and rendered verification. [DESIGN Colors; EXPERIENCE Accessibility Floor]

NFR-13: Qualify a reproducible isolated hosted worker across cold starts and retries on another worker without prior local caches. Record engine/model/config/schema/build provenance, immutable input/output identity and dependency/runtime versions for validation. UI text/controls must remain readable with English/Indonesian content and narrow/zoomed layouts; browser/device matrix remains open. [AD-8, AD-9; UX spines]

### Additional Requirements

AR-1: Proposed architecture is a hosted modular monolith/control plane plus asynchronous media workers with ports/adapters. It is not an existing SaaS or selected framework. No starter template, web framework, database, queue, object store, identity/payment/AI provider or worker host has been chosen; resolve through explicit technical choices and workload evidence before stack-dependent implementation. [Architecture Design Paradigm, Deferred]

AR-2: The hosted application owns database state, authorization, approvals, jobs and publication. Workers claim/report/submit through a private interface and cannot directly publish workflow, style, entitlement or master state. Queue messages signal work; object storage stores content rather than becoming a second workflow authority. [AD-1, AD-3, Consistency Conventions]

AR-3: Use immutable revisions and exact-version approval checks with explicit dependencies. Recut/edit/proposal changes invalidate appropriate downstream approval. The queued/accepted-master versus new-edit boundary is inconsistent across the draft architecture wording and remains a contract decision before affected stories: never silently retarget an authorized master to a newer edit. [AD-2, AD-3; EXPERIENCE Interaction Primitives]

AR-4: Persist work and dispatch together; use logical job identity and idempotent command outcomes. Worker completion must verify current attempt, unexpired lease, typed subject generation/tombstone and input revision. Fence late, expired, superseded or deleted-subject results before they can mutate state or publish output. Standalone style analysis uses style/proposal scope rather than requiring a project. [AD-3]

AR-5: Specify retryable/terminal/cancelled categories, attempt and lease bounds, expiry/recovery, cancellation fences, fairness and per-account/global concurrency for all work classes. Exhaustion is terminal; release unconsumed render reservations only after invalidating stale authority. [AD-3, AD-4, AD-9]

AR-6: Render reservation belongs to account/program and is independent of project lifetime. Authorize the approved input before reserving/dispatching. Validate durable private candidate output before one atomic registration/consumption. Repeated commands return the existing job/outcome; other active-master requests do not create another queued master. Model this against configurable limits while preserving current one-master behavior. [AD-4; FR-23]

AR-7: Define versioned request/result contracts and complete per-stage artifact roles/schema/validation before independently implementing app/worker units. Include owner, typed subject/generation, operation/artifact kind, immutable input and output revision/checksums, parent revision, attempt, engine/model/config/build provenance and structured outcome. Distinguish candidates, previews, reviewable revisions and registered masters. [AD-3, AD-8]

AR-8: Introduce a single authoritative effective-policy model for project capacity and master allowance, separate from usage records. Browser, API and worker decisions must not disagree. Policy-version/application timing, per-account/program scope, and downgrade behavior are to be designed before changing defaults; do not automatically delete work or reset usage. No numeric policy changes or upgrade tier are approved. [Latest conversation clarification; current FR-18, FR-22]

AR-9: Use private account/purpose-scoped uploads and object authorization. Finalize only actual server-validated bytes/media, keep references separate from raw footage, and clean abandoned/rejected partials. Define per-reference/aggregate limits and resource validation before enabling the required production fallback; this is a readiness dependency, not permission to remove reference uploads from scope. [AD-6; FR-4, FR-14]

AR-10: Enforce project creation at the current configured account limit atomically. Resolve proposed slot reservation/expiry timing and cleanup of empty/interrupted creation. Serialize project deletion with project jobs, master publication and uncommitted learning; fence late results and keep account usage independent. Master availability after deletion and physical erasure remain unresolved. [AD-6; FR-18, FR-19, FR-23]

AR-11: Proposed immutable style versions require initial named-analysis approval, a pinned style for each edit, style-specific learning proposal/base version, explicit save consent and conflict detection. Recomputed/rebased proposals need re-review/re-approval; no silent last-write-wins. Define source ownership/lifetime and project-deletion effects on learning before production. [AD-7]

AR-12: Validate structured AI actions by supported type, range, selected trait, ownership and asset purpose before applying. `style_reference` is abstract-trait evidence, not permission to copy footage/audio/identity/branding into output. Raw footage and separately authorized output assets have distinct purpose. AI output cannot authorize filesystem commands, account grants or stage progression. [AD-7, AD-8]

AR-13: Adapt actual cooked. artifacts and preserve the recorded cutting baseline commit `ffca7c70a0c9e5a8a2488d08a9e6860a0d13bcd9`. Retimed transcripts, removals, style plans and render outputs need validated manifest translation from local filesystem assumptions to hosted artifacts. Do not inherit optional autoclip routing or skip-approval paths. Behavior-affecting baseline changes require explicit handling. [PRD addendum; AD-1, AD-8]

AR-14: Qualify a minimal pinned worker image containing the required Python, Node, browser, FFmpeg/ffprobe, model and system/runtime dependencies. Cold-start and retry actual cut/plan/preview/master work without a previous worker's cache or filesystem. Select transcription explicitly; evaluate dependency/model/output rights and renderer automation terms before commercial use. The current Remotion manifest pin is evidence, not a selected hosted runtime. [AD-8; architecture Deferred]

AR-15: Keep hosted development in this fork and the production landing in its separate repository/deployment. Integrate confirmed waitlist records without overwriting historical `site/` copies onto production or importing the landing's repository history. Isolate development, staging and production storage, credentials, state and provider integrations. [AD-1, AD-9; addendum Repository boundaries]

AR-16: Integrate waitlist eligibility, mailbox identity and paid grants as separate server-verified predicates. Deduplicate external events, verify payment state and validate grant transitions. Use isolated staging test grants for technical verification; do not activate production payment/admission against undecided price, concession, refund or session terms. [AD-5; FR-17, FR-20, FR-21]

AR-17: Record persisted queue/progress/outcome and render-usage transitions without personal media/prompts/credentials in ordinary logs. Provide orphan/expired-work reconciliation, cleanup, backup/restore, alert ownership, schema-safe rollout/rollback and interrupted-job recovery with agreed operating targets before release. [AD-3, AD-9]

AR-18: Verification must demonstrate the actual hosted 2 GB boundary and rejection above it, supported/unsupported media, uploaded-reference fallback, English/Indonesian editing, restored cuts, baseline caption/visual/music/SFX/style parity, stale approvals, consented style scope, cold-worker retry, duplicate/concurrent render protection, failure without quota/charge, and deletion without usage reset. Record measured resource/cost evidence before fixing production platform/budget settings; no spike has been run by this requirements extraction. [Architecture First hosted verification slice; PRD Success and Acceptance Evidence]

### UX Design Requirements

UX-DR1: Use supplied kembar mark/wordmark assets and brand rules: body text `kembar`, period only in the wordmark; preserve half-tile clear space, 16 px tile minimum and alternate raw frames below it; do not retype or recolor the wordmark/frames. Treat the repository brand as the draft UX input, not permission to alter the separate production landing. [DESIGN Brand & Style]

UX-DR2: Implement token-driven colors, typography, spacing and radii from DESIGN, retaining proposed status for the dark composition and additional app tokens. Brand colors are Ink `#071A24`, White `#FCFFFF`, Sky `#0593C6`, Pink `#D83995` and Pink ink `#150008`. Primary Sky actions use Ink text; inline links on Panel use white plus underline. Verify actual contrast and focus pairings. [DESIGN frontmatter, Colors]

UX-DR3: Proposed responsive workspace keeps player/review context alongside each other when space permits and stacks stage/player/review/actions at narrow widths. Keep the current revision and action visible, allow wrapped English/Indonesian text and zoom/keyboard reflow, and do not treat the mock's breakpoint as a finalized browser/device contract. [DESIGN Layout & Spacing; EXPERIENCE Responsive & Platform]

UX-DR4: Provide an Access surface distinguishing eligibility check, link requested/sent, authenticated mailbox, pending/unavailable commercial access, invalid/expired link, and denied access; offer a fresh link and an accurate available next step. [EXPERIENCE IA, Access states]

UX-DR5: Provide Saved work with loading, empty-slot and occupied-slot states, current project reopening, clear capacity and render-usage information, and creator-directed deletion/replacement. Derive displayed limits from the effective policy; do not hard-code a permanently single-project navigation model. [EXPERIENCE IA, Saved work; FR-23]

UX-DR6: Provide Styles with Instagram/upload alternatives, required requested-trait instructions, actual analyzed coverage, incomplete-analysis/upload fallback, proposed versus approved style identity, review/revision, user/AI naming and reuse without resubmitting references. [EXPERIENCE IA, UJ-1]

UX-DR7: Provide Project setup with approved-style selection, one raw footage file, optional project instructions, visible 2 GB size guidance, separate reference media identity, and upload validation/progress/interruption recovery before cutting begins. [EXPERIENCE IA, UJ-2]

UX-DR8: Provide a Project workspace that reopens stored stage/context and clearly distinguishes cut review, styled visual/audio review, learning decisions, final confirmation, processing, failed output, downloadable result and exhausted master allowance. [EXPERIENCE IA, Workspace states]

UX-DR9: Primary action component must identify the specific command and visible revision where relevant, wrap labels, expose blocking reasons, and use the DESIGN primary-action token. Production actions must work; the mock's static example is not an implementation. [Both spines Primary action]

UX-DR10: Stage header component shows active stage, result version and textual processing/review/recovery status. Refresh superseded results and require approval for the correct revision rather than silently accepting a stale action. [Both spines Stage header]

UX-DR11: Review player component has labeled play/pause, seek, mute and caption controls, a legible separate control rail/timecode, stable media sizing, appropriate source/portrait framing and no autoplay audio. Tie it to the matching cut transcript or edit revision. [Both spines Review player]

UX-DR12: Chat composer component uses a labeled multiline field and send action scoped to the visible cut/edit/style proposal. Keep feedback adjacent to the submitted request. Targeted clarification and safe handling of ambiguous scope are proposed behavior requiring confirmation; show unsupported requests honestly. [Both spines Chat composer]

UX-DR13: Upload field component uses a visible file-picker action and optional drag/drop, explicit source-versus-reference label, upfront count/size guidance, transfer status and inline recoverable errors. Support keyboard selection; do not rely on drop alone. [Both spines Upload field]

UX-DR14: Style summary component shows proposed/saved name, requested traits and actual reference coverage. Separate approving a new style from consenting to change an existing style. [Both spines Style summary]

UX-DR15: Status message component associates persistent significant errors/recovery with the affected control/result and displays storage status separately from render usage. Use truthful progress, indeterminate status when needed and text rather than color alone. [Both spines Status message]

UX-DR16: Proposed confirmation dialog component identifies exact project/revision and consequence, offers cancellation, and uses distinct headings/actions for deletion versus master. Dismissal must not imply approval. Confirm dialog behavior and deletion safeguards before finalizing. [Both spines Confirmation dialog]

UX-DR17: Cut review exposes removals and status in text, supports conversational restoration/preview and preserves restorations through rebuilds; approval applies to the corrected revision before styling. Protect meaningful speech without making the user operate a full manual timeline. [PRD FR-7; EXPERIENCE UJ-2, Accessibility]

UX-DR18: Style-analysis states disclose which videos were analyzed and what was inaccessible, display the reviewable proposal, and offer uploads on Instagram failure. Do not fake complete coverage, demand an account become public, or turn a tentative 10-15 target into a mandatory minimum; smaller-set behavior remains open. [EXPERIENCE Styles states; PRD FR-4]

UX-DR19: Async workspace states preserve the last confirmed stage and restore persisted progress on reconnect. Keeping the previous preview visible during replacement and preserving unsent text are proposed behaviors; label previous versus current results and never present a disconnected action as accepted without confirmation. [EXPERIENCE Workspace processing/reconnecting]

UX-DR20: Learning review identifies the affected named style and proposed future change, supports explicit save or decline, leaves unanswered/declined preferences unchanged, and requests review again for recomputed proposals or style-version conflicts under the proposed versioning design. [EXPERIENCE Learning states, UJ-2]

UX-DR21: Master UX displays effective remaining account allowance, approved revision, final format/quality and consequences before confirmation. Distinguish queued/retrying from failure and success; repeated requests surface active work. After current allowance is consumed, explain that revised masters are unavailable while preserving preview/revision and available-master downloads. Copy must follow configurable policy rather than permanent numeric strings. [EXPERIENCE Master states; FR-22, FR-23]

UX-DR22: Deletion UX blocks replacement while pending, preserves existing work/slot on cancellation or failure, and frees storage only on success. Explain that render consumption survives deletion and warn about loss of the sole master once retention behavior is resolved. Physical erasure must not be falsely reported. [EXPERIENCE Saved work states, UJ-3]

UX-DR23: Proposed keyboard/focus behavior covers sign-in, file picker, player, chat, review, stage approval, confirmation and download. Follow logical tab order, retain visible focus, move focus into dialogs, support Escape dismissal and restore focus to a suitable control. [EXPERIENCE Accessibility Floor]

UX-DR24: Associate labels, limits and errors with fields; label the affected stage/project when needed; announce significant job/stage changes without focus theft or every progress tick. Provide caption/transcript/timecode access and communicate essential information without audio or color dependence. [EXPERIENCE Accessibility Floor]

UX-DR25: Verify normal/large-text and control/focus contrast, reduced motion, text scaling, zoom/reflow, bright-video control legibility, wrapped long style names and English/Indonesian controls on supported widths/devices. WCAG 2.2 AA remains the proposed acceptance baseline; do not claim accessibility compliance from token-only checks. [Both spines; NFR-12]

UX-DR26: Use plain action/outcome/next-step microcopy, distinguish stage approval from persistent learning consent, and explain the limits where used. Retain Indonesian/English example intent without assuming full UI localization or adopting fictional mock data. Derive quota text from policy and remaining usage. [EXPERIENCE Voice and Tone; FR-23]

UX-DR27: Demonstrate UJ-1 style creation/reuse, UJ-2 upload/cut/styling/revision/approval/learning/master, and UJ-3 saved-project reopening/deletion without render reset with success and recovery states. The layout study illustrates only an approved-edit workspace, so other surfaces require implemented state verification rather than assuming visual mock coverage. [EXPERIENCE Key Flows; review-layout.html]

### Prerequisite and Decision Dependencies

| ID | Dependency | Consequence for planning |
| --- | --- | --- |
| DEP-1 | Actual hosted stack/runtime, provider fit, worker portability, licensing and measured costs | Architecture is draft and names no starter. Keep stack-dependent implementation conditional; plan evidence for cut/preview/master behavior rather than claiming a ready SaaS foundation. |
| DEP-2 | Supported raw/reference media, per-reference/aggregate limits, preview/revision/compute budgets | A 2 GB raw-file policy is defined, but reference size and supported codecs are not. Resolve before affected production intake. Do not remove the required fallback or add a hidden duration cap. |
| DEP-3 | Price, waitlist concession, payment/access lifecycle and invitation policy | Paid direction remains. Do not invent offers, prices, renewal schedules, admission timing or payment providers; staging test grants do not authorize unpaid production admission. |
| DEP-4 | Master/reference/style retention and physical deletion | Project deletion must preserve usage. Whether the only master survives project deletion, physical erasure/backup policy and shared-source handling must be resolved before production deletion. |
| DEP-5 | Approval conflicts and branch order | Architecture says both that a queued authorization may become invalid after a new edit and that an accepted master stays pinned. Resolve that boundary; never substitute a different edit. Order of learning versus master, saving learning without rendering and ambiguous-chat handling remain open. |
| DEP-6 | Draft UX assumptions | Dark composition, supporting tokens, responsive design, dialogs, previous-preview behavior and proposed accessibility target are draft recommendations. Selecting these documents does not approve every assumption or establish visual/browser QA. |
| DEP-7 | Future policy application | Current values remain 1 project / 1 successful master for early access. Configurability is confirmed; which accounts a future policy affects, effective dates, reductions below existing usage and migrations require explicit decisions. No automatic deletion or usage reset. |
| DEP-8 | Below-target Instagram coverage and source refresh | Approximate latest 10-15 is the working scope; accepting fewer without uploads, refresh strategy, account access and provider terms remain open. |
| DEP-9 | Quality and operational release evidence | Owner thresholds, fidelity/correction evaluation, recovery targets and deployed end-to-end behavior are not proven. Do not treat source test history or static mocks as release validation. |
| DEP-10 | Auth, grant and session security | Resolve email-link replay/expiry, session duration/rotation, logout, rate limiting, recovery and grant reversal/expiry before production access. |

### Extraction Boundaries

- Autoclip, raw-file joining, nonportrait/non-MP4 delivery, output above FHD, and implied unlimited compute remain excluded.
- Configurable policies do not add a public pricing tier, upgrade checkout, admin console or unlimited package.
- Both SPEC and the architecture have adopted companions and remain draft. This inventory adds traceable extraction IDs and the latest confirmed clarification, without editing or silently finalizing those source artifacts.
- No public current-fact research, dependency upgrade, application edit, cloud provisioning, payment activation or render was performed during extraction.

### FR Coverage Map

FR-1: Epic 6 - One finished video delivered from the single-source workflow.
FR-2: Epic 4 - Creator reviews and changes visuals/audio.
FR-3: Epic 4 - Edit matches scoped instructions and reference traits through review.
FR-4: Epic 2 - Latest Instagram reference analysis and uploaded-reference fallback.
FR-5: Epic 2 - Instructions define the traits the style is permitted to follow.
FR-6: Epic 4 - Conversational revision in the current edit context.
FR-7: Epic 3 - Adopted cut behavior with meaningful content preservation and restoration.
FR-8: Epic 3 - Stage approval contract introduced for cut and extended across Epics 4-6; style creation approval is also enforced by Epic 2.
FR-9: Epic 5 - Post-edit analysis proposes reusable learning.
FR-10: Epic 5 - Explicit consent before saving future style preferences.
FR-11: Epic 4 - Retained cooked. editing capabilities.
FR-12: Epic 6 - Approved portrait MP4 delivery up to FHD.
FR-13: Epic 4 - English/Indonesian conversational editing and captions.
FR-14: Epic 1 - One valid raw file, exact 2 GB boundary and recoverable rejection.
FR-15: Epic 2 - Named selectable styles, reuse and isolation between styles.
FR-16: Epic 2 - Analysis review/approval before a named style becomes reusable.
FR-17: Epic 1 - Actual waitlist eligibility before early-access editing.
FR-18: Epic 1 - Reopenable saved work under the configured project limit.
FR-19: Epic 1 - Explicit deletion frees storage without resetting render history.
FR-20: Epic 1 - Passwordless mailbox-verified sign-in.
FR-21: Epic 1 - Paid early-access admission with unresolved commercial terms gated.
FR-22: Epic 6 - Account-level successful render allowance, retry and quota disclosure.
FR-23: Epic 1 - Configurable project/render policy with preserved usage; enforced again by Epic 6 rendering.

## Approved Epic List

See [approved epic structure and user outcomes](epics-proposal.md). The list below retains navigation and FR ownership; story detail follows it in epic order.

### Epic 1: Enter kembar and Manage a Private Video Project
**Outcome:** Eligible creators sign in, obtain applicable paid access, upload and reopen private work, and replace it without resetting account render usage.
**FRs covered:** FR-14, FR-17, FR-18, FR-19, FR-20, FR-21, FR-23.

### Epic 2: Create, Approve and Reuse a Reference Style
**Outcome:** Creators supply references and scoped instructions, review an analysis, save a named style, and select it without resubmitting references.
**FRs covered:** FR-4, FR-5, FR-15, FR-16.

### Epic 3: Review and Approve a Meaning-Preserving Cut
**Outcome:** Creators inspect and correct a single-source cut, then approve it before styling.
**FRs covered:** FR-7, FR-8.

### Epic 4: Direct Visual and Audio Editing Through Conversation
**Outcome:** After cut approval, creators revise captions, visuals, and audio through English or Indonesian conversation and approve the edit.
**FRs covered:** FR-2, FR-3, FR-6, FR-11, FR-13.

### Epic 5: Save Approved Editing Preferences to the Selected Style
**Outcome:** Creators decide whether edit corrections become future preferences for the selected named style.
**FRs covered:** FR-9, FR-10.

### Epic 6: Receive the Approved Master with Predictable Render Usage
**Outcome:** Creators confirm the approved edit and receive one final 9:16 MP4 within the account-level allowance.
**FRs covered:** FR-1, FR-12, FR-22.

## Epic 1: Enter kembar and Manage a Private Video Project

Eligible creators can enter the hosted product, keep one private reopenable project under the current configurable policy, and replace it without resetting account render usage.
**FRs covered:** FR-14, FR-17, FR-18, FR-19, FR-20, FR-21, FR-23.

### Story 1.1: Configure and Resolve Account Entitlements

As a product operator,
I want project capacity and master-render policy to be stored as effective account/program policy,
So that early-access limits can change later without rewriting workflow code or usage history.

**Acceptance Criteria:**

**Given** the early-access defaults are one saved project and one successful master render per account for the entire early-access period
**When** the service evaluates an account's project or master action
**Then** the same effective policy is used by service enforcement, worker authorization, and the user-visible quota response
**And** the current default policy does not reset by project deletion, month change, download, preview, revision, or failed render.

**Given** an account has recorded project usage or successful master usage
**When** an effective policy value is changed for an explicitly selected population and effective date
**Then** historical usage remains unchanged and future decisions use the effective policy version
**And** the system does not automatically delete projects, reset usage, create a public tier, or grant a paid expansion unless a later product decision explicitly enables it.

**Given** a caller asks for a project/render decision without a valid account and policy context
**When** the service evaluates the request
**Then** it rejects the request without relying on a browser-only limit or a hard-coded permanent value.

**Requirements:** FR-18, FR-22, FR-23, NFR-3, AR-8.

### Story 1.2: Verify Waitlist Email Access

As an eligible waitlist creator,
I want to sign in through a link sent to my registered email,
So that I can access only my kembar account without creating a password.

**Acceptance Criteria:**

**Given** an email matches a real kembar landing-page waitlist record
**When** the creator requests a sign-in link
**Then** the service sends a link to that registered email and shows a pending verification state
**And** entering an email or requesting a link alone does not create an authenticated session.

**Given** the creator opens an unexpired, valid link for the requested account
**When** the service verifies mailbox control
**Then** it establishes an authenticated account session and evaluates waitlist eligibility separately from paid entitlement
**And** the session cannot access another account's projects, styles, media or usage.

**Given** a link is invalid or expired
**When** the creator opens it
**Then** no session is established and the creator can request a fresh link
**And** the service does not reveal private project or entitlement details.

**Requirements:** FR-17, FR-20, NFR-1, UX-DR4, UX-DR23 to UX-DR25.

### Story 1.3: Enforce Paid Early-Access Admission

As an eligible waitlist creator,
I want kembar to show whether my paid early-access access is active,
So that I understand why editing is available or blocked.

**Acceptance Criteria:**

**Given** the creator has verified mailbox identity and waitlist eligibility but no active paid entitlement
**When** the creator attempts to start hosted editing
**Then** the service blocks editing and shows the pending commercial/access state
**And** it does not invent a price, discount, concession, renewal, refund, or invitation policy.

**Given** a verified payment or controlled staging grant is received through the configured access boundary
**When** the service accepts the event
**Then** it grants editing access only to the matching eligible account and records the entitlement state
**And** duplicate or out-of-order events do not create duplicate access or widen another account's grant.

**Given** the creator is using an isolated staging environment
**When** a test grant is applied
**Then** it cannot alter production access, payment state, waitlist records, media or usage.

**Requirements:** FR-17, FR-21, NFR-1, AR-5, AR-16, UX-DR4.

### Story 1.4: Claim One Private Saved Project Slot

As an authenticated creator,
I want to create or reopen one private saved project,
So that I can continue editing the same video after leaving the editor.

**Acceptance Criteria:**

**Given** the creator has active access and their effective project capacity has an available slot
**When** they create a project
**Then** the service atomically claims one slot and returns a stable project identity
**And** a retry of the same create command returns the same project rather than creating another one.

**Given** the creator already has a project at the effective capacity
**When** they request a new project
**Then** the service explains that the existing project must be deleted first
**And** it does not silently overwrite, evict or create a second saved project.

**Given** the creator returns to the product
**When** the saved project is opened
**Then** its stored stage, instructions, source ownership and available results are restored for that account
**And** another account cannot discover or open it.

**Requirements:** FR-18, FR-23, NFR-1, NFR-3, AR-2, AR-6, UX-DR5.

### Story 1.5: Upload and Validate One Raw Footage File

As an authenticated creator,
I want to upload one valid source video to my saved project,
So that kembar can begin the editing workflow without risking my existing work.

**Acceptance Criteria:**

**Given** the creator is uploading raw footage
**When** the service receives a file at or below exactly 2,000,000,000 bytes and the configured media validation accepts it
**Then** it associates one source file with the creator's project and reports upload completion
**And** the upload is distinct from reference-video inputs and does not start a job until the project is otherwise ready.

**Given** the file exceeds 2,000,000,000 bytes, is invalid, or the creator submits multiple raw footage files
**When** the service validates the upload
**Then** it rejects the submission with a recovery action
**And** it does not replace an existing source, start an editing job, consume master usage, or claim a second project slot.

**Given** an upload is interrupted or a partial object is rejected
**When** cleanup runs
**Then** the partial object is removed or marked for safe cleanup without removing existing project data
**And** retrying the upload remains possible.

**Requirements:** FR-14, NFR-2, NFR-8, AR-6, AR-9, UX-DR7, UX-DR13.

### Story 1.6: Delete a Project Without Resetting Render Usage

As an authenticated creator,
I want to delete my saved project explicitly,
So that I can free the project slot without losing the account's render-history truth.

**Acceptance Criteria:**

**Given** the creator requests project deletion
**When** the deletion confirmation is shown
**Then** it identifies the project and explains the applicable resolved effect on source media, master availability and saved styles
**And** dismissal or cancellation leaves the project and capacity unchanged.

**Given** deletion succeeds
**When** the service completes the deletion transition
**Then** the project slot becomes available for a new project and account-level successful-master usage remains unchanged
**And** late project work cannot publish against the deleted project.

**Given** deletion fails or is interrupted
**When** the creator returns to Saved work
**Then** the existing project and slot remain visible with a recovery state
**And** no render allowance or usage record is reset.

**Requirements:** FR-18, FR-19, FR-22, NFR-3, NFR-7, AR-6, UX-DR5, UX-DR22.

## Epic 2: Create, Approve and Reuse a Reference Style

A creator supplies scoped references and instructions, reviews analysis adapted from cooked., and saves an approved named style they can reuse for a project.

**FRs covered:** FR-4, FR-5, FR-15, FR-16.

### Story 2.1: Adapt Existing Reference Analysis for a Hosted Style Draft

As a creator,
I want to give kembar an Instagram username or upload 3-6 reference videos, with instructions about the traits to study,
So that kembar can prepare a style proposal without requiring me to run the local teardown workflow.

**Acceptance Criteria:**

**Given** an eligible creator selects the Instagram route and provides a username
**When** the hosted analysis runs through the existing creator-teardown capability
**Then** it reuses the existing creator-teardown retrieval and measurement capability to analyze approximately 10-15 latest videos/Reels by publication date and records actual coverage
**And** photos, carousels, biography, and full historical archive are not implicitly included; the target is not a minimum account-size requirement.

**Given** Instagram retrieval fails or covers fewer videos than targeted
**When** analysis status is presented
**Then** kembar reports what was and was not analyzed and offers the uploaded-reference route
**And** it does not claim complete analysis or use popular-video ranking in place of latest publication order.

**Given** the creator selects the reference-upload route
**When** they provide 3-6 reference videos and editing-trait instructions
**Then** kembar stores/dispatches them as style-analysis inputs distinct from the single raw-footage file and passes compatible inputs to the existing analysis capability
**And** production upload remains gated until per-file and aggregate limits, media validation, cleanup and worker resource budgets are defined and tested.

**Given** the instructions limit learning to captions
**When** the existing analysis capability produces its result
**Then** the proposal is scoped to caption traits and does not authorize copying reference footage, audio, voice, identity or branding into output.

**Given** the local capability expects a computer's Instagram login, Claude Code, a local filesystem, or a local job queue
**When** kembar provides the hosted route
**Then** the creator uses kembar without installing or operating those local tools
**And** a hosted adapter passes account-scoped reference inputs and returns analysis artifacts without exposing local paths or relying on local browser cookies/job state.

**Existing behavior to adapt:** `creator-teardown` produces `videos.json`, transcripts, measured `style.json`, references and a review report; `profile.py` composes styles into a per-edit `style.json`. Local `fetch.py` obtains Instagram credentials from a browser profile and ranks results by views/likes. Kembar requires a hosted access mechanism, latest-publication order, account-scoped media, background execution, creator review and a reusable named-style record. This story covers reference intake and reuse/adaptation of existing analysis; it does not imply the local authentication, queue or files already provide the hosted flow. The exact Instagram provider/access mechanism remains an architecture/product dependency.

**Requirements:** FR-4, FR-5, FR-11, NFR-1, NFR-7, NFR-9 to NFR-10, AR-1, AR-3, AR-7, AR-9, AR-11 to AR-14, UX-DR6, UX-DR18.

### Story 2.2: Review and Approve a Style Analysis

As a creator,
I want to review and correct what kembar learned from my references,
So that only an analysis I approve can become a reusable style.

**Acceptance Criteria:**

**Given** the adapted cooked. analysis has produced a style proposal
**When** kembar presents it for review
**Then** the creator can inspect the analyzed traits and reference-coverage summary
**And** the proposal is clearly distinguished from an already saved style.

**Given** the creator requests a correction to the style proposal
**When** a revised analysis is produced
**Then** it remains in the style-review stage and requires approval of that revised result
**And** approval of the earlier proposal cannot approve the replacement.

**Given** the creator has not approved the currently displayed proposal
**When** they attempt to use it for a video
**Then** kembar does not offer it as a saved/selectable style.

**Given** the creator explicitly approves the currently displayed analysis
**When** the style is saved
**Then** the approval is bound to that analysis result and its submitted reference set.

**Requirements:** FR-8, FR-15, FR-16, NFR-4, NFR-6, AR-2 to AR-4, AR-7, AR-11, UX-DR6, UX-DR10, UX-DR14 to UX-DR16.

### Story 2.3: Save and Select an Approved Named Style

As a creator,
I want to save the approved style with a name I choose or accept from AI and select it for a video,
So that I can reuse the analyzed guidance without uploading the same references again.

**Acceptance Criteria:**

**Given** the creator has approved the current style-analysis proposal and a non-empty name is available
**When** the save operation succeeds
**Then** kembar stores an approved named style owned by that account and linked to the approved analysis/references
**And** duplicate/invalid names produce a recoverable message without overwriting another style.

**Given** the creator starts a video project after saving a style
**When** they select the style
**Then** the project uses that approved style without re-uploading or re-running reference analysis
**And** optional instructions for the current video remain project-scoped.

**Given** the saved style is being updated or unavailable to the current account
**When** kembar attempts to select it for a project
**Then** the project cannot silently switch to an unapproved or another account's style version
**And** the creator receives the available recovery/review action.

**Requirements:** FR-5, FR-8, FR-15, FR-16, NFR-1, NFR-6, AR-2, AR-7, AR-11, UX-DR5, UX-DR6, UX-DR14, UX-DR20.

**Implementation context from completed extraction:** Reuse `library.styles`, `profile.creator_style`, `profile.blend`, and the preset/application of ephemeral per-edit `style.json` where they fit. The hosted named-style record is a distinct owner-authorized source of truth; `style.json` remains an engine input/output format, not the tenant-scoped catalog or approval ledger. Current local home tests cover own-style creation, style combination, default selection, archive/delete and style override controls; consult them when choosing a minimal adapter surface.

## Epic 3: Review and Approve a Meaning-Preserving Cut

A creator receives an automatic cut of their single source, understands what was removed, can request restorations or corrections, and explicitly approves the correct result before styling.
**FRs covered:** FR-7, FR-8.

### Epic 2 Completion and Epic 3 Overview

The creator can create/reuse a style through the adapted existing analysis capability, approve its exact current draft, and select its named saved version. No later story in Epic 2 remains pending. Epic 3 starts with an authorized one-footage project and approved named style; its cut-review outcome must stand on its own and gate styling.

### Story 3.1: Generate and Review the Initial Cut

As a creator,
I want to review the first cut of my single source and correct its removals,
So that I can inspect a meaningful clean version before any styling is applied.

**Acceptance Criteria:**

**Given** a project has one valid raw-footage source and the creator starts cutting
**When** the existing cut pipeline runs through the hosted worker
**Then** it produces a reviewable cut that follows the adopted cooked. baseline for silences, retakes, false starts, fillers, production talk and preserved meaning
**And** the source remains intact and the cut is identified as an immutable project revision.

**Given** the creator opens cut review
**When** the review is displayed
**Then** the creator can play the cut and inspect its transcript and removals in text
**And** the review clearly distinguishes removed words or pauses from retained material and reports cut processing errors without presenting a replacement result as approved.

**Given** a cut worker result is incomplete, stale or belongs to another project
**When** kembar receives it
**Then** it is not presented as this project's reviewable cut.

**Given** the creator requests a conversational correction to the cut
**When** the correction is accepted
**Then** a revised cut draft is produced for review rather than changing the displayed version silently
**And** the workflow remains at cut review.

**Existing behavior to adapt:** The cooked. cut pipeline already transcribes, produces quoted removal decisions/`spans.json`, renders `cut.mp4`, emits a timed transcript, and opens a local review page. Reuse its editorial behavior and deterministic timeline validation. The hosted flow must provide account/project object access, background execution, and an immutable reviewable revision instead of relying on a Claude-launched local review server or local file paths.

**Requirements:** FR-7, FR-8, NFR-1, NFR-4 to NFR-6, NFR-9, NFR-13, AR-1 to AR-4, AR-7, AR-13 to AR-14, AR-18, UX-DR7 to UX-DR11, UX-DR17, UX-DR19, UX-DR23 to UX-DR25.

### Story 3.2: Restore Removals and Approve the Cut

As a creator,
I want to put back words or pauses the cut removed and approve the exact result I reviewed,
So that styling can start only from a cut I have actually accepted.

**Acceptance Criteria:**

**Given** the creator is reviewing a cut and chooses a removed word or pause to restore
**When** kembar applies the correction
**Then** the cut is rebuilt and presented as a new reviewable revision
**And** the restored material remains present through that rebuild and later cut rebuilds.

**Given** the creator cuts additional material from the transcript
**When** the revision is built
**Then** the change is handled as a quoted removal against the transcript, not as a raw timestamp edit
**And** the displayed revision identifies itself as newer than the prior approved result.

**Given** the creator has restored or changed nothing and presses Approve on the displayed cut
**When** the approval is recorded
**Then** approval is bound to that exact cut revision and recorded with a clear approved event
**And** repeated approval of the same revision does not create another distinct approved result.

**Given** the creator revises the cut after approval
**When** the revised cut is displayed
**Then** the prior approval no longer authorizes the revised cut
**And** styling cannot start until the creator approves the new revision.

**Given** the creator has not approved a cut revision
**When** a later styling step is requested
**Then** the service rejects advancement and keeps the project at cut review.

**Existing behavior to adapt:** The local review page's `/edits` endpoint supports `restore`, `cut` and `pause` ranges in raw-take seconds; `review.apply_edits` rewrites `spans.json`/`keep.json`, keeps `.prev` files, and validates the result by `build_timeline.resolve_spans` before writing. The local approve event in `review.json` detects a cut approval and unlocks the edit. Reuse this deterministic edit/approval semantics; replace local page/token and single-user assumptions with account/project authorization, immutable revisions and hosted approval records.

**Requirements:** FR-7, FR-8, NFR-1, NFR-4 to NFR-6, NFR-9, AR-2 to AR-4, AR-7, AR-13, UX-DR8 to UX-DR10, UX-DR17, UX-DR19, UX-DR23 to UX-DR25.

## Epic 4: Direct Visual and Audio Editing Through Conversation

After cut approval, a creator receives a styled preview and can direct caption, visual and audio changes through casual English or Indonesian prompts until the current edit matches their instructions.
**FRs covered:** FR-2, FR-3, FR-6, FR-11, FR-13.

### Story 4.1: Produce a Styled Preview from the Approved Cut

As a creator,
I want kembar to apply my selected style to the approved cut and show a preview,
So that I have a styled result to review before requesting any changes.

**Acceptance Criteria:**

**Given** the project has an approved cut revision and a selected approved named style
**When** the creator starts styling
**Then** the existing cooked. style-plan and render pipeline produces a reviewable styled preview through the hosted worker
**And** the preview is tied to the approved cut revision and the exact style version used.

**Given** the preview is produced
**When** it is presented
**Then** it includes captions, visual selection, music and sound-effect behavior available in the retained early-access editing capability, subject to the selected style and project instructions
**And** it is clearly identified as an edit preview, not a final master render.

**Given** the cut has not been approved, or a newer cut replaced the approved one
**When** styling is requested
**Then** the service does not style an unapproved or superseded cut
**And** the creator is returned to reviewing the current cut.

**Given** the style referenced by the project is unavailable, unapproved or belongs to another account
**When** styling begins
**Then** the service does not silently substitute a different style
**And** the error identifies what must be reselected or approved.

**Existing behavior to adapt:** `skills/style-edit/scripts/plan.py` builds `plan.json` from `style.json`, captions, selected visuals/cards, zooms and aspect; `edit.py` renders stills/MP4 through Remotion; presets apply caption/zoom/cut settings. Reuse planning/render behavior and its checks rather than creating a parallel renderer. The hosted adapter must supply account-scoped media/object references, record engine/style provenance, and keep preview separate from the final master allowance.

**Requirements:** FR-2, FR-3, FR-11, FR-12, NFR-1, NFR-4 to NFR-6, NFR-9 to NFR-10, NFR-13, AR-1 to AR-4, AR-7 to AR-8, AR-12 to AR-14, UX-DR8 to UX-DR11, UX-DR19, UX-DR23 to UX-DR25.

### Story 4.2: Revise Visuals and Audio Through Conversation

As a creator,
I want to describe changes to captions, visuals, music or sound in everyday Indonesian or English,
So that I can refine the styled preview without learning editing software.

**Acceptance Criteria:**

**Given** a styled preview is under review
**When** the creator submits a supported, specific change request in Indonesian or English
**Then** kembar produces a new reviewable preview that reflects the requested change
**And** the change is scoped to the named target the creator described rather than reinterpreting unrelated style traits.

**Given** the creator asks to follow only one aspect, such as captions
**When** the revision is applied
**Then** unrelated reference traits such as music, transitions or graphics are not implicitly copied or replaced
**And** the project's selected style remains otherwise intact.

**Given** a request is ambiguous, unsupported or could alter the wrong segment or asset
**When** kembar cannot safely act
**Then** it asks a targeted clarification or declines with a specific reason
**And** it keeps the currently approved/visible preview available rather than silently changing project or saved-style state.

**Given** a revision job fails or returns incomplete or stale output
**When** the failure is reported
**Then** the previous preview remains available and the new result is not presented as accepted
**And** the creator can retry or rephrase the request.

**Given** the creator requests a change that also suggests a future preference
**When** the preview is revised
**Then** applying it to this project does not by itself modify the saved named style
**And** any reusable update is deferred to Epic 5's explicit consent flow.

**Existing behavior to adapt:** The local review page collects timestamped notes and Claude turns them into a new cut/edit round; style-edit re-plans `plan.json`; `review.py` snapshots rounds and tracks changes. Reuse this revision/round model and style-edit planning behavior. Hosted storage of conversation, account-scoped assets, job execution, stale-result fencing and approval boundaries must be adapted; do not assume the local Claude-driven round is a hosted chat service.

**Requirements:** FR-2, FR-3, FR-6, FR-11, FR-13, NFR-1, NFR-4 to NFR-7, NFR-9, NFR-12 to NFR-13, AR-2 to AR-4, AR-7, AR-11 to AR-14, UX-DR8 to UX-DR12, UX-DR15, UX-DR19, UX-DR23 to UX-DR26.

### Story 4.3: Approve the Styled Edit

As a creator,
I want to approve the exact styled preview I have reviewed,
So that later learning and final-render actions can rely on my accepted edit rather than an inferred one.

**Acceptance Criteria:**

**Given** a styled preview is displayed with its revision and selected style identified
**When** the creator presses Approve
**Then** approval is recorded for that exact edit revision and no other
**And** repeated approval of the same revision does not create a distinct approved edit.

**Given** the creator requests a revision after approving
**When** a new preview is produced
**Then** the prior edit approval no longer authorizes the new preview
**And** the new revision must be reviewed before it can support learning or final-render confirmation.

**Given** a cut changes after an edit was approved
**When** the stale edit is displayed or selected
**Then** it is marked stale and cannot authorize downstream actions without review
**And** styling is regenerated from the currently approved cut.

**Given** the creator has not approved any edit revision
**When** learning analysis or final master confirmation is requested
**Then** the service rejects the request and leaves the edit at review
**And** no preview processing is misrepresented as an approved final result.

**Existing behavior to adapt:** Local `review.json` records send/approve events and rounds; approval on the edit stage unlocks the finished-video path and feeds learning receipts. Reuse the exact-round approval and revision semantics. The hosted application must replace the single local review token/page with account-scoped authorization, immutable revision identity, and server-enforced permissions for later learning and render operations.

**Requirements:** FR-2, FR-8, NFR-1, NFR-4 to NFR-6, NFR-9, AR-2 to AR-4, AR-7, AR-13, UX-DR8 to UX-DR10, UX-DR19, UX-DR23 to UX-DR25.

## Epic 5: Save Approved Editing Preferences to the Selected Style

A creator reviews what kembar learned from their approved edit, decides whether a change should affect future videos, and sees it applied only when that named style is reused.
**FRs covered:** FR-9, FR-10.

### Story 5.1: Propose Reusable Learning After Edit Approval

As a creator,
I want kembar to summarize what changed in my approved edit and what could be reused,
So that I can decide whether those preferences should affect future videos.

**Acceptance Criteria:**

**Given** the creator has approved an edit revision
**When** learning analysis runs
**Then** kembar identifies the selected named style and the changes that are candidates for future preference
**And** it distinguishes reusable styling guidance from one-off, content-specific choices.

**Given** no reusable preference can be inferred
**When** learning completes
**Then** kembar reports that without inventing a preference
**And** the saved style remains unchanged.

**Given** the learning analysis has not completed, failed, or refers to a different edit revision
**When** a save is requested
**Then** no preference is written to the named style
**And** the creator can retry analysis or continue without saving.

**Given** the selected style has changed since the edit used it
**When** a learning proposal is prepared
**Then** the proposal identifies the base style version it would update
**And** a conflicting update requires re-review rather than applying silently.

**Existing behavior to adapt:** `taste.py` records correction rules with scope/setting/value and `styleskill.py` writes style-specific learned rules; local review `learn` proposals feed the style's skill or overrides. Reuse the rule/proposal and style-scope semantics. Hosted proposal identity, account-scoped storage, explicit-consent ledger and concurrency/version checks are new requirements; do not treat local taste files or generated skills as the hosted persistence model.

**Requirements:** FR-3, FR-9, NFR-1, NFR-4 to NFR-7, NFR-9, AR-2 to AR-4, AR-7, AR-11, UX-DR8 to UX-DR10, UX-DR14, UX-DR20, UX-DR23 to UX-DR26.

### Story 5.2: Consent to Save a Preference for Future Videos

As a creator,
I want to choose whether a learning proposal updates my named style for future videos,
So that my saved style changes only when I explicitly agree.

**Acceptance Criteria:**

**Given** a learning proposal has been presented for the selected named style
**When** the creator approves saving it
**Then** kembar records the preference on that style as a new version
**And** subsequent projects that select that style can use the updated guidance.

**Given** the creator declines the proposal
**When** the decision is recorded
**Then** the selected style and its existing preference version remain unchanged
**And** the current project retains the correction it already has.

**Given** the creator closes the proposal or leaves it unanswered
**When** later edits or projects use the style
**Then** no persistent preference has changed
**And** kembar does not treat dismissal as consent.

**Given** the creator approves a proposal whose base style version is no longer current
**When** kembar prepares the update
**Then** it presents the conflict and requires re-review of the recomputed change
**And** it does not overwrite the newer style version silently.

**Given** the creator has two styles and saves a preference from an edit that used one of them
**When** the save completes
**Then** the other style is unchanged
**And** selecting the other style does not apply the newly saved preference.

**Existing behavior to adapt:** Local corrections are written as rules/overrides at a style scope (`taste.py`, `style.overrides.json`) and style skills list learned rules. Reuse the style-scoped intent and correction semantics. Hosted explicit-consent records, immutable style versions, conflict detection and per-account authorization are required; the local files/skills are not a multi-tenant consent ledger.

**Requirements:** FR-9, FR-10, FR-15, NFR-1, NFR-4 to NFR-7, AR-2 to AR-4, AR-7, AR-11, UX-DR9, UX-DR10, UX-DR14, UX-DR20, UX-DR26.

## Epic 6: Receive the Approved Master with Predictable Render Usage

A creator understands their remaining final-render allowance, confirms the approved revision, and downloads the final 9:16 MP4 up to 1080 x 1920; a failed render can recover without consuming allowance or charging for that failure.
**FRs covered:** FR-1, FR-12, FR-22.

### Story 6.1: Confirm and Render the Final Master

As a creator,
I want to confirm the approved edit and render one final master with the account allowance clearly explained,
So that I know exactly what I am producing before using my early-access render.

**Acceptance Criteria:**

**Given** the project has an approved current edit revision
**When** the creator opens final confirmation
**Then** kembar shows the effective remaining master allowance from the configured policy, the approved revision, and the 9:16 MP4 up to 1080 x 1920 delivery
**And** it explains that a successful render consumes the account allowance and that project replacement or month change does not reset it.

**Given** the creator confirms the displayed revision
**When** kembar accepts the master request
**Then** it reserves the available allowance atomically and queues a hosted render for that exact approved revision
**And** duplicate submission of the same request returns the existing job rather than creating another.

**Given** a master job is queued or running
**When** the creator views status
**Then** kembar distinguishes queued, processing/retrying and validated success from terminal failure
**And** it does not present a preview or staged file as the approved master.

**Given** the render fails terminally
**When** the failure is recorded
**Then** the account master allowance remains available and no render charge is incurred for that failure
**And** the creator receives a recovery/retry path consistent with the failure policy.

**Given** the master allowance is already consumed or exhausted under current policy
**When** the creator attempts another master
**Then** kembar explains that no additional master is available in early access
**And** it keeps project preview/review access without implying a top-up or second revised master.

**Existing behavior to adapt:** `skills/style-edit/scripts/edit.py` renders chunks/MP4 via Remotion and supports draft/stills/laptop/cloud paths; local render failure paths exist. The hosted flow needs account-level policy/usage, an atomic reservation, durable job/accepted-revision binding, and fail-closed validation before registering success. Do not use a local output path or preview as authoritative master state.

**Requirements:** FR-1, FR-12, FR-22, FR-23, NFR-1, NFR-3 to NFR-5, NFR-7 to NFR-10, NFR-13, AR-2 to AR-8, AR-10, AR-13 to AR-14, AR-17 to AR-18, UX-DR8 to UX-DR11, UX-DR15, UX-DR19, UX-DR21, UX-DR23 to UX-DR26.

### Story 6.2: Download the Validated Master

As a creator,
I want to download the master that successfully rendered and re-download it later while it is available,
So that I get my finished video without another render consuming my allowance.

**Acceptance Criteria:**

**Given** a rendered output has passed hosted validation
**When** kembar registers it as the account's master
**Then** the creator can download a 9:16 MP4 no larger than 1080 x 1920 and the final output carries no kembar watermark
**And** the registered artifact is associated with the approved edit and account.

**Given** the creator downloads the same registered master again
**When** the download completes
**Then** no new render occurs and the master allowance is unchanged
**And** another account cannot download that master.

**Given** the creator requests a different or revised master after the allowance is consumed
**When** the request is evaluated
**Then** kembar explains that the early-access entitlement does not include a second master
**And** the already registered master remains downloadable while retention/access policy allows it.

**Given** the registered master is unavailable because of deletion or retention policy
**When** the creator views the project
**Then** kembar reports the actual availability state rather than offering a broken download
**And** it does not claim the file was erased if physical deletion has not completed.

**Existing behavior to adapt:** Local renders are written to an edit folder and the review page links them; `library.py` protects source/cut/render files from routine cleanup. Reuse the artifact delivery and repeat-download idea, but hosted object authorization, account-level retention, physical-erasure reporting and retention-after-project-deletion remain open dependencies. Do not present a local path or file-protection rule as the hosted retention policy.

**Requirements:** FR-1, FR-12, FR-22, NFR-1, NFR-3 to NFR-5, NFR-7, NFR-9, NFR-13, AR-2 to AR-4, AR-6 to AR-8, AR-10, AR-13, AR-17, UX-DR8 to UX-DR11, UX-DR15, UX-DR21, UX-DR23 to UX-DR26.

<!-- Approved Step 2 epic definitions are detailed in epics-proposal.md. Stories follow those definitions. -->
