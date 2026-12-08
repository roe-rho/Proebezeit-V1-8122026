# 05 — Layered architecture

Four layers, dependencies **only downward**. Interactive diagram: [architecture.html](architecture.html)
(archify). Enforcement: `import-linter` contracts in `pyproject.toml`, run in CI.

```mermaid
flowchart TB
  subgraph L1["1 · Presentation — frontend/"]
    UP[Upload]:::p --- RV[Review + highlighter]:::p --- IN[Industry]:::p --- RS[Results]:::p --- BD[Corkboard playback]:::p
    SIO[Socket.IO client]:::p
  end
  subgraph L2["2 · Application — src/proebezeit/app/"]
    RT[Flask routes + security]:::a
    SM[Session manager]:::a
    JQ[Job queue<br/>Ollama lock · batch runner]:::a
    WS[WebSocket emitter]:::a
    TM[Telemetry psutil]:::a
  end
  subgraph L3["3 · Domain"]
    subgraph INT["Intake — intake/ (personal data zone)"]
      G[gate] --> T[text / OCR] --> S[segmenter] --> AI[AI client] --> E[ESCO retriever] --> V[verifier] --> M[matrix] --> SE[sealer]
    end
    WALL{{"PRIVACY WALL<br/>only WorkerInputV1 crosses"}}
    subgraph SIM["Simulation — sim/"]
      BO[board] --- SC[scenarios] --- DI[dispatcher] --- SW[swarming] --- CR[CRN] --- ME[metrics]
    end
    subgraph EXP["Experiments — experiments/"]
      RO[rotation] --- TE[team] --- SN[sensitivity] --- AG[aggregate]
    end
    subgraph EXPO["Exports — exports/"]
      CSVX[CSV exporter] --- PDF[PDF report]
    end
    EXPO --> WSP
    SE --> WALL --> SIM
    EXP --> SIM
  end
  subgraph EVAL["Beside Domain — src/eval/"]
    GEN[gold-set generator] --- HUN[Hungarian scorer] --- ST[statistics]
  end
  subgraph L4["4 · Data"]
    DB[(local_taxonomy.db<br/>read-only)]
    IDX[(ESCO embedding index)]
    CA[(cache/)]
    WSP[(workspaces/&lt;uuid&gt;/<br/>profile · CSVs · audit.jsonl)]
  end
  L1 -->|HTTP JSON + WS, 127.0.0.1| L2
  L2 --> INT
  L2 --> EXP
  L2 --> SIM
  INT --> L4
  SIM -.->|none| L4
  EXP --> WSP
  EVAL -->|public API of intake only| INT
  EVAL --> GOLD[(gold/ synthetic + frozen)]
  OLL[[Ollama 127.0.0.1:11434]]
  AI --> OLL
  classDef p fill:#FFFDF7,stroke:#1E1B18;
  classDef a fill:#F6F1E6,stroke:#6B123C;
```

## Per-layer contract

### 1 · Presentation — `frontend/`

| Modules | `index.html`, `js/{api,socket,router,dom,upload,review,highlighter,industry,results,board,charts}.js`, `css/*.css`, `fonts/` |
|---|---|
| May call | Application layer over HTTP JSON (`/api/*`) and Socket.IO (`/live`) on the same origin |
| Must never call | Ollama, the filesystem, any other host (CSP `connect-src 'self'`); never use `innerHTML` with data (`dom.js` exposes `text()` / `el()` only) |
| Tests | `tests/ui/` Playwright smoke (4 screens), XSS fixture (`<img onerror>` in CV renders as text), logo-slot screenshot diff, axe-core contrast; `node --test` for `highlighter.js` offset maths (UTF-16) |

### 2 · Application — `src/proebezeit/app/`

| Modules | `__init__.py` (create_app), `routes_intake.py`, `routes_review.py`, `routes_sim.py`, `session.py`, `jobs.py` (single-worker AI queue + `threading.Lock`, batch runner over `multiprocessing.Pool(3)`), `ws.py`, `security.py` (token, CSP, Host check, UUID validation), `errors.py`, `telemetry.py`, `config.py` |
|---|---|
| May call | Domain public APIs (`intake.pipeline`, `experiments.run`, `sim.playback`), `data.workspace` |
| Must never call | SQLite directly, Ollama directly, `sim` internals; never return CV text except `/transcript` |
| Tests | `tests/integration/test_api_contract.py` (schemas, error codes), `test_csp.py`, `test_token.py`, `test_host_header.py`, `test_lock.py` (2 concurrent AI jobs serialise), `test_no_network.py` |

### 3 · Domain

| Package | Modules | May call | Must never call | Tests |
|---|---|---|---|---|
| `intake/` | gate, text_pdf, ocr, normalize, hidden_text, segmenter, ai_client, esco_retriever, verifier, dates, offsets, matrix, sealer, audit, cache | `data.taxonomy` (read-only), `data.embed_index`, `data.hashing`, `data.workspace`, Ollama at 127.0.0.1 | `sim`, `experiments`, Flask, network beyond loopback | `tests/unit/intake/*` (dates de/en, months inclusive, overlap merge, offsets, matrix golden), `tests/security/*` (gate, injection), `tests/reference/test_seal_parity.py` |
| `sim/` | board, scenarios, dispatcher, swarming, crn, engine, metrics, playback, outcomes | `models.worker_input`, `models.sim`, numpy, simpy | `intake`, `data` (gets everything as arguments), wall clock, global RNG | `tests/reference/test_pilot_a.py` (5/8/11 h, freeze 2, starvation 2/11, D_CFD 24), `test_mm1.py`, `test_tandem_jackson.py`, `test_mva_closed.py`, `test_littles_law.py` (every run), `test_crn_pairing.py`, `test_deadlock.py`, `test_outcomes.py` |
| `exports/` | csv_export, report_pdf | `models`, `data.workspace` (reads profile.json, run CSVs, aggregated results, audit) | `intake` (no transcript access), `sim` internals | `test_csv_export.py` (partial during run, BOM, header), `test_csv_injection.py`, `test_report_no_pii.py`, `test_report_deterministic.py`, `test_report_not_ready.py` |
| `experiments/` | rotation, team, sensitivity, aggregate, csv_sink, runner | `sim`, `models`, `data.workspace` (CSV out) | `intake` | `test_rotation_arms.py` (arm count), `test_team_combinations.py` (4³ = 64, seat guard), `test_off_rule_null.py` (off-v1 arms ≈ baseline), `test_csv_flat_ram.py` |

Privacy wall: `import-linter` contract "sim and experiments may not import intake"; the only object
passed is a validated `WorkerInputV1` read from `workspaces/<uuid>/profile.json`.

### Beside Domain — `src/eval/`

| Modules | `synth/generator.py`, `scorer.py`, `stats.py`, later `annotate/`, `bench/` |
|---|---|
| May call | `intake` public pipeline (to produce predictions), numpy/scipy |
| Must never call | `workspaces/` of real users; real CVs are read only from `gold/real/` (git-ignored) by explicit path; never Ollama for writing synthetic CV text (non-Qwen writer, see doc 07) |
| Tests | `tests/eval/test_scorer.py`, `test_stats.py`, `test_generator.py` (shipped now) |

### 4 · Data

| Store | Path | Written by | Read by | Tests |
|---|---|---|---|---|
| `local_taxonomy.db` | `data/local_taxonomy.db` | `scripts/import_esco.py`, `build_taxonomy.py` (build time only) | `data.taxonomy` (`mode=ro`) | `test_taxonomy_build.py` (counts 3,039 / 13,939, bands contiguous, FK integrity), hash stable |
| ESCO embedding index | `data/index/esco_e5_small.{npy,ids.json}` | `scripts/build_index.py` | `data.embed_index` | `test_index_dims.py`, top-k golden queries |
| `cache/` | `cache/<cache_key>.json` | `intake.cache` | `intake.cache` | `test_cache_key.py` (each component changes the key) |
| `workspaces/<uuid>/` | profile.json, audit.jsonl, runs/*.csv | intake sealer, audit, experiments | app, experiments | `test_audit_chain.py`, `test_workspace_delete.py` |

## Diagram source

The archify diagram (`docs/architecture.html`) is generated from the same node list; if the two diverge,
this Mermaid block is authoritative.
