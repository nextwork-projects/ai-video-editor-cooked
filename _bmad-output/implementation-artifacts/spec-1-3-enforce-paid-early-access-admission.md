---
title: 'Epic 1.3: Enforce paid early-access admission'
type: 'feature'
created: '2026-11-20'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['oversized']
deferred: []
baseline_revision: 'ac860b8aaca574803f55c9b96544d7b6d51f98ac'
---

<intent-contract>

## Intent

**Problem:** Story 1.2 proves who a creator is and that their address is on the waitlist, and story 1.1 says what they may spend, but nothing connects a verified payment or a controlled test grant to an authenticated account, and nothing blocks hosted editing when that paid access is missing. Two of the epic's three access predicates exist; the third has no boundary, no record and no state to show, and the payment provider, checkout and every commercial term are undecided.

**Approach:** Add `hosted/admission.py`: an environment-scoped admission core that accepts grant events through one boundary, deduplicates them by the provider's own event id, keeps exactly one grant per account, and answers one question for a verified principal: may this account start hosted editing, and if not, which pending state applies. Commercial terms stay undecided, so no price, plan, trial, renewal, refund or expiry value exists anywhere in the module, and the pending state says so.

## Boundaries & Constraints

**Always:** editing is admitted only when the principal carries an authenticated account and address from story 1.2, that address is still on the read-only waitlist, and that account holds a grant in the same environment. One grant record per account per program: a duplicate event id changes nothing, and an older event arriving late cannot replace a newer grant. A grant reaches the account the event names and no other. Every accepted or rejected event is recorded with its outcome, and a redelivery is answered from that record as a `duplicate` rather than re-applied. A test grant is recordable in staging or development but never in production, and it is invisible to production access, payment state, waitlist records, media and usage. Nothing here consumes project capacity or master allowance.

**Never:** no price, discount, concession, trial, invitation, renewal, refund, cancellation, expiry or billing-period value is defined, defaulted, stored or displayed. No checkout, payment-provider client, webhook endpoint, database, ORM or UI. No event can create an account, add a waitlist address, or mint a session. No caller can grant itself access by presenting an address or an account it does not hold, and no address is accepted as identity. No revocation, expiry or refund transition is implemented, because those terms are undecided.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Eligible, verified, no grant | a `Principal` for a waitlisted address, empty grant store | blocked, state `paid_access_pending`, guidance with no commercial term, no grant record | No error expected |
| Verified payment grant | payment event for that account, production core | outcome `granted`, one grant with source `payment` and the event instant, decision `active` | No error expected |
| Duplicate delivery | the same event id a second time | outcome `duplicate`, one grant, granted instant and decision unchanged | No error expected |
| Out-of-order delivery | a test grant older than the payment already applied, same staging core | outcome `stale`, grant keeps the newer source and instant, no second grant | No error expected |
| Test grant in staging | test-grant event, staging core | outcome `granted`, staging decision `active`, production decision for that account still `paid_access_pending` | No error expected |
| Test grant in development | test-grant event, development core | outcome `granted`, development decision `active`, no production change | No error expected |
| Test grant in production | test-grant event, production core | no grant, event not recorded, no editing | raise `AdmissionError`, `test_grant_refused` |
| Event for another environment | staging event, production core (and the reverse) | nothing recorded, no grant | raise `AdmissionError`, `environment_mismatch` |
| Unknown account | event naming an account the directory does not hold | outcome `rejected`, reason `unknown_account`, recorded, no grant | No error expected |
| Ineligible account | event naming a known account whose address left the waitlist | outcome `rejected`, reason `account_not_eligible`, recorded, no grant | No error expected |
| Another account's grant | grant held by A, evaluate B | B blocked, state `paid_access_pending`, A `active` | No error expected |
| Eligibility lapses after a grant | grant held, address removed from the waitlist | blocked, state `eligibility_denied`, grant untouched | No error expected |
| Malformed event | blank event id or account, unknown source, unknown environment, non-datetime instant | no record, no grant | raise `AdmissionError` with `no_event_context`, `unknown_source` or `unknown_environment` |
| No identity context | `None`, blank or non-`Principal` subject | no decision, no grant change | raise `AdmissionError`, `no_identity_context` |
| Naive instant | `occurred_at` without a timezone | read as UTC, never local time | No error expected |
| CLI delivery probe | `accept` against the fresh core a CLI run composes | outcome `rejected`, reason `unknown_account`, exit 0, and no flag can preload an account or a waitlist entry | No error expected |

</intent-contract>

## Code Map

- `hosted/admission.py` -- new; does not exist yet. All of story 1.3: grant event and grant records, the event log, the environment fence, `Admission`, CLI, demo.
- `hosted/access.py` -- the shape to copy and one line to extend:
  - `_utc` 64-68 and `_iso` 71-72 (naive reads as UTC), `_moment` 75-77, `AccessError` 130-137 (reason code plus message).
  - `Principal` 243-260 -- the identity admission accepts: `.account` and `.address`. `Account` 179-192 -- the record the boundary resolves an event against.
  - `Waitlist` 263-268 (`contains`) and `InMemoryWaitlist` 319-327 -- the eligibility re-check at admission, and the read-only port the epic requires.
  - `Accounts` port 271-281 and `InMemoryAccounts` 330-343 -- **has no lookup by opaque id**, which story 1.2's residual risk named as the gap 1.3 to 1.6 would hit; add `by_id`.
  - `ELIGIBILITY_DENIED` 47 -- reuse the same state string, do not invent a second spelling.
  - `new_access` 440-442 (compose helper), `demo` 525-858 with its `cli()` helper 782-786, `main` 861-877.
  - `hosted/access.py:34` -- `from __future__ import annotations`; the 3.9 CI job runs the hosted demos.
- `hosted/entitlements.py` -- read-only reuse of conventions and the cross-story contract: `PROGRAM` 41, `EntitlementError` 94-100, `seeded()` 356-360 (proves a grant charges no capacity or master), `_flags` 364-381, `_when` 384-395, `_whole` 83-91, demo `cli()` 650-654.
- `hosted/README.md:20-47` -- the story 1.2 section; the sentence at 42-43 ("stories 1.3 to 1.6 resolve every project, media and ownership check from them") stays true and 1.3's boundary belongs under "How this is meant to be wired later" 49-77.
- `tests/demos.sh:24` -- the demo entry list; a demo missing here never runs in CI.
- `.github/workflows/check.yml:20-23` -- the `hosted-python-min` job that runs the hosted demos on 3.9.
- `tests/check_plugins.py:246-251` -- repo-wide gate: no em dash (U+2014) in any `.md` or `.py`. It already fails on pre-existing findings in `_bmad`, `.agents`, `.opencode` and `brand`; do not attempt to fix those. New and edited files add none.
- `tests/check_plugins.py:305-313` -- the Windows text-encoding gate globs `plugins/**` and `tests/*.py` only, so `hosted/` is not covered; still write any file text with `encoding="utf-8"`.
- `_bmad-output/implementation-artifacts/sprint-status.yaml:38-40` -- `epic-1` is `in-progress`; `1-3-enforce-paid-early-access-admission` moves to `review` when the work lands.
- `_bmad-output/implementation-artifacts/epic-1-context.md` -- the three access predicates, the access states, and the staging-isolation rule, distilled.
- `_bmad-output/planning-artifacts/architecture/architecture-ai-video-editor-cooked-2026-11-19/ARCHITECTURE-SPINE.md:83-84` -- AD-5: a login, claimed address or checkout redirect grants nothing on its own; deduplicate external events and validate their transitions; staging uses isolated test grants that never change production.
- `_bmad-output/implementation-artifacts/spec-1-2-verify-waitlist-email-access.md` -- continuity: the access core's boundaries, its reserved risks, and the one gap (`by_id`) this story closes.
- Read-only: `_bmad-output/**` planning docs, `site/**`, `plugins/**`.

## Tasks & Acceptance

**Execution:**
- `hosted/access.py` -- add `by_id` to the `Accounts` port and the in-memory adapter, and assert it in the demo. Rationale: story 1.2 deferred exactly this lookup; the boundary cannot resolve the event's account without it, and inventing a second account notion would break the one-account rule.
- `hosted/admission.py` -- new module. Constants `PRODUCTION`/`STAGING`/`DEVELOPMENT`, sources `payment`/`test_grant`, states `active`/`paid_access_pending`/`eligibility_denied`, `AdmissionError`, `GrantEvent` (event id, source, environment, account, occurred instant), `Grant` (environment, account, program, source, granted instant, event id), `EventRecord` (event, outcome, reason, received instant), `EventResult` (outcome, event id, account, environment, reason), `AdmissionDecision`, ports `Grants` and `EventLog` with in-memory adapters, `Admission.accept(event, at=None)`, `Admission.evaluate(principal)`, `new_admission(environment, waitlist, accounts, grants=None, events=None, program=PROGRAM)`, CLI verbs `accept` and `demo`. Rationale: this is the story, and 1.4 to 1.6 read this one answer instead of re-deriving paid access.
- `hosted/admission.py` -- accept an event only in the core's own environment, refuse a test grant in production, resolve the named account through the account directory, require it to be on the waitlist, then claim the event id with a single store call that reports whether it won. A lost claim is the `duplicate` outcome and re-applies nothing. Rationale: the fences are the story's acceptance criteria, and a read-then-write dedupe would apply one delivery twice under a durable adapter.
- `hosted/admission.py` -- keep one grant per environment, account and program; apply an event only when its instant is not older than the grant already recorded (a tie goes to the later delivery), and otherwise record it as `stale`. Rationale: an older delivery must not regress the recorded source or instant, and the epic forbids duplicate access.
- `hosted/admission.py` -- derive the decision from three predicates in one place: a `Principal` from story 1.2, a waitlist re-check on its address, and a grant in this environment; return state plus one guidance sentence, and define no commercial value anywhere. Rationale: the epic's access states must be accurate and no term may be invented.
- `hosted/admission.py` -- cover every row of the I/O matrix in `demo()`, using an injected core for the granted paths; the CLI composes a fresh core (no accounts, empty grant store) and takes only `--source`, `--environment` and `--at`, so no flag can preload an account or a waitlist entry, and its happy path is the demo's injected core exactly as story 1.2 settled. Rationale: the matrix is the test plan, and a self-declaring shortcut is the finding story 1.2 had to remove.
- `tests/demos.sh:24` -- add `"hosted/admission.py demo"`. Rationale: otherwise CI never runs it.
- `.github/workflows/check.yml` -- add `python hosted/admission.py demo` to the `hosted-python-min` step. Rationale: 3.9 is a stated supported interpreter and this module uses the same annotations.
- `hosted/README.md` -- describe the admission boundary and its states, state what remains gated, and extend the wiring contract with the grants and event-log ports. Rationale: the next reader must not mistake a grant record for a billing system.
- `_bmad-output/implementation-artifacts/sprint-status.yaml` -- move `1-3-enforce-paid-early-access-admission` to `review`. Rationale: the story's tracking line is how the epic is followed.

**Acceptance Criteria:**
- Given a verified eligible creator with no grant, when the application asks whether hosted editing may start, then the answer is blocked with the pending paid state, and the copy names no price, plan, trial, concession, renewal or refund.
- Given a verified payment through the boundary for an eligible account, when the event is accepted, then only that account becomes active, the grant records its source and instant, and a repeated or reordered delivery leaves exactly one grant with the same state.
- Given an isolated staging core, when a test grant is applied and a staging principal evaluates, then staging is active while a production core for the same account stays pending, and no production grant, waitlist record or usage ledger changed.
- Given an event naming an account the directory does not hold, or one whose address has left the waitlist, when the boundary accepts it, then the outcome is a recorded rejection and no grant exists.
- Given any admission answer, when it returns, then the decision exposes state, environment, account and guidance only, with no amount, currency, plan, period or expiry.

## Spec Change Log

## Review Triage Log

### 2026-11-20: Review pass
- verdicts: 42 findings: high 0, medium 11, low 28, false 3, maybe-false 0
- findings (blind hunter, 20):
  - `[medium]` `[patch]` `Admission.accept` is documented as the only way a grant enters, but `Grants.put` is public, so a production core seeded with a `test_grant` grant admits editing and skips every fence: fixed. `Grant.__post_init__` now refuses a test grant in production and the demo asserts the refusal, so composition cannot bypass the fence.
  - `[medium]` `[patch]` The README requires `EventLog.claim` and the grant write to share one transaction, which two ports cannot do, and a crash between them leaves a `granted` record with no grant that a redelivery can never repair: fixed. The README states the achievable contract (unique claim, conditional upsert, adapter-level join) and the documented repair (delete the stale record and redeliver, safe because the grant write is idempotent and conditional).
  - `[low]` `[reject]` The staleness compare is a read-then-write pair, so two interleaved deliveries can let an older grant land last: rejected. The shipped adapters are in-memory and single-threaded, no path in this checkout interleaves them, and the patched `Grants.put` contract now requires the durable adapter's conditional upsert, which keeps the newer grant even if a late write arrives.
  - `[medium]` `[patch]` An event dated after delivery pins the account's grant until that future instant, so every later real payment is `stale`: fixed. `accept` refuses an event dated after its delivery instant with `no_event_context` and records and grants nothing, and the CLI reads its instant once so a delivered event is never dated after its own arrival.
  - `[medium]` `[patch]` A duplicate result was built from the redelivery's own fields, so a redelivery naming another account reported that account though nothing was applied to it: fixed. The result is built from the stored record and the demo asserts the stored account and environment.
  - `[low]` `[reject]` A duplicate does not repeat the original outcome or reason, so a caller cannot tell "already granted" from "already rejected" from the result alone: rejected. The stored record is the single source of truth and `EventLog.for_event` returns it; copying the outcome into the result would duplicate that state and add surface the intent never asked for.
  - `[low]` `[reject]` A rejected delivery consumes its event id, so a payment delivered before the directory knew the account stays rejected forever: rejected. The intent requires a grant only to a matching eligible account, and re-applying a rejection when eligibility later changes would turn an old delivery into access without a fresh authorized one; recovering a stranded payment is a commercial decision this story cannot invent.
  - `[low]` `[patch]` A grant stays monotonic if an address leaves and rejoins the waitlist, so the same grant admits again, and nothing said so: fixed. The README states the monotonic rule.
  - `[low]` `[reject]` `evaluate` accepts any `Principal` whose account and address match the directory and never checks the session: rejected. Session lifetime and lookup are deferred by story 1.2, no session policy exists to check, and the application passes the principal `Access.verify` returned; the directory match already refuses a fabricated account or address.
  - `[false]` `[reject]` `paid access unavailable` is missing as a state distinct from pending: refuted. `epic-1-context.md` lists "paid access pending/unavailable" as one state, and `paid_access_pending` is that state; no source requires two.
  - `[low]` `[reject]` The pending copy names no next action and says the terms are unsettled, and no copy exists for the rejection reasons: rejected. The epic requires showing the pending state rather than inventing terms, so no next action can be named without deciding them; `unknown_account` and `account_not_eligible` are boundary outcomes for operators, not creator states.
  - `[low]` `[reject]` The event log stores a delivery that names a mailbox verbatim: rejected. The log's purpose is to preserve what arrived for reconciliation, it holds no media, prompt or session credential, and such a delivery is rejected as `unknown_account` and admits nothing.
  - `[low]` `[patch]` `GrantEvent`'s docstring says "exactly as it arrived" though the boundary normalises the instant and records a copy: fixed. The docstring says the boundary normalises to UTC and keeps no original offset.
  - `[low]` `[reject]` Spec Code Map line numbers shifted after the `by_id` insertion: rejected. The fix edits this build's spec, which triage does not do; the anchors name symbols as well as lines.
  - `[low]` `[reject]` The decision exposes `allowed`, `source` and `granted_at` beyond the four fields its acceptance criterion names: rejected. The criterion is a spec sentence whose fix is a spec edit; the object's fields are the pinned set the demo asserts.
  - `[low]` `[reject]` The matrix omits behaviours the demo tests (a duplicate rejection, a newer payment replacing the grant, lapse and rejoin): rejected. The fix edits the frozen intent-contract, and the step-03 audit only requires every row to be covered.
  - `[low]` `[patch]` CLI `--help` exits 2 through the docstring path, repeated flags take the last value, and without `--at` the clock is read twice: fixed for the double read (one instant, which the future-date fence needs); help and repeated flags keep the 1.1/1.2 convention, where help is the docstring and the last value wins.
  - `[low]` `[patch]` `EVENT_REQUIRED` is raised for a non-event subject, blank identifiers and a non-datetime instant, so a bad instant is reported as missing identifiers: fixed. One message describes a malformed event.
  - `[low]` `[reject]` `GrantEvent` alone has no `__post_init__` validation, so a bad instant can be stored: rejected. The boundary is `_event` and `accept`; the matrix requires the boundary to raise `AdmissionError` for a non-datetime instant, and constructing-time validation would move that error and break the row.
  - `[low]` `[patch]` Nothing namespaces event ids by provider, so two providers sharing an id collide into `duplicate`: fixed. The README requires the boundary to namespace them; rollout sequencing stays with the deferred stack spike.
- findings (edge case hunter, 7):
  - `[medium]` `[patch]` A production core composed with a stored `test_grant` grant evaluates active: fixed by the `Grant` refusal, same root cause as the blind hunter's first finding.
  - `[low]` `[patch]` `_flags` has no `--` terminator, so an id starting with `--` cannot be delivered: fixed. `--` ends option parsing as it does in `hosted/access.py`, with a demo assertion.
  - `[medium]` `[patch]` A redelivery naming another account attributed the duplicate to that account and lost the recorded reason: fixed for the attribution (the result is built from the stored record); the reason stays in the log, which the README and docstring name.
  - `[medium]` `[patch]` A future-dated event pins the grant: fixed by the delivery-instant fence.
  - `[low]` `[reject]` Interleaved deliveries can let an older grant overwrite a newer one: rejected with the race row above. The shipped store is single-threaded and the patched port contract requires a conditional upsert.
  - `[low]` `[reject]` A `None` or wrong-typed collaborator reaches `AttributeError` instead of `AdmissionError`: rejected. `new_admission` supplies both optional ports, a mis-composed core fails loudly, and story 1.1's resolver likewise validates no ports; guards would add surface for a state only a buggy caller reaches.
  - `[low]` `[reject]` Acceptance says the decision exposes four fields but it exposes seven: rejected with the acceptance-criterion row above.
- findings (verification gap, 3):
  - `[medium]` `[patch]` The program axis is unexercised: mutating any of the six program-keyed sites still prints ok: fixed. The demo composes a `beta` core and a default core on one shared grant store and asserts one grant per program, each core active only in its own, and a blank program refused.
  - `[low]` `[reject]` Two interleaved deliveries can regress the grant: rejected with the race row above.
  - `[medium]` `[patch]` The event record is claimed before its grant is written, so a partial failure denies the account permanently: fixed at the contract level. The README states the repair (delete the stale record and redeliver) and why it is safe; the write order stays, because claiming first is what stops a forged same-id redelivery from advancing the grant.
- findings (intent alignment, 12):
  - `[false]` `[reject]` The epic's surface is an editing attempt refused by a service, while the diff answers a query in a library: refuted. This checkout has no hosted editing entry point (the landing page and the local editor only), and the epic's own technical decisions put enforcement in an application layer whose stack is unselected; the decision object is the gate that layer calls, the same domain-core reading stories 1.1 and 1.2 shipped and reviewed.
  - `[low]` `[reject]` No payment verification exists; the word "verified" is carried by a dataclass: rejected. The provider and checkout are unselected by the epic, so a client or signature check would pre-empt that decision; the boundary verifies everything it can without a provider (account, eligibility, environment, dedupe).
  - `[low]` `[reject]` The guidance string is never rendered: rejected. The UI belongs to the unselected stack; the decision carries the sentence exactly as `Entitlements.Decision.guidance` does.
  - `[medium]` `[patch]` No durable store, and the atomicity the epic cares about is a docstring promise: fixed with the durability-contract entry above.
  - `[low]` `[reject]` Staging isolation is an environment string, not deployment separation: rejected. AC3's testable requirement is that a test grant cannot alter production access, which the composition fence proves; deployment isolation is AR-16 and cannot be asserted in-process.
  - `[low]` `[reject]` "No invented terms" is proven lexically rather than behaviourally: rejected. The intake and records carry no commercial field at all and the decision's key set is pinned, which is the strongest in-process proof available without inventing terms to test against.
  - `[low]` `[reject]` "Usage cannot be altered" is proven structurally rather than observed: rejected. The core holds exactly four ports and no ledger, so there is no path to observe; the structural proof is stronger than watching a ledger it cannot reach.
  - `[low]` `[reject]` The runnable CLI only reaches the rejection path: rejected. Story 1.2's review removed a flag that let a caller declare its own access and accepted "fresh CLI reports the honest denial, happy path through an injected core"; the same shape is deliberate here.
  - `[false]` `[reject]` The diff supplies its own intent text: refuted. The intent-contract was produced in planning from the epic and frozen before implementation, as for stories 1.1 and 1.2, so it is not the diff's own account.
  - `[medium]` `[patch]` `accept`'s docstring says a refused or ineligible delivery is never recorded while the code records it: fixed. The docstring matches the code and the matrix.
  - `[low]` `[reject]` `Accounts.by_id` is a breaking port addition: rejected. No adapter outside this repository exists, story 1.2's residual risks named this exact lookup as the gap 1.3 would hit, and both implementations are in this diff.
  - `[low]` `[reject]` AR-16 says not to activate production payment against undecided terms, and this builds a production payment path: rejected. No provider is bound and nothing is deployed or activated; the boundary is a port, the same reading stories 1.1 and 1.2 took for policy and mail.

## Design Notes

The three predicates stay separate, and admission is where they meet. Story 1.2's `Access` answers "is this really the person who owns this mailbox", story 1.1 answers "what may this account spend", and this module answers "has this account paid for early access in this environment". None of the three is re-implemented: the account is resolved through 1.2's directory, the address is checked against 1.2's waitlist port, and the grant is a record this module owns. Order matters: the grant is the last predicate, so a blocked creator is never told to fix a payment while their eligibility is the thing that failed.

A grant is a record, not a balance. The epic's paid terms are undecided, so there is nothing to compute: the module stores which source produced the grant and at which instant, and one grant per account per program. Every commercial question (how long it lasts, what it costs, what a refund or renewal does) is answered later by adding a policy record and an event kind, not by a hidden constant here. The pending state exists precisely so the experience can say "not yet" without pretending to know the terms.

Grants are monotonic while no revocation term exists. That is why out-of-order delivery is a `stale` outcome rather than an error: a late older event cannot widen or regress the single grant, and recording it keeps the audit trail honest.

Environment scoping is the isolation mechanism, and it is deliberately redundant: a core is composed for one environment, an event for another is refused outright, and a test grant is refused by name in production even when the environment matches. A staging grant therefore cannot leak into a production decision by construction, not by a filter applied at read time.

`Grants` and `EventLog` are ports because the stack is unselected. A durable adapter must make the event claim unique on the event id and write the event record and the grant in one transaction, exactly as `Links.claim` must be atomic for story 1.2.

Golden shape:

```python
admission = new_admission(PRODUCTION, waitlist, accounts)
admission.accept(GrantEvent(event_id="evt_1", source=PAYMENT, environment=PRODUCTION,
                            account=principal.account, occurred_at=now))
# -> EventResult(outcome="granted", ...)
admission.evaluate(principal)
# -> AdmissionDecision(allowed=True, state="active", environment="production", ...,
#                      guidance=None, source="payment", granted_at=now)
admission.evaluate(other_principal)
# -> AdmissionDecision(allowed=False, state="paid_access_pending", guidance="...", ...)
```

## Verification

**Commands:**
- `python3 hosted/admission.py demo` -- expected: prints `admission demo ok`, exit 0.
- `/usr/bin/python3 hosted/admission.py demo` -- expected: the same on the 3.9 system interpreter.
- `python3 hosted/access.py demo` and `python3 hosted/entitlements.py demo` -- expected: still `access demo ok` and `entitlements demo ok` after the `by_id` addition.
- `python3 tests/check_plugins.py` -- expected: no finding mentions `hosted/admission.py`, `hosted/access.py` or `hosted/README.md`; pre-existing em-dash findings elsewhere remain out of scope.

**Manual checks:**
- `hosted/admission.py` imports no HTTP, database, payment, mail or identity module, and defines no price, amount, currency, plan, trial, refund, renewal or expiry constant.
- `python3 -c "import pathlib; t = pathlib.Path('hosted/admission.py').read_text(encoding='utf-8'); print('ascii' if all(ord(c) < 128 for c in t) else 'non-ascii')"` -- expected: `ascii`, like its neighbours.
- `PY=~/.ai-video-editor/venv/bin/python bash tests/demos.sh` needs that venv for the media demos; confirm `hosted/admission.py demo` appears and passes. The suite already exits 1 on pre-existing, unrelated failures including `plugins/ai-editor/lib/ai_editor/home.py demo`.

## Auto Run Result

**Status:** done.

**Summary:** Story 1.3 ships as `hosted/admission.py`, a stack-neutral, environment-scoped admission core beside stories 1.1 and 1.2. A grant arrives through one boundary: `Admission.accept` fences the delivery by environment and source (a test grant is refused in production at the boundary and by the record type itself), resolves the named account through the new `Accounts.by_id`, re-checks that account's address against the read-only waitlist, refuses an event dated after its delivery instant, and deduplicates on the provider's event id with a single store call. One grant exists per environment, account and program, and a late older event is `stale` and cannot regress the recorded source or instant. `Admission.evaluate(principal)` returns the one answer callers use: `active`, `paid_access_pending` or `eligibility_denied`, with one guidance sentence and no amount, currency, plan, period or expiry anywhere in the module.

**Files changed:**
- `hosted/admission.py`: new. `GrantEvent`/`Grant`/`EventRecord`/`EventResult`/`AdmissionDecision`, ports `Grants` and `EventLog` with in-memory adapters, `Admission.accept`/`evaluate`, `new_admission`, CLI `accept`, and a demo covering every matrix row plus the program axis, the future-dated fence, the `--` terminator and the CLI contract.
- `hosted/access.py`: `Accounts.by_id` added to the port and `InMemoryAccounts`, with two demo assertions. Story 1.2's residual risks named this lookup as the gap 1.3 would hit.
- `hosted/README.md`: the story 1.3 section, the "not a billing system" paragraph, the achievable durability contract, the monotonic-grant and provider-namespace notes, the CLI probe note, and the demo command.
- `tests/demos.sh`: the new demo entry, so CI runs it.
- `.github/workflows/check.yml`: the minimum-Python job now runs all three hosted demos.
- `_bmad-output/implementation-artifacts/sprint-status.yaml`: story 1-3 moved to `review`.
- `_bmad-output/implementation-artifacts/spec-1-3-enforce-paid-early-access-admission.md`: this spec.

**Review findings breakdown:** 42 findings across four layers: no high, 11 medium, 28 low, 3 false.
- Patched: 12 entries covering 17 findings, 6 of them medium. Medium entries: a composed grant could put a test grant into a production core (now refused by `Grant`), the documented one-transaction durability contract was unimplementable through two ports (README now states the achievable contract and the repair), an event dated after delivery pinned the grant (now refused), a duplicate result reported the redelivery's account instead of the stored record's (now built from the record), the program axis was unexercised (demo block added), and `accept`'s docstring contradicted its own failure policy (corrected). Low entries: the CLI's missing `--` terminator, the CLI reading its clock twice, the `GrantEvent` "exactly as it arrived" claim, the overloaded `EVENT_REQUIRED` message, the undocumented monotonic re-join, and provider event-id namespacing.
- Deferred: none.
- Rejected: 25. Three were `false`: a missing "paid access unavailable" state (the epic lists "pending/unavailable" as one state), the claim that the epic's editing-attempt surface is unserved (this checkout has no hosted editing entry point, and the epic defers enforcement to an unselected application layer), and the claim that the diff supplies its own intent text (the contract was frozen during planning). The rest were low and rejected with reasons: the interleaved-write race (no threaded path exists; the port now requires a conditional upsert), a duplicate not repeating the original outcome (the event log is the single source of truth), a rejected event id staying consumed (re-applying it would grant access without a fresh authorized delivery), `evaluate` not checking a session (no session policy exists), mailbox text in the event log (it is the reconciliation record), the pending copy and CLI conventions (fixed by the epic and by 1.1/1.2), and the spec-only findings whose fix would edit this build's spec.

**Follow-up review recommendation:** true. Six medium entries were patched on the first pass, well past the threshold. The unverified risk: every guarantee is exercised against in-memory adapters in one process, so the durable atomicity of `EventLog.claim`, the conditional upsert in `Grants.put` and the documented crash repair are contracts rather than evidence; and the new future-dated fence has only been exercised against a fixed clock, so a real provider whose clock runs ahead would have deliveries refused until its clock catches up.

**Verification performed:**
- `python3 hosted/admission.py demo`, `/usr/bin/python3 hosted/admission.py demo` (3.9.6) and the venv interpreter all print `admission demo ok`, exit 0.
- `python3 hosted/access.py demo` and `python3 hosted/entitlements.py demo` still print `access demo ok` and `entitlements demo ok` after the `by_id` addition.
- `python3 tests/check_plugins.py`: 216 findings, identical to the pre-change baseline, none mentioning the hosted files; `hosted/admission.py`, `hosted/access.py` and `hosted/README.md` are ASCII and add no em dash.
- `bash -n tests/demos.sh` is clean and `hosted/admission.py demo` appears in its list; both YAML files parse.
- Mutation checks on throwaway copies, each killed by the demo: the `Grant` production fence, the future-dated fence, the conditional `put`, duplicate-from-stored-record, `--` handling, and reading the stale check's grant by a fixed program instead of `self.program`.
- Matrix audit: all 16 rows are covered by assertions that ran in the passing demo.

**Residual risks:**
- Everything is in memory and single-process: the durable adapter's atomic claim, conditional upsert and crash repair are stated contracts, not tested behaviour.
- A provider whose clock runs ahead of the application's would have its deliveries refused as future-dated; nothing is recorded, so a later retry can succeed.
- A delivery for an unknown account or an address off the waitlist is rejected and its event id consumed; recovering that payment is a commercial action (reissue or refund) outside this story.
- A grant is monotonic: an address that leaves and rejoins the waitlist is admitted by the same grant.
- No provider, checkout, session policy, revocation, expiry or refund transition exists; those remain at the pre-production gate this epic names.
