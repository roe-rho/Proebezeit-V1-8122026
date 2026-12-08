---
gsd_state_version: '1.0'
status: building
progress:
  total_phases: 9
  completed_phases: 5
  total_plans: 0
  completed_plans: 0
  percent: 56
---

# Project State

## Project Reference
See: .planning/PROJECT.md (updated 2026-12-08)

**Core value:** Deterministic, verifiable CV-to-profile extraction on a CPU-only laptop, bridged to queueing simulation.
**Current focus:** Phase 5 — CV intake (P0–P4 built 2026-12-09)

## Current Position
Phase: 5 of 8 (CV intake)
Plan: 0 of TBD
Status: P0–P4 done on branch p0-p4 (not pushed)
Last activity: 2026-12-09 — tooling + CI, SimPy engine (Pilot A, M/M/1, Jackson, MVA, Little's law), rotation experiments with paired bootstrap vs MMD, taxonomy DB build from ESCO CSVs, board lab (configurable corkboard + live metrics + CSV export). 76 tests, ruff, mypy strict, import contracts green. New decisions: DECISION_LOG §12 (G15, B1–B13).

Progress: [██████░░░░] 56%

## Blockers / Concerns
- ESCO v1.2.1 CSVs must be downloaded by hand into data/esco/v1.2.1/ before the real taxonomy build (README).
- drafts/ and reports/ missing on disk; research-report citations unchecked (all [U]).
- Project done 2027-02-26, submission 2027-04-09 (confirmed); scope cut per DECISION_LOG §11.
- Supervisor to confirm hypotheses (H1–H5, H7), synthetic-first evaluation and the date.
