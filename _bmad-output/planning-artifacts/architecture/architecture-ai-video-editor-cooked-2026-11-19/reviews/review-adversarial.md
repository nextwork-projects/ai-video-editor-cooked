# Adversarial consistency review — architecture spine

**Scope:** `ARCHITECTURE-SPINE.md` only. PRD and addendum were used as requirements context; existing local code was inspected only where relevant. Findings below identify behavioral or contract gaps that could let two builders produce different hosted behavior while satisfying the spine. No stack choices are proposed.

## Findings

### 1. Master reservation has no bounded retry/terminalization rule

- **Location:** AD-3, AD-4
- **Trigger:** A worker repeatedly fails, disappears after lease expiry, or reports an error whose retryability is disputed. AD-3 keeps retryable or abandoned attempts under the logical job; AD-4 retains the reservation for retryable failures and releases it only for terminal failure or cancellation, but defines neither the retry budget nor who/how decides that a job is terminal.
- **Guard:** Define retryable, abandoned, terminal, and cancellation outcomes; the authority and transition for each; and a bounded retry/lease-recovery policy. Specify that a terminal transition fences all attempts before releasing the reservation and records a stable user-visible outcome.
- **Potential consequence:** One implementation can retain an account's only allowance indefinitely; another can release it and allow a new request while an old attempt can still publish.

### 2. A second master command during an active reservation has no response contract

- **Location:** AD-4
- **Trigger:** The same account submits a new master command key while a reservation is active for the same or another approved revision. The spine only returns an existing outcome for duplicate requests with the *same* key and says at most one logical reservation may be active.
- **Guard:** Specify whether a different key joins the active job, receives its current status, or is rejected; define the scope of command-key uniqueness and how a later request is admitted after failure/cancellation.
- **Potential consequence:** Builders can disagree on whether the creator sees one in-flight request, an error, or a second queued request, and clients may retry in ways that strand or misreport the allowance.

### 3. One project does not define per-account active-work capacity

- **Location:** AD-6, AD-9
- **Trigger:** One account submits several previews, revisions, or style analyses concurrently. AD-6 limits saved projects, while AD-9 bounds worker concurrency globally; neither defines per-account active jobs, queued work, or fairness.
- **Guard:** Define per-account concurrency/queue behavior for each work class, including whether previews and revisions may overlap and how account limits interact with global worker capacity. If budgets are deferred, mark their resolution as a prerequisite for enabling production submission.
- **Potential consequence:** A single account can monopolize workers or accumulate unbounded costly work; separate implementations can enforce incompatible limits or allow races over the same project state.

### 4. Project-slot acquisition and interrupted creation are underspecified

- **Location:** AD-6; Structural Seed, first hosted verification slice
- **Trigger:** Two project-create/upload flows start together, or an account abandons creation after receiving an upload intent. The spine requires an atomic single-project invariant but does not state when a project becomes slot-owning or how an interrupted reservation expires/releases.
- **Guard:** Define the slot lifecycle and its atomic linearization point (including create, upload, validation, interruption, and deletion), and ensure concurrent create commands resolve to one stable project/slot outcome. Cover abandoned creation without evicting or overwriting an existing project.
- **Potential consequence:** Builders can count an upload intent, an incomplete project, or only a validated upload differently, causing excess projects, blocked accounts, or accidental replacement.

### 5. Deletion fencing covers master publication, not all project work or style mutation

- **Location:** AD-3, AD-6, AD-7
- **Trigger:** Project deletion races with a cut/style/preview worker, or with user-approved learning that writes to a separately stored style. AD-6 explicitly serializes deletion with master publication and asks to cancel pending project work, but does not define cancellation fencing or require project-liveness checks for other result publication and learning writes.
- **Guard:** Define deletion's transaction/fence for every project-scoped operation. Require workers to present the current attempt and project generation, reject results after deletion wins, and specify whether already-approved learning may still update the named style after its source project is deleted.
- **Potential consequence:** A late worker can recreate project artifacts or a style mutation can commit after the creator believes deletion removed the work; implementations may disagree about which race wins.

### 6. Deleting a project after master publication does not define the registered master's lifecycle

- **Location:** AD-4, AD-6
- **Trigger:** Master publication wins the deletion race, so the account's allowance remains consumed, and project cleanup then runs. The spine says to clean up recorded asset ownership/references but does not say whether the registered master/download remains available, is deleted with the project, or has an independent retention owner.
- **Guard:** Define the master artifact's owner and deletion relationship to the project, including download authorization after project deletion and cleanup/reconciliation behavior. Preserve account-level consumption regardless of the chosen artifact-retention policy.
- **Potential consequence:** One build can preserve the user's paid-for output while another deletes it during project cleanup, even though both correctly retain quota consumption.

### 7. Reference assets have no authoritative owner/lifetime across styles and projects

- **Location:** AD-6, AD-7
- **Trigger:** Uploaded reference videos or retrieved Instagram source records are used to create a reusable style, then the originating project/style is deleted or reused by another project. AD-6 scopes upload intents by account and purpose; AD-7 versions styles and records coverage, but neither defines whether source media belongs to the style, project, or both, or how shared references are retained/deleted.
- **Guard:** Specify ownership and reference edges for uploaded and retrieved source assets, the lifetime of source media versus derived style records, and deletion behavior when an asset is shared. Enforce account scoping on every read and cleanup operation.
- **Potential consequence:** Builders can either erase source evidence needed by a reusable style or retain media that another implementation deletes, with inconsistent privacy and storage outcomes.

### 8. Preview and master artifacts lack an explicit type/registration boundary

- **Location:** AD-2, AD-4, AD-8
- **Trigger:** Preview rendering uses the same renderer or dispatch/result path as master rendering, including speculative rendering noted in the addendum. The rules say previews cannot publish/consume and master requires an explicit request, but the worker manifest/result contract does not identify an artifact as preview versus master or specify which service operation may register it as downloadable.
- **Guard:** Make work kind and artifact kind explicit, bind master publication to a persisted authorized master intent and its exact approved revision, and make preview artifacts ineligible for master registration/download regardless of worker claims.
- **Potential consequence:** A preview can be surfaced as a final master or a preview retry can affect quota if builders infer artifact status from filenames, renderer output, or UI state differently.

### 9. Revision changes lack a complete approval-invalidation matrix

- **Location:** AD-2
- **Trigger:** A revision is created after cut approval, edit approval, or learning analysis, or an edit changes without recutting. Exact-revision approval and recut invalidation are stated, but the spine does not enumerate which revision-producing mutations invalidate which downstream approvals/proposals or what current-stage state becomes.
- **Guard:** Define a stage-to-input-revision approval matrix and invalidation rules for recut, style-plan revision, asset/audio changes, learning proposal revision, and approval withdrawal. Keep a requested master pinned to its approved revision while preventing stale approval from authorizing new work.
- **Potential consequence:** Builders can preserve an approval across a change in one path and invalidate it in another, advancing different workflows from identical creator actions.

### 10. Style-version conflict handling has no commit/recovery outcome

- **Location:** AD-7
- **Trigger:** A learning proposal passes user consent but its base style version is no longer current. AD-7 requires a version check and says to surface conflicts, but does not state whether the write fails, is rebased, or requires a new proposal and approval.
- **Guard:** Define the conflict transition and allowed resolution: no silent last-writer-wins; identify the current/base versions and require explicit re-review/re-approval whenever the proposed change is recomputed or rebased.
- **Potential consequence:** Concurrent projects can overwrite each other's approved preferences or produce incompatible user-visible outcomes for the same conflict.

### 11. Instagram retrieval below the target has no proceed/fallback decision

- **Location:** AD-7
- **Trigger:** Fewer than approximately 10-15 latest videos/Reels are accessible, or retrieval is only partially successful. The spine requires coverage disclosure and says to follow FR-4, while FR-4 leaves sufficiency of a smaller set open and offers the upload route.
- **Guard:** Define whether style analysis may proceed with a disclosed smaller set, must request more material, or must offer/require uploaded references; preserve actual recency, count, and inaccessible-source coverage in the result and approval record.
- **Potential consequence:** Builders can silently accept different evidence thresholds or block/fallback inconsistently while each claims to support FR-4.

### 12. The 2,000,000,000-byte boundary lacks transfer/rejection cleanup semantics

- **Location:** AD-6
- **Trigger:** An upload crosses the limit during transfer, reports misleading client metadata, is interrupted, or passes the size check but fails media validation. The spine accepts up to the exact byte limit and checks object size at finalization, but does not bind transfer-time enforcement, partial-object cleanup, or preservation of an existing project on rejected replacement attempts.
- **Guard:** Define authoritative stored-byte measurement (inclusive maximum 2,000,000,000), server-side enforcement through the full transfer path, cleanup of rejected/abandoned partials, and a no-commit/no-slot/no-job/no-quota side-effect rule for invalid uploads. Preserve existing project data on rejection.
- **Potential consequence:** One implementation can accept over-limit uploads via a transport path or leave billable orphaned media; another can reject valid boundary-sized uploads or damage the current project on failed replacement.

### 13. Paid-grant and waitlist event transitions are not fully bound

- **Location:** AD-5
- **Trigger:** Payment, waitlist, or administrative grant events arrive late, duplicated, reversed, or for an email/account that has changed. The spine separates predicates and requires verified payment state, deduplication, and permitted transitions, but does not identify the authoritative identity binding or transition outcomes for activation, reversal, expiry, and loss of admission; the PRD leaves commercial terms open.
- **Guard:** Define the event-to-account binding and allowed grant state transitions (including fail-closed behavior before unresolved terms are approved), and state what happens to existing projects and queued work when a grant becomes inactive.
- **Potential consequence:** Builders can grant access at different lifecycle points or revoke access/data differently after the same webhook or waitlist update.

### 14. Data-erasure obligations are deferred without a deletion contract

- **Location:** AD-6, AD-9; Deferred
- **Trigger:** A creator deletes a project/account or an operational cleanup runs. The spine calls for ownership-aware cleanup and says media retention/erasure, backups, third-party processing, and recovery policy must be set before production, but does not define the logical-deletion state, erasure inventory, backup treatment, or deletion acknowledgements across workers/providers.
- **Guard:** Before production, define a data inventory and deletion contract covering raw footage, references, transcripts/prompts, previews, exports, derived artifacts, logs, provider copies, backups, and account-level quota records; distinguish logical unavailability from physical erasure and record completion/failure.
- **Potential consequence:** Independent implementations can claim deletion while retaining different user data or erase account-level quota/audit evidence that must survive project deletion.

### 15. App/worker boundary names responsibilities but not interoperable command/result contracts

- **Location:** AD-1, AD-3, AD-8; Consistency Conventions
- **Trigger:** A worker claims work, reports progress, or submits a result. The spine lists concepts across sections—owner, operation, input revision, attempt token, engine/schema version, artifact IDs, validation, and job outcomes—but does not define a common request/result contract or which component is authoritative for validation, retry classification, cancellation, and state transition.
- **Guard:** Specify the minimum versioned boundary fields and semantics for every job class: tenant/subject IDs, immutable inputs, operation/work/artifact kinds, attempt/lease fence, cancellation state, structured terminal/retryable failure, output manifest/provenance, and app-side revalidation/publication. Workers must never mutate workflow, entitlement, or style records directly.
- **Potential consequence:** Separately built app and workers can disagree on what constitutes a complete/stale result, retryable failure, or publishable artifact, defeating the stated shared workflow contracts.
