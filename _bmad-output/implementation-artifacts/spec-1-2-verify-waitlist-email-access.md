---
title: 'Epic 1.2: Verify waitlist email access'
type: 'feature'
created: '2026-11-20'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['oversized']
deferred:
  - summary: >-
      Two pre-existing red gates flatten the demo suite's exit signal, so a new hosted demo failure
      would not change the check job's outcome.
    evidence: |-
      python3 tests/check_plugins.py exits 1 on 216 pre-existing em-dash findings, none of them in
      this story's files, and plugins/ai-editor/lib/ai_editor/home.py demo exits 1 on this machine,
      so tests/demos.sh exits 1 regardless of the hosted entries. The hosted-python-min job in
      .github/workflows/check.yml is the only unambiguous signal for hosted/access.py.
    location: >-
      tests/check_plugins.py, tests/demos.sh:24-37, .github/workflows/check.yml
    severity: low
  - summary: >-
      The demo convention is assert-only, so python3 -O strips every access check while it still
      prints ok.
    evidence: |-
      Every demo in tests/demos.sh uses bare asserts and the runner sets no PYTHONOPTIMIZE guard.
      Story 1.1 deferred the same convention; changing it is a repo-wide test-harness decision, not
      a one-story fix.
    location: >-
      hosted/access.py demo(), tests/demos.sh:11-27
    severity: low
baseline_revision: '5db351412d44c36a4386af747e773e2180a17378'
---

<intent-contract>

## Intent

**Problem:** Story 1.2 must admit a creator only when the address they use is on the landing page's waitlist and they can read mail sent to that address, but this checkout has no waitlist integration, no account, no sign-in and no mailbox proof, and the architecture deliberately leaves the mail provider, identity library, database and web framework unselected. Without one shared access core, stories 1.3 to 1.6 would each invent their own notion of an authenticated account.

**Approach:** Add `hosted/access.py` beside story 1.1: a stack-neutral access core with a read-only waitlist port, single-use expiring links bound to one address, an account created on the first successful verification, and an opaque session issued only by a successful verification. Mail delivery, HTTP, the waitlist provider client and every session policy stay behind ports or out of scope, so the deferred stack spike binds them without touching this logic.

## Boundaries & Constraints

**Always:** access is granted only by presenting a link that this module issued to an address that is on the waitlist. A link is single-use, bound to one address, stored only as a digest, and usable only before the expiry instant the caller supplied. Verification is the only thing that creates a session; requesting a link, typing an address, or presenting a bad, expired or already-used link creates no session and authenticates nobody. One account exists per mailbox: a second successful verification returns the same account identifier and issues a new session. The account identifier reported after verification is the opaque identifier the story 1.1 resolver accepts verbatim. Nothing here consumes project capacity or master allowance.

**Never:** no HTTP server, no web framework, no database, no ORM, no mail client, no waitlist provider client and no UI; those belong to the stack spike. No session policy: no lifetime, rotation, sign-out, recovery or rate limit is implemented, decided or defaulted. No expiry duration is invented; the caller supplies it. No address is accepted as membership by self-declaration, and a raw token is never persisted or logged.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Registered address | address on the waitlist, no prior link | one link recorded for that address, one token returned, no account, no session | No error expected |
| Unregistered address | address not on the waitlist | eligibility denied, no link recorded, no account, no session | No error expected |
| Blank or malformed address | `""`, `"   "`, `"nobody"` | no link requested | raise `AccessError`, `no_email_context` |
| Fresh link | issued, before its expiry | account created for that address, session issued, link consumed | No error expected |
| Replayed link | token already consumed | no authentication, no second session | raise `AccessError`, `replayed_link` |
| Expired link | presented at or after its expiry instant | no authentication, no account created | raise `AccessError`, `expired_link` |
| Unknown token | token never issued | no authentication, message names no address | raise `AccessError`, `unknown_link` |
| Blank token | `""`, `"   "` | no authentication | raise `AccessError`, `no_link_context` |
| Second sign-in | an account already exists for that address | same account identifier returned, new session issued | No error expected |
| Fresh request after a dead link | expired or used link, address still on the waitlist | a new link is issued and verifies | No error expected |

</intent-contract>

## Code Map

- `hosted/access.py` -- new; does not exist yet. All of story 1.2: waitlist port, link records, accounts, sessions, `Access`, CLI, demo.
- `hosted/entitlements.py` -- the shape to copy, not to edit: `_utc` 72-77 and `_iso` 79-80 (naive reads as UTC, never local), `EntitlementError` 94-100 (reason code plus message), ports 180-218 and in-memory adapters 220-274, `_account` 277-281 (opaque identifier, whitespace preserved), `_flags` 363-380 (rejects unknown options by name), `_when` 383-394 (ISO 8601, bare date is midnight UTC, `Z` normalised for 3.9), `demo()` 452-697 with its `cli()` helper 649-653, `main` 700-718.
- `hosted/entitlements.py:31` -- `from __future__ import annotations`; the 3.9 CI job runs the hosted demos, and `int | None` in a class body fails to import without it.
- `hosted/entitlements.py:536-542` -- the demo's proof that an account identifier is opaque: surrounding whitespace is preserved, never stripped.
- `hosted/entitlements.py:649-653` -- the `cli()` pattern the demo uses to exercise `main` through redirected streams.
- `hosted/README.md:1-49` -- the package boundary statement. Line 24-25 currently says there is no account entity and that stories 1.2 and 1.3 create it; that sentence is now wrong.
- `tests/demos.sh:24` -- the entry list that already contains `"hosted/entitlements.py demo"`; a demo missing here never runs in CI.
- `.github/workflows/check.yml` -- the `hosted-python-min` job added by the story 1.1 review runs `python hosted/entitlements.py demo` on 3.9 and nothing else, so a second hosted module inherits no minimum-version coverage.
- `tests/check_plugins.py:246-251` -- repo-wide gate over every `.md` and `.py`: no em dash (U+2014). The gate already fails on pre-existing findings in `_bmad`, `.agents`, `.opencode` and `brand`; do not attempt to fix those. New files must add none.
- `tests/check_plugins.py:305-313` -- the Windows text-encoding gate globs `plugins/**` and `tests/*.py` only, so `hosted/` is not covered. Widening it is a deferred finding, not this story.
- `_bmad-output/implementation-artifacts/sprint-status.yaml:38-40` -- `epic-1` is `in-progress` and `1-2-verify-waitlist-email-access` is `backlog`; the story moves to `review` when its work lands.
- `site/index.html:247-260` -- the landing waitlist form posts directly to Buttondown (`buttondown.com/api/emails/embed-subscribe/bryyzxm`). Read-only evidence that membership is held by an external provider and that no provider client exists in this checkout.
- `site/README.md:6` -- the landing contract lives in the `Bryyzxm/kembar-site` repository, not here. `docs/UPSTREAM-SYNC.md:9-14` says the same. Waitlist records are integrated at a boundary; the landing repository's history is never imported.
- `_bmad-output/implementation-artifacts/epic-1-context.md` -- epic 1 requirements, access states and cross-story dependencies, distilled.
- Read-only: `_bmad-output/**` planning docs, `site/**`, `plugins/**`.

## Tasks & Acceptance

**Execution:**
- `hosted/access.py` -- new module. Implement `Waitlist` (read-only membership lookup, `contains`), `LinkRecord` (address, token digest, issued at, expiry instant, consumed marker), `Account` (opaque id, normalised address, verified at), `Session` (opaque id, account, issued at), ports `Waitlist`, `Accounts`, `Links`, `Sessions` with in-memory adapters, `Access.request(address, ttl, at=None)` and `Access.verify(token, at=None)` returning a principal, `AccessError` with the reason codes in the matrix, and CLI verbs `request`, `verify` and `demo`. Rationale: this is the story, and 1.3 to 1.6 need one account notion.
- `hosted/access.py` -- derive expiry from a caller-supplied `ttl` on every request, never from a constant, and require it at both the API and the CLI (`--ttl-minutes`). Rationale: link expiry is a pre-production gate, so inventing a duration would decide it here.
- `hosted/access.py` -- store only `hashlib.sha256` of the raw token and return the raw token once; consume it with a store call that reports whether it won the claim, so a durable adapter can make the claim atomic. Rationale: a persisted token is a credential, and a read-then-write consume would let one link verify twice.
- `hosted/access.py` -- normalise an address once (`strip`, then `casefold`) for membership and account lookup, and keep the account identifier independent of the address. Rationale: mail is not case sensitive in practice, and an identifier containing the address would leak it into logs the epic forbids.
- `hosted/access.py` -- cover every row of the I/O matrix in `demo()`, using its own `cli()` helper through `main` for the CLI contract, and assert there that the identifier returned by `verify` is accepted by `Entitlements.decide` from `hosted/entitlements.py`. Rationale: the matrix is the test plan, and that acceptance is the cross-story contract 1.3 to 1.6 depend on.
- `tests/demos.sh:24` -- add `"hosted/access.py demo"`. Rationale: otherwise CI never runs it.
- `hosted/README.md` -- describe the access core, what remains gated, and correct the sentence that claims no account entity exists. Rationale: the next reader must not mistake the module for a sign-in service.
- `.github/workflows/check.yml` -- add `python hosted/access.py demo` to the `hosted-python-min` step. Rationale: 3.9 is a stated supported interpreter and this module uses the same annotations.

**Acceptance Criteria:**
- Given an address on the waitlist, when a link is requested and then verified, then the creator ends authenticated as exactly one account, the account identifier is accepted verbatim by the story 1.1 resolver, and project capacity and master allowance are both untouched.
- Given the same mailbox signs in twice, when each link is verified, then both verifications report the same account identifier and each issued its own session.
- Given an address that is not on the waitlist, when a link is requested, then the outcome is eligibility denied, and no link, account or session exists afterwards.
- Given a link that has expired, when the same address requests another and verifies it, then the new link authenticates and the dead one still does not.
- Given a request or verification that fails for any matrix reason, when it returns, then no session exists for that address and the message names neither another address nor any account identifier.

## Spec Change Log

## Review Triage Log

### 2026-11-20: Review pass
- verdicts: 35 findings: high 0, medium 8, low 27, false 0, maybe-false 0
- findings (blind hunter, 16):
  - `[low]` `[reject]` `Accounts` and `Sessions` expose no lookup by opaque id, so 1.3 to 1.6 cannot resolve an id back to an account or a session to its owner: rejected. No shipped path re-resolves an id (the account travels in `Principal`), session resolution is part of the gated session policy, and the smallest fix adds public port surface.
  - `[low]` `[reject]` Waitlist membership is not re-checked at verification, so an address removed after issuance keeps its link: rejected. The epic constrains bypassing eligibility, not re-validation timing; exposure is bounded by the caller's TTL, and a revocation path needs a reason code and a matrix row the contract does not have.
  - `[low]` `[reject]` A consumed token past its expiry reports `expired_link` while the replay row reads unconditionally: rejected. The rows overlap, each is satisfied for its own scenario, and the difference is one reason code on a doubly-dead token behind the same generic message; the fix would edit the frozen intent-contract.
  - `[medium]` `[patch]` The lost-claim branch in `verify` could be deleted without any check failing: fixed. The demo composes `LosingClaimLinks` and asserts `replayed_link`, no account, no session, and an unconsumed record.
  - `[low]` `[patch]` Nothing states whether an earlier unexpired link survives a second request for one address: fixed. `Access.request` and the README state that links are independent until each expires, and the demo verifies two live links for one address in reverse order.
  - `[low]` `[patch]` The missing-value error printed `--ttl_minutes` while every other message is hyphenated: fixed. The hyphenated name is printed and asserted.
  - `[low]` `[patch]` `--waitlisted` was ignored whenever a core was injected: fixed with the flag's removal (see the medium row below).
  - `[low]` `[reject]` `to_dict` carries the raw token and the plaintext address: rejected. The token must reach the delivery adapter, `to_dict` is output rather than storage, and a separate payload type adds surface the intent never asked for.
  - `[low]` `[reject]` A `Waitlist` adapter failure escapes as a traceback: rejected. No adapter can fail today, and an availability reason code is new surface; provider failures belong to the spike that binds the adapter.
  - `[low]` `[reject]` No `REASONS` tuple and no reason-code table in the README: rejected. `OUTCOMES` covers the closed outcome set and the failure codes are documented narratively; a parallel constant would have no caller.
  - `[low]` `[reject]` `Account` and digest validation is weaker than `LinkRecord`'s: rejected. No reachable path constructs an `Account` with a raw address (the port requires a normalised one) and the digest is minted by `_digest`; the guards would cover states never reached.
  - `[low]` `[patch]` `except ModuleNotFoundError` masks a real import failure inside `entitlements.py`: fixed. The fallback re-raises unless the missing module is `hosted`.
  - `[low]` `[patch]` `entitlements._account`'s docstring still said stories 1.2 and 1.3 create the account: fixed in `hosted/entitlements.py`.
  - `[low]` `[reject]` `deferred` was empty although the Code Map named a deferred finding, and the spec status disagreed with sprint-status: rejected. The status reads `in-review` on disk, and the Windows-gate deferral is now recorded in `deferred`.
  - `[medium]` `[patch]` `--waitlisted` let an address declare its own waitlist membership and the demo asserted that succeeds: fixed. The flag and every docstring and README reference are gone; a fresh CLI run reports `eligibility_denied` and the happy path runs through the injected core.
  - `[low]` `[reject]` The matrix is called the test plan yet the demo covers behaviours no row describes: rejected. Adding rows edits the intent-contract; the extra assertions tighten the existing rows and contradict none.
- findings (edge case hunter, 6):
  - `[low]` `[patch]` An absurd `--ttl-minutes` escaped as `OverflowError` with exit 1: fixed. `_minutes` and a new `_expiry` turn overflow into a caller error, and the demo asserts exit 2 with a message for both the parse and `at + ttl`.
  - `[medium]` `[patch]` A token starting with `--` was read as an option, so a printed token could not be redeemed: fixed. `--` ends option parsing, the demo redeems a real token after it, and a `--`-prefixed token reports `unknown_link` rather than an unknown option.
  - `[low]` `[reject]` Concurrent verification can mint two accounts for one mailbox: rejected. The in-memory adapter is single-threaded and the README assigns atomicity to the durable adapter; a lock adds surface for a race the shipped adapters cannot produce.
  - `[low]` `[reject]` `verify` accepts an instant earlier than the link's issuance: rejected. Only reachable through a caller-supplied clock earlier than `issued_at`, which no shipped path does, and a guard needs a state the matrix does not define.
  - `[low]` `[patch]` `--waitlisted` was silently ignored when a core was supplied: fixed with the flag's removal.
  - `[low]` `[reject]` Control characters survive address validation: rejected. Addresses are only dictionary keys today, no durable adapter exists, and mailbox syntax belongs to the provider.
- findings (verification gap, 5):
  - `[medium]` `[patch]` The lost-claim guard is never executed, proven by deleting it: fixed with the lost-claim row above.
  - `[medium]` `[patch]` `snapshot()` is only asserted empty and the readers only by length, proven by forcing it empty and reversing the order: fixed. The demo pins the three-session snapshot and the two-element order of `for_account` and `for_address`.
  - `[medium]` `[patch]` The no-capacity proof inspected a ledger created after every verification, proven by charging capacity in `verify`: fixed. The demo asserts the core's collaborators are exactly the four access ports, each an instance of its port, and pins the usage snapshot exactly.
  - `[low]` `[reject]` A consumed token past its expiry reports `expired_link`: rejected with the precedence row above.
  - `[low]` `[defer]` Two pre-existing red gates flatten the suite's exit signal: deferred. `check_plugins.py` exits 1 on 216 pre-existing em-dash findings and `home.py demo` fails on this machine, so `tests/demos.sh` exits 1 either way; the `hosted-python-min` job is the unambiguous signal.
- findings (intent alignment, 8):
  - `[low]` `[reject]` No mail delivery is modelled, not even a double: rejected. The epic defers the mail provider to the stack spike, so delivery is outside this story's intent; the raw token is returned for the adapter that will send it.
  - `[low]` `[reject]` The six named access states are not mapped onto the module's outcomes and reasons: rejected. `checking` and paid-pending are application and 1.3 states, and the core names the three states it owns.
  - `[medium]` `[patch]` The `--waitlisted` shortcut is exercised as supported behaviour: fixed with the waitlist row above.
  - `[low]` `[reject]` Eligibility is decided only at issuance: rejected with the re-check row above.
  - `[low]` `[reject]` The session-isolation criterion has no resource to be exercised against: rejected. This module holds no project, style, media or usage record, so none can leak; isolation is enforced where those records live.
  - `[low]` `[reject]` Entitlement-detail leakage is not asserted: rejected. The module holds no entitlement detail, and message hygiene on the link path is asserted for both address and account identifier.
  - `[medium]` `[patch]` The lost-claim branch is unexercised: fixed with the lost-claim row above.
  - `[low]` `[defer]` The assert-only demo disappears under `python3 -O`: deferred. Every demo in `tests/demos.sh` uses bare asserts, and story 1.1 deferred the same convention.

## Design Notes

A domain core, not a service, for the reason story 1.1 gives: the architecture defers the framework, database, mail and identity choices to a spike, so standing up a sign-in endpoint here would pre-empt them with no evidence. A read-only `Waitlist` port with an in-memory adapter is the only shape that satisfies both "actual landing-page waitlist membership" and "integrate waitlist records without importing the landing repository's history" while the provider stays unselected; the landing page's own form posts to Buttondown, so the spike binds a read-only adapter to whatever list the landing settles on.

Eligibility denial is a visible outcome rather than a uniform "if that address is on the list" reply, because the epic's access states name eligibility denied separately from paid access pending, and the experience must always show the accurate next step. Failure messages stay generic instead: an invalid or expired link says nothing about any address, which is what "leak no private detail" requires of the link path.

Expiry is a parameter, not a constant. The epic names link expiry as a pre-production gate, so the duration is supplied by the caller (the application layer, later) and this module only enforces it. The same applies to every session concern: sessions are issued to prove that verification happened, and lifetime, rotation, sign-out, recovery and rate limiting are all deferred with nothing defaulted.

Link and session shape, so callers do not guess:

```python
request("Creator@Example.com", ttl=timedelta(minutes=15))
# -> LinkRequest(outcome="link_sent", address="creator@example.com",
#                token="<raw, returned once>", expires_at=<utc instant>)
verify(token)  # -> Principal(account="<opaque id>", address="creator@example.com",
               #               session="<opaque id>", verified_at=<utc instant>)
```

## Verification

**Commands:**
- `python3 hosted/access.py demo` -- expected: prints `access demo ok`, exit 0.
- `/usr/bin/python3 hosted/access.py demo` -- expected: the same on the 3.9 system interpreter.
- `python3 tests/check_plugins.py` -- expected: no finding mentions `hosted/access.py` or `hosted/README.md`; pre-existing em-dash findings elsewhere remain out of scope.

**Manual checks:**
- `hosted/access.py` imports no HTTP, database, mail or identity module, and contains no default expiry duration or session lifetime value.
- `PY=~/.ai-video-editor/venv/bin/python bash tests/demos.sh` needs that venv for the media demos; confirm `hosted/access.py demo` appears and passes. The suite already exits 1 on one pre-existing, unrelated failure, `plugins/ai-editor/lib/ai_editor/home.py demo`.

## Auto Run Result

**Status:** done.

**Summary:** Story 1.2 is implemented as a stack-neutral access core in `hosted/access.py`, beside story 1.1. A read-only `Waitlist` port answers eligibility; `Access.request` records one single-use link for an eligible address, storing only the SHA-256 digest of a fresh token and returning the raw token once for the adapter that will deliver it. `Access.verify` is the only thing that authenticates anyone: it claims the link with a single store call that reports whether it won, creates the account on the first success, and issues a session. One account exists per mailbox; the identifier is opaque, carries no part of the address, and is the identifier story 1.1's resolver accepts verbatim. Expiry is always the caller's `ttl`, and no session lifetime, rotation, sign-out, recovery, rate limit, mail client or waitlist provider client exists.

**Files changed:**
- `hosted/access.py`: new. `Waitlist`/`Accounts`/`Links`/`Sessions` ports with in-memory adapters, `LinkRecord`/`Account`/`Session`/`LinkRequest`/`Principal`, `Access`, `AccessError`, CLI verbs `request`/`verify`/`demo`.
- `hosted/README.md`: describes the access core, what remains gated, the wiring contract for the durable adapters, and the corrected account-entity statement.
- `hosted/entitlements.py`: one docstring correction on who creates the account.
- `tests/demos.sh`: the new demo entry, so CI runs it.
- `.github/workflows/check.yml`: the minimum-Python job now runs both hosted demos.
- `_bmad-output/implementation-artifacts/spec-1-2-verify-waitlist-email-access.md`: this spec.
- `_bmad-output/implementation-artifacts/bmad-build-auto-result-1-2-verify-waitlist-email-access.md`: the earlier halt record, now marked resolved.
- `_bmad-output/implementation-artifacts/sprint-status.yaml`: story 1-2 moved to `review`.

**Review findings breakdown:** 35 findings across four layers. 10 patch entries covering 15 rows, 2 deferrals, 23 rejected (0 verdict `false`, 0 `maybe-false`).
- Patched, medium (5 entries): the lost-claim branch is now exercised through a `Links` stand-in that loses the claim; `--waitlisted` is removed so no address can declare its own membership; `--` now ends option parsing so a printed token that starts with hyphens is redeemable; the session snapshot and reader order are pinned rather than asserted empty or by length; the no-capacity proof asserts the core's collaborators are exactly the four access ports instead of inspecting a ledger built after the fact.
- Patched, low (5 entries): the hyphenated `--ttl-minutes` error, overflow becoming a caller error in both the parse and the expiry addition, links documented and tested as independent until each expires, the narrowed `ModuleNotFoundError` fallback, and the stale account docstring in `hosted/entitlements.py`.
- Deferred (2): the two pre-existing red gates that flatten the demo suite's exit signal, and the repo-wide assert-only demo convention.
- Rejected (23): findings whose smallest fix would edit the frozen intent-contract, chiefly the replay-versus-expiry precedence and additional matrix rows; and findings whose fix adds public surface the epic gates, namely account and session lookup for later stories, mail delivery, a revoked-waitlist reason code, a reason-code constant, stronger record validation, provider-failure handling, control-character rejection, the six-state UX mapping, and a separate delivery payload type. The re-check-at-verification and precedence questions were rejected rather than deferred because the contract settles each well enough to implement and the difference is bounded or cosmetic.

**Follow-up review recommendation:** true. Five medium entries were patched on the first pass, well past the threshold. The unverified risk: every guarantee is exercised against in-memory adapters in one process, so the durable atomicity of `Links.claim`, concurrent verification, and actual mail delivery are unproven; and interpreter coverage rests on local 3.9.6 and 3.12 runs plus the 3.9 CI job, with no 3.10 case.

**Verification performed:**
- `python3 hosted/access.py demo`: `access demo ok`, exit 0.
- `/usr/bin/python3 hosted/access.py demo` on 3.9.6: `access demo ok`, exit 0.
- `~/.ai-video-editor/venv/bin/python hosted/access.py demo` on 3.12: `access demo ok`, exit 0.
- `python3 hosted/entitlements.py demo`: `entitlements demo ok`, exit 0.
- `python3 tests/check_plugins.py`: 216 pre-existing findings, none mentioning `hosted/`; the new and edited files contain no em dash and no non-ASCII characters.
- Mutation checks on throwaway copies: deleting the lost-claim branch, dropping `--` handling, forcing `snapshot()` empty, reversing `for_account`, adding a fifth collaborator, and re-raising `OverflowError` each make the demo fail, so the new assertions are not vacuous.
- Matrix audit: all ten rows are covered by assertions that ran in the passing demo, including the expiry boundary at one microsecond either side.

**Residual risks:**
- Everything is in memory and single-process: one CLI invocation cannot verify a link another invocation printed, and the atomic claim is exercised only against a stand-in adapter.
- Eligibility is decided when a link is issued; an address removed from the waitlist afterwards keeps its outstanding link until that link expires.
- A link that is both consumed and past its expiry reports `expired_link`; the contract's rows overlap on that state.
- No account or session lookup by opaque id exists yet, so stories 1.3 to 1.6 will need one before they can resolve a session back to an account.
