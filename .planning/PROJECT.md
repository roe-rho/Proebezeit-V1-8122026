# Proebezeit

## What This Is
Offline thesis prototype: a local 4B model points at job entries in a CV, a reviewer confirms by clicks
only, Python + SQL seal an anonymous profile (WorkerInputV1), and a CRN-paired SimPy Kanban engine shows
where in a team that documented experience helps flow most. Describes fit, never predicts performance.

## Core Value
Deterministic, verifiable CV-to-profile extraction on a CPU-only laptop, bridged to pull-based queueing simulation.

## Requirements
See `.planning/REQUIREMENTS.md` (derived from `docs/02_requirements.md`).

## Context
- Sources: `drafts/` concept (wins conflicts), locked decisions, `docs/DECISION_LOG.md`.
- Hardware: Ryzen 7 3700U, 16 GB, CPU-only Ollama, ≤ 12 GB RAM.
- Bachelor's thesis, project done 2027-02-26, submission 2027-04-09.

## Constraints
- 127.0.0.1 only; no cloud for real CVs; GDPR/AGG; no protected attributes.
- Determinism: fixed seeds, pinned model digest, canonical JSON hashing.
- CLAUDE.md rules: math in code, integer/Decimal for exact values, schema validation, tests with fixed clock/seed.

## Key Decisions
See `docs/DECISION_LOG.md` (C1–C14, D1–D24).
