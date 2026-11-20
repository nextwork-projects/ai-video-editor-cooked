---
name: kembar
status: draft
created: 2026-11-19
updated: 2026-11-19
sources:
  - ../../../specs/spec-ai-video-editor-cooked/SPEC.md
  - ../../prds/prd-ai-video-editor-cooked-2026-11-17/prd.md
  - ../../prds/prd-ai-video-editor-cooked-2026-11-17/addendum.md
  - ../../architecture/architecture-ai-video-editor-cooked-2026-11-19/ARCHITECTURE-SPINE.md
  - DESIGN.md
---

# kembar Experience

## Foundation

Kembar is a hosted browser editor for solo talking-head creators. [DESIGN.md](DESIGN.md) owns visual identity. This document owns behavior. The two documents govern any later mockup or imported design. References such as `{colors.sky}` resolve to DESIGN.md.

[ASSUMPTION: responsive web composition] Use a side-by-side player and review area on wide screens, with a stacked flow on narrow screens. The surfaces below are functional boundaries. Routes, navigation components, and the supported browser matrix are design details for review. Nara is an illustrative creator used to walk through the PRD's journeys.

## Information Architecture

| Surface | Entry | Purpose and exit | Journey |
| --- | --- | --- | --- |
| Access | Open hosted editor or follow email link | Verify mailbox control for the registered waitlist email and establish access. Show admission or payment status when applicable. Continue to Saved work. | UJ-1, UJ-3 |
| Saved work | Sign-in or return from editor | Open the saved project, start a project when the slot is available, manage the slot through creator-directed deletion, or open Styles. | UJ-1, UJ-2, UJ-3 |
| Styles | Saved work or project setup | Choose an approved named style, or supply references and trait instructions, review the analysis, and approve and name a new style. Return to setup or Saved work. | UJ-1, UJ-2 |
| Project setup | Create a project | Choose an approved named style, upload one source file, and optionally add video-specific instructions. Submit the footage for cutting. | UJ-2, UJ-3 |
| Project workspace | Submit footage or reopen a project | Review the cut and styled edit at the current stage, request revisions, approve the displayed result, respond to learning proposals, and confirm or download the master. | UJ-2, UJ-3 |

The workspace keeps the stage and exact result under review in view. Under the proposed composition, learning and final rendering are decisions reached from the approved edit. Their order remains open.

The layout study shows those decisions as separate disclosures alongside the approved preview. The example uses demo media. [Review layout study](.working/review-layout.html)

## Voice and Tone

Use short sentences that say what happened, what the creator can do, and what the action affects. Pair limits with the action that uses them. Sample copy is provisional. The scope includes Indonesian and English conversational editing and captions. The full interface-language policy remains open.

| Context | English | Indonesian |
| --- | --- | --- |
| Cut ready | Review the cut. Approve it to start styling. | Tinjau potongannya. Setujui untuk mulai menerapkan gaya. |
| Reference retrieval incomplete | We analyzed {count} videos. Some were unavailable. You can upload 3–6 reference videos. | Kami menganalisis {count} video. Beberapa video tidak dapat diakses. Kamu bisa mengunggah 3–6 video referensi. |
| Oversized footage | This file is over 2 GB. Choose a smaller file. | File ini melebihi 2 GB. Pilih file yang lebih kecil. |
| Learning | Save these changes to “{style}” for future videos? | Simpan perubahan ini ke “{style}” untuk video berikutnya? |
| Master confirmation | A successful render uses your account’s only master render during early access. Later revisions are available as previews. Replacing a project leaves your render usage unchanged. | Render yang berhasil memakai satu-satunya jatah master akunmu selama early access. Setelah itu, revisi tersedia sebagai pratinjau. Mengganti proyek tidak menambah jatah render. |
| Master failure | The master render failed. Your render allowance is still available. | Render master gagal. Jatah rendermu masih tersedia. |

## Component Patterns

| Component | Behavior |
| --- | --- |
| Primary action | Use `{components.primary-action}`. Label the specific command, such as `Approve cut`, `Save changes to style`, or `Render master`. Bind it to the visible revision where applicable. Show the blocking reason when the command is unavailable. |
| Stage header | Show the active stage, result version, and whether review, processing, or recovery is needed. Refresh the result and require fresh approval when the displayed revision is stale. |
| Review player | Provide labeled play, pause, seek, mute, and caption controls. Associate the cut view with the removal transcript and the styled view with its corresponding edit. Do not autoplay audio. |
| Chat composer | Scope every request to the visible cut, edit, or style proposal. [ASSUMPTION] Ask a targeted follow-up when a request might alter the wrong segment, track, or style trait. Until clarified, keep the current result available. Show unsupported requests with a specific reason when known. |
| Upload field | Offer a labeled file picker and optional drop interaction. Label inputs as source footage or style references. Show limits before selection, progress during transfer, and recovery after interruption. |
| Style summary | Show the name or proposed name, requested traits, and actual reference coverage. Separate review of a new style from approval to update an existing style. |
| Status message | Report a change near the result and retain significant failures with a recovery action. Show storage and final-render status as separate messages. Use `{colors.secondary-text}` for explanatory copy. |
| Confirmation dialog | [ASSUMPTION: proposed interaction] Use a focused confirmation for master rendering and project deletion. Identify the revision or project and the outcome. Dismissal leaves the decision pending or cancels the proposed action. |

## State Patterns

| Surface and state | Treatment |
| --- | --- |
| Access: checking, link sent, expired link, denied | Distinguish waiting for mailbox verification from verified sign-in and eligibility. Let a creator request a fresh link after expiry or invalidation. Show the next available access action. Payment terms and activation UX depend on the commercial decision. |
| Saved work: loading or empty | Show loading while checking capacity. When the slot is empty, offer project creation. When full, show the saved project and offer opening it or starting its deletion flow. |
| Saved work: deletion pending, cancelled, failed, complete | Block replacement while deletion is pending. Cancel or failure preserves the project slot. Successful deletion frees the slot and leaves master usage intact. Once retention policy is set, explain any loss of download access in advance. |
| Styles: none, incomplete coverage, reviewing, saved | Offer the two reference routes and request style instructions. During analysis show status. If Instagram analysis cannot complete, report actual coverage and offer uploads. An unapproved analysis stays a proposal. |
| Project setup: transferring, rejected, interrupted | Show progress when known and use an indeterminate status otherwise. Reject invalid, oversized, or multiple source files with a recovery action. Keep existing footage and master usage intact. Start no editing job from a rejected upload. |
| Workspace: processing or reconnecting | Show the last confirmed stage, then restore current progress and the available result on reconnect. [ASSUMPTION] Keep the previous preview available while a replacement draft processes and label it as the previous version. Preserve unsent input where the browser allows. |
| Workspace: ready for review or stale | Show the current cut or edit, revision identity, and applicable actions. If approval refers to a superseded result, show the new result for review. |
| Workspace: learning pending, saved, declined or conflicting | Name the affected style and future changes. Save only on explicit consent. Under proposed style versioning, show a conflict and request review again before saving a revised proposal. |
| Workspace: master awaiting confirmation or processing | Explain that a successful render uses the account's only master for all of early access. Show that changing the project or waiting for a new month leaves usage intact. Show the authorized revision and queued, processing, or retry status. Repeated requests surface the active job under the proposed reservation design. |
| Workspace: master failed, ready, or allowance used | A failed render leaves the allowance available and incurs no render charge. Show retry when available. On success, show a download control while the master is retained and authorized. After use, show the same master where available and keep preview/revision actions accessible. |

## Interaction Primitives

- Chat submits revision requests within the current review stage. Retain the original source and previously accepted restorations according to the adopted cut baseline. Revising a draft keeps the stage open for review.
- Explicit approval advances a stage for the displayed result. Cut approval authorizes styling. Edit approval enables learning analysis and makes that revision eligible for master confirmation. Each has its own creator action. Approval to render a master and consent to save a style are separate.
- A newer cut or edit requires fresh review before it can authorize downstream work. An accepted master command identifies the edit revision explicitly. Ask the product and architecture owners to resolve what happens when a new revision arrives after master acceptance and before dispatch. The interface must never silently substitute the new edit.
- Keep master allowance and project capacity separate. Preview, revision, repeat downloads, and failed rendering do not consume the final-render allowance. Deleting a project frees its slot and does not replenish the account's allowance. Preview and revision budgets remain open.

## Accessibility Floor

[ASSUMPTION: proposed acceptance baseline] Use WCAG 2.2 AA as the target. Verify the following in the rendered application.

- Make sign-in, upload through a file picker, player controls, review, chat, approval, confirmation, and download operable with a keyboard. Use a logical tab order and visible focus. Move focus into a dialog, support Escape for dismissal, and restore focus to the trigger or a suitable surviving control.
- Label fields and buttons by action, include the affected stage or project when context matters, and associate errors and limits with the relevant input. Announce significant job and stage transitions without reading every progress tick or moving keyboard focus.
- Provide text for cut removals and their status, plus captions for supported English and Indonesian footage. Expose video timecodes with accessible names. Keep all essential information readable without sound or color cues.
- Allow zoom and reflow without covering controls or hiding the reviewed revision. Respect reduced-motion preferences. Use the contrast targets in DESIGN.md for text, control boundaries, and `{colors.sky}` focus on dark surfaces.

## Responsive & Platform

[ASSUMPTION] Use the same flows and state vocabulary at every supported web width. On wide screens, keep review media and context side by side. On narrow screens, stack the stage header, player, review context, and action area so zooming or opening an on-screen keyboard leaves controls reachable. Check long names, wrapped action labels, and portrait playback at narrow widths. Native app behavior and supported device/browser requirements remain outside this draft's platform decision.

## Key Flows

### UJ-1: Create and save an editing style.

1. Nara opens kembar and signs in through a link sent to the email she registered on the waitlist. Access proceeds when the applicable checks succeed.
2. In Styles, she supplies an Instagram username or uploads 3–6 examples. She specifies which traits to follow, such as caption layout and pacing.
3. Kembar shows its proposal and actual reference coverage. Nara revises or approves the analysis, then saves it with a name she chooses or the AI provides.
4. **Climax** Nara selects her approved style in Project setup using the examples she already provided.

If Instagram analysis cannot complete, Nara can continue through the reference upload route. If her email link expires, she can request another.

### UJ-2: Finish one video through conversation and stage approvals.

1. Nara selects a style, uploads one talking-head file within the disclosed 2 GB limit, and optionally describes changes for this video.
2. She reviews the cut, asks to restore a removed phrase, and approves the corrected cut. Kembar then styles it.
3. She checks captions, visuals, and sound. She requests changes in chat and approves the revised edit when it reflects the traits she asked for.
4. Edit approval opens two decisions. Nara can review and consent to a proposed update to her named style. She can also check the account's one-use master allowance, confirm the approved edit revision, and follow render progress. The order of these two decisions remains open.
5. **Climax** Nara downloads her approved, watermark-free 9:16 MP4 at up to 1080 × 1920.

On a failed master render, show her the failure and available recovery. Her allowance remains unused. A newer revision requires its own approval before it can be submitted as a master.

### UJ-3: Reopen or replace the saved project without resetting rendering.

1. Nara returns to Saved work and reopens her project at its stored stage. She reviews the saved output and can continue revising.
2. If she already used her master allowance, she can download the existing master while it is available. A revised master is unavailable during this early access.
3. To start a different project, she chooses to delete the saved one. The proposed confirmation names the project and explains the resolved effect on the master.
4. **Climax** She sees the slot free for a new project. Her account still shows its previous master usage.

If deletion fails or she cancels, the existing project and slot remain in place.

## Open Decisions

- **Review and approval** Confirm the visual direction and device priorities. Resolve the order of learning and master confirmation, whether style learning can be saved without a master, and how an accepted but undispatched master behaves after revision. Confirm clarification and automatic-choice controls before implementing conversational editing.
- **Access and admission** Determine waitlist rollout, paid terms, sign-in recovery and session policy, supported media and reference upload limits, incomplete Instagram handling, and preview budgets. Keep the existing 2 GB raw-footage limit and account allowances visible.
- **Project and style retention** Confirm deletion safeguards, availability of a registered master after removal, shared-reference retention, and the difference between removing access and physical erasure. Resolve empty-project recovery and style rename, deletion, and preference undo.
- **Acceptance** Validate reflow, keyboard and screen-reader operation, state copy in the supported languages, and reference alignment and correction effort. Approval and quota violations remain distinct from quality or speed measurements. Preview/export watermark scope and numerical launch criteria are open.
