# kembar PRD: Context and Downstream Considerations

This file preserves codebase evidence and technical considerations outside the product requirements. It does not select an architecture or approve features.

## Existing implementation baseline

- `plugins/ai-editor/lib/ai_editor/home.html` and `home.py`: local browser dashboard and Python HTTP server bound to localhost. Install-token protection is not a hosted customer account system.
- `plugins/ai-editor/lib/ai_editor/launcher.py`: operating-system terminal integration with Claude Code. Jobs rely on an agent running skills and reporting status.
- `plugins/ai-editor/lib/ai_editor/library.py`: local media library and filesystem-based persistence.
- `plugins/ai-editor/lib/ai_editor/review.py`, `review-scene.js`, and `scene.py`: review, timestamped notes, editable scenes, history, and exports.
- `plugins/ai-editor/skills/cut/scripts/`: transcription, retake candidates, timeline construction, and cut validation. Candidate detection should not be confused with fully autonomous editing decisions.
- `plugins/ai-editor/skills/style-edit/scripts/` and `plugins/ai-editor/remotion/`: planning, preview, quality checks, rendering, and export. The React renderer is distinct from the dashboard's vanilla HTML/JavaScript implementation.
- Cloud rendering routes exist, but do not establish hosted tenant isolation, service orchestration, or application billing.

As of the November 17 repository analysis, no hosted customer identity system, tenant-isolated media backend, distributed service job queue, or usage/billing ledger was found. This is a repository observation, not a claim about systems outside this checkout.

## Adopted Behavior and Provenance

### Adopted cutting baseline

The owner explicitly selected the existing repository's cut behavior on November 17. The extraction baseline is checkout HEAD `ffca7c70a0c9e5a8a2488d08a9e6860a0d13bcd9`; future upstream behavior changes are not automatically product approvals.

Behavior sources:

- `plugins/ai-editor/skills/cut/SKILL.md`: lines 83-106 cover candidate judgment and cutting; lines 119-178 cover checks and approval.
- `plugins/ai-editor/skills/cut/references/retake-detection.md`: lines 35-125 cover complete takes, alternate hooks, fillers, and preservation of meaning.
- `plugins/ai-editor/skills/cut/references/editorial-rules.md`: lines 1-58 cover optional content-shortening, context preservation, and purposeful pauses.
- `plugins/ai-editor/skills/cut/references/judge-rubric.md`: lines 34-67 cover coherent surviving content and hook protection.
- `plugins/ai-editor/skills/style-edit/references/review.md`: lines 47-79 and 227-234 cover removal review, restoration, and preservation across rebuilds.

Current implementation defaults and exceptions, preserved here rather than selecting a new algorithm:

- Silence is measured from audio, not transcript timestamps alone. Non-landscape footage defaults to tightening silences over 0.15 s to 0.10 s; for landscape footage, silences over 0.30 s are tightened to 0.20 s. The code identifies landscape by rotated width greater than height, not only the 16:9 ratio. Leading/trailing dead air is removed; with detected background music, trimming uses word gaps.
- Saved taste can change pause targets; explicit pause overrides take precedence. Purposeful joke/reveal beats and list rhythm are preserved; restored material remains protected from mechanical retrimming.
- Retake candidates are evidence for agent judgment, not automatic decisions. Normally the last complete take survives; broken final retries and supplied scripts can alter that choice.
- Hesitation fillers are removed as whole words, not every occurrence of conversational connectors. Production talk and tagged interruption sounds can be removed.
- Meaning, unique details, intentional repetition, the initial valid hook, and setup/payoff dependencies are protected. Content-shortening is an optional editorial pass, off by default.
- Source scripts resolve exact word boundaries, land joins on quiet audio, and verify cut/render integrity. Hosted implementation can reuse these checks without exposing local tool syntax to the creator.

Product boundaries override optional local workflow branches: kembar requires cut-result approval before styling, even though the local skill has an optional all-at-once path. Optional alternate-hook variants do not enlarge the approved one-finished-video outcome. The hosted product must support reviewing and requesting restoration, but inheriting this behavior does not require copying the entire manual editor UI.

### Preference changes

The owner requires kembar to ask whether a changed preference should be saved for subsequent videos. Applying a requested change to the current video and saving a persistent preference are distinct authorizations. Every saved style has a name, and the creator selects a style for the video. Learning is scoped to that selected style; updating one style must not silently update another. The exact question placement and conflict-resolution UX are downstream design matters; persistent changes must wait for explicit save approval.

### Retained core editing capabilities and explicit delivery boundary

The owner confirmed retaining all cooked. behavior for the capabilities named in the discovery question: captions, visual selection, music, sound effects, and style matching. Existing `style-edit` and `creator-teardown` behavior is the source baseline for these capabilities, with the already adopted `cut` baseline retained separately. This is not blanket adoption of all plugin skills or their local execution model.

Early-access delivery is specifically 9:16 MP4 up to portrait FHD (1080 x 1920). English and Indonesian are required for conversational instructions and captions. This explicit boundary supersedes any broader output modes available in the existing engine. It does not constrain source footage resolution by implication or establish auto-translation, mixed-language support, full UI localization, codec/frame-rate settings, or a new quality-enhancement guarantee.

Raw footage is explicitly limited to one file per video workflow. Existing join/separate-takes capabilities are not part of early access. The 3-6 uploaded examples are reference inputs, not extra footage to assemble; the single-file rule does not prohibit contextual editing assets.

## Input Intake Evidence and Hosted Boundary

Targeted source inspection for the remaining input boundary found that `plugins/ai-editor/lib/ai_editor/links.py:54` lists `.mp4`, `.mov`, `.m4v`, `.webm`, `.mkv`, `.avi`, `.mts`, and `.3gp` as video extensions. This is extension-level acceptance, not proof that every codec inside those containers has been validated end to end for the hosted service.

`plugins/ai-editor/lib/ai_editor/home.py:2953-2990` streams uploads to disk. The 2 GB video check at lines 2961-2966 applies to staged editing assets (`stage=1`), not to the main raw-footage upload branch. It must not be presented as an existing universal 2 GB raw-footage cap.

The owner subsequently delegated the maximum raw-footage size decision. The selected hosted early-access policy is 2 GB per raw-footage file, explicitly 2,000,000,000 bytes, under FR-14. This is a new product limit intended to bound the single uploaded source file and initial upload/storage exposure; it is not inherited from the staged-asset branch, a measured cost optimum, or proof that the local/hosted pipeline handles every file up to that size. There is no added duration cap. Reference-video limits remain a separate decision.

The architecture must support the declared size end to end, including upload transport, intermediary limits, streaming/storage, validation, interruption handling, and removal of rejected partial uploads. Oversize checks must not depend only on the browser. Validation must cover the exact byte boundary and preserve existing project data and render entitlement on rejection. Do not claim this policy is implemented or load-tested merely because it is specified in the PRD.

`plugins/ai-editor/lib/ai_editor/links.py:52-53` also has duration-based routing toward clips in the local product. Retaining core editing behavior does not authorize enabling that route in kembar early access, because autoclip is explicitly deferred. Do not infer a duration cap from these routing thresholds.

### Reference Intake

Under FR-4, Instagram reference analysis targets approximately 10-15 latest videos/Reels, rather than separately analyzing photos, carousels, the bio, or the full archive. The alternative upload route remains 3-6 reference videos. The approximate Instagram range does not impose an exact count, popularity-based selection, or a minimum of ten videos on an account. Retrieval completeness and handling fewer available videos remain design/validation matters; actual coverage must be disclosed, with reference upload as the agreed fallback.

## Approval and Render Accounting

The rendering pipeline supports speculative rendering while previews are being reviewed. Kembar's confirmed gates now distinguish computation within a stage from advancing to the next stage: no styling before cut approval, no learning analysis before edit approval, and no persistent preference update without consent. Any speculative processing must comply with those gates. A preview must not silently finalize the account's master or consume its single final-render allowance. The exact final-render implementation and preview-compute budgets remain architecture/product-boundary work, not a reason to change the gates.

The latest entitlement is one saved, reopenable project and one successful master render per account throughout early access. A failed render does not consume the allowance; deleting/replacing the project cannot reset it. Approval and rendering must identify the exact edit version being finalized so a duplicate request or subsequent revision cannot accidentally create another master. The account-level usage record is separate from removable project data; its retention details require design. The end of early access and subsequent product offerings are not defined by this quota.

## Unresolved Media Governance

The local product's privacy assumptions cannot be copied unchanged into hosted requirements. Media ownership, retention, deletion, third-party processing, and style-reference rights need explicit decisions; see PRD section 8.3 and Q7.

## Repository and licensing boundaries

`docs/UPSTREAM-SYNC.md` identifies this checkout as the editor/hosted-development repository and `Bryyzxm/kembar-site` as the production landing source of truth. `site/` and `brand/` here are historical copies.

The existing engine retains its NextWork MIT license and notices. Hosted positioning does not revoke upstream licensing. Third-party dependency terms must be assessed for the planned service; `THIRD_PARTY_NOTICES.md` is the existing inventory, not a current legal clearance.

## Verification performed for this intake

- `python3 plugins/ai-editor/skills/cut/scripts/test_build_timeline.py`: passed.
- `python3 plugins/ai-editor/skills/cut/scripts/test_retakes.py`: passed.
- `python3 tests/check_plugins.py`: failed with 182 em-dash style violations in existing files.
- `git diff --check` before creating this draft: passed.
- Render, browser workflows, cloud integrations, and end-to-end processing were not run.

The November 16 verification record in `docs/UPSTREAM-SYNC.md` also reports historical demo issues. Those results were not rerun during this intake. Neither the two passing tests nor the presence of CI definitions proves hosted release readiness.

## Source documents

- `_bmad-output/specs/spec-landing-page-waitlist/SPEC.md`
- `_bmad-output/specs/spec-landing-page-waitlist/.memlog.md`
- `_bmad-output/planning-artifacts/briefs/brief-ai-video-editor-cooked-2026-11-11/brief.md`
- `_bmad-output/planning-artifacts/briefs/brief-ai-video-editor-cooked-2026-11-11/.memlog.md`
- `_bmad-output/planning-artifacts/briefs/brief-ai-video-editor-cooked-2026-11-11/validation/dm-scripts.md`
- `_bmad-output/planning-artifacts/briefs/brief-ai-video-editor-cooked-2026-11-11/validation/tracking.csv`
- `_bmad-output/planning-artifacts/research/market-ai-video-editors-that-match-your-editing-2026-11-11/research.md`
- `_bmad-output/planning-artifacts/research/market-ai-video-editors-that-match-your-editing-2026-11-11/digests/verification-r1.md`
- `docs/UPSTREAM-SYNC.md`
- `plugins/ai-editor/PRINCIPLES.md`
