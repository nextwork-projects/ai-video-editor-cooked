---
name: kembar
description: Visual design draft for the hosted video editor.
status: draft
created: 2026-11-19
updated: 2026-11-19
sources:
  - ../../../../brand/README.md
  - ../../../specs/spec-ai-video-editor-cooked/SPEC.md
colors:
  ink: '#071A24'
  white: '#FCFFFF'
  sky: '#0593C6'
  pink: '#D83995'
  pink-ink: '#150008'
  panel: '#102632'
  secondary-text: '#B0C5D1'
  control-outline: '#668392'
typography:
  title:
    fontFamily: 'system-ui, sans-serif'
    fontSize: 24px
    fontWeight: '700'
    lineHeight: '1.25'
  body:
    fontFamily: 'system-ui, sans-serif'
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.5'
  label:
    fontFamily: 'system-ui, sans-serif'
    fontSize: 14px
    fontWeight: '600'
    lineHeight: '1.4'
rounded:
  sm: 6px
  md: 10px
spacing:
  tight: 4px
  inline: 8px
  control: 12px
  panel: 16px
  gutter: 24px
components:
  primary-action:
    background: '{colors.sky}'
    foreground: '{colors.ink}'
    radius: '{rounded.sm}'
  stage-header:
    foreground: '{colors.white}'
    secondaryForeground: '{colors.secondary-text}'
  review-player:
    background: '{colors.ink}'
    radius: '{rounded.md}'
  chat-composer:
    background: '{colors.panel}'
    foreground: '{colors.white}'
    borderColor: '{colors.control-outline}'
    radius: '{rounded.sm}'
  upload-field:
    background: '{colors.panel}'
    borderColor: '{colors.control-outline}'
    radius: '{rounded.sm}'
  style-summary:
    background: '{colors.panel}'
    foreground: '{colors.white}'
    radius: '{rounded.md}'
  status-message:
    foreground: '{colors.white}'
    secondaryForeground: '{colors.secondary-text}'
  confirmation-dialog:
    background: '{colors.panel}'
    foreground: '{colors.white}'
    radius: '{rounded.md}'
---

## Brand & Style

Use the existing kembar mark and wordmark assets. Write `kembar` in body copy and keep the period in the supplied wordmark. Preserve the mark's clear space of half the tile height and its 16 px minimum tile size. Use the raw frames at smaller sizes. Use the dark-surface lockup on Ink. Brand copy is plainspoken and centered on the creator's edit. See the [brand guide](../../../../brand/README.md) for assets and tagline.

[ASSUMPTION: proposed visual direction] Use a dark workspace with the video as its strongest visual element. The dark panel, secondary text, control outline, type scale, spacing, and corner tokens are provisional app values. The five brand colors come from the repository brand guide. No UI library has been selected.

## Colors

- Use `{colors.ink}` for the workspace, `{colors.panel}` for working surfaces, and `{colors.white}` for primary text. Use `{colors.secondary-text}` for supporting copy and timecodes.
- Use `{colors.sky}` for the primary action on dark surfaces, with `{colors.ink}` text. For inline links on `{colors.panel}`, use `{colors.white}` and an underline. Use `{colors.control-outline}` for boundaries that identify interactive controls. Use a Sky focus outline against dark surfaces and a contrasting Ink inner outline on Sky-filled controls.
- Reserve `{colors.pink}` for a single emphasis on a screen, such as the visual distinction between source and edit. Use `{colors.pink-ink}` on pink when text is needed. State labels carry meaning in plain text.
- Target 4.5:1 contrast for normal text and 3:1 for large text, visible control boundaries, and focus indicators against adjacent colors. Recheck every actual state and overlay before release.

## Typography

Use `{typography.title}` for project and page titles, `{typography.body}` for instructions, chat, and transcript, and `{typography.label}` for controls and metadata. Keep the wordmark as an asset. Use tabular figures for timecodes and allow Indonesian and English labels to wrap.

## Layout & Spacing

[ASSUMPTION: proposed composition] At wide widths, keep the review player and the current review or chat alongside each other. Keep the stage label and next action attached to the result being reviewed. At narrow widths, use one column with preview, review content, then actions in reading order. Keep source and reference upload fields visually distinct. Use `{spacing.inline}` within groups, `{spacing.panel}` within panels, and `{spacing.gutter}` between major regions. Choose the layout switch based on content fit in both languages, including zoomed text.

The layout study illustrates the wide and narrow workspace after edit approval. [Review layout study](.working/review-layout.html)

## Elevation & Depth

Use surface tone and outlines for separation. Give the confirmation dialog a backdrop that makes the active decision clear. Keep video controls legible against the brightest frame by placing them on their own surface or using an opaque backing.

## Shapes

Apply `{rounded.sm}` to controls and `{rounded.md}` to contained panels and dialogs. Frame the review player so source footage can retain its aspect ratio and the creator can see the intended 9:16 result during edit review.

## Components

| Component | Visual treatment |
| --- | --- |
| Primary action | Solid Sky with Ink text. Use one per decision group and give the label room to wrap. |
| Stage header | Current stage, result version, and textual status. Group the result and action with clear spacing. |
| Review player | Stable video frame with a separate control rail and legible timecode. The initial source and edited portrait result can use different frame shapes. |
| Chat composer | Visible label, multiline field, and send action. Keep feedback adjacent to the message or action it describes. |
| Upload field | Bordered panel with visible file-selection action, count or size guidance, and inline progress or error. |
| Style summary | Named panel with requested traits and actual reference coverage. Keep the proposal visibly distinguishable from a saved style. |
| Status message | Place state text by the affected control or result. Use location and text to identify errors, pending work, and quota status. |
| Confirmation dialog | Show the action, exact subject, consequence, and secondary cancel action. Keep master confirmation and deletion visually distinct through their headings and labels. |

## Do's and Don'ts

| Do | Avoid |
| --- | --- |
| Use supplied lockups and the brand palette. | Retyped wordmarks, recolored frames, and the tile mark on pink. |
| Keep the current revision and available action visible together. | Multiple competing primary actions or state conveyed through color alone. |
| Give previews, captions, transcripts, and copy room to wrap and scale. | Fixed-height instructions or controls that clip localized text. |
