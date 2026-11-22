# Implementation plan

## How to execute

Use one work package per bounded implementation session. Packages are release
tasks, not replacements for BMAD story identifiers. Read SPEC.md and its
companions, then implement only a ready package and its necessary prerequisites.
Do not repeat discovery already supported by evidence; recheck facts that can
have changed. This planning session changes documents only.

Every package ends with: changed paths, meaningful checks and their outcomes,
known limitations, remaining decisions, and the next ready package. Preserve
unrelated changes. Commit only when authorized; completion does not require an
unsolicited push, release, new repository or cloud purchase.

## Baseline and source precedence

- Inspected checkout: `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263` on 2026-11-21.
- Sprint status marks stories 1.1-1.6 done; Epics 2-6 remain backlog. The
  `completedStories`/`completedEpics` metadata in `epics.md` records authored
  planning progress and must not be used as implementation evidence.
- `hosted/` provides callable cores with in-memory adapters, not a deployed SaaS.
  `hosted/README.md` documents the missing transport, providers and durability.
- Prior-turn verification: three hosted demos and 70 unit tests passed;
  `tests/check_plugins.py` reported 217 findings. Recheck in the build session.
  Full media, browser, renderer and production-provider checks were not run.
- `docs/KEMBAR-LAUNCH.md` is the preceding summary and was untracked when this
  plan began. Preserve it and any other work found by `git status`.
- Current owner instructions take priority. Preserve confirmed FR-1 through
  FR-23 from `epics.md`; use the addendum for engine behavior and provenance.
  Architecture and UX documents remain draft where marked. This release plan
  governs work order; it does not override confirmed scope or legal terms.
- `docs/UPSTREAM-SYNC.md` assigns production landing ownership to
  `/Users/bryyzxm/kembar-site`. Read that checkout's own instructions before any
  future landing change. Historical `site/` and `brand/` copies here cannot be
  blindly published or copied over it.

## Release boundary

Keep: verified waitlist access, paid admission, effective configurable quotas,
private persistent projects, raw upload, both reference routes, approved named
styles, cut restoration/approval, conversational styled revisions, final
approval, successful master accounting, private download and Kembar UI.

Propose for later: Epic 5 automatic learning, advanced style-management
conveniences and automated checkout. Until the owner resolves that proposal,
these are proposed deferrals only. A current-video request must never update a
saved style automatically. Curated styles, a manual concierge, upload-only
references or a free beta would change the offer and need an explicit decision;
none is the default implementation in this plan.

Unrelated inherited workflows remain outside launch: trial reels, auto-posting,
long-video clipping, product videos and multi-raw-file assembly. Do not delete
their reusable engine modules to simplify navigation.

## Decisions and setup sheet

Fill this table in LAUNCH-00/01 with decisions and evidence, not credentials.
Unresolved production decisions do not prevent independent local/staging work.

| ID | Decision | Required before | Recommendation or boundary |
| --- | --- | --- | --- |
| D-01 | Pilot scope and learning deferral | Feature/landing scope freeze | Retain confirmed core journey; propose Epic 5 later. |
| D-02 | API/client framework, database, queue, object store, worker/mail/model hosts, region and budget | Stack-dependent implementation | Reuse Python core; qualify providers through LAUNCH-01. No new repository is required. |
| D-03 | Price/currency, concession, invited cohort, verified payment/activation, refund, revocation and expiry | Production paid access | Preserve paid direction. Manual verified activation is an option, not a bypass. |
| D-04 | Waitlist integration, sender/domain, link/session lifetime, logout/recovery, rate limits | Production login | Identify the real waitlist source in the separate landing repository; never infer membership from a submitted email. |
| D-05 | Raw/reference codecs, audio rules, reference byte/count limits, output codec/FPS, validation limits | Media admission | Raw cap stays 2,000,000,000 bytes; no hidden duration cap. Test actual media. |
| D-06 | Reference retrieval provider and fewer-than-target coverage | Production style analysis | Disclose actual latest coverage; required upload fallback remains available once qualified. |
| D-07 | Master retention after deletion; source/reference/style retention; physical erasure and backups | Customer media intake/deletion | Record each data class, owner, retention and completion/failure reporting. |
| D-08 | Accepted master versus later edit; empty-project recovery | Workflow/publication implementation | Propose pinning accepted master to its exact revision; never silently substitute a newer edit. Resolve draft-source conflict explicitly. |
| D-09 | Concurrency, retries, leases, preview budgets, capacity and operating targets | Production jobs | Measure workloads; set configurable bounds and backpressure. Do not invent unlimited compute or an SLA. |
| D-10 | Initial UI language, device matrix, provisional app tokens, quality acceptance | UI acceptance/pilot | Follow existing Kembar assets and draft UX; English/Indonesian editing remains required independent of UI language. |
| D-11 | Production transcription/AI/runtime dependency terms | Production media processing | Select explicitly; existing package pins and MIT engine notices alone are not clearance. |

Setup inventory to produce: app/staging origins; database/migration binding;
private bucket names and CORS policy; queue/worker identity; authenticated worker
callbacks; sender and callback URLs; waitlist read credentials; verified payment
event source; secret-manager entries; backup/alert destinations; rollout owner.
Choose actual configuration names after the stack is selected. Do not invent
environment variables that the application does not consume, print secrets, or
ask the owner to paste keys into chat.

## Package order

| Package | Dependencies | Main output | BMAD relationship |
| --- | --- | --- | --- |
| LAUNCH-00 | None | Current baseline, scope/decision sheet, acceptance fixtures | Reconcile release boundary without rewriting completion status. |
| LAUNCH-01 | 00 | Staging upload/worker portability spike and stack decision | Close infrastructure dependencies before full integration. |
| LAUNCH-02 | 01 | API/database foundation and Kembar client shell | Production adapters around Epic 1 cores. |
| LAUNCH-03 | 02; D-03/04 for production | Real identity, eligibility and admission adapters | Hosted completion of 1.1-1.3. |
| LAUNCH-04 | 02/03; D-05/07 | Persistent projects and browser media intake/deletion | Hosted completion of 1.4-1.6. |
| LAUNCH-05 | 02/01; D-08/09 | Durable commands, approvals, jobs and worker contract | Shared substrate for Epics 2-4/6. |
| LAUNCH-06 | 03/04/05; D-05/06/07 | Reference analysis and approved reusable named styles | Minimal Epic 2 journey. |
| LAUNCH-07 | 04/05/06 | Cut, restoration and exact-revision approval | Epic 3. |
| LAUNCH-08 | 05/06/07 | Styled previews, conversation and edit approval | Epic 4. |
| LAUNCH-09 | 03/05/08; D-07/08 | Master reservation/publication and repeat download | Epic 6. |
| LAUNCH-10 | Start in 02; complete after 09 | Full Kembar copy, state and rendered UI acceptance | Cross-cutting release work, not a last-minute rename. |
| LAUNCH-11 | 00-10; all production decisions resolved | Staging evidence, operations and controlled pilot rollout | Release readiness; no false BMAD completion. |

LAUNCH-03 and the shared LAUNCH-05 substrate can be developed independently
after LAUNCH-02. Their shared contracts must agree before integration. This is
dependency guidance, not an instruction to spawn agents.

## LAUNCH-00: Lock the release slice and current evidence

1. Read the handoff, repository instructions, sprint status and latest worktree.
2. Re-run targeted hosted checks; classify existing failures by location and
   impact. Do not fix 217 documentation findings by mass replacement.
3. Populate the decision sheet with existing approved answers. Batch only
   genuinely missing owner decisions; keep recommendations labeled proposed.
4. Obtain authorized English and Indonesian footage/reference fixtures, plus
   invalid, silent/no-audio and interrupted/large-upload cases. Record rights
   and purpose; do not use private customer files by default.
5. Identify first acceptance demonstration and quality evaluator. No similarity
   percentage, elapsed-time promise or finish date is invented.

Deliver: a concise dated baseline/decision record and ready-versus-blocked
packages. Exit: no ambiguity about confirmed defaults, proposed deferrals or the
next independent staging task. This package does not require every commercial
decision to be answered before the worker spike can begin.

## LAUNCH-01: Prove the deployed media/worker path

1. Qualify one candidate stack with a minimal isolated staging harness. Reuse
   existing paid resources only within authorization; get a concrete budget
   decision before creating new billable resources.
2. Build a pinned candidate worker containing the engine's Python, Node,
   browser, FFmpeg/ffprobe, model and system dependencies. Inspect engine
   skills/PRINCIPLES before adapting editing behavior.
3. On an empty worker, run actual transcription, validated cut artifacts,
   styling plan, preview and master candidate from authorized fixtures. Identify
   agent judgment currently supplied by skills; a subprocess exit code alone
   must not stand in for missing editorial/model orchestration.
4. Exercise browser-to-private-storage upload at the raw boundary, rejection
   above it, interrupted recovery and server-side final validation. A storage
   SDK upload or mocked stream alone does not qualify the browser path.
5. Retry on another clean worker. Record runtime versions, build/model/config
   provenance, memory, disk, execution duration, output integrity and estimated
   per-operation cost from measurements/provider terms.
6. Document the chosen stack and rejected blockers. If the candidate fails,
   repair or select another candidate before building the full hosted shell.

Deliver: reproducible spike commands, image definition and measurement report.
Exit: an actual playable candidate and upload evidence; no production master
quota or customer account is consumed by this harness.

## LAUNCH-02: Add the hosted application foundation

1. Keep existing `hosted/*.py` callable contracts. Add cohesive API, persistence,
   configuration and migration modules around them using the selected stack.
2. Translate current ports for policies, projects, accounts, links, sessions,
   grants, event log and master history into durable transactions/constraints.
   Preserve program-scoped project holds and account-wide master history.
3. Establish request validation, structured public errors, idempotency keys,
   ownership boundaries and authenticated private worker interfaces.
4. Create staging/production separation, migration execution and readiness
   reporting. Critical missing configuration fails closed.
5. Start the Kembar client shell immediately: supplied assets, access entry,
   navigation skeleton and truthful loading/error states. Do not publish
   unsupported actions or reuse local install-token authentication.

Suggested new areas, subject to the stack decision: `hosted/api/`,
`hosted/persistence/`, `hosted/contracts/`, `hosted/web/`, `hosted/worker/` and
`hosted/config/`. These are proposed responsibilities, not existing paths.
Deliver/exit: clean database bootstrap/migration, persisted core behavior across
restart, integration checks against the real chosen DB and a Kembar shell.

## LAUNCH-03: Connect real sign-in, eligibility and paid access

1. Bind `Waitlist` read-only to actual landing records; implement mail delivery
   and callback handling around `Access.request/verify`.
2. Add trusted session transport, link/session lifecycle, sign-out, rate limits,
   safe token handling and accurate denied/pending/recovery responses.
3. Implement verified provider events or an approved audited administrative
   activation path around `Admission.accept/evaluate`. Persist event IDs and
   grant state atomically or with tested reconciliation.
4. Implement the agreed revocation/expiry/refund transitions: current monotonic
   grants do not already support them. Keep provider event/source namespaces
   and environments distinct. A checkout redirect is not payment evidence.
5. Bind account/allowance copy to service decisions, not browser counters.

Exit: actual delivered email, replay/expiry and foreign-account tests, durable
event redelivery, accurate unpaid/active/revoked states. Production remains
closed until D-03/04 are resolved; staging grants remain isolated.

## LAUNCH-04: Persist projects, uploads and deletion

1. Bind `Projects.claim/saved/open` to durable `ProjectStore` transactions;
   preserve effective-policy capacity, idempotency and concurrent-create rules.
2. Add private multipart/resumable browser transfer with scoped authorization,
   progress and explicit completion validation. Reuse `Uploads` validation
   semantics; do not assume its stream/local-object implementation directly
   qualifies completed remote multipart objects or crash-safe intent state.
3. Persist upload intents, expiry, immutable object identity, exact actual-byte
   checks, media validation and conditional attachment to a live owned project.
4. Add durable cleanup/reconciliation for partial, rejected, expired and
   uncertain-commit outcomes. Preserve attached data when outcome is uncertain.
5. Implement confirmation, logical deletion/tombstone, publication fencing and
   policy-governed physical erasure. The existing process-local confirmation
   secret must be replaced with a restart-safe contract before public use.
6. Implement empty-project recovery per D-08; current callable code does not
   implement an expiry lease. Never expire an uploaded/active project silently.

Exit: real DB/storage/browser tests for exact boundaries, retries, restart,
foreign objects, cancellation, stale deletion, retained masters and unchanged
account consumption. Deletion UI must distinguish access removal from erasure.

## LAUNCH-05: Implement durable orchestration and approval contracts

1. Define versioned commands/results for styles, cuts, edits, previews and master
   candidates; specify all required artifacts before publishing a stage result.
2. Include owner, typed subject/generation, logical job ID, operation, immutable
   input/output revision and checksums, attempt token, lease expiry and engine/
   model/config/schema provenance. Carry raw/reference/authorized-asset purpose.
3. Commit accepted workflow changes and dispatch records together. Queue
   redelivery must retrieve existing logical work rather than create it again.
4. Implement claim/heartbeat/completion, retryable/terminal/cancelled categories,
   bounded retries, fairness and expired-lease recovery. Expired/stale/deleted
   attempts cannot publish even before a replacement worker claims the job.
5. Record revision-bound approvals and their invalidation matrix. Resolve D-08
   explicitly; never retarget an accepted master intent to another edit.
6. Expose persisted progress through polling or streaming chosen for the stack;
   reconnect retrieves server state and does not imply an unconfirmed command
   was accepted. Validate model proposals; model text cannot authorize actions.

Exit: integration fault tests for crash after acceptance, lost replies, duplicate
dispatch, expired completion, changed revisions and deletion during processing.
No worker can grant access, mutate another subject or consume master allowance.

## LAUNCH-06: Connect reference analysis and approved styles

1. Implement the two approved inputs and required trait instructions. Validate
   reference counts/bytes/media independently from raw footage.
2. Retrieve the latest available Instagram videos by publication recency;
   disclose actual coverage and missing sources. Offer the upload fallback.
3. Adapt existing creator-teardown analysis through LAUNCH-05 contracts; do not
   inherit local popularity-ranked sampling as the Kembar reference policy.
4. Provide proposal review, conversation, name, exact-revision approval and
   immutable account-owned reusable style versions.
5. Enforce separate authorization/purpose for reference versus output assets;
   implement the agreed shared-reference retention behavior.

Exit: incomplete retrieval, fallback, malformed/private media, foreign style,
unapproved proposal and stale-analysis tests; approved style can be reused
without re-uploading sources or re-entering creation instructions.

## LAUNCH-07: Connect cutting and restoration

1. Map immutable footage to actual cut pipeline inputs, including
   `words.raw.json`, removal spans and retimed `words.json`.
2. Preserve adopted silence/retake/meaning/hook rules and optional shortening
   behavior. Read the cut skill and its editorial references before adapting.
3. Publish cut preview plus readable removal evidence; support conversational
   restoration and preserve accepted restorations through rebuilds.
4. Bind approval to the current corrected revision. A new cut invalidates
   dependent approvals; no local skip-wait branch may advance hosted styling.

Exit: representative English/Indonesian footage, intentional repetition, hook,
retake and restored-word fixtures pass; rejected/stale approval cannot style.

## LAUNCH-08: Connect styled preview and conversation

1. Feed approved cut and pinned style into validated `plan.json` and preview
   rendering, retaining captions, visuals, music and SFX capabilities.
2. Respect selected reference traits and disabled automatic choices. Exclude
   unauthorized source assets; validate structured action type/time/ownership.
3. Scope conversation to the visible edit. Implement agreed clarification and
   honest unsupported-request behavior; preserve prior accepted corrections.
4. Publish immutable revised previews, their matching messages and explicit
   approval. Review approval does not consume master allowance or save style
   preferences. Keep learning disabled if its deferral is approved.

Exit: one English and one Indonesian revision journey plus caption/visual/audio
checks; stale approvals, unsafe actions and lost connections cannot advance the
wrong edit. Quality is assessed against recorded criteria, not an invented score.

## LAUNCH-09: Connect final render and protected download

1. Show the exact approved revision, output format and effective remaining
   allowance before an explicit master command.
2. Atomically authorize and reserve configured capacity with job creation.
   Duplicate commands return the same outcome; competing requests share/reject
   existing work without exceeding effective policy.
3. Worker stages a private candidate. The app revalidates durable bytes,
   playable output, purpose, revision, live subject, current lease/attempt and
   active reservation before atomic master registration plus consumption.
4. On terminal failure/cancellation, fence attempts before releasing the
   reservation. Technical failure consumes no allowance and incurs no final-
   render charge; separate internal infrastructure costs from customer billing.
5. Authorize time-limited playback/download and refresh expired access without
   re-rendering. Preserve revisions/previews after allowance exhaustion.

Exit: concurrent publication, worker loss, deletion race, wrong revision,
corrupted output, failed/retried render and repeat-download tests against real
storage/DB. The master is watermark-free 9:16 MP4 up to 1080 x 1920.

## LAUNCH-10: Finish creator UI and copy acceptance

Apply `ui-cleanup.md` throughout LAUNCH-02 through 09, then inspect every launch
route/state and supported viewport. Remove inherited donation/update/local
setup affordances, including hidden menus and dynamic titles. Verify that the
browser sends no corresponding local-control calls from creator workflows.

Keep approved brand assets and existing visual direction; do not introduce a
redesign to rebrand the application. Add targeted rendered/copy tests for real
regression risk. Preserve engine/local-mode tests; update only assertions whose
intended branded surface actually changes.

Exit: source inventory disposition plus screenshots and browser behavior
evidence. No dead actions, bogus progress, upstream donation destination or
creator-facing terminal/API-key requirement survives.

## LAUNCH-11: Qualify and release the pilot

Execute `release-runbook.md`. Close production decisions and record the actual
go/no-go evidence. Prepare a staging deployment, production configuration and
rollback steps as reviewable artifacts before requesting any still-required
external-cost or production-release decision. Do not claim deployed readiness
from unit tests or a screenshot alone.

Exit: the real hosted journey and recovery checks pass, monitoring/support and
retention disclosures are ready, and an authorized limited rollout succeeds.
Keep unfinished BMAD work in backlog; record mapping and release evidence
separately. Update launch claims in the separate landing repo only when its
advertised behavior matches the release.
