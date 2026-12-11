# Draft Architecture Review Disposition

The review reports describe snapshots of the draft. This record identifies the resulting edits and remaining conditions; it is not a new independent review or production approval.

| Review area | Disposition |
| --- | --- |
| Account master reservation, duplicate commands, retry exhaustion | AD-3/AD-4 define workflow authority, bounded retries, terminal fencing, and one active account reservation. No master consumption on failure or cancellation. |
| Expired completion and non-project analysis jobs | AD-3 requires a live lease and a typed subject/generation. Standalone style work is fenced by its proposal; master completion binds its authorized immutable intent. |
| Stage approval and stale results | AD-2 pins approvals to revisions and states dependency invalidation. AD-3 rejects stale completions; AD-8 requires complete validated manifests before publication. |
| Project deletion and learning/publication races | AD-6 fences project work and serializes deletion with publication/learning. Slot timing and deletion behavior remain labeled proposals; master availability and physical erasure remain production gates. |
| Style learning | AD-7 requires initial named-style approval, explicit consent for reusable changes, and re-review if a base version conflicts. Sources remain account-scoped. |
| Reference uploads and reference media purpose | AD-6 explicitly gates the production upload path on transfer/count/byte/validation/cleanup budgets. AD-7 distinguishes analysis-only references from authorized output assets. |
| Retained editing behavior and watermark | AD-8 and the verification slice require baseline parity evidence and an unwatermarked final master. Preview/export watermark scope remains an explicit unresolved product boundary. |
| Runtime and licensing reality | Exact checkout pins are identified as evidence. A cold-worker spike, commercial model rights, applicable renderer terms, measured workload resources, and cache-independent retries remain production prerequisites. |
| Quality and conversational interpretation | Deferred items require clarification behavior before production conversational editing and an owner-approved evaluation method/acceptance criteria before hosted release. |

Remaining open product decisions include master availability after project deletion, reference-source retention, whether fewer Instagram videos suffice, pricing/concession, and input/compute budgets. Runtime and provider selections remain unresolved. The spine is suitable for reviewing the proposed boundaries and planning a technical spike, not for assuming the production implementation choices are settled.
