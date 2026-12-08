# Roadmap: Proebezeit (February plan)

## Overview
Engine first, then data, intake, UI, evaluation (overnight runs), code freeze 2027-02-26, writing until submission 2027-04-09.
Detail and cut list: `docs/06_roadmap.md`, `docs/DECISION_LOG.md` §11.

## Phases
- [ ] **Phase 0: Setup** - repo, CI, supervisor e-mail (12-09 → 12-11)
- [ ] **Phase 1: Pilot A** - 4-column engine + hand test (12-12 → 12-16)
- [ ] **Phase 2: Engine complete** - scenarios, rework, blocking, swarming, CRN, validation, Pilot B (12-17 → 01-03)
- [ ] **Phase 3: Experiments** - rotation, sensitivity (01-04 → 01-08)
- [ ] **Phase 4: Data layer** - ESCO, own tables, index; 30 synthetic CVs (01-09 → 01-13)
- [ ] **Phase 5: CV intake** - gate → sealer + baseline arms (01-14 → 01-27)
- [ ] **Phase 6: UI + export** - 4 screens, corkboard, CSV, PDF (01-28 → 02-07)
- [ ] **Phase 7: Evaluation** - H1–H5, H7, Pilot C (02-01 → 02-19); build buffer + code freeze (02-20 → 02-26)
- [ ] **Phase 8: Writing** (02-27 → 03-26) + writing buffer (03-27 → 04-09)

## Phase Details
### Phase 1: Pilot A
**Goal**: smallest engine reproducing the hand calculation
**Depends on**: Phase 0
**Requirements**: SIM-01
**Success Criteria**:
  1. Done at 5, 8, 11 h
  2. Freeze 2 card-h; Stage B starvation 2/11
  3. D_CFD 24 item-h (from t = 0, backlog included)
**Plans**: TBD

(Other phases: "Done when" in docs/06_roadmap.md.)
