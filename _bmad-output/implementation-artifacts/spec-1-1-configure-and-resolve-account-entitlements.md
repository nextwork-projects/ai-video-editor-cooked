---
title: 'Epic 1.1: Configure and resolve account entitlements'
type: 'feature'
created: '2026-11-20'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['oversized']
deferred:
  - summary: >-
      Rejection precedence between a blank account and an unknown action is unspecified and untested.
    evidence: |-
      decide raises unknown_action before validating the account, so a blank account plus an
      unknown action reports unknown_action. The contract does not settle the order and no
      caller depends on it yet.
    location: >-
      hosted/entitlements.py:312-316
    severity: low
  - summary: >-
      "One resolution entry point" is enforced by convention rather than by API shape.
    evidence: |-
      Entitlements.policy() and every UsageLedger reader stay public, and claim_project and
      append_master_consumption are callable without a Decision, so nothing stops a caller
      recomputing limits. Hiding the readers would also hamper durable adapters.
    location: >-
      hosted/entitlements.py:290-329
    severity: low
  - summary: >-
      epics.md already lists story 1.1 under completedStories before the story was built.
    evidence: |-
      Pre-existing planning metadata committed in the baseline, not caused by this change. All
      eighteen stories are listed as completed while sprint-status.yaml records them as backlog.
    location: >-
      _bmad-output/planning-artifacts/epics.md:10-28
    severity: low
  - summary: >-
      Project slot claim is not atomic or idempotent, so concurrent or retried creates can both pass the decision.
    evidence: |-
      decide reads projects_held and claim_project increments in a separate call, with no
      compare-and-set and no project identity to recognise a retry. Atomic claim and idempotent
      retry are story 1.4's acceptance criteria, and a durable adapter must supply locking.
    location: >-
      hosted/entitlements.py:244-255
    severity: medium
  - summary: >-
      demo() is assert-only, so running under python3 -O strips every check while it still prints ok.
    evidence: |-
      Every demo in tests/demos.sh uses bare asserts, and the runner sets no PYTHONOPTIMIZE
      guard, so an optimised interpreter silently passes the whole suite. Pre-existing pattern.
    location: >-
      tests/demos.sh:11-27
    severity: low
  - summary: >-
      seed_early_access_defaults hard-wires the program name, so a staging program needs the numbers repeated.
    evidence: |-
      The seeder writes PROGRAM with capacity 1 and allowance 1 only. A second program is seeded
      by constructing PolicyRecord directly, repeating the defaults in caller code.
    location: >-
      hosted/entitlements.py:286-289
    severity: low
  - summary: >-
      Root README.md and AGENTS.md never mention the new hosted/ package, and nothing automated blocks a framework import there.
    evidence: |-
      The package boundary is stated only in hosted/README.md and as a manual check in the spec.
      Documenting it in the agent-context files is a separate change.
    location: >-
      README.md, AGENTS.md
    severity: low
  - summary: >-
      Decision carries no program, scope or subject, so it cannot be bound to what it was resolved for.
    evidence: |-
      A worker handoff needs those fields. The versioned request/result contract that defines
      them is already deferred under AD-3.
    location: >-
      hosted/entitlements.py:148-175
    severity: low
  - summary: >-
      append_master_consumption accepts a repeated reference, so a retried publication consumes twice.
    evidence: |-
      The ledger appends whatever it is told. Duplicate suppression belongs to the AD-4
      reservation contract and Epic 6 master publication, not to this usage ledger.
    location: >-
      hosted/entitlements.py:260-264
    severity: medium
  - summary: >-
      claim_project takes no lock, so concurrent calls can lose an increment.
    evidence: |-
      Only the in-memory adapter ships in this story. A durable adapter must supply row-level
      locking to make the read-then-write safe.
    location: >-
      hosted/entitlements.py:244-247
    severity: low
  - summary: >-
      check_plugins.py's Windows text-encoding gate does not cover the new hosted/ tree.
    evidence: |-
      The gate globs plugins/**/*.py and tests/*.py only. hosted/entitlements.py does no text
      file I/O today, so nothing fails, but a later hosted module reading text without encoding
      would go unreported.
    location: >-
      tests/check_plugins.py:309
    severity: low
baseline_revision: '282ada57a4e695d258a856ec5d70988d7c8697c4'
---

<intent-contract>

## Intent

**Problem:** Story 1.1 needs project capacity and master-render allowance to be one enforceable policy held separately from usage, but this checkout has no hosted service, no database and no account entity, and the architecture deliberately leaves that stack unselected. Without a shared domain core, stories 1.4, 1.6 and Epic 6 will each re-derive limits and drift apart.

**Approach:** Add a new top-level `hosted/` package holding a stack-neutral entitlement domain: versioned policy records, a separate usage ledger, and one resolver that every future caller uses to obtain a decision. Persistence and transport stay behind ports with in-memory adapters, so the same resolver can be bound to whichever stack the deferred spike selects.

## Boundaries & Constraints

**Always:** one resolution entry point returns the decision, and enforcement, future worker authorization and future quota copy all consume that same object rather than recomputing. Policy records and usage records are separate stores, and a policy change never mutates usage. Only a successful master consumption reduces availability, and deletion, preview, revision, download, month change and failed render never reset usage. Policy is versioned, account-or-program scoped, and resolved as of a point in time. Resolution without account or effective-policy context is rejected with its own reason code.

**Never:** no HTTP server, no database, no ORM, no auth, no queue and no UI; those belong to the stack spike. No hard-coded limits in module logic, other than the early-access defaults that explicitly seed a policy record. Never delete or rewrite a usage record to enforce a limit. Never evict, auto-delete or overwrite a project as a consequence of policy. Do not place hosted code in `site/` (the landing is owned by `Bryyzxm/kembar-site`) or in `plugins/ai-editor/lib/ai_editor/` (that is the local editor tool).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Under capacity | project usage 0, capacity 1 | allowed, remaining 1, policy version echoed | No error expected |
| At capacity | project usage 1, capacity 1 | denied, `project_capacity_reached`, remaining 0 | No error expected |
| Master unused | master usage 0, allowance 1 | allowed, `ok` | No error expected |
| Master consumed | master usage 1, allowance 1 | denied, `master_allowance_exhausted`; preview and download remain ungated | No error expected |
| Policy raised | capacity 1 to 2, usage 1 | allowed, remaining 1, usage unchanged | No error expected |
| Policy cut below usage | capacity 1, usage 2 | denied, remaining 0, usage NOT rewritten, no auto-delete | No error expected |
| Future-dated policy | effective from tomorrow | today resolves against the previous version | No error expected |
| Account override | account record plus program default | override wins for that account only | No error expected |
| No account | account id missing or blank | no decision returned | raise `EntitlementError`, `no_account_context` |
| No policy | account and program given, no record | no decision returned | raise `EntitlementError`, `no_policy_context` |
| Unknown action | action outside the known set | no decision returned | raise `EntitlementError`, `unknown_action` |

</intent-contract>

## Code Map

- `hosted/` -- new top-level package for the hosted application. The architecture's Structural Seed names "access grants and master entitlement" as an application module, and `docs/UPSTREAM-SYNC.md:3` states this checkout develops the hosted application.
- `hosted/entitlements.py` -- all of story 1.1: policy records, usage ledger, resolver, ports, in-memory adapters, CLI, demo.
- `plugins/ai-editor/lib/ai_editor/library.py` -- shape exemplar: docstring as CLI manual, `sys.path.insert` before local imports, atomic write via temp file plus `os.replace`, `main()` verb dispatch, `demo()` building throwaway state and printing `library demo ok`.
- `plugins/ai-editor/lib/ai_editor/presets.py` -- precedent for a built-in default overridden by a scoped record, keyed by name.
- `tests/demos.sh:11-24` -- the `for s in ...` list; a demo not added here never runs in CI.
- `tests/check_plugins.py:246-256` -- repo-wide gate over every `.md`, `.json`, `.py`, `.yml`: no em dash (U+2014). New files must contain none. The check already exits 1 on pre-existing findings in `.agents`, `_bmad`, `.opencode` and `brand`; do not attempt to fix those.
- `_bmad-output/implementation-artifacts/epic-1-context.md` -- epic 1 requirements and cross-story dependencies, distilled.
- Read-only: `_bmad-output/**` planning docs, `site/**`, `plugins/**`.

## Tasks & Acceptance

**Execution:**
- `hosted/README.md` -- state the boundary: what the package is, what is deliberately absent (no HTTP, no DB, no auth, no queue), how the resolver is meant to be wired later, and the single command that checks it. Rationale: stop the next reader mistaking this for a service.
- `hosted/entitlements.py` -- implement effective-dated versioned policy records (program default plus account override), a separate usage ledger (projects held, masters consumed, append-only consumption), the resolver returning one decision object, `PolicyStore` and `UsageLedger` ports with in-memory adapters, and CLI verbs `decide`, `usage`, `policy set`, `demo`. This is the story.
- `hosted/entitlements.py` -- cover every row of the I/O matrix in `demo()`, including the policy-raised and policy-cut-below-usage fixtures and the three rejection reasons. Rationale: the matrix is the test plan.
- `tests/demos.sh` -- add `"hosted/entitlements.py demo"` to the list. Rationale: otherwise CI never runs it.

**Acceptance Criteria:**
- Given the seeded early-access defaults and an account with no usage, when a project-create decision is requested, then it is allowed, reports the policy version that produced it, and reports remaining capacity as policy minus usage.
- Given the same account after one project is recorded, when a project-create decision is requested, then it is denied with `project_capacity_reached` and the decision names deleting the existing project as the way forward, while the module deletes nothing.
- Given one successful master is recorded, when a master decision is requested, then it is denied with `master_allowance_exhausted`, and preview and download decisions are still allowed.
- Given recorded usage and a policy change applied to a selected account or program with an effective date, when decisions run before and after that date, then the earlier uses the previous version, the later uses the new one, and usage totals are identical either side.
- Given a request with no account context, or an account with no effective policy, when it is resolved, then it is rejected with the matching reason code and no decision object is returned.
- Given a stored usage record exists, when a policy version is added, changed, or made effective, then the stored usage record is byte-identical afterwards.

## Spec Change Log

## Review Triage Log

### 2026-11-20: Review pass
- verdicts: 41 findings: high 0, medium 20, low 18, false 3, maybe-false 0
- findings:
  - `[false]` `[reject]` Surface mismatch: the intent's expectations live at the service, worker and quota surfaces while the diff's tests live at one module: Refuted. The intent-contract's Approach explicitly adopts a stack-neutral package whose resolver is the decision surface, so this is the chosen reading, not a divergence from it.
  - `[medium]` `[patch]` Configure-then-resolve is unobservable because each CLI verb builds a throwaway store, so `policy set` is followed by a `decide` that still uses the seed: Fixed. `policy set` now warns on stderr that the record is in-memory only and does not persist.
  - `[medium]` `[patch]` No check calls `main` or the verb functions, so the CLI contract, exit codes and the naive-datetime rule are untested and mutating `_utc` to local time stays green: Fixed. A `cli()` helper in `demo()` calls `main([...])` per verb and asserts status, reason, policy version and bare-date UTC midnight.
  - `[low]` `[reject]` The spec's acceptance criteria add requirements the contract lacks (deletion copy, resolvable ungated actions, zero-capacity copy): The fix would edit this build's spec, which review rejects. The added copy is asserted by the demo.
  - `[medium]` `[patch]` An ungated decision reported `used: 0` even when the account had a master consumed, so quota copy would under-report real usage: Fixed. An ungated decision now carries no quota figures at all, with limit, used, remaining and policy_version all None.
  - `[low]` `[defer]` Rejection precedence between a blank account and an unknown action is unspecified and untested, and `unknown_action` wins: The contract does not settle the order, the code is deterministic, and the harm is low. Defer until a caller depends on the order.
  - `[low]` `[defer]` "One resolution entry point" is convention, not API shape: `policy()` and every ledger reader stay public and consumption is callable without a decision: Deferred. Durable adapters need readable ports; tightening visibility is a later design pass.
  - `[medium]` `[patch]` The halt record still claimed "No product code was changed" while the same changeset adds 645 lines of product code: Fixed. The record is marked superseded and kept as the decision record.
  - `[medium]` `[patch]` Nothing recorded which of readings A, B or C was chosen after the halt, though the code implements B: Fixed. The superseded banner names reading B and points at the live spec.
  - `[low]` `[defer]` `epics.md` already lists 1.1 under `completedStories` before the story was built: Pre-existing planning metadata committed in the baseline, so not caused by this change.
  - `[low]` `[reject]` The eight halted questions have no question-by-question close-out table: The answers are in Design Notes and now in the superseded banner. Adding a table is more than a direct correction.
  - `[medium]` `[patch]` `sprint-status.yaml` still read `backlog` for 1-1 while the spec was in review: Fixed. Set to `review`.
  - `[low]` `[patch]` The halt record's evidence miscounted (217 findings, `_bmad-output` 17) and claimed every finding predated the baseline commit: Fixed. Corrected to 216 total with `_bmad-output` at 16, credited to `282ada5` rather than `ffca7c7`.
  - `[false]` `[reject]` Usage is keyed by account rather than account plus program, so a second program would share one allowance: Refuted. FR-22 defines one successful master per account across all projects, so program-keying would grant a second allowance; the epic's account-and-program keying governs policy records, which are keyed by scope and subject.
  - `[medium]` `[patch]` Ungated actions resolved policy before the gating branch, so `preview.render` raised `no_policy_context` against an empty store, contradicting the documented "always allowed": Fixed. The UNGATED branch now runs before the policy read.
  - `[low]` `[defer]` Slot claim is not atomic or idempotent: `decide` reads the count and `claim_project` increments in a separate call: Deferred. Atomic claim and retry identity are story 1.4's acceptance criteria, and a durable adapter supplies locking.
  - `[medium]` `[patch]` `release_project` floored at zero, so a second release reported success and inflated free capacity: Fixed. It raises when the account holds no project, and the demo performs a second release.
  - `[low]` `[reject]` No `policy show` or `policy list` verb: The absence is real but no caller needs it yet, and adding verbs is new surface beyond a direct correction.
  - `[low]` `[reject]` No matrix row covers the zero-capacity copy and no acceptance criterion covers `unknown_action`: The matrix does cover `unknown_action`, and the rest would need a spec edit, which review rejects.
  - `[low]` `[defer]` `demo()` is assert-only, so `python3 -O` strips every check and it still prints ok: Pre-existing pattern shared by every demo in `tests/demos.sh`, not introduced by this change.
  - `[false]` `[reject]` `hosted/` ships without `__init__.py` and therefore cannot be imported: Refuted. Python 3 namespace packages make `import hosted.entitlements` work, and a fresh-interpreter import was verified.
  - `[low]` `[defer]` `seed_early_access_defaults` hard-wires the program name, so a staging program cannot be seeded without repeating the numbers: Deferred. No second program exists yet; parameterising it is future work.
  - `[low]` `[defer]` Root `README.md` and `AGENTS.md` never mention `hosted/`, and nothing automated blocks a framework import: Deferred. The fix edits agent-context files, which review defers.
  - `[medium]` `[patch]` Duplicate policy versions were accepted and `_newest_effective` silently preferred the one added last, so `policy_version` could not identify its record: Fixed. `add` rejects a duplicate scope, subject and version, and the demo attempts one.
  - `[low]` `[defer]` `Decision` carries no program, scope or subject, so it cannot be bound to what it was resolved for: Deferred to the versioned worker contract, which AD-3 already defers.
  - `[low]` `[patch]` The Code Map omits `hosted/README.md` and the README check command never said it runs from the repo root: Fixed the README note; the Code Map omission is a spec edit and rejected.
  - `[medium]` `[patch]` A zero-capacity policy with a project already held still got the "delete the existing project" guidance, though deleting cannot restore capacity: Fixed. The copy is chosen by `limit == 0`, and the demo covers both shapes.
  - `[low]` `[reject]` A new action added to `GATED` would fall through to the master allowance branch: Unreachable with the closed action set, and the action is rejected by the membership check above the branch.
  - `[low]` `[defer]` `append_master_consumption` accepts a repeated reference, so a retried publication consumes twice: Deferred. Deduplication belongs to the AD-4 reservation contract and Epic 6, not to this ledger.
  - `[medium]` `[patch]` The same silent double release as the `release_project` finding, reached directly against the port: Fixed with it.
  - `[low]` `[defer]` `claim_project` takes no lock, so concurrent calls can lose an increment: Deferred. Only the in-memory adapter ships; a durable adapter must supply row locking.
  - `[medium]` `[patch]` The same duplicate-version defect as the store finding, reached through `add` directly: Fixed with it.
  - `[medium]` `[patch]` `policy set` printed a record and exited 0 although the store was discarded: Fixed. A stderr note states the record does not persist, and the demo asserts both phrases.
  - `[medium]` `[patch]` `_flags` accepted any `--key`, so a mistyped `--project` was silently ignored and the decision reported allowed: Fixed. Per-verb allowed sets reject unknown options and name the offender; the demo asserts exit 2.
  - `[medium]` `[patch]` The same ungated-requires-policy defect, confirmed by a direct call against an empty store: Fixed with the branch reorder.
  - `[medium]` `[patch]` The `program` argument was never exercised, so replacing it with the constant still passed and another program silently received early-access limits: Fixed. The demo seeds `beta:v1`, asserts its own limit and version, and asserts `no_policy_context` across programs.
  - `[medium]` `[patch]` The same missing CLI coverage, demonstrated by mutating the naive-datetime rule: Fixed with the `cli()` coverage.
  - `[medium]` `[patch]` `Decision`'s `int | None` annotations are evaluated at class-body time, so the module failed to import on Python 3.9 and broke the documented command on macOS's system python: Fixed with `from __future__ import annotations`; the demo now passes under 3.9.6.
  - `[medium]` `[patch]` `_when` used `fromisoformat`, which rejects the trailing `Z` that `_iso` emits before 3.11, so printed timestamps could not be fed back: Fixed by normalising `Z` to `+00:00` before parsing.
  - `[medium]` `[patch]` The same ungated-requires-policy defect, verified against an empty store and against the epic's requirement that downloads never be blocked: Fixed with the branch reorder.
  - `[low]` `[defer]` `check_plugins.py`'s Windows text-encoding gate covers `plugins/**` and `tests/*.py` but not the new `hosted/` tree: Deferred. There is no text I/O today, and widening a repo-wide gate is separate work.

## Design Notes

A domain core rather than a service: the architecture defers framework, database, queue, storage, identity and worker host to a spike, so standing up a server here would pre-empt an evidence-based decision. Policy and usage separation is stack-independent, survives any of those choices, and is exactly what 1.4, 1.6 and Epic 6 need to stop re-deriving.

Decision shape, so callers render copy instead of recomputing:

```python
Decision(allowed=False, action="master.render", reason="master_allowance_exhausted",
         limit=1, used=1, remaining=0, policy_version="early-access:v1")
```

An account here is an opaque identifier string. Creating the account, proving mailbox control and granting paid access are stories 1.2 and 1.3; this module only requires that a caller supply the identifier and refuses to guess when it does not.

The action vocabulary is closed. `project.create` and `master.render` are gated. `preview.render` and `master.download` are explicitly ungated and always resolve allowed with reason `not_gated`, because the requirement is that previews, revisions and repeat downloads never consume the allowance, so they must be representable rather than merely absent. Any other action raises `unknown_action`.

Effective-policy order: the most specific already-effective account override wins, else the newest already-effective program record, else `no_policy_context`. Nothing auto-creates a record. Seeding the early-access defaults explicitly is what makes them policy rather than a constant.

Usage is append-only consumption plus a current-projects count. Releasing a project slot decrements projects held and never touches master consumption, which is the mechanism that stops deletion from resetting render history.

## Verification

**Commands:**
- `python3 hosted/entitlements.py demo` -- expected: prints `entitlements demo ok`
- `python3 tests/check_plugins.py` -- expected: no finding mentions `hosted/`; pre-existing em-dash findings elsewhere remain and are out of scope

**Manual checks:**
- `hosted/entitlements.py` contains no HTTP, database or auth import, and no numeric limit outside the seeding function.
- `bash tests/demos.sh` needs `PY` pointing at a venv holding `requirements.lock`, since the media demos fail without it. Confirm the new entry appears and passes when that venv exists.

## Auto Run Result

**Status:** done.

**Summary:** Story 1.1 is implemented as a stack-neutral entitlement domain in a new top-level `hosted/` package. Policy versions are immutable, effective-dated, and scoped to the program or a single account; usage is a separate ledger with a project counter and append-only master consumption; one resolver returns the single `Decision` object that enforcement, future worker authorization and future quota copy are meant to render. Policy and usage are stored through ports with in-memory adapters only, so the deferred stack spike can bind durable adapters without touching the logic. No HTTP, database, ORM, auth, queue or UI was added.

**Files changed:**
- `hosted/entitlements.py`: new. Policy records, usage ledger, `Entitlements.decide`, `PolicyStore`/`UsageLedger` ports with in-memory adapters, CLI verbs `decide`/`usage`/`policy set`/`demo`.
- `hosted/README.md`: new. States the package boundary, what is deliberately absent, and how stories 1.4, 1.6 and Epic 6 are meant to wire it in.
- `tests/demos.sh`: one added entry, so the new demo runs in CI.
- `_bmad-output/implementation-artifacts/spec-1-1-configure-and-resolve-account-entitlements.md`: this spec.
- `_bmad-output/implementation-artifacts/epic-1-context.md`: compiled epic 1 context.
- `_bmad-output/implementation-artifacts/bmad-build-auto-result-1-1-configure-and-resolve-account-entitlements.md`: the halt record, now marked superseded.
- `_bmad-output/implementation-artifacts/sprint-status.yaml`: story 1-1 moved to `review`.

**Review findings breakdown:** 41 findings. 22 patched, 11 deferred, 8 rejected (3 of them verdict `false`).
- Patched: ungated decisions no longer need policy context and no longer report a fabricated `used: 0`; `release_project` raises instead of flooring at zero; duplicate policy versions rejected; zero-capacity denial copy no longer promises a delete will help; unknown CLI options rejected; Python 3.9 import fixed with `from __future__ import annotations`; `Z`-suffixed timestamps parse; `program` scoping and the CLI verbs now covered by the demo; `policy set` warns that it does not persist; README says the check runs from the repo root; the halt record and `sprint-status.yaml` corrected.
- Deferred (11): non-atomic slot claim (story 1.4 owns it), duplicate master reference (AD-4 and Epic 6 own it), unlocked `claim_project` (durable adapter's job), public policy and ledger readers, `Decision` lacking program/scope/subject, rejection precedence, assert-only demo under `-O`, hard-wired seeder program, root docs not mentioning `hosted/`, `check_plugins.py` gate not covering `hosted/`, and `epics.md` listing the story complete.
- Rejected: surface mismatch between the intent's system surfaces and the module (the intent-contract's Approach adopts the module as the surface); usage keyed by account rather than account plus program (FR-22 defines the allowance per account, so program-keying would grant a second one); `hosted/` needing `__init__.py` (namespace packages import fine); no `policy show`/`list` verb; matrix and AC gaps (would require editing this spec); a future `GATED` action falling through (unreachable with the closed action set); no question-by-question close-out table; halt-record Code Map omission.

**Follow-up review recommendation:** true. Twenty of the patched findings were `medium`, well past the two-or-more threshold. The unverified risk: Python 3.9 and 3.10 compatibility and the new CLI contract are exercised only on this machine, while CI runs Python 3.12 alone, so a regression on the minimum supported interpreter or in the verb contract would pass CI.

**Verification performed:**
- `python3 hosted/entitlements.py demo`: `entitlements demo ok`, exit 0.
- `/usr/bin/python3 hosted/entitlements.py demo` on 3.9.6: `entitlements demo ok`, exit 0.
- `python3 tests/check_plugins.py`: no finding mentions `hosted/`; 216 pre-existing em-dash findings elsewhere unchanged. Every file this run added or edited is em-dash free.
- `PY=~/.ai-video-editor/venv/bin/python bash tests/demos.sh`: the new entry runs at log line 389 and passes. The suite exits 1 on one pre-existing, unrelated failure, `plugins/ai-editor/lib/ai_editor/home.py demo`, which asserts on this machine's local skill list and is untouched here.
- Manual: no HTTP, database or auth import (stdlib plus `contextlib` and `io` only); the early-access numbers appear only in `seed_early_access_defaults`.

**Residual risks:**
- Everything is in-memory; nothing survives a process, so the CLI cannot configure a policy that a later command observes. The README and the `policy set` warning both say so.
- The module is a domain core with no caller. The evidence that the invariants hold is its own demo, run against objects it constructs.
- Slot claim atomicity, master-publication idempotency and thread safety are deliberately left to stories 1.4, 1.6 and the durable adapter.

### Review Findings

- [x] [Review][Decision] Account overrides are global: resolved by the user. One account-level policy applies across programs and takes precedence over a program default. The model and resolver already implement this choice. [hosted/entitlements.py:103-129]
- [x] [Review][Patch] Validate constructor-supplied policy records through `add()` [hosted/entitlements.py:219-221]
- [x] [Review][Patch] Preserve opaque account identifiers instead of stripping their identity [hosted/entitlements.py:274-278]
- [x] [Review][Patch] Make over-capacity guidance state how many projects must be released [hosted/entitlements.py:325-328]
- [x] [Review][Patch] Reject another option token when a separated CLI flag value is missing [hosted/entitlements.py:346-363]
- [x] [Review][Patch] Reject an explicitly blank `--program` instead of falling back to early access [hosted/entitlements.py:397-398]
- [x] [Review][Patch] Require the `demo` CLI verb to receive no trailing arguments [hosted/entitlements.py:623-627]
- [x] [Review][Patch] Add out-of-order effective-date coverage to the policy selection demo [hosted/entitlements.py:332-335]
- [x] [Review][Patch] Cover master allowance policy changes, account isolation, and no month reset in the usage demo [hosted/entitlements.py:257-258]
- [x] [Review][Patch] Pin the complete serialized CLI decision contract in the demo [hosted/entitlements.py:173-176]
- [x] [Review][Patch] Verify CLI `--program` forwarding with an unseeded program [hosted/entitlements.py:388-400]
- [x] [Review][Patch] Run the hosted demo on the minimum supported Python version in CI [hosted/entitlements.py:31]
- [x] [Review][Patch] Document transaction boundaries around slot claims and master publication [hosted/README.md:25-35]
- [x] [Review][Patch] State that `not_gated` only exempts this quota, not ownership or artifact checks [hosted/README.md:15-16]
- [x] [Review][Patch] Mark Epic 1 in progress when its first story enters review [sprint-status.yaml:38-39]
- [x] [Review][Defer] Preserve the existing assert-only demo convention: deferred because all current demo entries use bare assertions; changing the shared test convention is outside Story 1.1.
- [x] [Review][Defer] Add concurrency guarantees to the in-memory ledger snapshot: deferred because thread-safe durable adapter semantics are explicitly deferred to the stack spike; no concurrent adapter contract is promised here.

#### Rejected

- `false`: CLI omission of the account is a command-usage error before resolution, while the resolver and demo cover missing and blank account context directly.
- `false`: The ungated no-policy behavior is explicitly defined in the design notes and module contract; the apparent conflict is in the acceptance wording, and editing the spec is outside review patch scope.
- `false`: `policy set` is documented as an in-memory validation probe because each CLI invocation starts a fresh process; persistence would require a durable adapter, which the story explicitly excludes.
- `low`: Guarding extreme CLI preload counts, offset-date overflow, and unusual `tzinfo` implementations would add defensive complexity without a demonstrated supported caller or user-facing failure.
- `low`: A missing return-to-default operation for account overrides is future policy-management surface, not required by the current effective-dated record contract.
