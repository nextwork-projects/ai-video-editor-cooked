# Epic 4 Context: Direct Visual and Audio Editing Through Conversation

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

After a creator approves the cut, this epic turns the selected style into a reviewable styled preview and lets the creator refine captions, visuals, music, and sound effects through casual conversation in English or Indonesian until the edit matches their instructions. It closes with an explicit approval of the exact edit revision, which becomes the trusted input for later style learning and final rendering. The point is to give creators meaningful, low-friction control over automated editing without a manual timeline, while keeping every revision and approval bound to a specific, verifiable result.

## Stories

- Story 4.1: Produce a Styled Preview from the Approved Cut
- Story 4.2: Revise Visuals and Audio Through Conversation
- Story 4.3: Approve the Styled Edit

## Requirements & Constraints

- Styling may only run on an approved, current cut. If the cut is unapproved or has been replaced by a newer revision, styling must be refused and the creator returned to cut review.
- The preview must retain the established caption, visual-selection, music, sound-effect, and reference-style-matching behavior, bounded by the selected style and the creator's instructions — not a reduced placeholder editor.
- A request to follow only one trait (for example, captions) must not implicitly copy or replace unrelated traits such as music, transitions, or graphics.
- Revision requests must be expressible in casual natural language in English and Indonesian, with no technical command syntax. A supported, specific request produces a revised reviewable preview scoped to the named target.
- Ambiguous, unsupported, or potentially misdirected requests must produce a targeted clarification or a specific decline — never a silent or guessed change — and keep the current approved/visible preview intact.
- Applying a revision to the current project must not change the saved named style; persistent preference updates belong to a separate, explicit consent step in a later epic.
- Approval must bind to one exact edit revision. Revising after approval invalidates that approval, and downstream learning/render actions must be rejected until the new revision is reviewed and approved. Repeated approval of the same revision must not create a distinct approved edit.
- Preview generation and revision processing are distinct from the single final-render allowance and must not consume it or masquerade as an approved master.
- Media and commands remain account-private. Failed, stale, incomplete, or cross-account worker results must never be presented as this project's preview or change project/style state.

## Technical Decisions

- Hosted modular monolith/control plane with separate asynchronous media workers behind a private, versioned request/result contract. The application owns database state, authorization, approvals, jobs, and publication; workers claim, report, and submit results but cannot publish workflow, style, or master state. Object storage holds media and engine artifacts.
- Reuse the cooked. engine behind a worker adapter: style planning builds `plan.json` from style, captions, selected visuals/cards, zooms, and aspect, and rendering produces stills/MP4. Do not fork a parallel renderer or inherit local filesystem, browser-login, or local queue assumptions; the hosted adapter supplies account-scoped object references and records engine/style provenance.
- Immutable revisions with exact-version approval checks and explicit parent links. Cut approval gates styling; a new cut invalidates derived edit approvals and proposals. A new edit invalidates its own approval, learning proposal, and any not-yet-dispatched master authorization.
- Persist work and its dispatch together; derive logical job identity from operation plus immutable input revision plus subject. Completion requires the live attempt token/lease, current subject generation, and matching input revision; duplicate, expired, superseded, or deleted-subject results are fenced. Command outcomes are idempotent, and the workflow — not the worker — classifies failures as retryable, terminal, or cancelled.
- The AI proposes structured edit actions; the worker validates action type, range, asset ownership, and selected reference traits before applying. The workflow alone decides authorization and approval. Creator-approved controls for automatic choices must be carried through and honored; a disabled choice is not executed.
- A project pins the exact approved named-style version when editing starts. A `style_reference` asset supplies abstract trait evidence only and cannot become output footage, audio, voice, identity, or branding.
- Publish a stage result only when its complete, validated manifest is present (artifact kind, schema version, immutable input/output revisions and checksums, build/config/model provenance). Staged candidates are never reviewable previews or masters.
- Preserve the adopted cutting baseline and raw source across rebuilds; behavior-affecting engine changes require an explicit product decision.

## UX & Interaction Patterns

- Project workspace keeps the stage and the exact result under review in view: current revision identity and the applicable action together. Wide screens place the player and review/chat side by side; narrow screens stack player, review, then actions in reading order.
- Chat composer is labeled, multiline, and scoped to the visible edit revision; feedback stays adjacent to the request it describes. Clarifications and unsupported requests are shown honestly, with the current result left available.
- Review player exposes labeled play/pause, seek, mute, and caption controls, a legible separate control rail/timecode, stable sizing, and 9:16 framing; the styled view is tied to its corresponding edit; no autoplay audio.
- Stage header shows active stage, result version, and textual processing/review/recovery status; a superseded result triggers fresh review rather than accepting a stale action. Primary action labels the specific command and visible revision and shows blocking reasons when the command is unavailable.
- While a replacement preview processes, keep and label the previous preview as the previous version, preserve unsent input, and restore persisted progress on reconnect. Distinguish queued/retrying from failure and success.
- Dark, token-driven visual system; Sky primary action with Ink text; status text by the affected result with storage and render status shown separately; plain English/Indonesian copy and captions that wrap and scale.
- Keyboard-operable core flows with visible focus, logical tab order, and dialog focus management against a WCAG 2.2 AA target; essential information must not depend on audio or color alone.

## Cross-Story Dependencies

- Story 4.1 requires an approved cut from Epic 3 and an approved, account-owned named style selected in Epic 2; it refuses unapproved, superseded, unavailable, or foreign styles.
- Stories 4.2 revisions build on 4.1's preview; 4.3 approves the resulting revision. Any new cut from Epic 3 invalidates edit approval and requires regeneration from the currently approved cut.
- Edit approval in 4.3 is the gate for Epic 5 learning analysis and Epic 6 master confirmation. Project-scope revisions must not alter the saved style — that is deferred to Epic 5's explicit consent. Preview and revision work here never consumes the Epic 6 master allowance.
