---
title: 'LAUNCH-01 local browser upload path at the raw boundary'
type: 'chore'
created: '2026-11-22'
status: 'done'
route: 'dispatch'
baseline_commit: 'b3f1f3192f89847efe1fdc5ed0aa3634b67cd263'
review_loop_iteration: 0
context:
  - '{project-root}/AGENTS.md'
  - '{project-root}/hosted/README.md'
---

<frozen-after-approval reason="user asked to continue with the upload path after the media worker">

## Intent

Qualify the upload transport locally: a real browser sends one private video to a
loopback service that enforces the inclusive 2,000,000,000-byte raw limit, survives
an interrupted transfer, and only publishes after full server-side media
validation. The owner wants the upload path before reference tests, and will test
references manually in the web UI later.

## Boundaries & Constraints

**Always:** local only: loopback bind, no cloud provider, no cost, no deployment.
Reuse `hosted.uploads` policy and its FFmpeg validator rather than a second one.
Unknown or expired upload is indistinguishable from missing. Cap is enforced on
actual received bytes, not declared ones. A rejected or abandoned transfer leaves
no published object and no bytes beyond the cap. Publishing is atomic and never
overwrites. Secrets, tokens and media never enter Git or routine logs.

**Never:** claim a provider choice (D-02 stays open), a durable queue, multi-tenant
authorization, TLS, or production readiness. No changes to the engine, hosted
domain modules, product policy or local clients. No mock-only or SDK-only evidence:
the boundary run must come from a real browser.

## I/O & Edge-Case Matrix

| Scenario | Expected |
| --- | --- |
| Exact 2,000,000,000 valid bytes | accepted, validated, published once, hash recorded |
| 2,000,000,001 bytes | refused with a size code, no object, partial removed |
| Interrupted mid-transfer, then resumed | continues from the server's offset and publishes one object |
| Resume with a wrong offset or after expiry | refused, no duplicate or partial publish |
| Unknown/expired token or replayed completion | indistinguishable not-found or explicit replay result, never a second object |
| Invalid media at the byte boundary | size accepted, media rejected, nothing published |

</frozen-after-approval>

## Code Map

- `hosted/uploads.py`: `MAX_BYTES`, `MediaConfig`, `FFmpegValidator`, private-object habits; import, do not fork.
- `hosted/spikes/media_worker/`: the sibling spike's style (fixed modes, private dirs, tests, README, evidence).
- `hosted/spikes/upload_path/upload_common.py`: the one fixture media policy and fixture project capacity shared by server and media builder.
- `plugins/ai-editor/PRINCIPLES.md`: privacy and cost rules.
- New area: `hosted/spikes/upload_path/` for the server, page, media builder, tests and README.
- Evidence: `_bmad-output/specs/spec-kembar-early-access-launch/evidence/launch-01/upload-path/`.

## Tasks & Acceptance

- [x] `server.py`: stdlib loopback server; opaque single-use upload token; `POST /api/uploads`, `PUT` with `Content-Range` resume, `HEAD` offset, `POST /complete`, private `GET /api/objects/<id>`; cap, expiry, atomic publish, cleanup.
- [x] `page.html`: vanilla page with progress, cancel, automatic resume on failure, and a visible final state; no framework, no external assets.
- [x] `make_boundary_media.py`: builds valid 1080x1920 H264/AAC media at exactly the cap, plus a one-byte-over size case, using FFmpeg only, outside Git.
- [x] `test_upload_path.py`: stdlib contracts for cap, resume, expiry, replay, invalid media and atomic publish; registered in `tests/demos.sh`.
- [x] `README.md`: exact commands, the token model, and what remains a provider decision.

**Acceptance:** a real browser uploads valid media at exactly 2,000,000,000 bytes,
is refused at 2,000,000,001, resumes after a forced interruption, and the published
object validates; recorded evidence shows one object per accepted upload and none
for rejected ones.

## Implementation Notes

- User asked for the upload path first; reference analysis stays manual and pending.
- No intent gap needs the owner: provider choice is explicitly deferred, and a local
  adapter is the qualified alternative.
- Delegation owns `hosted/spikes/upload_path/` and one registration line in
  `tests/demos.sh`. Parent runs the browser acceptance and writes evidence.

- Implemented by the delegated agent, then run for real: two Chromium sessions at
  the exact boundary, one of them with the connection dropped, plus both refusal
  paths. `tests/demos.sh` gained one line for the new suite. 27 tests pass.
- Three defects were found by running, not by reading: the fault hook was attached
  to the wrong object and never fired; the fault path called the domain cleanup and
  destroyed the resumable session, so the page stopped instead of resuming; and
  `UploadServer.close()` hung when called without `start()`. All three are fixed and
  the acceptance re-run.
- The browser refuses a 2,000,000,001-byte file before any request, so the server's
  own cap was proven separately with a client that declares 2,000,000,000 and then
  sends one byte past it: `413 file_too_large`, session `rejected`, no object.
- Provider, TLS, durability, multi-tenancy, production media policy, retention and
  deployment remain out of scope and are not claimed.
- **Acceptance substitution, recorded:** the browser refuses a 2,000,000,001-byte
  file before sending, so the frozen "refused at 2,000,000,001" line is met by the
  page guard plus a separate transport run that declares 2,000,000,000 and sends one
  byte past it (`413 file_too_large`, no object). Both are in the evidence.

## Verification

- `python3 -m unittest discover -s hosted/spikes/upload_path -p 'test_*.py' -v`
- `bash -n tests/demos.sh`; plugin findings unchanged at 217.
- Parent: real Playwright run at both boundaries, forced interruption, resume, and
  a published object validated; evidence records sizes, hashes, timings and no media.
