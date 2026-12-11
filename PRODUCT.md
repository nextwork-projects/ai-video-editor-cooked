# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Static HTML/CSS with small vanilla-JS enhancements, no build step, no framework, no server. Deployed as a Cloudflare Worker serving `site/` at `https://kembar.web.id`. (Confirmed with the user for the redesign.)

## Users

Solo talking-head creators who post weekly and already pay for editing tools. They record one long take on a phone or camera, speak English or Indonesian, and want a finished edit without a timeline. The site speaks to them in their own language: English at `/`, Indonesian at `/id/`.

## Product Purpose

kembar turns one long talking-head take into a finished edit. It removes retakes and dead air, cuts to the word, captions one word at a time, and puts the real page, card or counter on screen at the word that names it. It learns a style from 3–6 edits the creator likes and applies that style to their take. The marketing site exists to earn early-access signups; success is a confirmed waitlist email from a creator who understood the product before signing up.

## Positioning

It edits in a measured style, not a copied one: it reads abstract traits (pace, caption rhythm, card placement, zoom behavior) from reference videos and never uses their clips, voice, music or branding. Every automatic choice has an off switch, and every stage (cut, cards, render) is approved by the creator before it happens.

## Operating Context

- The page is static, bilingual (EN at `/`, ID at `/id/`), and hosted on Cloudflare at `kembar.web.id`.
- Early access only: no price is shown and there is no checkout, so the page must not promise either, nor a date.
- The waitlist posts to Buttondown (`https://buttondown.com/api/emails/embed-subscribe/bryyzxm`) with UTM tagging; a form that silently loses signups is worse than one visibly off.
- Repo rule: the production landing page belongs to `Bryyzxm/kembar-site`; `site/` here is the copy this repo carries.
- The page is a product page, not a repository page: no open-source, licence, terminal or coding-agent copy belongs on it.

## Capabilities and Constraints

- Static HTML/CSS/JS only; no build step, no framework, no server.
- Both locales must stay complete and linkable; `/id/` never redirects.
- The hero video autoplays muted and loops, so a pause control is mandatory; under `prefers-reduced-motion` it never starts.
- Proof imagery must be real frames from a real edit; nothing stock, mocked or generated.
- Claims about early access, privacy of the email, language support and the editing behavior are product decisions: they may be reworded but not weakened or invented.

## Brand Commitments

The name `kembar` (lowercase, with its period in prose: "kembar."), the existing lockups and mark in `brand/` and `site/assets/`, and the voice: plain, specific, short sentences, no hype, no exclamation marks. The current palette and type are the incumbent visual world, documented in `site/README.md`; they are evidence for the redesign, not a binding constraint the user confirmed.

Standing preference (2026-12-07): the landing page follows the category-standard SaaS marketing form, played straight, at the craft level of Raycast, Arc Browser and Opus Clip. The brand palette (Sky Blue, Hot Pink as accent only, Ink, White) and the lockups stay the identity.

## Evidence on Hand

- Real hero video and poster: `site/assets/hero.mp4`, `hero.jpg` (12.7 s of a real edit, 640×1138).
- Real before/after frame strips: `site/assets/proof-before.jpg`, `proof-after.jpg` (+ `-sm` variants).
- Real card stills: `site/assets/card-page.jpg`, `card-motion.jpg`, `card-counter.jpg`.
- All frames come from one real edit at `/Users/bryyzxm/video_edit/edits/video-20261115-110838-2`; regeneration commands are in `site/README.md`.
- Brand assets: `brand/` (README with rules), copied into `site/assets/`.
- No testimonials, customer logos, benchmarks or pricing exist. Future work must not fabricate them.

## Product Principles

1. Show the edit, not a promise: every claim on the page is backed by a frame from a real cut.
2. Honest about status: early access in small groups, no invented dates, prices or counts.
3. Approval before automation: the creator sees and approves the cut, the cards and the render.
4. Style, never imitation: abstract traits only; no copied clips, voice or branding.
5. Same product in both languages, not a translation afterthought.

## Accessibility & Inclusion

Keyboard reachable with a skip link, visible focus, meaningful alt text on every image, a pause control for the autoplaying hero, and full `prefers-reduced-motion` respect.
