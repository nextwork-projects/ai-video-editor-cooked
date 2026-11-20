# Final adversarial review — architecture spine

**Scope:** Current `ARCHITECTURE-SPINE.md`; PRD and addendum used only as requirements context. Compared against the prior adversarial report. The quota reservation/consumption boundary, master retry terminalization and reservation release, revision-bound approvals, project deletion fencing and retention gates, style-version conflict handling, and private master-candidate publication are materially addressed. The remaining findings below are concrete seams where independently built app/worker units could still behave incompatibly or where a production path is not safely gated.

## Findings

### 1. Expired worker leases do not explicitly invalidate completion authority

- **Location:** AD-3
- **Trigger condition:** A worker returns after its lease expires but before recovery claims a new attempt or invalidates the old token. Completion requires a current attempt token and live owner/generation, but does not explicitly require that the attempt's lease is still live at the completion transaction.
- **Guard snippet:** Require `lease_expires_at > now` and atomically verify the current attempt token, lease, owner/generation, and input revision when accepting completion; lease expiry alone must make the attempt ineligible.
- **Potential consequence:** One application may accept a result after its lease deadline while another rejects it, allowing an expired attempt to win a race against recovery or cancellation.

### 2. Fencing scope is project-specific although some jobs have no project

- **Location:** AD-3, AD-7
- **Trigger condition:** Standalone reference/style analysis or a first-style proposal runs without a project, while AD-3 requires a project generation for each attempt. The contract names a generic subject but does not define the liveness generation for a style/proposal subject or how a superseded/deleted proposal fences its work.
- **Guard snippet:** Bind each job to a typed subject and that subject's monotonic generation (project generation for project work; style/proposal generation for style work); define the tombstone/supersession check for each subject class in the claim and completion contract.
- **Potential consequence:** A style-analysis worker and application can disagree on what fences a late result, potentially publishing analysis for a replaced proposal or applying project deletion rules to unrelated account-owned style work.

### 3. Reference-upload limits lack a production enablement gate

- **Location:** AD-6; Deferred, “Accepted input codecs and reference upload limits, preview budgets, and performance targets”; PRD FR-4/Q5
- **Trigger condition:** The 2,000,000,000-byte rule is the raw-footage limit, while reference uploads (3–6 videos) have unresolved per-file/aggregate limits. The deferred row records the open decision, but does not explicitly block enabling the upload/fallback route until those limits and transfer enforcement are configured.
- **Guard snippet:** Keep reference upload disabled in production until per-file and aggregate byte/count limits, server-side enforcement, partial cleanup, media validation, and worker resource budgets are set and tested; do not infer that the raw-footage cap applies to references.
- **Potential consequence:** Two deployments can impose different limits, or a production fallback can accept unbounded media and storage/processing exposure despite both satisfying the stated raw-footage rule.

### 4. Reference media is not explicitly restricted to style analysis

- **Location:** AD-6 to AD-8
- **Trigger condition:** The spine separates references from footage and validates asset ownership/selected traits, but does not say that reference videos are analysis-only and cannot be used as output footage/audio or copied with a creator's identity/branding. Account ownership of an uploaded reference would satisfy the current ownership check.
- **Guard snippet:** Carry a purpose label (`raw_footage`, `style_reference`, or creator-authorized output asset) through the worker contract; permit style references for trait analysis only and reject their frames, audio, voice, identity, and branding as output content unless separately authorized.
- **Potential consequence:** Independent workers can treat the same reference as either style evidence only or eligible b-roll/audio, violating the PRD's reference boundary and creating privacy/rights exposure.

### 5. Worker artifact manifests do not define complete stage outputs

- **Location:** AD-2, AD-3, AD-8; Structural Seed
- **Trigger condition:** The contract lists artifact kinds, IDs, checksums, and immutable input IDs, but does not require a per-work-kind output manifest or bind that manifest to the resulting immutable cut/edit/preview revision. Only final-master media validation is specified. App and worker teams can therefore disagree about which artifacts constitute a complete successful stage result.
- **Guard snippet:** Define per-operation required artifact roles/schema and validation, and include the immutable output revision ID and parent/input revision in the manifest. The app should register a stage result only after the complete manifest passes validation; keep staged candidates distinct from reviewable and master artifacts.
- **Potential consequence:** A worker can report success with a partial or differently shaped cut/edit result that another app implementation cannot reopen, revise, or safely associate with the creator's exact approval.

## Review result

Five remaining divergence holes. Other examined areas are either stated as enforceable rules or explicitly blocked by a pre-production gate; no additional findings are carried forward from the earlier report solely because they remain deferred.
