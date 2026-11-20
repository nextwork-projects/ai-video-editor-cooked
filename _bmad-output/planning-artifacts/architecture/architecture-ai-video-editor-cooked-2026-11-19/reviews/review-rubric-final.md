# Final architecture spine rubric review

**Verdict: Conditional pass as a draft feature build substrate.** The spine is sufficient to guide a hosted implementation spike and keep independently built workflow, application, and worker pieces aligned. Its strongest contracts cover revision-bound approvals, fenced asynchronous work, account-level master entitlement, access predicates, style consent/versioning, project/media ownership, and app-side result publication. Vendor choices are intentionally open and do not count against this review. Production release is not implied: several explicitly deferred environment, media, privacy, and operational gates still need evidence or owner decisions.

## Scope and method

Reviewed the current `ARCHITECTURE-SPINE.md` against the PRD and addendum, the existing technical-reality report, and the earlier rubric and adversarial reviews. Findings below reflect the current spine rather than copying prior findings. The deterministic spine lint passed with zero findings. The two Mermaid diagrams are structurally coherent and show no obvious syntax errors; the workflow diagram preserves the PRD's unresolved ordering between learning and master delivery.

## Material remaining findings

### Medium — Clarify the no-watermark boundary beyond the master

**Evidence:** The PRD lists “No watermark” as a product guardrail and says its covered export surfaces and access conditions still need definition. The capability map includes that guardrail, and AD-8 explicitly requires a final master without a kembar watermark. The spine does not say whether the same rule applies to downloadable previews or any other export surface.

**Impact:** Separate implementations could satisfy the explicit master rule but diverge on other creator-accessible exports while claiming guardrail coverage.

**Resolution:** Keep the product decision open, but record its scope as a pre-production export gate (or explicitly limit the invariant to the master if that is the intended interpretation). No vendor or watermarking mechanism needs to be selected here.

### Medium — Close supported-media and resource admission behavior before production intake

**Evidence:** AD-6 correctly adopts the decimal 2 GB raw-footage limit, disallows rejecting valid in-limit footage solely on duration, and defers accepted codecs, reference limits, preview budgets, and performance targets. The PRD identifies supported formats/codecs and processing budgets as unresolved scope. The technical-reality report confirms that extension-level acceptance in local code is not evidence that every codec or a full 2 GB source works in the hosted pipeline.

**Impact:** App and worker implementations may accept different inputs or handle resource-exhausting valid inputs differently. Without a clear production gate, the 2 GB policy could be mistaken for an end-to-end processing guarantee, or resource limits could become an undisclosed duration cap.

**Resolution:** Before enabling production submissions, define and test the accepted media matrix and admission/failure behavior against measured worker, scratch, timeout, output, and retry budgets. Preserve the explicit no-duration-cap decision; do not imply every in-limit file is already proven processable.

### Medium — Make retained editing-capability parity an explicit acceptance check

**Evidence:** FR-11 requires captions, visual selection, music, sound effects, and reference-style matching. The capability map binds FR-11 to AD-8, which pins engine/config provenance and preserves the adopted behavior, but the first hosted verification slice exercises a cut, style plan, preview, and revisions without explicitly checking each retained capability against the adopted local behavior. The addendum names the source baseline and summarizes the local cutting behavior; the technical-reality report notes that hosted runtime differences remain unverified.

**Impact:** The hosted adapter could be technically runnable while dropping or materially changing one of the retained editing capabilities, with no explicit parity evidence to reveal the divergence.

**Resolution:** Extend spike acceptance evidence to exercise the named FR-11 capabilities and approved controls against the adopted baseline, documenting any intentional difference as a product decision. This need not assert bit-for-bit output reproducibility or select any provider.

## Rubric assessment

- **Divergence points and enforceability:** AD-1 through AD-9 give useful ownership, transaction, revision, attempt-fencing, publication, and entitlement rules. In particular, workers cannot authoritatively publish workflow or quota state; stale attempts are fenced; approval and master authorization are tied to exact revisions. These are actionable implementation constraints rather than merely architectural descriptions.
- **Adopted behavior versus proposals:** The spine labels adopted product behavior and explicitly marks proposed upload/slot, contract, reservation, and style-version details. The design paradigm itself is marked as an assumption. The technical-reality report correctly distinguishes these proposed hosted patterns from what the repository actually implements. No provider-neutral proposal is misrepresented as existing hosted capability.
- **Deferred decisions and gates:** Provider/framework/storage/dispatch choices are deferred to an end-to-end spike without vendor recommendations. Retry bounds, account fairness, project-slot lifecycle, deletion and style-source retention, identity/session controls, commercial terms, and operations have explicit resolution conditions. Several are correctly preconditions to the affected production feature. The remaining scope clarifications are listed above.
- **Codebase and licensing reality:** Structural Seed accurately treats the local editor as a reusable engine candidate, not as a hosted multi-tenant service. It records the adopted cut baseline and actual Remotion pin while leaving worker-image compatibility and licensing unresolved. The existing technical-reality report supports the caveats around local filesystem assumptions, Python/Node/FFmpeg/browser dependencies, model terms, Remotion automation terms, and user-owned cloud-render credentials. No mismatch was found between those facts and the spine's current claims.
- **PRD coverage:** The capability map covers FR-1 through FR-22 and now includes the separately stated no-watermark, creator-control, no-duration-cap, and failed-render guardrails. The noted gap is acceptance-level specificity for retained editing parity and the still-open watermark surface boundary, not wholesale omission of a requirement group.
- **Operations and environment:** AD-9 covers environment isolation, capacity/fairness gates, outcome telemetry, privacy-conscious logs, cleanup/reconciliation, restore/alert/rollback/schema compatibility, and recovery objectives. Runtime, provider, and actual operational targets remain intentionally deferred; this is suitable for a draft, not a production-readiness claim.
- **Mechanical and diagram check:** `uv run .agents/skills/bmad-architecture/scripts/lint_spine.py --workspace _bmad-output/planning-artifacts/architecture/architecture-ai-video-editor-cooked-2026-11-19` returned `ok: true`, zero findings. Both diagrams have coherent node/edge syntax and no visible structural error.

## Recommendation

Proceed with draft-level spike planning using this spine. Keep provider choices open as intended. Before production intake or exports, resolve the remaining acceptance boundaries above and complete the spine's already-listed release gates; do not present the checkout or current draft as evidence that hosted runtime, licensing, capacity, or production operations have been qualified.
