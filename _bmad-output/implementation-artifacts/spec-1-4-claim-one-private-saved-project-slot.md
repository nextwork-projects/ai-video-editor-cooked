---
title: 'Epic 1.4: Claim one private saved project slot'
type: 'feature'
created: '2026-11-21'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'e3a39d0cd716ab313f2a32c005c1e56515b7c4a6'
context: []
---

<frozen-after-approval>
<intent-contract>

## Intent

Give an eligible, authenticated creator with active admission a private place to save and reopen work. FR-18 and FR-23 make effective policy the sole project-capacity limit. Early access defaults to one project. Higher-capacity test fixtures verify configurability without approving a policy change.

## Boundaries & Constraints

**Always.** Verify trusted identity and active admission before handling create. Use the admission program for project policy, idempotency, ownership and held slots. After those access checks, a retry of the exact `(account, program, command)` returns its existing project even if capacity changed. Serialize replay lookup, effective-capacity decision and record creation. The project record itself holds one slot. A denied or failed create publishes neither project nor usage. Policy changes preserve projects and account-level master history. Owner reads require identity and ownership independently of admission.

**Completion surface.** Deliver the callable application service `Projects.claim`, `Projects.saved` and `Projects.open` and verify them with the real in-memory adapters. `saved` provides empty or occupied state, a collection of reopenable projects, and separate project and master allowance decisions from the same effective policy. The future client owns loading before the response. AR-1, DEP-1 and AD-6 gate HTTP/session binding, durable transactions and restart verification, rendered Saved work, and empty-project recovery before production. Upload and explicit deletion/replacement belong to stories 1.5 and 1.6.

**Never.** A capacity denial cannot overwrite, evict or disclose a project. No upload, media mutation, stage transition, deletion, expiry, or master usage change is part of a claim.

## I/O & Edge-Case Matrix

| Scenario | Expected behavior |
|---|---|
| First create / exact retry | Stable opaque project ID, UTC instant, setup stage, empty work, one held slot. Retry uses the exact command, including whitespace. |
| Default full / higher fixture | Default rejects a second key with the entitlement's guidance. Capacity three allows three distinct projects, then denies. |
| Downgrade / zero | Preserve work and history. Replays remain stable while admitted. Zero uses no-project guidance. Over-limit denial explains how many held projects must be deleted. |
| Admission pending / eligibility lost | Deny with admission's exact reason and guidance, including replays. Saved/open still work for the authenticated owner. |
| Competing or failed creates | Same key yields one creation and replays. Distinct keys cannot exceed effective capacity. Fault before publication leaves neither record nor held usage. |
| Ownership / scoping | Two accounts and two programs can reuse command IDs independently. Foreign project IDs get the same result as absent ones. A grant from another program never authorizes creation. |
| Invalid input / missing policy | Reject invalid identity or blank command. Missing policy is an entitlement configuration error. |

</intent-contract>
</frozen-after-approval>

## Code Map

- `hosted/access.py` supplies `Principal` and the account directory. `hosted/admission.py` supplies program-scoped `Admission.evaluate` and admission guidance.
- `hosted/entitlements.py` supplies effective policy, entitlement decisions and master history. Keep default fixtures and existing account override precedence.
- The [blocked review](story-1-4-blocked-review-20261121.md) and [saved patch](story-1-4-attempt-20261121.patch) preserve the old attempt. Reuse its project shape and ownership semantics. Replace its singleton and split writes.

## Tasks & Acceptance

- [x] `hosted/entitlements.py` scopes project usage by account/program, separates master history from fixture project counters, and builds both Saved-work decisions from one policy record.
- [x] `hosted/projects.py` implements the scoped project records, accepting store boundary and application service. Bind the resolver to that store to prevent mismatched usage. Keep one synchronized publication and derive held slots from published records.
- [x] `hosted/test_projects.py`, `.github/workflows/check.yml`, and `tests/demos.sh` exercise the matrix, including real threads, failure injection, isolation, visible allowances and restored work on Python 3.9.
- [x] `hosted/README.md` documents composition, the transaction contract and hosted readiness gates. Record the review and update sprint tracking.

**Acceptance Criteria**

- Given authenticated calls in one program, when create and Saved work resolve capacity, then both use the same effective policy and the store's actual held slots.
- Given an owner with saved work, when they list and open it, then they recover the stored stage, instructions, source and results. Another scope cannot discover that work.
- Given competing creates or a pre-publication failure, when the calls finish, then every reported creation has exactly one openable record and one held slot, with no partial state.

## Implementation Notes

- Existing account overrides by design apply across programs, and master usage stays account-wide. Project holds are program-scoped. Compose `Projects` from the store, admission, and a resolver whose `usage` is that same store. Derive project scope from admission so a caller cannot choose a different authorization program.
- The fixture ledger keeps its existing `claim_project` and `release_project` probe helpers. The project adapter derives usage from stored projects and offers no standalone project count mutation. Use a lock around capacity, replay and publication, and use the same lock for a coherent Saved-work view. Keep the in-memory model simple enough to verify the single publication. Use `unittest` against the callable service, without an unauthenticated create CLI.
- All seven matrix rows were verified against the running service tests on Python 3.9, 3.12 and 3.15. An independent Python 3.9 stress test repeated 48 competing claims across two accounts and two programs 20 times, checking limits, exact replay and recovery after an injected policy failure.

## Spec Change Log

- Replaced the generated contract under the rebuild request. Addressed I01/I07 with the completion surface, I04 with the effective-policy invariant, I02/B04/B05/E04/E05 with one publication, and B01/B02/E02/E03 with shared scope. The blocked review and original patch remain available for traceability.

## Review Triage Log

- Implementation review verified that a locked `create_if_allowed` uses the same project records for replay, capacity and publication. The contention tests exercised a second claim and a Saved read while a first claim held the lock. A failure after building the candidate left its ID unopenable and its slot free for a retry.
- The service derives its program and account directory from admission. Tests verify denied replays, owner reads after admission lapses, and rejection when the resolver uses a different store or a different bound program. Host integration and restart verification remain production gates.
- The independent review sessions reached their request limit before returning findings. A direct diff review and regression probes covered policy, authorization, record publication and the Saved-work response.
- `[medium]` `[patch]` A padded program at the store boundary was normalized for entitlement lookup but stored under the padded key. This allowed extra records outside the canonical capacity count. Normalize program names consistently for candidates, persisted records and scoped reads. Regression tests check cap enforcement, replay and seeded record reopening.
- `[medium]` `[patch]` Changing the admission program after a successful evaluation redirected a claim into a program whose grant had never been checked. Make the configured admission program read-only and verify that reassignment fails.
- `[low]` `[patch]` Naive timestamp normalization and the ID collision guard could be removed without failing verification. Cover both paths and verify that an ID collision preserves the existing project and available slot.
- `[low]` `[patch]` Loading CLI fixture counts into an invalid scope could fail an ungated preview before entitlement resolution. Keep an ungated probe independent of project policy scope and verify its original response in the entitlement demo.
- `[low]` `[defer]` The plugin checker still reports the same 216 existing findings. The full demo run reports the pre-existing `home.py` assertion at line 4125 as its only failing entry. The hosted checks all pass.

## Verification

- All 11 project tests pass on Python 3.9, 3.12 and 3.15. The separate concurrency probe passed 960 competing calls.
- Mutation checks confirmed the tests catch the former singleton gate, publication before result preparation, wrong-scope usage, a second policy read for Saved work, non-exact replay, relaxed access checks, missing ID collision handling, incorrect naive time handling, inconsistent program normalization and mutable admission scope.
- The three earlier hosted demos pass. `bash -n tests/demos.sh` and `git diff --check` pass.
- `python3 tests/check_plugins.py` reports the same 216 findings as the recorded baseline, with none in the changed files.

### Review Findings

Code review of baseline `e3a39d0` to `6ae56a2` (commit range, branch `feat/1-4-claim-one-private-saved-project-slot`). Four layers ran: blind hunter, edge-case hunter, verification-gap and acceptance auditor. 40 findings: 1 decision-needed (resolved as a patch below), 7 patch, 0 defer, 18 rejected below.

- [x] [Review][Patch] Bind one clock at composition and remove the per-call instant - the decision resolved in favour of option 1. `Projects` takes a clock at composition (default UTC now), `claim` stops exposing `at`, and authorization, the recorded `created_at` and the tests all use that one instant. `Admission.evaluate` keeps reporting current state by design. Rationale: `Projects.claim(..., at=...)` passed a caller-supplied instant into policy resolution, capacity and `created_at`, so a backdated call was authorized by an earlier, looser policy (verified: a zero-capacity policy effective tomorrow still allowed a claim dated 2026-11-01). [hosted/projects.py:203-211]
- [x] [Review][Patch] Usage ledger port no longer matches its consumers - `UsageLedger` declares only `projects_held`, `masters_consumed` and `append_master_consumption`, yet `_preload`, the `usage` verb and the demos still call `snapshot`, `claim_project` and `release_project`. Composing as `hosted/README.md` instructs (`Entitlements(policies, InMemoryProjects())`) makes `ent.usage.snapshot(...)` and `_preload(...)` raise `AttributeError` (verified), and story 1.6 is handed no declared release surface. [hosted/entitlements.py:192-207]
- [x] [Review][Patch] Store lock must be re-entrant but the contract never says so - `create_if_allowed` and `saved` hold `self._lock` while calling `resolver.decide`/`saved_allowances`, which re-enter the store through `projects_held`. `InMemoryProjects` survives only because it uses `RLock`; substituting `threading.Lock` makes `claim` hang (verified). State the re-entrancy requirement in the port docstrings and the README transaction contract, or remove the nested acquisition. [hosted/projects.py:157-180]
- [x] [Review][Patch] Blank command outranks the admission denial - `claim` validates the command before `admission.evaluate`, so a creator with a pending grant and command `"   "` receives `no_command_context` while admission reports `paid_access_pending` (verified). The matrix row that promises admission's exact reason is not pinned for this combination. [hosted/projects.py:203-206]
- [x] [Review][Patch] Dead capacity copy - `GUIDANCE[PROJECT_CAPACITY_REACHED]` is unreachable for `project.create` because the count-aware sentence is always built, leaving two sentences for one reason code. [hosted/entitlements.py:60,378-384]
- [x] [Review][Patch] Documentation lags the store-derived model - README still says usage lives "in its own ledger" while `ProjectStore` is the ledger; the `entitlements.py` module docstring ignores `program=`, `saved_allowances` and the second `no_policy_context` cause; readiness cites AR-1/DEP-1/AD-6 but not AR-10 or NFR-3; README prescribes a bound resolver while `require_resolver` accepts unbound; master allowance is per-program against account-wide usage, undocumented; `SavedWork.projects` order is undefined though tests assert exact tuples; command-key bounds and project field semantics are unspecified; `ClaimResult.reason` mixes admission states with entitlement reasons. [hosted/README.md:7-12,96-126]
- [x] [Review][Patch] Admission demo asserts a private attribute - the composed-core check now pins `"_program"` in `set(vars(composed))` instead of asserting `composed.program == PRODUCTION` and that reassignment fails. [hosted/admission.py:971]
- [x] [Review][Patch] Unreachable `__main__` block in the new test module - relative imports make `python3 hosted/test_projects.py` fail with `ImportError`, unlike the sibling hosted modules, so the block is dead. [hosted/test_projects.py:392-393]

#### Rejected

- `false` Blind hunter: usage snapshot (BH1), claim/release port (BH2) and acceptance AA2 are duplicates of the port patch above, not separate defects.
- `false` Acceptance AA4: A replay bypassing the missing-policy error is the specified order ("a retry ... returns its existing project even if capacity changed"); the missing-policy row governs new creates, and a replay makes no capacity decision.
- `low` Edge case EH2: no environment field. No runtime composes two environments onto one store; adding one is a design change, not a correction.
- `low` Edge case EH3/EH4: `NewProject` and `projects_held` trust their inputs. Only direct store callers can reach it, and the fix is additional guards.
- `low` Edge case EH5 and blind hunter BH9: duplicated identity check can surface `AdmissionError` in an account-removal race. The service catches the ordinary path; the fix adds branching for a race.
- `low` Blind hunter BH3: delete-first guidance with deletion still in story 1.6. The spec's matrix requires that copy, so the fix edits this spec.
- `low` Blind hunter BH10: `at="2026-11-21"` raises `ValueError`. Adjacent hosted modules use `ValueError` for malformed datetimes (prior review B12); adding validation adds a guard.
- `low` Blind hunter BH11: `ClaimResult.reason` mixes vocabularies. Folded into the documentation patch above.
- `low` Blind hunter BH12: `no_policy_context` covers a wrong-program resolver and a missing policy. The messages differ and the fix adds a new public reason code.
- `low` Blind hunter BH14: `projects_held` defaults to the early-access program. The resolver always passes a program; removing the default churns every signature.
- `low` Blind hunter BH15: `SavedWork.state` uses string literals while outcomes use constants. Cosmetic; the fix adds public constants.
- `low` Blind hunter BH19: `_preload` records fixture usage for ungated actions. No decision reads it, and the new demo line pins a fixed blank-program regression.
- `low` Blind hunter BH20: hosted tests are named in two CI files. That is the repository's explicit demo-list convention.
- `low` Blind hunter BH21: concurrency tests use timeouts and swap in a delegating lock. The wrapper forwards to the same `RLock`, and the budgets are generous.
- `low` Blind hunter BH22: `deferred-work.md` wording. Both source findings stay named in its evidence; the template's backticks are presentational.
- `low` Blind hunter BH23 and acceptance AA8: spec says `done` while sprint tracking says `review`, and the diff omits its own artifacts. The fix edits this spec or process artifacts.
- `low` Blind hunter BH24: stale "separate ledger" sentence. Folded into the documentation patch above.
- `low` Acceptance AA7: `git diff --check` does not pass repository-wide because the saved patch artifact has trailing whitespace; the reviewed code paths are clean. The fix edits this spec's Verification line or the artifact.
