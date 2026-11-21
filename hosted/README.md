# hosted

The hosted application's domain core and callable services.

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
account and active admission, then returns `created`, `replayed` or `denied`. It uses the admission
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

## What is deliberately absent

No HTTP server, no database, no ORM, no queue, and no UI. The architecture defers the web framework,
database, queue, storage, identity, mail provider and worker host to an end-to-end spike, so choosing
any of them here would pre-empt that decision with no evidence. `access.py` creates the account entity
and issues sessions, but it is not a sign-in service: there is no HTTP endpoint, no mail client, no
waitlist provider client and no session policy. Account identifiers are opaque values this core mints;
stories 1.3 to 1.6 resolve every project, media and ownership check from them.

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
  expiry exists yet. Story 1.5 owns upload. Story 1.6 owns explicit deletion or replacement.
- Deletion (story 1.6) releases a slot and leaves `masters_consumed` untouched. It also adds the
  release surface a durable adapter needs: the project store deliberately has no counter-mutating
  method, and the fixture ledger's `claim_project` and `release_project` stay CLI probe helpers only.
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
