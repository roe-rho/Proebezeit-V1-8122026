# Proebezeit

Bachelor thesis prototype: an offline CV → sealed anonymous profile pipeline and a pull-based Kanban
simulation (SimPy, common random numbers) that shows where on a board one person's documented
experience changes the flow. Specs: [`docs/`](docs/) (start with `DECISION_LOG.md`), design system:
[`DESIGN.md`](DESIGN.md), product context: [`PRODUCT.md`](PRODUCT.md).

Everything runs locally and binds to `127.0.0.1`. Results are simulated under stated assumptions and
are not a judgement of the person.

## Setup (Windows, Python 3.12)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

Open the folder in VS Code and accept the recommended extensions (`.vscode/extensions.json`); the
interpreter is preset to `.venv`.

## Run the board lab

Easiest: open `run_board_lab.py` in VS Code and press **Run** (▷), or pick the debug configuration
**Board lab (opens browser)**. From a terminal:

```powershell
.venv\Scripts\python -m proebezeit
```

`run_board_lab.py` always runs inside the project's `.venv`: if VS Code (or a terminal) uses another
Python, such as Anaconda, it restarts itself with `.venv`, and it creates or repairs `.venv` on first
use. Open this folder (`Proebezeit-V1-8122026`) in VS Code; the outer folder also has a `.vscode`
setup that points to the same `.venv`. If imports are still underlined, run "Python: Select
Interpreter" and pick `.venv`.

Either way the server starts on http://127.0.0.1:5173 and the browser opens by itself
(`--no-browser` to skip; if the port is taken, it only opens the browser). In **Board setup** pick a
preset or build the stages (2–6) with WIP limit, seats and rework chance (**+ Custom stage** adds one
with your own name and colour), optionally place a demo CV worker. At the start every card waits in the
Backlog and the stages are empty; press ▶ **Play** to run it (**+N more** lists every waiting card). Click a stage name on the board to rename it (the run stays the same)
and a seat (S1, S2, …) to inspect it. The run plays back on the corkboard (play / pause / step /
1× 5× 20× / scrub). The analytics menu below the board (Dashboard · Cycle Time · Throughput · WIP · Flow ·
Forecasting · Study) holds the charts, the classic Kanban metrics, Monte Carlo forecasts (How Many / When)
and the three study measures. **Glossary** (or `?`) explains every
term. **Export CSV** gives the run summary, the event timeline, the board topology or the worker time
table; each chart also has SVG / PNG buttons.

Keys: Space or K play/pause · → step · Esc closes the drawer, panel or menu · Enter runs the form.

## CV intake (extraction with human review)

Open http://127.0.0.1:5173/intake (tab **CV intake**). Drop a PDF, PNG/JPG or UTF-8 text CV, or
try one of the three made-up sample CVs. Engines:

- **Local AI** — [Ollama](https://ollama.com) on `127.0.0.1:11434` with the pinned model
  `qwen3:4b-instruct-2507-q4_K_M` (`ollama pull qwen3:4b-instruct-2507-q4_K_M`). On a CPU-only
  laptop one entry takes about two minutes.
- **Rules only** — no AI; instant. Also the fallback when an AI answer is unusable.

Images need Tesseract on `PATH` (optional). The model answers with line numbers and list values
only; Python checks every answer. Then you decide on **every** entry (Confirm / Reject, ↑ ↓ to
move, Enter to confirm). To fix an entry, highlight text in the CV on the left and choose what it is.
Hidden text (white, tiny, outside the page) is never sent to the AI and must be acknowledged.
**Confirm & seal profile** writes `workspaces/<id>/profile.json` (git-ignored) with a SHA-256 seal;
**Reject CV** deletes the workspace. Exports (entries, matrix, stage fits, audit log) contain ids,
line numbers and numbers only, no CV text.

Command line and evaluation:

```powershell
.venv\Scripts\python -m proebezeit.intake extract src\proebezeit\intake\samples\sample_de.txt --engine rules
.venv\Scripts\python -m eval.extraction src\proebezeit\intake\samples --engine rules --repeats 2
```

Design decisions: `docs/DECISION_LOG.md` B21–B30; thesis chapter `thesis/chapters/extraction.tex`.

## Checks

```powershell
.venv\Scripts\python -m pytest -m "not requires_local_llm"
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m mypy
.venv\Scripts\lint-imports
```

CI (`.github/workflows/ci.yml`) runs the same on every push.

Thesis: edit `thesis/bib/sources.tex` (verified IEEE entries), then
`.venv\Scripts\python scripts/build_references.py --strict` (orders them by first citation) and
`pdflatex main.tex` twice in `thesis/`.

## Taxonomy database (ESCO v1.2.1)

ESCO is not in the repository. Download the **ESCO v1.2.1 classification, CSV, languages en and de**
from the ESCO portal and put these files in `data/esco/v1.2.1/`:
`occupations_en.csv`, `occupations_de.csv`, `skills_en.csv`, `skills_de.csv`,
`occupationSkillRelations_en.csv`. Then:

```powershell
.venv\Scripts\python scripts/build_taxonomy.py
```

This writes `data/local_taxonomy.db` (git-ignored). The same inputs give the same file hash.

## Layout

```
src/proebezeit/
  models/       Pydantic payloads (BoardConfig, RunMetrics, WorkerInputV1)
  data/         seed CSVs, taxonomy build + read-only access, hashing, workspaces, label index
  sim/          engine (SimPy), CRN draws, scenarios, playback frames
  experiments/  rotation arms, paired bootstrap vs MMD, sensitivity, streaming CSV, runner
  intake/       CV pipeline: gate, text, sections, model call, verifier, review, seal, audit
                (behind the privacy wall; samples/ holds three made-up CVs with gold labels)
  app/          Flask board lab (local only)
frontend/       board lab + CV intake pages, CSS tokens, fonts (OFL), Lucide icons (ISC)
src/eval/       extraction scoring and statistics (H1–H4)
tests/          reference (Pilot A, queueing theory), engine rules, experiments, data, app, eval
```
