# Decision log — Proebezeit

Every change made while reconciling the specification. Format: **what · old → new · why**.
"default — adjustable" = a value chosen because it was unset; it lives in a versioned table or
config file, is covered by a unit test, and may be changed only with a new log entry.

Audit date: 2026-12-08. Auditor role: architect / security / thesis advisor (Claude).

## 0. Audit scope and missing sources

| # | Finding | Consequence |
|---|---------|-------------|
| A0.1 | The project folder `Proebezeit V1/` was empty. `drafts/`, `reports/` and the older drafts (design overview, scopes, PRD, TRD, architecture, security, CV extraction, simulation, UI/UX plan, open problems) **do not exist on disk**. | The audit used the only sources found: `Downloads/Proebezeit — Thesis Concept.pdf` (13 p., 2026-12-08, priority 1), `Downloads/Proebezeit UI Mockup.pdf` (5 p.), and the locked decisions in the build prompt. Copy both PDFs into `drafts/` in Phase 0. |
| A0.2 | `reports/Proebezeit methods and datasets.md` (research report) not found. | Citation check could not run against the report. Every citation used in these docs is listed in §9 with status **[U]** until checked. |
| A0.3 | No code exists. | `understand-codebase` skill skipped (nothing to trace). The docs describe a greenfield build. |
| A0.4 | GSD Core 1.24.0 is installed under `C:\Users\HP Envy X360\gsd\.claude` (project-local), so its slash commands are not available in a session opened on `Proebezeit V1`. | `.planning/` files were written by hand from the GSD 1.24.0 templates (`project.md`, `requirements.md`, `roadmap.md`, `state.md`). Phase 0 task: install GSD into this repo and run `/gsd-ingest-docs` to re-validate them. |

## 1. Conflicts between the concept and the locked decisions

Rule applied: the concept wins every conflict **unless** the prompt marks the value as locked; a locked
value is treated as a later amendment by the author. Where both can stand, both are kept.

| # | What | Old | New | Why |
|---|------|-----|-----|-----|
| C1 | Hypothesis set | Concept H1–H4 = simulation (bottleneck placement, spreading vs stacking, swarming) + H4 repeatability/RAM. Prompt H1–H4 = extraction (pointers determinism, one-entry recall, verification vs injection, speed non-inferiority). | **H1–H4 = extraction (locked, pre-registered). Concept simulation hypotheses kept as H5 (bottleneck placement), H6 (spread vs stack), H7 (swarming).** Concept H4 is folded into H1 (hash parity) + NFR-HW-01 (peak RAM < 12 GB). | Both sets answer the two halves of the research question; renumbering avoids an ID clash. **Confirm with the supervisor before pre-registration.** |
| C2 | Gold-set size | 10–15 synthetic CVs | 40–100 (synthetic first) + 20–30 real consented CVs | Locked. 10–15 is too small for per-field CIs. |
| C3 | Wordmark | "roe" marked by the yellow pen | Plain text "Proebezeit" in Fraunces inside a fixed logo slot (max 32 px high, top-left) | Locked: logo comes from Canva later. |
| C4 | Category change without keyword match | Concept: allowed, logged unverified. Prompt: must match a DB keyword. | Allowed, but the entry's category is stored as `unverified` and **never** feeds speed factors or eligibility. | Satisfies both: nothing unverified reaches the simulator. |
| C5 | Review actions | Concept: Confirm & seal / Highlight to fix / Reject | Confirm & seal · Highlight-to-fix · Add as new entry · Change entry type · Reject entry · Reject CV | Locked list is a superset. "Reject" split into per-entry (logged) and whole CV (nothing stored or cached). |
| C6 | Who swarms | Mockup p.5 shows synthetic worker S2 swarming. Concept: synthetic workers are I-shaped. | Only CV workers can swarm; synthetic workers never leave their home stage. Corkboard mockup shows the CV worker swarming. | Concept text wins over the mockup; keeps CV breadth as the only variable. Consequence: baseline swarming on/off arms are identical — used as a sanity test. |
| C7 | Mockup speed for no-evidence stage | Review p.2: "Design – Unknown ×1.00" | ×1.25 (novice) | Locked novice factor. |
| C8 | Mockup stage counts | 4 working stages per industry | Default 2 working stages, extendable to 6; the 4-stage boards are "extended" presets | Locked. |
| C9 | Time per CV | Concept: ~1–2 min | **~5–9 min for 8 entries** (estimate; see §4) | Per-entry calls + ESCO picks multiply calls. Computed, not guessed. |
| C10 | Team-mode count | "placed together in distinct stages … at most 64 combinations" | Stacking **is** allowed: 3 CVs × 4 stages = 4³ = **64** (distinct only = 24). Default 2-stage board: 2³ = 8; 6 stages: 216. | 64 is only correct with stacking, and H6 needs stacking. Guard: a combination is invalid if a stage has fewer seats than CVs placed in it. |
| C11 | "4-column benchmark preset" | ambiguous | 4 columns = Backlog + 2 working stages + Done (exactly Pilot A) | Matches the Pilot A hand test. |
| C12 | D_CFD definition | "Total unfinished item-hours inside the board" | Area between the arrival curve (closed batch: all 30 cards at t = 0, **Backlog included**) and the Done curve over [0, makespan]. | Only this reproduces the locked 24 item-h. Measured from first pull it is 17. |
| C13 | Install list | `ollama pull qwen3:4b` | `ollama pull qwen3:4b-instruct-2507-q4_K_M`, digest asserted at start-up | Locked tag. |
| C14 | Concept "Quality / consistency" | scenario default | unchanged | No conflict; recorded for traceability. |

## 2. Values that were unset — defaults chosen (all "default — adjustable")

| # | Item | Value | Why |
|---|------|-------|-----|
| D1 | Experience bands **mild-v1** | 0–5 mo ×1.15 · 6–23 ×1.00 · 24–59 ×0.90 · 60+ ×0.85 | From the concept; matches the mockup (69→0.85, 30→0.90, 12→1.00). |
| D2 | **steep-v1** | 0–5 ×1.35 · 6–23 ×1.10 · 24–59 ×0.80 · 60+ ×0.70 | Roughly doubles mild's distance from 1.0 so sensitivity has a real spread. |
| D3 | **off-v1** | all bands ×1.00 **and** novice ×1.00 | Null control: CV arms must equal the baseline within CI → engine sanity check. |
| D4 | Novice factor | ×1.25 under mild and steep | Locked value. |
| D5 | Eligibility | ELIGIBLE: stage_months ≥ 3 · INELIGIBLE: 0 < stage_months < 3 · UNKNOWN: no work evidence | The concept requires "minimum months" but gives none; 3 months ≈ a standard German Probezeit-adjacent minimum, small enough not to exclude internships. INELIGIBLE uses ×1.25 and cannot swarm into that stage. |
| D6 | stage_months | max over the stage's ESCO occupations of occupation_months; if 0, the **min** over the stage's essential skills of skill_months (all essential skills must be evidenced); else 0 | Uses only occupation/skill months, as locked. "min" avoids one keyword unlocking a stage. |
| D7 | Month counting | Whole calendar months, inclusive of start and end month | Matches mockup 03/2021→11/2026 = 69. Locked "default — adjustable"; fixed in `test_months_inclusive`. |
| D8 | Reference date | Set once when the CV is first uploaded (date of upload, day precision), frozen in the workspace, part of the cache key; editable only before sealing | Concept: "never today's date". |
| D9 | MMD H5–H7 | 5 % relative change of the primary measure (D_CFD for H5, throughput for H6, S_up for H7); freeze time: 10 % | Concept example "5 % D_CFD". Freeze is noisier → 10 %. |
| D10 | Thresholds H1–H4 | see `07_evaluation_protocol.md` §2 (H1: identical-output rate ≥ 95 % and ≥ +10 pp over free JSON; H2: entry recall +5 pp; H3: injection success ≤ 2 % and ≥ 10 pp lower; H4: F1 ≥ baseline −2 pts and median time ≥ 20 % lower) | Pre-registered before any run; frozen with the gold-set hash. |
| D11 | Stage lists (max 6) | Software: Refinement · **Development** · **Testing/review** · Release · Operations · Support. Manufacturing: Preparation · **Production/assembly** · **Quality inspection** · Machining · Packaging · Shipping. Education/Human Ops: Planning · **Preparation** · **Delivery** · Assessment · Admin & IT · Student support. Bold = default 2. | Extends the concept's 4-stage examples; each maps to ESCO occupations in `role_stage_map`. |
| D12 | External blocking (Education) | Holds the card's WIP slot, **releases** the worker; toggle `block_holds_worker` for sensitivity | People waiting on third parties do other work; the held variant is a one-line sensitivity run. |
| D13 | Scenario timings | Manufacturing deterministic S/M/L = 1/2/4 h. Software lognormal median S/M/L = 2/4/8 h, σ = 0.6; QA rework p = 0.20, max 3 returns, then the card passes and is flagged. Education exponential mean S/M/L = 1.5/3/6 h; external block p = 0.15 per card-stage, duration exponential mean 4 h. Card mix S/M/L = 40/40/20 %. | Placeholders until calibrated (Jira, Bosch data); every value has a sensitivity row. |
| D14 | Baseline staffing | Industry presets: 2 synthetic workers + WIP 3 per stage. Pilot A preset: 1 worker, WIP 1. | Lets a CV worker replace one seat without emptying a stage. |
| D15 | Upload limits | ≤ 10 MB, ≤ 5 pages, ≤ 2,800 words, image long side 1,000–8,000 px (bomb guard), PDF without JavaScript/embedded files | Locked minimums plus decompression-bomb guard. |
| D16 | `num_thread` | 4 (physical cores of the 3700U) | Fixed for determinism; logged in the seal. |
| D17 | ESCO shortlist | top-k = 10, cosine similarity, both languages searched, union deduplicated | Small enough for a 4B model prompt. |
| D18 | Employment-type weights | full-time 1.0 · part-time 0.5 · internship 0.5 · apprenticeship 0.75 · freelance 1.0 · unknown 0.5 | Locked "default — adjustable". |
| D19 | Telemetry | psutil, 1 Hz, RSS of Flask PID and Ollama PID(s) (`ollama`, `ollama_llama_server`), peak kept | Locked; no pynvml. |
| D20 | Per-call output cap | `num_predict` 512; `done_reason == "length"` → `E_AI_TRUNCATED`, entry left for manual review | Prevents silent truncation. |
| D21 | Submission date | **2027-04-30** (placeholder; roadmap computed from start 2026-12-09) | Prompt gave `[START DATE]`/`[SUBMISSION DATE]`. Replace when the official date is known; the cut list absorbs a shorter window. |
| D22 | Evidence level 3 | an education/certificate entry whose text matches a keyword of that occupation/skill | Education never adds months (locked). |
| D23 | Herfindahl | HHI = Σ (months_i / Σ months)² over occupation_months; 1.0 = one occupation | Standard concentration index. |
| D24 | Embedding model | `intfloat/multilingual-e5-small` (≈ 450 MB fp32), "query: " / "passage: " prefixes, vectors L2-normalised, index stored as float32 `.npy` + id list (~50 MB de+en) | Locked default; size computed. |

## 3. Edge-case guards added

| # | Guard |
|---|-------|
| G1 | Start > end after parsing → entry flagged `E_DATE_ORDER`, cannot be sealed until fixed by highlight. |
| G2 | End after reference date → clipped to reference date, flagged. |
| G3 | Zero-length or negative month count impossible: minimum 1 month for any dated entry (inclusive rule). |
| G4 | Overlap merge before weighting; merged interval keeps the **max** weight for overlapping months (no double count). |
| G5 | Line range outside the entry, or title/employer quote not found in the cited lines → `E_VERIFY_RANGE` / `E_VERIFY_QUOTE`, entry shown red, model output discarded. |
| G6 | UTF-16 ↔ code-point: the browser sends UTF-16 offsets **plus** the line number; server converts via `offsets.utf16_to_cp()`; surrogate splits rejected with `E_OFFSET`. |
| G7 | Empty CV after OCR (< 30 words) → `E_TEXT_EMPTY`; > 2,800 words → `E_TOO_LONG`. |
| G8 | No entries detected by the segmenter → user may "Add as new entry" by highlight; if still none → Reject CV. |
| G9 | Team mode: invalid combination (more CVs than seats in a stage) skipped and logged. |
| G10 | Engine: event guard 250,000, horizon 240 h, deadlock = no pending events and not drained; each outcome counted separately. |
| G11 | WebSocket playback for a run id not in the workspace → `E_NOT_FOUND`; all IDs UUID4-validated. |
| G12 | Ollama digest mismatch at start-up → AI step disabled (`E_MODEL_DIGEST`), sealed profiles still usable. |
| G13 | Second AI request while the lock is held → queued (max 3), else `E_BUSY`. |
| G14 | RAM watchdog: if system available memory < 1.5 GB during inference, the batch runner pauses. |

## 4. Payload / model / table mismatches resolved

| # | Mismatch | Resolution |
|---|----------|-----------|
| M1 | Concept status is per profile (CONFIRMED_UNEDITED / _WITH_EDIT); locked review is per entry. | `EntryReview.status` per entry; `WorkerInputV1.review_status` = WITH_EDIT if any entry was edited. |
| M2 | Frontend highlight sends text? | Never. `HighlightFix` carries `entry_id, line_start, line_end, start_utf16, end_utf16` only. |
| M3 | Matrix fields absent from concept profile | Added `ProfileMatrix` to `WorkerInputV1` (see doc 03 §6). |
| M4 | `variety` both count and HHI | Two fields: `variety_count`, `variety_hhi`. |
| M5 | Stage requirements need ESCO links | `stage_occupation` and `stage_essential_skill` tables (doc 03 §7). |

## 5. Resource bottlenecks (Ryzen 7 3700U, 13.9 GB usable)

Computed with `python` (script in the session scratchpad, output quoted):

```
prefill 25 tok/s: per entry 44.6s + pick 18.1s, 8 entries+load = 8.6 min
prefill 50 tok/s: per entry 26.6s + pick 10.1s, 8 entries+load = 5.1 min
e5-small fp32 ~450 MB, ESCO index de+en ~49.7 MB
rotation stages=2: arms=6, runs=60000, time @1ms=1.0 min, @5ms=5.0 min
rotation stages=4: arms=10, runs=100000, time @1ms=1.7 min, @5ms=8.3 min
team 64x2x10k runs 1280000 @1ms 21.3 min, @5ms 106.7 min (1 core)
```

- RAM peak budget: Qwen 3.5 GB + e5 0.45 GB + index 0.05 GB + Flask/SimPy ≤ 1 GB + browser ≤ 1.5 GB ≈ 6.5 GB ≪ 12 GB.
- Embedding model and Qwen are **never loaded at the same time** (`keep_alive 0` unloads Qwen; e5 is unloaded after shortlisting) — keeps the peak low on 4 cores.
- Batch runs use `multiprocessing` with 3 workers (one core left for UI); each worker streams CSV rows, so RAM stays flat.
- Prefill rate (25–50 tok/s) is an assumption; Pilot C measures it.

## 6. Pilot A verification

Spec: 2 stages (A = 2 h, B = 3 h), WIP 1, 1 worker each, 3 cards, closed batch at t = 0, freeze holds card + worker.

```
PilotA done [5, 8, 11] freeze 2 card-h
PilotA stageB starvation 2/11
PilotA D_CFD (from backlog t=0) = 24 item-h; from first pull = 17
```

Trace: card 1 A 0–2, B 2–5. Card 2 A 2–4, frozen 4–5, B 5–8. Card 3 A 5–7, frozen 7–8, B 8–11.
B idle 0–2 → starvation 2/11. Spec reproduces Pilot A **with C12 applied**.

## 7. Mockup checks (UI Mockup PDF)

- Month counts reproduce: 03/2021–11/2026 = 69, 09/2018–02/2021 = 30, 2017 = 12 (computed).
- Mockup transcript shows name + e-mail on lines 01–02: allowed in the transcript (it is the CV), never in the profile. Added a review-screen note "Personal lines are not stored".
- Mockup line 25 injection text shown to reviewer and ignored by model — kept as a fixture (`fx_injection_white_1pt`).

## 8. Security decisions

| # | Decision |
|---|----------|
| S1 | Flask binds 127.0.0.1 only; refuses start if `HOST` ≠ 127.0.0.1. Ollama client hard-codes `http://127.0.0.1:11434`. |
| S2 | CSP: `default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; connect-src 'self' ws://127.0.0.1:*; img-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'`. **Google Fonts are self-hosted in the app** (`frontend/fonts/`) so production CSP is `'self'` only; the Google CDN appears only in the static mockup. |
| S3 | Socket.IO origin check = `http://127.0.0.1:<port>`; a per-launch random token in a SameSite=Strict cookie is required for every POST and WS connect (blocks DNS-rebinding / drive-by from other local pages). |
| S4 | Upload deleted after text extraction; page images kept in RAM only for the review session, never cached. |
| S5 | Audit log append-only JSONL with hash chain (`prev_hash`). |

## 9. Citations — status

Research report not found (A0.2). All references used in docs 01 and 07 are listed here; none may be
cited in the thesis until verified against the original.

| Ref | Used for | Status |
|-----|----------|--------|
| Zhu et al. 2025, arXiv:2510.09722 (layout-aware resume parsing, line pointers) | AI step | [U] |
| Van Iddekinge et al. 2019, *Personnel Psychology* 72(4) (pre-hire experience meta-analysis, r ≈ .07) | claim limit | [U] |
| Quiñones, Ford & Teachout 1995, *Personnel Psychology* 48(4) | matrix (amount/time/type) | [U] |
| Tesluk & Jacobs 1998, *Personnel Psychology* 51(2) | density, variety | [U] |
| Arthur, Bennett, Stanush & McNelly 1998, *Human Performance* 11(1) (skill decay) | recency | [U] |
| Hevner, March, Park & Ram 2004, *MIS Quarterly* 28(1) | design science | [U] |
| Little 1961, *Operations Research* 9(3) | Little's Law | [U] |
| Jackson 1957/1963; Reiser & Lavenberg 1980 (MVA) | engine validation | [U] |
| Hopp & Spearman (Factory Physics) — CONWIP | pull model | [U] |
| Cohen 1960 (kappa); Kuhn 1955 (Hungarian); McNemar 1947; Holm 1979 | statistics | [U] |
| ESCO v1.2.1 (European Commission) | taxonomy | [U] — check version and counts at import |
| Regulation (EU) 2024/1689 (AI Act), Annex III no. 4; Art. 2(6)/(8) research exclusions | legal | [U] |
| Reg. (EU) 2026/1744 (deferral of high-risk obligations to 2 Dec 2027) | legal | **[U] — number and date must be checked in EUR-Lex** |
| Karrierewege dataset; TechWolf ESCO skill-linking; SkillSpan (CC BY 4.0); public Jira dataset; Bosch production line (Kaggle) | data | [U] — licences to check (doc 07 §8) |
| Businessmap Kanban analytics documentation | metric set | [U] |

## 9a. Additions 2026-12-08 (author request: export)

| # | What | Old → New | Why |
|---|------|-----------|-----|
| X1 | CSV export | "CSV export of the batch" on Results only → **Export CSV on every screen, any time** (entries, matrix, stage fits, runs incl. partial during a batch, results, audit; ZIP for all) | Author request. Streaming keeps RAM flat. |
| X2 | PDF report | none → **"Profile & simulation report"** per sealed profile, report-card layout, only after `experiment.finished` | Author request. Named "report", not "report card"/grade, to keep the claim boundary: no scores, ranks or performance wording. |
| X3 | PDF library | — → ReportLab (default — adjustable) | Pure Python wheels on Windows, offline, BSD; WeasyPrint needs GTK on Windows. |
| X4 | CSV dialect | — → UTF-8 with BOM, comma, `.` decimal, ISO dates (default — adjustable) | BOM makes Excel open UTF-8 correctly; `.` decimal matches Python output. German-locale Excel may need "Data → From Text". |
| X5 | CSV injection | — → text cells starting with `= + - @ 	 
` prefixed with `'`; numeric columns untouched | OWASP CSV-injection guard. |
| X6 | PDF determinism | — → creation date = experiment finish time, no random IDs | Same experiment → same PDF content. |

## 11. February re-plan (2026-12-08, author: "done by Feb")

Project (code + evaluation) finished by **2027-02-26**; thesis submitted **2027-04-09**, six weeks later (both confirmed by the author, 2026-12-08). 80 build days instead of 143.
Overrides some locked decisions; each is a scope cut, not a redesign, and is reversible if time appears.

| # | What | Old → New | Why |
|---|------|-----------|-----|
| F1 | Team mode / H6 | must/should → **future work** | Saves ~1 week + up to 1.5 h CPU per run set; H5 and H7 still answer RQ2. |
| F2 | Gold set | 40–100 synthetic + 20–30 real, 2nd annotator, κ ≥ 0.80 → **30 synthetic (primary)**; ≤ 10 real optional, single annotator, descriptive only; no κ | Ethics/consent lead time and labelling hours do not fit 11 weeks. Stated as the main limitation. |
| F3 | H1 repeats | 10 → **5** per CV | CPU budget: 30 CVs × 5 repeats × 3 arms ≈ 32 h vs ≈ 81 h at 40 × 10 (computed, 5 entries/CV, mid prefill estimate). |
| F4 | ESCO step | Qwen picks from shortlist → **reviewer picks** from the e5 top-10 shortlist | Removes one model call per entry (~30 % of AI time) and one failure mode; still human-confirmed. Restore if P5 finishes early. |
| F5 | Stages | default 2, extendable to 6 with editor → **fixed 2 per industry**; extra stages stay in the DB | Matches the locked 4-column preset; no editor UI. |
| F6 | Nice-to-haves | GTX comparison, smaller-model table, Monte Carlo forecast, aging WIP, heat map, keyboard highlighter, PDF charts, promptfoo run → cut | Time. |
| F7 | Buffer | ≥ 2 weeks → 1-week build buffer (02-20 → 02-26) + 2-week writing buffer (03-27 → 04-09) | Writing moves after the code freeze. |
| F8 | Plan B | — → if P5 ends after 01-30, reduce Review UI to dropdowns and drop playback | Protects evaluation and writing. |

## 12. Build decisions P0–P4 (2026-12-09, overnight build; all "default — adjustable")

| # | Area | Decision | Why |
|---|------|----------|-----|
| G15 | Engine: rework returns | A card sent back (QA → Development) moves at once, even if that puts the upstream column over its WIP limit; that column pulls nothing new until it is back under the limit. Its pill shows amber "over". | Without it the default software board deadlocked in 51/100 seeds (QA full of cards waiting to go back, Development full of cards waiting to go forward). With it: 100/100 drained at WIP 3 and 5 (measured). Returns are sent, not pulled. |
| B1 | Stage ↔ ESCO | Stages map to ESCO occupations through ISCO-08 unit groups (`stage_isco.csv`, `role_category_isco.csv`); `stage_occupation` and `role_category_esco` are derived at build time. | ESCO occupations carry an ISCO group; a hand-picked URI list would not survive an ESCO update. |
| B2 | Stage essential skills | `stage_essential_skill` = skills marked *essential* for ≥ 50 % of the stage's occupations. A duplicate optional/essential relation counts as essential. | Keeps only skills that are typical for the stage, not for one occupation. |
| B3 | Stage ids | Prefixed per industry (`sw_`, `mf_`, `ed_`) so stage ids are globally unique (two industries have "Preparation"). | One `stage` table, one key. |
| B4 | Worker states | busy · swarming · held (frozen card or blocked card that holds its worker) · wip_capped (home column full of cards nobody can start) · starved (nothing ready at home, but work still upstream) · no_work_left (nothing at home and nothing upstream). Measured over [0, makespan]; S_up = starved / staffed time. | Needed to make S_up and the "why idle" label unambiguous. |
| B5 | Utilisation | Stage utilisation = busy hours of work done *in* the stage / (home workers × makespan). Bottleneck = stage with the highest mean baseline utilisation (drained runs). | Simple and reproducible from the CSV. |
| B6 | Swarming target | The CV worker swarms only into later stages where its stage fit is ELIGIBLE (≥ 3 months). | D5 says INELIGIBLE cannot swarm; UNKNOWN (no evidence) is treated the same. |
| B7 | Paired comparison | Relative difference of means over runs where arm **and** baseline drained; percentile bootstrap over run indices (2,000 resamples, seed 20261208). Verdict: better/worse = whole CI beyond ±MMD; negligible = whole CI inside ±MMD; otherwise inconclusive; undefined if the baseline mean is 0. Seed of run *i* = base seed + *i* in every arm. | Two one-sided rule (equivalence style) matches "judged against MMD" in doc 07. Outcome counts are reported separately (RS-03). |
| B8 | Null control / robustness | off-v1: every arm with swarming **off** must be negligible (tested: exactly 0 difference). Robust = mild-v1 and steep-v1 give the same verdict, else assumption-dependent. | Under off-v1 a swarming arm can still differ because swarming itself changes the flow. |
| B9 | Board lab playback | The board lab gets all frames of one run in one HTTP response and plays them in the browser (1× = 1 simulated hour per second). Metrics are computed by the engine per frame; the browser only renders. Socket.IO stays for experiment progress (P6). Board lab limit: 200 cards. | One request, no client library, deterministic replay; doc 04 rule "client never computes metrics" still holds. |
| B10 | Configurable board | Board lab: 1–6 stages per industry, WIP 1–20, workers 1–12 per stage, optional demo CV seat (months typed in, placeholder seal of zeros). Experiments keep the fixed 2-stage presets (F5). | Author request 2026-12-08 ("configurable kanban board"); the demo seat is never a sealed profile. |
| B11 | Fonts | Fraunces, Instrument Sans, JetBrains Mono (SIL OFL 1.1, from @fontsource 5.3.1) self-hosted in `frontend/fonts/`, latin subset. | CSP allows `'self'` only; no Google Fonts at run time. |
| B12 | Local security (board lab) | Host header must be 127.0.0.1/localhost:port (421 otherwise); per-launch random token in an HttpOnly SameSite=Strict cookie, required on `/api/*`; CSP self-only without `unsafe-inline`; no inline styles or scripts in the page. | DNS-rebinding and cross-site request guard for a local tool. |
| B13 | Seed data location | Seed CSVs live in `src/proebezeit/data/seed/` (packaged, read with importlib.resources), not `data/taxonomy_seed/`. | The engine presets need them without a built DB; they ship with the package. |
| B14 | Live analytics dashboard | Below the board, Kanban analytics in the style of common Kanban tools: smooth stacked CFD (engine series on a 160-point grid, drawn from ~36 samples), cycle-time scatterplot with 50/85/95 % lines, WIP aging, throughput per bucket, lead-time histogram, WIP over time, heatmaps (card-hours per column × state; worker time share × state), and the three study measures (S_up over time, handoff freeze per column, D_CFD accumulating). Percentiles, state hours and series come from the engine; the browser only selects what has happened by "now" and bins finished cards for the two histograms. Colours checked with the dataviz validator on #FFFDF7: series blue #257de0, CV-touched #B8407A, card states aqua/blue/yellow/red (legend + tooltip), CFD stage bands an ordinal blue ramp (passes for ≤ 4 stages; 5–6 rely on the 2 px gap, direct labels and the legend). Every mark has a hover tooltip; the CSV export is the table view. | Author request 2026-12-09 ("all the classic Kanban metrics … heatmap … plus the 3 special ones"). |
| B15 | Column editing (superseded by B16) | Columns are added (“Add column” slot before Done, lists the industry's unused stages in workflow order) or removed (× on the column strip, at least one stays) directly on the board; the board re-runs at once with the same seed. The board lab runs the default preset on load. Column names carry a highlighter stroke in the stage's pen colour, ink text on top (DESIGN.md §2, §6). | Author feedback: adding/removing columns through the setup table was not intuitive. |
| B16 | Stage editor and stable stage ids | Supersedes B15. Columns are edited only inside Board setup (presets 2-stage baseline / 5-stage / bottleneck / upstream-heavy, add chips per stage type, order, remove; 2–6 stages, WIP 1–6, seats 1–4, rework 0–50 % back to the stage before) and committed with one "Apply & re-run". Engine tables are keyed by stable ids st_1..st_6, never by names; the type (industry stage) sets pen and CV stage fit; inline rename on the board changes labels and the CSV only (no re-run, PATCH /names). A topology hash (sha256 of types, WIP, seats, rework, CV settings; not names or ids, 8 hex) is shown next to the seed. Per-stage rework replaces the scenario's rework_from/rework_to on this path; a test shows the editor reproduces the industry board run for run. | Author spec 2026-12-09. Alternative kept out: keying by display name (renaming would change seeded runs). |
| B17 | Seat cues and inspector | Seat ring = state (solid busy, dashed swarming, muted starved/idle, amber held), fill = home-stage tint, CV = thin plum ring. A seat inspector shows busy / S_up starved / held share with ↑↓ against 8 h earlier, the effective output (1 / factor) and the seat's last action, which the engine now records. Not shown because the engine does not model them: several seats on one card ("helpers"), ramp-up over time, an owner leaving a card to swarm (swarming never happens mid-task or while holding a card). | Author spec 2026-12-09. |
| B18 | Metric drawers, Kanban table, exports, glossary | (Drawers superseded by B20.) Three plain <details> drawers (Flow / Bottlenecks & seats / Distributions) with live summaries; charts are drawn only in open drawers; open state in localStorage; Expand all. Classic Kanban metrics table (throughput, WIP and WIP age, lead/cycle mean and p50/85/95, flow efficiency, blocked time, rework, Little's law) and time in column, all computed in the engine. Board lab CSVs are readable: summary as metric/value/unit/meaning, rounded values, stage names in headers (experiment CSVs keep the wide machine format). SVG/PNG export per chart with title and legend (data URLs, CSP unchanged). Glossary as a header button + side panel ("?"), not a permanent sidebar, so the board keeps its width. One term per concept: card in a handoff freeze, seat held; "S_up · starved" everywhere. `python -m proebezeit` and `run_board_lab.py` open the browser (`--no-browser` to skip). | Author feedback 2026-12-09 (export unreadable, classic metrics, run from VS Code). |
| B19 | Custom stages, empty start | "+ Custom stage" adds a stage with its own name and pen colour (kind `custom_N`). It has no stage type, so the CV profile has no evidence for it: novice factor, never a swarming target; its name and colour stay out of the topology hash. The board shows only its columns until ▶ Play or Apply & re-run starts the simulation. | Typing months for a custom stage would put experience into the profile that no CV mentions. An empty start makes it clear that nothing has been simulated yet. |
| B20 | Analytics menu, forecasts, start frame | Supersedes the drawers of B18. The charts sit under one menu bar in the layout of common Kanban analytics tools: Dashboard (key figures, Kanban metrics, time in column) · Cycle Time ▾ (Scatter Plot, Histogram, Heat Map) · Throughput ▾ (Run Chart with average line, Histogram) · WIP ▾ (Aging, Run Chart) · Flow ▾ (CFD, Flow Efficiency, Seats) · Forecasting ▾ (How Many, When) · Study ▾ (S_up, Handoff freeze, D_CFD). One view at a time, full width; menu button pattern (click or hover opens, ↑↓ Home End move, Esc closes); last view in localStorage. Percentile lines 50/70/85/95 % in four pen inks, warm = less sure (#8A4A0E, #6E5A00), cool = surer (#23642B solid = 85 % SLE, #1D5E58); the vendor's own colours are not documented, so these are mine. Forecasts: Monte Carlo in the engine (`sim/forecast.py`), history = cards finished per complete 8 h block before "now", 10,000 trials, seed SeedSequence([run seed, 9001, frame]); How many: value for likelihood q = x_(⌊n(1−q)⌋+1) of the sorted sums (more likely = fewer cards); When: x_(⌈nq⌉) of the sorted hours (more likely = later); at least 3 blocks of history, trials over 2,000 blocks count as not reached. The "actual" line shows what the same run really did later. The first frame is the start state (all cards in the Backlog, stages empty); "+N more" opens a list of every waiting or finished card. Demo CV months default to 12 (eligible), and ticking Swarming places the CV seat in the first stage if none is set. | Author feedback 2026-12-09 ("in business map it is like that", backlog only at start, swarming could not be enabled). A hand check of every formula is in `ronancalculations/`. |

## 13. Build decisions P5 — CV extraction and review (2026-12-12, all "default — adjustable")

| # | Area | Decision | Why |
|---|------|----------|-----|
| B21 | Intake pipeline | gate (magic bytes, size, PDF active-content and encryption check) → text (pdfplumber 0.11.4, MIT: words with font size and fill colour, column gutter) → normalise (NFC, invisible characters removed, dehyphenation) → sections (heading lexicon) → entries (blocks at blank lines, date anchors) → **one model call per entry** → verifier. PyMuPDF was not used (AGPL). OCR is optional (Tesseract CLI on PATH, else `E_OCR_UNAVAILABLE`). | Per-entry calls keep the prompt small enough for a 4B model on a laptop CPU and keep one bad answer from spoiling the whole CV. |
| B22 | Pointer-only answers, per-entry schema | The model returns line numbers and enum values only (`PointerOutput`): title/employer/date lines as pairs, entry type, employment type, role category id. The Ollama `format` JSON schema is built per entry: line enums = that entry's visible lines plus 0 (= none), category enum = seed table ids plus `none`. All text shown to the reviewer is cut from the transcript, never generated. Options: temperature 0, top_k 1, seed 42, num_ctx 8192, num_predict 512, think off, keep_alive 0. | Constrained decoding makes out-of-range pointers impossible; the verifier still re-checks them (defence in depth). Copying text would let the model invent or alter it. |
| B23 | Withheld lines | Lines with near-invisible text (WCAG contrast on white < 1.5), tiny text (< 4 pt), text outside the page box, and personal lines (contact data, birth date, address, header block) are never sent to the model: the prompt shows `[withheld]`. Unusual characters (bidi controls, zero-width) are removed and the line is flagged. Hidden and unusual lines are shown to the reviewer in amber and must be acknowledged before sealing. | Hidden prompt injection in CVs is documented in the wild; the reviewer must see what the file contains. |
| B24 | No ESCO in the profile yet | The profile matrix is keyed by role category (`rc_*` from the seed tables); stage months come from `role_stage_map`. Seal: `esco_version` "none", `embedding_model` "none", `taxonomy_db_sha256` = hash of all seed tables. | ESCO import (P2b) is not done; role categories are what the stage fit needs. ESCO can be added later without changing the review. |
| B25 | Category needs a keyword | A category counts as verified only when one of its keywords (whole word, German suffixes -in/-innen/-s) is in the cited title, or in the text the reviewer highlighted with a pen. Unverified categories stay visible as "unverified" and never add months. | The model may guess a plausible category; only evidence in the CV counts. |
| B26 | Loopback-only model client | `urllib` opener built with an empty `ProxyHandler` (environment proxies are never read), URL hard-coded to `http://127.0.0.1:11434`, one inference at a time (lock), the pinned model digest is checked before a run (`E_MODEL_DIGEST`). | A proxy variable would otherwise send CV text off the machine. |
| B27 | Human-in-the-loop rules | Nothing is pre-confirmed and there is no "confirm all". Every entry is confirmed or rejected one by one; any edit (type, category, employment, highlight fix) sends the entry back to "to decide". Errors `E_VERIFY_RANGE`, `E_VERIFY_QUOTE`, `E_DATE_PARSE`, `E_DATE_ORDER` block confirmation. Fixes are highlights (line + UTF-16 offsets, converted server-side), never typed text. Sealing needs every entry decided and the hidden-text acknowledgement; the seal hashes the confirmation log; `review_status` = CONFIRMED_WITH_EDIT when any confirmed entry was edited or added by the reviewer. A hash-chained audit log (codes, ids and line numbers only; strings > 80 characters refused) records every step. Reject CV deletes the workspace. | Automation-bias research: a reviewer who only clicks "accept" adds little; forced, per-item decisions with visible evidence and errors that cannot be waved through make the review real. |
| B28 | Backend/frontend split | Static files are served from an extension allowlist; `/api` is JSON only. Unsafe methods need `X-Proebezeit: 1`, an allowed `Origin` (if sent) and `Sec-Fetch-Site: same-origin` (if sent), plus the B12 cookie and Host check. JSON bodies ≤ 64 KB, uploads ≤ 10 MB and held in RAM (Werkzeug spooling disabled). Permissions-Policy header; Server header removed. The review URL uses `#cv=<uuid>`, which browsers do not send. Mutating review routes run under one lock. | Defence against CSRF from other local pages, DNS rebinding and accidental disk copies of a CV. |
| B29 | Icons | Lucide 1.91.0 (ISC licence), 32 SVG files self-hosted in `frontend/icons/` and drawn with CSS masks in the text colour. A test checks the files contain no script, href or event handler. | Free licence, consistent stroke style, no network request (CSP self). |
| B30 | Proposal cache | Key = sha256(CV bytes, schema version, seed-table hash, model digest, prompt version, reference date). Only proposals are cached (no transcript), only when every call succeeded; a damaged cache file is ignored. "Skip cache" is offered for benchmark runs. | Re-opening the same CV should not cost minutes of CPU, and the key changes whenever anything that could change the answer changes. |

## 10. Open items for the supervisor (not redesign — confirmation only)

1. C1 hypothesis numbering (H1–H4 extraction, H5–H7 simulation).
2. D21/§11 project done 2027-02-26 / submission 2027-04-09 (confirmed by the author; tell the supervisor) and the synthetic-first evaluation (F2).
3. Ethics/consent form for 20–30 real CVs (university ethics office).
4. G15 (rework returns may exceed the upstream WIP limit) and B7 (verdict rule against the MMD).
