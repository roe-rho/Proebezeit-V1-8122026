# Requirements: Proebezeit

**Defined:** 2026-12-08
**Core Value:** Deterministic, verifiable CV-to-profile extraction on a CPU-only laptop, bridged to queueing simulation.

## v1 Requirements (full text: docs/02_requirements.md)

### Simulation (SIM)
- [ ] **SIM-01**: Pilot A reproduces Done 5/8/11 h, freeze 2 card-h, starvation 2/11, D_CFD 24 item-h
- [ ] **SIM-02**: Scenarios (deterministic, lognormal + rework, exponential + blocking), 1–6 stages, WIP 1–20, workers 1–12
- [ ] **SIM-03**: CRN draws indexed [card, stage, attempt]; Pilot B identical draws
- [ ] **SIM-04**: Outcomes drained/deadlocked/capped_horizon/capped_events; Little's Law per run
- [ ] **SIM-05**: Validation vs M/M/1, Jackson tandem, MVA closed line
### Experiments (EXP)
- [ ] **EXP-01**: Auto-rotation × swarming on/off vs all-synthetic baseline
- [ ] **EXP-02**: Sensitivity off/mild/steep
- [ ] ~~EXP-03~~: Team mode — future work (Feb plan)
### Data (DATA)
- [ ] **DATA-01**: ESCO v1.2.1 import de+en with essential/optional and ISCO-08
- [ ] **DATA-02**: Own versioned tables + deterministic DB hash
- [ ] **DATA-03**: e5-small embedding index
### Intake (CV)
- [ ] **CV-01**: Gate, text/OCR, normalisation, hidden-text flags
- [ ] **CV-02**: Segmentation then per-entry pointer calls with locked Ollama options
- [ ] **CV-03**: Verifier, date parser, offsets, matrix, sealer, audit log, cache
### UI
- [ ] **UP-01..08, RV-01..09, IN-01..06, RS-01..09** (docs/02 §A3)
### Export (EX)
- [ ] **EX-01**: Export CSV on every screen, any time (partial during a running batch)
- [ ] **EX-02**: CSV dialect + injection guard
- [ ] **EX-03**: PDF profile & simulation report after the simulation finishes
- [ ] **EX-04**: PDF has no name, CV text or scores; disclaimer on every page
- [ ] **EX-05**: Deterministic PDF content
### Evaluation (EVAL)
- [ ] **EVAL-01**: 30 synthetic CVs frozen + hashed; ≤ 10 real optional
- [ ] **EVAL-02**: H1–H4 with pre-registered thresholds; H5, H7 with MMD
- [ ] **EVAL-03**: Pilot C hardware benchmark
### Non-functional
- [ ] **NFR-HW-01, NFR-DET-01, NFR-PRIV-01, NFR-A11Y-01, NFR-UX-01**

## Out of Scope
Personality/soft skills, truth checking, real hiring, .docx, cloud, multi-user, upstream swarming, logo design.

## Traceability
Phase mapping in `.planning/ROADMAP.md`.
