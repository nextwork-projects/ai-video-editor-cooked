# Epic 5 Context: Save Approved Editing Preferences to the Selected Style

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let creators review reusable learning from an approved edit and explicitly decide whether it should guide future videos using the selected named style. Preserve the current video's corrections independently of that decision, and prevent learning from silently changing another style or an unreviewed style version.

## Stories

- Story 5.1: Propose Reusable Learning After Edit Approval
- Story 5.2: Consent to Save a Preference for Future Videos

## Requirements & Constraints

- Begin learning analysis only after explicit approval of the exact current edit revision. Analyze requested visual/audio corrections, distinguish reusable styling guidance from content-specific replacements, and present proposed learning before any persistent change. If there is nothing reusable, report that outcome without inventing a preference.
- When a request differs from a saved preference, ask whether it should also apply to future videos using the selected named style. A current-video instruction, edit approval, master approval, dismissal or silence cannot substitute for learning consent. Declining or leaving the proposal unanswered preserves the saved style and the correction already applied to the project.
- Save approved learning only to the account-owned named style selected for the edit. Later projects must be able to reuse that guidance without resubmitting original references or repeating the preference. Other styles remain unchanged.
- Incomplete, failed, stale or mismatched analysis cannot authorize a save. Offer retry or continuation without saving. Recomputed proposals require fresh review and approval.
- Demonstrate consented reuse and style isolation, including declining, unanswered proposals, conflicts and stale approvals. Reuse can be verified through subsequent previews; the early-access account allowance does not promise another final master. Numerical learning-quality or correction-effort targets are not approved.
- Planning sources remain draft and the product brief contains no substantive requirements. Preference inspection/undo, detailed question placement, learning/master ordering, saving learning without rendering, source retention and project-deletion effects remain unresolved; do not silently invent policies for them.

## Technical Decisions

- The proposed hosted architecture separates application-owned workflow state from asynchronous analysis workers. The application owns authorization, approval records, style publication and durable state. Worker or AI output is a proposal, never authority to change a style. No hosted framework, database, queue, AI provider or deployment stack is selected by these plans.
- Use immutable edit and learning-proposal revisions with explicit parents and exact-version approval checks. Bind approvals to the account, project or proposal, stage and revision; compare against current state transactionally. A newer cut invalidates derived approvals/proposals; a newer edit invalidates its approval and learning proposal; a proposal change invalidates its learning approval.
- Under the proposed style-versioning contract, edits pin an approved style version. Learning identifies the selected style and base version. An authorized save creates a new immutable version only if the base still matches. If another update won, show base/current/proposed differences and require review and approval of the recomputed change; never silently overwrite the newer style. Later projects can select the updated version without retroactively changing existing project revisions.
- Persist accepted analysis work and its dispatch together. Logical job identity and idempotent commands prevent duplicate work or publication on retries. Use bounded attempts and expiring leases; accept results only for the current attempt token, unexpired lease, live typed subject/generation and matching immutable input. Fence expired, superseded and deleted-subject work before publication. Retry classifications, budgets, concurrency and recovery schedules require configuration before production work.
- Define versioned learning request/result manifests before independently implementing application and worker boundaries. Carry account ownership, typed subject/generation, operation, immutable input/output and parent revision identities/checksums, attempt fence, artifact schema/kind, engine/model/configuration provenance and structured outcome. Publish only complete, validated results.
- Serialize project deletion with pending learning commits. The proposed design fences uncommitted project work if deletion wins; an already committed, explicitly approved style version remains independently account-owned. Finalize deletion and shared-source lifecycle policy before production use.
- Adapt existing rule/proposal and style-scope semantics without treating local taste files, generated skills or filesystem overrides as a hosted account catalog or consent ledger. Validate proposed actions and ownership at the service boundary. Keep transcripts, prompts, media and credentials out of routine logs; retention and third-party processing rules remain prerequisites.

## UX & Interaction Patterns

- Keep the approved edit revision and affected named style identifiable while showing proposed future changes. Distinguish learning review from initial style-analysis approval and master confirmation. Use specific save/decline actions and explain blocking reasons beside the affected result.
- Represent pending, failed, no-change, saved, declined and conflicting learning outcomes truthfully. Restore persisted stage/status after reconnect; stale results require refresh and review. Conflict review must show what would change before asking for renewed consent.
- Use plain action/outcome/next-step copy. Preserve English and Indonesian conversational intent without assuming full interface localization. Allow long style names and action labels to wrap.
- The proposed composition keeps preview and review context alongside each other when space permits, then stacks them at narrow widths. Use the shared design tokens for primary actions and style summaries. Keyboard operation, visible focus, associated labels/errors, significant state announcements without focus theft, zoom/reflow and reduced motion form a proposed WCAG 2.2 AA baseline requiring rendered verification.

## Cross-Story Dependencies

- Epic 2 supplies account-owned approved named styles and selectable style identity; Epic 4 supplies conversational correction history, pinned style provenance and exact edit approval. Epic 3's revision/approval contract must propagate invalidation through edits into learning.
- Story 5.2 consumes the reviewable, revision-bound proposal from Story 5.1 and requires current base-version validation before publishing the style update. Subsequent style selection/editing must consume the approved new version.
- Epic 1 supplies account authorization, durable project reopening and deletion fencing. Epic 6 shares the approved edit but has separate authorization and usage accounting. Learning and master branch order remains an explicit product/UX decision.
