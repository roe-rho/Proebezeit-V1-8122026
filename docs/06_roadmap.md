# 06 — Roadmap, February plan (build by 2027-02-26, submit 2027-04-09)

Start **2026-12-09**. **Project finished 2027-02-26** (code, experiments, evaluation — confirmed by the author).
**Submission 2027-04-09**, six weeks later, for writing.
That is 80 calendar days / 58 weekdays, Christmas included — 8 weeks fewer than the April plan, so the
scope below is cut (DECISION_LOG §11). Dates and CPU budgets computed with `python`.
Per GSD each phase runs `/gsd-discuss-phase → /gsd-plan-phase → /gsd-execute-phase → /gsd-verify-work`.

```mermaid
gantt
  title Proebezeit — February plan
  dateFormat YYYY-MM-DD
  axisFormat %d %b
  section Engine
  P0 Setup              :p0, 2026-12-09, 3d
  P1 Pilot A            :crit, p1, after p0, 5d
  P2 Engine complete    :crit, p2, after p1, 18d
  P3 Experiments        :crit, p3, after p2, 5d
  section CV pipeline
  P4 Data layer         :crit, p4, after p3, 5d
  P5 CV intake          :crit, p5, after p4, 14d
  P6 UI + export        :crit, p6, after p5, 11d
  section Evaluation (overnight runs)
  Synthetic gold set    :g1, 2027-01-04, 10d
  P7 Eval runs + stats  :crit, p7, 2027-02-01, 19d
  Build buffer          :b1, 2027-02-20, 7d
  section Writing
  Chapters as you go    :w0, 2026-12-17, 58d
  Project done          :milestone, m8, 2027-02-26, 0d
  P8 Writing           :crit, p8, 2027-02-27, 28d
  Writing buffer        :p9, 2027-03-27, 14d
  Submission            :milestone, m9, 2027-04-09, 0d
```

## Milestones

| ID | Date | Milestone |
|----|------|-----------|
| M0 | 2026-12-11 | Repo + CI green; supervisor confirms hypotheses H1–H5, H7 and the synthetic-first evaluation |
| M1 | 2026-12-16 | **Pilot A passes** (5/8/11 h, freeze 2, starvation 2/11, D_CFD 24) |
| M2 | 2027-01-03 | Engine validated (M/M/1, Jackson, MVA, Little's Law) + Pilot B |
| M3 | 2027-01-08 | Rotation + sensitivity CSVs and tables from a hand-made profile → **simulation results chapter can be drafted** |
| M4 | 2027-01-13 | Taxonomy DB + index built and hashed; 30 synthetic CVs generated and frozen |
| M5 | 2027-01-27 | Fixture CV seals to the same hash 5× |
| M6 | 2027-02-07 | Upload → Review → Industry → Results → CSV/PDF export without typing |
| M7 | 2027-02-19 | H1–H5, H7 results with CIs; Pilot C hardware numbers |
| M8 | 2027-02-26 | **Project done**: code frozen, all results reproducible from one script |
| M9 | 2027-03-26 | Full thesis draft to supervisor |
| M10 | 2027-04-09 | **Submitted** |

## Critical path

Everything is on it — one person, 66 build days. The two places it breaks:
**P5 CV intake** (OCR, columns, segmentation — the least predictable work) and **P7 CPU time**
(~32 h of model runs, estimate). Mitigations: native PDFs first, OCR only for images; start overnight
runs on 02-01 while finishing the UI; if P5 slips past 01-30, cut the UI (Plan B below), not the evaluation.

## Phases

**M** must · **S** should · **N** nice. Writing happens inside every phase (last line of each).

### P0 — Setup (12-09 → 12-11)
- M git init, CI (ruff, mypy, pytest -m "not requires_local_llm"), project CLAUDE.md, copy PDFs to `drafts/`.
- M e-mail supervisor: hypotheses, synthetic-first evaluation, deadline. Real-CV consent only if the supervisor requires it.
- **Done when:** CI green. **Write:** nothing yet.

### P1 — Pilot A (12-12 → 12-16)
- M 4-column engine (Backlog + 2 stages + Done), downstream pull, freeze holds card + worker, idle-reason codes, D_CFD from t = 0, Little's Law.
- **Done when:** `test_pilot_a.py` passes with exact fractions. **Write:** ch. 5 Simulation design (model description).

### P2 — Engine complete (12-17 → 01-03, includes Christmas)
- M three scenarios (deterministic / lognormal + rework / exponential + blocking), **2 stages per industry**, WIP 1–20, workers 1–12.
- M rework priority, deadlock detection, 4 outcomes, CRN `[card, stage, attempt]`, streaming CSV, downstream swarming (CV workers only).
- M validation: M/M/1, tandem/Jackson, MVA; Pilot B (100 seed pairs).
- **Done when:** reference tests green; 10,000 runs ≤ 1 min. **Write:** ch. 2 Background (Kanban, queueing), ch. 6 validation section.

### P3 — Experiments (01-04 → 01-08)
- M auto-rotation × swarming on/off vs baseline; M sensitivity off/mild/steep; M paired-difference CIs vs MMD.
- ✂ team mode (H6) moved to future work.
- **Done when:** a hand-made `WorkerInputV1` gives rotation tables for 3 industries. **Write:** ch. 7 simulation results (H5, H7) draft.

### P4 — Data layer (01-09 → 01-13)
- M ESCO v1.2.1 import, own tables from seed CSVs, DB hash, e5-small index.
- In the evenings from 01-04: **synthetic gold set** (30 CVs, generator + non-Qwen writer, label check, freeze + hash).
- **Done when:** two rebuilds give the same DB hash; 30 CVs frozen. **Write:** ch. 4 taxonomy section.

### P5 — CV intake (01-14 → 01-27)
- M gate, PyMuPDF + columns, Tesseract for images, normalisation + line numbers, hidden-text flags, segmenter, per-entry pointer calls, verifier, date parser, offsets, matrix, sealer, audit log, cache.
- M baseline arms for H1–H4 behind a flag (whole-CV, free JSON, verbatim copy, verification off) — small: same client, different prompt/schema.
- ESCO: embedding shortlist → **reviewer picks** (no extra Qwen pick call).
- **Done when:** fixture seals to the same hash 5×; injection line never in output. **Write:** ch. 4 pipeline.

### P6 — UI + export (01-28 → 02-07)
- M Upload, Review (highlighter, slips, receipt), Industry (no stage editor), Results table, corkboard playback (CFD + figure list below).
- M Export CSV any time; S PDF report (tables only, no charts).
- **Done when:** fixture runs end-to-end without typing. **Write:** ch. 3 requirements/design, screenshots.

### P7 — Evaluation (02-01 → 02-19; model runs overnight from 02-01)
- M 30 synthetic CVs × 5 repeats for P1, F1, C1 (H1); single runs P2 (H2), P3 on 12 injection fixtures (H3), timing (H4) ≈ 32 CPU-hours.
- M Hungarian scorer, stats, Holm; M Pilot C (RAM, tokens/s, times).
- S up to 10 real consented CVs, single annotator, reported descriptively.
- **Done when:** one script reproduces every number in ch. 6–7. **Write:** ch. 6 method, ch. 7 results.

### Build buffer (02-20 → 02-26)
- Fix what P5–P7 left open; if nothing is open, restore one cut (first choice: up to 10 real CVs, F2).
- **Code freeze 02-26** — after this only bug fixes that change no reported number.

### P8 — Writing (02-27 → 03-26) + writing buffer (03-27 → 04-09)
- M finish ch. 1–9 from the drafts written during each phase, abstract, figures from CSVs, citation check ([U] → [V]).
- M full draft to the supervisor by 03-26; the last 2 weeks are for feedback, proofreading and printing.

## What was cut for February (vs. the April plan)

| Cut | Effect on thesis |
|-----|------------------|
| Team mode, H6 | Future work; H5 + H7 still answer RQ2 |
| Real-CV set 20–30, second annotator, kappa | Synthetic-only main result; real CVs optional + descriptive; stated as limitation |
| Gold set 40–100 → 30 synthetic; H1 repeats 10 → 5 | Wider CIs; still above the minimum for paired tests |
| Qwen ESCO pick | Reviewer picks from the embedding shortlist; fewer AI calls (~30 % faster per CV) |
| Stages 3–6 + stage editor | Data stays in the DB; boards fixed at 2 stages (= the locked 4-column preset) |
| GTX comparison, smaller-model table, Monte Carlo forecast, aging WIP, heat map, keyboard highlighter, PDF charts | Nice-to-haves |
| promptfoo run | Config stays; pytest harness does the same checks |

## Plan B (if P5 ends after 01-30)

Drop the Review highlighter UI to "confirm / reject / pick from dropdown" only, drop playback (keep the
results table and CSV), and protect P7 and P8. **Never cut:** Pilot A, CRN pairing, verifier, seal parity,
privacy wall, pre-registration, the 14-day final block.

## Thesis chapter map

| Chapter | Drafted in |
|---------|-----------|
| 1 Introduction | P8 (March) |
| 2 Background | P2 |
| 3 Requirements & design | P6 |
| 4 Implementation | P4–P5 |
| 5 Simulation design | P1 |
| 6 Evaluation method + engine validation | P2, P7 |
| 7 Results | P3, P7 |
| 8 Discussion & limitations | P8 |
| 9 Conclusion | P8 |
