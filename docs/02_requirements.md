# 02 — Requirements (PRD + TRD)

> **P5 as built (2026-12-12):** the CV intake follows `DECISION_LOG.md` §13 (B21–B30) — per-entry pointer schema, withheld lines, no ESCO yet (role categories), optional OCR, loopback-only client, HITL rules, backend/frontend split. Where this document differs, the decision log wins.

Priority: **must** / **should** / **nice**. IDs are reused in `.planning/REQUIREMENTS.md` and the roadmap.

---

# Part A — Product requirements (PRD)

## A1. Users

| User | Goal | Context |
|------|------|---------|
| **Thesis author / researcher** (primary) | Run extraction and simulation experiments, export results | Same laptop, offline, repeated runs |
| **Reviewer** (HR-like role, played by the author or a tester) | Check what a CV documents, fix the AI by highlighting, seal | Needs to trust every number; cannot type |
| **Supervisor / examiner** | Replay any result from its seed, inspect the audit log | Reads results and the seal |
| **CV owner** (consenting participant) | Data handled minimally and deleted on time | Never uses the tool |

## A2. Main flow

`1 Upload → 2 Review → 3 Industry → 4 Results (rotation table + board playback)`

Header on every screen: logo slot (top-left) · step tabs 1–4 · status chip (model + "offline").
Tabs after the current step are disabled until their preconditions hold.

## A3. Screen requirements and acceptance criteria

### Screen 1 — Upload

| ID | Requirement | Prio |
|----|-------------|------|
| UP-01 | Drop zone, "Browse files" button and Ctrl+V paste of an image | must |
| UP-02 | Gate errors are shown inline next to the file with the error code text (e.g. "Image too small · 820 px, needs 1000") | must |
| UP-03 | Progress chain: File check → Read text → Cache → Local AI → Review, each with ✓ / ◌ / ✕ | must |
| UP-04 | Sealed-profiles list (reuse without the AI): worker id, confirmed roles, seal date, edited/unedited | must |
| UP-05 | Up to 3 CVs per team test | must |
| UP-06 | "Try a sample CV" (synthetic fixture) | should |
| UP-07 | "Skip cache (benchmark run)" checkbox | should |
| UP-08 | Estimated time shown from the last measured run, not a constant | nice |

**Acceptance:** a spoofed `.pdf` (PE header) is rejected with `E_FILE_TYPE` and nothing is written to
`workspaces/`; a 1,200 px PNG passes; a cache hit skips the AI chip and goes to Review in < 2 s;
Esc closes any dialog; Enter on a focused button activates it.

### Screen 2 — Review (human in the loop)

| ID | Requirement | Prio |
|----|-------------|------|
| RV-01 | Left: numbered transcript (JetBrains Mono, ruled notebook) with hidden/white/tiny text visible and flagged; toggle to page scan | must |
| RV-02 | Right: one taped job slip per entry: category pen, title, dates → months, cited lines, three checks (lines exist · dates parsed · category in ESCO) | must |
| RV-03 | Actions only: Confirm & seal · Highlight-to-fix · Add as new entry · Change entry type · Reject entry · Reject CV. **No text input anywhere.** | must |
| RV-04 | Highlight sends offsets only; server slices, re-parses dates, re-verifies; category change via dropdown must match a DB keyword in the highlight, else the category is stored `unverified` | must |
| RV-05 | Receipt preview: matrix per stage (months, recency, evidence dots 0–3, corroboration, variety) + unverified block greyed; "NOT YET SEALED" stamp until sealed | must |
| RV-06 | Year-only date notice "rule applied, please confirm" | must |
| RV-07 | ESCO occupation for each entry: reviewer picks from the embedding top-10 shortlist (dropdown) or "none" (Feb plan F4) | must |
| RV-08 | Keyboard: ↑/↓ moves between slips, Enter confirms the focused slip, Esc cancels a highlight | should |
| RV-09 | Lines that look personal (name, e-mail, address) get a "not stored" marker | should |

**Acceptance:** the mockup fixture (`cv_fixture_02`) shows 3 job slips with 69/30/12 months and an
education line marked "not counted"; the injection line 25 is visible, flagged, and absent from every
model output; a highlight across a surrogate pair is rejected with `E_OFFSET`; sealing produces the
same SHA-256 on two machines for the same confirmation log.

### Screen 3 — Industry

| ID | Requirement | Prio |
|----|-------------|------|
| IN-01 | One card per industry with suggestion strength (strong / weak · what-if / no match), evidence coverage "k of n stages", per-stage status and speed factor | must |
| IN-02 | User ticks any industries; weak fit flagged in audit log and on every result | must |
| IN-03 | Stage editor (add up to 6 stages) | ✂ cut (Feb plan F5) |
| IN-04 | Runs per placement: Preview 1,000 / Full 10,000; swarming on and off; rule off/mild/steep | must |
| IN-05 | Arms count and estimated wall time from the last benchmark | should |
| IN-06 | Team mode | ✂ future work (F1) |

**Acceptance:** for the fixture, Software shows "3 of 4 stages" on the extended preset and
"2 of 2" on the default; starting a run with zero industries ticked is impossible (button disabled).

### Screen 4 — Results

| ID | Requirement | Prio |
|----|-------------|------|
| RS-01 | Headline: strongest flow effect with 95 % CI, "lower is better" note | must |
| RS-02 | Rotation table per industry: stage · evidence · throughput · lead p85 · S_up · freeze · D_CFD vs baseline (± CI) · Playback | must |
| RS-03 | Outcome counts (drained / deadlocked / capped_horizon / capped_events) per arm | must |
| RS-04 | Corkboard playback of one run, replayed from its seed (see doc 04) | must |
| RS-05 | Metrics under the board: CFD (D_CFD shaded), cycle-time scatter + histogram, throughput, avg WIP, aging WIP, flow efficiency, blockers, heat map | must |
| RS-06 | Monte Carlo forecast | ✂ cut (F6) |
| RS-07 | CSV export of the batch; audit log download | must |
| RS-08 | Footer disclaimer: "Simulated under stated assumptions · not a judgement of the person" | must |
| RS-09 | Team-mode table | ✂ future work (F1) |

**Acceptance:** clicking Playback on any row reproduces the same Done times as the batch row for that
seed; changing playback speed changes display only.

### Export (all screens)

| ID | Requirement | Prio |
|----|-------------|------|
| EX-01 | **Export CSV** button in the header on every screen, enabled whenever there is data: CV entries (line ranges + fields, no CV text), profile matrix, stage fits, run rows (also **while a batch is still running** — partial file, marked `partial=true`), aggregated results, audit log | must |
| EX-02 | CSV format: UTF-8 with BOM, comma, `.` decimal, ISO dates, header row, `schema_version` column; one file per table, several tables as a ZIP | must |
| EX-03 | *(should in the Feb plan — tables only)* **Download report (PDF)** on Results, enabled only when the experiment has finished (all arms drained or capped). One "profile & simulation report" per sealed profile, report-card style (see doc 04 §10) | must |
| EX-04 | The PDF is built offline on the server, contains no name, contact data or CV text (worker id only), and states the claim boundary on every page | must |
| EX-05 | Same experiment + same seed → same PDF content hash (fixed creation date = experiment finish time, no random IDs) | should |

**Acceptance:** Export CSV on the Review screen gives entries + matrix preview; during a 10,000-run batch it
gives the rows written so far; a cell starting with `=`, `+`, `-` or `@` that is text is prefixed with `'`
(CSV injection guard); the PDF button stays disabled until `experiment.finished`; the PDF never contains
a line of the CV transcript.

## A4. Non-functional requirements

| ID | Requirement | Prio |
|----|-------------|------|
| NFR-HW-01 | Peak RAM (system) < 12 GB during any phase on the Ryzen 7 3700U | must |
| NFR-DET-01 | Same inputs + same cache key → byte-identical sealed profile | must |
| NFR-PRIV-01 | No network traffic except 127.0.0.1 (checked by a test that patches `socket.create_connection`) | must |
| NFR-A11Y-01 | Text contrast ≥ 4.5:1, focus visible, `prefers-reduced-motion` honoured | must |
| NFR-UX-01 | Jakob's Law everywhere except the highlighter (reason documented in doc 04 §6) | must |

---

# Part B — Technical requirements (TRD)

## B1. Component specs

| Component | Spec | Limits |
|-----------|------|--------|
| **Gate** (`intake/gate.py`) | Magic bytes: `%PDF-`, `\x89PNG\r\n\x1a\n`, `\xff\xd8\xff`. Extension must agree. PDF: reject `/JavaScript`, `/EmbeddedFile`, `/Launch`, encryption. | ≤ 10 MB, ≤ 5 pages, image long side 1,000–8,000 px |
| **Text** (`intake/text_pdf.py`) | PyMuPDF `get_text("dict")`; columns by clustering block x0 (gap > 15 % of page width); reading order column-major; spans keep font size + colour | — |
| **OCR** (`intake/ocr.py`) | Tesseract `eng+deu`, `--oem 1 --psm 4`, 300 dpi render for scanned PDFs; fixed version logged | timeout 60 s/page |
| **Normalize** | NFC, soft-hyphen removal, de-hyphenation `(\w)-\n(\w)` when the joined word is lower-case, whitespace collapse, number lines from 1 | ≤ 2,800 words |
| **Hidden text** | Flag span if colour contrast vs page < 1.5:1, font < 4 pt, or bbox outside page | — |
| **Segmenter** | Headings (de/en lexicon + all-caps + bold), date patterns at line start; entry = title line → line before next entry/heading | — |
| **AI client** | `POST /api/chat`, `format`=JSON schema, `think:false`, `options={temperature:0, top_k:1, seed:42, num_thread:4, num_ctx:8192, num_predict:512}`, `keep_alive:0`, timeout 600 s, global `threading.Lock` | 1 inference at a time |
| **ESCO retriever** | e5-small, top-k 10 over de+en labels + alt labels; Qwen chooses an ID from the shortlist or `none` | — |
| **Verifier** | range ⊂ entry; title/employer quote ∈ cited lines (NFC, case-folded); dates re-parsed by regex; category ID ∈ DB | — |
| **Date parser** | `MM/YYYY`, `MM.YYYY`, `YYYY-MM`, month names de/en (Jan, Januar, März, Mrz …), `seit`, `bis heute`, `present`, `current`, `heute`, year-only | — |
| **Matrix** | see doc 03 §6; pure functions, `Decimal`-free (integers only) | — |
| **Sealer** | canonical JSON (RFC 8785 style: sorted keys, no spaces, UTF-8), SHA-256 | — |
| **Engine** | SimPy; closed batch 30; horizon 240 h; 250,000 events; WIP 1–20; workers 1–12; stages 1–6 | ≤ 5 ms/run target |
| **CSV exporter** (`exports/csv_export.py`) | `csv` module, streams rows (no full load in RAM); partial export reads the run CSV up to the last complete line | any time |
| **PDF report** (`exports/report_pdf.py`) | ReportLab (pure Python, BSD), embedded Fraunces / JetBrains Mono / Instrument Sans TTF, charts drawn as vector graphics from aggregated CSV; A4, 2–4 pages | ≤ 10 s per report |
| **Batch runner** | `multiprocessing.Pool(3)`, per-arm CRN tables, one CSV row per run | RAM flat (< 300 MB per worker) |

## B2. Error codes

| Code | HTTP | Message (UI) |
|------|------|--------------|
| E_FILE_TYPE | 415 | File type not supported (PDF, PNG, JPG) |
| E_FILE_SIZE | 413 | File larger than 10 MB |
| E_PAGES | 422 | More than 5 pages |
| E_IMG_SMALL | 422 | Image too small · {px} px, needs 1000 |
| E_IMG_LARGE | 422 | Image too large |
| E_PDF_ACTIVE | 422 | PDF contains active content |
| E_PDF_ENCRYPTED | 422 | PDF is password-protected |
| E_TEXT_EMPTY | 422 | No readable text |
| E_TOO_LONG | 422 | More than 2,800 words |
| E_OCR_TIMEOUT | 504 | Text recognition took too long |
| E_MODEL_DOWN | 503 | Local AI not running |
| E_MODEL_DIGEST | 503 | Local AI model does not match the pinned version |
| E_AI_TIMEOUT | 504 | Local AI timed out (600 s) |
| E_AI_TRUNCATED | 502 | Local AI answer cut off |
| E_AI_SCHEMA | 502 | Local AI answer invalid |
| E_VERIFY_RANGE | 422 | Cited lines outside the entry |
| E_VERIFY_QUOTE | 422 | Quote not found in cited lines |
| E_DATE_PARSE | 422 | Dates not recognised |
| E_DATE_ORDER | 422 | End date before start date |
| E_OFFSET | 400 | Highlight not valid |
| E_KEYWORD | 200 (warning) | Category stored as unverified |
| E_BUSY | 429 | Local AI busy, try again |
| E_NOT_FOUND | 404 | Not found |
| E_BAD_ID | 400 | Invalid ID |
| E_TOKEN | 403 | Session token missing |
| E_SIM_INVALID | 422 | Board configuration invalid |
| E_SEALED | 409 | Profile already sealed |
| E_EXPORT_EMPTY | 404 | Nothing to export yet |
| E_REPORT_NOT_READY | 409 | Report available when the simulation has finished |

## B3. Performance budgets (Ryzen 7 3700U, CPU-only)

| Operation | Budget | Basis |
|-----------|--------|-------|
| Gate + text (native PDF, 2 pages) | ≤ 2 s | — |
| OCR per page | ≤ 20 s | Tesseract on 4 cores |
| Model first load | ≈ 12 s | measured |
| AI per entry (pointer call) | ≤ 45 s | 7 tok/s output (measured), prefill 25–50 tok/s (assumed) |
| AI ESCO pick per entry | ≤ 20 s | same |
| One CV, 8 entries | ≤ 10 min (expected 5–9) | DECISION_LOG §5 |
| Highlight-to-fix round trip | ≤ 300 ms | no AI involved |
| One simulation run | ≤ 5 ms (target 1 ms) | concept benchmark 0.42 ms simplified |
| Rotation, 2-stage industry, 10k/arm (6 arms) | ≤ 5 min | computed |
| Team mode 64 × 2 × 10k on 3 processes | ≤ 40 min | 107 min single-core at 5 ms ÷ 3 |
| Playback frame (WebSocket) | ≤ 16 ms render | — |
| Peak RAM | < 12 GB | NFR-HW-01 |
