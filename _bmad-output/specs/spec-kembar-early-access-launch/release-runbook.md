# Staging qualification and pilot release

## Evidence rules

Every check records date, environment, app/worker commit and image, fixture or
opaque account/job IDs, observed result, and limitations. Store private media
only in approved private locations; do not commit customer footage, tokens,
transcripts, prompts or secrets as test evidence. Mark unrun checks as unrun.

The 2026-11-21 callable-unit results are baseline evidence only. Re-run the
appropriate checks after implementation. A mocked adapter, local stream test
or successful object-store upload is not a complete hosted browser test.

## Local and CI commands

Use the supported Python environment selected for the implementation. Existing
repository commands, to be rechecked before execution:

```bash
git status --short
git diff --check
python3 hosted/entitlements.py demo
python3 hosted/access.py demo
python3 hosted/admission.py demo
python3 -m unittest -v hosted.test_projects hosted.test_uploads.UploadTests hosted.test_uploads.ValidatorTests
python3 -m hosted.test_uploads --require-media
python3 plugins/ai-editor/skills/cut/scripts/test_build_timeline.py
python3 plugins/ai-editor/skills/cut/scripts/test_retakes.py
python3 tests/check_plugins.py
```

Run media-dependent checks with FFmpeg/ffprobe and the agreed fixtures. Run
`bash tests/demos.sh` with `PY` set to the supported installed editor interpreter
when exercising engine changes; run `python3 tests/smoke.py` and affected visual
checks with their documented dependencies. Inspect scripts before execution
for model downloads, provider access or billable renders. This plan does not
authorize paid evals, AWS spending or production media processing.

Add real DB/API/queue/browser integration checks as those surfaces are built;
the commands above do not exercise integrations that do not yet exist. The
selected client/framework determines new commands; document their actual names
instead of inventing scripts in this plan.

Known initial finding: `tests/check_plugins.py` failed with 217 findings in the
preceding turn. Recheck and classify. Fix any launch/runtime/security-impacting
issue; disposition unrelated baseline failures explicitly without weakening
checks or claiming green CI. Do not mass-edit BMAD/skill files as release polish.

## Staging acceptance matrix

| ID | Scenario | Required observation |
| --- | --- | --- |
| E-01 | Real waitlist address requests email; follows link | Delivered sign-in establishes a trusted session and correct admission state. |
| E-02 | Invalid/expired/replayed link; sign-out/recovery | No unauthorized session; fresh-link and recovery actions work under the selected policy. |
| E-03 | Account B requests A's project, style, upload, artifact or download | No data or playback is disclosed; browser-submitted owner IDs cannot change identity. |
| E-04 | Paid/admin event duplicate, reordering, wrong environment, expiry/revocation/refund | Only the agreed verified transitions apply; no staging grant becomes production admission. |
| E-05 | Concurrent create, same-command retry, policy fixture above one | Capacity follows effective policy atomically, retries are stable, no permanent singleton assumption. |
| E-06 | Real browser upload exactly 2,000,000,000 bytes and one byte over | Inclusive raw limit works end to end; excess is rejected without job/usage/data replacement. Use genuinely valid boundary media for acceptance, plus synthetic size tests as supplemental evidence. |
| E-07 | Interrupted upload, lying metadata, unsupported media, multiple raw parts | Correct recovery/rejection, server-byte/media validation, durable intents and orphan cleanup. |
| E-08 | Instagram incomplete/fewer references; uploaded fallback | Actual recency/coverage disclosed; agreed insufficient-coverage policy and 3-6-reference route work. |
| E-09 | Style analysis revised, stale approval, foreign/unapproved style selection | Only current owner-approved named versions can be used; purpose restrictions survive the worker boundary. |
| E-10 | English and Indonesian cut, retake, hook and restoration fixtures | Meaning is preserved, removals are reviewable, restoration survives rebuild and cut approval gates styling. |
| E-11 | Caption, visual, music and SFX changes through conversation | Correct traits/assets/actions and disabled choices are respected; approved prior corrections survive. |
| E-12 | New edit/cut while an old review is open | Stale approval is refused; current version is clear; accepted-master behavior follows D-08. |
| E-13 | API/worker restart, crash after acceptance, duplicate dispatch, expired lease | Accepted work is durable; progress recovers; stale/deleted/superseded attempts cannot publish. |
| E-14 | Two final commands, duplicate completion, corrupted/wrong-revision candidate | At most the effective allowance is consumed; only validated authorized output becomes master. |
| E-15 | Terminal failed render, cancellation and later retry | Attempts are fenced before reservation release; allowance remains and no final-render charge is applied. |
| E-16 | Success, repeated download, expired download authorization | One playable watermark-free 9:16 MP4 up to 1080 x 1920; authorization renewal never re-renders or re-consumes. |
| E-17 | Allowance exhausted | New revised masters are unavailable under current policy; previews/revisions and retained master downloads remain usable. |
| E-18 | Delete cancelled/stale/failed/successful; delete versus upload/render | Correct slot and tombstone outcomes; no late publication; master consumption unchanged; retention disclosure accurate. |
| E-19 | Fresh worker and second-worker retry with empty cache/home | Reproducible model/runtime behavior with recorded provenance and bounded resources. |
| E-20 | Full route/state/viewport and network inspection | UI inventory passes, including dynamic titles, accessible names, donation/update and local-control removal. |
| E-21 | Backup restore, interrupted jobs, mixed app/worker rollout and rollback | Recovery within agreed targets, no resurrected grants/jobs or duplicate allowance consumption. |
| E-22 | Retention/erasure with shared style references, scratch and backups | Policy-governed retention and completion/failure reporting; logical removal is not falsely labeled complete erasure. |

Quality evidence includes baseline capability comparison, output integrity and
owner review of scoped reference alignment/correction effort. Record approved
acceptance criteria; do not substitute an invented style-similarity percentage.

## Operations setup before invitation

- Separate staging/production application, DB, buckets, queue, provider keys,
  sender/callbacks and grant events. Confirm real health/readiness and fail-closed
  production configuration.
- Configure actual file/part/request limits and CORS for the chosen upload path;
  workers use isolated per-attempt scratch. Bound concurrency, retry/lease,
  memory/disk, queue age and preview/master spend from measured evidence.
- Record all model/runtime versions and dependency-term decisions; verify the
  selected production transcription path rather than inheriting local defaults.
- Set alerts and a named operator for stuck queues, repeated failures, worker
  exhaustion, object-cleanup failure, mail/payment trouble and quota anomalies.
  Log opaque IDs and state transitions, not media/prompts/credentials.
- Define backup frequency, retention, restore steps, recovery objectives and
  app/worker compatibility. Actually restore and rehearse rollback in staging.
- Publish accurate offer, technical-failure/refund behavior, support contact,
  media/reference processing, retention and deletion consequences before intake.

## Go/no-go and rollout

1. **Freeze the candidate:** record app/worker/engine/config/model versions,
   migrations, staging evidence, unresolved findings and approved D-01 to D-11.
2. **Review production setup:** confirm domains/TLS, sender, verified waitlist,
   grants, private storage, durable DB/queue, resource limits, support and backup.
   Prepare concrete configuration/rollback artifacts before any required final
   production or cost approval. Never include secret values in the review.
3. **Deploy within authorization:** keep admission closed initially, migrate
   compatibly, deploy app/worker in the tested order, verify health and internal
   access. A reversible local implementation instruction is not permission to
   activate production payments or buy new infrastructure.
4. **Run an authorized smoke:** verify access and the release journey using
   an expressly authorized production operator/pilot account and valid grant.
   Do not introduce a production test-grant bypass or silently spend a customer's
   one successful master as a synthetic smoke check.
5. **Invite the agreed cohort:** enable only the approved feature set and watch
   queue, costs, failure classes, output quality, support and usage accounting.
   No cohort size or launch date is invented by this plan.
6. **Align the landing:** use `/Users/bryyzxm/kembar-site` for changed claims and
   access links after comparing its current state. Do not deploy this fork's
   historical `site/` directory or merge repository histories.

Stop new admissions/job submissions if privacy, approval, output integrity or
allowance invariants fail. Pause/fence affected work, preserve evidence, and
execute the rehearsed compatible rollback. Do not restore an old DB snapshot
blindly over new consumption/payment events. Recover or reconcile those events
before reopening. Record the incident, fix and checks; do not erase history.

Ready means the actual journey and recovery evidence pass and remaining
nonblocking findings are recorded. A deployed homepage, passing unit suite or
finished UI screenshot alone is insufficient.
