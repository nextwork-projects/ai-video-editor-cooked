---
project: kembar
status: approved
step: step-02-design-epics
approval: approved-by-user-C
created: 2026-11-20
updated: 2026-11-20
requirementsSource: epics.md
---

# kembar - Proposed Epic Structure

## Approved Epic Structure

This is the Step 2 proposal for the confirmed [requirements inventory](epics.md). It contains epic outcomes, scope, dependencies and requirement allocation, not individual stories or an implementation-ready sprint plan. The owner approved this structure by selecting C on 2026-11-20. Stories are created sequentially in `epics.md`.

Six epics follow creator outcomes. Each can build on earlier completed epics but must not require a later epic to demonstrate its own outcome. Shared authorization, async work, revisions, visual tokens and accessibility are introduced when first used and extended consistently. They are not separate technical-layer epics.

Current policy remains one saved project and one successful final/master render per account throughout early access. Configurability is included from the beginning; it does not approve future limits, tiers, prices, resets or an administration console.

## Epic List

### Epic 1: Enter kembar and Manage a Private Video Project

**User outcome:** An eligible participant can sign in through their waitlist email, obtain the applicable paid access, upload valid raw footage into a private saved project, reopen its stored state, and explicitly delete it to free capacity without resetting account render history.

**Primary FRs covered:** FR-14, FR-17, FR-18, FR-19, FR-20, FR-21, FR-23.

**Scope:** Integrate waitlist eligibility, mailbox verification and paid entitlement as separate checks. Provide Access, Saved work and initial footage intake with the 2 GB raw-file boundary. Implement the effective project/render policy and separate usage records, with the current one-project/one-master defaults. Keep project state private and recover interrupted uploads or empty-project creation without evicting saved work. Present storage and render status separately. This epic does not require a style to exist just to save or inspect raw footage; selecting a style becomes available in Epic 2 before entering the editing flow.

**Complete-domain boundary:** Project privacy, sign-in, upload/storage, effective limits and deletion are independently testable without running the editing pipeline. Render consumption is preserved as account data even though master generation arrives in Epic 6. The initial setup need not create tables or interfaces for every later feature in advance.

**Dependencies:** No later epic. Before stack-dependent stories are ready, resolve the relevant technical choices in DEP-1. Before production admission/payments, resolve DEP-3 and DEP-10. Before production intake or deletion, close affected DEP-2/DEP-4 lifecycle decisions. Staging grants are an isolated verification mechanism, not unpaid production access or a substitute for implementing the paid-access scope.

**Implementation notes:** Introduce one authoritative configurable entitlement policy and account-scoped identity/ownership rules. Do not hard-code a permanent single-project schema, screen, or one-render service assumption. The future-policy effective-date and over-limit treatment must be explicit before changing defaults. No provider/starter is selected by this proposal.

### Epic 2: Create, Approve and Reuse a Reference Style

**User outcome:** A creator supplies an Instagram username or reference uploads plus instructions, reviews the analysis, and saves a named style they can select for an edit without supplying the same references again.

**Primary FRs covered:** FR-4, FR-5, FR-15, FR-16.

**Scope:** Analyze approximately 10-15 latest Instagram videos/Reels by publication recency, or 3-6 uploaded references. Show actual coverage and unavailable material; offer the required upload fallback when Instagram analysis cannot complete. Ask for the requested traits, including captions-only instructions. Distinguish the analysis proposal from a reusable approved style, support user/AI naming, and allow selection/reuse in project setup. Preserve style evidence as analysis-only material, not automatically eligible output footage/audio.

**Complete-domain boundary:** The creator can inspect, correct, approve and reuse a style before automated cutting/styling exists. Initial style approval and source/manifest validation must be implemented here using the shared contracts; they do not wait for the later cut approval UI.

**Dependencies:** Epic 1 account identity, access and private media primitives. Resolve reference size/media/provider access and retention for the affected path before production (DEP-1/DEP-2/DEP-4/DEP-8). A successful upload-only demonstration does not establish that the Instagram path is implemented; both routes remain in early-access scope.

**Implementation notes:** Introduce the first required analysis worker/job contract, actual coverage report, approved named-style identity/version, and user-scoped reference ownership. Handle fewer available Instagram videos only after that policy is defined. Exact style rename/delete behavior remains a named dependency, not silently added scope.

### Epic 3: Review and Approve a Meaning-Preserving Cut

**User outcome:** A creator receives an automatic cut of their single source, understands what was removed, can request restorations or corrections, and explicitly approves the correct result before styling.

**Primary FRs covered:** FR-7, FR-8.

**Scope:** Apply the adopted cooked. baseline for gaps, abandoned starts, retakes, hesitation fillers and production talk, preserving meaning, deliberate repetition, unique details and hook coherence. Present cut playback and removal review, support conversational word/pause restoration, and preserve corrections across rebuilds. Persist exact cut revisions and approval state. Styling is not needed to deliver a reviewed, approved cut.

**Complete-domain boundary:** Cut generation, review, revision and approval are a complete creator-facing result. Do not require a future styled edit or master to let creators inspect or approve their cut. Later epics use this approval contract rather than bypassing or reconstructing it.

**Dependencies:** Epics 1-2 for the project, selected style/settings and access. Engine worker portability/model rights and supported media must be verified for cutting before production. Resolve ambiguous cut-request handling and the relevant approval/recovery behavior in DEP-5.

**Implementation notes:** Wrap actual transcript/removal/timing/render artifacts instead of rewriting the editorial policy. Introduce revision/attempt fencing and complete cut-result manifests with the async workflow. No optional local skip-wait path or automatic autoclip routing is inherited.

### Epic 4: Direct Visual and Audio Editing Through Conversation

**User outcome:** After cut approval, a creator receives a styled preview and can direct caption, visual and audio changes through casual English or Indonesian prompts until the current edit matches their instructions.

**Primary FRs covered:** FR-2, FR-3, FR-6, FR-11, FR-13.

**Scope:** Retain caption, visual-selection, music, sound-effect and style-matching behavior. Respect the selected style, requested traits and current-video instructions. Provide player, version/stage context and chat with processing, retry, unsupported/ambiguous request, stale result and reconnection states. Require review/approval of the resulting edit before later learning or master operations.

**Complete-domain boundary:** The creator can complete the visual/audio review loop and approve an edited preview without permanent style learning or final export. The current-project request does not implicitly update a named style. Communicating that a style has not been changed is sufficient here; persistent update proposals arrive in Epic 5.

**Dependencies:** Epics 1-3. Resolve media/preview/compute budgets, output-quality evaluation, and clarification behavior before affected production jobs. English/Indonesian interaction and captions are required; translation and full interface localization are not assumed.

**Implementation notes:** Extend existing revision, worker and approval contracts to styled edits and previews. Validate AI actions/asset purpose before execution. Preserve source and approved corrections and keep the previous versus current result distinguishable. Use the provisional UX tokens/layout pending confirmation of their assumptions.

### Epic 5: Save Approved Editing Preferences to the Selected Style

**User outcome:** A creator reviews what kembar learned from their approved edit, decides whether a change should affect future videos, and sees it applied only when that named style is reused.

**Primary FRs covered:** FR-9, FR-10.

**Scope:** Analyze corrections only after edit approval; present a named-style-specific proposal and ask whether the change is for this project only or also future edits. Save only after explicit consent. A decline or unanswered proposal leaves the saved style unchanged. Handle version conflicts through re-review rather than silent overwrite.

**Complete-domain boundary:** Learning/reuse can be demonstrated with subsequent previews using earlier epics; a successful master or final-render quota is not needed for that demonstration. This is a technical/domain demonstration boundary, not a decision about the final UX ordering of learning and master. Preserve the one-project allowance when replacing the test project.

**Dependencies:** Epics 1-4. Before story acceptance fixes the production flow, resolve DEP-5 learning/master order, whether learning may be saved without rendering, content-specific versus reusable changes, and proposed style/conflict/deletion behavior. Do not make master generation a hidden prerequisite or approve a workflow order by implementation accident.

**Implementation notes:** Reuse Epic 2 named styles and Epic 4 correction history. Updates target a selected style/base revision and require explicit save authorization. A style update must not alter another style or implicitly change an already approved/pinned edit.

### Epic 6: Receive the Approved Master with Predictable Render Usage

**User outcome:** A creator understands their remaining final-render allowance, confirms the approved revision, and downloads the final 9:16 MP4 up to 1080 x 1920; a failed render can recover without consuming allowance or charging for that failure.

**Primary FRs covered:** FR-1, FR-12, FR-22.

**Scope:** Provide explicit master confirmation, stage-version binding, policy-derived available/reserved/consumed states, durable render dispatch, failed/cancelled/retry recovery, validation, and final download. Enforce the current one-successful-master-per-account allowance throughout early access. Preview/revision work, repeat download and project replacement do not count as another master or reset usage. Block a second changed master under current policy while preserving review access.

**Complete-domain boundary:** Integrate the existing project/style/cut/edit/learning experience into the finished early-access outcome. Master authorization and style-save consent remain distinct. Epic order does not impose a new requirement to accept/save learning before rendering; the owner must resolve the pending UX branch-order policy first.

**Dependencies:** Epics 1-4 provide the mandatory authorized input and review contracts; Epic 5 is delivered earlier so the full learning experience is available. Resolve DEP-5 accepted-but-queued master versus newer edit, DEP-4 retention/download after project deletion, DEP-2 media/resource admission, and DEP-9 quality/recovery acceptance before affected production behavior. Paid production access also requires completed Epic 1 commercial/security gates.

**Implementation notes:** Use the configurable policy from Epic 1 with an independent account usage ledger and race-safe reservations. A worker stages a candidate; application validation/publication consumes successful usage. Duplicate or concurrent requests cannot publish beyond the effective allowance. Isolated test-policy changes must prove configurability without inventing a production expansion package.

## FR Coverage Map

Each confirmed FR has one primary owning epic. Supporting use by other epics does not split or weaken the primary requirement.

| FR | Primary epic | Outcome |
| --- | --- | --- |
| FR-1 | Epic 6 | One finished video delivered from the single-source workflow. |
| FR-2 | Epic 4 | Creator reviews and changes visuals/audio. |
| FR-3 | Epic 4 | Edit matches scoped instructions and reference traits through review. |
| FR-4 | Epic 2 | Latest Instagram reference analysis and uploaded-reference fallback. |
| FR-5 | Epic 2 | Instructions define the traits the style is permitted to follow. |
| FR-6 | Epic 4 | Conversational revision in the current edit context. |
| FR-7 | Epic 3 | Adopted cut behavior with meaningful content preservation and restoration. |
| FR-8 | Epic 3 | Stage approval contract introduced for cut and extended across Epics 4-6; style creation approval is also enforced by Epic 2. |
| FR-9 | Epic 5 | Post-edit analysis proposes reusable learning. |
| FR-10 | Epic 5 | Explicit consent before saving future style preferences. |
| FR-11 | Epic 4 | Retained cooked. editing capabilities. |
| FR-12 | Epic 6 | Approved portrait MP4 delivery up to FHD. |
| FR-13 | Epic 4 | English/Indonesian conversational editing and captions. |
| FR-14 | Epic 1 | One valid raw file, exact 2 GB boundary and recoverable rejection. |
| FR-15 | Epic 2 | Named selectable styles, reuse and isolation between styles. |
| FR-16 | Epic 2 | Analysis review/approval before a named style becomes reusable. |
| FR-17 | Epic 1 | Actual waitlist eligibility before early-access editing. |
| FR-18 | Epic 1 | Reopenable saved work under the configured project limit. |
| FR-19 | Epic 1 | Explicit deletion frees storage without resetting render history. |
| FR-20 | Epic 1 | Passwordless mailbox-verified sign-in. |
| FR-21 | Epic 1 | Paid early-access admission with unresolved commercial terms gated. |
| FR-22 | Epic 6 | Account-level successful render allowance, retry and quota disclosure. |
| FR-23 | Epic 1 | Configurable project/render policy with preserved usage; enforced again by Epic 6 rendering. |

## Cross-Cutting Requirement Allocation

The following allocations ensure that technical and UX requirements follow end-to-end outcomes rather than becoming separate layer epics. Final story-level coverage is a later step.

| Epic | NFR allocation | Architecture allocation | UX allocation |
| --- | --- | --- | --- |
| 1 | NFR-1 to NFR-4, NFR-7, NFR-8, NFR-10 to NFR-13 | AR-1, AR-2, AR-8 to AR-10, AR-14 to AR-18 | UX-DR1 to UX-DR5, UX-DR7, UX-DR9, UX-DR13, UX-DR15, UX-DR16, UX-DR22 to UX-DR27 |
| 2 | NFR-1, NFR-2, NFR-4, NFR-6 to NFR-10, NFR-12, NFR-13 | AR-2, AR-4, AR-5, AR-7, AR-9, AR-11, AR-12, AR-14, AR-17, AR-18 | UX-DR1 to UX-DR3, UX-DR6, UX-DR9, UX-DR10, UX-DR12 to UX-DR16, UX-DR18, UX-DR19, UX-DR23 to UX-DR27 |
| 3 | NFR-1, NFR-4 to NFR-6, NFR-8 to NFR-10, NFR-12, NFR-13 | AR-2 to AR-5, AR-7, AR-12 to AR-14, AR-17, AR-18 | UX-DR1 to UX-DR3, UX-DR7 to UX-DR13, UX-DR15 to UX-DR17, UX-DR19, UX-DR23 to UX-DR27 |
| 4 | NFR-1, NFR-4 to NFR-10, NFR-12, NFR-13 | AR-2 to AR-5, AR-7, AR-12 to AR-14, AR-17, AR-18 | UX-DR1 to UX-DR3, UX-DR8 to UX-DR12, UX-DR15, UX-DR16, UX-DR19, UX-DR23 to UX-DR27 |
| 5 | NFR-1, NFR-4, NFR-6, NFR-7, NFR-9, NFR-12, NFR-13 | AR-2 to AR-5, AR-7, AR-10, AR-11, AR-17, AR-18 | UX-DR1 to UX-DR3, UX-DR8 to UX-DR10, UX-DR12, UX-DR14 to UX-DR16, UX-DR19, UX-DR20, UX-DR23 to UX-DR27 |
| 6 | NFR-1, NFR-3 to NFR-13 | AR-2 to AR-8, AR-10, AR-13, AR-14, AR-16 to AR-18 | UX-DR1 to UX-DR3, UX-DR5, UX-DR8 to UX-DR11, UX-DR15, UX-DR16, UX-DR19, UX-DR21 to UX-DR27 |

## Delivery and Risk Boundaries

- **Prerequisite technical verification:** Early work supporting Epic 1 must resolve a provisional implementation stack and test a real hosted upload/worker/cut/preview/master path in isolated staging with authorized fixtures. It records worker portability, 2 GB transfer behavior, model/renderer rights and resource evidence before production choices are locked. It does not count all later functional epic outcomes as delivered. Detailed tasks/stories are intentionally not authored in this step.
- **User-value order:** Access/private raw project → approved reference style → approved cut → conversationally approved preview → consented reusable preferences → approved downloadable master. This is incremental delivery order, not a newly imposed on-screen learning-before-render gate.
- **Existing-code overlap:** Epics 3-4 both use cooked. and share review/revision contracts, but cutting has a separate editorial and approval boundary from styling. Keep that feedback/risk boundary while reusing shared contracts. Epics 2 and 5 share style identity/versioning but deliver distinct creation versus consented-learning outcomes. Epics 1 and 6 share entitlement configuration/usage but storage management and successful-render consumption remain separate domains with shared policy.
- **Avoid repeated layer work:** Do not create independent database/API/UI epic chains, duplicate quota models, or parallel style schemas. Extend the existing shared module when an outcome needs it, without requiring future stories or whole-schema setup in advance.
- **Release boundaries:** Intermediate epics can be demonstrated in development/staging. A production early-access release still requires all agreed core capabilities, qualified providers/runtime, applicable commercial terms, privacy/retention policy and acceptance evidence. No partial epic is represented as the complete launched editor.
- **No new product commitments:** The proposal does not select prices, discount amounts, file formats/codecs beyond the existing contract, reference upload byte limits, model/provider, UI library, timeline editor, admin console, retention period, new quota or reset schedule.

## Approval Checkpoint

Epic groupings and order are approved. This file records the approved structure; current story drafts are maintained in `epics.md`. Step 3 remains interactive and sequential. Story completion, sprint readiness, and implementation approval are not implied.
