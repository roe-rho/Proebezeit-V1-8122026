# DESIGN — "Clean paper"

A light business tool that feels like a desk with paper, not a dashboard. Paper objects (notebook page,
taped slips, receipt, index cards) sit on a desk; on the board the desk becomes a quiet corkboard.
Colour comes only from marker pens and the single plum action colour.

Contrast values below were computed (WCAG 2.x relative luminance, `python`), not estimated.

## 1. Colour tokens

```css
:root {
  /* surfaces */
  --desk:        #F6F1E6;  /* ivory desk, app background */
  --paper:       #FFFDF7;  /* sheets, cards, header strips */
  --paper-rule:  #D9E3EE;  /* notebook ruled lines */
  --paper-margin:#E8B4B8;  /* notebook margin line (decorative, no text on it) */
  --cork:        #C9AE88;  /* corkboard base */
  --cork-deep:   #BFA27A;  /* cork speckle */
  --tape:        rgba(236, 228, 200, .72);

  /* ink */
  --ink:         #1E1B18;  /* 8.08:1 on cork, ≥ 15:1 on paper */
  --ink-muted:   #5A5048;  /* 7.72:1 on paper — NEVER on cork (3.7:1) */
  --line:        #E2DACB;  /* hairlines on paper */

  /* action */
  --plum:        #6B123C;  /* primary action; 11.62:1 on paper; white on plum 11.82:1 */
  --plum-press:  #520D2E;
  --focus:       #6B123C;  /* 2 px outline, 2 px offset */

  /* states (each also has a shape) */
  --amber-tag:   #FBE3B0;  --amber-ink: #7A4B00;  /* freeze / held — 5.9:1 */
  /* card size badge, one ink scale (ordered, so no hue): S paper, M #E6DCC9 (ink 12.6:1),
     L --ink-muted with paper text (7.7:1); border #C9BFAE */
  --cv-ring:     #2E7D32;  /* CV worker ring (on a paper disc) */
  --syn-ring:    #8A837C;  /* synthetic worker ring */
  --stamp:       #A3123A;  /* "NOT YET SEALED" stamp, rotated −4° */
}
```

## 2. Marker pens (one per role category; stages inherit their category's pen)

| Token | Category | Stroke (behind ink text) | Pen ink (text on paper) | ink-on-stroke | pen-ink on paper |
|-------|----------|--------------------------|-------------------------|---------------|------------------|
| `--pen-dev` | Development | `#A9CFF2` | `#1F4F86` | 10.52 | 8.19 |
| `--pen-qa` | QA & Testing | `#A8E0A0` | `#23642B` | 11.29 | 7.05 |
| `--pen-ops` | Operations / IT | `#F7C08A` | `#8A4A0E` | 10.50 | 6.73 |
| `--pen-design` | Design | `#F3B3CF` | `#8C2453` | 9.93 | 8.28 |
| `--pen-edu` | Education | `#F5E06A` | `#6E5A00` | 12.86 | 6.61 |
| `--pen-mfg` | Production / Inspection | `#9EDBD3` | `#1D5E58` | 11.04 | 7.39 |

Rules: text over a stroke is always `--ink`; pen-ink is used only for stage names on paper strips and
category labels. A seventh category reuses a pen with a dashed stroke pattern rather than a new hue.

## 3. Type

| Token | Family | Use |
|-------|--------|-----|
| `--font-display` | Fraunces (opsz 9–144, 400/600) | H1–H3, big numbers, logo placeholder text |
| `--font-mono` | JetBrains Mono (400/500) | CV transcript, line numbers, IDs, data tables, hour clock |
| `--font-sans` | Instrument Sans (400/500/600) | labels, buttons, pills, table headers |

Minimum functional text size: 11 px (avatars, pills, tags). Scale (rem, 16 px root): 0.75 · 0.8125 · 0.875 · 1 · 1.25 · 1.5 · 2 · 2.75. Numbers in tables use
`font-variant-numeric: tabular-nums`. Body measure ≤ 70ch. Headings `text-wrap: balance`.
Fonts are self-hosted in `frontend/fonts/` (the static mockup alone links Google Fonts).

## 4. Space, shape, depth

- Spacing scale (px): 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64.
- Radii: paper 2 px (paper has nearly square corners); pills 999 px; buttons 4 px.
- Shadows (always offset + blur, never zero-blur blocks):
  `--shadow-paper: 0 1px 1px rgba(40,30,20,.08), 0 2px 6px rgba(40,30,20,.10);`
  `--shadow-lift:  0 2px 2px rgba(40,30,20,.10), 0 8px 18px rgba(40,30,20,.14);`
- Rotation: paper objects ±0.4–1°, never more than 1°.

## 5. Motion

- `--dur-fast: 120ms; --dur-card: 180ms; --ease-out: cubic-bezier(.16,1,.3,1);`
- Card moves between columns ≤ 200 ms; no walking animation; no idle animation.
- `@media (prefers-reduced-motion: reduce)` → all durations 0 ms; playback jumps frame to frame.

## 6. Signature objects

| Object | Where | Construction |
|--------|-------|--------------|
| Notebook page | Review transcript | `--paper`, ruled lines via `repeating-linear-gradient` at 24 px, margin line, 3 punch holes (desk-coloured circles with inset shadow) |
| Highlighter stroke | Review | SVG path with uneven edges, `mix-blend-mode: multiply`, −0.6° tilt, overlap darkens naturally |
| Taped slip | Review job cards | paper + two translucent tape pieces, rotation ±0.6° |
| Receipt | Review / profile | narrow paper, zig-zag bottom edge (`clip-path`), mono figures, dotted leaders, evidence dots ●●●○ |
| Stamp | Receipt | "NOT YET SEALED", Fraunces 600 caps, `--stamp`, 2 px border, −4°, 85 % opacity |
| Report card (PDF) | Results export | A4 paper, receipt block + tables, pen-ink stage names, plum title rule, footer disclaimer on every page (doc 04 §10) |
| Index card | Board | white paper, one pushpin, ±1° |
| Corkboard | Board | CSS-only texture (see §7) |

## 7. Corkboard tokens (board, step 4)

```css
--cork-texture:
  radial-gradient(circle at 20% 30%, rgba(120,85,50,.10) 0 1px, transparent 1.5px) 0 0 / 7px 7px,
  radial-gradient(circle at 70% 60%, rgba(255,240,215,.12) 0 1px, transparent 1.5px) 0 0 / 11px 11px,
  radial-gradient(circle at 40% 80%, rgba(90,60,35,.08) 0 1px, transparent 2px) 0 0 / 13px 13px,
  linear-gradient(var(--cork), var(--cork));
--pin-cv: #6B123C;        /* plum pin = card linked to a CV worker */
--pin-neutral: #8A837C;   /* neutral pin */
--string: rgba(60,40,20,.28);  /* faint column separator */
--board-max-visible: 4;   /* then "+N more" */
```

Only the cork has gradients. Labels on cork always sit on a paper chip (ink on paper) — the cork itself
never carries text except `--ink` at ≥ 8:1.

## 8. Components (Jakob's Law)

- Header: logo slot (fixed 32 px high, `max-width: 160px`) top-left; step tabs centred-left; status chip right.
- Primary button: plum fill, white label; secondary: paper with ink border; destructive: ink text with
  underline, confirm dialog. Enter submits, Esc closes dialogs, Ctrl+K opens profile search.
- Tables: header row sans 600, rows mono tabular, sticky header.
- Dialogs: native `<dialog>`, focus trapped, Esc closes.

## 9. Logo slot

```html
<a class="logo-slot" href="/" aria-label="Proebezeit home">
  <!-- replace this span with <img src="/brand/logo.svg" alt="Proebezeit" height="32"> -->
  <span class="logo-text">Proebezeit</span>
</a>
```
`.logo-slot { display:flex; align-items:center; height:32px; max-width:160px; }` — the slot size is fixed,
so the Canva logo drops in without layout change.

## 10. Do / don't

- Do: one accent colour visible at a time on the board; metrics below the board; sample values labelled.
- Don't: dark mode, gradients outside the cork, glass, hard offset shadows, emoji icons, eyebrows above
  headings, hero-metric cards, wording that implies performance prediction.
