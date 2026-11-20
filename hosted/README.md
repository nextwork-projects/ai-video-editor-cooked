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

## What is deliberately absent

No HTTP server, no database, no ORM, no auth, no queue, and no UI. The architecture defers the web
framework, database, queue, storage, identity and worker host to an end-to-end spike, so choosing any of
them here would pre-empt that decision with no evidence. There is also no account entity: an account is
an opaque identifier supplied by the caller, and stories 1.2 and 1.3 create and prove it.

## How this is meant to be wired later

`PolicyStore` and `UsageLedger` are ports with in-memory adapters. The spike binds durable adapters to
the chosen database, and the application layer calls `Entitlements.decide` on every gated action:

- Project creation (story 1.4) claims a slot only after a `project.create` decision is allowed. The decision
  is not a reservation; the decision and slot claim must share an atomic transaction or equivalent compare-
  and-set boundary so concurrent creates cannot both consume the same capacity.
- Deletion (story 1.6) releases a slot and leaves `masters_consumed` untouched.
- Master publication (Epic 6) appends a consumption only after a successful render, never for a preview,
  revision, download or failure. The append belongs in the authorized publication transaction, not in a
  worker-success callback that can race or be retried independently.
- Workers receive the decision or its outcome, never a policy read, and cannot widen or consume on their
  own.

The CLI runs against a freshly seeded in-memory store each time. `--projects` and `--masters` preload
usage so a denial can be inspected without a durable store; nothing persists between runs.

## Check

Run this from the repository root:

    python3 hosted/entitlements.py demo
