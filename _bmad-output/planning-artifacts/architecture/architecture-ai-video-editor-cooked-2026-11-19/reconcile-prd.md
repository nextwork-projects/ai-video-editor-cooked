# PRD-to-Architecture Reconciliation

Input: `_bmad-output/planning-artifacts/prds/prd-ai-video-editor-cooked-2026-11-17/prd.md` and `addendum.md`.

## Scope carried into the spine

The spine covers FR-1 through FR-22 and the documented guardrails: one raw-footage file up to 2,000,000,000 bytes; approximately 10-15 latest Instagram videos/Reels or 3-6 uploaded references; named styles with approved creation and consented learning; cut approval before styling; conversational revisions; bilingual interaction/captions; watermark-free 9:16 MP4 up to 1080 x 1920; waitlist and mailbox eligibility plus paid access; one revisable project; one successful master per account for all early access; failed final renders do not consume the allowance or incur a render charge.

Existing code is used as engine evidence, not mistaken for an existing hosted control plane. The cut baseline commit is carried from the PRD addendum. The production landing remains a separate repo. Remotion 4.0.530 is cited only as a current repo pin, not selected as a complete hosted stack.

## Intentional unresolved items

No specific web framework, database, queue, object store, worker host, payment/email/identity/AI provider has been selected. The PRD leaves commercial package terms, detailed auth/session policy, reference media retention, supported media/codec matrix, worker budgets, and quality acceptance thresholds open. They are represented as explicit deferred gates/spike tasks rather than filled with invented choices.

The spine marks proposed modular-monolith/workers, transaction ownership, job fencing, artifact manifests, project slot timing, deletion race treatment, and style versioning as proposed architecture. These require owner/implementer review and a hosted spike; they are not existing app behavior or approved vendor decisions.

## Known open handoff decisions

- Whether a registered master remains downloadable after deleting its project.
- Project-slot creation and abandoned-empty-project lease expiry/recovery UX.
- Handling fewer than the approximate Instagram target without uploads.
- Per-account/global job concurrency and compute/preview budgets.
- Retry/terminal failure configuration and staging/production billing boundaries.
- Media/reference/style asset lifetime and physical erasure completion.
- Clarification behavior for ambiguous conversational edit requests and owner-approved quality evaluation criteria.
- Production runtime, model commercial rights, rendering license, resource/cost envelope, and operations recovery targets.

The current spine remains `status: draft`; this reconciliation is not an implementation approval or launch readiness declaration.

## Reviewer-gate reconciliation

Independent adversarial, rubric, technology-reality, and focused lifecycle reviews are recorded under `reviews/`. Applied/represented their findings as explicit implementation or production gates without selecting providers or making new product promises: expired-lease fencing, typed subject generations, complete stage manifests, reference-upload limits and purpose, edit parity acceptance, watermark scope outside the final master, quality evaluation criteria, and worker/license/resource portability. Remaining review conditions are visible in `Deferred`; the initial draft is not represented as production-ready.
