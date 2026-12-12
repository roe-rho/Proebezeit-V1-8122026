# 03 — Architecture, security and schemas

> **P5 as built (2026-12-12):** the CV intake follows `DECISION_LOG.md` §13 (B21–B30) — per-entry pointer schema, withheld lines, no ESCO yet (role categories), optional OCR, loopback-only client, HITL rules, backend/frontend split. Where this document differs, the decision log wins.

## 1. Repository tree

```
proebezeit/
├─ CLAUDE.md  DESIGN.md  PRODUCT.md  README.md  pyproject.toml  .gitignore
├─ .github/workflows/ci.yml          # ruff · mypy · pytest -m "not requires_local_llm" (CPU only)
├─ .planning/                        # GSD: PROJECT, REQUIREMENTS, ROADMAP, STATE
├─ docs/                             # 01–07, DECISION_LOG, architecture.html
├─ design/board-corkboard.html       # static mockup
├─ drafts/  reports/                 # concept + research report (read-only sources)
├─ frontend/                         # served by Flask, same origin
│  ├─ index.html
│  ├─ fonts/                         # self-hosted Fraunces, JetBrains Mono, Inter
│  ├─ css/ tokens.css base.css upload.css review.css industry.css results.css board.css
│  └─ js/  api.js socket.js router.js upload.js review.js highlighter.js
│          industry.js results.js board.js charts.js dom.js   # dom.js = textContent-only helpers
├─ src/proebezeit/
│  ├─ app/        __init__.py(create_app) routes_intake.py routes_review.py routes_sim.py
│  │              session.py jobs.py ws.py security.py errors.py telemetry.py config.py
│  ├─ intake/     gate.py text_pdf.py ocr.py normalize.py hidden_text.py segmenter.py
│  │              ai_client.py prompts/(pointer_v1.txt, esco_pick_v1.txt) esco_retriever.py
│  │              verifier.py dates.py offsets.py matrix.py sealer.py audit.py cache.py
│  ├─ sim/        board.py scenarios.py dispatcher.py swarming.py crn.py engine.py
│  │              metrics.py playback.py outcomes.py
│  ├─ experiments/ rotation.py team.py sensitivity.py aggregate.py csv_sink.py runner.py
│  ├─ exports/    csv_export.py report_pdf.py fonts/ (TTF for ReportLab)
│  ├─ data/       taxonomy.py esco_import.py embed_index.py hashing.py workspace.py
│  └─ models/     intake.py worker_input.py sim.py api.py      # Pydantic v2
├─ src/eval/      synth/generator.py scorer.py stats.py (+ annotate/, bench/ later)
├─ scripts/       import_esco.py build_taxonomy.py build_index.py bench_pilot_c.py
├─ src/proebezeit/data/seed/*.csv    # own tables, versioned source for local_taxonomy.db (B13)
├─ evals/promptfooconfig.yaml
├─ tests/ unit/ integration/ reference/ security/ eval/
└─ (git-ignored) workspaces/ cache/ data/esco/ data/*.db data/index/ gold/real/ .env
```

## 2. API (JSON, same origin, `http://127.0.0.1:5173`)

All POST/PUT/DELETE require header `X-Proebezeit-Token` equal to the per-launch cookie value. All IDs
are UUID4 (validated by Pydantic `UUID4`) except `worker_id` (`wrk_` + 8 hex, regex-validated).

| Method | Path | Body → Response | Notes |
|--------|------|-----------------|-------|
| GET | `/api/health` | → `{model_ok, digest, ollama_up, ram_free_mb}` | |
| POST | `/api/workspaces` | → `{workspace_id}` | creates `workspaces/<uuid>/` |
| POST | `/api/workspaces/{ws}/cv` | multipart `file`, `reference_date?`, `skip_cache?` → `{cv_id, job_id}` | gate runs synchronously; AI as job |
| GET | `/api/jobs/{job_id}` | → `JobStatus` | progress also via WS |
| GET | `/api/cv/{cv_id}/transcript` | → `Transcript` (lines, flags) | |
| GET | `/api/cv/{cv_id}/pages/{n}.png` | → image (from RAM) | `Cache-Control: no-store` |
| GET | `/api/cv/{cv_id}/entries` | → `list[ProposedEntry]` | |
| POST | `/api/cv/{cv_id}/entries/{entry_id}/fix` | `HighlightFix` → `ProposedEntry` | server slices |
| POST | `/api/cv/{cv_id}/entries` | `NewEntryFromHighlight` → `ProposedEntry` | add as new entry |
| PATCH | `/api/cv/{cv_id}/entries/{entry_id}` | `EntryAction` (confirm / change_type / change_category / choose_esco / reject) → `ProposedEntry` | enums only |
| GET | `/api/cv/{cv_id}/preview` | → `ProfileMatrix` + stage table | "NOT YET SEALED" |
| POST | `/api/cv/{cv_id}/seal` | → `SealResult{worker_id, sha256}` | 409 if sealed |
| POST | `/api/cv/{cv_id}/reject` | → 204 | deletes CV data, no cache |
| GET | `/api/profiles` | → `list[ProfileSummary]` | sealed, reusable |
| GET | `/api/industries?worker_id=` | → `list[IndustrySuggestion]` | |
| POST | `/api/experiments` | `ExperimentRequest` → `{experiment_id, job_id, arms, est_seconds}` | |
| GET | `/api/experiments/{id}/results` | → `ExperimentResults` | |
| GET | `/api/experiments/{id}/csv` | → `text/csv` | streamed; works while running (`partial=true`) |
| GET | `/api/export/{ws}.csv?table=` | `table ∈ entries\|matrix\|stage_fits\|runs\|results\|audit` → `text/csv` | any time; 404 `E_EXPORT_EMPTY` if no rows |
| GET | `/api/export/{ws}.zip` | → `application/zip` of all available tables | any time |
| GET | `/api/report/{experiment_id}/{worker_id}.pdf` | → `application/pdf` | 409 `E_REPORT_NOT_READY` until finished |
| POST | `/api/playback` | `{experiment_id, arm_id, run_index}` → `{playback_id}` | events over WS |
| GET | `/api/audit/{ws}` | → JSONL | |

## 3. WebSocket events (Flask-SocketIO, threading mode, namespace `/live`)

| Direction | Event | Payload |
|-----------|-------|---------|
| C→S | `join` | `{workspace_id, token}` |
| S→C | `job.progress` | `{job_id, stage: gate\|text\|cache\|ai\|esco\|verify, entry_index, entry_total, pct}` |
| S→C | `job.done` / `job.error` | `{job_id, result_ref}` / `{job_id, code}` |
| S→C | `telemetry` | `{t, flask_rss_mb, ollama_rss_mb, sys_avail_mb}` (1 Hz while a job runs) |
| S→C | `batch.progress` | `{experiment_id, arm_id, runs_done, runs_total}` |
| C→S | `playback.control` | `{playback_id, action: play\|pause\|step\|reset, speed: 1\|5\|20}` |
| S→C | `experiment.finished` | `{experiment_id, report_ready: true}` — enables the PDF button |
| S→C | `playback.frame` | `{t_h, cards:[{id, col, state, worker}], workers:[{id, col, ring}], wip:{col:[n,limit]}}` |
| S→C | `playback.end` | `{outcome, makespan_h}` |

Frames are computed server-side from the replayed run's event list; the client only renders.

## 4. Security controls (trust boundaries)

```
[Browser 127.0.0.1] ──token+CSP──▶ [Flask app] ──lock──▶ [Ollama 127.0.0.1:11434]
        ▲  textContent only            │  untrusted CV text = data
        │                              ▼
        └──────── WS frames ◀── [Domain] ──WorkerInputV1 only──▶ [Simulation]
                                      │
                                      ▼  read-only            append-only
                               local_taxonomy.db        workspaces/<uuid>/audit.jsonl
```

| Boundary | Threat | Control | Test |
|----------|--------|---------|------|
| File → gate | spoofed / malicious file, decompression bomb | magic bytes + extension agreement, size/page/pixel limits, active-content scan, upload deleted after reading | `tests/security/test_gate.py` |
| CV text → model | prompt injection | text in `<cv_lines>` block labelled untrusted; schema allows only ints/enums/IDs; per-entry calls; hidden text flagged for reviewer | `test_injection_fixtures.py` |
| Model → app | hallucination, schema drift, truncation | JSON-schema validation, range/quote/date verification, `done_reason` check | `test_verifier.py` |
| Browser → app | reviewer manipulation, XSS, CSRF/DNS rebinding | no text inputs; offsets only; keyword check; enums; per-launch token; Host header must be `127.0.0.1:<port>`; CSP; `textContent` | `test_api_contract.py`, `test_csp.py` |
| Intake → simulation | data leak | only `WorkerInputV1` crosses (import-linter contract: `proebezeit.sim` may not import `proebezeit.intake`) | `test_privacy_wall.py` |
| After seal | tampering | SHA-256 over canonical JSON, hash-chained audit log, DB read-only (`?mode=ro`) | `test_sealer.py` |
| Process → network | exfiltration | bind 127.0.0.1; test patches socket to fail on any non-loopback address | `test_no_network.py` |
| Exports | CSV formula injection, PII in files | text cells starting with `= + - @ \t \r` prefixed with `'`; exporters take only IDs, counts and line ranges — never transcript text; files written to `workspaces/<uuid>/exports/`, deleted with the workspace | `test_csv_injection.py`, `test_report_no_pii.py` |
| Logs | PII in logs | logger filter drops CV text; only IDs, codes, counts | `test_logging_pii.py` |

The `security-audit` skill targets an existing codebase; it should be run in Phase 5 (first code that
handles CVs) and again before Phase 7 freezes.

## 5. Cache key and hashing rules

```
cache_key = sha256( cv_sha256 | schema_version | taxonomy_db_sha256 | model_digest
                    | prompt_version | reference_date.isoformat() )         # '|' joined, UTF-8
```
- `cv_sha256` = SHA-256 of the uploaded bytes.
- `taxonomy_db_sha256` = SHA-256 of `local_taxonomy.db` file bytes (DB opened read-only, never `VACUUM`ed after build).
- Cache stores **proposed entries only** (line ranges, IDs), never CV text; path `cache/<cache_key>.json`.
- Profile hash: canonical JSON (sorted keys, separators `(",", ":")`, `ensure_ascii=False`, UTF-8,
  integers only, lists sorted by stable key) of `WorkerInputV1` **excluding** `profile_sha256`,
  `sealed_at`, `audit_ref`. `worker_id = "wrk_" + cv_sha256[:8]`.

## 6. Pydantic models (v2)

```python
# src/proebezeit/models/intake.py
from datetime import date
from enum import Enum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, UUID4, conint

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

class EntryType(str, Enum):
    JOB = "job"; EDUCATION = "education"; CERTIFICATE = "certificate"
    PROJECT = "project"; SKILLS_LIST = "skills_list"; OTHER = "other"

class EmploymentType(str, Enum):
    FULL_TIME = "full_time"; PART_TIME = "part_time"; INTERNSHIP = "internship"
    APPRENTICESHIP = "apprenticeship"; FREELANCE = "freelance"; UNKNOWN = "unknown"

class LineFlag(str, Enum):
    HIDDEN_COLOR = "hidden_color"; TINY = "tiny"; OFF_PAGE = "off_page"
    PERSONAL = "personal"; SELF_RATING = "self_rating"

class Line(Strict):
    n: conint(ge=1)
    page: conint(ge=1)
    text: str
    flags: tuple[LineFlag, ...] = ()

class Transcript(Strict):
    cv_id: UUID4
    lines: tuple[Line, ...]
    word_count: conint(ge=0, le=2800)
    languages: tuple[Literal["de", "en"], ...]

# --- model output (the ONLY thing Qwen may return) -----------------------
class PointerOutput(Strict):            # used as Ollama `format` JSON schema
    title_lines: tuple[conint(ge=1), conint(ge=1)]
    employer_lines: tuple[conint(ge=1), conint(ge=1)] | None
    date_lines: tuple[conint(ge=1), conint(ge=1)] | None
    entry_type: EntryType
    employment_type: EmploymentType
    role_category_id: str = Field(pattern=r"^rc_[a-z0-9_]{2,40}$")

class EscoPickOutput(Strict):
    esco_occupation_id: str | Literal["none"]   # must be in the shortlist; checked by verifier

# --- after Python ----------------------------------------------------------
class EntryStatus(str, Enum):
    PROPOSED = "proposed"; CONFIRMED_UNEDITED = "confirmed_unedited"
    CONFIRMED_WITH_EDIT = "confirmed_with_edit"; REJECTED = "rejected"

class ProposedEntry(Strict):
    entry_id: UUID4
    line_start: conint(ge=1)
    line_end: conint(ge=1)
    entry_type: EntryType
    employment_type: EmploymentType
    role_category_id: str
    category_verified: bool
    esco_shortlist: tuple[str, ...]
    esco_occupation_id: str | None
    start_ym: tuple[int, int] | None     # (year, month) — dropped after sealing
    end_ym: tuple[int, int] | None
    ongoing: bool
    year_only: bool
    months: conint(ge=0) | None
    checks: dict[Literal["lines_exist", "dates_parsed", "category_in_db", "quote_found"], bool]
    error_codes: tuple[str, ...] = ()
    status: EntryStatus = EntryStatus.PROPOSED

class HighlightFix(Strict):
    entry_id: UUID4
    field: Literal["title", "employer", "dates", "whole_entry"]
    line_start: conint(ge=1)
    line_end: conint(ge=1)
    start_utf16: conint(ge=0)            # offset in line_start
    end_utf16: conint(ge=0)              # offset in line_end
    new_category_id: str | None = None

class EntryAction(Strict):
    action: Literal["confirm", "change_type", "change_category", "choose_esco", "reject"]
    entry_type: EntryType | None = None
    role_category_id: str | None = None
    esco_occupation_id: str | None = None
```

```python
# src/proebezeit/models/worker_input.py  — the ONLY object crossing the privacy wall
class StageStatus(str, Enum):
    ELIGIBLE = "ELIGIBLE"; UNKNOWN = "UNKNOWN"; INELIGIBLE = "INELIGIBLE"

class ItemMetrics(Strict):
    months: conint(ge=0)                 # occupation: merged months; skill: weighted months
    recency_months: conint(ge=0) | None  # None = never used in a dated job
    evidence_level: conint(ge=0, le=3)
    corroboration_count: conint(ge=0)

class ProfileMatrix(Strict):
    occupations: dict[str, ItemMetrics]  # key = ESCO occupation URI
    skills: dict[str, ItemMetrics]       # key = ESCO skill URI
    variety_count: conint(ge=0)
    variety_hhi_ppm: conint(ge=0, le=1_000_000)   # HHI × 10^6, integer for canonical hashing
    unverified: tuple[str, ...]          # self-ratings / claims / unverified categories (labels only, no CV text)

class StageFit(Strict):
    industry_id: str
    stage_id: str
    stage_months: conint(ge=0)
    status: StageStatus
    speed_factor_milli: conint(ge=500, le=2000)   # ×1000, e.g. 850 = ×0.85
    rule_set: Literal["off-v1", "mild-v1", "steep-v1"]
    novice: bool

class SealInfo(Strict):
    cv_sha256: str
    model_tag: str
    model_digest: str
    prompt_version: str
    ollama_options: dict[str, int | float | bool]
    embedding_model: str
    esco_version: Literal["1.2.1"]
    taxonomy_db_sha256: str
    schema_version: Literal["WorkerInputV1"]
    reference_date: date
    confirmation_log_sha256: str

class WorkerInputV1(Strict):
    worker_id: str = Field(pattern=r"^wrk_[0-9a-f]{8}$")
    review_status: Literal["CONFIRMED_UNEDITED", "CONFIRMED_WITH_EDIT"]
    matrix: ProfileMatrix
    stage_fits: tuple[StageFit, ...]     # all stages of all industries, all 3 rule sets
    quality: Literal["scenario_default"] = "scenario_default"
    variability: Literal["scenario_default"] = "scenario_default"
    seal: SealInfo
    profile_sha256: str | None = None    # excluded from hash
    sealed_at: str | None = None         # excluded from hash
    audit_ref: str | None = None         # excluded from hash
```

Factors and HHI are stored as scaled integers so the canonical JSON never contains floats (CLAUDE.md
math rule; avoids float-formatting differences across machines).

```python
# src/proebezeit/models/sim.py
class StageConfig(Strict):
    stage_id: str
    wip_limit: conint(ge=1, le=20)
    workers: conint(ge=1, le=12)

class BoardConfig(Strict):
    industry_id: Literal["manufacturing", "software", "education"] | str
    stages: tuple[StageConfig, ...] = Field(min_length=1, max_length=6)
    cards: conint(ge=1, le=200) = 30
    horizon_h: conint(gt=0) = 240
    event_guard: conint(gt=0) = 250_000
    swarming: bool = False
    block_holds_worker: bool = False

class Placement(Strict):
    worker_id: str
    stage_id: str

class ExperimentRequest(Strict):
    worker_ids: tuple[str, ...] = Field(min_length=1, max_length=3)
    industries: tuple[str, ...] = Field(min_length=1)
    mode: Literal["rotation", "team"]
    runs_per_arm: Literal[1000, 10000]
    rule_sets: tuple[Literal["off-v1", "mild-v1", "steep-v1"], ...] = ("mild-v1",)
    base_seed: conint(ge=0) = 20261111

class Outcome(str, Enum):
    DRAINED = "drained"; DEADLOCKED = "deadlocked"
    CAPPED_HORIZON = "capped_horizon"; CAPPED_EVENTS = "capped_events"

class RunRow(Strict):                    # one CSV row per run
    experiment_id: UUID4; arm_id: str; run_index: int; seed: int; outcome: Outcome
    makespan_h: float; throughput_per_h: float; lead_p50: float; lead_p85: float; lead_p95: float
    cycle_p50: float; cycle_p85: float; cycle_p95: float; avg_wip: float; flow_eff: float
    s_up: float; freeze_h: float; d_cfd: float; rework_count: int; block_h: float
    littles_law_err: float               # |avg_wip − λ·W| / avg_wip, must be < 1e-9 when drained
```

```python
# src/proebezeit/models/report.py — input of the PDF report (built only from sealed + aggregated data)
class ArmSummary(Strict):
    industry_id: str; stage_id: str; swarming: bool; rule_set: str
    d_cfd_pct: float; d_cfd_ci: tuple[float, float]
    lead_p85_pct: float; throughput_pct: float; s_up_pp: float; freeze_h: float
    outcomes: dict[Outcome, int]
    is_bottleneck: bool

class ReportInput(Strict):
    worker_id: str
    profile_sha256: str
    review_status: str
    matrix: ProfileMatrix
    stage_fits: tuple[StageFit, ...]
    arms: tuple[ArmSummary, ...]
    experiment_id: UUID4
    base_seed: int
    runs_per_arm: int
    finished_at: str                     # also the PDF creation date (deterministic)
    weak_fit_industries: tuple[str, ...]
```

Simulation floats are allowed (they are outputs, not hashed money); CSV writes them with `repr`.

## 7. SQLite DDL (`local_taxonomy.db`, opened `file:...?mode=ro&immutable=1`)

```sql
PRAGMA foreign_keys = ON;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);           -- esco_version, built_at, seed versions

-- ESCO v1.2.1 (imported)
CREATE TABLE esco_occupation (uri TEXT PRIMARY KEY, isco08 TEXT NOT NULL,
  label_en TEXT NOT NULL, label_de TEXT NOT NULL);
CREATE TABLE esco_occupation_alt (uri TEXT NOT NULL REFERENCES esco_occupation(uri),
  lang TEXT NOT NULL CHECK (lang IN ('de','en')), label TEXT NOT NULL);
CREATE TABLE esco_skill (uri TEXT PRIMARY KEY, skill_type TEXT,
  label_en TEXT NOT NULL, label_de TEXT NOT NULL);
CREATE TABLE esco_skill_alt (uri TEXT NOT NULL REFERENCES esco_skill(uri),
  lang TEXT NOT NULL CHECK (lang IN ('de','en')), label TEXT NOT NULL);
CREATE TABLE esco_occ_skill (occ_uri TEXT NOT NULL REFERENCES esco_occupation(uri),
  skill_uri TEXT NOT NULL REFERENCES esco_skill(uri),
  relation TEXT NOT NULL CHECK (relation IN ('essential','optional')),
  PRIMARY KEY (occ_uri, skill_uri));

-- Own tables (versioned; source CSVs in src/proebezeit/data/seed/)
CREATE TABLE role_category (id TEXT PRIMARY KEY CHECK (id GLOB 'rc_*'),
  label_en TEXT NOT NULL, label_de TEXT NOT NULL, pen TEXT NOT NULL, version TEXT NOT NULL);
CREATE TABLE role_category_esco (role_category_id TEXT REFERENCES role_category(id),
  occ_uri TEXT REFERENCES esco_occupation(uri), PRIMARY KEY (role_category_id, occ_uri));
CREATE TABLE keyword (id INTEGER PRIMARY KEY, role_category_id TEXT NOT NULL REFERENCES role_category(id),
  lang TEXT NOT NULL CHECK (lang IN ('de','en')), keyword TEXT NOT NULL, version TEXT NOT NULL,
  UNIQUE (role_category_id, lang, keyword));
CREATE TABLE industry (id TEXT PRIMARY KEY, label_en TEXT NOT NULL, label_de TEXT NOT NULL,
  service_dist TEXT NOT NULL CHECK (service_dist IN ('deterministic','lognormal','exponential')),
  version TEXT NOT NULL);
CREATE TABLE stage (id TEXT PRIMARY KEY, industry_id TEXT NOT NULL REFERENCES industry(id),
  label_en TEXT NOT NULL, label_de TEXT NOT NULL, position INTEGER NOT NULL CHECK (position BETWEEN 1 AND 6),
  is_default INTEGER NOT NULL CHECK (is_default IN (0,1)), pen TEXT NOT NULL, version TEXT NOT NULL,
  UNIQUE (industry_id, position));
CREATE TABLE stage_occupation (stage_id TEXT REFERENCES stage(id), occ_uri TEXT REFERENCES esco_occupation(uri),
  PRIMARY KEY (stage_id, occ_uri));
CREATE TABLE stage_essential_skill (stage_id TEXT REFERENCES stage(id), skill_uri TEXT REFERENCES esco_skill(uri),
  PRIMARY KEY (stage_id, skill_uri));
CREATE TABLE role_stage_map (role_category_id TEXT REFERENCES role_category(id), stage_id TEXT REFERENCES stage(id),
  version TEXT NOT NULL, PRIMARY KEY (role_category_id, stage_id));
CREATE TABLE experience_rule (rule_set TEXT NOT NULL CHECK (rule_set IN ('off-v1','mild-v1','steep-v1')),
  min_months INTEGER NOT NULL, max_months INTEGER,           -- NULL = open-ended
  factor_milli INTEGER NOT NULL CHECK (factor_milli BETWEEN 500 AND 2000),
  PRIMARY KEY (rule_set, min_months));
CREATE TABLE rule_constant (rule_set TEXT PRIMARY KEY, novice_factor_milli INTEGER NOT NULL,
  eligible_min_months INTEGER NOT NULL);
CREATE TABLE employment_weight (employment_type TEXT PRIMARY KEY, weight_milli INTEGER NOT NULL);
CREATE TABLE industry_suggestion_weight (role_category_id TEXT REFERENCES role_category(id),
  industry_id TEXT REFERENCES industry(id), weight_milli INTEGER NOT NULL,
  PRIMARY KEY (role_category_id, industry_id));
CREATE TABLE heading_lexicon (lang TEXT NOT NULL, heading TEXT NOT NULL, section TEXT NOT NULL,
  PRIMARY KEY (lang, heading));
```

Seed rows (excerpt): `experience_rule('mild-v1',0,5,1150)`, `('mild-v1',6,23,1000)`,
`('mild-v1',24,59,900)`, `('mild-v1',60,NULL,850)`; `rule_constant('mild-v1',1250,3)`,
`('steep-v1',1250,3)`, `('off-v1',1000,3)`. A build test asserts bands are contiguous and
non-overlapping from 0 to ∞.

## 8. Matrix computation (pure Python, integers)

1. Inputs: confirmed entries only (`status ∈ {CONFIRMED_*}`), `category_verified = True` for speed use.
2. Dates → (year, month); year-only start → Jan, end → Dec; ongoing → reference month; clip > reference.
3. `occupation_months[occ]` = size of the **union** of month sets of job entries mapped to `occ`.
4. A skill is *mentioned* in an entry when an ESCO skill label or alt label (de/en, NFC, case-folded,
   word-boundary match) occurs in the entry's lines — string matching by Python, no model.
   `skill_months[skill]` = Σ over months of max weight among job entries using the skill in that month
   (overlap merged before weighting) — weights in milli, result floor-divided by 1000.
5. `recency_months[item]` = months between last used month and reference month (0 if ongoing).
6. `evidence_level[item]` = max over mentions: skills list 0, named in job 1, job with duration/scope 2,
   certificate/degree entry 3.
7. `corroboration_count[item]` = number of distinct entries mentioning it.
8. `variety_count`, `variety_hhi_ppm = round(Σ (m_i/M)² × 10⁶)` with integer arithmetic (`Fraction`).
9. Stage fit: `stage_months` (DECISION_LOG D6) → status (D5) → factor from `experience_rule`.
10. Absolute years are discarded; only counts remain in `WorkerInputV1`.

## 9. Audit log format (`workspaces/<uuid>/audit.jsonl`, append-only)

```json
{"seq":12,"ts":"2026-12-08T14:03:11Z","actor":"reviewer","event":"entry.fix",
 "cv_id":"6f1c…","entry_id":"a0b2…","detail":{"field":"dates","lines":[5,5],"utf16":[0,17],
 "result":"dates_parsed","codes":[]},"prev_hash":"9c1e…","hash":"4d7a…"}
```
`hash = sha256(prev_hash + canonical_json(record without hash))`. Events: `cv.uploaded`, `gate.rejected`,
`ai.call` (entry index, duration, tokens, done_reason — no text), `entry.*`, `cv.rejected`,
`profile.sealed`, `industry.weak_fit`, `experiment.started/finished`, `playback.started`, `export.csv`, `export.pdf`. Never
contains CV text, names or quotes; detail holds line numbers and codes only.
