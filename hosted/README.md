# hosted

The hosted application's domain core. This folder is not a service.

## What is here

`entitlements.py` is story 1.1: project capacity and master-render allowance as effective-dated,
versioned policy records, usage in a separate ledger, and one resolver that returns the decision every
caller uses. Policy is scoped to the early-access program or to one account, and resolved as of a point
in time, so a future-dated version takes effect on its date instead of today. Usage is what an account
has actually done: a count of project slots held plus append-only master consumptions. A policy change
never rewrites usage, and releasing a project slot never touches master history, which is what stops
deletion from resetting the allowance.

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

## How this is meant to be wired later

`PolicyStore`, `UsageLedger`, `Waitlist`, `Accounts`, `Links` and `Sessions` are ports with in-memory
adapters. The spike binds durable adapters to the chosen database and waitlist, and the application
layer calls `Entitlements.decide` on every gated action:

- Project creation (story 1.4) claims a slot only after a `project.create` decision is allowed. The decision
  is not a reservation; the decision and slot claim must share an atomic transaction or equivalent compare-
  and-set boundary so concurrent creates cannot both consume the same capacity.
- Deletion (story 1.6) releases a slot and leaves `masters_consumed` untouched.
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

The CLI runs against a freshly seeded in-memory store each time. `--projects` and `--masters` preload
usage so a denial can be inspected without a durable store; nothing persists between runs. A fresh
`access.py` CLI run has an empty waitlist, so `request` reports `eligibility_denied` until a caller
composes a core with a seeded waitlist; a link made by one CLI run cannot be verified by the next.

## Check

Run this from the repository root:

    python3 hosted/entitlements.py demo
    python3 hosted/access.py demo
