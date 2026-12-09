# Every number in Proebezeit, explained from zero

Guide mode: **Beginner Full Runtime Code Walkthrough, focused on metrics and scores** (the user asked
for every metric: what it means, where it is computed, a worked example, why it is right or could be
wrong, and what is guessed). Language: English.

Output depth policy: no length limit. Each metric has the same five parts, so you can jump to one
metric and read only that.

Companion files in this folder:

- `hand_calculations.pdf`: one small board worked through on paper, every metric by hand.
- `check_example.py`: recomputes that paper example and compares it with the engine (prints
  `all equal`).

## Evidence legend

- **Confirmed**: shown directly in the code, a schema, a test or a config file (with file and line).
- **Runtime verified**: I ran the repo's own code and quote its output (commands in Section 7).
- **Static inference**: my reading of the code; not proven by a test or a run.
- **Unknown**: cannot be decided from the code (often because the feature is not built yet).

Line numbers refer to commit `2d8114f` on branch `p0-p4`.

---

## Contents

1. [The 5-minute picture: what has been built](#1-the-5-minute-picture-what-has-been-built)
2. [Where the numbers come from (workflow map)](#2-where-the-numbers-come-from-workflow-map)
3. [The two example boards used everywhere](#3-the-two-example-boards-used-everywhere)
4. [Board metrics (the simulation engine)](#4-board-metrics-the-simulation-engine)
5. [Speed, forecasts and experiment scores](#5-speed-forecasts-and-experiment-scores)
6. [CV-extraction evaluation scores](#6-cv-extraction-evaluation-scores)
7. [How to check any number yourself](#7-how-to-check-any-number-yourself)
8. [Docs versus code: mismatches found](#8-docs-versus-code-mismatches-found)
9. [Unknowns and things that need runtime verification](#9-unknowns-and-things-that-need-runtime-verification)

---

## 1. The 5-minute picture: what has been built

Proebezeit asks one question: **if a worker whose experience comes from a CV is placed at a certain
spot on a Kanban board, does the flow of work change?** To answer it without real people, the
project simulates a board.

The words you need:

| Word | Plain meaning |
|---|---|
| **Card** | One piece of work (a ticket, a part, a lesson). Has a size: S, M or L. |
| **Stage / column** | A step the card must go through, e.g. *Development* then *Testing*. Before the stages is the **Backlog** (waiting to start), after them is **Done**. |
| **WIP limit** | "Work in progress" limit: the most cards a stage may hold at once. |
| **Seat** (S1, S2, …) | One worker position in a stage. A seat works on one card at a time. |
| **CV seat** | A seat whose speed comes from months of experience (from a CV, or typed in as a demo). All other seats are *synthetic*: always base speed. |
| **Pull** | A card moves to the next stage only when that stage has a free place. Nobody pushes work forward. |
| **Closed batch** | All cards are in the Backlog at hour 0; no new cards arrive. The run ends when all are Done. |
| **Run** | One simulation from hour 0 until every card is Done (or a limit is hit). |
| **Seed** | The number that fixes all random choices. Same seed = identical run. |
| **Event** | A moment where something changes (a card finishes, moves, starts). Between events nothing changes. |
| **Arm** | One board setup in an experiment, e.g. "CV seat in Development". The **baseline** arm has no CV seat. |

What exists in code today (**Confirmed**):

1. **Simulation engine** (`src/proebezeit/sim/engine.py`): runs a board and measures it.
2. **Board lab** (Flask API `src/proebezeit/app/api.py` + browser `frontend/`): plays a run back on a
   corkboard with charts.
3. **Experiments** (`src/proebezeit/experiments/`): run many seeds per arm and compare arms with
   statistics.
4. **Evaluation helpers** (`src/eval/`): scoring for the CV-reading part (that part itself, P5, is
   not built yet).

---

## 2. Where the numbers come from (workflow map)

### Overall goal

Turn a board setup plus a seed into numbers that describe how work flowed, then compare setups.

### Workflows

| Workflow | Start | Input | Output | Expanded here |
|---|---|---|---|---|
| A. Board lab run | browser form → `POST /api/board/runs` | `BoardRunRequest` (stages, WIP, seats, seed, CV seat) | frames (one per event), final `RunMetrics`, card records, CSVs | yes |
| B. Rotation experiment | `run_rotation()` in `experiments/runner.py` | board, worker profile, rule set, number of runs | one `ArmResult` per arm: verdicts per measure | yes |
| C. Forecast | `GET /api/board/runs/<id>/forecast` | run, frame, items or blocks | likelihood table + actual outcome | yes |
| D. Extraction evaluation | `eval/scorer.py`, `eval/stats.py` | predicted vs gold CV entries | precision/recall/F1, p-values | yes (formulas only; the pipeline that feeds it is not built) |

### Runtime stages of workflow A (where each metric is born)

| # | Stage | File / function | Consumes | Produces |
|---|---|---|---|---|
| 1 | Validate request | `app/schemas.py` `BoardRunRequest` | JSON from the form | typed request (bad input → 400 `E_VALIDATION`) |
| 2 | Build board | `app/api.py` `build_board` | request | `BoardConfig` |
| 3 | Pre-draw randomness | `sim/crn.py` `Draws.make` (line 43) | seed, cards, stages | arrays of random numbers |
| 4 | Simulate | `sim/engine.py` `Engine.run` (line 514) | config, draws | events, accumulators |
| 5 | Measure while running | `Engine._advance` (line 195) | time step `dt` | areas: WIP, D_CFD, freeze, blocked, seat-state hours |
| 6 | Snapshot per event | `Engine._frame` (line 387) | engine state | frame with live metrics |
| 7 | Final numbers | `Engine._metrics` (line 573) | accumulators, cards | `RunMetrics` (`models/sim.py` line 126) |
| 8 | Compact + series | `sim/playback.py` `compact_all`, `series` (line 87) | frames | smaller frames, 161-point series |
| 9 | Render | `frontend/js/dashboard.js`, `board.js`, `app.js` | JSON | charts, tables (mostly display only) |
| 10 | Export | `app/api.py` `run_csv` (line 243) | run | CSV with rounded values |

**The one idea behind all time-based metrics (Confirmed, `engine.py` 195–219).** Nothing changes
between two events. So before jumping to the next event time `t`, the engine adds
`value × (t − previous time)` to an "area" for every quantity. An average over time is then just
`area ÷ total time`. That is exact, with no sampling.

```python
# engine.py lines 196-199
dt = t - self.t
if dt > 0:
    self.wip_area += self._in_stages() * dt          # cards inside stages × hours
    self.dcfd_area += (self.arrived - self.done) * dt  # unfinished cards × hours
```

---

## 3. The two example boards used everywhere

### Example 1: Pilot A (a locked test fixture)

Defined in `src/proebezeit/sim/scenarios.py` `pilot_a()` (lines 75–90), tested in
`tests/reference/test_pilot_a.py`. Two stages: **A takes 2 h**, **B takes 3 h**, WIP limit 1, one
seat each (S1 in A, S2 in B), 3 cards, no randomness.

Timeline (**Runtime verified** from the engine's frames):

| Hour | What happens |
|---|---|
| 0 | Card 1 pulled into A; S1 works on it. S2 has nothing yet: *starved*. |
| 2 | Card 1 moves to B (S2 starts, 3 h). Card 2 pulled into A (S1, 2 h). |
| 4 | Card 2 finished in A, but B is full: **handoff freeze**, S1 *held*. |
| 5 | Card 1 Done. Card 2 moves to B. Card 3 pulled into A. |
| 7 | Card 3 finished in A, B full: freeze, S1 held. |
| 8 | Card 2 Done. Card 3 moves to B. S1 has *no work left*. |
| 11 | Card 3 Done. Run ends: makespan **T = 11 h**. |

Per card (**Runtime verified**, `RunResult.cards`):

| Card | entered A | Done | lead | cycle | worked (`active_h`) |
|---|---|---|---|---|---|
| 1 | 0 | 5 | 5 | 5 | 5 |
| 2 | 2 | 8 | 8 | 6 | 5 |
| 3 | 5 | 11 | 11 | 6 | 5 |

### Example 2: the default Software board, seed 20261111

`industry_board("software")` in `scenarios.py` (lines 41–72): stages *Development* →
*Testing/review*, WIP 3, two seats each (S1, S2 in Development; S3, S4 in Testing), 30 cards, sizes
drawn 40 % S / 40 % M / 20 % L, work times random (log-normal around S = 2 h, M = 4 h, L = 8 h),
20 % chance Testing sends a card back (at most 3 times). Seed 20261111 is the experiments' base seed
(`runner.py` line 21) and the thesis example.

Final numbers of this run (**Runtime verified**): T = 131.72 h, 30 cards done, 68 events, 4 rework
returns. They are used in the examples below.

A third, paper example (Manufacturing, 5 cards, seed 3) is fully worked in `hand_calculations.pdf`.

---

## 4. Board metrics (the simulation engine)

Each metric: **1. What · 2. Where and formula · 3. Example · 4. Accuracy and risks · 5. Evidence notes.**

### 4.1 Makespan T

1. **What.** How long the whole run took, in simulated hours: the time of the last event. Almost
   every other metric divides by it.
2. **Where.** `engine.py` `_metrics` line 574: `T = self.t`. `self.t` is moved forward only in
   `_advance` (line 219). If the run hits the time limit, `_advance(cfg.horizon_h)` (line 536) sets
   T = horizon (default 240 h, `models/sim.py` line 75).
3. **Example.** Pilot A: T = 11 h. Software: T = 131.72 h.
4. **Accuracy.** Exact for drained runs. For a run stopped by the horizon, T is the horizon, not
   "when work finished", so throughput etc. describe an unfinished run. A deadlocked run stops at the
   last event before the deadlock (`test_deadlock_detected`: T = 4 h, 0 cards done). Tests:
   `test_pilot_a.py` (`makespan_h == 11.0`).
5. **Evidence.** Confirmed.

### 4.2 Outcome (drained / deadlocked / capped)

1. **What.** Why the run ended. Only *drained* runs (all cards Done) are used in experiment
   comparisons.
2. **Where.** `engine.py` `run` lines 530–550: no future event → `DEADLOCKED`; next event after the
   horizon → `CAPPED_HORIZON`; more than `event_guard` (250,000) events → `CAPPED_EVENTS`; loop ends
   normally → `DRAINED`.
3. **Example.** Pilot A: drained. Pilot A with an unstaffed stage B: deadlocked
   (`test_engine_rules.py` line 18).
4. **Accuracy.** Tested for all four outcomes (`test_deadlock_detected`, `test_capped_outcomes`).
   Risk: experiments silently drop non-drained pairs (Section 5.4), so a setup that often deadlocks
   could look fine on the remaining runs. The outcome counts are reported next to the verdicts
   (`ArmResult.outcomes`) to make this visible.
5. **Evidence.** Confirmed.

### 4.3 Cards done

1. **What.** How many cards reached Done.
2. **Where.** Live: `self.done` (`engine.py` line 276). Final: `len(done)` (line 606).
3. **Example.** Pilot A 3 of 3; Software 30 of 30.
4. **Accuracy.** Exact counter.
5. **Evidence.** Confirmed.

### 4.4 Throughput

1. **What.** Finished cards per hour. Higher = the board delivers faster.
2. **Where.** Final: `engine.py` line 607, `throughput_per_h = cards_done / T`. Live (per frame):
   line 473, `done / t` with `t` = the current time ("so far").
3. **Example.** Pilot A: 3 ÷ 11 = **0.2727 cards/h**. Software: 30 ÷ 131.72 = **0.2278 cards/h**
   (shown as 0.23 on the Dashboard).
4. **Accuracy.**
   - Units: cards per *simulated* hour.
   - Edge case: `t = 0` returns 0.0 instead of dividing by zero (line 473).
   - In a horizon-capped run it is "cards done ÷ 240 h", which mixes finished and unfinished work.
   - Display rounds to 2 decimals (`fmt2`, `frontend/js/format.js` line 3), the CSV to 3
     (`api.py` line 265).
   - Tested indirectly through Little's law (`test_littles_law_every_run`) and against queueing
     theory (`test_queueing.py`: a closed line matches Mean Value Analysis within 3 %).
5. **Evidence.** Confirmed.

### 4.5 WIP now and average WIP

1. **What.** WIP now = cards inside the stages at this moment (not Backlog, not Done). Average WIP =
   the same, averaged over time. Too much WIP usually means cards wait more.
2. **Where.**
   - Now: `_in_stages()` (`engine.py` line 172), shown as `metrics.wip` (line 481).
   - Average: `wip_area` grows by `WIP × dt` in `_advance` (line 198); final `avg_wip = wip_area / T`
     (line 614); live `wip_area / t` (line 474).
3. **Example (Pilot A).** WIP is 1 on [0, 2), 2 on [2, 8), 1 on [8, 11). Area = 1·2 + 2·6 + 1·3 =
   17 card-hours. Average = 17 ÷ 11 = **1.545 cards** (**Runtime verified**: 1.5454…).
   Software: **5.04 cards**.
4. **Accuracy.** Exact (piecewise-constant area, no sampling). A rework return can push a stage
   above its WIP limit for a while (DECISION_LOG G15, `engine.py` lines 351–353), so "WIP now" can
   exceed the sum of WIP limits. Tested: `test_pilot_a.py` line 26.
5. **Evidence.** Confirmed.

### 4.6 Lead time

1. **What.** For one card: hours from arriving in the Backlog to reaching Done. It is what a customer
   feels: "how long from asking to getting".
2. **Where.**
   - Per card: `done_t − arrival` (`engine.py` line 441 live, 562 record, 576 final).
   - `arrival` is 0 for every card in a closed batch (lines 517–519), so lead time = the hour the
     card reached Done.
   - Mean: `lead_mean` (line 491). Percentiles: see 4.8.
3. **Example.** Pilot A: 5, 8, 11 h; mean 8 h. Software: mean **75.67 h**, longest 131.72 h.
4. **Accuracy.**
   - Only *finished* cards count. Mid-run, the slowest cards are still unfinished, so live lead
     times are biased low ("survivorship").
   - Because everyone arrives at 0, lead time mostly measures *position in the queue*: card 30
     always waits longest. This is a property of the closed batch, not of the people.
5. **Evidence.** Confirmed.

### 4.7 Cycle time

1. **What.** For one card: hours from entering the **first stage** to Done. The time actually spent
   on the board, without the Backlog wait.
2. **Where.** `done_t − entered` (`engine.py` lines 442–446, 563–565, 577). `entered` is set once,
   when the card is pulled from the Backlog (line 362). A rework return does **not** reset it.
3. **Example.** Pilot A: 5, 6, 6 h (mean 5.67). Software: mean **22.12 h**.
4. **Accuracy.** Same "finished cards only" caveat. A card sent back for rework keeps its first
   entry time, so its cycle time includes the rework loop, which is intended. Tested:
   `test_pilot_a.py` line 25 (cycle times 5, 6, 6 → sum 17).
5. **Evidence.** Confirmed.

### 4.8 Percentiles p50 / p70 / p85 / p95 and the SLE

1. **What.** "p85 cycle time = 28.6 h" means 85 % of finished cards took 28.6 h or less. p50 is the
   median. Kanban teams use p85 as a **service level expectation (SLE)**: "85 % of items are done
   within X". The 95 % line shows the slow tail.
2. **Where and formula.** `numpy.percentile` with its default *linear* method (`engine.py` lines
   449–450 live, 579–580 final). Sort the n values y(1) ≤ … ≤ y(n), then for share q:

   ```text
   h  = 1 + (n − 1) · q
   Pq = y(⌊h⌋) + (h − ⌊h⌋) · ( y(⌊h⌋+1) − y(⌊h⌋) )
   ```

   This equals Excel's `PERCENTILE.INC`.
3. **Example.**
   - Pilot A, lead times 5, 8, 11:
     - p85: h = 1 + 2 × 0.85 = 2.7, so 8 + 0.7 × (11 − 8) = **10.1 h**.
     - p95: h = 2.9, so **10.7 h**.
     - p50: **8 h**.
     - All **Runtime verified**.
   - Software, 30 cycle times: h = 1 + 29 × 0.85 = 25.65, so p85 lies between the 25th value
     (24.56 h) and the 26th (30.73 h): 24.56 + 0.65 × 6.17 = **28.57 h** (engine: 28.5689).
4. **Accuracy.**
   - With few cards, percentiles jump: with 3 cards "p95" is just an interpolation between the two
     largest values.
   - Other tools may use a different percentile method (e.g. "nearest rank"), so the same data can
     give slightly different p85 values elsewhere.
   - Empty list → `None` live / `NaN` final, shown as "–".
   - Only p50/p85/p95 are in `RunMetrics`; p70 exists only in frames (lines 483, 487).
   - Tested: `lead_p50 == 8.0` (Pilot A); the hand check covers p50/p85/p95.
5. **Evidence.**
   - Confirmed: the formula.
   - My design choice, not a Kanban rule: the line colours (50 % orange, 70 % olive, 85 % green solid,
     95 % teal, `dashboard.js` line 24).

### 4.9 WIP age (average and oldest) and the Aging chart

1. **What.** For a card still in progress: hours since it entered the first stage. A card much older
   than the p85 cycle time is at risk of being late.
2. **Where.** `ages = [t − entered]` for unfinished cards that have entered (`engine.py` line 455);
   `age_avg` (line 493) and `age_max` (line 494); per card `age` (line 408). The Aging chart
   (`dashboard.js` `aging`, lines 251–282) plots each card's `age` per column with the cycle-time
   percentile lines.
3. **Example.**
   - Pilot A at hour 4: card 1 entered at 0 (age 4) and card 2 at 2 (age 2), so the average is
     **3.0 h**.
   - Software at hour 63.2: the 6 cards in progress are 52.44, 14.73, 13.08, 9.05, 8.22 and 0.0 h
     old. Average **16.25 h**, oldest **52.44 h**. The oldest card is far above the run's final p85
     cycle time (28.6 h), though still below p95 (61.7 h), so it is the one at risk.
4. **Accuracy.** Exact. Includes frozen and blocked cards (they are "in progress"). Before the first
   pull it is `None`.
5. **Evidence.** Confirmed.

### 4.10 Flow efficiency

1. **What.** The share of a card's lead time during which somebody was actually working on it. The
   rest is waiting (Backlog, queues, freeze, blocked). Typical real teams are low (often 15–40 %).
2. **Where.**
   - `active_h` grows by the service time each time a work step finishes (`engine.py` line 235).
   - Final: `flow_eff = Σ active_h of done cards ÷ Σ lead times` (line 615).
   - Live: line 475.
3. **Example.**
   - Pilot A: each card was worked 2 + 3 = 5 h, so 15 ÷ (5 + 8 + 11) = 15 ÷ 24 = **62.5 %**.
   - Software: 405.50 ÷ 2270.20 = **17.9 %**, so 82.1 % of the time cards were waiting.
4. **Accuracy.**
   - It is a ratio of *sums*, not the average of per-card ratios. Long cards weigh more; this is
     the usual Kanban definition.
   - Rework time counts as work (the card *was* being worked).
   - The Backlog wait is in the denominator, so in a closed batch flow efficiency mostly reflects
     the batch size.
   - Bounded 0–1: `test_littles_law_every_run` asserts `0 < flow_eff <= 1`.
   - Pilot A asserts exactly 15/24.
5. **Evidence.** Confirmed.

### 4.11 Time in column and the stage heatmap

1. **What.** Average hours a card spends in a stage, split into *queue* (waiting to be started),
   *active* (being worked), *freeze* (finished, waiting for room downstream), *blocked*.
2. **Where.**
   - `_advance` adds `dt` per card to `stage_state[i][state]` (`engine.py` lines 200–213).
   - Time in column: `stage_avg_h = Σ all state hours of stage ÷ cards that reached the stage`
     (lines 495–500), where `reached` counts cards whose `max_loc ≥ i` (line 456).
   - The Cycle Time → Heat Map view draws `stage_state_h` (`dashboard.js` `stageHeat`).
3. **Example.**
   - Pilot A, stage A: active 6 + freeze 2 = 8 card-hours, 3 cards, so **2.67 h**. Stage B:
     9 ÷ 3 = **3.0 h**.
   - Software: Development **12.10 h** (queue 121.4, active 180.9, freeze 60.6 card-h), Testing
     **10.03 h**.
4. **Accuracy.**
   - Mid-run it divides by cards that *reached* the stage while still counting the time of cards
     sitting there. That is why it rises while cards wait (at Pilot A hour 4, stage A shows 2.0 h).
   - A card that returns for rework is counted once in `reached` but adds time on each visit. So
     "per card" means "per distinct card".
   - Rounded to 3 decimals in the frame (line 496).
   - Not directly asserted by a test. The hand check (`check_example.py`) does not cover it either;
     the PDF section "Time in column" does it on paper. **Static inference** that it is right.
5. **Evidence.** The formula is Confirmed; correctness is not covered by a test.

### 4.12 Blocked time

1. **What.** Card-hours spent blocked by something outside the board (e.g. waiting for another
   team). Only the Education preset uses blocking (15 % chance, mean 4 h,
   `scenarios.py` lines 28–34).
2. **Where.** At the start of a work step a pre-drawn number decides whether the card is blocked
   (`engine.py` lines 295–311); during `_advance` `block_area += dt` per blocked card (line 208);
   final `block_h` (line 620).
3. **Example.** Pilot A and Software: **0** (no blocking configured).
4. **Accuracy.** Whether the seat waits with the card depends on `block_holds_worker` (DECISION_LOG
   D12). Tested: `test_blocking_releases_or_holds_worker`.
5. **Evidence.** Confirmed.

### 4.13 Rework returns

1. **What.** How many times a finished card was sent back to the previous stage (e.g. Testing found
   a bug).
2. **Where.** When a step finishes, `rework_u[card, stage, attempt] < rework_p` decides a return,
   at most `rework_max` times per card (`engine.py` lines 240–247), and `rework_count += 1`
   (line 247).
3. **Example.** Pilot A 0; Software seed 20261111: **4**.
4. **Accuracy.** Exact counter. Tested: `test_software_rework_happens_and_is_capped` (with
   probability 1 and max 2, exactly 2 × 10 returns).
5. **Evidence.** Confirmed.

### 4.14 Seat states and worker time

1. **What.** Every hour of every seat is put into exactly one of six boxes:

   | State | Meaning |
   |---|---|
   | busy | working on a card in its home stage |
   | swarming | (CV seat only) working on a card in a later stage |
   | held | has a card but cannot work: card frozen or blocked |
   | wip_capped | free, but its home column is full of cards nobody can start |
   | starved | free, home has nothing to start, but work still exists upstream |
   | no_work_left | free and nothing is left upstream either |

2. **Where.** `_classify` (`engine.py` lines 175–188); `_advance` adds `dt` to the current box
   (lines 214–216). Exported as `worker_state_h` (lines 505–508) and the Worker-time CSV (`api.py`
   lines 305–313, percent = hours ÷ T).
3. **Example (Pilot A, Runtime verified).**
   - S1: busy 6, held 2, no_work_left 3. S2: busy 9, starved 2.
   - Each seat adds up to 11 = T.
   - Software: S3 starved 11.79 h, S4 starved 22.24 h, S1 held 27.08 h.
4. **Accuracy.** The boxes always add up to T for every seat (asserted in `test_pilot_a.py` line 36).
   The order of checks matters: a seat holding a card is *held* even if the card is blocked, never
   *starved*.
5. **Evidence.** Confirmed.

### 4.15 Stage utilisation

1. **What.** The share of a stage's seat time that was spent working there.
2. **Where.** `stage_busy[at] += dt` for busy or swarming seats at the stage they are working in
   (`engine.py` lines 217–218); `util = stage_busy ÷ (home seats × T)` (lines 596–598).
3. **Example.** Pilot A: A 6 ÷ 11 = **54.5 %**, B 9 ÷ 11 = **81.8 %**. Software: Development
   **68.7 %**, Testing **85.3 %**.
4. **Accuracy.** The numerator also counts a *swarming* CV seat working in that stage, but the
   denominator counts only the stage's *home* seats. So in principle utilisation can go above 100 %.
   **Static inference**; I did not see it happen: the maximum over 200 seeds of a swarming setup was
   97.4 % (**Runtime verified**). Not directly asserted by a test.
5. **Evidence.** Formula Confirmed (DECISION_LOG B5 says the same); the >100 % possibility is
   inference.

### 4.16 Bottleneck

1. **What.** The stage that limits the board: the one with the highest mean utilisation in the
   baseline.
2. **Where.** `experiments/aggregate.py` `bottleneck` (lines 132–139): the mean of `stage_util` over
   drained baseline runs; ties go to the earlier stage.
3. **Example.** In the single Software run above Testing is busier (85.3 %), but over 60 seeds the
   mean puts **Development** first (**Runtime verified**, `run_rotation(…, 60)`). One seed is not
   enough to name a bottleneck.
4. **Accuracy.** Depends on the number of runs; returns `None` if no baseline run drained. Tested:
   `test_mild_dev_expert_changes_flow_and_csv_is_flat` (only that it returns a valid stage id).
5. **Evidence.** Confirmed.

### 4.17 S_up (starved share), study measure 1

1. **What.** The share of all staffed seat time in which seats were *starved*: free, wanting work,
   but nothing ready at home while work still sat upstream. High S_up = downstream people waiting
   on upstream. This is one of the three measures the thesis compares (hypothesis H7).
2. **Where.**
   - Board: `s_up = Σ starved hours of all seats ÷ (number of seats × T)` (`engine.py` lines
     591–592, 616); live per frame (lines 439–440, 477).
   - Per stage: `stage_s_up` = starved hours of the stage's home seats ÷ (home seats × T)
     (lines 599–601).
3. **Example.**
   - Pilot A: S2 starved 2 h; 2 seats × 11 h = 22 seat-h, so 2 ÷ 22 = **9.1 %**. Stage B alone:
     2 ÷ 11 = **18.2 %**.
   - Software: (11.79 + 22.24) ÷ (4 × 131.72) = 34.03 ÷ 526.89 = **6.46 %**.
4. **Accuracy.**
   - Exact. Tested: Pilot A asserts stage B = 2/11 exactly (as a fraction).
   - Interpretation risk (**Static inference**, seen in the experiment in 5.4): lower S_up is
     labelled "better", but S_up also drops when a stage gets *slower*, because its seats then
     always have work waiting. A drop in S_up does not by itself mean better flow; read it with
     throughput and D_CFD.
5. **Evidence.** Confirmed (DECISION_LOG B4 and the engine docstring line 17 agree).

### 4.18 Handoff freeze, study measure 2

1. **What.** Card-hours that *finished* cards spent waiting because the next stage was full. While
   frozen, the card keeps its place and its seat is held. It measures friction at handoffs.
2. **Where.** A card in state `DONE_WAIT` adds `dt` to `freeze_area` (`engine.py` lines 204–206);
   final `freeze_h` (line 617). Per stage in `stage_state_h[..]["freeze"]`. Each card's current wait
   is `wait` (line 412).
3. **Example.** Pilot A: card 2 froze from 4 to 5, card 3 from 7 to 8, so **2 card-hours**.
   Software: **60.63 card-hours**, all in Development.
4. **Accuracy.** Exact. Tested: `test_pilot_a.py` line 21 (`freeze_h == 2.0`). Unit is card-hours:
   two cards frozen for 1 h = 2.
5. **Evidence.** Confirmed.

### 4.19 D_CFD, study measure 3

1. **What.** The area between two lines of the cumulative flow diagram: "cards arrived so far" and
   "cards done so far". In plain words: the total unfinished-card-hours of the run. Smaller = work
   got done sooner. Measure for hypothesis H5.
2. **Where.** `dcfd_area += (arrived − done) × dt` (`engine.py` line 199); final `d_cfd` (line 618).
3. **Example.**
   - Pilot A: 3 unfinished cards for 5 h, 2 for 3 h, 1 for 3 h, so 15 + 6 + 3 = **24 item-hours**.
     That is exactly 5 + 8 + 11, the sum of the lead times.
   - Software: **2270.2**, which equals its sum of lead times, 2270.2.
4. **Accuracy.**
   - Exact. For a finished closed batch D_CFD must equal the sum of lead times; the engine checks
     this (4.20).
   - The Backlog is included (counting from t = 0, DECISION_LOG C12), so D_CFD is dominated by
     queue order in a closed batch.
   - Tested: Pilot A `d_cfd == 24.0`; `test_queueing.py` uses D_CFD ÷ cards to reproduce the
     M/M/1 and tandem-queue waiting times within 5 %.
5. **Evidence.** Confirmed.

### 4.20 Self-checks: Little's law gap and the D_CFD check

1. **What.** Two numbers that should be zero. If they are not, a card was counted in the wrong
   place. **Little's law:** average WIP = throughput × average cycle time.
2. **Where.**
   - `littles_law_err = |wip_area − Σ cycle| ÷ Σ cycle` (`engine.py` lines 585–587).
   - `dcfd_check_err = |dcfd_area − Σ lead| ÷ Σ lead` (lines 588–590).
   - Both are only computed for drained runs (NaN otherwise).
   - The Dashboard says "holds" if the gap is below 10⁻⁶ (`dashboard.js` lines 127–128).
3. **Example.**
   - Pilot A: area 17 = 5 + 6 + 6, so the gap is **0**.
   - Software: 0.2278 × 22.121 = 5.0382 = average WIP; gap **3.4 × 10⁻¹⁶** (floating-point noise).
4. **Accuracy.** Tested on every seed 0–19 of all three industries (`test_littles_law_every_run`,
   gap < 10⁻⁹). It is an identity for a drained closed batch, so it tests the bookkeeping, not the
   realism.
5. **Evidence.** Confirmed.

### 4.21 Cumulative flow diagram (CFD) data

1. **What.** Over time: how many cards have arrived, reached each stage, reached Done. The bands
   between the lines show where cards are.
2. **Where.**
   - `cfd = {arrived, reached[i], done}` per frame (`engine.py` lines 466–470); `reached[i]` = cards
     whose furthest stage is ≥ i (line 456).
   - `playback.series` (lines 87–112) samples it on a regular grid of 161 points (`points=160` gives
     161 values: 0 to 160). Each point takes the last event at or before that time; nothing is
     interpolated.
3. **Example.** Pilot A at hour 5: arrived 3, reached A 3, reached B 2, done 1.
4. **Accuracy.** The grid can skip very short states between two grid points; the CSV timeline
   (one row per event) has every value.
5. **Evidence.** Confirmed.

### 4.22 Throughput run chart and throughput histogram (computed in the browser)

1. **What.**
   - Run chart: cards finished in each block of time.
   - Histogram: how many blocks finished 0, 1, 2, … cards. A wide spread means uneven delivery.
2. **Where.**
   - Block length: the first of 2, 4, 8, 12, 24, 48 h that gives at most 24 blocks (`dashboard.js`
     `mount`, line 84).
   - Run chart counts (`throughput`, lines 308–336); the average line = the engine's throughput ×
     block length (line 328).
   - Histogram: only *complete* blocks (`tpHist`, lines 363–388).
3. **Example.**
   - Software: 131.72 ÷ 8 = 16.5 ≤ 24, so 8 h blocks. Cards per block:
     0, 1, 2, 1, 2, 3, 2, 1, 0, 3, 2, 3, 2, 1, 3, 3, 1.
   - Average line 0.2278 × 8 = **1.82 cards per block**.
4. **Accuracy.**
   - This is counting in the browser, which the project rule "client never computes metrics"
     allows only for binning (DECISION_LOG B14). The counts use the engine's `done_t`, so they are
     exact.
   - The last block of the run chart may be partial (it ends at T), so it can look low.
   - No automated test of the browser code. **Static inference** that it is correct, plus a visual
     check in the browser.
5. **Evidence.** Code Confirmed; no test.

### 4.23 Cycle-time and lead-time histograms (browser)

1. **What.** How many finished cards fall into each time range.
2. **Where.**
   - Bin width = `nice(max value, 12).step` (`charts.js` lines 48–54): the first of 1, 2, 2.5, 5, 10
     × a power of ten that is ≥ max ÷ 12.
   - Counting: `dashboard.js` `hist`, lines 338–361.
3. **Example.** Software: longest lead time 131.7 h ÷ 12 = 10.98, so lead bins are **20 h**; longest
   cycle time 71.1 ÷ 12 = 5.9, so cycle bins are **10 h** (**Runtime verified** with the same
   formula in Python).
4. **Accuracy.** A value exactly on a bin edge goes to the higher bin (`Math.floor`). Not tested
   automatically.
5. **Evidence.** Confirmed code; no test.

### 4.24 Seat inspector: shares, ↑↓ trend and effective output

1. **What.** Clicking a seat shows its busy / starved / held shares so far, an arrow (↑ ↓ →)
   comparing with 8 h earlier, and its **effective output**.
2. **Where.** `frontend/js/app.js` `renderSeat` (lines 410–447; `TREND_H` on line 387):
   - share = (state hours ÷ current time), using the engine's `worker_state_h`;
   - the arrow is ↑ if the share rose by ≥ 1 percentage point since the frame 8 h earlier
     (`TREND_H = 8`), ↓ if it fell by ≥ 1, → otherwise;
   - output = `1000 ÷ factor_milli` when working (`app.js` line 432; `board.js` line 13).
3. **Example.**
   - A CV seat with factor 900 shows **1.1×** (1000 ÷ 900 = 1.111).
   - A novice CV seat (factor 1250) shows **0.8×**.
4. **Accuracy.**
   - The arrow is a small computation in the browser (a difference of two engine values). It is
     display only, but strictly speaking it is client-side arithmetic.
   - Rounded to whole percent and one decimal for output.
   - Not tested.
5. **Evidence.** Confirmed code; no test.

---

## 5. Speed, forecasts and experiment scores

### 5.1 Speed factor from experience (stage fit)

1. **What.** How fast a CV seat works in a stage, from months of experience in that stage. Stored as
   an integer "milli factor" that multiplies the work time: **1000 = base**, **900 = takes 0.9× the
   time** (faster), **1250 = takes 1.25×** (slower).
2. **Where and formula.**
   - Bands: `data/seed/experience_rule.csv`, read by `tables.factor_for_months` (`data/tables.py`
     lines 102–109).
   - Status: `data/stage_fit.py` `stage_fit` (lines 17–39):
     - months ≥ 3 → **ELIGIBLE**, band factor;
     - 0 < months < 3 → **INELIGIBLE**, novice factor;
     - 0 → **UNKNOWN** (no evidence), novice factor.
   - The engine applies it as `duration = base time × factor ÷ 1000` (`engine.py` line 318,
     `models/sim.py` lines 66–67).

   | Rule set | 0–5 months | 6–23 | 24–59 | 60+ | novice (0–2 or none) |
   |---|---|---|---|---|---|
   | off-v1 | 1000 | 1000 | 1000 | 1000 | 1000 |
   | mild-v1 | 1150 | 1000 | 900 | 850 | 1250 |
   | steep-v1 | 1350 | 1100 | 800 | 700 | 1250 |

3. **Example (Runtime verified, `stage_fit`).**
   - 30 months in Development: mild-v1 **900**, so an M card of base 4 h takes 3.6 h (output 1.11×);
     steep-v1 **800**.
   - 2 months: INELIGIBLE, **1250** under mild and steep, **1000** under off-v1.
   - 3 months under steep-v1: ELIGIBLE but **1350**, slower than a novice (1250). This is the known
     "steep inversion", kept on purpose (DECISION_LOG D2/D4).
4. **Accuracy.**
   - Integers avoid rounding in hashes.
   - The bands are **assumptions, not measured**: that is why three rule sets exist and results must
     agree under mild and steep (5.6).
   - Tested: `test_stage_fit_rules` (72 months mild → 850; 3 months steep → 1350; 2 months → 1250
     INELIGIBLE; off-v1 → 1000).
5. **Evidence.** Confirmed. Whether months of experience really change speed like this is a
   modelling assumption (Unknown in reality).

### 5.2 Swarming eligibility

1. **What.** A CV seat with nothing to do at home may help a *later* stage, but only one where it is
   ELIGIBLE (≥ 3 months).
2. **Where.** `experiments/rotation.py` `cv_seat` (lines 38–72): `swarm_to` = downstream stages with
   status ELIGIBLE; custom stages never qualify. The engine swarms only when the seat is free and
   its home queue is empty (`engine.py` lines 376–384).
3. **Example.** A profile with Development 72 months and Testing 1 month, CV seat in Development:
   `swarm_to = ()`, so swarming never happens. That is why the swarm and no-swarm arms in 5.4 give
   identical numbers. With Testing 12 months: `swarm_to = ("sw_testing_review",)`.
4. **Accuracy.** Tested: `test_cv_swarms_only_into_eligible_downstream`,
   `test_swarming_only_cv_and_downstream`.
5. **Evidence.** Confirmed.

### 5.3 Monte Carlo forecasts: How Many and When

1. **What.** Two planning questions, answered by replaying the run's own past throughput 10,000
   times:
   - **How Many:** how many cards will be finished in the next N blocks of 8 h?
   - **When:** how long until the next N cards are done?
2. **Where and formula.** `src/proebezeit/sim/forecast.py`:
   - **History** (`history_blocks`, lines 49–59): cards finished in each *complete* 8 h block before
     now.
   - **One trial:** pick blocks at random from the history (with replacement).
     - How Many: add N picks (line 124).
     - When: keep picking until N cards are reached; the result is (blocks needed) × 8 h
       (lines 94–103).
   - **Reading the 10,000 sorted results x(1) ≤ … ≤ x(n)** for likelihood q:
     - When = x(⌈n·q⌉) (line 110): at least q of the trials finished *within* this time.
     - How Many = x(⌊n·(1−q)⌋+1) (line 125): at least q of the trials delivered *at least* this
       many.
   - Seed: `SeedSequence([run seed, 9001, frame])` (line 63).
   - The API (`api.py` lines 199–238) adds **actual**: what really happened later in the same run.
3. **Example (Runtime verified; it matches what the browser showed).**
   - Software run, frame 40, hour 76.56. Complete 8 h blocks so far: 0, 1, 2, 1, 2, 3, 2, 1, 0
     (12 cards).
   - 15 cards are done at that moment; the 3 finished in the unfinished block 72–76.56 are not in
     the history.
   - When for 10 cards: 50 % **64 h**, 70 % **72 h**, 85 % **80 h**, 95 % **88 h**; actual **38.0 h**.
   - How Many in 3 blocks: 50 % **4**, 70 % **3**, 85 % **2**, 95 % **1** card; actual **6**.
   - `hand_calculations.pdf` checks the rule exactly on a 3-block history.
4. **Accuracy.**
   - It assumes the future looks like the sampled past blocks. In a closed batch the pace changes
     (the start is slow, there is a busy middle, and the end tails off as the board empties), so the
     forecast was pessimistic here (actual 38 h against 64 h at 50 %).
   - When values are whole multiples of 8 h (block resolution).
   - Needs ≥ 3 complete blocks and at least one finished card, otherwise no forecast (lines 71–78).
   - Trials needing more than 2,000 blocks count as "not reached".
   - Tested: `tests/reference/test_forecast.py` (8 tests, including an exact enumeration of all
     outcomes that must equal the Monte Carlo values).
5. **Evidence.** Confirmed. That this kind of forecast is "standard Kanban practice" comes from
   Kanban literature and tool guides, not from this code.

### 5.4 Experiment comparison: relative difference and bootstrap interval

1. **What.** For each measure, how much an arm differs from the baseline, in percent, with a 95 %
   range of plausible values.
2. **Where.** `experiments/aggregate.py`:
   - `compare` (lines 105–129): keeps only seeds where *both* arms drained;
   - `paired_rel_ci` (lines 69–89):

   ```text
   rel = (mean_arm − mean_base) / mean_base
   repeat 2,000 times: draw the run indices with replacement (pairs stay together),
                       recompute rel on that resample
   CI  = 2.5th and 97.5th percentile of the 2,000 values   (seed 20261208)
   ```

   - Measures and their minimum meaningful difference (MMD), lines 34–40:

   | Measure | MMD | Better when |
   |---|---|---|
   | d_cfd | 5 % | lower |
   | throughput_per_h | 5 % | higher |
   | s_up | 5 % | lower |
   | lead_p85 | 5 % | lower |
   | freeze_h | 10 % | lower |

   - Also `s_up_pp` = the S_up difference in percentage points (line 128).
3. **Example (Runtime verified).**
   - Setup: Software, mild-v1, 60 runs per arm, base seed 20261111. CV profile: Development 72
     months, Testing 1 month.

   | Arm | Measure | Baseline | Arm | rel | 95 % CI | Verdict |
   |---|---|---|---|---|---|---|
   | CV in Development | D_CFD | 1824.7 | 1745.0 | −4.37 % | [−5.14 %, −3.64 %] | inconclusive |
   | | throughput | 0.2467 | 0.2573 | +4.30 % | [+3.40 %, +5.26 %] | inconclusive |
   | | S_up | 11.63 % | 10.10 % | −13.2 % | [−15.5 %, −10.9 %] | better |
   | | lead p85 | 97.84 h | 94.03 h | −3.89 % | [−4.87 %, −2.90 %] | negligible |
   | | freeze | 28.88 | 34.11 | +18.1 % | [+13.0 %, +24.3 %] | worse |
   | CV in Testing (1 month, so a novice) | throughput | 0.2467 | 0.2352 | −4.65 % | [−5.18 %, −4.12 %] | inconclusive |
   | | S_up | 11.63 % | 9.66 % | −16.9 % | [−18.7 %, −15.3 %] | better |
   | | freeze | 28.88 | 38.54 | +33.5 % | [+29.1 %, +38.3 %] | worse |

   - Read the Testing row with 4.17 in mind: a *slower* novice in Testing gives lower S_up (marked
     "better") while throughput drops.
   - Pairing check: `x` vs `1.1·x` gives rel = +10.0 % with CI [+10.0 %, +10.0 %] (every resample is
     exactly 10 %).
4. **Accuracy.**
   - Uses a relative difference of *means*, so a few long runs can dominate.
   - If the baseline mean is 0, rel is undefined (NaN, verdict "undefined"); tested in
     `test_paired_rel_ci_zero_base_and_seed_fixed`.
   - Pairs where either arm did not drain are dropped, which could hide a bad arm; outcome counts
     are reported separately.
   - The bootstrap is seeded, so repeated calls give identical intervals.
   - 60 runs is a test size. The protocol talks about many more runs per arm (Section 8).
5. **Evidence.** Confirmed.

### 5.5 Verdict: better / worse / negligible / inconclusive / undefined

1. **What.** A one-word reading of the interval against the MMD.
2. **Where.** `aggregate.py` `verdict` (lines 92–102):
   - **negligible**: whole CI inside (−MMD, +MMD);
   - **better**: whole CI beyond +MMD in the good direction;
   - **worse**: whole CI beyond MMD in the bad direction;
   - **inconclusive**: anything else;
   - **undefined**: CI is NaN.
3. **Example.**
   - Test cases in `test_verdicts`: [+6 %, +10 %], MMD 5 %, higher is better → better; [−4 %, +4 %] →
     negligible; [−1 %, +8 %] → inconclusive.
   - From 5.4: lead p85 [−4.87 %, −2.90 %] is clearly not zero, but it sits inside ±5 %, so
     **negligible** by definition: "real but smaller than we decided matters".
4. **Accuracy.**
   - The words depend entirely on the chosen MMD (5 % / 10 %, "default — adjustable").
   - "Negligible" does not mean "no effect".
   - Tested: `test_verdicts`.
5. **Evidence.** Confirmed (DECISION_LOG B7).

### 5.6 Null control and robustness across rule sets

1. **What.**
   - **Null control:** under off-v1 the CV seat works at base speed, so every arm *without
     swarming* must come out negligible. If not, the setup itself is biased.
   - **Robust:** mild-v1 and steep-v1 give the same verdict; otherwise the finding is
     "assumption-dependent".
2. **Where.** `experiments/sensitivity.py` `null_control_ok` (lines 20–21) and `robustness`
   (lines 24–29).
3. **Example.** `test_off_v1_null_control_is_exactly_baseline`: 40 runs, every relative difference
   is exactly 0.0.
4. **Accuracy.** A swarming arm can differ even under off-v1, because swarming itself changes the
   flow (docstring lines 3–5).
5. **Evidence.** Confirmed. Note the mismatch with doc 07 in Section 8.

### 5.7 Topology code and seed (identifiers, not metrics)

- `topo` (shown next to the seed) = the first 8 hex characters of SHA-256 over industry, cards, CV
  position, rule set, swarming, and per stage: type, WIP, seats, rework %, demo months. Stage names
  and ids are left out (`api.py` `topology_hash`, lines 98–111). Same topo + same seed = same run.
  Confirmed; tested by `test_rename_keeps_the_seeded_run` in `tests/app/test_board_lab_api.py`.
- Seed: every random number comes from `SeedSequence([seed, stream])` with a separate stream per
  kind of draw (`sim/crn.py` lines 27–56). This keeps paired arms on identical cards and times.
  Tested: `test_draws_depend_only_on_seed_and_shape`, `test_pilot_b_crn_pairing`.

---

## 6. CV-extraction evaluation scores

These functions exist and are tested, but the CV-reading pipeline that will produce predictions (P5)
is **not built yet**. All examples are the repo's test fixtures.

### 6.1 IoU of line ranges and matching

1. **What.** How much a predicted CV entry overlaps a true ("gold") entry, by line numbers. 1 = same
   lines, 0 = no overlap.
2. **Where.** `src/eval/scorer.py`:
   - `iou` (lines 62–68): overlap ÷ union of inclusive line ranges;
   - `match` (lines 71–81): Hungarian algorithm (`scipy.optimize.linear_sum_assignment`) on cost
     1 − IoU; pairs below IoU 0.5 are dropped.
3. **Example.** Lines 1–4 vs 3–6: overlap 2 lines (3, 4), union 6 lines (1–6), so IoU **2/6 = 0.333**
   (`test_iou_edges`). That is below 0.5, so they would not count as a match.
4. **Accuracy.**
   - Hungarian finds the globally best pairing (`test_hungarian_prefers_global_optimum`).
   - Line numbers must be ≥ 1 and in order, otherwise `ValueError` (`test_invalid_range_rejected`).
5. **Evidence.** Confirmed.

### 6.2 Precision, recall, F1 and macro field F1

1. **What.**
   - **Precision:** of what was predicted, how much is right.
   - **Recall:** of what is true, how much was found.
   - **F1:** their harmonic mean.
   - **Macro field F1:** the average F1 over the fields (title, employer, start, end, type,
     category, ESCO).
2. **Where.** `scorer.py`:
   - `PRF` (lines 39–59): P = TP ÷ (TP + FP), R = TP ÷ (TP + FN), F1 = 2PR ÷ (P + R); 0 when a
     denominator is 0.
   - `score_cv` (lines 90–126): for a matched pair, equal values → TP; different values → FP (if
     predicted) and FN (if gold set). Unmatched entries count their fields as FP or FN.
   - `macro_field_f1` (lines 129–132): mean over fields that have any value.
3. **Example (`test_field_counts_pilot_fixture`, Runtime verified).**
   - Setup: gold has 3 entries; the prediction has 2, one with the wrong category.
   - Entries: TP 2, FP 0, FN 1, so P 1.0, R 0.667, F1 **0.8**.
   - `role_category_id`: TP 1, FP 1, FN 2, so P 0.5, R 0.333, F1 **0.4**.
   - `start_ym` and `entry_type`: F1 0.8 each.
   - Macro = (0.8 + 0.8 + 0.4) ÷ 3 = **0.667**.
4. **Accuracy.**
   - A wrong value counts twice (FP and FN), which is strict on purpose.
   - Fields never set anywhere are left out of the macro average, so a CV with few fields is
     averaged over fewer fields.
   - Tested: `test_scorer.py` (6 tests).
5. **Evidence.** Confirmed; doc 07 H2/H4 describe the same IoU ≥ 0.5 and the 7 fields.

### 6.3 Bootstrap CI, paired bootstrap, permutation test, McNemar, Holm

| Score | Plain meaning | Where (`src/eval/stats.py`) | Example (Runtime verified) |
|---|---|---|---|
| Bootstrap CI of a mean | a range of plausible means from resampling the values | `bootstrap_ci`, lines 16–30 | values 0.6, 0.7, 0.8, 0.9, 1.0, seed 1, 2,000 resamples: mean **0.80**, CI **[0.68, 0.92]** |
| Paired bootstrap | the same on per-CV differences a − b | `paired_bootstrap_ci`, lines 33–40 | length mismatch raises an error |
| Paired permutation p | how often randomly flipping the sign of each difference gives an effect as large as the observed one | `paired_permutation_p`, lines 43–59 (with the +1 correction) | 20 pairs all differing by 1, 2,000 flips: **p = 0.0005** (= 1 ÷ 2001, the smallest possible) |
| McNemar exact p | compares two methods on the same items: only the items where they disagree count | `mcnemar_exact_p`, lines 62–71 | A right / B wrong on 6 items, never the reverse: **p = 0.03125**; split 1 vs 6: **p = 0.125** |
| Holm adjustment | makes p-values stricter when several hypotheses are tested together | `holm`, lines 82–91 | [0.01, 0.04, 0.03] → **[0.03, 0.06, 0.06]** |

Accuracy: all seeded (`DEFAULT_SEED = 20261208`). Edge cases are tested in `test_stats.py`: an empty
list raises an error, constant values give a zero-width CI, identical arms give p = 1, and McNemar
with no disagreement gives p = 1.

Evidence: Confirmed. Which hypothesis uses which test comes from doc 07, section 2 (H1 McNemar, H2
permutation, H4 bootstrap); no code connects them yet (**Unknown** until P5).

### 6.4 Embedding similarity for the ESCO shortlist

1. **What.** Ranks ESCO job titles by how similar their meaning is to a job title from a CV, so a
   person can pick from the top 10.
2. **Where.** `src/proebezeit/data/embed_index.py` `LabelIndex.search` (lines 67–80):
   - vectors are L2-normalised, so the dot product is the cosine similarity;
   - results are sorted high to low (ties: lower row first);
   - one result per URI, top 10.
3. **Example (toy vectors, Runtime verified).** A query in direction (1, 1, 0) against labels (1, 0, 0)
   and (0, 1, 1) gives cosine **0.707** and **0.500**, so the first label ranks higher.
4. **Accuracy.** Depends on the e5 model (not run here). The ranking is deterministic for fixed
   vectors. No test of real model output in CI (it needs the optional model).
5. **Evidence.** The code is Confirmed; the quality of the shortlist is **Unknown**.

### 6.5 Profile scores that exist only in documents (not in code)

`WorkerInputV1` (`models/worker_input.py` lines 29–41) has fields for months, recency, evidence
level 0–3, corroboration count, variety count and **variety HHI** (stored × 10⁶). Their formulas
are written in `docs/03_architecture_security_schemas.md` section 8. For example:

```text
HHI = Σ (m_i / M)²
```

That is the share of each occupation's months, squared and summed: 1.0 means all experience is in
one occupation, and lower means more spread.

**No code computes any of them yet.** The only place they are filled is the demo profile, with zeros
(`experiments/profiles.py` line 22). Evidence: **Unknown / not implemented**. They do not affect any
board number today; speed uses only stage months (5.1).

---

## 7. How to check any number yourself

From the repository root, in PowerShell:

```powershell
.venv\Scripts\python ronancalculations\check_example.py
```

This compares 24 hand-calculated values with the engine and prints `all equal`.

```powershell
.venv\Scripts\python -m pytest tests/reference tests/experiments tests/eval -q
```

This runs the metric tests: Pilot A, Little's law, queueing theory, forecasts, verdicts, scorer and
stats. The `slow` queueing tests are included.

In the board lab, the **Export CSV → Run summary** file lists every final metric with unit and
meaning. **Timeline** has one row per event, for redoing area calculations in a spreadsheet.

Numbers in this guide marked "Runtime verified" were produced with the repo's own functions:
`run_board(pilot_a(), 0)`, `run_board(industry_board("software"), 20261111)`,
`run_rotation(…, "mild-v1", 60)`, `forecast.when/how_many`, `score_cv`, the `stats` functions and
`stage_fit`.

---

## 8. Docs versus code: mismatches found

| # | Docs say | Code does | Status |
|---|---|---|---|
| 1 | doc 07: "robust = holds under all three" rule sets | `sensitivity.robustness`: robust when **mild and steep** agree; off-v1 is a separate null control | Mismatch. DECISION_LOG B8 agrees with the code, and the DECISION_LOG wins over older docs. Fix doc 07's wording. |
| 2 | doc 07: H5–H7 "10,000 runs per arm" | `run_rotation(runs_per_arm=…)` has no default; tests use 40–60 | **Unknown** what the final experiments will use; the CPU plan (F3) suggests fewer. |
| 3 | CLAUDE.md: "client renders, never computes metrics" | The browser counts block throughput, histogram bins and the seat ↑↓ arrow | Allowed for binning by B14; the arrow is small display arithmetic. Minor. |
| 4 | Stage utilisation "≤ 100 %" (implied by "share") | Numerator includes swarming CV time, denominator only home seats | Could exceed 100 % in principle (4.15); not observed. |
| 5 | "Lower S_up = better" (MEASURES table) | Also drops when a stage becomes slower | Interpretation caveat (4.17, 5.4), not a bug. |
| 6 | scenarios.py docstring: timings are "placeholders until calibrated" | Hours in every example are placeholder values | Absolute hours are not real-world; only comparisons between arms are meaningful. |

---

## 9. Unknowns and things that need runtime verification

- **Profile matrix scores** (months union, recency, evidence, corroboration, variety, HHI): designed
  in doc 03 but not implemented (6.5).
- **H1 identical-output rate, H3 injection success rate, H4 wall time:** defined in doc 07; no code
  computes them yet.
- **Final experiment size** (runs per arm) and therefore the final CI widths.
- **Utilisation above 100 %:** possible by the formula; not seen in 200 seeds of one setup. A
  dedicated test would settle it.
- **Time in column** and all browser-side charts (4.11, 4.22–4.24) have no automated test; they were
  checked by hand and in the browser only.
- **Real-world validity** of the experience bands and the work-time distributions: assumptions by
  design (three rule sets), not measured.
- **ESCO shortlist quality** depends on the embedding model, which is not exercised in CI.
