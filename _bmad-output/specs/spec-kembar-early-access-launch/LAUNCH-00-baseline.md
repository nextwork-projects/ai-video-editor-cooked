# LAUNCH-00 baseline and decision record

Date: 2026-11-21. Scope: local release preparation, without production changes.
This record supplements the release contract; it does not amend SPEC, approve
proposed deferrals or change BMAD completion status.

## Checkout and preservation

- Canonical HEAD: `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263`.
- Branch: `feat/1-6-delete-project-preserve-render-usage`.
- At entry, the release-spec folder and `docs/KEMBAR-LAUNCH.md` were untracked
  prior work. Preserve them; do not infer permission to commit or discard them.
  During final review, START-HERE.md received only a current-checkpoint navigation
  note above its original planning text. The original contract/body remains
  preserved; final checks distinguish this intentional note from source drift.
- Sprint tracking still records stories 1.1-1.6 done, Epic 1 in progress and
  Epics 2-6 backlog. Authored-story metadata in epics.md is not implementation
  evidence. Sprint tracking was not changed.
- `hosted/README.md` and the current modules agree: only callable domain
  services exist. There is no hosted HTTP app, durable database/queue, creator
  client, mail delivery or production storage adapter in this package.
- The engine, callable domain modules and local clients remain unchanged.
  Original plan hashes and brand comparisons are recorded in
  [inventory.json](evidence/launch-00/inventory.json).
  A Git comparison also found no changes in cut, style-edit, Remotion,
  creator-teardown or PRINCIPLES since adopted engine commit
  `ffca7c70a0c9e5a8a2488d08a9e6860a0d13bcd9`; see
  [engine-preservation.json](evidence/launch-00/engine-preservation.json).
- The separate landing checkout was clean at
  `467a0742f55cead3119edbee8818306a45f49c49`. It was inspected read-only.

## Confirmed product policy

Source precedence remains current owner instructions, confirmed FR-1 to FR-23,
engine addendum, then draft architecture/UX. The release plan orders work.

- Default capacity is one saved project and one successful account-wide master
  for the entire early-access period. These are separate configurable policies.
  Deletion, month changes, failure, previews and repeat downloads do not reset or
  consume successful-master history.
- One raw file may contain exactly up to 2,000,000,000 bytes. No duration cap was
  added. Reference media has its own limits and purpose.
- Both reference routes remain required: approximately 10-15 latest Instagram
  videos by publication recency, or 3-6 uploads, with trait instructions, actual
  coverage, analysis review and approval of named reusable styles.
- Preserve adopted cut behavior, meaningful content, restoration and exact
  revision approvals. Cut approval gates styling; edit approval gates learning;
  persistent style changes require separate explicit consent.
- Retain caption, visual, music, SFX and style capabilities, English/Indonesian
  conversation/captions, and watermark-free 9:16 MP4 up to 1080 x 1920.
- Identity, waitlist eligibility, paid admission and quotas remain separate.
  Synthetic fixtures and staging grants cannot authorize production accounts.
- Do not reuse style-reference footage/audio/voice/identity/branding as output
  assets without separate authorization.

## Decision reconciliation

No new product answer was inferred from the implementation request. No D-ID is
fully closed by this session. The following distinguishes confirmed subsets,
source discoveries and choices still requiring an owner answer.

| ID | Existing evidence or confirmed subset | Remaining choice and gate |
| --- | --- | --- |
| D-01 | User authorized LAUNCH-00 and conditional LAUNCH-01. Confirmed core journey remains intact. | Epic 5/automated-checkout deferral and invitation/cohort scope remain proposals. Do not remove learning from the product contract. Not a blocker to an isolated worker spike. |
| D-02 | Python callable core can be reused; local Python/FFmpeg exist. No hosted stack is selected. Docker CLI exists but its daemon is unreachable. | Candidate API/client, DB, queue, private storage, worker/mail/model hosts, staging resource ownership/authorization, region and cost envelope. A local-only nonbillable candidate can be proposed without approving a cloud stack. |
| D-03 | Paid direction, separate admission and refusal of production test grants are confirmed. | Price/currency, concession, cohort, verified activation, refund, revocation, expiry and support destination. Production access/payment remains blocked; isolated diagnostics do not need these answers. |
| D-04 | Actual landing source was located: Buttondown embed forms at `site/index.html:253` and `site/id/index.html:244` in the separate landing checkout. No address was submitted or membership fetched. | Read-only membership API/access and synchronization, sender/domain, link/session lifetimes, logout/recovery and rate limits. Form configuration is not verified membership or delivery evidence. |
| D-05 | Inclusive raw boundary and no duration cap are confirmed. Local FFmpeg media suite passed using fixture-specific codec/audio configuration. | Production raw/reference codec/audio matrix, reference bytes/count enforcement, output codec/FPS and validation envelopes. Fixture acceptance is not product media policy. |
| D-06 | Latest-reference order, coverage disclosure and uploaded fallback are confirmed. | Provider/access terms and behavior with fewer than the target references. No platform scraping or customer reference retrieval was run. |
| D-07 | Deletion frees a slot and preserves master consumption; callable deletion is logical removal, not physical erasure. | Retention by data class, master access after project deletion, shared-style references, provider copies/backups and erasure completion. Real customer intake/deletion remains gated. |
| D-08 | Master input must never silently change revision; approvals are revision-bound. | Accepted-but-undispatched master versus a later edit, and empty-project recovery. Conflicting draft wording remains unresolved; no workflow implementation was added. |
| D-09 | Configurable bounded resources and truthful retry/progress are required. | Measured concurrency, retry/lease/recovery, queue fairness, preview budgets and operating targets. Local check timings are not worker sizing or an SLA. |
| D-10 | Existing mark, lockups, favicon and brand palette apply. English/Indonesian editing/captions are required. | Initial UI language, device matrix, provisional dark app tokens/composition and owner quality criteria. No visual approval or accessibility compliance is claimed. |
| D-11 | Preserve engine notices and dependency identifiers; record installed tools without changing pins. | Explicit commercial model/runtime/dependency terms and production transcription selection. Installed/cached models do not establish a qualified cold-worker or commercial grant. |

## Current checks

Interpreter: installed editor Python **3.12.15**, rather than system Python
3.15.0. All commands ran from this repository using
`~/.ai-video-editor/venv/bin/python` in place of `PY` below.
Machine-readable commands, exit codes and local elapsed times are in
[results.json](evidence/launch-00/results.json). Timings are diagnostics only.

| Command | Actual result | Evidence |
| --- | --- | --- |
| `PY hosted/entitlements.py demo` | Passed | [log](evidence/launch-00/entitlements.txt) |
| `PY hosted/access.py demo` | Passed | [log](evidence/launch-00/access.txt) |
| `PY hosted/admission.py demo` | Passed | [log](evidence/launch-00/admission.txt) |
| `PY -m unittest -v hosted.test_projects hosted.test_uploads.UploadTests hosted.test_uploads.ValidatorTests` | 70 tests passed | [log](evidence/launch-00/hosted-contracts.txt) |
| `PY -m hosted.test_uploads --require-media` | 10 real-media tests passed; none skipped | [log](evidence/launch-00/hosted-media.txt) |
| `PY plugins/ai-editor/skills/cut/scripts/test_build_timeline.py` | Passed | [log](evidence/launch-00/cut-timeline.txt) |
| `PY plugins/ai-editor/skills/cut/scripts/test_retakes.py` | Passed | [log](evidence/launch-00/cut-retakes.txt) |
| `PY tests/check_plugins.py` | Failed: 217 findings | [log](evidence/launch-00/plugin-check.txt) |
| `PY -m unittest discover -s tests -p test_launch_fixtures.py -v` | Initial 13 tests passed; final hardened suite: 24 passed, none skipped | [final log](evidence/launch-00/fixture-tests-final.txt) |
| `PY tests/launch_fixtures.py verify` with the recorded private pack | 11 files verified independently | [record](evidence/launch-00/fixture-verification.json) |
| `bash -n tests/demos.sh` | Passed; runner registers the fixture suite | [log](evidence/launch-00/demos-syntax-final.txt) |
| Fresh CLI generation followed by verification, without optional speech | 7 new files generated and verified | [final commands/results](evidence/launch-00/final-checks.json) |

After the fixture changes, plugin check still reports exactly the 217 baseline
findings, with no added finding in either new file. The explicit UTF-8 text I/O
fix was verified. Post-change commands/results are in
[post-change-checks.json](evidence/launch-00/post-change-checks.json).
Final review added path/format/structure/language/flag/privacy safeguards,
failure recovery evidence, successful >2-second speech coverage and CI-runner
registration. Parent reran all 24 tests and both pack checks. Exact commands,
results and SHA-256 fingerprints for both new Python files and tests/demos.sh are
recorded together in [final-checks.json](evidence/launch-00/final-checks.json).
The full demos runner and remote CI were not executed; its syntax and newly
registered command were checked locally.

All 217 static findings report an em dash: 164 in `.agents`, 31 in `_bmad`,
17 in `_bmad-output`, 4 in `.opencode`, and 1 in `brand/README.md`.
These are documentation/tooling style failures, including existing Python
tooling text. No other plugin-check category failed in this run. They block a
claim of green repository CI, but do not demonstrate failure of the separately
passing callable/media checks. They are explicitly carried forward; no check
was weakened or files mass-rewritten.

The real-media suite decodes generated small media. The callable size tests use
sparse synthetic writes. Neither demonstrates browser transfer of a valid 2 GB
video, persisted multipart recovery, durable jobs or an actual master render.

## Local resource evidence

See [resources.json](evidence/launch-00/resources.json).

- FFmpeg/ffprobe 9.0.2, Node 24.20.0 and npm 11.19.0 are installed.
- Docker CLI 29.8.2 is installed; `docker info` failed because the local daemon
  socket is unavailable. No daemon, container, provider or deployment was started.
  Docker.app is installed; alternative local VM/container CLIs were not found.
  See [container presence](evidence/launch-00/container-presence.json). Starting
  that application and qualifying an isolated candidate remain future work;
  installed software alone does not make a runnable staging path.
- The existing editor environment has faster-whisper/ctranslate2 and central
  renderer dependencies. The checkout has no renderer node_modules. Local
  installed dependencies/caches were inventoried, not used as cold-worker proof.
- Local speech synthesis is available for optional EN/ID diagnostic clips. It
  is not a selected hosted transcription/TTS provider or production rights grant.
- No chosen hosted private-storage binding, durable DB/queue, worker image,
  staging credentials or cost authorization was established from this checkout.
  This is a statement about available evidence, not the owner's external accounts.
- No secrets, private profiles, customer media or account records were read.
  No model download, API call, payment, cloud purchase or public request occurred.

## UI cleanup dispositions

No hosted creator bundle exists yet. This package records ownership and preserves
the local engine; it does not claim rendered UI acceptance. All treatments below
remain required by [ui-cleanup.md](ui-cleanup.md), starting at LAUNCH-02.
Current local source observations and file hashes are in
[ui-inventory.json](evidence/launch-00/ui-inventory.json). In addition to the
existing home-title entry, `review.html:1291` updates the title dynamically and
can restore `Claude working`; any adapted review player must replace that path
too. This is source evidence, not browser verification.

| IDs | Disposition for the hosted client |
| --- | --- |
| UI-01, UI-02, UI-03 | Use supplied lockups/favicon, accessible identity and `kembar.` initial/dynamic titles across responsive navigation. All three supplied assets are byte-identical to current landing masters; hashes are recorded. |
| UI-04 | Write the real hosted first-edit journey from service behavior. |
| UI-05, UI-06 | Omit local tool/key onboarding, provider-key forms and free-key promises. |
| UI-07, UI-08, UI-09 | Use persisted job/recovery states and video instructions; exclude Claude/Terminal/local-file actions and errors. |
| UI-10 | Exclude install/update controls and customer-accessible local handlers. |
| UI-11 | Exclude donation triggers/modal/destination entirely. Never relabel upstream Stripe donation as payment. |
| UI-12 | Keep social/Zernio/trial workflows out of launch routes while retaining engine modules. |
| UI-13 | Bind identity/admission/quota/saved-work copy to actual service outcomes. |
| UI-14 | Identify exact revision/deletion effects; configure support only after the relevant owner decisions. |

LAUNCH-02 onward must verify source/build inventory, rendered error/pending and
dynamic states, desktop/narrow layouts, keyboard behavior and actual network
calls. Backend exclusion is required; hidden controls alone are insufficient.

## Acceptance demonstration and evaluator

First proposed LAUNCH-01 demonstration: two new, isolated workers process
recorded authorized EN/ID fixtures through actual transcription, validated cut
artifacts, style plan, preview and playable portrait candidate; a browser uploads
genuinely valid exact-boundary footage to private storage, rejects one byte over
and recovers interruption with server final validation. It must consume no real
account/master allowance. This session does not claim any of that demonstration.

Technical evaluator: reproducible scripts, media decode/metadata/checksums and
app/worker integration evidence. Editorial evaluator: the product owner, or an
explicitly nominated reviewer, checks meaning, intentional repetition/hook,
restorations, scoped reference alignment, captions, visuals, music/SFX and
correction effort. Nomination and quality acceptance remain pending D-10; no
similarity percentage, numeric threshold or elapsed-time promise is invented.
Synthetic fixtures support diagnostics; representative rights-cleared human
footage/references and recorded owner review remain release requirements.

## Package readiness

| Package | Readiness after this baseline |
| --- | --- |
| LAUNCH-00 | Local baseline/diagnostic implementation verified. Full package acceptance remains open for representative authorized footage/reference intake and evaluator/criteria confirmation; see fixtures.md and SESSION-LOG.md. |
| LAUNCH-01 | Not started. A complete ready worker/upload environment has not been established. Local Docker is unavailable and no authorized staging stack/private storage is selected. |
| LAUNCH-02 | Blocked on LAUNCH-01 evidence and a qualified stack. Do not begin a hosted shell or cosmetic rebrand to bypass this dependency. |
| LAUNCH-03 through LAUNCH-11 | Not started. Existing dependency/decision gates in execution-plan.md remain. |

Next independent task: propose one concrete local-only worker/storage/browser
spike with no new cloud spending, confirm it can run on available local resources,
and resolve only the environment choice needed for LAUNCH-01. A cloud alternative
requires the actual existing staging resource names/environment and authorization
or a concrete approved budget before provisioning. Keep production closed.

Unrun: full engine demos/smoke/golden renders, actual transcription and editorial
orchestration, browser upload, clean-worker retry, model/runtime rights assessment,
provider/email/payment integration, production deploy and complete UI acceptance.
These are not implied by the passing checks above. See
[fixtures.md](fixtures.md) for diagnostic media and
[SESSION-LOG.md](SESSION-LOG.md) for the session checkpoint.
