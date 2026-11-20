# Epic 1 Context: Enter kembar and Manage a Private Video Project

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Give an eligible waitlist creator a private place to work: passwordless mailbox-verified sign-in, waitlist eligibility separate from paid access, one reopenable saved project, validated intake of one raw footage file, and deletion that frees capacity without touching render history. The epic also establishes the configurable account/program policy for project capacity and master-render allowance, so later epics, especially final rendering, enforce one decision rather than re-deriving it. All of it must be testable without the editing pipeline.

## Stories

- Story 1.1: Configure and Resolve Account Entitlements
- Story 1.2: Verify Waitlist Email Access
- Story 1.3: Enforce Paid Early-Access Admission
- Story 1.4: Claim One Private Saved Project Slot
- Story 1.5: Upload and Validate One Raw Footage File
- Story 1.6: Delete a Project Without Resetting Render Usage

## Requirements & Constraints

**Three separate access predicates.** Production editing needs actual landing-page waitlist membership (not a self-declared email), mailbox-verified identity, and an active paid entitlement. None substitutes for another; no login, checkout redirect, or admin action bypasses waitlist eligibility. Paid terms (price, concession, renewal, refunds, invitation policy) are undecided; show a pending state rather than inventing them. Staging grants must not touch production entitlements.

**Passwordless sign-in.** A link goes only to the waitlist-registered email. Requesting a link or typing an email creates no session. Invalid or expired links authenticate nobody, leak no private detail, and allow a fresh request. Link expiry/replay, session lifetime and rotation, sign-out, rate limits, and recovery are pre-production gates.

**One effective policy, enforced once.** Capacity and master allowance are independently configurable, versioned, account/program-scoped policy, not constants in UI, service, or worker code. Enforcement, worker authorization, and displayed quota resolve the same policy; usage is stored separately so policy changes never erase consumption. Defaults: one saved project and one successful master render per account for all of early access, never reset by deletion, month, download, preview, revision, or failure. A scoped policy change must not auto-delete work or reset usage.

**Project capacity.** At the limit, a create request says the existing project must be deleted first; it never overwrites, evicts, or creates a second project, even under concurrent or retried commands. Creation atomically claims a slot, and an idempotent retry returns the same project. Reopening restores stage, instructions, source ownership, and available results. Other accounts cannot discover it.

**Raw footage intake.** One source file at or below 2,000,000,000 bytes inclusive, enforced server-side across the whole transfer path plus media validity, not browser-only. Rejection (oversize, invalid, multiple) preserves existing data, starts no job, consumes no master allowance, claims no extra slot, and offers retry; rejected or interrupted partials are cleaned. This is a file-size limit, not a duration cap; references are a separate input class.

**Deletion.** Explicit creator action, never automatic cleanup. Confirmation names the project and its resolved consequences. Cancel or failure keeps project and slot; success frees the slot while account master usage stays unchanged. Late work cannot publish against a deleted project. The delete transition is serialized against project work and master publication, and reports completion or failure honestly, distinguishing lost access from physical erasure.

## Technical Decisions

- Modular monolith plus separately deployed async media workers behind ports/adapters. A transactional relational database owns accounts, workflow state, approvals, jobs, and entitlement; private object storage holds media; queues only signal work. Framework, database, queue, storage, identity, payment, and worker host are **not selected**; resolve before stack-dependent work.
- The application, never a worker, owns identity, eligibility, grants, entitlement, ownership checks, and publication. Workers get account-scoped references and cannot widen access.
- Policy and usage are separate records keyed by account and program, independent of project lifetime. Project slots and deletion carry a monotonic generation/tombstone so stale uploads, jobs, and results are fenced rather than reviving deleted work.
- Persist work with its dispatch record in the accepting transaction; use logical job identity and idempotency keys for retries, and optimistic version checks for approvals.
- Media transfers use account- and purpose-scoped, time-limited upload intents. Count stored bytes server-side, finalize only after ownership, exact size, and media validation, and tag purpose (`raw_footage` vs `style_reference`) so material cannot cross roles.
- Empty or interrupted creation needs a decided slot linearization point and recovery behavior before production, and must never evict a project holding footage.
- Isolate development, staging, and production state, credentials, media, and integrations; integrate waitlist records without importing the landing repository's history. Logs carry opaque identifiers only: no media, transcripts, prompts, or sign-in credentials.

## UX & Interaction Patterns

- **Access** distinguishes checking, link sent, authenticated, eligibility denied, paid access pending/unavailable, and invalid or expired link. Always show the accurate next step and never imply that entering an email signed the creator in.
- **Saved work** distinguishes loading, empty slot, and occupied slot, shows reopen and delete actions for the project, and presents storage status separately from render usage. Replacement is blocked while deletion is pending.
- **Project setup/upload** states the 2 GB limit before selection, labels source versus references, offers a visible file picker with optional drag-and-drop, shows determinate or indeterminate progress, and surfaces inline recoverable errors. Never rely on drop alone.
- **Deletion confirmation** names the project and consequence, offers cancel, and is distinct from master confirmation. Dismissal never implies approval.
- Keyboard and focus: sign-in, file picker, and dialogs work without a pointer; focus enters dialogs, Escape dismisses, and focus returns to a surviving control. Errors and limits attach to inputs; significant changes are announced without stealing focus.
- Use brand tokens (dark workspace, Sky action with Ink text). Quota copy derives from policy and remaining usage, never hardcoded. Target WCAG 2.2 AA with verified contrast, reflow, and reduced motion.

## Cross-Story Dependencies

- 1.1's policy and usage model underpins 1.4 (slot claim), 1.6 (usage-preserving deletion), and Epic 6 (render consumption). The usage ledger exists even though master generation comes later.
- 1.2's authenticated account is required by 1.3–1.6; every project, media, and ownership check resolves from it. 1.3 gates editing actions without paid entitlement.
- 1.5 depends on 1.4 for the slot; 1.6 must fence in-flight uploads and jobs.
- Epic 2 consumes this epic's identity, access checks, and private media primitives; a style need not exist to save or inspect footage here.
- Still gated externally: stack/provider choice, waitlist/payment/session terms, media and reference limits, master retention after deletion.
