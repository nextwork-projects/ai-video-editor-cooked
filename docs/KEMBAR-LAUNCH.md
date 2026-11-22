# Kembar early-access launch slice

Prepared: 2026-11-21. Status: proposed release scope, not a deployed release.

Detailed execution plan and fresh-context handoff:
[START-HERE.md](../_bmad-output/specs/spec-kembar-early-access-launch/START-HERE.md).
This file remains the summary; the linked release spec and companions contain
the work packages, decision dependencies, UI inventory and release evidence plan.

## Release direction

Ship a small, invite-only early-access pilot before completing the entire BMAD
backlog. Preserve the existing paid-access direction, default project capacity,
and account-wide master allowance unless the owner explicitly changes them.
Do not mark unfinished stories done to accommodate the launch.

The first release must deliver one complete journey: eligible creator signs in,
receives verified access, creates a project, uploads footage, chooses an approved
style, reviews a cut and styled preview, approves a master, and downloads it.
Operator assistance can be proposed for the pilot, but it must be disclosed and
approved as a scope change rather than presented as implemented automation.

## Verified repository baseline

- Sprint tracking marks stories 1.1 through 1.6 done. Epics 2 through 6 remain in
  backlog. This records callable domain behavior, not a working hosted product.
- `hosted/README.md` explicitly identifies missing HTTP, durable database,
  queue, UI, mail delivery, waitlist integration, and deployment adapters.
- Existing local `home.html` and `review.html` still contain cooked. branding,
  local installation, terminal, Claude connection, and provider-key UI.
- The public landing page belongs to `/Users/bryyzxm/kembar-site`, separately
  from this editor repository. Its live deployment was not verified here.
- Verification in this session: the entitlements, access and admission demos
  passed; 70 project/upload/validator unit tests passed. The repository plugin
  check failed with 217 findings. No deployed upload, render, payment or download
  journey was exercised, and the full media/renderer suite was not run.

## Required work, in execution order

1. **Freeze the pilot offer.** Define the invited cohort, price/currency,
   payment confirmation, access/refund policy, support contact, and what the
   pilot delivers. Automated checkout may be deferred only if a controlled,
   auditable production grant process verifies payment and eligibility.
   Production test grants must remain disallowed. Pricing, expiry, revocation
   and refund behavior are not already implemented by `admission.py`.
2. **Build the hosted foundation.** Select web/API hosting, a transactional
   database, private object storage, a durable work queue and a separately
   deployed media worker. Add durable adapters to the existing core rather
   than exposing the local editor server as the hosted application. Keep
   development, staging and production data and credentials separate.
3. **Connect identity and access.** Read eligibility from the real landing
   waitlist, deliver single-use sign-in links, and enforce trusted sessions,
   expiry, sign-out, ownership and rate limits at every protected boundary.
   Secrets belong in server/worker configuration, never in the creator UI.
4. **Connect upload and persistence.** Implement browser upload progress,
   interrupted-upload recovery, private object authorization, durable intents
   and reconciliation. Test actual accepted media and the configured
   2,000,000,000-byte raw-footage boundary through the deployed transport.
   Reference uploads need their own explicit limits and acceptance policy.
5. **Connect the smallest editing journey.** Run the existing engine through
   validated worker contracts: approved style, cut review, cut approval,
   styled preview, revision/approval, master render and private download.
   Persist stage, approvals and artifact revisions. Exclude reference footage,
   voices and identity from output unless separately authorized as assets.
6. **Make failures recoverable.** Bound worker concurrency, retries, timeouts
   and spend. Recover interrupted jobs without duplicate master publication.
   Consume allowance only on authorized successful master publication, in the
   same durable transaction; failure must preserve the allowance. Check that
   fresh workers render successfully without the developer's home directory,
   cached models, local credentials or terminal session.
7. **Finish Kembar's creator UI.** Complete the copy and navigation inventory
   below in the hosted client. Bind controls to actual hosted capabilities.
8. **Qualify the release.** Define media retention and erasure, including raw
   footage, references, transcripts, previews, masters, worker scratch and
   backups. Verify model/runtime dependency terms for the selected deployment.
   Exercise backup restore, rollback, alerts and recovery. Test a real account
   from sign-in to playable downloadable MP4 before admitting paying users.

## UI and copy inventory

| Surface | Existing evidence | Launch treatment |
| --- | --- | --- |
| Browser titles and identity | `home.html:6`, `home.html:1041`, `review.html:2`, `review.html:892` | Kembar title, approved mark, favicon and accessible names. |
| Welcome and onboarding | `home.html:2257` onward | Explain upload, style choice, review and download; remove local tool-install instructions from the hosted journey. |
| Terminal and Claude controls | `home.html:1745`, `review.html:1062` | Replace with actual job progress, recoverable errors and support actions. Keep operator tools outside creator routes. |
| API keys and infrastructure | `home.html:1075`, `home.html:2287` | Remove creator-facing provider credentials, local environment setup and cloud connection controls. Configure these server-side. |
| Update controls | `review.html:1075`, `review.html:1090` | Remove cooked. self-update/install actions from hosted creator routes. Deployments are operator-owned. |
| Navigation and settings | Local home/review clients | Expose only supported launch workflows. Keep unrelated local workflows outside the hosted client. |
| Access and allowances | Hosted domain decisions | Display actual eligibility/access state and effective account allowances; preserve clear exhausted and failed-job states. |
| Deletion and downloads | Hosted project deletion and future artifact service | Explain the approved retention consequences accurately, including whether the only master becomes unavailable. |
| Loading, empty, failed and completion states | Every launch route | Use consistent Kembar copy; avoid terminal commands, local paths and unsupported completion-time promises. |

Paths in this inventory are under `plugins/ai-editor/lib/ai_editor/` unless
otherwise stated. Line numbers describe the inspected baseline and may move.
This is a source inspection; no browser visual verification was performed.

Do not run a repository-wide replacement of cooked., nextwork or Claude.
Preserve dependency identifiers, engine compatibility, copyright, LICENSE,
NOTICE and third-party notices. Update branding-dependent tests alongside any
client changes; `home.py` currently asserts cooked. branding in its demo.

## Infrastructure proposal

- Keep the landing deployment independent. A separate app subdomain is a
  proposal; DNS and deployment have not been configured in this session.
- Reuse the Python domain core behind a trusted HTTP application; use a
  transactional relational database for durable account/project/job state.
- Evaluate private R2 storage with authenticated, expiring upload/download
  authorization. For large media, use multipart transfers rather than one
  large request through a Cloudflare-proxied application endpoint. Validate
  actual bytes, media and ownership before attaching completed objects.
- Run the pinned Python/Node/browser/FFmpeg renderer in a separate container
  worker with a durable queue and per-attempt scratch directories.
- Select the mail, AI/transcription, API and worker providers after one staging
  slice demonstrates compatibility and measured resource/cost requirements.

This proposes architecture boundaries, not purchased services or an approved
budget. No provider resources, repository, paid service or deployment was
created by this assessment.

## Scope that can be proposed for later

- Automatic preference learning across future videos (Epic 5).
- More style-management and onboarding conveniences beyond the pilot's
  approved-style selection and necessary revision controls.
- Fully automated checkout, if the paid pilot has an approved verified grant
  process and clear commercial terms.
- Unrelated inherited workflows such as social publishing, trial reels,
  long-video clipping and product-video generation.

Retain required creator approvals, private data access, successful-master
accounting, reliable download and truthful capability copy in the first release.
Any reduction of the reference, editing or approval journey needs an explicit
product decision and matching landing-page claims.

## Release decision

Ready to invite a pilot only when the complete hosted journey works in staging,
restart and retry preserve state, another account cannot access the media,
failed renders do not consume allowance, retention consequences are disclosed,
and Kembar's creator routes no longer expose cooked. installation or branding.
Record repository-check failures separately from product-flow failures and
resolve or explicitly disposition them; do not describe the current suite as green.
