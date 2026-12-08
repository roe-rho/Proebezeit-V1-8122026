# Product

<!-- impeccable:product-schema 1 -->

> Written from the locked thesis brief (2026-12-08) without an interview: the author asked for no
> redesign questions. Every fact below comes from the brief or the concept doc; inferred items are
> marked *(inferred)*.

## Platform

web

## Stack

Static HTML/CSS/vanilla JS in `frontend/`, served by Flask on 127.0.0.1 with Flask-SocketIO
(threading mode). No build step, no framework, no CDN at runtime (fonts self-hosted).

## Users

- **Thesis author / researcher** — runs extraction and simulation experiments on one laptop, many times.
- **Reviewer** — an HR-like person (in practice the author or a tester) who checks what a CV documents
  and fixes the AI by highlighting; can never type.
- **Supervisor / examiner** — replays results from seeds and reads the seal and audit log.

## Product Purpose

Proebezeit turns a CV into a verified, anonymous work profile and gives that profile a simulated trial
period (Probezeit) in a Kanban team. A local 4B model only points at lines; Python and SQL decide every
value. Success: the same CV always yields the same sealed profile, and the results show where in a team
the documented experience helps the flow most — under stated assumptions.

## Positioning

Click-only human review over line pointers, sealed with SHA-256, then CRN-paired queueing simulation of
team flow. It describes documented experience and fit to a stage; it never predicts job performance.

## Operating Context

One CPU-only laptop (Ryzen 7 3700U, 16 GB), fully offline. AI steps take minutes, simulations seconds to
minutes. Used at a desk, in daylight, in long sessions while writing the thesis *(inferred)*. Results end
up as thesis figures and in a defence.

## Capabilities and Constraints

- Flow: 1 Upload → 2 Review → 3 Industry → 4 Results (rotation table + board playback).
- PDF/PNG/JPG, German and English, ≤ 2,800 words, up to 3 CVs per team test.
- Review actions only (confirm & seal, highlight-to-fix, add entry, change type, reject); no text fields.
- Industries: Manufacturing, Software, Education/Human Ops; 1–6 stages; swarming on/off.
- Export: CSV of any table at any time; PDF "profile & simulation report" per person after the simulation finishes (no name, no CV text, no scores).
- Light mode only. Desktop only (≥ 1280 px) *(inferred: one laptop)*.

## Brand Commitments

- Name **Proebezeit**. Logo: placeholder slot only (SVG/PNG, max 32 px high, top-left); final logo comes
  from Canva later. Do not design a logo.
- "Clean paper": desk/ivory, ink text, plum #6B123C for actions; colour only from marker pens (one per
  role category) and cards.
- Fraunces (headings, big numbers), JetBrains Mono (CV text, data), a clean sans (labels).
- Short labels, minimal subtitle text. Jakob's Law everywhere except the highlighter.

## Evidence on Hand

- `drafts/Proebezeit — Thesis Concept` (PDF), `Proebezeit UI Mockup` (PDF, 5 screens).
- Synthetic fixture `cv_fixture_02` (Alex Muster, 69/30/12 months). No real CVs in the repo, ever.
- All result numbers in mockups are sample values and must be labelled as such.

## Product Principles

1. The model points; Python decides. Nothing on screen is a model-invented value.
2. Show the evidence next to every number (cited lines, rule set, seed).
3. Never judge the person — describe documented months and simulated flow only.
4. Calm over clever: a tool for long, careful sessions.
5. Everything replayable: any result can be reproduced from its seed.

## Accessibility & Inclusion

WCAG 2.2 AA: text ≥ 4.5:1 (also on cork and marker strokes), visible focus, full keyboard use,
`prefers-reduced-motion` respected, state never shown by colour alone (every state has a shape or tag).
