---
title: 'Adapt Existing Reference Analysis for a Hosted Style Draft'
type: feature
created: '2026-11-22'
status: done
baseline_revision: b3f1f3192f89847efe1fdc5ed0aa3634b67cd263
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Eligible creators cannot request a private style draft without operating the local teardown workflow.

**Approach:** Add a callable hosted submission/status service and an asynchronous worker boundary. Adapt existing teardown selection and measurement under explicit host-controlled input and provider contracts.

## Boundaries & Constraints

**Always:** Recheck paid admission for submission and enforce account/program ownership for status. Keep drafts separate from projects, approved styles, and render usage. Accept structured trait selection plus the creator's instructions; publish only measured, typed guidance for selected traits. Report target, selected and analyzed counts and partial/failed coverage. Instagram targets the latest 12 dated videos by publication date, not engagement.

**Never:** Use browser credentials, local editor state, arbitrary client URLs/paths, or shell instructions. Do not expose filenames, paths, provider errors, raw OCR/transcripts or source assets. Drafts cannot authorize copying footage, audio, voice, identity, or branding. Keep production reference upload unavailable; local/test analysis of already validated account-scoped `style_reference` objects is distinct from raw footage and not a production upload endpoint.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Latest Instagram | Unordered records with mixed media, duplicate or undated entries | Up to 12 unique dated videos/Reels in decreasing publication order | No photos, carousels or popularity substitution |
| Partial/failure | Missing provider, fewer dated videos, or unreadable clip | Actual counts; distinguish partial from failed; offer reference route | No local details or claim of complete coverage |
| Reference intake | 3–6 distinct validated references from the same scope in a private fixture | Dedicated reference job and scoped proposal | Reject wrong count, other owner/purpose, and disabled production route |
| Caption-only | Worker has caption and unrequested measurements | Only safe caption guidance published | Empty measurement is not an invented proposal |

</intent-contract>

## Code Map

- `hosted/access.py` (`Principal`) and `hosted/admission.py` (`Admission.evaluate`): keep existing identity and paid-admission contract.
- `hosted/uploads.py`: raw footage is a separate purpose; do not repurpose its project state or 2 GB limit.
- `plugins/creator-teardown/skills/creator-teardown/scripts/fetch.py` (`ig_video`, `ig_videos`): share pure normalization/selection rather than the cookie-based transport.
- `plugins/creator-teardown/skills/creator-teardown/scripts/look.py` (`ocr_engine`, `measure_video`, `merge`) and `visual.py` (`measure_video`): reuse callable measurement behind a worker adapter with per-job temporary workspace, no CLI/home state. Caption guidance uses the existing look analysis; pacing may use cuts per minute.

## Tasks & Acceptance

- `plugins/creator-teardown/skills/creator-teardown/scripts/fetch.py`: share a pure recent-video selector, keeping local CLI behavior intact.
- `hosted/style_drafts.py`: implement authenticated callable submission/status, scoped pending jobs, host-only worker dispatch/claim, fail-closed production access to reference uploads, and privacy-safe coverage. Provide explicit injected hosted Instagram listing/media access and validated private reference access; no live provider is selected by this story.
- `hosted/style_analysis.py`: adapt the teardown measurement with an explicit OCR requirement for captions, safe typed output and cleanup, retaining the distinction between no captions and no measurement. Treat the free-text brief as data, not executable directives; explicit trait selection is the hard output boundary. Support at least captions and pacing.
- `hosted/test_style_drafts.py`: exercise the matrix through the callable submission/worker/status surface; test cross-account denial, duplicate worker claims, and no source leakage. Exercise real teardown selection and assert the measurement adapter calls existing teardown functions, with optional tools isolated.
- `.github/workflows/check.yml`, `tests/demos.sh`: add the hosted suite to explicit test invocations.
- `hosted/README.md`: document worker and provider contracts, how to test, and production gates (provider approval and integration, durable private state, validated byte/media limits and cleanup, bounded isolated workers).

**Acceptance Criteria:**
- Given a creator submits a request, when the service accepts it, then it returns pending without calling the analyzer; a worker processes the private draft and status exposes only scoped coverage and draft guidance.
- Given a different account/program or an ineligible submission, when it calls the service, then it cannot inspect or create another creator's private draft.
- Given no production provider or reference upload policy, when the corresponding route is requested, then the service fails closed or returns truthful unavailable coverage, without trying a local browser login or using raw-footage files.

## Spec Change Log

## Review Triage Log

### 2026-11-22: Background review pass

- Required nonblank briefs on both routes. Explicit selected traits are authoritative in this fixture; interpreting arbitrary instructions and resolving conflicts in a creator-facing form are not implemented.
- Preserved candidates already yielded before a listing error, marked the result partial, and excluded future timestamps. Added a test for an interrupted full-target listing and kept local support for undated items.
- Added privacy-safe per-reference measurement/availability evidence. Exercised unopened, oversized, validator-declined and successfully measured sources. The negative flags do not disclose provider errors or object identifiers.
- Snapshotted validated client collections before catalog access. The trusted catalog contract disallows rebinding reference IDs, and scope, purpose and validation are rechecked at open.
- Hardened decoder reaping, explicitly matched the first video stream, and tested late decode failure and early iterator closure. Verified real cuts without sheet generation and real hosted caption publication using generated media.
- Mixed caption presence is not a publication failure: a measured majority absence returns `CaptionGuidance(False)` and keeps its measured indices.
- Cleanup errors fail closed in the prototype; crash cleanup, an isolated configured worker with a valid runtime home, and durably fenced retries remain production gates. Leases, replay and approval input manifests are not verified by the process-local claim tests.

## Verification

- `python3 -m unittest hosted.test_projects hosted.test_uploads hosted.test_style_drafts`
- `python3 plugins/creator-teardown/skills/creator-teardown/scripts/fetch.py demo`
- `visual.py demo` and `look.py demo` with the editor environment and FFmpeg.
- `python3 tests/check_plugins.py`

## Auto Run Result

Status: done for the callable, fixture-backed slice. `hosted/style_drafts.py` and
`hosted/style_analysis.py` provide private intake, dispatch and scoped draft results.
The teardown scripts share selection and measurement; the hosted tests and CI exercise
admission, dispatch, both reference routes, coverage and projection. `hosted/README.md`
records contracts and deployment gates.

Verification: 91 hosted tests passed on Python 3.9. Fetch, visual and look demos passed.
The real hosted FFmpeg/OCR smoke passed with generated footage. The baseline plugin
checker already fails on em dashes; no changed-file regressions were reported.

Not deployed: no live Instagram provider, HTTP/UI binding, durable queue, or production
reference uploads. The draft is not an approved or reusable style.
