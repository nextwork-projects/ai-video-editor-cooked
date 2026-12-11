# Fresh-context handoff

> Current implementation checkpoint (2026-11-22): read
> [SESSION-LOG.md](SESSION-LOG.md) before acting on the original planning handoff
> below. LAUNCH-00's local baseline and diagnostic tooling are verified; full
> acceptance remains open for authorized representative fixtures and quality
> review. Docker Desktop is available, LAUNCH-01's local stdlib-core preflight
> passed in two fresh containers, and its pinned media-worker candidate now runs
> offline ASR on the one authorized footage file plus a synthetic render. LAUNCH-01
> is in progress: the hosted cut/style/master flow and the real browser
> 2 GB upload path remain unqualified, and no reference set was supplied.
> LAUNCH-02's local foundation and Kembar shell are implemented and verified in a
> real browser (configuration, SQLite persistence, JSON API, access, saved work,
> project and reference-coverage pages); its acceptance and D-02 remain open, and
> production startup is refused. The reference page is a selection check only:
> analysis is LAUNCH-06.
> Resume the checkpoint's exact next task; do not recreate the completed tooling.
> The checkpoint supersedes historical progress statements below, not product
> requirements, package dependencies or authorization boundaries.

## Objective

Prepare and ship a limited Kembar early-access release without waiting for every
BMAD epic. Prioritize a complete hosted journey and remove inherited cooked.
creator-facing branding/local setup. This folder is a detailed implementation
plan; no application code, infrastructure or UI was changed by its preparation.

## Read order

1. Repository `AGENTS.md` and `docs/UPSTREAM-SYNC.md`.
2. This folder's `SPEC.md`, `execution-plan.md`, `ui-cleanup.md` and
   `release-runbook.md`, then the adopted source companions in SPEC frontmatter.
3. Current `_bmad-output/implementation-artifacts/sprint-status.yaml` and
   `hosted/README.md` for code reality. Read specific existing modules before
   implementing the selected package.
4. The next implementation session's checkpoint, if one has been written;
   reconcile it against actual files/tests rather than trusting a status label.

Resolve conflicting requirements using current user decisions, confirmed
FR-1 through FR-23, engine addendum, then draft architecture/UX qualifiers. The
release plan controls ordering; it does not silently approve changed policies.

## Carry-forward facts

- Baseline HEAD inspected for this plan:
  `b3f1f3192f89847efe1fdc5ed0aa3634b67cd263`. Always check actual HEAD/status.
- Stories 1.1-1.6 are recorded done; Epics 2-6 are backlog in sprint tracking.
  That is not proof of a working browser app. `epics.md` authoring completion
  metadata must not be read as implemented feature status.
- Existing hosted modules provide policy, identity, admission, project and
  stream-upload semantics. Ports/adapters remain process-local; HTTP, durable
  DB/queue, provider integrations and the hosted client need implementation.
- Prior-turn baseline: three hosted demos and 70 unit tests passed; plugin
  check failed with 217 findings. This plan does not certify the media/browser
  path or reclassify baseline failures as fixed.
- Preserve configurable early-access defaults: one saved project and one
  successful account-wide master for the entire early-access period. Delete
  frees capacity without resetting render history. No monthly reset/top-up.
- Preserve one raw file <= 2,000,000,000 bytes, no invented duration cap,
  separate reference limits, both approved reference routes and named-style
  approval, English/Indonesian editing/captions, exact stage approvals and
  watermark-free 9:16 MP4 up to 1080 x 1920.
- Proposed Epic 5/checkout deferrals, paid offer, providers, retention and other
  D-01 to D-11 answers remain labeled proposals/questions until actually resolved.
- Keep the reusable local engine intact. A hosted app needs validated editorial/
  model orchestration; scripts do not automatically replace local agent judgment.
- UI inventory includes repeated/dynamic titles and marks, upstream donation
  link/modal, self-update, local setup, provider-key and Claude/terminal controls.
  Renaming the first logo or hiding buttons is insufficient.
- Landing changes belong to `/Users/bryyzxm/kembar-site`, not this fork's
  historical `site/`. Respect that checkout's instructions and existing work.
- No budget, cloud purchase, new repository, production payment activation or
  production rollout was approved by the planning request.

## Immediate next session

Start **LAUNCH-00**. Refresh baseline, resolve existing decision answers, and
identify the ready work. Then begin **LAUNCH-01** under an implementation request
using available authorized local/staging resources. Avoid a broad full-backlog
build or a standalone cosmetic global rename. Only missing decisions that
materially affect the selected task need to be asked; unrelated production
questions should not block independent staging progress.

The working plan has not started LAUNCH-00 or 01. No package is claimed complete
because its checklist or source file exists. UI work begins in LAUNCH-02 and is
verified throughout; LAUNCH-10 is final acceptance, not its first implementation.

## Source-to-code map

| Area | Inspect first |
| --- | --- |
| Effective limits and account history | `hosted/entitlements.py` |
| Mailbox proof and session ports | `hosted/access.py` |
| Verified production admission | `hosted/admission.py` |
| Capacity, reopen, confirmation and deletion fences | `hosted/projects.py`, `hosted/test_projects.py` |
| Raw-stream/media validation and reconciliation | `hosted/uploads.py`, `hosted/test_uploads.py` |
| Local dashboard and branding assertions | `plugins/ai-editor/lib/ai_editor/home.html`, `home.py` |
| Player/review behavior and local controls | `plugins/ai-editor/lib/ai_editor/review.html`, `review.py` |
| Cut engine and judgment baseline | `plugins/ai-editor/skills/cut/` and addendum references |
| Styling and rendering | `plugins/ai-editor/skills/style-edit/`, `plugins/ai-editor/remotion/` |
| Reference analysis | `plugins/creator-teardown/skills/creator-teardown/` |
| Brand and draft UX | `brand/README.md`, adopted DESIGN.md and EXPERIENCE.md |
| Repository verification | `.github/workflows/check.yml`, `tests/check_plugins.py`, `tests/demos.sh`, `tests/smoke.py` |

## End-of-session checkpoint

In an implementation session, create/update a small `SESSION-LOG.md` here with:
package ID/status; actual HEAD and changed/untracked paths; resolved decision
IDs; checks and artifact locations; unrun checks; unresolved blockers; next
ready package and exact first task. Never include secret values or private
media. If changing this spec contract, append decisions to `.memlog.md` and use
`bmad-spec` to rederive it; the session log does not silently override SPEC.

Preserve unrelated edits. Use narrow changes and appropriate checks; do not
commit, push, deploy, reset work or purchase services merely to advance a status.
Do not add per-package approval pauses for ordinary authorized reversible work.
Ask only for actual missing product decisions, new cost or external actions
outside the authorization available in that implementation session.

## Copyable kickoff prompt

```text
Lanjutkan persiapan rilis Kembar dari:
_bmad-output/specs/spec-kembar-early-access-launch/START-HERE.md

Baca SPEC beserta companion-nya dan instruksi repo. Saya ingin mulai
implementasi sesuai rencana ini. Kerjakan LAUNCH-00 terlebih dahulu, lalu
LAUNCH-01 bila dependensinya siap dan resource-nya sudah tersedia/diizinkan.
Jangan bangun seluruh epic sekaligus. Jangan deploy produksi, aktifkan
pembayaran, membuat repo baru, atau menambah biaya cloud tanpa otorisasi.

Pertahankan engine dan kebijakan yang sudah dikonfirmasi. UI Kembar adalah
bagian wajib rilis: cek branding dinamis, donasi cooked., update/install,
Terminal/Claude, API key, dan alur lokal; ikuti ui-cleanup.md.

Gunakan keputusan yang sudah tersedia. Tanyakan hanya keputusan yang benar-
benar menghambat pekerjaan terdekat, sambil lanjutkan pekerjaan independen.
Verifikasi hasil dan tulis checkpoint SESSION-LOG.md agar bisa dilanjutkan
di sesi berikutnya. Jangan menganggap dokumen rencana sebagai bukti implementasi.
```
