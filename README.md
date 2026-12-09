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

## Checks

```powershell
.venv\Scripts\python -m pytest -m "not requires_local_llm"
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m mypy
.venv\Scripts\lint-imports
```

CI (`.github/workflows/ci.yml`) runs the same on every push.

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
  intake/       CV pipeline (from P5) — behind the privacy wall
  app/          Flask board lab (local only)
frontend/       board lab page, CSS tokens, self-hosted fonts (OFL)
src/eval/       extraction scoring and statistics (H1–H4)
tests/          reference (Pilot A, queueing theory), engine rules, experiments, data, app, eval
```
