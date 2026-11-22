# Kembar UI and inherited-copy plan

## Scope and ownership

This is a required launch workstream, started with the hosted shell and checked
again before release. The source audit below describes the local clients as
inspected on 2026-11-21; it is not rendered browser verification. Line numbers
are navigation aids and may move. Inspect current code before editing.

Prefer an isolated hosted client with selected review/player behavior adapted
from the local client. Do not expose `home.py` or `review.py` publicly and rely
on renamed labels for tenant isolation. If local clients remain supported,
their local setup actions can remain there; they must not enter hosted creator
routes or their shipped controls. The final client strategy is D-02.

## Supplied identity and visual boundary

- Use `brand/lockup-dark.svg` on the proposed dark surface,
  `brand/lockup-light.svg` on light surfaces and `brand/favicon.svg` for the tab.
  Compare with the current approved assets in the landing repository before
  copying historical assets into a new production bundle.
- Body copy writes `kembar`. The supplied wordmark and page title use `kembar.`.
  Render the supplied wordmark asset; do not retype or recolor it.
- Preserve half-tile clear space and the 16 px minimum tile. Use raw frames
  below that size. Do not place the tile mark on a pink surface.
- Brand palette: Ink `#071A24`, White `#FCFFFF`, Sky `#0593C6`, Pink `#D83995`,
  Pink ink `#150008`. Follow DESIGN.md for provisional app tokens and confirm
  proposed composition/device choices through D-10.
- Keep the video strongest, next action near the reviewed revision, labels
  allowed to wrap, and player controls legible on bright footage. Avoid a
  redesign, invented illustrations or new brand assets for this cleanup.

## Exact source inventory

All short paths below are under `plugins/ai-editor/lib/ai_editor/`.

| ID | Source at inspected baseline | Required hosted treatment |
| --- | --- | --- |
| UI-01 | `home.html:6`, `review.html:2` | Set initial tab titles and icon to supplied Kembar identity. |
| UI-02 | `home.html:1041`, `2493`, `2508`; `review.html:892-893` | Replace pan/cooked. marks, accessible names and both responsive rail/sidebar identities. |
| UI-03 | `home.html:2883` | Replace dynamic JavaScript title updates too; active-job polling must not restore cooked. after initial load. |
| UI-04 | `home.html:2257` | Replace welcome and local-agent explanation with the actual hosted first-edit journey. |
| UI-05 | `home.html:2270-2287`, `2355` | Exclude computer setup, tool installation and 'Two free keys' onboarding/settings steps. |
| UI-06 | `home.html:1075-1077`, `2622-2630` | Exclude provider-key entry, key-creation links and provider allowance/free-plan promises from creator settings. |
| UI-07 | `home.html:1744-1745`, `2155-2163`; `review.html:1097-1108` | Exclude Connect/Start/Show Claude, terminal sessions and desktop-app launch. Replace with persisted job status and usable recovery. |
| UI-08 | `home.html:1209`; `review.html:1062` | Remove creator errors requiring `nextwork-editor`, Terminal commands or local filesystem operations. |
| UI-09 | `home.html:1444`, `1467`, `1502` | Say what video instructions affect; do not require local folder paths or expose 'Claude decides' as the hosted ownership model. |
| UI-10 | `home.html:2692-2695`; `review.html:1075-1090` | Exclude install/update controls and their request handlers from the hosted client. Hosted deployments are operator actions. |
| UI-11 | `home.html:2523`, `2731-2741` | Exclude 'Support cooked.', free-product/donation claims, the upstream Stripe destination and donation modal/triggers. Never relabel the upstream donation link as Kembar payment. |
| UI-12 | `home.html:2636-2653`; `review.html:971`, `1249`, `2034` onward | Exclude inherited social/Zernio setup and trial-reel navigation from the launch client. Keep reusable engine modules intact. |
| UI-13 | Hosted entry, pending access, empty work and workspace routes | Add accurate waitlist, verified-mailbox, paid-access, quota, saved-work and recovery copy from service decisions. |
| UI-14 | Hosted confirmations, completion and support | Identify exact subject/revision and retention/allowance consequences; configure a Kembar support destination after D-03. |

Also inspect rendered error bodies, dialogs, toast/status announcements,
tooltips, `aria-label`, metadata, downloaded attachment names and any email
templates actually reused. Provider names may appear where truthful and
necessary; a blanket ban on every technical word is not the test.

The hosted backend must not expose inherited filesystem, terminal-launch,
provider-key or self-update endpoints to customer requests. Hiding a button is
not an authorization boundary. Do not bundle unused donation/update handlers
and upstream payment destinations in the hosted creator client.

## Proposed launch surfaces and state coverage

Route names are illustrative until D-02, not existing API/route promises.

| Surface | Required states and actions |
| --- | --- |
| Access | Eligibility check; link requested/sent; expired/invalid/replayed link; verified identity; pending/denied/active admission; retry and sign-out. |
| Saved work | Loading; no projects; current projects; service-provided capacity/allowance; reopen; delete confirmation/pending/stale/failure/success. Render a collection so a configurable policy is not hardcoded as a permanent singleton. |
| Styles | Empty; Instagram or uploaded references plus trait instructions; transfer/analysis; actual coverage/incomplete result; review/revise/name/approve; saved style selection. |
| Project setup | Approved-style selection; one raw-file picker and optional instructions; disclosed limits; upload progress/interruption/rejection; validation before cutting. |
| Cut review | Persisted processing; cut/player/removal evidence; restoration request; rebuilding; current revision approval; stale/retry states. |
| Styled review | Preview/player; conversation and revision identity; rendering/retrying; unsupported/clarification states; approve visible edit. |
| Master | Exact approved revision and allowance disclosure; explicit confirm; queued/running/retrying/terminal; download; expired signed URL renewal; exhausted allowance with retained preview/revision access. |
| Account/help | Necessary session, access, support and retention information; no local machine setup or creator-managed infrastructure keys. |

If learning is deferred, expose no nonfunctional save-learning control and do
not imply project feedback trains future edits automatically. If the owner
keeps learning in launch, implement its separate proposal/consent contract and
replan the affected packages rather than shipping a decorative toggle.

## Provisional copy examples

Choose the initial interface language through D-10; these examples do not add a
full localization commitment. Numeric allowances must be interpolated from the
effective decision, with suitable zero, one, plural and exhausted variants.

| Purpose | English | Indonesian |
| --- | --- | --- |
| Welcome | Your next edit starts here. | Mulai edit videomu di sini. |
| Project instructions | What would you like for this video? | Apa yang kamu inginkan untuk video ini? |
| Start review | Review the cut before we apply your style. | Tinjau potongannya sebelum gaya diterapkan. |
| Processing | Your preview is being prepared. You can return to this project. | Pratinjaumu sedang disiapkan. Kamu bisa kembali ke proyek ini. |
| Master failure | The final render failed. Your allowance has not been used. | Render final gagal. Jatah rendermu belum terpakai. |
| General recovery | We could not load this project. Try again or contact support. | Proyek ini belum bisa dimuat. Coba lagi atau hubungi bantuan. |

Use measured upload progress or an indeterminate status. Never fabricate job
percentages or completion times. A retryable attempt is not necessarily a
terminal failure; quota/failure copy must match stored service outcomes.

## Verification checklist

- Scan the actual hosted source/build for inherited branding, donation
  destinations, update handlers, terminal instructions and provider-key forms.
  Scope assertions to creator output, not LICENSE, source comments or engine IDs.
- Visit each launch surface and error/pending state with actual service fixtures.
  Check desktop and narrow navigation, dialogs, reconnect and active-job title
  updates. Record screenshots using the supported browser tooling.
- Follow the real hosted journey while inspecting requested endpoints. No
  customer flow may call a local install/update/terminal/control endpoint.
- Check supplied marks, body/title punctuation, long style names, English and
  Indonesian text, zoom/reflow, visible focus and bright-video controls.
- Keyboard-test file picking, player, chat, approvals, dialogs and download.
  Check labels, field errors, dialog focus/return and significant status
  announcements. Proposed accessibility targets need rendered evidence.
- Verify quota and deletion copy against D-07 and service decisions, including
  zero allowance, policy capacity above one, and the sole-master consequence.
- Preserve local-mode assertions unless that surface intentionally changes.
  `home.py:3289-3290` currently asserts cooked. branding; update it only if the
  corresponding local template is deliberately rebranded. Add hosted-specific
  checks to prevent a future upstream refresh restoring creator-facing cooked.

Done means the inventory has recorded dispositions, controls work, screenshots
are inspected and no hosted user is sent to an upstream donation, terminal or
key-setup flow. A search-and-replace count alone is not acceptance evidence.
