# 04 — UI design system and screen specs

Tokens live in `/DESIGN.md` (single source); this document specifies screens. Product context:
`/PRODUCT.md`. Static reference: `design/board-corkboard.html`.

## 1. Tokens (summary — values in DESIGN.md)

| Group | Tokens |
|-------|--------|
| Surfaces | `--desk #F6F1E6`, `--paper #FFFDF7`, `--cork #C9AE88` (+ CSS texture), `--tape` |
| Ink | `--ink #1E1B18`, `--ink-muted #5A5048` (never on cork), `--line #E2DACB` |
| Action | `--plum #6B123C`, `--plum-press #520D2E`, focus = 2 px plum outline |
| Pens | dev · qa · ops · design · edu · mfg — stroke + pen-ink pairs, contrast computed |
| States | `--amber-tag/--amber-ink` (freeze, held), `--cv-ring` green, `--syn-ring` grey, `--stamp` |
| Type | Fraunces (display), JetBrains Mono (CV text, data), Instrument Sans (labels); min 11 px |
| Motion | 120 / 180 ms, ease-out; card slide ≤ 200 ms; reduced-motion → 0 ms |

## 2. Shell (all screens)

- Header 56 px: **logo slot** top-left (fixed 32 px high, max 160 px wide; placeholder = "Proebezeit"
  in Fraunces 600 22 px; the Canva SVG/PNG replaces the `<span>` only) · step tabs "1 · Upload … 4 ·
  Results" (`aria-current="step"`) · status chip · **Export CSV** button far right (standard download placement; menu: this screen's tables or "All (ZIP)"; disabled with tooltip "Nothing to export yet" when empty).
- Content max-width 1440 px, 24 px gutters. Desktop only (≥ 1280 px).
- Shortcuts: Esc closes dialog/drawer/highlight, Enter activates focused primary action,
  Ctrl+K opens the sealed-profile picker, ←/→ steps playback when the board has focus, Space play/pause.

## 3. Screen 1 — Upload

Layout: two columns (2 : 1). Left: a sheet of paper "on the desk" = drop zone (dashed ink border
inside the sheet, 1 px), heading "Drop a CV here", buttons **Browse files** (secondary) and paste hint;
below, the file list with the 5-step progress chain (File check → Read text → Cache → Local AI → Review;
✓ drawn SVG check, ◌ spinner replaced by a static ring + elapsed time — no spinning animation for
minutes-long jobs; ✕ with error text). Right: **Sealed profiles** list (mono worker IDs, roles,
seal date, "unedited"/"1 span edit"), each row a button → Industry.
Options under the drop zone: "Try a sample CV", "Skip cache (benchmark run)".
Empty state: "No sealed profiles yet." Error state: inline per file, plain words + code in mono.

## 4. Screen 2 — Review

Three regions: transcript (left, 55 %), job slips (right, 45 %), receipt (right column, below slips,
or a right rail ≥ 1440 px).

- **Notebook transcript**: ruled lines 24 px, margin line, 3 punch holes, line numbers in mono in the
  margin. Toggle **Transcript / Page scan / Split** (segmented control, standard).
  Flagged lines: hidden text gets a dashed amber underline + margin tag "hidden text — shown to you,
  ignored by the model"; self-descriptions get "self-description, not evidence"; personal lines get
  "not stored".
- **Pens bar** above the transcript: one pen per role category (DESIGN.md §2). Choosing a pen then
  dragging over text draws a marker stroke.
- **Highlighter (the one non-standard interaction)**. Reason the standard pattern does not work: a text
  field would let the reviewer type information the CV does not contain; a plain text selection gives no
  category. The marker metaphor maps "select text" + "pick category" into one gesture and keeps the
  output an offset into the real CV. Mouse: drag; keyboard: Shift+arrows extend a selection, then
  1–6 picks a pen. After a stroke, a small paper popover offers: **Use for card N** (fix field) ·
  **Add as new job** · **Cancel**. Server responds with the re-parsed slip; if the category keyword is
  missing, the slip shows "category unverified — not used for speed".
- **Taped slips** (one per entry): pen colour chip + category, title (Fraunces 16), dates → months in
  mono ("03/2021 → 11/2026 · 69 months · ongoing"), cited lines "◀ lines 05–08" (click scrolls and
  pulses the stroke once), three checks with drawn SVG ticks, ESCO occupation dropdown (shortlist + none),
  entry-type dropdown, **Confirm** / **Reject entry**. Year-only notice in amber tag.
- **Receipt** "What the simulator will receive": per stage of the suggested industry — stage, months,
  status, speed (×0.85); matrix block: per occupation months · recency · evidence dots ●●●○ ·
  corroboration · variety (count + HHI); greyed **Unverified** block (self-ratings, claims, unverified
  categories). Rule set line "mild-v1 · below 1 = faster". **NOT YET SEALED** stamp until sealed, then
  "SEALED · sha256 3f9a…c21e".
- Footer actions (standard placement, right-aligned): **Reject CV** (text button, confirm dialog) ·
  **Confirm & seal profile** (plum primary; disabled while any slip has an error code).

## 5. Screen 3 — Industry

Confirmed roles as pen-coloured chips at top. Three industry sheets side by side (not a card grid of
icons — each sheet is a small table): name (Fraunces), match label (strong / weak · what-if / no match),
"Evidence coverage k of n stages", table stage · status · speed. Checkbox top-right of each sheet.
Stage editor (expand "Edit stages"): list with drag handles, add from the industry's list up to 6.
Run bar (bottom, sticky): Runs per placement (Preview 1,000 / Full 10,000) · Swarming: on and off ·
Rule set (off / mild / steep, multi) · arms count · estimated time · **Start simulation**. Note line:
"No evidence = novice factor ×1.25, flagged on every result."

## 6. Screen 4 — Results

1. Headline sentence (Fraunces 28): "Strongest flow effect: QA in Software, swarming on" + three
   numbers inline with CIs (not metric cards): D_CFD −18 % (±1.2), lead p85 −14 % (±0.9), freeze
   swarm on vs off −41 %.
2. Rotation table per industry (sticky header, mono tabular figures, signed values, CI column, inline
   diverging bar for D_CFD centred on 0; bottleneck row labelled "(bottleneck)"); last column
   **Playback ▸**. Outcome counts per arm under each table.
3. Team-mode table (when used).
4. Board playback (§7), opened in place under the table.
5. Footer: "Simulated under stated assumptions · not a judgement of the person."
6. **Download report (PDF)** — secondary button beside the headline, one per sealed profile; disabled
   with "Available when the simulation has finished" until `experiment.finished`.

## 7. Board — calm corkboard (playback)

| Element | Spec |
|---------|------|
| Surface | `--cork-texture` (CSS radial-gradient speckle on `--cork`, no image files), inset 1 px edge + soft inner shadow; the only gradient in the app |
| Columns | Backlog · 1–6 stages · Done; equal width; separated by space and a faint dashed `--string` line — no column boxes |
| Header strip | paper strip pinned at top (one neutral pin), stage name in its pen-ink colour (Fraunces 600 15 px), WIP pill "3 / 4" mono; pill gets an ink border when full |
| Worker row | under the strip: 32 px paper discs with 2 px ring — green = CV, grey = synthetic, dotted green = CV swarming (shown in the column it helps), amber fill + "held" tag = held by freeze. Synthetic workers never swarm (DECISION_LOG C6) |
| Card | white index card, 2 px radius, one pushpin (plum = card touched by a CV worker, neutral otherwise), rotation from a fixed list −0.6/0.5/−0.3/0.8°, `--shadow-paper`. Content: `#ID`, size S/M/L, title (2 lines max), ONE state line |
| State visuals | freeze = amber tag with drawn pause icon + hours · rework = outlined tag with drawn return arrow + attempt · expedite = plum corner fold (top-right triangle) · swarming helper = dotted mini avatar ring in the state line |
| Overflow | max 4 visible cards per column, then a paper chip "+N more" (opens the drawer list) |
| Drawer | click a card → right side drawer 360 px: size, stage, state, held worker, attempt, lead so far, CRN draw index [card, stage, attempt]; Esc closes; focus returns to the card |
| Control bar | above the board, slim (44 px): reset · play/pause (plum) · step · speed 1× / 5× / 20× (segmented) · legend · hour clock "hour 18.5 / 240" right |
| Motion | card slide ≤ 200 ms transform only; no walking; reduced-motion → instant |
| Calm rules | one accent (plum) at a time; colour from pens only on strips; no gradients except cork; metrics **below** the board (CFD with hatched D_CFD area + a figure list: throughput, avg WIP, flow efficiency, freeze, S_up, D_CFD) |
| Data source | `playback.frame` WS events; client renders, never computes metrics |
| Contrast | every label sits on paper (ink on paper ≥ 15:1; pen-ink on paper ≥ 6.6:1); text directly on cork only in `--ink` (8.08:1) |

## 8. Anti-slop review (impeccable detector + no-slop-ui)

Run on `design/board-corkboard.html`, 2026-12-08. Fixed: 10 px avatar/tag text → 11 px; board top inset;
Inter → Instrument Sans; non-cork gradient on the expedite fold → clip-path triangle; pill "+N more" and
uppercase letter-spaced "sample" badge → plain 2 px chips; drawer shadow 24 px → 16 px blur.
Kept on purpose (brief-locked): Fraunces + ivory desk ("overused-font", "cream-palette" warnings),
serif/sans mix. Remaining "nested cards" and avatar padding warnings are detector false positives
(figure list inside one sheet; 32 px disc with a two-letter label).

## 9. Logo placeholder slot

See DESIGN.md §9. Acceptance: swapping the `<span>` for `<img height="32">` changes no other element's
position (verified by a Playwright screenshot diff in Phase 6).

## 10. PDF report — "report card" style

A4 portrait, 2–4 pages, built server-side with ReportLab, same type and pens as the app (no cork, no
photos, no name). It describes documented experience and simulated flow — **no grades, scores, ranks or
"performance" wording**.

| Page | Content |
|------|---------|
| 1 · Profile | Header: logo slot + "Profile & simulation report" + worker id, seal hash (short), reference date, review status. Receipt block: per ESCO occupation months · recency · evidence dots ●●●○ · corroboration; variety (count + HHI); greyed "Unverified" block. Stage-fit table per industry: status + speed factor + rule set |
| 2 · Simulation | Per industry: rotation table (stage · evidence · Δ throughput · Δ lead p85 · Δ S_up · freeze · Δ D_CFD ± 95 % CI), bottleneck marked, swarming on/off side by side; small D_CFD diverging bar chart; outcome counts |
| 3 · Assumptions | Scenario parameters, experience rule bands, novice factor, runs per arm, base seed, model digest, ESCO version, taxonomy hash, weak-fit flags, sensitivity summary (robust / assumption-dependent) |
| Footer (every page) | "Simulated under stated assumptions · not a judgement of the person." · page n/N · experiment id |

Accent: plum only for the title rule and section numbers of tables; pens only on stage names.
