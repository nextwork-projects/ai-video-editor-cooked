---
name: kembar hosted editor
type: architecture-spine
purpose: build-substrate
altitude: feature
paradigm: Modular monolith with asynchronous workers and ports and adapters
scope: Hosted early-access editor from waitlist sign-in to master download
status: draft
created: 2026-11-19
updated: 2026-11-19
binds: [FR-1 to FR-22]
sources:
  - ../../prds/prd-ai-video-editor-cooked-2026-11-17/prd.md
  - ../../prds/prd-ai-video-editor-cooked-2026-11-17/addendum.md
companions: []
---

# Architecture Spine for kembar early access

## Design Paradigm

[ASSUMPTION] Use a modular monolith for the hosted application and deploy media workers separately. A transactional relational database holds accounts, workflow state, approvals, work records, and render entitlement. Private object storage holds media and engine artifacts. The hosted application and workers share workflow contracts. Adapters connect the engine, AI, reference retrieval, identity, and payments.

```mermaid
flowchart LR
    Browser[Creator browser] --> App[Hosted application]
    Browser -->|Scoped media transfers| Store[Private object storage]
    Waitlist[Landing waitlist] -->|Eligibility records| App
    App --> DB[Transactional database]
    App -->|Committed work| Dispatch[Durable dispatch]
    Dispatch --> Worker[Media workers]
    Worker --> Cooked[cooked. engine adapter]
    Worker --> Models[AI and reference adapters]
    Worker --> Store
    Worker -->|Validated stage result| App
    App --> Store
    App --> Vendors[Email and payment adapters]
```

Arrows show communication. The hosted application owns database writes and exposes a private interface for workers to claim jobs, report progress, and submit results. Workers depend on that interface and the engine contracts. Workflow modules depend on service ports. Provider adapters implement those ports.

## Invariants & Rules

### AD-1 Hosted orchestration wraps the reusable engine

- **Binds:** FR-7, FR-11, and the repository boundary in `docs/UPSTREAM-SYNC.md`.
- **Prevents:** The local launcher, dashboard, and filesystem assuming ownership of hosted jobs and user state.
- **Rule:** Hosted workflow modules own authorization, approvals, revision state, and dispatch. Run the engine behind a worker adapter. Reuse cut, style planning, validation, and rendering from the fork. Keep the production landing deployment independent and integrate through its waitlist records.

### AD-2 [ADOPTED workflow gates] Approvals apply to exact revisions

- **Binds:** FR-2, FR-5 to FR-10, FR-15 to FR-16, FR-22.
- **Prevents:** A stale preview, chat interpretation, or worker completion advancing a different revision.
- **Rule:** Keep immutable cut, edit, and learning-proposal revisions with explicit parents; preserve the uploaded raw footage as immutable source. A stage approval names the account, project or style proposal, stage, and exact revision. The workflow compares that revision with the current state in the same transaction. Cut approval gates styling. Edit approval gates learning analysis and makes the approved revision eligible for final-render confirmation. A new cut invalidates approvals and proposals derived from that cut. A new edit invalidates that edit's approval, learning proposal, and any not-yet-dispatched master authorization. A learning-proposal edit invalidates only that learning approval. A requested master remains pinned to its approved revision. Before confirming a final render, disclose that a successful master consumes the account's only early-access allowance and that another revised master is not included. The explicit master request authorizes rendering and quota reservation. Drafts and previews cannot publish as masters. A successful validated master is the only event that consumes the account allowance; failure leaves it available. An exhausted allowance returns a clear final-render-unavailable state and preserves project preview/revision access. Explicit learning approval alone authorizes persistent style changes. A project deletion invalidates all project work; a style write already committed remains a separately approved style version.

### AD-3 Dispatch survives retries and worker restarts

- **Binds:** Cut, reference analysis, style editing, previews, learning analysis, and master rendering.
- **Prevents:** Lost jobs after an accepted command or duplicate/stale results advancing state.
- **Rule:** Persist work and its dispatch record in the transaction that accepts the triggering transition. Derive logical job identity from operation, immutable input revision or intent, and subject. Redeliveries reuse that job. A worker claims each attempt with an expiring lease, project generation, and unique attempt token. Completion requires the current token, live owner/generation, and matching input revision. Duplicate, expired, deleted-project, and superseded results cannot create or publish artifacts or change styles. The workflow, not a worker, classifies attempt failure as retryable, terminal, or cancelled. Retries are bounded by configured attempt/lease limits; exhaustion becomes terminal. Production work is disabled until those limits and recovery schedules are configured. A terminal/cancelled transition invalidates all outstanding attempt tokens before releasing a render reservation. Report pending, retrying, terminal, cancelled, and successful outcomes from persisted job state. The worker boundary uses a versioned request/result contract containing account, subject, operation/work kind, immutable input IDs/checksums, engine/config/schema provenance, attempt fence, artifact kinds/IDs/checksums, and structured outcome. The application revalidates results and is the only component that publishes workflow, style, entitlement, or master state.

- **Resolution gate:** Before enabling a production job class, specify retryable/terminal/cancelled failure categories, retry budget, lease-expiry recovery, and the visible terminal outcome. A terminal transition fences old attempts before releasing its render reservation. Configure per-account concurrency and queue fairness for cut, analysis, previews, learning, and master work before production submissions.

- **Lease fence:** Completion must atomically verify `lease_expires_at > now` alongside current attempt token, subject generation, and input revision. Lease expiry makes the old attempt ineligible even before recovery claims a replacement. Recovery atomically invalidates that attempt token before requeueing or terminalizing the logical job.

- **Typed-subject fence:** Every job declares exactly one typed subject: project, style proposal, or named-style version. Each subject has a monotonic generation/tombstone. Claim and completion verify its live generation. Superseding/deleting a proposal fences its analysis job; deleting a project fences project work but does not implicitly delete an independently approved account style.

  For standalone style analysis, use the style-proposal generation rather than requiring a project. For an authorized master, match its pinned master intent and input revision; a later edit alone cannot retarget that job. Project deletion still cancels it under AD-6.

### AD-4 The account owns master-render entitlement [ADOPTED quota; reservation design proposed]

- **Binds:** FR-12, FR-18, FR-22, and the failed-render guardrail.
- **Prevents:** Concurrent master requests producing two official outputs or project deletion replenishing the allowance.
- **Rule:** Key entitlement by account and early-access program, independent of project lifetime. In one transaction, check paid/waitlist access, the approved edit revision, and entitlement, then reserve the allowance and create its job. Only one logical reservation may be active. A repeated command with the same idempotency key returns its existing job/outcome. A different master command while a reservation is active returns that active job/status and does not queue another. Workers stage private candidate outputs with artifact kind explicitly set to `preview` or `master_candidate`; only the application can register a master after an authorized master intent, current fence, active project, output validation, and durable object write. That transaction consumes the allowance. Retryable failures retain the reservation for the same job up to the configured bound. Terminal failure or cancellation invalidates all attempts first, then releases the reservation without consumption. A subsequent explicit master request may then be accepted if the allowance remains unused. If deletion wins before publication, reject the result and clean the staged candidate without consuming the allowance. Downloads reuse the registered master while retained and authorized. Duplicate requests with the same command key return the existing outcome. Previews cannot publish as masters or mutate entitlement.

- **Reservation response:** Retryable failures retain the same reservation only within the configured retry bound. When attempts are exhausted, mark the master job terminal, fence all attempts, release the reservation, and return a stable failure explanation. A new explicit request after that transition may reserve the still-unused allowance. A distinct request during an active reservation receives that job/status instead of creating or queueing another master.

- **Master retention:** A successful master is registered as a project-owned artifact. If its project is deleted, it follows the project deletion/retention policy; the account-level quota record remains consumed either way. The creator must be told if deletion removes access to their only master. The retention window is unresolved and blocks production deletion.

### AD-5 [ADOPTED access predicates] The application owns identity, eligibility, and access decisions

- **Binds:** FR-17, FR-20, FR-21 and all account-owned resources.
- **Prevents:** A login, claimed waitlist address, or checkout redirect granting access on its own.
- **Rule:** Verify mailbox control through email-link sign-in and match eligibility against the landing waitlist. Waitlist eligibility, verified identity, and paid early-access entitlement are separate predicates. Production editing requires all three; checkout or an external payment result alone cannot bypass waitlist eligibility or mailbox authentication. Resolve the authenticated account on the server. For each protected action, verify ownership and the relevant access grant. The application derives paid grants from verified payment state and validates controlled administrative grants against explicit production policy. Deduplicate external events and validate their permitted state transitions. Charge, admission, and expiry policies govern those grants. Workers receive account-scoped work references and cannot create or widen grants. Staging uses isolated test grants and never changes production entitlements.

### AD-6 [ADOPTED one-project and 2 GB limits; upload design proposed] Project and media ownership survive interruptions

- **Binds:** FR-14, FR-18, FR-19 and FR-22.
- **Prevents:** Simultaneous project creation, oversized footage entering the engine, and stale jobs recreating deleted projects.
- **Rule:** [ASSUMPTION: proposed slot timing] An explicit successful project-create command, not authentication or a transient upload intent, claims the account's one saved-project slot. Return the same project on retry; concurrent creates cannot create a second slot. An abandoned empty project releases its slot only on explicit creator deletion or after an upload/project-creation lease expires; the lease duration and recovery UX must be configured before project creation is enabled in production. Use account- and purpose-scoped upload intents for private media transfer. Count actual stored bytes server-side and stop/reject transfers above 2,000,000,000 bytes. Remove rejected or abandoned partials. Finalize raw footage only after ownership, exact size, and media validity checks. A failed/invalid upload does not replace project data, start a job, or consume master entitlement. Do not reject valid in-limit footage solely because of duration; queue it asynchronously within resolved infrastructure budgets. Separate reference uploads from footage. [ASSUMPTION] Serialize deletion with every project job, learning commit, and master publication using a project generation/tombstone. If deletion commits first, later results cannot publish and unconsumed reservations are released; if an approved style update commits first, it remains an account-owned style change. Deletion frees the project slot; cleanup uses recorded ownership and references. Whether a registered master remains downloadable after project deletion is unresolved and must be decided before enabling project deletion in production. The account render record is never deleted with the project. The UI reports service outcomes.

- **Project-slot gate:** Select and test the slot linearization point and empty-project lease expiry/recovery behavior before production creation is enabled. Lease expiry cannot evict an uploaded or otherwise active project. Failed validation preserves any existing project data and cannot leave an unbounded occupied slot.

- **Deletion/privacy gate:** Before production deletion, define a data inventory and completion contract for footage, references, transcripts/prompts, previews, master exports, derived artifacts, worker scratch, logs, provider copies, and backups. Distinguish logical unavailability from physical erasure and report deletion completion/failure. Define source-asset retention while a saved style references it.

- **Reference-upload gate:** The raw-footage 2 GB limit does not apply to reference uploads. Keep the upload fallback disabled in production until per-file and aggregate byte/count limits, server-side enforcement, partial cleanup, validation, retention ownership, and worker budgets are defined and tested.

### AD-7 [ADOPTED style approval and explicit learning consent; versioning proposed] Approved styles are versioned independently of projects

- **Binds:** FR-3 to FR-5, FR-9 to FR-11, FR-15 to FR-16.
- **Prevents:** Partial reference retrieval appearing complete or a requested project change silently affecting later projects.
- **Rule:** Style analysis records instruction scope, source coverage, inaccessible material, and account-owned source-asset references. Support approximately 10-15 latest Instagram videos/Reels and the 3-6-video upload route. If fewer than the target are accessible, disclose the actual set and offer the upload fallback; whether a disclosed smaller set can proceed without upload remains unresolved and must be set before production Instagram analysis. A first style remains a draft until the creator approves the exact analysis result and its name; only then can it be selected for projects. A project pins an approved style version when it starts editing. A learning proposal names the selected style and its base version. When a current-video request differs from a saved preference, ask whether to apply it only to this project or also to the selected style. Use explicit consent and a version check to create a new style version. If the base version changed, do not last-write-wins: show the base/current/proposed change and require re-review and re-approval of any rebased proposal. Later projects can select the new version. Current-project revisions retain their project scope unless the creator approves applying a change to the saved style. Uploaded/retrieved source assets are private and account-scoped. Their retention or deletion while referenced by a reusable style requires an explicit media-retention policy before production.

- **Reference-purpose boundary:** Carry a purpose label such as `raw_footage`, `style_reference`, or `creator_authorized_asset` through the worker contract. A `style_reference` is evidence for abstract editing traits only; it cannot become output footage, audio, voice, identity, or branding. Only separately authorized assets may enter planning/rendering.

### AD-8 [ADOPTED cut/edit behavior; contract design proposed] Version the engine inputs and outputs

- **Binds:** FR-1 to FR-14, FR-16, FR-22.
- **Prevents:** Unvalidated model proposals, local paths, or an engine upgrade changing the meaning of an approved edit.
- **Rule:** Workers translate validated inputs into pinned engine artifacts and return result manifests with artifact kind, schema version, immutable input revision/checksums, cooked. build commit, worker-image/dependency digest, behavior-affecting configuration, prompt/model identifiers and model/license selection, and output artifact IDs/checksums. The AI proposes structured edit actions. The worker validates action types, ranges, asset ownership, and selected reference traits. The workflow alone decides authorization and approval. Preserve the adopted cutting behavior from the PRD addendum's cooked. baseline, raw source, manual restorations, and approved corrections across rebuilds. Engine upgrades cannot silently change editorial behavior; baseline changes require an explicit product decision. Carry creator-approved controls for automatic choices through worker inputs and results; a disabled choice is not executed. Emit the final master without a kembar watermark. Run media tools in isolated per-attempt scratch directories. Validate final playable MP4, 9:16 orientation, and dimensions up to 1080 x 1920 before the application registers a `master` artifact. Missing production model/license configuration fails closed.

- **Stage-manifest closure:** Define required artifact roles/schemas, immutable output revision IDs, and parent/input revision IDs for each cut, edit, preview, learning proposal, and master job. The application publishes a stage result only when the complete manifest is present and validated; staged candidates are never reviewable revisions or masters.

### AD-9 Separate runtime environments and record job outcomes

- **Binds:** Deployment, operations, access, and media lifecycle.
- **Prevents:** Tests changing real quota or customer data and long-running jobs consuming all web capacity.
- **Rule:** Use isolated development, staging, and production state, credentials, media, and integrations. Deploy the hosted application and workers independently of the landing page. Bound global and per-account concurrency for cut, analysis, preview, and master work before production submission; queue admitted work fairly. Record queue age, job outcomes, retries, preview/master durations, engine/model/config provenance, and quota transitions using opaque identifiers. Keep media, transcript text, prompts, and sign-in credentials out of routine logs. Use ownership-aware cleanup and reconciliation for artifacts and expired jobs. Before production, verify backup restoration, alert delivery/ownership, rollback safety, schema compatibility across app/worker versions, resource/retry budgets, privacy/deletion completion, and explicit operator recovery objectives. Keep targets configurable until operational owners set them. Before enabling production sign-in, define link expiry/replay, session lifetime/rotation, sign-out, rate limits, and recovery policy. Before payment activation, define technical failure classes and require that failed final renders neither consume the allowance nor incur a render charge under FR-21's guardrail.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Authority | Database transactions govern state. Object storage represents immutable content. Queue messages signal available work. |
| Identifiers | Use stable internal IDs for accounts, projects, revisions, styles, jobs, and artifacts. Bind actor, owner, and version explicitly on cross-boundary requests. |
| Media | Issue time-limited upload or playback/download authorization for the required account, object, and action. Resolve user-visible progress and results from stored workflow state. |
| Commands | Use optimistic version checks for approvals and idempotency for retryable commands. Keep failures distinguishable from pending work, quota exhaustion, and stale revisions. |

## Structural Seed

The engine adapter starts from the checked-in cut scripts, style planner, and renderer. The adopted cutting baseline is repository commit `ffca7c70a0c9e5a8a2488d08a9e6860a0d13bcd9`, recorded in the PRD addendum; later behavior-changing updates require explicit product approval. The cut scripts consume `words.raw.json` and removal decisions in `spans.json`, then produce retimed `words.json`. The style path generates validated `plan.json` for previews and master rendering. The [renderer manifest](../../../../plugins/ai-editor/remotion/package.json) records the current checkout's Remotion `4.0.530` pin. Verify production compatibility, license terms, and image/runtime requirements during the hosted spike.

This checkout baseline is evidence for the reusable engine only; it does not select the hosted web, database, queue, object store, model, identity, or deployment stack. In particular, the hosted worker image, local media filesystem assumptions, and production license/operating terms for rendering dependencies remain unverified.

```text
Hosted application
  Identity and waitlist eligibility
  Access grants and master entitlement
  Projects, revisions, approvals, and jobs
  Named styles and learning proposals
Worker runtime
  Reference and AI adapters
  cooked. engine adapter
  Media validation and artifact publication
```

### Workflow stage outline

The two post-edit branches are intentionally shown without selecting which one must happen first; the PRD leaves that ordering to UX design.

```mermaid
flowchart TD
    subgraph Style setup
        Reference[Instagram latest 10-15 or upload 3-6]
        Instructions[Creator specifies traits]
        Reference --> Analysis[Analysis draft with coverage]
        Instructions --> Analysis
        Analysis --> StyleReview[Creator reviews and approves named style]
        StyleReview --> ApprovedStyle[Reusable approved style version]
    end
    ApprovedStyle --> Select[Select saved style for video]
    Select --> Raw
    Raw[Validated raw footage] --> Cut[Cut proposal]
    Cut --> CutReview[Creator reviews and approves cut]
    CutReview --> Edit[Styled edit proposal]
    Edit --> EditReview[Creator reviews and approves edit]
    EditReview --> Learning[Analyze learning proposal]
    Learning --> LearnReview[Creator approves or declines style save]
    LearnReview --> StyleVersion[Publish named style version if approved]
    EditReview --> MasterConfirm[Disclose one account render and request confirmation]
    MasterConfirm --> MasterJob[Reserve allowance and queue master]
    MasterJob --> Success[Publish validated master and consume allowance]
    MasterJob --> Failure[Record failure and release reservation]
```

### First hosted verification slice

1. Use a staging waitlist account and a test access grant. Upload one footage file and 3-6 reference videos. Exercise the actual hosted transfer path at the 2 GB footage boundary and verify clean rejection above that limit.
2. Create and approve a named style, run the cut through the worker, approve it, and revise a styled preview through chat. Verify approval gates, artifact replay, and style-scoped consent with English and Indonesian fixtures.
3. Cold-start the production-image candidate with empty caches and scratch space. Run the actual cut → plan → preview path, retry once on a different worker, and record exact engine/model/config provenance. Test supported and rejected media; missing commercial model/license configuration must fail closed.
4. Approve a master, simulate dispatch redelivery and interruption, then verify one playable downloadable result. A failed attempt leaves the allowance available. Concurrent submissions publish at most one master. Deleting the project frees its slot and preserves account-level consumption; verify the selected master retention policy.
5. Compare captioning, visual selection, music, sound effects, style matching, cut restoration, and user-disabled automatic choices against the adopted cooked. baseline. Verify the registered final master has no kembar watermark. Record intentional differences as explicit product decisions.

## Capability Map

| Requirement | Owner | Rules |
| --- | --- | --- |
| FR-1 to FR-3, FR-6 to FR-8, FR-11 to FR-13 | Workflow and media workers | AD-1 to AD-3, AD-8 |
| FR-4 to FR-5, FR-9 to FR-10, FR-15 to FR-16 | Styles module and analysis workers | AD-2, AD-3, AD-7, AD-8 |
| FR-14, FR-18 to FR-19 | Projects and media | AD-4, AD-6, AD-9 |
| FR-17, FR-20 to FR-21 | Identity and access | AD-5, AD-9 |
| FR-22 | Workflow, entitlement, and render worker | AD-2 to AD-4, AD-8, AD-9 |
| No watermark, user control over automatic choices, no duration cap, failed-render policy | Workflow, media intake, engine adapter, and billing boundary | AD-2, AD-4, AD-6, AD-8, AD-9 |
| Retained editing-capability parity | Worker adapter and cut/style/render pipeline | AD-1, AD-8 |

## Deferred

| Decision | Resolve when |
| --- | --- |
| Complete worker artifact manifests | Define required artifact roles, schema, validation, immutable output revision, and parent/input revision for cut, edit, preview, learning proposal, and master results before deploying workers. App-side publication follows complete-manifest validation. |
| Reference-upload production boundary | Keep the 3-6 video upload fallback disabled until per-file/aggregate byte and count limits, server-side enforcement, partial cleanup, validation, retention ownership, and worker budget are defined and tested. The raw-footage 2 GB limit does not apply to references. |
| Reference purpose enforcement | Before production edits, test that `style_reference` media is available for abstract trait analysis only and cannot become output footage/audio/voice/identity/branding. Only separately authorized assets may enter planning/rendering. |
| Retained editing-capability parity | Before accepting production edit jobs, test caption generation, visual selection, music, sound effects, reference-style matching, cut restoration, user automatic-choice controls, and watermark-free master output against the adopted baseline. Record intentional product differences; do not claim bit-for-bit render parity. |
| Watermark scope beyond master | Confirm whether previews and other creator-visible exports are covered before exposing those surfaces. The final master remains watermark-free. |
| Quality evaluation and acceptance | Before hosted release, define a repeatable method and owner-approved acceptance criteria for reference alignment, output integrity, and correction effort. No similarity percentage or completion-time target has been approved. |
| Web framework, database, dispatch implementation, storage, and worker hosting | An end-to-end spike demonstrates browser upload at the 2 GB boundary, isolated job execution, render compatibility, retries, and independent scaling across environments. Select providers against measured costs and operational fit. |
| AI and Instagram providers, source access, coverage with fewer available videos, and production behavior | Validate English and Indonesian editing on authorized media, confirm retrieval coverage and integration terms, and exercise the upload fallback. |
| Instagram analysis when fewer than the target videos are accessible | Decide whether a disclosed smaller set can proceed or uploaded references become required before production profile analysis is enabled. |
| Accepted media matrix, preview budgets, and performance targets | Measure representative footage and preview sizes, including long and interrupted work. Test supported and rejected codecs; define admission/failure behavior against worker CPU, memory, scratch, timeout, output, retry, and cost budgets. Apply the PRD's raw-footage file-size and no-duration-cap decisions; 2 GB is not an end-to-end processing guarantee. |
| Per-account work scheduling and preview budget | Set per-account concurrency/queue by cut, analysis, preview, and master classes, global capacity, fair scheduling, and backpressure before production submissions are enabled. |
| Worker failure and retry classification | Define terminal versus retryable outcomes, bounded retry/lease recovery, cancellation fences, and user-visible exhausted states before production job submission. Before payment activation, ensure technical failures neither consume master allowance nor incur render charges. |
| Versioned worker contract | Specify request/result fields for tenant/subject, operation and artifact kind, immutable inputs, attempt fence, cancellation, structured outcome, output checksums, engine/model/config provenance, and app-side revalidation before worker deployment. |
| Project-slot lifecycle and deletion | Resolve the proposed slot linearization point, empty-project lease/expiry, deletion confirmation, master availability after deletion, and physical-erasure acknowledgment before production deletion. Verify fencing per typed subject. Preserve account render history independently. |
| Style and reference lifecycle | Define who owns original uploaded/retrieved sources used by reusable styles, whether deletion is blocked or can remove referenced sources, and how approved style versions remain usable without retaining disallowed media. |
| Revision-to-approval matrix | Validate invalidation for cut, edit, asset/audio, learning-proposal, and master-request changes in UX and tests before implementation. |
| Ambiguous conversational instructions | Define when kembar asks a clarification, applies a safe interpretation, or declines an unsupported request before conversational editing is enabled in production. Do not let an AI response mutate project/style state without the corresponding validated command and approval. |
| Style-version conflict and learning races | Define the re-review/re-approval experience when a style's base version changes and whether a source project's deletion cancels an uncommitted learning proposal. |
| Checkout, waitlist rollout, pricing, concession, entitlement expiry, and refunds | Once product terms are resolved, verify provider-backed grant transitions. Until then, a development/staging access grant can support the editor spike without enabling paid production access. |
| Media retention and erasure and shared references | Inventory raw footage, uploaded/retrieved references, transcripts/prompts, previews, masters, derivatives, worker scratch, logs, provider copies, and backups. Define logical deletion vs physical erasure and report completion/failure. Resolve whether a master remains downloadable after project deletion and how reused style references are retained/deleted before production. |
| Hosted media-worker runtime, transcription model, and rendering dependency rights | Cold-start a pinned worker image with Python, Node, browser, FFmpeg/ffprobe, system libraries, and required dependencies; run cut → plan → preview/master and retry on another empty worker with no local cache/home/path-key dependency. Select transcription explicitly and exclude CrisperWhisper unless its commercial grant covers deployment and outputs. Verify Remotion automation license/cost for operator size and applicable pinned-version terms. Measure memory, scratch disk, timeout, 2 GB input, output, retry, and cost characteristics. The repository pin alone is not production/runtime/license clearance. |
| Identity/session security | Set and test email-link expiry/replay, session lifetime/rotation, logout, rate limits, recovery and account-change rules before production access. |
| Operational launch criteria | In staging, demonstrate restore from backup, actionable alert routing/response owner, rollback of a partial app/worker rollout, persisted-work compatibility across schema versions, and recovery of interrupted jobs. Operations owners set explicit recovery objectives before production. |
| Placement of style learning relative to master delivery and detailed approval interactions | UX design confirms the flow while preserving revision-bound approvals and separate consent. |
