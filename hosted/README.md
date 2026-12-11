# hosted

The hosted application's domain core and callable services.

## Local hosted foundation (LAUNCH-02)

`config.py`, `persistence/`, `api/` and `web/` compose these cores behind a local Kembar shell:
SQLite adapters for the ports, an explicit fail-closed configuration, a documented JSON API and four
pages (access, saved work, one project, reference coverage). It is a development/staging foundation,
not production readiness: production startup is refused until LAUNCH-03 adds the real waitlist and
mail adapters. See [api/README.md](api/README.md) for configuration, routes, operator commands and
the checks.

## Project editor

Build the browser player from the installed Cooked renderer before starting the hosted service:

```sh
python3 -c 'import sys; sys.path.insert(0, "plugins/ai-editor/skills/style-edit/scripts"); import preview; preview.build_bundle()'
```

Open a saved project at `/work/<project>` to resume in Setup, Cut review, Styling, or Edit preview. Existing `/work/<project>/editor` links open the same workspace. Setup can open reference analysis in the side panel and select the saved style when it returns. The edit rail opens Media, Text, Captions, Properties, and Sounds. Notes and Drafts share the feedback panel. Draft comparison plays in the centre of the workspace. Notes are stored in the browser.

The workspace layout follows NextWork's MIT-licensed [Cooked review window](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/plugins/ai-editor/lib/ai_editor/review.html) and [style picker](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/plugins/ai-editor/lib/ai_editor/home.html).

The editor uses the revision's archived render plan and authenticated media for live playback. Overlay moves, size and timing changes stay in the current browser session until **Render changes** queues a revision. The resulting revision goes through stills review, edit approval and master render. Older drafts without a plan archive, or installations without the browser bundle, play the rendered MP4.

## Initial cut and private review (Story 3.1)

Start the web service as in [api/README.md](api/README.md). The project must already have
one validated raw upload attached through `Uploads` and a style pinned by the existing
style-selection service. The local shell does not add browser upload or style setup in this story.
Compose raw intake with `PrivateLocalObjects(config.state_dir / "objects")`, the same host-private
directory the cut service uses. The web request only queues work; it does not run FFmpeg or call a
model. Run `python3 -m hosted.cut_worker` as a separate process on the same host and state directory,
or use `--once` to process at most one attempt.

**Operator configuration for the worker only:**

| Setting | Requirement |
| --- | --- |
| Runtime | Unix with the hosted Python environment, `faster-whisper`, `ffmpeg` with `libx264` and AAC, and `ffprobe` on `PATH`. |
| `KEMBAR_CUT_WHISPER_DIR` | Absolute path to a provisioned, preferably read-only multilingual CTranslate2 Whisper model directory (`config.json`, `model.bin`, `tokenizer.json`, `vocabulary.txt`). Use the checked cooked. model pin where possible. No model is downloaded during an edit. |
| `KEMBAR_CUT_EDITORIAL_PROVIDER` | `openai`, explicitly selected, **or `local`** for the deterministic local provider (below). |
| `KEMBAR_CUT_EDITORIAL_MODEL` | An approved Chat Completions model supporting JSON mode. Select a pinned model revision; the worker also records the model reported in the response. OpenAI only. |
| `KEMBAR_CUT_OPENAI_API_KEY` | Supply through the worker's secret store/environment, not the browser, repository, or web process. OpenAI only. |
| `KEMBAR_CUT_ALLOW_TRANSCRIPT_EGRESS` | `yes` **only** after operator approval of provider credentials, applicable account data controls, permissions and consent for transcript processing. Only the initial cut's compact transcript and candidate evidence are sent to `api.openai.com`, not footage or later correction requests. `store: false` is requested; it does not establish the provider's retention terms. OpenAI only. |

The `local` provider (`KEMBAR_CUT_EDITORIAL_PROVIDER=local`) needs no credentials and sends
nothing anywhere: it applies only the conservative, code-decidable parts of the editorial rules
to the candidate evidence (cut the broken earlier attempt of a restart, cut a trailing fragment,
cut meta talk and alternate hooks; fillers are left to the timeline settings). It is weaker than
a language-model editor — expect to correct more by hand — but corrections need no provider in
either mode. Provenance records `editorial_provider: local` and `local-heuristic-1`.

Without a usable provider the worker refuses to produce an initial draft. Corrections reuse the
parent's transcript and editorial plan; they require the same local ASR model and no provider
credentials or egress. No synthetic provider can be
selected from the environment or browser. Each attempt uses a private workspace and quiet child
processes without the editor's desktop profile, cache or provider key. A claim lasts at most 15
minutes, with at most two attempts per accepted job; the worker never renews an expired lease.
Unclaimed work (or work waiting to be reclaimed) expires one hour after acceptance, and can be
submitted again. The worker retries only bounded SQLite `BUSY`/`LOCKED` contention at the loop
boundary; it does not clear a live lease to recover from contention. An immutable, never-reused
project ID is the local project generation: the project store rejects even a generated ID that
matches a tombstone, so deletion and recreation cannot give an old attempt authority.

Verified results are immutable H.264/AAC MP4s. The receipt binds the verification to exact video
bytes, input digest, timeline and the versioned job binding (including operation and attempt). The
worker checks the adopted cooked. fork commit `98c0a16f95e5aa66e13856aaf7ac2160ebdf72b0` against
the expected cut-script/library tree and dependency-lock digests. It records those hashes plus
the actual Whisper files, installed ASR package versions, Python, FFmpeg/FFprobe, and editorial
model/prompt. This is staging provenance, not a bit-for-bit production image or a provider guarantee.
The source must be at most 30 minutes and have one audio track; additional tracks are rejected
rather than assuming ASR and FFmpeg will pick the same stream.

The authenticated review offers a visible draft ID, seekable cut timecodes, source timecodes for
removals, and same-revision original-language captions (English or Indonesian, not translations).
Video byte ranges and captions need an owner session **and** a grant for this revision that expires
after ten minutes. Refresh playback for a new grant on the current draft. Expiry is checked on
each new request, not against bytes already received or a stream already in progress. A correction
leaves the current, clearly labeled preview visible until a different draft is verified and published.
Repeating the same active intent on that revision returns its existing job.

Supported English/Indonesian requests use an exact quote: `Keep "this line"` or
`Kembalikan "kalimat ini"` to restore a previously removed quote (including a single word inside a
longer removal), and `Remove "this line"` or `Hapus "kalimat ini"` to cut retained speech. If a quote
repeats, append `occurrence 2` or `kemunculan 2` (counting from the top of the source transcript,
including removed words). `Restore removal 2` / `Kembalikan potongan 2` and `Restore pause 2` /
`Kembalikan jeda 2` restore the numbered removal or pause shown in the review. Pause ordinals are
derived from the displayed revision, reserve slots for gaps that are not offered, and never come
from a caller-supplied timestamp. Manual cuts cannot remove words marked as containing unheard
speech. `Leave longer pauses`, `Tighten pauses`, `Panjangkan jeda` and `Persingkat jeda` choose a
pacing preset. Ambiguous or stale requests are refused. A restore that would necessarily retain
audio from an adjacent still-removed word is refused before queueing with a named
`overlapping_removal` reason and a recovery suggestion; the current revision and its approval stay
unchanged. Punctuation-only or zero-length labels are likewise refused before queueing with
`unrestorable_span`. Acceptance only queues intent, not verified application. Restored material is
carried as explicit, source-time keeps in each immutable manifest and re-verified in the rebuilt
timeline, so a later, unrelated rebuild cannot re-trim it. A rebuild with an unchanged timeline
returns `no_change` without publishing. Unresolved speech splices and failed speech verification are
errors and do not publish.

**Approval (Story 3.2).** `Approve cut` records one idempotent approval event bound to the owner,
program, project, cut-review stage and the exact reviewed revision. Re-approving returns the same
event; a reload shows it. A newer draft is unapproved until separately approved: the styling
eligibility gate checks the current revision inside one transaction and refuses stale, foreign,
wrong-stage, unapproved and pending-job requests. Approval authorizes styling only. It does **not**
start styling, render a master, reserve allowance or write sprint status; production provider
authorization and qualification remain operator actions (Epic 4 owns the styling dispatch).

**Local replay without credentials or network:** Run
`python3 -m unittest -v hosted.test_cuts hosted.test_api.CutApiTests hosted.test_web`.
The integration fixture synthesizes a video with silent gaps, injects test-only ASR labels and
editorial decisions, runs the actual cooked. timeline, FFmpeg render and speech-diff verifier,
and checks review JSON, captions and authenticated playback over HTTP. For repeatable browser
coverage, set `CHROME_BINARY` to a local headless-capable Chrome/Chromium executable with H.264/AAC
support and run `python3 -m hosted.browser_cut_smoke` with Node 22+ and Unix FFmpeg. It uses an
isolated Chrome profile, a loopback app and the synthetic fixture; it is not run by the CI browser
matrix. These checks do not prove ASR accuracy or the live editorial provider's behavior.

**Worker rollout.** The verification receipt binds `source_fps` and the manifest now carries
`keeps` and `restored_words`, so an older worker cannot satisfy the upgraded validator. Drain the
queue and let every in-flight cut job finish (completed or failed) before deploying the upgraded
app and worker together; do not add compatibility for mixed versions.

**Production qualification not performed.** Before enabling live traffic, an operator must verify
provider permission and retention, provision a sandboxed runtime with read-only inputs and bounded
resources/network, run consented English and Indonesian takes with the actual model/provider,
listen for clipped beats or missing speech, and exercise recovery and authenticated playback on
the deployed worker/storage path. This local SQLite/filesystem adapter does not settle production
storage, deployment isolation, deletion retention, or reconciliation of orphaned private blobs
and workspaces after a process crash. Project deletion immediately revokes new review and media
requests; bytes already sent and any retained storage copies are outside that logical revocation.

## Styled preview from the approved cut (Story 4.1)

Styling starts **only** from an approved, current cut and an exact, approved named style pinned to the
project. `Edits.request` rechecks approval, cut currency, stage, active-job absence and style
ownership/version/approval in one serialized transaction. The durable catalog retains exact historical
versions; the dispatch transaction snapshots the style id, version, instructions and
content-addressed guidance into the immutable `edit_jobs` row. The worker never reads a saved style,
a personal profile, `taste.json`, custom presets, a local review server or a browser login.

The hosted adapter (`edit_worker.py`) materializes the pinned cut artifact and caption words from
account-scoped objects into an isolated scratch directory with a worker-local `AI_EDITOR_HOME`, writes
a pinned `style.json`, calls the unmodified cooked. `plan.py build` and `check.py plan`, renders through
`edit.py`, and submits a manifest carrying engine, style and cut provenance. Only a complete manifest
with the exact attempt binding, matching digests and provenance advances the project from `styling`
to `edit_review`; staged or failed output is never reviewable. Results are fenced by the live lease,
the current cut/style pin, the subject generation and the publication transaction. Stale, duplicate,
expired, tampered and deleted-subject results cannot publish.

The preview is shown in the project workspace as an **edit preview, never a master**. It carries a
9:16 player with labeled controls and no autoplay audio, the exact result id, cut revision and style
version in the stage header, and a textual provenance summary. A short-lived, owner-scoped playback
grant serves the private `edit-objects` artifact through the project page; missing, expired, foreign
or wrong-revision grants return a generic not-found. Styling never writes master history, never
changes a saved named style or its pin, and creates no approval implicitly. Exact edit approval now
starts proposal-only learning (Story 5.1 below). Media access and commands are account-private.

Run `python3 -m unittest -v hosted.test_edits hosted.test_api.EditApiTests hosted.test_web` for the
domain, real-worker/FFmpeg, HTTP and source checks. `python3 -m hosted.edit_worker` runs the separate
worker against the same state directory; its default renderer needs the installed cooked. renderer,
while the tests inject an FFmpeg renderer that produces a real playable 9:16 artifact.

## Visual prep before stills

The default path selects visuals locally. The worker checks known, spoken brands with
Cooked's logo-pack and groups verified brands mentioned in the same sentence. It can build
word-timed motion from frames of the approved cut for notes and progress beats, using the
installed Cooked motion toolchain. A missing tool or failed clip check leaves the template in
place. Motion is applied to overlay layouts and follows the style's motion settings.

To offer model-assisted selection on the project page, set
`KEMBAR_EDIT_ALLOW_TRANSCRIPT_EGRESS=yes`, `KEMBAR_EDIT_VISUAL_BASE_URL` (the provider's HTTPS API
base, including its version path), and `KEMBAR_EDIT_VISUAL_MODEL` (a Chat Completions model
with JSON mode) on both the web and edit worker processes. Set `KEMBAR_EDIT_VISUAL_API_KEY`
or `KEMBAR_EDIT_VISUAL_API_KEY_FILE` in the edit worker's environment only. The checkbox shows
the transcript recipient and starts unchecked. Each consent applies to that cut and endpoint.
The request sends transcript excerpts and sets `store` to false. The provider proposes word indices for logos,
notes and spoken percentages. The worker grounds them in the transcript, checks its output
against a closed schema and falls back to local selection on provider errors. Arbitrary page
URLs and executable motion compositions from the model are outside the supported routes.
The selected recipe is recorded when stills are ready. Revisions reuse it without sending
the transcript to the model again. Stills approval and render checks apply to either route.

## Revising the preview through conversation (Story 4.2)

A creator can describe one change in plain English or Indonesian from the edit panel. **Nothing is
sent to a model without explicit per-request consent**, and the workspace discloses the interpreter
honestly: when none is configured the named `interpretation_unavailable` refusal is returned and no
egress happens. `edit_interpretation.py` is an explicit opt-in port; tests inject `FixtureInterpreter`
only. To enable the hosted interpreter set all four environment variables for the application:
`KEMBAR_EDIT_INTERPRETER_PROVIDER=openai`, `KEMBAR_EDIT_ALLOW_REVISION_EGRESS=yes`,
`KEMBAR_EDIT_INTERPRETER_MODEL=<model>` and `KEMBAR_EDIT_OPENAI_API_KEY=<key>`. The provider,
egress flag, model and key are all required: with any of them absent `from_env()` raises
`interpretation_unavailable`, the browser never sees a provider or key, and no request is sent. The model sees the request text and a few preview facts, never a credential, path, media or
engine input, and returns a closed decision: one `action`, or a `clarify`/`decline`.

Every decision is untrusted. `interpreted_action` enforces exact keys, closed action names and bounds;
the trusted application maps the action to one target (`captions`, `visuals`, `music`, `sound`),
recomputes the effective detail from the parent and refuses a `no_change` ask. Clarifications and
declines are honored by name (`needs_clarification`, `unsupported_revision`), recorded as turns and
queue nothing; malformed or multi-target output is `provider_decision_invalid`. Missing consent is
`revision_egress_not_consented`, and no interpreter is `interpretation_unavailable` (503).

Each accepted revision is parent-linked to the exact current preview, carries the interpreter model,
prompt hash and a canonical decision digest, and stores the ordered cumulative operations. The worker
replays them on a freshly built plan before `check.check_plan` and renders only if the plan still
matches the promised trait detail, so a later revision never resets a trait changed earlier. Only a
complete validated manifest advances `projects.edit_revision`; the previous preview stays visible and
playable until then. Failed, expired, tampered, superseded or cross-account results leave the last
confirmed preview reviewable and the creator can rephrase.

Turns are append-only, scoped to the project and shown as text in the conversation panel. Revision is
**project-local**: it never writes a saved style, consumes the master allowance, changes the cut
approval, or creates an edit approval or learning proposal. A newly published edit requires its own
explicit approval. Engine scripts stay read-only; the worker keeps isolated scratch/home and never reads a local
profile, taste, preset or review server. A preference like “make all my videos look like this” applies
to this preview only until the edit is explicitly approved and learning is reviewed. No preference is saved.

## Approving the reviewed edit (Story 4.3)

The player identifies the full edit revision, cut revision, selected style id and version. **Approve
edit** saves one durable event for that exact current preview; repeated calls and reload return the
same event. Approval stays in `edit_review` and starts proposal-only learning as described below,
without rendering or usage reservation.
The additive `007_edit_approvals` migration preserves existing previews as unapproved.

Historical approval is audit history, not current authorization. Both queued and running cut/edit
replacement work pause approval and downstream eligibility. A successful new preview needs a new
approval. A failed or declined edit revision retains the previous preview and its approval, usable
again once work settles if its cut and style inputs are still current.

To change an approved edit's cut, use the Initial cut correction controls. Cut and edit replacements
exclude each other in the same database transaction. The previous preview remains playable; publishing
the correction returns to cut review and marks that edit stale. Approve the current cut, start styling,
review the regenerated preview and approve it separately. Old approval remains historical. Failed cut
corrections leave the existing cut and edit usable. Each panel refreshes after changes in the other;
a failed status refresh disables approval and revisions until retry, preserving unsent notes.

`Edits.learning_prerequisite` and `Edits.master_prerequisite` are informational checks only: they return
the exact approved identity with `prerequisite_only: true` and `dispatched: false`. They create no
learning worker, proposal, render, reservation, saved-style write or usage entry. Future consumers must
call `SqliteEdits.require_edit_approval(connection, scope, revision)` **inside their dispatch write
transaction**, sharing its live project, current edit/cut/style and pending-job checks. An earlier HTTP
response is never a reusable authorization token.

`CHROME_BINARY=/path/to/chrome python3 -m hosted.browser_edit_smoke` runs the executable approval,
reload, failed-refresh, concurrent-revision, recut/regenerate and mobile-layout checks. It uses fixture
ASR/interpreter decisions and an FFmpeg preview renderer; it verifies the real browser/HTTP/database
journey, not speech recognition accuracy or the production Remotion renderer.

## Final master and timeline export

An approved current edit can have one master job. Start the local background worker with
`python3 -m hosted.master_worker` using the same state and environment as the web process.
A new preview keeps its render inputs so its master uses the exact approved plan and cut.
Older previews whose plan archives were removed are repackaged from the approved MP4 with
stream copy. Both routes publish an account-private MP4. Downloads support byte ranges.

The account-wide allowance is checked when a job starts and again at publication. Only
successful publication records one consumption. Replays and downloads reuse the existing
master. Stale or failed jobs can be requested again with a current approval.

The timeline export contains a cut-only CMX3600 EDL and, where an archived plan provides
styled captions, an SRT. Relink the EDL to the original take. The MP4 carries all rendered
effects and overlays. The hosted path currently renders 9:16 video locally.

## Interactive review

Select transcript words to cut or restore several ranges in a single draft. The selection uses
source-word indices tied to the visible revision. A cut that lands in speech keeps the previous
draft available. The cut timeline shows retained source segments in playback order.

The styled preview timeline shows captions, zooms and overlay timing from the rendered plan.
It is available for previews published by a worker with the timeline migration. Compare
earlier cut and edit drafts side by side with the current draft. Ordinary overlay cards support
width and vertical position changes through a new preview with stills and render checks.

## Reusable learning after approval (Story 5.1)

Exact usable edit approval enqueues one durable local analysis in the approval transaction. Duplicate
approval or `Learning.request` replays the latest generation for that revision. The existing standalone
learning/master prerequisite routes remain informational. Learning is independent of master rendering:
it reserves no allowance and adds no master prerequisite or branch order.

Run `python3 -m hosted.learning_worker once` to process at most one attempt, or
`python3 -m hosted.learning_worker serve` for the local worker loop, using the same configuration and
state directory as the app. The default analyzer is deterministic and local. It sends no correction
history to an external provider and invokes no taste or styleskill persistence. Attempts have a
60-second lease, at most two automatic attempts and a one-hour queue deadline. Explicit retry or
reanalysis creates a new analysis/proposal review identity; old identities cannot authorize saving.

The evidence snapshot follows successful published ancestors back to the original preview. It binds
each correction to the original completed job request (including legacy NULL revision text), operation,
manifest hash, and baseline/final effective settings. Unsupported or malformed provenance fails safely.
The analyzer proposes concrete caption size/word-count changes, hidden captions, no zooms, and
music/sound on/off rules. It compares each baseline/final setting independently, preserving cumulative
evidence and cancelling interleaved reversals. Explicit English/Indonesian current-video scope,
content-specific replacements, card counts and project instructions are excluded conservatively.
This is bounded supported-operation coverage, not general interpretation of arbitrary preferences.

The panel below the approved preview shows the real owned name, base/current versions, applied
changes, evidence-linked candidates, exclusions, and honest empty/pending/failed/conflict states.
Retry actually queues a fresh generation. Continue without saving dismisses the review in this browser
session without changing the preview or style. Unconfirmed/stale sources hide candidates. A newer
approved style head is a conflict: original pins stay exact and proposals are never silently rebased.

Migration `008_learning_proposals` adds durable named identities/version history/approved heads and
project-cascading learning jobs/proposals; migrations 001–007 are untouched. Hosted composition bridges
the existing `StyleDrafts` approved save/list/select flow through `InMemoryStyleDrafts(catalog=...)`
to `SqliteStyleCatalog`. Source draft processing still needs its explicit reference/analyzer adapters;
saved named styles and selection survive reopening. Development registration remains
`parts.style_catalog.add(account, program, style_id, version, guidance, name="Actual name", approved=True)`.
Content under an existing version is immutable. Unapproved registrations never advance the selectable
head. Old unnamed development fixtures resolve existing pins but learning returns `catalog_unavailable`
until a real name is registered; names are never invented from IDs.

The creator can select verified candidates and save them to their account, a named style, or the
current project. The save validates the current proposal, exact approved edit, and current style
version in the same transaction. Starting a fresh styled preview snapshots the applicable rules.
Project rules win over style rules, and style rules win over account rules. A successful preview
increments the applied count. Revisions keep the parent's snapshot. Forgetting a preference affects
future starts. Deleting a project also deletes that project's preferences.

Run `python3 -m hosted.learning_worker serve` for proposal generation. Set
`KEMBAR_EDIT_INTERPRETER_PROVIDER=local` on the web process to enable the example revision commands
without an external interpreter. Viewed and saved styles, and master usage, keep their original
records.

Verification: `python3 -m unittest -v hosted.test_learning hosted.test_edits hosted.test_persistence
hosted.test_api hosted.test_web hosted.test_named_styles`; the registered Chromium edit smoke also
executes queued/empty/candidate/exclusion/failure/retry/conflict/reload/continue behavior, status-failure
and delayed-reply locks, keyboard use and narrow layout. Browser fixtures use injected ASR/interpreter
decisions and FFmpeg, not production speech recognition or Remotion.

## What is here

`entitlements.py` is story 1.1: project capacity and master-render allowance as effective-dated,
versioned policy records, plus one resolver that returns the decision every caller uses. Policy is
scoped to the early-access program or to one account, and resolved as of a point in time, so a
future-dated version takes effect on its date instead of today. Held projects are counted per account
and program from whatever actually holds them: story 1.1's fixture counter, or story 1.4's project
records. Master consumption is account-wide, append-only history. Policy changes preserve usage, and
deleting a project leaves master history intact.

`Decision` is the single object for enforcement, future worker authorization, and future quota copy.
Callers render it; they never re-derive limits or counters from policy and usage themselves. A `not_gated`
decision exempts only this entitlement quota: callers still perform authentication, ownership, admission,
artifact-availability and any other action-specific checks before granting access.

`access.py` is story 1.2: passwordless access proved by possession of a mailbox. A read-only `Waitlist`
port answers whether an address is on the landing page's waitlist. `Access.request` records one
single-use link for an eligible address and returns the raw token once; `Access.verify` claims the
link, creates the account on the first success, and issues a session. Only verification authenticates
anyone. A link is bound to one normalised address, stored only as a SHA-256 digest, and usable only
before the expiry instant derived from the `ttl` the caller supplied; there is no default duration. A
later request for the same address does not invalidate an earlier unexpired link: links are
independent until each one's own expiry.

`LinkRequest` and `Principal` are the two objects callers see. Eligibility denial is a `LinkRequest`
outcome (`eligibility_denied`), not an exception, because the experience must show the accurate next
step; it records no link, account or session. A bad, expired or already-used link raises `AccessError`
and its message names no address and no account identifier. One account exists per mailbox, its
identifier is opaque and independent of the address, and that identifier is what `Entitlements.decide`
accepts verbatim.

`admission.py` is story 1.3: paid early-access admission. It answers one question for an authenticated
principal: may this account start hosted editing in this environment, and if not, which pending state
applies. Three predicates meet here and none is re-implemented: the `Principal` that `access.py`
authenticated, a read-only re-check of that principal's address against the `Waitlist` port, and one
`Grant` recorded by this module for that account in that environment and program. The grant is checked
last, so a blocked creator is never sent to fix a payment while eligibility is what actually failed.

`Admission.accept` is the only way a grant enters. It refuses an event for another environment, refuses
a test grant in production by name, resolves the account the event names through the account directory
(`Accounts.by_id`, the lookup story 1.2 deferred), requires that account's address to still be on the
waitlist, and only then claims the event id with a single store call. A lost claim is the `duplicate`
outcome and re-applies nothing, including a redelivery that carries a different instant. An event older
than the grant already recorded is `stale` and cannot regress its source or instant; a tie goes to the
later delivery. An event dated after its own delivery instant is refused, because it would pin the grant
into the future. Rejections are outcomes, not exceptions: an account the directory does not hold is
recorded as `unknown_account` and one whose address left the waitlist as `account_not_eligible`. Every
accepted or rejected event is in the `EventLog`, so a redelivery is answered from that record instead of
being applied twice. An address is never identity: a delivery naming a mailbox instead of an account,
and a principal whose account the directory does not hold or whose address is not that account's, are
refused.

`AdmissionDecision` exposes state, environment, account and guidance, plus the grant's source and
instant when active. The states are `active`, `paid_access_pending` and `eligibility_denied` (the same
string `access.py` uses). `paid_access_pending` exists because the commercial terms are undecided: a
grant is a record, not a balance, and no price, plan, trial, concession, renewal, refund, cancellation
or expiry value exists in this module, at the API or in its copy.

`projects.py` is story 1.4. `Projects.claim` takes a trusted `Principal` and command key, verifies the
account and active admission, then returns `created`, `replayed`, `deleted` or `denied`. It uses the admission
program for access, policy, held slots and command replay. The early-access default is one project.
The effective policy sets the capacity, and its guidance covers full, over-limit and zero-capacity
accounts. Each accepted project has an opaque ID, a UTC creation instant, and empty work at `setup`.
An admitted retry with the exact command key, including whitespace, returns the stored project even
after capacity changes. The command key is a short, opaque idempotency value the client generates; it
is not a project id, and it must not carry prompt, transcript or media content.

`Projects` binds its clock at composition, so no caller supplies the instant that selects policy,
stamps `created_at` or bounds the Saved-work allowances. Tests pass a fixed clock. `ClaimResult.reason`
carries either an admission state (`paid_access_pending`, `eligibility_denied`) or an entitlement
reason (`project_capacity_reached`, `no_policy_context`), with `guidance` as the copy to render.

`Projects.saved` returns `empty` or `occupied`, an owner's project collection in creation order, and
separate project and master allowance decisions from one effective policy record. The client owns
loading before the response. `Projects.open` returns the stored stage, instructions, source and
results. Both calls retain owner access when admission lapses. An absent project and a project outside
the owner's account or program return the same `unknown_project` error from `open`. Stage,
instructions, source and results are opaque references that later stories write; this module only
stores and returns them, and `setup` is the only stage it creates.

`projects.py` is also story 1.6. `Projects.delete_confirmation` takes a trusted principal and a
project ID, previews the deletion and returns a `DeleteConfirmation`: it identifies the project,
includes its immutable `project` snapshot, digests the displayed contents into `contents`, and
explains the effects: you lose access to the
project's footage and results through the project, your account render usage is unchanged, and
styles saved separately from the project are unchanged. It changes nothing, and a foreign or missing
project returns the same `unknown_project` error as `open`.
The caller displays `project_id`, the snapshot and `message`, and passes that confirmation to
`Projects.delete_project(principal, confirmation)` only after an explicit owner confirmation.
Dismissing it makes no call and changes no records, capacity or usage. Preview and deletion use
the authenticated owner and composed program, and remain available after editing admission lapses.
The store signs the owner/program/project/content binding with a composition-local secret, so a
caller cannot retarget a preview or substitute newer contents without requesting confirmation again.
The preview keeps no pending approval state; its signed token and snapshot are process-local contracts.

`Projects.delete_project` commits one confirmed deletion under the same store lock that reads claim,
open, attachment and trusted publication: replacing the live record with a `Tombstone` releases
the slot in one write. The tombstone keeps only identity and replay metadata (id, account, program,
command, deletion time and the opaque confirmation token)
and no saved working content, so the dead record cannot revive the footage or results that were
there, and an upload intent or idempotency key that names the retired id cannot bind to a
replacement. `by_id` returns `None` for a deleted project: `open` hides it, a retried `claim` with the
retired command returns the `deleted` outcome and never creates a replacement, and a fresh `claim`
with a new command resolves the effective capacity. If the displayed contents changed after the
preview, the result is `stale_confirmation` with guidance to preview and confirm again; denials leave
the saved record, slot and usage unchanged, and the owner recovers by previewing the current project
again. `saved` no longer counts the deleted project, and master history and the account allowance are
untouched by deletion.
Retired IDs cannot be reused, including an ID-generator collision, and an exact confirmed retry
returns `DeleteResult("deleted")` without affecting a replacement or reading the clock. A different confirmation cannot
replay the committed token. Missing explicit confirmation returns `denied` / `confirmation_required`
with guidance to preview and confirm. Unexpected clock or store errors return `delete_unavailable`
with guidance to check Saved work and retry the same confirmation; a lost reply can follow a commit,
so this outcome does not assert that the slot is still held. All candidate/outcome preparation precedes
the store's single commit. The store evaluates the composition-bound clock only when a live,
confirmed deletion needs a timestamp. A precommit error preserves the original project, capacity and usage.

This is logical removal from this callable, process-local store. Previously attached bytes are retained;
it promises neither physical erasure nor access to a master elsewhere. **DEP-4 remains unresolved:**
production source/master retention, physical erasure and backup handling require an explicit policy.
Trusted HTTP/session boundaries, accessible browser confirmation, pending/retry controls, durable
transactions/tombstones across restarts, and integration with real workers/master publication are
deployment gates, not capabilities implemented by these callable tests.

`uploads.py` is story 1.5's callable raw-video intake. `Uploads.begin` takes a trusted principal,
an existing project ID, and the exact declared byte length. Its sole purpose is `raw_footage`,
with exactly one file. Account and program always come from identity and the composed admission
service. `receive` reads one binary stream in bounded chunks, allowing exactly 2,000,000,000
decimal bytes and rejecting extra bytes, incomplete transfers and read failures. Filenames and
MIME types are not accepted as evidence. Uploading never starts an editing job or changes usage.

Compose the service with the actual project store, an exclusive host-owned private directory,
an explicit upload expiry, and an explicitly configured validator. For example, this is **fixture
configuration only**, not the production media policy:

```python
from datetime import timedelta
from hosted.uploads import FFmpegValidator, MediaConfig, PrivateLocalObjects, Uploads

fixture_media = MediaConfig(
    containers=("mov",), video_codecs=("mpeg4",), audio_codecs=("aac",),
    require_audio=False, probe_timeout=10, decode_timeout=10,
)
uploads = Uploads(
    store, admission, PrivateLocalObjects(private_root), FFmpegValidator(fixture_media),
    ttl=timedelta(minutes=15), clock=host_clock,
)
intent = uploads.begin(principal, project_id, declared_length)
if intent.outcome == "ready":
    outcome = uploads.receive(principal, intent.intent_id, binary_stream)
```

Container entries are FFmpeg demuxer names (`mov` recognizes the MOV/MP4 family); this adapter
supports configuration of `mov`, `matroska`, `avi`, `flv`, `mpeg`, `mpegts` and `ogg` only.
This is an adapter capability boundary, not a selected production format list. Indirect manifests,
playlists and image sequences cannot be configured; external MOV track references remain disabled
by the demuxer's default. Codecs are FFprobe codec names. All video/audio streams must meet the
selected codec policy, at least one real video stream with dimensions is required, and attached
cover art alone is insufficient. Supplemental artwork with a configured codec is allowed.
Audio is required only when configuration says so, and required audio must produce decoded output,
not just track metadata. An empty audio-codec list disallows audio. FFprobe reads actual
metadata, then FFmpeg decodes the entire video and any audio, failing on decode errors and
requiring decoded frames. Both executions have explicit timeouts, no shell, restricted file
protocols and configured demuxers. Missing policy, unavailable tools and validation timeouts
fail closed. No duration limit is applied; validation timeouts bound service execution.

The object adapter creates exclusive opaque staging files under a directory restricted to its
owner, flushes and fsyncs the bytes, and finalizes a read-only immutable object before attachment.
Object references are opaque `raw_...` values, never paths or public URLs. The directory must
not be served by a web server. The host and this adapter own all writes in it; filesystem modes
are not a sandbox against the host itself. A future download adapter must resolve the reference
only after checking project ownership.

`ProjectStore.attach_source_if_empty` checks account/program and atomically publishes an immutable
replacement under the same lock as project reads, preserving every other field. It permits a
replay of the identical source and refuses replacement. A deleted project returns `None` here as
well: the live/tombstone decision is authoritative for attachment. The upload service checks admission and
ownership before reading, and admission again immediately before attachment. Concurrent intents
can finish validation, but only one can attach. An authorized completed retry returns the same
outcome without reading bytes or creating a second object, even after the original intent expiry.
Admission denial exposes no source, including on completed retries. Projects remain the slot
authority; this path never writes master history or creates projects.

`status` returns the typed `ready`, `completed`, `rejected` or `denied` outcome with recovery
guidance. Rejected attempts require a new intent. `cleanup` explicitly cancels an unused intent
or retries partial removal. Every attempted object's cleanup first reads the project record;
an already-attached object is retained, including when attachment committed and then raised.
If deletion wins before conditional attachment, only that losing, unattached candidate is cleaned.
If attachment may have committed and deletion then hides its record before the reply is recovered,
the intent retains its bytes and a retryable `cleanup_pending` state. A tombstone is not evidence
that a source never attached. This unresolved state must not become a request-accessible erasure path;
it remains for trusted reconciliation and the production retention decision. Completed intents also
retain their bytes after deletion, while status/receive/cleanup for the deleted project disclose no source.
If that read or removal fails, the outcome retains `cleanup_pending=True`. Host maintenance
uses `pending_cleanup()` to discover those intents and `reconcile()` to retry them and expire
abandoned intents without requiring the creator to remain admitted. These two methods are
trusted maintenance surfaces, not request endpoints. Reconciliation skips an in-flight receive,
and repeated cleanup is safe. An unreadable attachment outcome retains bytes until a later
lookup can establish whether they are attached. Existing objects encountered on an opaque-key
collision are never overwritten or removed. The object adapter records exclusive allocation before
wrapping a file descriptor, so even a wrapping failure followed by failed removal remains retryable.
Expiry is checked after every stream read, including EOF, and before media validation/finalization.
Clock failures return an unavailable status or isolate the affected maintenance item for later retry.

Object finalization and project attachment are separate stores, not a cross-store transaction.
The guarantee here is immutable-object-first, conditional attachment, and retryable cleanup of
unattached attempts. Intent state and adapter cleanup ownership are in memory. **Production
gates AR-1, AR-9, AR-10, DEP-1 and DEP-2 remain open:** trusted HTTP/session and multipart adapters,
resumable browser transport and production media policy (a local single-request upload with progress
exists), durable intent state and reconciliation across crashes/restarts,
deployed private object storage, and deletion retention generations and physical-erasure policy
(story 1.6 implements logical deletion; retention and physical erasure stay open), and resource
qualification of media validation (CPU, memory, disk, concurrent processes, and isolation).
The eventual transport must count actual file parts and enforce read deadlines; the callable
service receives one binary stream plus its declared count and checks expiry between reads.
Timeout values, container/codec/audio acceptance and upload expiry above demonstrate fixtures
only and require production composition decisions. Local editor auto-start code is not reused.
These tests verify the callable service; deployed end-to-end upload has not been verified.

### Initial cut modules (Story 3.1)

- `cuts.py` is the cut-review domain boundary: owner-scoped requests and approval, revision-bound manifest validation, verified restorations, immutable revisions and short-lived playback grants.
- `cut_worker.py` runs the pinned cooked. engine in an isolated workspace, clips hosted keep padding at removed speech without modifying the local engine, and publishes only verified, provenance-bearing results; it fails closed without an approved provider.
- `persistence/migrations/004_cut_approvals.sql` stores one approval per project and revision; the transactional styling gate lives next to the publication fence in `persistence/sqlite.py`.

- `edits.py` is the styled-preview domain boundary: revision-bound jobs, manifest validation, digest
  and binding helpers, scoped commands and playback grants. `edit_worker.py` reuses the unmodified
  `plan.py`/`check.py`/`edit.py` behind an isolated, stateless adapter. Migration
  `005_styled_previews.sql` adds immutable edit jobs/revisions and `projects.edit_revision`.
- `browser_cut_smoke.py` is an opt-in local replay that drives the real review in headless Chrome: restore, replacement, approval, reload durability, stale-approval recovery and unsent-note preservation.

### Private style drafts

`style_drafts.py` is story 2.1. `StyleDrafts.submit` takes a trusted `Principal`, a nonempty list
of distinct traits (`captions`, `pacing`), a nonblank instructions string, and exactly one source:
`instagram_handle` (a handle, not a URL) or `reference_ids` (3–6 distinct opaque IDs). It rechecks
paid admission and returns `pending` with an opaque draft ID. Submission never lists, opens or
analyzes media. The private fixture route only checks already-validated catalog metadata at intake.
`status(principal, draft_id)` checks identity and owner, environment and program; an authenticated
non-owner sees the same response as for a missing draft. An owner can still read a draft after
paid admission lapses. No project, approved style, render permission or usage is created or changed.

Compose a separate `StyleDraftWorker(store, admission, analyzer, instagram=provider)` with the
same `InMemoryStyleDrafts` instance and admission environment/program. Only a trusted host
dispatcher calls `worker.pending_ids()` and `worker.run(draft_id)`. A store claim atomically
moves pending to running; duplicate deliveries do no work. Completed analyses report `complete`,
`partial` or `failed`, with target, selected and analyzed counts. `analyzed` counts clips that yielded
at least one requested measurement. Per-reference positions show which measurements succeeded or
which media could not be opened or validated, without exposing the source identifiers.
Complete requires a complete listing and all selected traits measured on all target clips. A measured finding that no
captions were detected counts; missing OCR, unreadable media, and absent measurements do not.
The API never publishes source IDs, paths, filenames, bytes, raw OCR/transcripts, the brief, or
provider errors. The public status shows only the measured caption projection (placement, size,
line/word count and case) and cuts per minute; the full measured style stays private to the draft.
These draft suggestions never authorize copying footage, audio,
voice, identity or branding.

- The injected `InstagramProvider` lists normalized records with an opaque string `id`,
  `media_type` of `VIDEO` or `REEL` for eligible media, and a publication `timestamp` in Unix
  seconds. The adapter must list enough candidates to cover the latest dated videos, not already
  choose by engagement. When the provider supplies reach (`view_count`/`like_count`), the worker
  uses cooked's pick (5 most-viewed + 2 closest to the median + 2 spares); otherwise it falls back
  to the newest 9 distinct dated videos, omitting photos, carousels and undated entries. The provider opens media for an ID from that listing
  using the same scope and handle. No live provider is selected; a missing or unavailable provider
  fails with safe coverage and suggests the private-reference route where enabled. A listing
  interrupted after yielding candidates can produce partial coverage, never a complete draft.
- Private references are a **non-production fixture only**. Inject the same `PrivateReferences`
  catalog into the API and worker. The catalog must resolve IDs only under the supplied
  environment/program/account, return validated immutable `style_reference` records with
  non-rebinding IDs, and enforce
  that binding again when it opens their bytes. The worker checks the metadata again before
  requesting each stream. Both API and worker ignore the catalog in production. This is not an
  upload endpoint and cannot use raw footage or its project/size policy.
- Both media ports open private, bounded context-managed binary streams. `TeardownAnalysis`
  requires host configuration for `max_bytes`, a callable `validate_media(path)` that returns
  `None` only for validated, self-contained video (otherwise raises), and optionally a private
  `workspace_root`.
  It stages to a per-job temporary directory, deletes each clip after measurement, and removes
  the directory on exit. Measurement is always the full quick-mode cooked pipeline: transcribe
  (Deepgram by default when the operator key and explicit transcript-egress consent are set
  in the environment or the shared operator key file, otherwise the local pinned Whisper
  model when provisioned, with no download), visual, look,
  format check, graphics
  and sound, plus the Gemini look/kinds passes only when the operator supplied a key, without
  CLI, browser login, editor caches or frame-sheet exports. The selected traits and the free-text
  brief no longer limit or direct measurement, and the brief is never interpreted or sent to a
  tool. Report-page artifacts (`teardown.html`, winners/`ai_tells`, per-video hook rows) are not
  stored in hosted guidance; only the cleaned measured style blocks are.

**Production gates:** approve and integrate a hosted provider with explicit authorization, timeouts
and bounded listing/reads; bind trusted HTTP/session and worker dispatch separately; and use
durable private draft/job state with atomic claims, recovery for interrupted workers and retention
and cleanup policy. Approve byte/media policy (including container, codec, duration, frame rate and
dimensions) and qualify validation and cleanup for each provider. Run analysis in bounded,
isolated workers with no access to editor credentials or unrelated storage, and enforce CPU,
memory, disk, runtime and subprocess limits outside these callable fixtures. In-memory claims do not
recover a process crash, and temporary-directory cleanup alone does not guarantee crash cleanup.
Live hosted provider access and production reference upload are not verified or enabled here.

### Style analysis review

Story 2.2 extends the same callable service. The local web shell now connects it: `/references`
uploads 3-6 private reference videos, starts the local measurement adapter, shows the reviewed
proposal and saves an approved named style. `status` identifies a reviewable result as
`kind="style_proposal"` and returns the typed guidance, coverage, per-reference measurement flags
and an opaque `version`.

- `correct(principal, draft_id, version=version, captions=..., pacing=...)` accepts one or both
  of `CaptionGuidance` and `PacingGuidance` for already measured traits. Omitted values stay
  unchanged. A change publishes a new, unapproved version and lists the modified traits in
  `corrected_traits`. These are creator overrides, not new measurements, and they also sync into
  the stored measured style (the caption six fields, and pacing/motion cuts per minute) so a saved
  style renders the corrected values. Coverage is unchanged
  and the worker does not reopen references or select a new set of videos.
- `approve(principal, draft_id, version=version)` explicitly approves that result against its
  privately recorded reference set. Repeating approval of the current version is idempotent.
  Both commands are owner-scoped and reject a stale version; the client must reload the current
  proposal before trying again.

The proposal's `saved` and `selectable` fields remain false even after approval or saving a separate
catalog entry. Partial results with measured guidance are reviewable in these fixtures; production policy
for incomplete coverage is still open. A production adapter must preserve the atomic version check
and approval binding in durable, account-scoped storage and only expose the public projection.

The local shell runs this analysis in the web process after the draft request. Reference measurement
uses macOS Vision OCR through the teardown scripts; a hung OCR call is not bounded by a timeout yet,
so a stuck draft would stay `running` until the process restarts. Durable worker isolation and a
bounded per-reference timeout remain release gates.

### Named styles and project setup

Story 2.3 adds an in-memory catalog to `InMemoryStyleDrafts`, scoped to the verified account,
program and environment. Compose alongside `Projects` with the **same** `Admission` instance:

```python
projects = Projects(project_store, admission, Entitlements(policies, project_store))
styles = StyleDrafts(draft_store, admission, projects=projects)
saved = styles.save_style(principal, draft_id, version=approved_version, name="Studio captions")
catalog = styles.list_styles(principal)
if saved.outcome == "saved":
    selection = styles.select_style(
        principal, project_id, style_id=saved.style.id, version=saved.style.version,
        instructions="Leave the opening shot uncaptioned.",
    )
```

Built-in styles (`builtin_styles.py`, served by the API layer, not the draft core) are the editor's
shipped sample styles from `plugins/ai-editor/presets/styles/`, translated into hosted guidance.
`GET /api/styles` lists them next to the account's own styles with an `added` flag;
`POST /api/styles/builtins/<handle>` registers one in the caller's catalog through the same
saved-style catalog, so pinning, styling and learning treat it exactly like a style saved from
references. Adding requires current editing admission and is idempotent per handle.

An in-memory project store binds to the first `Projects` environment that uses it and rejects
composition in another environment. Within one environment, live projects remain scoped by
account and program. The style store enforces environment scope even when shared.
`save_style` and `list_styles` do not require a project. Both a creator-entered name and an
accepted suggested name use the same `name` argument; the callable does not generate suggestions.
Saving and selecting require current editing admission; an owner can still list saved styles,
read drafts and reopen projects after admission lapses.
The catalog stores the trimmed NFC-normalized name, exact approved version and guidance, and the
private reference binding. Only ID, display name, version and guidance are returned for a saved style.
Name collisions use Unicode compatibility normalization and case folding. A retry with the same
draft ID, approved version and canonically equivalent display name returns the original entry;
making a new entry requires approval of the current version. Corrections never mutate saved
entries. Save and review use the same lock.

Selection accepts a catalog ID, not a proposal ID, and rejects a mismatched version without
substituting another entry. It acquires the catalog lock before the project publication fence.
The fence checks the live, owned project is still in `setup` and publishes its immutable
`style_pin` (style ID, version and optional per-video instructions of up to 4,000 characters)
in one write. Reopening shows that pin; the identical setup selection is a no-op. Conflicting pins and non-setup selections
instruct the caller to open the project. Missing and foreign resources have identical recovery
within each resource type. A successful pin invalidates a previous deletion preview.
Deleting a project does not delete its catalog entry, and no operation reads reference media, reruns
analysis, or changes render usage. The HTTP connection exists in the local shell (upload, analyse,
review, approve, save and pin); draft state is still process-local, a separate durable worker and
queue are not implemented, Instagram references are not connected, and there is no style-update
workflow or rendering on this surface.

The durable project store carries that pin too: migration `002_style_pin_and_environment` adds the
`style_pin` column, and `SqliteProjects.pin_setup_style` publishes the same immutable record under the
project transaction, so a restart reopens the exact selected version. The same migration records the
one environment the database was first composed in; `ProjectStore.bind_environment` (called by
`Projects`) then refuses a restart under another environment instead of writing one environment's rows
into another's scope. The style catalog itself still has no durable adapter.

## What is deliberately absent

There is no ORM, no queue, no production object store, no mail provider, no waitlist provider client,
no payment provider client, no session policy and no worker host. The local foundation added in
LAUNCH-02 (`api/`, `persistence/`, `web/`) is a single-process SQLite server for development and
staging; it is not a deployed SaaS and refuses to start in production. `access.py` creates the account
entity and issues sessions, but it is not a production sign-in service: the local adapter has no mail
provider, no waitlist provider client and no agreed session policy. Account identifiers are opaque
values this core mints; stories 1.3 to 1.6 resolve every project, media and ownership check from them.

Link expiry is the one access term decided so far, and the caller decides it: `request` takes a `ttl`
and the CLI takes `--ttl-minutes`. Session lifetime and rotation, sign-out, recovery and rate limits
remain gated, with nothing defaulted here.

`admission.py` stores grants and event records; it is not a billing or checkout system. There is no
checkout, no payment-provider client, no webhook endpoint and no invoice, and no amount, currency, plan,
period or expiry field anywhere, because those terms are undecided. A test grant is recordable in
staging and development only, and a production core refuses one by name, so staging state cannot reach
a production decision by construction rather than by a filter applied at read time. Revocation, expiry
and refund transitions are not implemented, and a grant stays monotonic until a policy record and an
event kind for them exist.

## How this is meant to be wired later

`PolicyStore`, `UsageLedger`, `Waitlist`, `Accounts`, `Links`, `Sessions`, `Grants`, `EventLog` and
`ProjectStore` are ports with in-memory adapters. The spike binds durable adapters to the chosen
database and waitlist. The application layer uses entitlement decisions for gated actions.

- Compose `Projects(store, admission, Entitlements(policies, store), clock=host_clock)`. The resolver
  must use that exact store for project holds. A resolver built with `program=` must match admission;
  an unbound resolver is accepted and reads the program each call names, because `Projects` always
  passes its admission program. Admission fixes its program at composition. Project storage uses the
  same trimmed program names while preserving account IDs and command keys exactly. The clock is the
  host's own UTC clock; a request value never reaches it.
  `InMemoryProjects(master_history=history)` delegates master reads and writes to the supplied
  account-wide history. Share that history wherever the same accounts consume master allowance.
  Project capacity is per program, while the master allowance is measured against that account-wide
  history, so one consumption reduces the remaining allowance computed from every program's policy.
- `ProjectStore.create_if_allowed` receives the proposed project's account, program and command with
  the bound resolver and timestamp. It checks for an exact replay, resolves capacity against current
  held records, and publishes one record under the same lock. The record itself holds the slot. Denial
  or failure before publication leaves the records and usage intact. `saved` uses that lock to read the
  project collection and its allowances together. A durable adapter must enforce the same transaction
  contract across workers, including unique project IDs and unique `(account, program, command)` keys.
  The resolver reads held slots back through the same store while the lock is held, so the lock (or
  transaction, or connection) must be re-entrant; a plain non-reentrant mutex deadlocks the first claim.
- Production readiness depends on AR-1, DEP-1, AD-6, AR-10 and NFR-3. Bind trusted HTTP sessions,
  verify durable claim and reopen across service restarts, render Saved work, and define empty-project
  recovery. The project record itself is the slot reservation, so no separate reservation or lease
  expiry exists yet. Story 1.5 owns upload. Story 1.6 owns explicit deletion; creating a replacement
  is a fresh `claim` with a new command.
- Deletion (story 1.6) commits the owner-confirmed tombstone and the slot release together under the
  store's lock and leaves `masters_consumed` untouched. The project store deliberately has no separate
  counter-mutating method; the fence surfaces (`by_id`, `attach_source_if_empty`, the command replay
  in `create_if_allowed`) must keep the live/tombstone decision authoritative, and production
  retention and physical erasure of retained bytes stay unresolved. The fixture ledger's
  `claim_project` and `release_project` stay CLI probe helpers only.
- `ProjectStore.publication_fence(account, program, project_id)` is a trusted context manager for
  later project writers. It holds the deletion/claim/attachment lock through the live-record check,
  project publication and any consumption append. It yields the current immutable project or `None`
  for a missing, foreign or retired identity; writers check this and their expected inputs before
  publishing. A writer that commits first can stale a deletion preview and keeps its recorded usage;
  deletion that commits first prevents a later writer from publishing or consuming. Never split the
  check from the append or append in a later callback. This in-memory fence does not implement a
  render pipeline or make multiple durable stores transactional; real workers and the selected
  database/history adapter must supply that publication transaction before deployment.
- `ProjectStore.bind_environment(environment)` is called once by `Projects` so every service sharing a
  store agrees on one environment. The durable adapter persists that binding; a durable adapter added
  later for another store must do the same rather than keeping the binding in process memory.
- Master publication (Epic 6) appends a consumption only after a successful render, never for a preview,
  revision, download or failure. The append belongs in the authorized publication transaction, not in a
  worker-success callback that can race or be retried independently.
- Workers receive the decision or its outcome, never a policy read, and cannot widen or consume on their
  own.
- Sign-in (story 1.2) binds `Waitlist` to whatever list the landing page settles on, read-only. It never
  imports the landing repository's history and never accepts an address by self-declaration. The mail
  delivery client stays outside this module: it receives the raw token from `request` once.
- `Links.claim` must be atomic in a durable adapter (a unique index on the digest plus a compare-and-set
  on the consumed marker) so one link cannot verify twice under concurrent requests. `Access.verify`
  treats a lost claim as a replayed link.
- Sessions are issued as proof that verification happened. Their lifetime, rotation, sign-out, recovery
  and rate limiting are decided at the pre-production gate, not here; a caller must not read a default
  from this module.
- Admission (story 1.3) is evaluated before hosted editing starts: the application calls
  `Admission.evaluate(principal)` with the principal `Access.verify` returned, and only `active`
  proceeds. It never accepts an address or an account identifier from a request as identity; the
  directory and the waitlist stay read-only here.
- `EventLog.claim` must be unique on the provider's event id in a durable adapter, and `Grants.put` is a
  conditional upsert that keeps the newer grant. Join the pair where the adapter can; where it cannot,
  the repair is documented and safe: if a crash leaves a `granted` event record with no grant, delete
  that stale record and redeliver, because the grant write is idempotent and conditional and the event's
  own instant is what the grant carries.
- A grant is monotonic while no revocation term exists, so an address that leaves the waitlist and later
  rejoins is admitted by the same grant. Provider event ids must be namespaced before they reach the
  core, so two integrations cannot collide on one id.
- Payment integration is still gated: the provider and checkout are unselected. When it lands, a
  verified provider event is translated into `GrantEvent(source=payment, environment=production)` and
  delivered through `Admission.accept`; charge, admission and expiry policy stay outside this module.

The CLI runs against a freshly seeded in-memory store each time. `--projects` and `--masters` preload
usage so a denial can be inspected without a durable store; nothing persists between runs. A fresh
`access.py` CLI run has an empty waitlist, so `request` reports `eligibility_denied` until a caller
composes a core with a seeded waitlist; a link made by one CLI run cannot be verified by the next. A
fresh `admission.py` CLI run has an empty waitlist and account directory, so `accept` records a
`rejected` / `unknown_account` outcome with exit 0, and no flag can preload an account or a waitlist
entry.

## Check

Run this from the repository root:

    python3 hosted/entitlements.py demo
    python3 hosted/access.py demo
    python3 hosted/admission.py demo
    python3 -m unittest -v hosted.test_projects
    python3 -m unittest -v hosted.test_uploads.UploadTests hosted.test_uploads.ValidatorTests
    python3 -m hosted.test_uploads --require-media
    python3 -m unittest -v hosted.test_style_drafts hosted.test_style_review hosted.test_named_styles

The first upload suite uses only the standard library, real admission and project stores, and
private filesystem staging. Its exact-size tests use sparse filesystem writes to avoid allocating
2 GB of disk blocks while still streaming and counting every byte through `receive`. The required
media suite generates MPEG-4/AAC fixtures with FFmpeg and exercises the public service with valid,
invalid, audio-only, corrupted, rejected-container and rejected-codec media, plus missing tools
and probe/decode timeouts. `--require-media` fails if either tool is absent rather than skipping;
CI runs it on every supported media-equipped OS. Ordinary unittest discovery skips only the
real-media class when tools are unavailable. The minimum Python 3.9 CI job runs the stdlib checks.
The style-draft suite exercises the callable API and worker with private fixture providers and
isolates optional OCR and video tools while verifying calls to the existing teardown functions.
