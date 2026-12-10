---
version: 1
slug: "hosted-web-static-app-css"
primary_target: "hosted/web/static/app.css"
related_targets: ["hosted/web/layout.html","hosted/web/pages/access.html","hosted/web/pages/work.html","hosted/web/pages/project.html","hosted/web/pages/references.html","hosted/web/static/app.js","hosted/api/http.py"]
---

# hosted web shell

Mode: Operate. The signed-in early-access workspace: access, saved work, one project's editor pipeline, references.

## Audience and job

Solo talking-head creators in early access, on a laptop or phone, often mid-task. They need to know where one project stands, what is approved, what is not, and what to do next without reading the whole page. This is a working surface, not a pitch.

## Constraints

Layout follows the hosted shell already in the upstream repo: one shared layout, four pages, the same element IDs, flows, copy and API contracts. The visual world must match the landing's Studio Wall palette. No external URLs, no inline styles or scripts. The UI is bilingual EN/ID (owner-pinned 2026-12-09): the server renders English, the client translates chrome and static copy through data-i18n keys, the sidebar EN|ID segmented control persists the choice, and the browser language picks the first visit. Server and API messages stay English; when Indonesian is chosen the client translates the displayed server copy (SERVER_ID/ts in app.js, applied to every API payload) and every dynamic string through t(). Detailed cooked trace (2026-12-09): the sidebar is brand row with collapse toggle, an ink New button, counted nav rows, a spacer, then sign-out plus the square theme button; under 1100px or collapsed it becomes the 80px icon rail. Home cards carry a status line and a bottom stage bar; empty states are dashed drop boxes that start the flow; section headers pair the title with one small action. The review editor adds a numbered stage stepper (current ink, done green) and full-width approve actions that turn into a green-outlined Approved state. Kembar adapts each of these to its own contracts: New project creates through the same allowance API, the drop box creates then uploads, counts come from the work and styles APIs, the stepper reads the project stage, and saved styles render as initials tiles because no stills exist for them.

## Chosen direction

The Studio Wall inside the editor's own app shell (owner-pinned 2026-12-09): the labelled sidebar, soft card grid and ink buttons of the local editor window, recoloured with the landing palette. Memorable moment: saved work reads like the editor's home — allowance cards on top, project cards with ink film frames and a pinned full-width Open button — while the editor pipeline keeps mono stage labels and media in ink frames.

## Direction contract

THESIS: The app is the studio desk behind the landing's wall, wearing the editor window's shell: a 232px labelled sidebar, soft cards and ink buttons, recoloured in paper, ink and hairlines with media pinned in black frames. It refuses the plain document page: every screen is a working surface with the same sidebar, cards and controls, and every state is written in plain language.

OWN-WORLD: Sidebar #F7F7F6 (night #161413) with icon rows and a theme toggle; warm paper #FAFAF9 ground (night #100E0E); white #FFFFFF panels (night #161413) and soft cards #F2F1EF (night #1E1C1C); ink #0C0A09 type and filled ink buttons at 10px radius, full-width inside cards. Hairlines #E7E5E4 and rings #D6D3D1. Sky #0593C6 for links, focus and status structure (night #56C8F0); deep sky #045E7E for small sky text on paper; hot pink #D83995 exactly once per screen, only as the edit's marker. Archivo variable for page titles and figures; system sans for reading; mono uppercase for stage, state, timecodes and allowances. Media in ink frames; dashed dropzones for file choice; the theme follows the operating system until the sidebar toggle chooses.

STORY: A creator signs in, reads their allowance and saved projects, opens one project, follows setup to cut to edit, reviews the real preview and transcript, approves exactly what is shown, and leaves knowing what is approved, what is pending and what is not saved.

FIRST VIEWPORT: Ink-framed sidebar at left with the kembar lockup and theme toggle, icon rows for Saved work and References, Sign out pinned at the bottom. The main column opens on the title in Archivo, a one-line lede, then two soft allowance cards; Start a project is an ink button above the project card grid, no decorative hero.

FORM: extension of the established Studio Wall world inside the hosted shell; seed: none (pinned) "sesuai warna dengan palet yang anda di landing" with the upstream shell layout.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.
