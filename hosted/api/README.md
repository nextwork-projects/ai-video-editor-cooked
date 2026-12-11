# hosted API and Kembar shell

A local foundation around the existing hosted cores: configuration, a SQLite persistence layer, a
small JSON API and four server-rendered pages. It is a **development/staging foundation**, not
production readiness. Production cannot start: `hosted.config` refuses it until LAUNCH-03 supplies the
real waitlist and mail adapters; production payment, object storage and worker deployment are not implemented.

The stack was chosen for local verification only: Python standard library, SQLite and static
HTML/CSS/JS. No cloud resource, provider, region or spend is implied, and D-02 remains open.

## Run it

```sh
export KEMBAR_ENV=development
export KEMBAR_STATE_DIR=/private/path/kembar-state
export KEMBAR_CONFIRMATION_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export KEMBAR_LINK_TTL_MINUTES=15
export KEMBAR_WAITLIST_FILE=/private/path/waitlist.json   # a 0600 JSON array of addresses

python3 -m hosted.api.http serve --host 127.0.0.1 --port 8787
```

`KEMBAR_STATE_DIR` is created `0700` if missing and must be owned by you. The SQLite file and the
local mailbox outbox live there; both are private runtime files, never repository content.
`KEMBAR_ORIGIN` is optional in development (the bound `http://127.0.0.1:<port>` is used) and required,
with `https`, in staging. `KEMBAR_READINESS_TOKEN` protects `/api/readiness` when set and is required
in production.

## Sign in locally

There is no mail provider, so the sign-in link goes to an owner-only outbox instead:

```sh
python3 -m hosted.mailbox --state-dir "$KEMBAR_STATE_DIR" --latest
```

Open the printed link in the same browser. Then record one controlled test grant for the verified
account, which stands in for LAUNCH-03's real activation:

```sh
python3 -m hosted.admin grant --address creator@example.invalid --event-id local-1
python3 -m hosted.admin status
```

A test grant is refused in production by the core, by name. No price, plan, expiry or payment is
created by this command.

## Routes

Pages (server-rendered, same-origin JavaScript):

| Route | Purpose |
| --- | --- |
| `/access` | Sign-in request and one-time link handling |
| `/work` | Saved work: admission state, allowances, project list, deletion preview/confirm |
| `/work/<id>` | One project record with private initial-cut review |
| `/references` | Reference selection check and actual coverage; analysis is **not connected** |
| `/assets/*`, `/brand/*` | The shared stylesheet/script and the supplied brand SVGs |

API (JSON, `no-store`):

| Method and path | Auth | Result |
| --- | --- | --- |
| `GET /api/health` | none | liveness only |
| `GET /api/readiness` | token if configured | checks, schema versions, blockers; no secrets or paths |
| `POST /api/access/request` | same origin | `link_sent` with expiry, or `eligibility_denied`; never a token |
| `POST /api/access/verify` | same origin | sets the session cookie; one generic failure for bad links |
| `POST /api/access/signout` | optional session | revokes that session row and expires the cookie |
| `GET /api/session` | optional | `authenticated` and the admission decision |
| `GET /api/work` | session | project collection, project allowance, master allowance |
| `POST /api/work` | session | `{command}` idempotency key; `created`, `replayed`, `denied` |
| `GET /api/work/<id>` | session | one owned project, or `404` for missing/foreign/deleted |
| `GET /api/styles` | session | the account's approved, named and current styles: `id`, `name`, `version`; plus `builtin_styles` (the editor's shipped sample styles: `handle`, `name`, `aspect`, `format`, `about`, `about_id`, `style_id`, `version`, `added`) |
| `POST /api/styles/builtins/<handle>` | session, same origin | empty JSON body; adds that built-in style to the caller's catalog (idempotent) and returns `{id, name, version}`; `404 unknown_style` for an unknown handle, `409 duplicate_name` when the account already owns a different style under the built-in's name |
| `POST /api/work/<id>/source` | session, same origin | one raw footage upload as the binary request body, at most 2,000,000,000 bytes; attaches the project's only source |
| `POST /api/work/<id>/style` | session, same origin | `{ "style_id": "...", "version": "...", "instructions": "..." }` (instructions optional); pins an approved named style during setup |
| `POST /api/work/<id>/cut/start` | session, same origin | queue initial intent for a prepared project; JSON `{}` |
| `GET /api/work/<id>/cut` | session | queued/running/failed/completed/no_change status, current draft transcript, and its short-lived `review.playback` grant |
| `GET` or `HEAD /api/work/<id>/cut/<revision>/video?playback=<grant>` | owner session and matching grant | private MP4, supports a single byte range |
| `GET` or `HEAD /api/work/<id>/cut/<revision>/captions?playback=<grant>` | owner session and matching grant | private timed WebVTT in the source language |
| `POST /api/work/<id>/cut/corrections` | session, same origin | queue correction intent for the current draft; JSON `{ "revision": "...", "text": "..." }` |
| `POST /api/work/<id>/cut/approve` | session, same origin | record one approval for the exact reviewed revision; JSON `{ "revision": "..." }`; repeated approval returns the same event |
| `POST /api/work/<id>/cut/styling-eligibility` | session, same origin | confirm the current revision is approved; JSON `{ "revision": "..." }`; starts no styling and reserves no quota |
| `GET /api/work/<id>/edit` | session | styling status, `can_start`, and the current review preview with cut/style identity, provenance and a short-lived `review.playback` grant |
| `POST /api/work/<id>/edit/start` | session, same origin | queue styling for the exact approved cut revision; JSON `{ "revision": "..." }`; repeated identical active requests replay the same job ID |
| `POST /api/work/<id>/edit/revise` | session, same origin | interpret one consented change to the current preview; JSON `{ "revision": "...", "text": "...", "consent": true }`; `202` queued / `200` replayed |
| `POST /api/work/<id>/edit/approve` | session, same origin | approve the exact current published edit and enqueue/replay learning; JSON `{ "revision": "..." }`; returns `approval` and matching durable `learning` state when readable |
| `POST /api/work/<id>/edit/learning-prerequisite` | session, same origin | check the current edit approval; JSON `{ "revision": "..." }`; prerequisite only, no learning dispatched |
| `POST /api/work/<id>/edit/master-prerequisite` | session, same origin | check the current edit approval; JSON `{ "revision": "..." }`; prerequisite only, no render or reservation dispatched |
| `GET` or `HEAD /api/work/<id>/edit/<revision>/video?playback=<grant>` | owner session and matching grant | private 9:16 edit-preview MP4, supports a single byte range |
| `GET /api/work/<id>/learning` | owner session | latest analysis state, full edit/cut/approval identity, actual style name/base/current versions, proposal ID, candidates/exclusions and conflict |
| `POST /api/work/<id>/learning/request` | owner session, same origin | exact `{ "revision": "..." }`; enqueue only with current usable approval; replay existing work |
| `POST /api/work/<id>/learning/retry` | owner session, same origin | exact `{ "revision": "...", "analysis_id": "..." }`; fresh generation/review identity after failure/staleness or explicit reanalysis; queued/running work refuses retry |
| `POST /api/work/<id>/delete-preview` | session | project identity, contents digest, consequence text, signed token |
| `POST /api/work/<id>/delete` | session | `{contents, token}`; `deleted`, `stale_confirmation`, `delete_unavailable` |
| `GET /api/references` | session | reference routes, limits, disclosure; local reference analysis is connected, Instagram is not |
| `POST /api/references` | session, same origin | one reference video as the binary request body, at most 200,000,000 bytes; stores a private validated reference and returns `reference_id` |
| `POST /api/styles/drafts` | session, same origin | `{traits, instructions, reference_ids}`; starts local analysis of 3-6 stored references |
| `GET /api/styles/drafts/<id>` | session | draft or proposal status, coverage, measured guidance, version and approval |
| `POST /api/styles/drafts/<id>/approve` | session, same origin | `{version}`; approves the exact current proposal |
| `POST /api/styles/drafts/<id>/save` | session, same origin | `{version, name}`; saves the approved proposal as a named style |

Cut submissions return `202` with `{ "job_id": "...", "outcome": "queued" }`, or `200` with
`"outcome": "replayed"` and the existing job ID for the same active intent. Neither means a
draft changed. A verified revision changes `review.id`; an unchanged pacing rebuild reports
`state: "no_change"` with the prior review intact. Media requires the owner session and a grant
for exactly that revision; expired grants return `410`. Fetch status to renew the current
revision. Changing the grant does not change the revision.

`GET .../cut` includes `review.approval` (the event for the displayed revision, or `null`).
Approval and eligibility refuse a stale, wrong-stage or pending-job request with `409`, and a
foreign or missing project with `404`;
an unapproved current revision returns `cut_not_approved`. A selective restore that would also keep
an adjacent removal returns `overlapping_removal` with recovery guidance, and a point-length or
punctuation-only span returns `unrestorable_span`; neither queues a job nor changes the current
revision. Approval authorizes styling only: no styling job, master reservation or stage change.

Styling submissions return `202` with `{ "job_id": "...", "outcome": "queued" }`, or `200` with
`"outcome": "replayed"` for an identical active job. `GET .../edit` reports the immutable preview
revision, its cut revision, style id/version and provenance. `review.approval` is the historical
approval for that displayed revision or `null`; publication never implies approval. Starting with an unapproved or superseded cut returns
`cut_not_approved` or `stale_revision`; a missing, unapproved, stale-version or foreign named style
returns `style_not_selected`, `style_not_approved`, `style_stale_version` or `style_foreign`, each with
recovery text that says to reselect or approve that style. No style is substituted and no job is
queued. An expired, foreign, wrong-revision or tampered media grant returns a generic `404` (or `410`
for expiry); no object key or path is disclosed. Styling never consumes the master allowance, writes
a saved style or creates an edit approval, learning action or final render.

Revision takes exactly `{revision, text, consent}` and only the current reviewable preview of an
account-owned project can be revised, rechecked in one transaction. The request text is sent to the
server-side interpreter **only when `consent` is `true`** and an interpreter is configured; without
consent the named `revision_egress_not_consented` (422) is returned and no provider is called, and
without a configured interpreter `interpretation_unavailable` (503) is returned. A fixture provider
is injected in tests; no key or provider is promised in the browser. The model proposes one closed
action or a clarify/decline, which the trusted application validates (`provider_decision_invalid`,
422, for anything else). `needs_clarification` and `unsupported_revision` (422) honor the model's
question or reason, record a turn, and queue nothing; `no_change` (422) does the same for a request
that would not alter the visible preview. A stale or foreign revision returns `stale_revision` (409)
or `404`.

`GET .../edit` includes `can_revise`, `revision_guidance`, an honest `interpreter` disclosure and a
text `conversation` of ordered turns. A queued revision keeps the previous preview visible and
labeled. Each published revision is parent-linked, bound to the same cut revision, style version,
model, prompt hash and decision digest, and carries cumulative operations so earlier changes are not
reset. Only a validated manifest advances the visible result; a failed, stale, tampered or
cross-account result leaves the last confirmed preview playable. Revision never writes a saved style,
consumes the master allowance, creates an approval or learning state, or starts a final render.

Edit approval and both prerequisite routes accept exactly `{revision}`. `can_approve`,
`approval_usable`, `approval_blocker` and `approval_message` describe fresh server eligibility;
historical approval alone never authorizes an action. A pending cut/edit replacement returns
`cut_in_progress` / `edit_in_progress` (409), an unapproved current edit returns `edit_not_approved`
(409), changed inputs or an old revision return `stale_revision` (409), and foreign/deleted projects
return private `404`. Approval is durable and idempotent, changes no stage and consumes no allowance.
The prerequisite responses explicitly include `prerequisite_only: true`, `dispatched: false` and the
exact approved edit/cut/style identity. These responses are informational, never authorization tokens:
future consumers must invoke the shared `require_edit_approval` guard inside their own dispatch write
transaction. Approval now enqueues/replays Story 5.1 learning in that same transaction; it starts no
master work. Prerequisite-only routes do not enqueue anything.

Learning commands return `202` only for newly queued work; replays and durable failures return `200`
with their actual `state` and safe named `error`/recovery `message`. A catalog failure is never reported
as queued. Results remain proposal-only (`saved: false`). Empty proposals cannot authorize a future
preference write; stale sources return no current result or proposal ID. A newer approved style head
sets `conflict: true` with both base/current versions, without rebasing the proposal or editing a style.
Foreign/deleted projects or mismatched analysis identities return private `404`; unusable approvals,
active cut/edit replacements and queued/running retries refuse with `409`. Status survives reload.
The UI's Continue without saving is browser-session dismissal; it makes no preference or master write.

Run `python3 -m hosted.learning_worker once` or `python3 -m hosted.learning_worker serve` with the app's
state directory/configuration. This worker uses only local validated evidence from successful ancestor
operations and original requests, with bounded leases/attempts. It supports concrete caption settings,
no zooms and audio on/off rules; video-only requests, content replacements, card counts and project
instructions are conservatively excluded. No external learning provider, taste-file write, save API,
consent ledger or future preference consumption is implemented. See [Story 5.1](../README.md#reusable-learning-after-approval-story-51).

Cut corrections also accept the current cut during `edit_review`. Cut and edit jobs exclude one another
transactionally. A published correction makes the old edit stale; approve the new cut and regenerate
styling before approving the new edit. Failed/declined edit replacements retain the previous preview
and historical approval; it becomes usable again only when inputs remain current and no job is pending.
The browser disables approval on failed refresh, offers retry and preserves unsent change requests.

Errors are `{"error": "<code>", "message": "...", "guidance": "..."}` with a truthful status. A
request without the exact `Origin`, without `Content-Type: application/json`, or over 16 KiB is
refused before any operation. `POST` is the only mutating method; unknown routes are `404`.

## Persistence

`hosted/persistence/sqlite.py` binds the existing ports to one SQLite database:

| Port | Table |
| --- | --- |
| `PolicyStore` | `policy_records` |
| `UsageLedger` / master history | `projects`, `master_consumptions` |
| `Accounts`, `Links`, `Sessions` | `accounts`, `links`, `sessions` |
| `Grants`, `EventLog` | `grants`, `events` |
| `ProjectStore` | `projects`, `project_tombstones` |
| Cut dispatch and review | `cut_jobs`, `cut_revisions`, project cut pointer |
| Edit dispatch and published previews | `edit_jobs`, `edit_revisions`, `projects.edit_revision` |
| Historical exact edit acceptance | `edit_approvals` (migration 007; existing previews stay unapproved) |
| Owned immutable catalog and approved head | `named_styles`, `named_style_versions` (migration 008) |
| Approval-bound analysis and immutable proposals | `learning_jobs`, `learning_proposals` (migration 008) |

Migrations are files in `hosted/persistence/migrations/`, applied in one transaction and recorded in
`schema_migrations`; `GET /api/readiness` reports the applied set. Project creation, deletion and
attachment run under one re-entrant transaction, because the entitlement resolver reads held slots
back through the same store. A confirmed deletion inserts the tombstone and removes the live row in
the same transaction, so the slot is released while master history is untouched; the deleted command
can never create a replacement.

The deletion confirmation is signed with `KEMBAR_CONFIRMATION_SECRET`, so a preview still validates
after a restart. That key is a runtime secret: keep it stable for a state directory and out of Git.

Single-process SQLite with one connection is deliberate for this package. Multi-process locking and
the production database remain part of D-02. Upload intents are not bound to this database yet:
the browser upload route exists, but the upload service still uses its in-memory intent adapter,
so a restart loses an in-flight upload. Durable intents, object reconciliation, resumable transport
and the production media policy remain LAUNCH-04 gates.

## Readiness

`GET /api/readiness` reports `ready` for this local foundation when the database answers, the schema
is current, a program policy exists, the waitlist is non-empty, the brand assets are present and the
mail outbox directory exists. It always reports `production_ready: false` and names the missing
adapters. Missing critical configuration fails at startup instead: unknown environment, short secret,
absent waitlist, wrong file mode, bad origin or a production request.

## Security boundaries and open gates

* Session cookies are `HttpOnly`, `SameSite=Lax`, and `Secure` on an https origin. Sessions live in
  the database and are revoked on sign-out; lifetime, rotation and rate limits are D-04/LAUNCH-03.
* Every request must carry an allowed `Host`; cross-origin and non-JSON writes are refused.
* The request log records method and path only. No query string, header, body, token or address is
  logged, and the API never returns a sign-in token.
* No creator route exposes installation, update, terminal/agent, provider-key, donation or local
  setup controls, and no endpoint exists for them. `hosted/test_web.py` and `hosted/test_api.py`
  assert both facts.
* Local mail delivery, the landing waitlist, payment, retention/erasure, TLS, the production database
  and the production media intake/worker deployment are not implemented here. See the
  [initial cut worker](../README.md#initial-cut-and-private-review-story-31) for local replay.
* This adapter binds plain HTTP on a loopback address. A staging run needs a TLS terminator in front
  of it; otherwise `Secure` cookies will not be stored and the configured `https` origin will not
  match. Nothing here was run as staging.
* One process, one SQLite connection, a thread per request: correct for local verification, not a
  capacity or availability claim. Session rate limits and request quotas are D-04/LAUNCH-03.

## Checks

```sh
python3 -m unittest -v hosted.test_config hosted.test_persistence hosted.test_api hosted.test_web hosted.test_cuts hosted.test_edits hosted.test_learning
```
