---
status: blocked
superseded_by: 'spec-1-1-configure-and-resolve-account-entitlements.md (reading B)'
---

> **Superseded, kept as the decision record.** This file is the halt at Step 2, not current state. The
> owner then resolved the gap by choosing candidate reading B, and the run resumed: see
> `spec-1-1-configure-and-resolve-account-entitlements.md`, which is the live artifact for this story.
> The unanswered questions below were closed as follows: Q1 and Q2 by choosing B (stack-neutral domain
> core, module boundary as the observable surface), Q3 by the new top-level `hosted/` package, Q4 by an
> opaque account identifier, Q5 by program records plus account overrides with effective dates, Q6 by
> repository ports with in-memory adapters, Q7 by ledger operations that stories 1.4 and 1.6 call, and
> Q8 by the `Decision` object that quota copy renders.

# BMad Build Auto Result

Status: blocked at the time of the halt
Blocking condition: intent gap

Run: Epic 1, Story 1.1, "Configure and Resolve Account Entitlements"
Stopped at: Step 2 (Plan), before any spec file was written. No product code was changed.

## What the intent asks for

Story 1.1 requires that project capacity and master-render allowance be stored as effective account/program policy, separate from usage records, and that one authoritative path resolve that policy for service enforcement, worker authorization, and the user-visible quota response. Defaults are one saved project and one successful master render per account for all of early access, never reset by deletion, month change, download, preview, revision, or failed render. A request without valid account and policy context must be rejected.

## Why this is an intent gap

The story's acceptance criteria are stated against three surfaces: the service, worker authorization, and the user-visible quota response. None of the three exists in this checkout, and the planning set deliberately leaves the stack that would create them undecided. Both facts are verified below. Choosing which surface to build, and on what stack, is a decision the intent does not contain, and the candidate readings produce observably different systems.

## Unanswered questions

1. **Stack versus the documented deferral.** Build a real service now on a chosen framework, database, queue and identity provider, or stay stack-neutral? The architecture defers that choice to an end-to-end spike that resolves providers against measured costs. Building now overrides a recorded decision.
2. **Which surface anchors acceptance.** If the build stays stack-neutral, the only real boundary is an internal module. The READY FOR DEVELOPMENT standard requires acceptance criteria to observe the outermost surface the intent names, never a more internal proxy. An internal-only build therefore cannot satisfy the story as written.
3. **Where hosted code lives.** No directory is designated for the hosted application. `docs/UPSTREAM-SYNC.md` says this checkout develops the hosted application, so the code may live here, but it names no path, and `.gitignore` anticipates none. A top-level directory name and package layout must be chosen.
4. **What "the account" is.** Story 1.1 is written in terms of an account and a program, but creating an account is work for 1.2 (identity) and 1.3 (paid admission), neither of which exists. Either 1.1 defines the account entity itself, or it accepts an opaque account identifier that has no producer yet.
5. **Policy scoping and versioning.** The story asks for a value "changed for an explicitly selected population and effective date". Per-account override, program-wide versions, and effective dating are three different models. The selection mechanism for a population is unspecified.
6. **Persistence with no database selected.** Repo convention persists state as atomically replaced JSON under a home directory, as in `library.py` and `profile.py`. A repository port with no production adapter is the alternative. The story does not choose.
7. **Boundary against 1.4 and 1.6.** Whether 1.1 owns project-usage increment and decrement, or only the ledger schema and read-side decisions, is unstated. 1.4 claims the slot and 1.6 deletes and frees it.
8. **The user-visible quota response.** There is no UI and no HTTP surface to render it. Its observable form must be decided before it can be accepted.

## Evidence gathered

- **No hosted application exists.** No HTTP API, framework, database schema or migration, ORM model, auth system, job queue, worker, or object storage. A search for `fastapi`, `flask`, `sqlalchemy`, `uvicorn`, `django` across `plugins`, `tests`, `site`, `deploy` and `weppy-project-sync` returns no files. No `app/`, `server/`, `api/`, `backend/`, `db/` or `migrations/` directory exists.
- **The servers that do exist are single-user and loopback-only.** `plugins/ai-editor/lib/ai_editor/home.py` (stdlib `ThreadingHTTPServer` on 127.0.0.1:47821, per-install token file, state in `$AI_EDITOR_HOME/home/state.json`), plus `review.py`, `askhook.py`, `brandkit.py` and `skills/style-edit/scripts/preview.py`. None has accounts, multi-tenancy, or identity.
- **The waitlist has no server side in this repo.** `site/index.html:253` posts the email straight to `https://buttondown.com/api/emails/embed-subscribe/bryyzxm`, and `site/id/index.html:244` does the same. No handler, file, or database receives it. The production landing page is owned by `Bryyzxm/kembar-site` per `AGENTS.md` and `docs/UPSTREAM-SYNC.md`, so it is not the place to add one.
- **No domain vocabulary exists in product code.** `entitlement`, `quota`, `allowance`, `subscription`, `plan` and render counters have zero product hits. `account` appears only as social-media accounts in `post.py` and the creator-teardown `fetch.py`. A `project` today is an edit folder on disk, not a stored record.
- **The stack is explicitly unselected.** `ARCHITECTURE-SPINE.md:133` states the checkout does not select the hosted web, database, queue, object store, model, identity or deployment stack, and its Deferred table lists "Web framework, database, dispatch implementation, storage, and worker hosting" as resolving only after a spike. `epics.md` records the same as dependency DEP-1.
- **Repo boundaries permit hosted code here.** `docs/UPSTREAM-SYNC.md:3` says this checkout develops the editor and the hosted application. Nothing forbids a new top-level package.
- **Verification conventions.** There is no pytest, ruff, mypy or eslint configuration. Checks are `python3 tests/check_plugins.py` and `bash tests/demos.sh`; modules follow a docstring-manual plus `demo()` convention with atomic JSON writes.
- **Pre-existing check failure.** `python3 tests/check_plugins.py` exits 1 on em-dash findings that predate this run: 216 in total, from `.agents` (164), `_bmad` (31), `_bmad-output` (16), `.opencode` (4) and `brand` (1). The `.agents`, `_bmad`, `.opencode` and `brand` findings are present in the baseline commit `ffca7c7`; the `_bmad-output` ones come from the planning artifacts committed in `282ada5`, which was not the baseline. This run's own files contain none.

## Candidate readings

- **A. Build the service now.** Choose a framework, database, queue and identity provider, then implement policy and usage tables, an enforcement path and a quota response endpoint, so 1.2 and 1.3 can build identity and admission on it. Fastest route to an observable surface. Overrides the documented deferral and pre-empts the spike's cost and portability evidence.
- **B. Build a stack-neutral domain core.** A policy model, a usage ledger, one resolver returning a decision object, storage ports and an in-memory adapter, covered by the repo's `demo()` convention. Honest to the architecture and to ports-and-adapters, but acceptance lands on an internal boundary rather than the surfaces the story names.
- **C. Run the deferred spike first.** Resolve framework, database, queue, storage and worker host against measured costs, then write 1.1 against the chosen stack. Most faithful to the planning set. Delays story 1.1 by the length of a spike.

## State left behind

- Branch `feat/1-1-account-entitlements`, created from `main` after commit `282ada57a4e695d258a856ec5d70988d7c8697c4`, which added the previously untracked `_bmad-output` planning artifacts so the workflow's clean-tree check could pass.
- `_bmad-output/implementation-artifacts/epic-1-context.md` was compiled and verified as valid epic context.
- No spec file was written, and no story status was advanced in `sprint-status.yaml`.
