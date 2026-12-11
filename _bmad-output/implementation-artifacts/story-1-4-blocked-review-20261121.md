---
title: 'Epic 1.4: Claim one private saved project slot (blocked attempt)'
type: 'feature'
created: '2026-11-20'
status: 'blocked'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['oversized']
deferred:
  - summary: >-
      The repository-wide plugin check is already failing independently of story 1.4.
    evidence: |-
      On 2026-11-21, python3 tests/check_plugins.py exited 1 with 216 problems.
      No finding named hosted/projects.py or hosted/README.md. Earlier stories
      already recorded this baseline failure; it is not evidence that this story passed review.
    location: >-
      tests/check_plugins.py:246-251
    severity: low
baseline_revision: 'e3a39d0cd716ab313f2a32c005c1e56515b7c4a6'
---

<intent-contract>

## Intent

**Problem:** Story 1.1 says what an account may hold, story 1.2 proves who the creator is, and story 1.3 proves they may start hosted editing, but no project exists to hold the work. Nothing claims the one saved-project slot, nothing can be reopened, and a retried or concurrent create has no way to be told apart from a deliberate second project.

**Approach:** Add `hosted/projects.py`, an account-scoped project core with at most one saved project per account and program. `Projects.claim(principal, command)` gates on identity, active admission and the entitlement decision, then claims the slot in one store call that returns the incumbent instead of inserting a second project; `Projects.saved` and `Projects.open` reopen it for its owner only. Denials are outcomes carrying the state or reason copy stories 1.2, 1.3 and 1.1 already define.

## Boundaries & Constraints

**Always:** a project is created only for a `Principal` whose account and address the directory matches, whose `Admission.evaluate` is `active`, and whose effective `project.create` decision allows the slot. Exactly one project exists per account and program; the store's claim is the linearization point, so two creates cannot both insert. Creation is idempotent on the caller's command id: the same command returns the same project and claims no second slot, and a lost race returns the incumbent. A denial is an outcome, not an exception: it carries `paid_access_pending`, `eligibility_denied` or `project_capacity_reached`, the guidance already written for that reason, no project and no usage change. The slot is recorded in 1.1's usage ledger exactly once per created project, never on replay, so the next `project.create` decision is truthful. Reopening returns the stored stage, instructions, source reference and available results, and answers only the owning account; another account's project id is indistinguishable from one that does not exist. Instants normalise to UTC, identifiers are opaque, and every file stays ASCII.

**Never:** no project deletion or slot release (story 1.6), no footage upload, media reference, validation or purpose (story 1.5), no stage transition, no edit of stored instructions, source or results, and no results created. No second project, no overwrite, no eviction, no lease expiry, no tombstone or generation. No session issuance, no HTTP server, database, ORM, queue or UI, and no policy value, quota number, price or commercial term defined here. Reopening does not re-gate on paid access and does not grant editing: identity and ownership only, because a lapsed grant must not hide the creator's own saved work.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First create | active creator, empty store, command `cmd_1` | outcome `created`, one project with opaque id, stage `setup`, no instructions, no source, no results; usage holds 1 | No error expected |
| Retried command | same creator and `cmd_1` again | outcome `replayed`, same project id and fields, one project, usage still 1 | No error expected |
| Second project | a different command while a project exists | outcome `denied`, reason `project_capacity_reached`, guidance names deleting the existing project; incumbent unchanged, usage unchanged | No error expected |
| No grant | eligible creator, no admission grant | outcome `denied`, reason `paid_access_pending`, guidance from `admission.py`; no project, usage 0 | No error expected |
| Lapsed eligibility | grant held, address removed from the waitlist | outcome `denied`, reason `eligibility_denied`; no project | No error expected |
| Zero capacity | effective policy allows 0 projects | outcome `denied`, reason `project_capacity_reached`, the zero-capacity copy that does not promise deletion helps | No error expected |
| Lost race | store already holds a project when this claim's insert runs | the incumbent is returned; a different command is denied capacity, the same command is `replayed`, never a second project | No error expected |
| Reopen by owner | seeded project with stage, instructions, source and results | the same stage, instruction tuple, source reference and results are returned | No error expected |
| Empty saved work | owner with no project | `saved` returns `None` | No error expected |
| Another account's id | creator B opens creator A's project id | same answer as an unknown id; no field of A's project is disclosed | raise `ProjectError`, `unknown_project` |
| Unknown id | id no project holds | no project | raise `ProjectError`, `unknown_project` |
| Reopen without paid access | project held by an account whose admission is pending | `saved` and `open` still return it | No error expected |
| Other program | project recorded in another program, same account | `saved` returns `None`, `open` raises `unknown_project` | raise `ProjectError`, `unknown_project` |
| Blank command | `None`, blank or whitespace command | no project, no usage | raise `ProjectError`, `no_command_context` |
| No identity | `None` or non-`Principal` subject, unknown account, or an address that is not that account's | no project, no usage | raise `ProjectError`, `no_identity_context` |
| Naive instant | `at` without a timezone | read as UTC, never local time | No error expected |
| CLI probe | `create` against the fresh core a CLI run composes | exit 2, `no_identity_context` on stderr, nothing created | No error expected |

</intent-contract>

## Code Map

- `hosted/projects.py` -- new; does not exist yet. All of story 1.4: the project record, the store port, the core, the claim outcome, the command line and the demo.
- `hosted/entitlements.py` -- read-only reuse, no edit planned:
  - `PROGRAM` 41, `PROJECT_CAPACITY_REACHED` 52, `GUIDANCE` 59-62 (the delete-first sentence), `NO_PROJECT_ALLOWED` 65.
  - `EntitlementError` 94-100, `PolicyRecord` 103-136 (the demo cuts capacity to 0 through it), `Decision` 157-177, `Entitlements.decide` 323-347.
  - `UsageLedger` 192-218 with `claim_project` 199-201 ("story 1.4 calls this") and `InMemoryUsageLedger` 239-274; `seeded()` 356-360.
  - `_whole` 83-91, `_flags` 364-381, `_when` 384-395, demo `cli()` 650-654, `main` 701-719.
- `hosted/admission.py` -- `Admission.evaluate` 431-446 and `AdmissionDecision` 228-272 give the active/pending/lapsed answer and its guidance; `PAID_ACCESS_PENDING` 66, `STATES` 65-67; `new_admission` 483-487; `_authenticated` 448-463 is the identity shape to copy; CLI 490-551 and `_flags` 491-515 (bare `--` ends options); demo sign-in composition 565-585.
- `hosted/access.py` -- `Principal` 243-260, `Accounts.by_id` 278-280, `InMemoryAccounts` 334-352, `new_access` 449-451, `ELIGIBILITY_DENIED` 47 (already the same string `admission.py` reuses).
- `hosted/README.md:36-61` -- the story 1.3 section; add 1.4 beside it, and extend "How this is meant to be wired later" 84-122 (the 90-92 entry already names story 1.4's atomic claim) plus the Check block 132-138.
- `tests/demos.sh:24` -- the demo entry list; a demo missing here never runs in CI.
- `.github/workflows/check.yml:20-23` -- the `hosted-python-min` job that runs the hosted demos on 3.9; add the fourth.
- `tests/check_plugins.py:246-251` -- repo-wide gate: no em dash (U+2014) in any `.md` or `.py`. It already fails on pre-existing findings in `_bmad`, `.agents`, `.opencode` and `brand`; do not fix those. New and edited files add none.
- `tests/check_plugins.py:309-313` -- the Windows text-encoding gate globs `plugins/**` and `tests/*.py` only, so `hosted/` is not covered; still write text with `encoding="utf-8"`.
- `_bmad-output/implementation-artifacts/sprint-status.yaml:40` -- `1-4-claim-one-private-saved-project-slot: backlog` moves to `review` when the work lands.
- `_bmad-output/implementation-artifacts/spec-1-3-enforce-paid-early-access-admission.md:191-201` -- continuity: the one admission answer to call, and 1.3's own unwired ports.
- `_bmad-output/planning-artifacts/architecture/architecture-ai-video-editor-cooked-2026-11-19/ARCHITECTURE-SPINE.md:68-70` -- AD-6: an explicit successful create claims the slot, a retry returns the same project, concurrent creates cannot make a second, and empty-project lease expiry stays a production gate.
- Read-only: `_bmad-output/**` planning docs, `site/**`, `plugins/**`.

## Tasks & Acceptance

**Execution:**
- `hosted/projects.py` -- new module. Constants `CREATED`/`REPLAYED`/`DENIED`, `STAGE_SETUP`, `ProjectError` reasons `no_identity_context`/`unknown_project`/`no_command_context`, `Project` (id, account, program, command, created_at, stage, instructions, source, results), `ClaimResult` (outcome, project, reason, guidance), `ProjectStore` port with `for_account`/`by_id`/`claim`, `InMemoryProjects`, `Projects.claim`/`saved`/`open`, `new_projects`, CLI `create`, and `demo()`. Rationale: this is the story; later stories set stage, source and results on the record it creates.
- `hosted/projects.py` -- claim in this order: identity through the directory (account held and address equal, raising `no_identity_context`), command must be non-blank, `admission.evaluate` must be `active` (otherwise `DENIED` with its state and guidance), the same command on the account's project is `REPLAYED`, the denial from `entitlements.decide(account, "project.create")` is returned as-is, an incumbent under a different command is `DENIED` with `PROJECT_CAPACITY_REACHED`, then one `store.claim` call decides the winner. Rationale: the retry must be answered before the quota denial so a replay never depends on the policy, and the decision's own copy keeps 1.1 the only place capacity wording lives.
- `hosted/projects.py` -- after the store returns this claim's project (the store returns the incumbent when it lost), call `usage.claim_project(account)` once and return `CREATED`. A lost race with a different command returns `DENIED` and claims no slot; a lost race with the same command returns `REPLAYED`. Rationale: the decision is advisory, the unique account key is the real fence, and usage must be written only for the project that actually exists.
- `hosted/projects.py` -- `saved(principal)` returns the account's project or `None`; `open(principal, project_id)` raises `unknown_project` for an absent or foreign id and compares the record's account before returning it, after the same identity check. Neither calls admission or entitlements. Rationale: AC3 wants the stored work back for its owner whether or not paid access still stands, and one indistinguishable answer stops an id from being an oracle.
- `hosted/projects.py` -- cover every row of the I/O matrix in `demo()`, composing stories 1.1 to 1.3 the way `hosted/admission.py:565-585` does (real sign-in through `Access.verify`, a production admission core, a seeded entitlements core); the CLI composes a fresh core with no accounts, so `create` proves nothing can self-declare identity. Rationale: the matrix is the test plan, and the CLI must not become the shortcut 1.2 removed.
- `tests/demos.sh:24` -- add `"hosted/projects.py demo"`. Rationale: otherwise CI never runs it.
- `.github/workflows/check.yml` -- add `python hosted/projects.py demo` to the `hosted-python-min` step. Rationale: 3.9 stays a supported interpreter and this module uses the same annotations.
- `hosted/README.md` -- describe the project record, the one-slot rule, the idempotent command and what remains gated, and extend the wiring contract with the store port and its transaction. Rationale: the next reader must not mistake the record for a workflow engine.
- `_bmad-output/implementation-artifacts/sprint-status.yaml` -- move `1-4-claim-one-private-saved-project-slot` to `review`. Rationale: the story's tracking line is how the epic is followed.

**Acceptance Criteria:**
- Given an authenticated creator with active access and an available slot, when they create a project, then exactly one project exists with a stable opaque id, its slot is claimed once in the account's usage, and no other project, media or policy record is written.
- Given the same create command is retried, when it reaches the core, then the same project is returned, no second slot is claimed, and the stored stage, instructions, source and results are unchanged.
- Given the account already holds a project, when a different create command arrives, then the outcome is a denial whose guidance says the existing project must be deleted first, and the existing project and usage are byte-identical before and after.
- Given a project was saved, when its owner reopens it, then the stored stage, instructions, source reference and available results come back unchanged, and no other account can reach or infer it from its id.
- Given any denial, when it returns, then it carries a reason and guidance but no project, and the account's usage and any existing project are unchanged.

## Spec Change Log

## Review Triage Log

### 2026-11-21: Review pass interrupted by a frozen-contract conflict

- verdicts: 35 findings: high 7, medium 6, low 15, false 7, maybe-false 0.
- Review coverage: the intent-alignment, verification-gap and blind-hunter reports completed. The blind-hunter report contains 14 bullets despite its introductory count of 12. The edge-case reviewer supplied five preliminary findings and was subsequently cancelled; its exhaustive review did not complete. All five preliminary findings are retained and independently checked below. No completed edge-case pass is claimed.
- Findings appear in report-arrival order. Routes below record the classification; the `intent_gap` route takes precedence, so no lower-priority code repair or re-derivation was applied. The one pre-existing check failure is retained in `deferred` for visibility.
- The attempted six-file change is preserved in [story-1-4-attempt-20261121.patch](story-1-4-attempt-20261121.patch). It includes the original, unamended intent contract and the complete reviewed implementation. Only this run's five implementation/support paths were restored to their baseline; the spec and this review record are retained.

#### Intent alignment: 10 observations

- `[medium]` `[intent_gap]` I01: The story describes a service returning a stable project identity, while the captured contract selects an in-process core whose CLI cannot create. AR-1 and DEP-1 leave the hosted stack unresolved, but the contract's blanket exclusion of a service does not settle acceptance at the service boundary. The required completion surface must be made explicit before this story can be marked done.
- `[high]` `[bad_spec]` I02: Project insertion and usage accounting are not atomic, and the real adapter does not serialize competing claims. Injecting a usage-write failure leaves one project with zero held slots; a bounded two-thread schedule against the actual adapter yields two successful insert reports and two openable project ids. The execution task explicitly prescribes the split writes, so the transaction/claim design needs re-derivation rather than a prose-only durability promise.
- `[low]` `[reject]` I03: The reopen test returns an in-memory seeded record rather than proving a durable restart. This limitation is real and is retained as an unverified production property; AR-1/DEP-1 explicitly leave the durable binding unselected. It does not independently establish a wrong return value in the shipped adapter, and the broader completion-surface question is recorded in I01.
- `[medium]` `[intent_gap]` I04: The captured contract permanently forbids a second project, overriding effective capacity. With a fixture policy allowing three, the resolver reports two available slots after the first create, but the next distinct command is denied. This contradicts the owner's configurability requirement in FR-18/FR-23 and AR-8. The root is inside the frozen intent contract, not just an implementation detail; the captured contract must be replaced before a conforming implementation can be derived.
- `[low]` `[reject]` I05: Admission is checked before replay, whereas owner reads remain available without admission. The original create AC conditions the operation on active access and the plan explicitly specifies this order; a denied replay changes no project, and saved/open still return the work. No lost project or quota mutation is demonstrated, so a new replay authorization policy is not introduced in this pass.
- `[low]` `[patch]` I06: Cross-account discovery coverage should directly exercise saved work for two admitted accounts sharing one store. The existing account-keyed implementation and foreign-id checks are correct, and an independent probe confirmed two accounts using the same command receive separate projects. A small regression assertion would pin this behavior; no patch was applied because the contract conflict takes precedence.
- `[medium]` `[intent_gap]` I07: UX-DR5's Saved-work states and effective allowance display have no implementation or acceptance check in this change. The frozen no-UI contract silently chooses a narrower completion surface than that cited by the story. Resolve the same domain-core-versus-hosted-surface boundary as I01 rather than inventing a UI stack or claiming the UX is complete.
- `[low]` `[reject]` I08: Source ownership is represented only by the owning project's account and an opaque source reference. There is no source-association or upload action in this change; the neighboring story 1.5 explicitly owns server-validated association. No current action accepts another account's source, so a new media authorization API is not added here.
- `[low]` `[reject]` I09: Results are stored references without a live artifact-availability lookup. No result is created, published or downloaded by this module, and no unavailable result is shown to a user by an existing caller. This is a later artifact-boundary limitation, not a demonstrated change to an available-result decision here.
- `[false]` `[reject]` I10: The AR-6 attribution does not require implementing master-render reservations in this project-creation change. No master state is changed. The independent NFR-3 concurrency defect is retained in I02 and B05; an additional missing master subsystem is not established.

#### Verification gaps: four gaps and two other observations

- `[low]` `[patch]` V01: No successful claim omits `at`, so deleting the `_moment(None)` clock path survives the demo. The reviewer's mutation evidence is accepted. A successful default-instant test should bound the timestamp with current UTC readings and check its serialization; no code repair was applied before the halt.
- `[low]` `[patch]` V02: Command-key whitespace preservation is not pinned. The reviewer's mutation replacing `return value` with `return value.strip()` survives the demo and would collapse distinct idempotency keys. Add an exact-key replay versus padded-key denial assertion when re-deriving tests.
- `[medium]` `[bad_spec]` V03: No claim through a non-default program runs in the demo, allowing a hardcoded project program to survive verification. This also hides the real admission-program and ledger-scope defects in B01/B02. Program-scoped creation and its authorization/usage fixtures must be specified coherently before this coverage can validate the intended behavior.
- `[low]` `[patch]` V04: Delete-first substring checks allow guidance drift. Tighten equality for each path against its actual owning source. Do not equate the resolver's usage-sensitive sentence with the static race fallback: those two existing sentences differ legitimately, and copying the static sentence over the policy decision would lose the zero-capacity and downgrade guidance. No assertion change was applied before the halt.
- `[low]` `[defer]` V05: The plugin check is red independently of this change. Re-running it returned exit 1 and 216 findings, none naming the project module or hosted README; earlier stories already record the failure. The reviewer's clean-export count of 190 is not substituted for the actual working-copy count. Recorded as the one pre-existing deferred issue.
- `[false]` `[reject]` V06: Blank-field checks after `Principal` construction are defensive redundancy, not an observed identity failure. `Principal.__post_init__` rejects blank account/address/session fields and the duplicate checks do not admit or reject a valid principal differently. No additional defect is established.

#### Blind hunter: 14 findings

- `[high]` `[bad_spec]` B01: The project core can be composed for beta while its admission core checks early-access. An independent probe created a beta project with only an early-access grant and no beta grant. The composition task omits the required program agreement; re-derive that wiring and its tests together instead of silently authorizing against another program.
- `[medium]` `[bad_spec]` B02: Project storage uses account/program, while the existing usage ledger uses account only. With correctly matched beta and early-access admission cores and a shared ledger, creating beta consumes the early-access quota although early-access saved work is empty. The plan's read-only treatment of entitlements and its unconditional account-only claim call are insufficient for the promised program scope.
- `[false]` `[reject]` B03: Missing policy raises `EntitlementError(no_policy_context)`, as the established resolver deliberately specifies for missing configuration. It is not an ordinary capacity denial that can safely be fabricated. The claimed CLI traceback is unreachable: the actual CLI always fails the identity check before consulting policy. No new CLI error mapping is required by that demonstrated path.
- `[high]` `[bad_spec]` B04: A failed usage write leaves an inserted project unaccounted for; the same-command retry returns replayed without repairing its usage. Independently reproduced with a failing `InMemoryUsageLedger` subclass. A real shared atomic boundary is needed; the current two separate ports and sequential-write task do not provide one.
- `[high]` `[bad_spec]` B05: The real in-memory claim is check-then-write and can admit both interleaved callers. A bounded line tracer paused two threads immediately before the real dictionary assignment: both returned True, one project appeared in saved work and both ids remained openable. The prior scripted losing adapter did not test this window. The atomicity promised by the intent requires a different claim boundary and real concurrency verification.
- `[low]` `[patch]` B06: After capacity is reduced to zero, the resolver's no-project-policy guidance takes precedence while existing work remains saved. An independent probe confirmed this is safe and accurate about the policy; deletion would not restore capacity. Clarify the README's unconditional delete-first description rather than changing the correct zero-capacity denial. Documentation patch not applied because the run is blocked.
- `[low]` `[reject]` B07: A project record carries no environment. The architecture requires isolated stores, identities and integrations between environments; this core is composed with caller-supplied ports and does not promise safe sharing of one project store between staging and production. No existing runtime shares those stores. Adding environment fields and reopening semantics would introduce new surface for an invalid composition rather than correct a demonstrated deployed leak.
- `[low]` `[patch]` B08: The demo lacks two accounts successfully creating in one store/program. An independent probe passed, including the same command id for both accounts. Add that successful two-account case to prevent a future globally keyed store from passing verification. No code change applied before the contract halt.
- `[low]` `[reject]` B09: The matrix does not list the already-tested admission-denied replay. The operation order is explicitly documented in the tasks and tested. The requested fix edits this build's spec, which the review rules reject; no untested implementation behavior is established by this observation.
- `[low]` `[reject]` B10: The manual-check wording says no identity module although local `hosted.access` is imported, and the sprint line reference is stale. Both are spec editorial issues with no provider integration or state change. Rejected under the rule against findings whose fix is to edit this build's spec.
- `[false]` `[reject]` B11: The CLI's success statements are unreachable because the deliberately unauthenticated probe correctly fails, not because a supported success mode is broken. Invalid collaborator objects fail loudly as they do in the preceding domain cores; no valid composition reaching that failure was identified. Adding type guards or an identity bypass is not justified.
- `[low]` `[patch]` B12: Invalid account/program/timestamp constructor inputs are not individually pinned by the demo. Small validation assertions can cover these while preserving existing error conventions. The accompanying ValueError-style complaint is not itself a defect: malformed datetime values already use ValueError in adjacent modules. No tests changed before the halt.
- `[false]` `[reject]` B13: Helper duplication is observable, but no current caller diverges or violates a rule because of it. A hypothetical fourth copy in story 1.5 does not establish a present failure. A shared-helper extraction would expand this change without fixing a demonstrated bad outcome.
- `[false]` `[reject]` B14: No global command uniqueness rule exists in the current port or implementation. The command is stored on the project belonging to an account/program slot; equality is checked only after that account/program lookup. An independent two-account probe using the same command succeeded for both, disproving the claimed current cross-account collision. A separate global command index must not be inferred from this design.

#### Cancelled edge-case reviewer: five preliminary findings

- `[false]` `[reject]` E01: The missing-policy exception is the resolver's documented configuration error, not a denial outcome. The CLI cannot reach it because it has no principal. Same independently checked reasoning as B03; wrapping it would be an additional error-contract choice, not a correction to a demonstrated CLI traceback.
- `[medium]` `[bad_spec]` E02: The program-scoped store and account-only counter disagree. Independently reproduced with correctly matched admission programs as in B02. The ledger scope must be settled in the re-derived plan, preserving account-level master history.
- `[high]` `[bad_spec]` E03: A beta project accepts an early-access admission decision when the cores are miscomposed. Independently reproduced with no beta grant present, as in B01. The public composition contract must prevent this grant widening.
- `[high]` `[bad_spec]` E04: Failure between the project and usage writes leaves an occupied project with zero held usage, and a later release would fail. Independently reproduced as in B04. A claim-before-insert reorder merely reverses the partial-failure window and is not accepted as a transaction substitute.
- `[high]` `[bad_spec]` E05: Two real store claims can interleave past the incumbent read and both win. Independently reproduced with bounded real threads as in B05; no result from the reviewer's cancelled, unbounded experiment is assumed. The same claim boundary must preserve both uniqueness and project/usage consistency.

## Design Notes

One project is the slot's content; 1.1's usage counter is the quota truth. They are written together because a project without the counter would let the next decision allow another create, and the counter without a project would hold a slot with nothing in it. The durable adapter makes this one transaction with a unique key on account and program, which is also what makes a concurrent create impossible rather than merely unlikely; the in-memory store's single dict insert is the same fence.

The command id is the caller's idempotency key, not a project id. Without it a retried submit and a deliberate second create are indistinguishable, and the epic requires opposite answers. It is stored on the record so a replay needs no second log, and it is not a client-supplied project id: the core mints ids, because an id a caller chooses is a claim on a slot.

One project per account per program is the early-access invariant this story enforces, and it holds whatever the policy number says; the policy still owns the 0-versus-1 gate and every word of the denial. A later product decision that raises capacity above one changes this story's "never a second project" rule, not the claim path.

Reopening is deliberately not an access check. Admission answers whether editing may start; a creator whose grant lapsed must still be able to see the work they paid for, and 1.3 is called on the editing action, not on reading the project.

Golden shape:

```python
projects = new_projects(InMemoryProjects(), access.accounts, entitlements, admission)
claim = projects.claim(creator, "cmd_1", at=now)
# -> ClaimResult(outcome="created", project=Project(id="...", account=..., program="early-access",
#                    command="cmd_1", stage="setup", instructions=(), source=None, results=()),
#                 reason=None, guidance=None)
projects.claim(creator, "cmd_1", at=now)      # -> outcome="replayed", same project
projects.claim(creator, "cmd_2", at=now)      # -> outcome="denied", reason="project_capacity_reached"
projects.open(other, claim.project.id)        # -> ProjectError("unknown_project")
```

## Verification

**Commands:**
- `python3 hosted/projects.py demo` -- expected: prints `projects demo ok`, exit 0.
- `/usr/bin/python3 hosted/projects.py demo` -- expected: the same on the 3.9 system interpreter.
- `python3 hosted/entitlements.py demo`, `python3 hosted/access.py demo` and `python3 hosted/admission.py demo` -- expected: unchanged `... demo ok` lines.
- `python3 tests/check_plugins.py` -- expected: no finding mentions `hosted/projects.py` or `hosted/README.md`; pre-existing em-dash findings elsewhere stay out of scope.

**Manual checks:**
- `hosted/projects.py` imports no HTTP, database, media, mail or identity module, and defines no capacity, price or quota constant.
- `python3 -c "import pathlib; t = pathlib.Path('hosted/projects.py').read_text(encoding='utf-8'); print('ascii' if all(ord(c) < 128 for c in t) else 'non-ascii')"` -- expected: `ascii`.
- `bash -n tests/demos.sh` is clean and lists `hosted/projects.py demo`; the hosted job in `.github/workflows/check.yml` names all four demos.

## Auto Run Result

Status: blocked.
Blocking condition: intent gap.
Review date: 2026-11-21.
Baseline revision: `e3a39d0cd716ab313f2a32c005c1e56515b7c4a6`.

The attempted implementation is preserved, not approved or shipped. Three review layers completed; the edge-case layer was cancelled after returning five preliminary findings. Those five were checked independently. The report contains 35 classified observations in total, including 7 high, 6 medium, 15 low and 7 false. No review patch was applied in this resumption because the frozen-contract conflict takes precedence over lower-level fixes. The full change remains available in [the saved patch](story-1-4-attempt-20261121.patch), including the original spec and all implementation/support edits.

The decisive planning defect is inside the captured intent: it says exactly one project exists per account/program regardless of effective policy, while FR-18/FR-23 require effective-policy enforcement without hardcoded single-project assumptions. A fixture allowing three projects still denies the second create. This test does not approve or apply a production policy change; the current default of one remains unchanged. The captured no-service/no-UI boundary also does not settle how the story's service and Saved-work acceptance surface can be signed off while the hosted stack is unresolved.

The implementation has additional confirmed defects to retain for re-planning: non-atomic project/usage writes, a real check/insert race, admission and project program mismatch, and account-only usage combined with program-scoped project records. A successful demo against sequential in-memory calls does not establish the story's concurrency guarantee. Earlier progress messages describing the claim as atomic overstated the evidence.

Unresolved in this captured contract:

1. Replace the permanent singleton constraint with a design that follows the already-required effective capacity, while preserving the current default and usage history. The current frozen contract cannot authorize that implementation without being revised.
2. Settle whether this story's completion is a domain-core milestone or requires the hosted service/Saved-work surface, and align acceptance and verification accordingly. No framework, database or UI stack was selected by this run.
3. Specify one atomic accepting boundary covering the effective-capacity check, idempotent project creation and usage update, with admission and usage scoped consistently. A durable transaction cannot remain a promise split across unrelated adapter writes.

The invoked build-auto review rule says a root cause inside `<intent-contract>` must preserve the attempted patch, revert the code changes and halt as blocked. Accordingly the original contract is retained verbatim for diagnosis, the five implementation/support paths are restored, and the sprint entry returns to its baseline backlog state rather than claiming review completion. No commit or push was made. The spec and saved patch are retained as uncommitted review artifacts.

Saved patch: `story-1-4-attempt-20261121.patch`, 68,831 bytes.
Patch SHA-256: `32345a0b1dba726486b32e20f765143c67e3514771a456a378b37285d31f43f1`.

Verification performed before restoring implementation changes:

- All four hosted demos passed under `python3`, `/usr/bin/python3`, and the configured editor venv interpreter: 12 successful demo runs.
- `bash -n tests/demos.sh` passed.
- `python3 tests/check_plugins.py` returned exit 1 with the known 216 findings; none named `hosted/projects.py` or `hosted/README.md`.
- Independent policy fixture: effective capacity 3, remaining 2, second command denied by the singleton branch.
- Independent failure injection: one saved project, held usage 0, same-command replay leaves usage unrepaired.
- Independent mismatched-program probe: beta project created with an early-access grant and no beta grant.
- Independent shared-ledger probe with correctly matched admission programs: beta project occupies the early-access counter while early-access saved work is empty.
- Bounded real-adapter thread interleaving: two claims report insertion, one project is listed, two project ids remain openable. Both worker threads joined; this test does not rely on the cancelled reviewer's experiment.
- Independent ownership probe: two admitted accounts using the same command create separate projects in one store/program.
- Zero-capacity-after-create probe: existing project retained, new command denied with the resolver's accurate no-project-policy guidance.

Verification after restoring implementation changes:

- The five implementation/support paths match the full baseline revision exactly; `hosted/projects.py` is absent and the sprint story entry is `backlog`.
- `git apply --check` succeeds for the saved implementation patch when excluding this retained, updated review spec. The full patch also preserves the pre-review spec for inspection; do not overwrite the blocked review log when reapplying implementation files.
- All three previously completed hosted demos pass under both `python3` and `/usr/bin/python3`: six successful regression runs.
- No tracked or staged changes remain. Only this blocked spec and the saved patch are untracked review artifacts; HEAD and the branch are unchanged.
- YAML frontmatter parses, the 35 unique triage rows match the recorded verdict totals, the intent contract matches its pre-review content, and the saved patch's size and SHA-256 match the values above.

Follow-up review recommendation: false for the completed-pass metric because no review patches were applied. This is a blocked run and does not signal convergence; re-planning, implementation and a complete fresh review remain required.
