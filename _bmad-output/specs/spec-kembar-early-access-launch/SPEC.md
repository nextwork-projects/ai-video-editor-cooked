---
id: SPEC-kembar-early-access-launch
status: proposed-release-slice
created: 2026-11-21
companions:
  - execution-plan.md
  - ui-cleanup.md
  - release-runbook.md
  - START-HERE.md
  - ../../planning-artifacts/epics.md
  - ../../planning-artifacts/prds/prd-ai-video-editor-cooked-2026-11-17/addendum.md
  - ../../planning-artifacts/architecture/architecture-ai-video-editor-cooked-2026-11-19/ARCHITECTURE-SPINE.md
  - ../../planning-artifacts/ux-designs/ux-ai-video-editor-cooked-2026-11-19/DESIGN.md
  - ../../planning-artifacts/ux-designs/ux-ai-video-editor-cooked-2026-11-19/EXPERIENCE.md
sources:
  - ../../../docs/KEMBAR-LAUNCH.md
---

# Kembar early-access release contract

## Why

The owner wants to release Kembar before completing the entire BMAD backlog.
Creators still need a working hosted editing journey and Kembar identity rather
than the inherited cooked. desktop setup. This release slice organizes that
work into independently verifiable sessions. Preparing this plan does not
authorize implementation, provider purchases, payment activation or deployment
in the current session.

## Capabilities

- **CAP-1**
  - **intent:** Eligible creators can verify mailbox identity and understand whether editing access is active.
  - **success:** Real email-link sign-in, session recovery/sign-out and access checks work; expired/replayed links and foreign-account requests fail safely.
- **CAP-2**
  - **intent:** Creators can save, reopen and explicitly delete private projects containing valid source footage.
  - **success:** Work survives restart; the deployed upload path enforces the exact raw-file boundary; rejected uploads preserve data; deletion frees capacity without resetting master consumption.
- **CAP-3**
  - **intent:** Creators can review, approve, name and reuse a style derived from the reference traits they requested.
  - **success:** Both reference routes disclose real coverage; upload fallback works; an unapproved proposal cannot be selected as an approved style.
- **CAP-4**
  - **intent:** Creators can review a meaning-preserving cut, restore removals and approve the corrected version.
  - **success:** Restorations survive rebuilds and styling cannot start from an unapproved or superseded cut.
- **CAP-5**
  - **intent:** Creators can review and revise captions, visuals and audio through conversation before approving an edit.
  - **success:** English and Indonesian fixtures produce reviewable revisions; supported actions are validated; approval names the visible version; project corrections do not silently change reusable styles.
- **CAP-6**
  - **intent:** Creators can confirm, render and download their approved final video within the account's effective allowance.
  - **success:** The registered master is playable, watermark-free 9:16 MP4 up to 1080 x 1920; failures consume no allowance; concurrent requests do not exceed effective policy; repeat downloads reuse the master.
- **CAP-7**
  - **intent:** Creators can use a consistent Kembar interface whose actions match the hosted service.
  - **success:** Every launch route passes the brand/copy inventory, including dynamic titles and mobile controls; upstream donation, local installation/update, terminal and provider-key controls are absent from creator routes.
- **CAP-8**
  - **intent:** Operators can release, observe and recover the pilot without losing accepted work or exposing private media.
  - **success:** Fresh-worker execution, retry/restart, retention, restore, rollback, alerts, resource limits and a complete browser journey have recorded release evidence.

## Constraints

- Preserve confirmed requirements and the source hierarchy in `execution-plan.md`. This slice does not silently approve feature reductions or finalize draft UX/architecture.
- Default early-access policy remains one saved project and one successful master per account for the entire period. Both limits remain configurable; project deletion and calendar changes never reset consumption.
- Accept one raw file up to exactly 2,000,000,000 bytes without inventing a duration cap. Reference uploads have separate limits and purpose.
- Preserve approximately 10-15 latest Instagram references or 3-6 uploaded references, requested-trait instructions, creator-approved named styles and the upload fallback unless the owner explicitly revises scope.
- Preserve English/Indonesian conversational editing and captions, adopted cut behavior, retained visual/music/SFX/style capabilities and exact-revision stage approvals.
- References authorize abstract-trait analysis, not copying footage, voices, identity or branding into output.
- Separate identity, waitlist eligibility, commercial admission and quotas. The application owns durable workflow and publication; workers cannot grant access or independently consume quota.
- Keep development, staging and production separate. Preserve upstream engine/dependency identifiers and notices; change creator-facing branding surgically.
- Keep the production landing repository separate. Do not deploy the historical `site/` copy from this fork over it.

## Non-goals

- Completing every BMAD epic before the pilot, or marking unfinished work done to permit release.
- A new manual timeline, mobile native app, multi-source joining, autoclip, trial reels, social publishing or product-video workflow.
- A free tier, subscription, top-up, reset schedule, new price or unlimited compute invented by this plan.
- A full visual redesign, global string replacement, dependency upgrade or upstream merge as part of rebranding.
- Production provisioning, code implementation, public release or a promised launch date in this planning session.

## Success signal

An invited creator completes the actual hosted journey from verified access and
reference-style approval to cut/edit review and one authorized downloadable
master. Refresh, restart, retry and account-isolation checks preserve the same
work and allowance. The creator encounters Kembar identity and hosted controls
throughout. A fresh session can execute the next work package from START-HERE
without reconstructing this conversation.

## Assumptions

- An invite-only paid pilot is the recommended release format; the specific offer and cohort are not selected.
- Deferring Epic 5 automatic learning and automated checkout is proposed, not an approved change to existing product requirements. Verified manual activation needs an explicit production policy.
- A small hosted client can reuse selected review/player behavior while keeping the local editor intact. The framework and providers remain open until a staging spike qualifies them.

## Open Questions

- Which infrastructure, region, resource envelope and spend limit will the owner use?
- What are the paid offer, concession, verified activation/refund/revocation rules, waitlist source and session/mail settings?
- Which media codecs, reference limits, incomplete-reference behavior and output encoding are accepted?
- What retention, master availability after deletion, erasure and shared-style-reference rules apply?
- How does a newly revised edit affect an already accepted master intent, and how are empty projects recovered?
- Are the proposed learning deferral, client composition, device/UI-language target and measurable quality/operating criteria accepted?
