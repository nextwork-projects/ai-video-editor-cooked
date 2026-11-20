# Editorial prose review: current PRD draft

This document exists to help the product owner and downstream UX, architecture, and implementation readers understand confirmed scope and distinguish open decisions from design and launch work.

**Verdict: two small clarity fixes proposed.** This is a draft review, not final-release approval. Configuration: human readers; Microsoft Writing Style Guide.

**Preserve:** the restrained requirements voice, technical terms, testable consequences, stable identifiers, and explicit distinctions between confirmed decisions, assumptions, and unresolved matters. No product, price, or quota decisions are proposed.

**Dependency:** reviewed the current surviving text after S1–S3 were applied; respected the intentional nonapplication of S4 and S5's preservation guidance. No recommendations concern removed passages or reopen structure.

**Current measured counts:** `word_metrics.py` reports 6,939 words in `prd.md` and 1,540 in `addendum.md` (8,479 combined), with per-heading counts. The affected sections are FR-21 (306 words) and Adopted cutting baseline (353 words). No reduction target applies.

| Pass | Original Text | Revised Text | Changes |
| --- | --- | --- | --- |
| prose | **P1 — `prd.md`, FR-21, line 286:** “It does not reset per project or month.” | “The final-render allowance does not reset per project or month.” | Names the allowance explicitly; the preceding sentence mentions both project and rendering allowances. |
| prose | **P2 — `addendum.md`, Adopted cutting baseline, line 33:** “landscape defaults to 0.30 s to 0.20 s.” | “for landscape footage, silences over 0.30 s are tightened to 0.20 s.” | Distinguishes the silence threshold from the resulting pause duration. Retain the preceding semicolon. |

No further comprehension-impairing prose findings. Source documents and `.memlog.md` were not edited.
