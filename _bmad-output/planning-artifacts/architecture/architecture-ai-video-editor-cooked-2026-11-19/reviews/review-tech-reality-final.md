# Technology reality review — architecture spine

**Reviewed:** 2026-11-19  
**Scope:** `ARCHITECTURE-SPINE.md`, relevant checkout runtime/configuration evidence, and current official Remotion and CrisperWhisper documentation.  
**Verdict: Pass with production gates unresolved.** The spine remains provider-neutral and now carries the material local-engine, dependency/license, worker-runtime, filesystem, and 2 GB capacity facts into explicit verification/deferred gates. The 4.0.530 Remotion pin is accurate as a checkout fact, not a hosted-stack decision. CrisperWhisper is explicitly excluded absent commercial rights for deployment and outputs. The PRD’s unresolved input and processing boundaries are also visible in the spine; they are not presented as capacity already proven. No web framework, database, queue, storage, worker host, or model provider is selected or justified by this review.

## Remaining issues / closure evidence

1. **Close the rendering-license gate before production automation.** Spine § Structural Seed and Deferred correctly require license/operating-term verification. Record the operator’s actual eligibility and the applicable terms for the pinned Remotion 4.0.530 version before enabling production renders. Current official pricing describes free eligibility for individuals and organizations of up to three people; otherwise its Automators option is $0.01 per successful render with a $100/month minimum, while cloud infrastructure is separately charged. The current general Terms page labels its v5 terms as upcoming; use the v4 terms for a v4 deployment and verify the applicable commercial arrangement rather than assuming current v5 wording applies. The spine’s fail-closed license/configuration behavior should explicitly cover this decision.

2. **Treat input/compute limits as a real PRD handoff blocker, not a 2 GB capacity claim.** The spine properly states that a valid in-limit file should not be rejected solely for duration and calls for workload/resource/cost measurement. Before production, resolve supported raw and reference media, reference upload size/aggregate limits, preview/revision budgets, and the worker resource/queue envelope using representative long/high-resolution files. The PRD’s no-duration-cap promise and 2,000,000,000-byte upload bound do not establish that every valid file can finish within a chosen worker’s disk, memory, timeout, or cost budget.

3. **Make worker portability acceptance explicit in implementation evidence.** The spine now calls for a pinned image, empty-cache cold start, per-attempt scratch, checksummed object inputs/results, and retry on another worker. Confirm the hosted adapter passes explicit staged paths/configuration and never depends on a prior worker’s `AI_EDITOR_HOME`, path-keyed local cache, or persistent filesystem. The checkout’s cut scripts invoke system `ffmpeg`/`ffprobe`; the Remotion rendering setup separately brings Node dependencies and Chrome, so validate the complete pipeline and model artifacts on the target image—not just the Remotion package.

## Verified facts and coverage

- `plugins/ai-editor/remotion/package.json` and `package-lock.json` pin Remotion and the listed `@remotion/*` dependencies at **4.0.530**. Existing laptop, Modal, GitHub Actions, and optional Lambda paths are not proof of a hosted worker deployment.
- The local setup documents Python 3.10+, FFmpeg 4.4+, Node 20+, locked Python packages, and an approximately 700 MB Remotion/Chrome installation. The separate cut code uses system `ffmpeg`/`ffprobe`; this is a broader runtime than a standalone Remotion package. Spine §§ AD-8, AD-9, First Hosted Verification Slice, and Deferred now require qualifying the actual worker image and its dependencies.
- The existing local scripts use local media paths, temporary workspaces, and `AI_EDITOR_HOME` for caches/models. The spine’s object-ID/checksum contracts and isolated scratch directory establish the right adapter boundary; the portability check above remains necessary to demonstrate the scripts actually honor it.
- The current Remotion Lambda runtime documentation maps versions from 4.0.415 onward to Node 24.x. Therefore the 4.0.530 Lambda path maps to Node 24, while local setup’s Node 20+ requirement is not proof of Lambda compatibility. Lambda disk, memory, timeout, and cost constraints are conditional on selecting Lambda; the spine correctly leaves the hosting choice open and requires a cold-start workload spike.
- Official CrisperWhisper 2.0 licensing separates MIT inference code from non-commercial model weights and generated outputs; commercial use requires a separate written commercial license. Spine § Deferred explicitly excludes CrisperWhisper absent a grant covering deployment and outputs, and § AD-8 requires missing production model/license configuration to fail closed.
- The PRD states its raw-footage 2 GB limit is a product boundary, not a processing benchmark, and leaves supported formats, reference limits, and compute budgets open. Spine § AD-6 and Deferred now state these limits as unresolved and preserve the no-duration-cap decision rather than claiming proven throughput.

## Official references checked

- [Remotion License & Pricing](https://www.remotion.dev/docs/license/pricing)
- [Remotion Terms for v4.0](https://www.remotion.dev/docs/terms-4-0)
- [Remotion Terms (v5; marked upcoming)](https://www.remotion.dev/docs/terms)
- [Remotion Lambda runtime](https://www.remotion.dev/docs/lambda/runtime)
- [Remotion Lambda overview and limits](https://www.remotion.dev/docs/lambda)
- [CrisperWhisper official repository and license summary](https://github.com/nyrahealth/CrisperWhisper)
- [CrisperWhisper 2.0 model license](https://huggingface.co/nyralabs/CrisperWhisper2.0_small/raw/main/LICENSE.md)

License, pricing, runtime, and provider terms can change; recheck them at procurement and deployment. This review validates architecture-to-reality framing, not the operation of a hosted end-to-end service.
