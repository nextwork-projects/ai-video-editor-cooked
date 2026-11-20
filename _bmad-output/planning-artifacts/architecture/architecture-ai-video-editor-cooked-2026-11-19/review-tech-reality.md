# Technology reality check — architecture spine

**Reviewed:** 2026-11-19  
**Scope:** `ARCHITECTURE-SPINE.md`, the checked-in cooked. renderer and cut/style-edit runtime evidence, plus current official Remotion and CrisperWhisper documentation.  
**Verdict:** The spine is appropriately provider-neutral and its named Remotion pin is a real checkout fact, not a new hosted-stack selection. The modular-monolith/worker/ports-and-adapters elements are proposed architecture, not capabilities already implemented in this repo. No selected database, queue, object store, web framework, worker host, payment, email, AI, or Instagram provider can be validated because none is named. Before a hosted build can claim it reuses the local engine, prove the Linux worker image, isolate its state and credentials, and resolve the conditional model and rendering licenses.

## Reality-checked facts

- `plugins/ai-editor/remotion/package.json` and `package-lock.json` pin `remotion` and the listed `@remotion/*` packages to **4.0.530**. The lockfile resolves those package versions. This is the renderer version in the checkout; the spine correctly calls it a current pin and asks for a hosted spike rather than presenting it as a selected application stack.
- The project uses Remotion in more than one way. `remotion/render.mjs` calls `@remotion/renderer` locally and dynamically imports `@remotion/lambda` for its optional Lambda path. The checked-in scripts also support laptop, Modal, and GitHub Actions rendering. These are existing editing/development paths, not evidence of an existing hosted application or multi-tenant worker service.
- The standalone cut renderer uses external `ffmpeg` and `ffprobe` executables (`skills/cut/scripts/render.py`). The setup documentation requires Python 3.10+, FFmpeg 4.4+, and Node 20+; it installs locked Python dependencies and a large Remotion/Chrome renderer bundle. The Python input file includes `faster-whisper`, `av<16`, NumPy, Pillow, yt-dlp, OpenCV headless, and ONNX Runtime. This is concrete worker-image content, not just a Remotion deployment.
- The repository-level license is MIT; `skills/cut/SKILL.md` also identifies its skill as MIT. This does not relicense the model weights, Remotion packages, or other third-party assets.
- Current official Remotion documentation says Lambda runs its managed runtime; the runtime table maps Remotion versions from 4.0.415 onward to Node 24.x. It documents configurable Lambda disk (512 MB–10 GB), memory, and timeout, with a maximum 900-second timeout, and notes that temporary storage must hold chunks and the concatenated output. The Remotion Lambda docs describe Lambda and S3 resources in the operator's AWS account; they do not describe Remotion as a hosted rendering service.
- Current official Remotion pricing/terms distinguish free use for an individual or company of up to three people from a Company License for larger organizations. Automator use is priced per successful render, with a $100/month minimum for Company License holders. The terms classify programmatic rendering/video-editor automation accordingly. The current licensing docs say `licenseKey` telemetry is voluntary below Remotion 5.0; that telemetry detail is not a waiver of applicable license terms.
- Current official CrisperWhisper documentation distinguishes MIT inference code from the standard model weights and their outputs, which are non-commercial under the research license absent a separate written commercial license. Its current model page also says commercial licenses are available. The repo itself notes this restriction in `transcribe.py` and setup docs.

## Findings and adoption gates

### 1. Remotion licensing is a conditional product and operating-cost gate

**Location:** Spine § Structural Seed, line 109; worker/render approach in §§ AD-1 and AD-8.

The spine correctly calls out license verification, but the external constraint is material enough to carry as an explicit release gate. A hosted editor that automates video rendering is the documented Automators use case. If the operator does not qualify for the free license (individual or organization of at most three people), official current terms show $0.01 per successful render and a $100/month minimum. Team/org size is not specified here, so this is conditional, not a claim that the project already owes this fee. AWS/worker costs are separate. A missing `licenseKey` in the existing v4 renderer is not proof of a license exemption; below v5 it affects telemetry/reporting, while applicable license terms still govern use.

**Gate:** Confirm the operator's eligibility and obtain the required license terms before production automation; include its minimum spend independently of infrastructure estimates. Recheck the exact terms applicable to pinned v4.0.530 at procurement time.

### 2. CrisperWhisper cannot silently remain the hosted commercial default

**Location:** Spine §§ AD-1 and AD-8 (engine reuse); `plugins/ai-editor/skills/cut/scripts/transcribe.py:18-28, 400-402` (existing behavior).

The local `auto` engine selects Scribe if a key exists, otherwise CrisperWhisper if installed, otherwise faster-whisper. CrisperWhisper's code is MIT, but current standard weights and their generated outputs are separately restricted to non-commercial use absent a signed commercial license. Consequently, copying the local auto-selection behavior into a paid/production hosted editor could select a disallowed model and produce restricted outputs. The spine does not name transcription provider behavior, so this is an engine-adapter adoption gate rather than a defect in its proposed architecture.

**Gate:** Make engine selection explicit in hosted configuration and exclude CrisperWhisper unless the required written commercial grant covers both deployment and outputs. Verify terms for any alternative model/API as well.

### 3. Remotion 4.0.530 implies a runtime split that the worker spike should exercise

**Location:** Spine § Structural Seed, line 109; setup/runtime facts in § First Hosted Verification Slice.

The exact pin is verified in the checked-in manifest and lockfile. For the optional `@remotion/lambda` route, current official docs map this version line (4.0.415+) to AWS Lambda Node 24.x. The local setup requires Node 20+, and the existing Modal render image is documented as Node 22. These facts describe different render targets; they do not establish that the hosted worker has chosen Lambda, Modal, Node 24, or any other provider. They do mean the existing local setup baseline cannot be copied as a claim about Lambda's runtime.

**Gate:** In the hosted spike, exercise the exact lockfile and compositions in the intended worker/runtime. If selecting Remotion Lambda, verify the deployed function version/runtime and required IAM/runtime-management settings. If rendering directly in a container, qualify that image separately. Keep the 4.0.530 statement scoped to the current renderer checkout.

### 4. The cooked. render engine is not a self-contained Remotion package

**Location:** Spine §§ AD-1 and AD-8; `plugins/ai-editor/skills/cut/scripts/render.py`; `plugins/ai-editor/remotion/render.mjs`.

Cut generation invokes system `ffmpeg`/`ffprobe`; other stages import the repo's Python modules and locked scientific/media packages. The renderer requires Node dependencies plus Chrome Headless Shell and platform libraries. Existing setup documents a roughly 700 MB Remotion/Chrome installation, while the worker's Python side needs its own reproducible environment and model files. Remotion's bundled FFmpeg on Lambda does not satisfy calls from the separate Python cut scripts. Therefore “reuse the renderer” alone does not establish a runnable worker.

**Gate:** Treat the engine as a versioned, image-built runtime: declare and pin Python, Node, browser, FFmpeg/ffprobe and OS libraries; include only required Python/model dependencies; run the actual cut → plan → preview/master path on the target Linux architecture. Confirm codecs and licensing for the FFmpeg build and supported user codecs.

### 5. Local filesystem and home-directory assumptions need an explicit adapter boundary

**Location:** Spine §§ AD-1, AD-3, AD-6, and AD-8; `plugins/ai-editor/skills/cut/scripts/transcribe.py:10-12, 274-307`; `plugins/ai-editor/remotion/render.mjs:78-90`.

The existing scripts are organized around edit directories, local paths, temporary working directories, and a persistent `AI_EDITOR_HOME` cache/model tree. The transcription cache key includes a resolved filesystem path and local file metadata. Renderer plans refer to media files and are bundled from a local public directory. Those assumptions differ from account-scoped object IDs, leased/retried work, and disposable worker instances. The proposed engine adapter and declared-artifact rule can contain the difference, but code reuse by itself does not implement that translation or make cache identity portable.

**Gate:** Define a worker input/output manifest with immutable object IDs and checksums, stage media into per-attempt scratch space, pass explicit paths/configuration to scripts, and ensure retry/restart behavior does not rely on a prior worker's local cache. Keep durable workflow authority in the application as proposed.

### 6. Existing cloud-render credentials are user-owned, not a hosted tenant model

**Location:** Spine §§ AD-1, AD-5, AD-9; `plugins/ai-editor/remotion/render.mjs:15-16, 212-225`; setup Lambda instructions.

The checked-in Lambda path expects AWS credentials in the local process environment. Its setup guide provisions a user's AWS user/key and first-render S3 bucket/function in that user's account. This is useful evidence that a Lambda render path exists, but it is not a ready-made service identity model for a hosted product. Reusing the local credential pattern in a hosted worker would couple customer jobs to long-lived credentials and risk cross-account access. The spine's worker isolation/account-scoped references are appropriate proposed controls, not existing implementation.

**Gate:** If adopting Lambda, design an operator-controlled least-privilege worker identity and tenant/object authorization explicitly; never accept or persist arbitrary customer AWS credentials by inheriting the local workflow. Verify private output handling and cleanup under the chosen IAM policy.

### 7. The 2 GB upload bound does not establish rendering capacity

**Location:** Spine §§ AD-6, AD-8, and First Hosted Verification Slice, steps 1–3.

The 2,000,000,000-byte value is an input-transfer/project rule, not a tested end-to-end capacity guarantee. The existing Remotion Lambda script uses 2,048 MB disk, 2,048 MB memory, a 240-second timeout, and at most nine parallel Lambdas; these are local-script settings, not spine selections. Official Remotion docs note that Lambda's scratch disk must hold chunks and final concatenation and that maximum invocation timeout is 900 seconds. The PRD/spine also has no footage-duration cap. A successfully uploaded 2 GB file could still exceed worker scratch, processing-time, cost, or output limits depending on codecs, duration, and render path.

**Gate:** Keep the proposed boundary test, but measure representative long/high-resolution footage through the full hosted path, including peak scratch/output size, retries, timeouts, and cost. Set separate upload, duration/complexity, worker-resource, and output constraints from measured evidence. Revisit Lambda-specific settings only if Lambda is selected.

### 8. The current dependency lock is not a hosted deployment specification

**Location:** Spine §§ AD-8 and AD-9; `plugins/ai-editor/requirements/requirements.in`, `requirements.lock`, and `plugins/ai-editor/remotion/package-lock.json`.

The repository has a hashed Python requirements lock and exact Remotion package lock, but its installer and platform conditionals target a local editor installation. The Python lock was compiled with a Python 3.10 target and contains platform-specific dependencies; optional CrisperWhisper and Modal are installed separately. It does not define a worker container, model artifact provenance, OS package list, or multi-platform image digest. Treating these locks as sufficient hosted reproducibility would omit runtime/system dependencies and optional-path controls.

**Gate:** Derive and test a minimal production worker image from the existing locks; record base image and system package versions, model source/version/license/hash, and renderer lock hash. Do not install every optional local feature into the worker by default.

### 9. Proposed infrastructure patterns are not current codebase capabilities

**Location:** Spine §§ Design Paradigm, Invariants & Rules, and Structural Seed.

The repository contains local editing tools, a review UI, local/cloud render scripts, and a separately owned landing page (`docs/UPSTREAM-SYNC.md`). The transactional DB, hosted application, durable dispatch, private worker interface, account-level entitlement, revision state, and provider ports in this spine are proposed architecture. No selected framework/database/queue/object store or hosted control plane is named or found in the reviewed artifacts. This distinction is clear in places via `[ASSUMPTION]` and deferred decisions, but it should remain explicit in downstream planning and implementation claims.

**Gate:** Do not mark the patterns as implemented or provider-validated until the architecture decision and hosted end-to-end spike exist. The deferred framework/storage/dispatch/hosting row is properly unresolved; make downstream choices against tested workload and operations rather than treating local Modal/Lambda support as that decision.

### 10. The first slice tests user-visible flow, but should qualify engine and worker portability separately

**Location:** Spine § First Hosted Verification Slice, steps 1–3.

The slice appropriately exercises upload, approvals, redelivery, deletion, and quota. As written, it does not explicitly require a cold worker start from the production image, an unavailable/evicted local cache, missing optional model/provider configuration, malformed or unsupported media, or parity checks against the adopted local cooked. baseline. Those conditions are where the filesystem, dependency, license-selection, and runtime assumptions above become observable.

**Gate:** Add acceptance evidence for cold-start image boot, isolated attempt scratch, deterministic engine inputs/outputs, a retry on a different worker, and supported/unsupported codec behavior. Capture the selected transcription engine/model and renderer version in each result manifest; fail closed when a production license/configuration is missing.

## Proposed patterns vs unresolved choices

| Spine content | Reality status |
| --- | --- |
| Modular monolith; separate workers; DB-authoritative state; private object storage; durable dispatch; ports/adapters | Architectural patterns proposed by the spine; no implementation/provider verified in this repo. These are not contradictions or technology selections. |
| Remotion 4.0.530 | Verified existing exact renderer pin in the checked-in manifest and lockfile. Not a new hosted app-stack choice. |
| Remotion Lambda, Modal, laptop, GitHub Actions | Existing optional/local editing render paths. Not evidence that the hosted service has selected one. Current script defaults/limits should not automatically become hosted architecture. |
| Python 3.10+, Node 20+, FFmpeg 4.4+; locked Python and JS packages | Verified local editor setup requirements. Hosted base image, supported runtime combination, codec matrix, and model deployment remain unverified. |
| Database, dispatch/queue, storage, worker host, web framework, payment, email, identity, AI, and reference-retrieval providers | Explicitly deferred or generic categories; no named provider/version in the spine to validate. No recommendation made here. |
| Revision, entitlement, retry, authorization, retention, and deletion rules | Proposed service invariants. Review this report as technology fit evidence, not as implementation proof or a correctness certification of every business rule. |

## Official references

- Remotion License & Pricing: <https://www.remotion.dev/docs/license/pricing>
- Remotion Terms: <https://www.remotion.dev/docs/terms>
- Remotion Lambda runtime: <https://www.remotion.dev/docs/lambda/runtime>
- Remotion Lambda overview and limits: <https://www.remotion.dev/docs/lambda>
- Remotion Lambda deployment API: <https://www.remotion.dev/docs/lambda/deployfunction>
- CrisperWhisper official repository and model licensing: <https://github.com/nyrahealth/CrisperWhisper>
- CrisperWhisper 2.0 model license (weights and outputs): <https://huggingface.co/nyralabs/CrisperWhisper2.0_small/raw/main/LICENSE.md>

The licensing and runtime statements above were checked against the official pages on the review date. Provider pricing, product terms, runtime lines, and licenses can change; recheck before production procurement and deployment.
