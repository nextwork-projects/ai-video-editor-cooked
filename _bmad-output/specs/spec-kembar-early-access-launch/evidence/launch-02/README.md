# LAUNCH-02 local foundation and Kembar shell: browser evidence

Date: 2026-11-22. Local only: loopback `http://127.0.0.1:8899`, development environment, SQLite in a
temporary state directory that was deleted after the run. No cloud, provider, payment, deployment,
customer media or real account was used. Addresses were `@example.invalid` test addresses.

Driver: the Playwright MCP browser (Chromium 157, macOS). Every screenshot in `screens/` was captured
during this run; the full numbers and observations are in [browser-report.json](browser-report.json).

## What was exercised

| Step | Observed |
| --- | --- |
| Open `/access` | Kembar lockup and favicon render; one labelled email field; no console messages |
| Request a sign-in link | Status says a link is on its way and names its expiry; the API returned no token |
| Open the emailed link in a new tab | Token verified, session cookie set, redirect to `/work` |
| Pending account | "Your access is pending", the service guidance, no project action offered |
| Operator test grant | One grant recorded; reload shows the empty Saved-work state with `0 of 1` allowances |
| Start a project | Lands on `/work/<id>`; stage Setup, footage "Not attached yet", honest build notice |
| Saved work, occupied | Project card, `1 of 1`, capacity guidance, Open and Delete actions |
| Delete dialog | Names the project and states the consequence; Cancel focused; Escape closes and returns focus to the trigger |
| Delete project | Success message, empty state returns, projects `0 of 1`, final renders still `0 of 1` |
| References | Analysis banner says not connected; 3 synthetic files chosen (4.6 MB total), listed with sizes; trait text |
| Coverage table | "3 of 3–6 / Ready", "Written / Ready", "Analysis / Not connected / Blocked", "Style proposal / Blocked" |
| Narrow width, 390 px | No horizontal overflow (`scrollWidth == innerWidth` on `/references` and `/work`) |
| Keyboard | Tab order: skip link, brand, Saved work, References, Sign out, email, send; focus ring 3 px Sky |
| Sign out | Redirect to `/access`, nav removed, `/work` redirects back to `/access` |
| Server restart | New link verified into `/work`; the grant and empty project collection persisted (`accounts` 1, `grants` 1, `sessions` 0 after sign-out) |

Network on a loaded `/work`: document, `app.css`, brand SVG, `app.js`, `GET /api/session`,
`GET /api/work`: all same origin, no third party. The server log contains method and path only; a
search for `token` in it returns zero lines.

## Screenshots

| File | Shows |
| --- | --- |
| `access-wide.png` | Sign-in page, 1280 px; captured before any address was typed |
| `work-pending-wide.png` | Pending-access state after verification, before the grant |
| `work-empty-wide.png` | Empty Saved work with both allowances and the start action |
| `project-wide.png` | One saved project: started, stage, footage not attached, build notice |
| `work-occupied-wide.png` | Occupied Saved work at capacity with the delete action |
| `delete-dialog-wide.png` | Deletion dialog with subject, consequence and Cancel/Delete |
| `references-selected-wide.png` | Three reference files, sizes, trait instructions, actual coverage |
| `work-occupied-narrow.png` | 390 px Saved work, no horizontal overflow |
| `references-narrow.png` | 390 px reference page, stacked panels and coverage table |
| `work-deleted-narrow.png` | Post-deletion success message and restored empty state |

## What this does not prove

The reference page is a **selection check only**. Reference intake, uploaded-reference validation and
analysis are LAUNCH-06 and are not connected; no trait was analysed and no style exists. Footage
upload, cut/style/master and download are later packages. Mail delivery is the local outbox; the
landing waitlist, payment activation, retention/erasure, TLS, multi-process/durable production storage
and production deployment remain open. `ready` from `/api/readiness` describes this local foundation
only; production startup is refused.

The three reference files were zero-filled synthetic files of known sizes, used only to check the
client-side count and size display. They were never uploaded: the page has no upload call, and the
files were deleted with the run directory. No screenshot shows a sign-in token or a mailbox address.
