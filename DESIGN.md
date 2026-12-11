---
name: kembar.
description: Landing page for kembar, the talking-head video editor.
colors:
  paper: "#fafaf9"
  paper-soft: "#f3f2ef"
  panel: "#ffffff"
  ink: "#0c0a09"
  ink-soft: "#1c1917"
  body: "#44403c"
  muted: "#57534e"
  quiet: "#6b655c"
  line: "#e7e5e4"
  line-strong: "#d6d3d1"
  sky: "#0593c6"
  sky-deep: "#045e7e"
  pink: "#d83995"
  pink-ink: "#150008"
  on-ink: "#fcffff"
  alert: "#b3261e"
  alert-soft: "#fdf1f0"
  alert-line: "#ecc9c4"
  selection: "#f9cfe5"
typography:
  display:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(3rem, 7.5vw, 6rem)"
    fontWeight: 830
    lineHeight: 0.98
    letterSpacing: "-0.03em"
    fontVariation: "'wdth' 110"
  headline:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(2rem, 4.2vw, 3.4rem)"
    fontWeight: 830
    lineHeight: 1.02
    letterSpacing: "-0.03em"
  title:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "20px"
    fontWeight: 830
    lineHeight: 1.15
    letterSpacing: "-0.015em"
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "ui-monospace, SF Mono, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "11px"
    fontWeight: 400
    letterSpacing: "0.08em"
  app-page:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(30px, 3.6vw, 42px)"
    fontWeight: 830
    lineHeight: 1.05
    letterSpacing: "-0.03em"
  app-heading:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "22px"
    fontWeight: 830
    lineHeight: 1.05
    letterSpacing: "-0.03em"
  app-title:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 830
    lineHeight: 1.05
    letterSpacing: "-0.015em"
  app-figure:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "32px"
    fontWeight: 830
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  app-label:
    fontFamily: "ui-monospace, SF Mono, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "11px"
    fontWeight: 400
    letterSpacing: "0.08em"
  app-copy:
    fontFamily: "-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.55
rounded:
  sm: 3px
  md: 8px
  lg: 12px
  xl: 16px
  card: 18px
  panel: 26px
  pill: 999px
spacing:
  xs: 8px
  sm: 16px
  md: 24px
  lg: 40px
  xl: 64px
  section: clamp(64px, 8vw, 112px)
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-ink}"
    rounded: "{rounded.pill}"
    padding: "0 26px"
    height: 50px
  button-primary-hover:
    backgroundColor: "#000000"
  button-small:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-ink}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: 38px
  button-light:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0 26px"
    height: 50px
  button-ghost:
    backgroundColor: transparent
    textColor: "{colors.on-ink}"
    rounded: "{rounded.pill}"
    padding: "0 26px"
    height: 50px
  chip-take:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "5px 11px"
  chip-edit:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.pill}"
    padding: "5px 11px"
  chip-pink:
    backgroundColor: "{colors.pink}"
    textColor: "{colors.pink-ink}"
    rounded: "{rounded.pill}"
    padding: "5px 11px"
  input-email:
    backgroundColor: "rgba(252, 255, 255, 0.07)"
    textColor: "{colors.on-ink}"
    rounded: "{rounded.pill}"
    padding: "0 18px"
    height: 52px
  nav-link:
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    padding: "8px 12px"
  app-button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-ink}"
    rounded: "{rounded.pill}"
    padding: "10px 18px"
    height: 44px
  app-button-secondary:
    backgroundColor: transparent
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "10px 18px"
    height: 44px
  app-nav-link:
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    padding: "8px 12px"
  app-field:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
    height: 44px
---

# Design System: kembar.

## Overview

**Creative North Star: "The Studio Wall"**

The landing page is a wall in a working studio: frames pinned at their real size, captions under them, a timeline running along one edge. Everything is flat paper and ink, and the only "material" is the media itself: real stills sit in black film frames, and the interface around them stays quiet, precise and untextured so the frames carry the color.

It is light by scene, not by category: a creator reads this at a desk or on a phone in daylight, next to the editor window, which is itself a warm-white paper UI. The page therefore shares the app's ground, not a marketing-only dark stage. Density is moderate: statement-scale type, generous white space, hairline apparatus, and one proof band that runs full width.

The voice in type is a heavy, tight grotesque for statements, a plain system sans for reading, and monospace only for measurements, states and timecodes. One hot pink appears per screen, and only as "the edit": the highlighted word in the headline, the edit chip in the comparison.

The hosted app shell is the same wall seen from the desk. It keeps the paper ground and ink apparatus, pins video in ink frames, reads stage, state and allowance in mono, and spends its one hot pink on the edit's stage marker. Nothing in the app goes dark to look like a creator tool: the work stays in daylight, in the same room as the landing.

**Key Characteristics:**
- Paper ground, ink text, sky-blue links.
- Real media in black frames; no stock, no mockups.
- Hairline rules and mono apparatus, never decorative borders.
- Pill controls at 50 px, panels at 26 px, media at 16–18 px.
- One authored interaction: the take/edit comparison, plus the playhead rail.
- App sheets are white paper on hairlines; no dark chrome anywhere.
- The pipeline, its states and its allowances are mono; the edit is the only pink.

## Colors

A near-neutral paper field, one dense ink, and two accents with strict jobs.

### Primary
- **Sky Signal** (`#0593c6`): structural accents, the live dot, focus rings, links on dark, check marks. For small text on paper use **Deep Sky** (`#045e7e`), which clears 4.5:1 at 6.6:1.
- **Deep Sky** (`#045e7e`): link and interactive text on paper, the caret.

### Secondary
- **Hot Pink** (`#d83995`): the "edit" half of the story: the highlighted word, the edit chip. Never a surface, never small text on paper (3.9:1). Its text partner is **Pink Ink** (`#150008`, 5.2:1 on pink).

### Neutral
- **Warm Paper** (`#fafaf9`): the page ground, shared with the editor window.
- **Soft Paper** (`#f3f2ef`): the proof band's recessed ground.
- **Panel White** (`#ffffff`): strips and cards that hold media.
- **Studio Ink** (`#0c0a09`): text, the band, film frames, filled buttons.
- **Reading Brown** (`#44403c`): body copy at 9.4:1.
- **Quiet Grey** (`#6b655c`): mono labels at 5.8:1.
- **Hairline** (`#e7e5e4`) and **Strong Hairline** (`#d6d3d1`): rules, strip borders, ticks.

### Semantic (app shell)
- **Alert Red** (`#b3261e`): error and blocked text, invalid field borders, destructive outlines; 6.3:1 on paper.
- **Alert Wash** (`#fdf1f0`) and **Alert Line** (`#ecc9c4`): the error status surface and its border. A functional state, never decoration.
- **Selection Tint** (`#f9cfe5`): browser text selection, paired with Pink Ink. It is a browser surface, not a surface of the page.

### Named Rules
**The One Pink Rule.** Hot pink appears once per screen and only to mean "the edit". If two pinks share a viewport, one of them is wrong.

**The Frame Rule.** Every real still sits inside a flat ink frame. Nothing photographic floats on paper unframed.

**The Alert Is Not Pink Rule.** Error and blocked states use Alert Red. Hot pink stays reserved for the edit; a red error is a state, not a second edit.

## Typography

**Display Font:** Archivo variable (with Helvetica Neue, Arial)
**Body Font:** System sans (`-apple-system`, Segoe UI, Roboto, Helvetica)
**Label/Mono Font:** System monospace (SF Mono, Menlo, Consolas)

**Character:** A tight, wide-set grotesque states the claim like a title card; the app's own sans does the reading; mono is the editing apparatus, never decoration.

### Hierarchy
- **Display** (830, `clamp(3rem, 7.5vw, 6rem)`, 0.98): the hero statement only, `wdth` 110, tracking −0.03em, balanced across two lines.
- **Headline** (830, `clamp(2rem, 4.2vw, 3.4rem)`, 1.02): section openings, max 22ch.
- **Title** (830, 20px, 1.15): frame captions and list items.
- **Body** (400, 17px, 1.6): reading copy, max 62ch; 15.5px inside dense lists.
- **Label** (400, 11px, 0.08em, uppercase): timecodes, states, tags; tabular numerals always.

### App shell (Operate)
The hosted app uses a fixed product ramp rather than the landing's display scale: page title `clamp(30px, 3.6vw, 42px)` Archivo 830; section heading 22px; subheading 17px; project row 18px; allowance figure 32px; facts and transcript 15px; body 16px; controls and meta 14px; field notes 13px; mono labels 11–12px. Nothing below the page title is fluid.

### Named Rules
**The Mono Has a Job Rule.** Monospace is for measurement and state (timecodes, "raw"/"approved", early-access status). A sentence is never set in mono.

## Layout

A 1120 px container with 24 px gutters (18 px under 720 px). The header is a three-zone sticky bar (brand, centred nav, actions) that drops the nav under 960 px and the language link under 720 px.

The hero is a centred statement (max 15ch headline, 62ch lede) over a two-column media shelf: the 9:16 player at 0.78 fr with its timeline rail, the two proof strips at 1.22 fr stacked with mono heads. Below 960 px the shelf becomes one column with the player capped at 360 px. Sections are separated by a single rhythm: `clamp(64px, 8vw, 112px)` of vertical space, more above a heading than below it.

The outputs are a 12-column asymmetric set: the lead frame spans 7, the second 4 columns offset down, the third 4 columns shifted in. The "what we do differently" block is a two-column split (heading left, a hairline list right) that stacks under 960 px. The waitlist is an ink panel at 26 px radius inside the container.

### App shell
The hosted shell is a 1120 px column with 24 px gutters (16 px under 720 px) on the same paper. The header is a paper bar: ink lockup left, nav pills right; sticky above 720 px, static and two rows below. The project pipeline is one column of white sheets: facts rail, setup, cut review, edit preview. Only the edit preview (900 px, 0.82/1.18) and the reference page (900 px, 1.35/1) split into two columns. Controls are 44 px tall; inline transcript buttons are 30 px. The allowance rail is two columns from 720 px.

## Elevation & Depth

Flat by default. Depth is tonal (paper, soft paper, white panel, ink band) and structural (hairlines, frames), not shadowed. Two functional shadows exist, both small and offset: the pause control over video and the compare grip, each `0 2px 12px rgba(0,0,0,.28)` at most. No decorative glows, no gradient washes.

The app shell is flat like the wall: hairlines and white sheets carry structure. The only shadow is the delete dialog (`0 18px 50px rgba(12, 10, 9, 0.24)`), which floats over the page and earns its offset.

### Named Rules
**The Shadow Earns Its Offset Rule.** A shadow appears only on a control that floats over media. A zero-offset halo is never depth.

## Shapes

Controls are full pills (999 px). Media and panels are soft rectangles: strips 16 px, frames 18 px, ink panels 26 px, inner video 12 px. Chips are pills with a 6 px square marker; the compare handle is a 42 px circle. Rules are 1 px hairlines; the facts rail and step tops use 1.5 px ink. Nothing is chamfered, blobby or hand-wobbled.

The app reuses that language at working density: sheets and dialogs at 12 px, notices and empty states at 10 px, inputs and selects at 6 px, buttons and badges as full pills, video in an 8 px ink frame with a 10 px inner radius, and stage markers as squares with no radius.

## Components

### Buttons
- **Shape:** full pill (999 px), 50 px tall, 26 px side padding.
- **Primary:** ink fill, paper text, 15 px semibold. Hover darkens to black and lifts 1 px; active returns.
- **Small:** 38 px tall, 16 px padding, used in the header.
- **Light:** paper fill, ink text, for use on the ink panel.
- **Ghost:** transparent with a 28% paper border, for the secondary action on ink.

### Chips
- **Style:** pill, 5 px 11 px, 12 px semibold, with a 6 px square marker.
- **Variants:** take = paper with an ink border; edit = ink fill with paper text; pink = the edit on the proof band, once.

### Cards / Frames
- **Corner Style:** 18 px frame, 11 px inner image.
- **Background:** ink frame, no border.
- **Shadow Strategy:** none; the frame is the boundary.
- **Internal Padding:** 8 px.

### Inputs / Fields
- **Style:** pill, 52 px, 7% paper on ink, 18% paper border, paper text.
- **Focus:** a 2 px sky ring with 3 px offset.
- **Error:** the sibling status line turns `#fca5a5`; the field keeps its border until corrected.

### Navigation
- **Style:** sticky paper bar, 68 px minimum, hairline bottom. Links are 14.5 px medium muted in pills that tint on hover; the language link and a small ink CTA sit at the far edge.

### Timeline Rail (signature)
- **Style:** a 24 px hit area under the hero video: a 2 px hairline track with 11 px ticks (an SVG tile, not a gradient), an ink fill, and a 10 px ink playhead ringed in paper. Timecodes in tabular mono at both ends. It is a real slider: pointer drag seeks, arrow keys step 0.5 s, shift-arrow 2 s, Home/End jump, Space toggles playback.

### App Navigation
- **Style:** paper bar with a 1 px hairline bottom; ink lockup at 146×38 (122×32 under 720 px). Links are 14 px muted pills; the current page takes a soft-paper fill and ink text. Sign out is a 36 px outline pill.
- **Behavior:** sticky above 720 px; static and two rows below.

### Allowance Ledger
- **Style:** a hairline ledger, not a card grid: 1 px ink top rule, hairline separators, two columns from 720 px. Labels are 11 px mono uppercase in Quiet Grey; the figure is 32 px Archivo 830 with tabular numerals; the note is 13 px muted.

### Project Row
- **Style:** a list row on hairlines; 18 px Archivo title; mono uppercase meta for stage and footage; an ink "Open project" pill and an Alert-Red outline Delete pill.

### Pipeline Sheet and Stage Strip
- **Style:** white sheet at 12 px with a hairline border and 24 px padding (16 px under 720 px). The edit stage strip is soft paper with a 1 px hairline and a 6 px hot-pink square: the one pink on the screen.

### Ink Media Frame
- **Style:** video sits in an 8 px Studio Ink frame at 10 px radius. The cut player is capped at 420 px wide; the 9:16 edit player at 340 px (324 px on a phone). Captions ride inside the frame.

### Transcript
- **Style:** 15 px reading text on hairline-separated lines; removed words are struck and quiet; restore and seek controls are 30 px outline pills; seek timecodes are mono tabular.

### Conversation Turns
- **Style:** one turn per hairline row; the creator's request is 14 px semibold ink, the reply 14 px muted. The composer is a 6 px field with a consent checkbox and an ink submit pill.

### Coverage Table
- **Style:** full-width hairline table; mono uppercase 11 px headers in Quiet Grey; 14 px cells; state in mono 11 px. Caption above, note below.

### Status and Alert
- **Style:** plain 14 px body text by default. `ok` is Deep Sky; `error` and `blocked` are Alert Red on Alert Wash with an Alert Line border at 6 px radius. Never pink.

### Dialog
- **Style:** white sheet at 12 px, 1 px ink border, 24 px padding, 45% ink backdrop, offset shadow. Used only for the destructive delete confirmation.

### Motion (signature)
One authored sequence at the hero, then quiet continuity. On load the statement, lede, actions and status settle in order; the media shelf develops into place (player first, proof strips staggered); and the highlighted word's pink wipes in after the headline lands. As sections enter view, headings and ledes settle and lists stagger by 45–90 ms; each target reveals once and is unobserved. Feedback stays small: buttons lift 1 px and press to 0.985, an output frame scales its image 1.5% on hover (the frame itself never moves), the rail head grows on hover, the compare grip grows while dragging, and the FAQ's plus rotates 45° as its answer fades in. Durations run 150–700 ms on `cubic-bezier(0.16, 1, 0.3, 1)`; only transform, opacity and the one background-size wipe animate. With reduced motion nothing is hidden and no entrance plays.

**The One Sequence Rule.** The hero earns the choreography; every other reveal is continuity, not spectacle.

## Do's and Don'ts

### Do:
- **Do** keep pink to one appearance per screen, and only as "the edit".
- **Do** put every real still in an ink frame and keep the interface flat around it.
- **Do** use mono only for timecodes, states and measurements, always with tabular numerals.
- **Do** give every interactive element a visible focus ring (`2px #0593c6`, 3 px offset).
- **Do** keep body measure at 62ch and section headings at 22ch.
- **Do** keep every workflow button on the authored ink pill, whether or not it carries a class.
- **Do** pin media in ink frames and leave the interface around it flat.
- **Do** set stage, state, timecode and allowance in mono with tabular numerals.
- **Do** theme browser surfaces (selection, caret, scrollbars) from the palette.

### Don't:
- **Don't** add eyebrows or kickers above headings; the heading carries itself.
- **Don't** use hot pink for small text on paper (3.9:1) or for any surface.
- **Don't** add glows, gradient text, glass or decorative shadows.
- **Don't** make three equal feature cards; the outputs stay asymmetric.
- **Don't** use stock or generated frames as proof; only real frames from a real edit.
- **Don't** use hot pink for errors or blocked states; that is Alert Red.
- **Don't** leave a control on the browser's default surface.
- **Don't** let a `display` rule override `[hidden]`.
- **Don't** square a focused pill.
