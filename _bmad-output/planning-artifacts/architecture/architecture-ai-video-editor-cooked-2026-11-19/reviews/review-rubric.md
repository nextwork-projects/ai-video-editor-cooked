# Architecture spine rubric review

**Verdict: Conditional pass.** This is a strong feature-level consistency contract: the modular-monolith/worker boundary, transactional workflow authority, revision-bound approvals, fenced dispatch, account-level render entitlement, and versioned style consent address real cross-unit divergence risks. The capability map covers FR-1 through FR-22, the seed is grounded in the current repository, and deferred provider choices avoid premature vendor selection. The mechanical spine lint passes with zero findings. Before this is a reliable implementation handoff, close the following uncovered product guardrails and material security/operational semantics.

## Findings

### High — Map the documented product guardrails, not just numbered FRs

**Evidence:** The capability map claims coverage of FR-1–FR-22, but the PRD separately identifies guardrails in section 5: no watermark, user control over automatic choices, failed render costs nothing, and approval. AD-2/AD-4 cover approval gates and the account's successful-master allowance; AD-8 checks format and dimensions. Nothing in the spine assigns an owner or enforceable rule for watermark-free output or control over automatic editing choices. “A failed render leaves [the allowance] available” does not itself resolve what counts as a failure or whether any charge may occur.

**Impact:** Separate implementation units could produce watermarked masters or omit controls over automated choices while still satisfying the current FR map. Commercial failure accounting could also diverge from render-quota accounting.

**Recommendation (discuss / add to spine or open items):** Extend the capability map to include the PRD's section 5 guardrails and the relevant acceptance evidence. Bind watermark-free delivery and automatic-choice control to enforceable invariants or explicitly identify their unresolved behavior. Keep payment-provider choice and commercial terms deferred, but state the failure-accounting behavior that must hold independently of the eventual provider.

### High — Carry email-link and session security decisions into Deferred

**Evidence:** PRD FR-20 lists unresolved link expiry and reuse, session lifetime, sign-out, rate limiting, and recovery behavior. AD-5 establishes identity, eligibility, and access predicates but does not decide or defer these authentication lifecycle controls; the Deferred table has no corresponding item.

**Impact:** Different implementations can make materially different choices about session persistence, replay, and abuse protection while appearing consistent with AD-5. These are cross-cutting access boundaries for a hosted service, not merely screen details.

**Recommendation (defer):** Add an explicit identity/session security item with a resolution gate before implementation or production access. Preserve the current undecided status; do not select an identity provider or invent policy values in the spine.

### High — Define failure classes and the quota/billing boundary

**Evidence:** AD-4 releases a reservation after terminal failure or cancellation and retains it for retryable failure. The PRD's failed-render guardrail says failure costs nothing, while its open items require defining what counts as failure and what usage may be charged, together with billing behavior. The spine defers checkout, pricing, and refunds but does not name failure classification or the relationship between technical failure, quota consumption, and any eventual charge.

**Impact:** Workers and the entitlement/payment boundary can classify the same interrupted or invalid output differently, leading to inconsistent retries, consumed allowance, or customer charges.

**Recommendation (defer):** Add this as an explicit decision with a pre-activation resolution condition. Keep the existing invariant that only a validated, registered successful master consumes the early-access allowance; separately require a defined failure/charge policy before payment activation.

### Medium — Pin the adopted engine baseline strongly enough to enforce it

**Evidence:** The addendum identifies the adopted cutting baseline by a specific checkout commit and states that future upstream changes are not product approvals. AD-8 requires an engine version and schema in result manifests and says behavior changes require an explicit product decision, but it does not say how a hosted build identifies the adopted baseline or captures behavior-affecting configuration and model/prompt inputs.

**Impact:** An engine version label alone may not distinguish fork changes or other behavior-affecting inputs. A deployment could change editorial behavior without a traceable comparison to the adopted baseline, weakening AD-8's principal prevention claim.

**Recommendation (discuss / tighten AD-8):** Specify the minimum provenance the hosted adapter must record to identify the engine build and behavior-affecting configuration used for a job. Preserve the addendum's baseline provenance; do not imply that all outputs are bit-for-bit reproducible or prescribe a new vendor.

### Medium — Make the operational release gate testable

**Evidence:** AD-9 usefully decides environment isolation, separate worker capacity, job-outcome telemetry, log minimization, and reconciliation. The Deferred row groups backups, alerts, and service-recovery targets under “privacy and operations policies are set ... and tested in staging,” without saying what evidence closes the item. Deployment/rollback and database-change compatibility are not called out.

**Impact:** “Tested in staging” can be satisfied without demonstrating restoration, detection, or safe recovery from a partial deployment. Operational ownership remains less convergent than the workflow and quota sections.

**Recommendation (defer):** Keep provider selection open, but give the operational item a release-facing closure condition covering backup/restore evidence, alerting and response expectations, recovery objectives, deployment rollback, and compatibility of persisted work across application/worker versions. Let product/operations owners set the actual targets.

## Rubric notes

- **Divergence points and AD enforceability:** AD-2 through AD-8 are unusually concrete about authority, immutable revision identity, fencing stale work, quota reservation/publication, and style-version consent. Their transaction and ownership language gives implementers useful tests rather than relying on prose-only intent. AD-1 correctly separates the hosted control plane from the local launcher/dashboard and preserves the production landing-page boundary.
- **Deferred calls:** Framework, persistence, dispatch, storage, worker hosting, AI/reference integrations, media limits, and commercial terms remain appropriately open. The gaps called out above concern missing deferred topics or closure conditions, not a need to choose vendors now.
- **Codebase ratification:** The seed's cut artifacts (`words.raw.json`, `spans.json`, `words.json`), style plan (`plan.json`), and Remotion pin agree with the existing repository/addendum. The architecture correctly treats the current localhost server, filesystem library, and cloud render routes as reuse evidence rather than a ready-made hosted tenant system. Remotion production fit and licensing are explicitly reserved for a spike.
- **Capability coverage:** Every numbered FR range is represented in the capability map. The coverage claim should also account for PRD section 5 guardrails and corresponding success/release evidence, as noted above.
- **Operations/environment:** Development, staging, and production separation and worker isolation are explicit. Privacy, media erasure, backups, alerts, and service recovery are not wholly silent; they are deferred, but their staging/production closure criteria need to be more objective.
- **Assumptions/open questions:** The deletion/publication race is visibly labeled an assumption, which is preferable to presenting it as an owner decision. It should remain an explicit validation item because the PRD leaves deletion safety unresolved. The stage-ordering open item is correctly kept open and the diagram does not pick a branch order.

## Mechanical check

`uv run .agents/skills/bmad-architecture/scripts/lint_spine.py --workspace _bmad-output/planning-artifacts/architecture/architecture-ai-video-editor-cooked-2026-11-19` passed: zero findings.
