# Epic 3 Context: Review and Approve a Meaning-Preserving Cut

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A creator receives an automatic cut of their single source, can see exactly what was removed, can ask for restorations or corrections, and explicitly approves that exact result before any styling begins.

## Stories

- Story 3.1: Generate and Review the Initial Cut
- Story 3.2: Restore Removals and Approve the Cut

## Requirements & Constraints

- Cut behavior is the adopted cooked. baseline already in this repository's cut skill, not a newly invented policy: tighten silences and remove abandoned starts, failed retakes, genuine hesitation fillers and production-talk interruptions, while preserving meaningful speech, deliberate repetition, unique details, names and numbers, setup/payoff context, and the opening hook. Uncertainty is not a reason to remove content.
- Among repeated takes the last complete take normally survives; an incomplete final retry must not displace a usable complete take. Shortening beyond cleanup is off by default unless requested or enabled by an approved saved preference.
- The uploaded source stays intact and immutable. The cut is a new immutable project revision, never a replacement of the source footage.
- Review must let the creator play the cut and inspect its transcript and removals as text, clearly separating removed words or pauses from retained material. Processing errors are reported without presenting any result as approved.
- Corrections are quoted removals or restorations against the transcript, not raw timestamp edits. Restored material and approved corrections survive later cut rebuilds.
- Approval gates progression: styling does not begin until the creator approves the cut, silence is never approval, and a revision request keeps the project at cut review.
- An approval binds the account, project, stage and exact revision, and the workflow compares that revision with current state in the same transaction. A newer revision invalidates the prior approval; repeated approval of the same revision does not create a second approved result.
- Cut approval authorizes styling only. It does not authorize rendering, reserve the account's master allowance, or start styled editing work.
- A worker result that is incomplete, stale, superseded, duplicated, expired, or belongs to another project must not be published as this project's reviewable cut.
- No local-editor dependencies: no local review server, filesystem paths, browser session, CLI or single-user assumptions. Object access is account- and project-scoped, and playback/download authorization is time-limited.
- Keep media, transcript text, prompts and credentials out of routine logs; use opaque identifiers for accounts, projects, revisions, jobs and artifacts.

## Technical Decisions

- The hosted workflow module owns authorization, approvals, revision state and dispatch. The cut engine runs behind a worker adapter; the application is the only component that publishes a cut revision.
- Keep immutable revisions with explicit parents. Persist accepted work and its dispatch record in the transaction that accepts the transition; derive logical job identity from operation, immutable input revision and subject, and reuse it on redelivery.
- Workers claim an attempt with an expiring lease, project generation and unique attempt token. Completion requires the current token, a live owner/generation, and a matching input revision. Only the workflow classifies failure as retryable, terminal or cancelled, and retries are bounded by configured limits.
- The worker boundary is a versioned request/result contract carrying account, subject, operation, immutable input IDs/checksums, engine/config/schema provenance, the attempt fence, and artifact kinds/IDs/checksums. A stage result is published only when its complete manifest is validated.
- Provenance must include the engine build commit, worker image/dependency digest, behavior-affecting configuration, and model/prompt identifiers, so an engine upgrade cannot silently change editorial behavior.
- Run media tooling in isolated per-attempt scratch directories and bound concurrency before production submission.
- Existing engine capabilities to adapt: word-level transcription, quoted removal decisions and span files, deterministic timeline validation, cut rendering, and a timed transcript. The deterministic validator runs before publication.

## UX & Interaction Patterns

- Stage header shows the active stage, the result version, and whether review, processing or recovery is needed. A superseded revision is refreshed and re-approved rather than silently substituted.
- Review player: labeled play, pause, seek, mute and caption controls, no autoplay, associated with the removal transcript. Timecodes are exposed with accessible names.
- Chat requests are scoped to the visible revision. When a request might alter the wrong segment, ask a targeted follow-up and keep the current result available; unsupported requests get a specific reason when known.
- The primary action names the command (for example `Approve cut`), binds to the visible revision, and shows the blocking reason when unavailable.
- While a replacement processes, show the last confirmed stage and keep the previous preview available, labeled as the previous version.
- Accessibility floor: keyboard operation with visible focus for player, review, chat and approval; textual removals and status; captions for supported English and Indonesian footage; readable without sound or color cues.
- Same flows at every width: media and review context side by side on wide screens, stacked and reachable at narrow widths and under zoom.

## Cross-Story Dependencies

- Epic 1 supplies the verified account and one authorized project holding one validated raw-footage source; Epic 2 supplies the approved named style the project pinned.
- Story 3.1 produces the reviewable revision and handles in-review corrections; Story 3.2 owns restore/cut changes and the approval record. Neither implies master-render authorization.
- The cut outcome must stand on its own: Epic 4 consumes only the approved cut revision, and Epic 6's master request names an approved revision. Any later cut rebuild invalidates approvals and proposals derived from the earlier cut.
