# Proebezeit — project rules

Bachelor thesis prototype. Specs live in `docs/` (01–08 + DECISION_LOG); `docs/DECISION_LOG.md` wins
over older text. Product/design context: `PRODUCT.md`, `DESIGN.md`.

## Determinism and math
- No arithmetic in your head for anything reported: compute it in Python and test it.
- Exact values (months, factors, hashes) are integers or `fractions.Fraction`; speed factors are stored
  as integer milli-units (850 = ×0.85). Simulation outputs may be floats.
- Every random draw comes from `numpy.random.default_rng(SeedSequence(...))` with an explicit seed.
  Never use the global RNG, `random` without a seed, or the wall clock inside `sim/` or `experiments/`.
- Simulation randomness is pre-drawn (CRN) and indexed `[card, stage, attempt]`.

## Privacy and security
- Everything binds to 127.0.0.1. No network calls except to 127.0.0.1 (Ollama).
- Never store name, photo, birth date, age, gender, nationality, address, religion, marital status.
- Real CVs, `workspaces/`, `cache/`, `gold/real/` are git-ignored and never committed.
- `proebezeit.sim` and `proebezeit.experiments` must not import `proebezeit.intake` (privacy wall;
  checked by import-linter). Only `WorkerInputV1` crosses.
- Frontend renders data with `textContent` only (helpers in `frontend/js/dom.js`).

## Code
- Python 3.12, Pydantic v2 (`extra="forbid"`) for every payload, mypy strict on `src/`, ruff.
- Tests: `pytest -m "not requires_local_llm"` must pass in CI. Fix clock, timezone and seeds in tests.
- Layers (docs/05): Presentation → Application (`app/`) → Domain (`sim/`, `experiments/`, `intake/`) →
  Data (`data/`). Dependencies only downward.

## UI
- Follow `DESIGN.md` tokens exactly ("Clean paper"; corkboard only on the board). Light mode only.
- Jakob's Law: standard placement for navigation, tables, form actions, shortcuts
  (Esc closes, Enter submits). The highlighter is the only custom interaction.
- Never word anything as a performance prediction; footer disclaimer on results.

## Commands
- Setup: `python -m venv .venv` then `.venv\Scripts\python -m pip install -e ".[dev]"`
- Test: `.venv\Scripts\python -m pytest -m "not requires_local_llm"`
- Lint/type: `.venv\Scripts\python -m ruff check . ; .venv\Scripts\python -m mypy`
- Run board lab: `.venv\Scripts\python -m proebezeit` → http://127.0.0.1:5173
