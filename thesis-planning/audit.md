# Audit of the Praxisprojekt Kanban simulator

19 December 2026. Revision `5063c9c` (2 September 2026) plus three uncommitted file changes already present. **Nothing in the Praxisprojekt was changed.** Every claim below was checked by reading the code and, where marked "tested", by running it on a copy.

## Verdict

**Keep it and repair it.** The core is sound: limits on tasks per column were never broken in 500 tested steps, the page draws cards safely, and all 32 tests pass. But beyond the six fixes already in the plan (K1–K6), this audit found **three new problems that must be fixed** before the board is used in the thesis. One of them silently stops the simulation.

| Group | Meaning | Count | Effort |
|---|---|---|---|
| **Must fix** | Wrong results, a frozen board or a data leak in the thesis demo | 6 known + 3 new | K1–K6 as planned; new ones about 2.25 h |
| **Untangle** | Works, but confusing or fragile. Clean up while fixing | 9 | about 2.2 h |
| **Can wait** | Real, but does not touch thesis results | 7 | after the thesis |
| **Nice to have** | Not wrong, would make it better | 6 | only if time is left |
| **Leave out** | Not worth doing for this thesis | 6 | never, for now |

## What is good

| Checked | Result |
|---|---|
| Limits per column | Never exceeded in 500 tested steps |
| Card drawing (`script.js` 176–211) | Uses `textContent` only, so a card title can never run as code. This matters once titles come from a CV |
| File serving (`app.py` 28–30) | `send_from_directory` blocks paths such as `../` |
| Server address (`app.py` 112) | Bound to 127.0.0.1, not reachable from other computers |
| Clock | Rolls over correctly (9.50 → 10.00), 48 steps per working day |
| Tests | 32 of 32 pass on a clean copy (26 server, 6 browser). The test setup restores the settings file after each test |

## 1. Must fix

### Already in the plan (part 5)

| No. | Problem | Fix |
|---|---|---|
| K1 | Columns are processed Backlog → Done, so work is pushed | Process Done → Backlog |
| K2 | A finished task keeps its worker one extra step (tested: every column takes 11 steps instead of 10) | Free the worker when the task finishes |
| K3 | A column accepts tasks without a free worker; only the first card may leave | Free slot **and** free worker; any finished card leaves, oldest first |
| K4 | Every column takes 10 steps; settings can't change it | One time per column |
| K5 | Cards are "Task 123" and never run out | Fixed list of 24 titles |
| K6 | Engine waits in real time inside a thread | `simulate()` returns all steps at once |

### New: N1 to N3

**N1. The server accepts any setting, and a bad one silently kills the engine.** *Tested.*

The page checks the inputs, but the server checks nothing (`app.py` 77–99). The engine then converts every value with `int()` (`Kanban.py` 258, 264).

| Sent to the server | What happened |
|---|---|
| Limit "2.5" | Engine thread crashed (`ValueError`). The clock stopped, the page kept showing the old board, and **Start** answered "Simulation already running" |
| `{}` (no values) | Crash (`TypeError`) |
| A broken settings file | Crash (`UnboundLocalError`, line 249–258: `new_config` is never set) |
| Workers −1 in Development | Accepted. **0 tasks finished in 300 steps**, against 52 with 2 workers |
| 50 000 characters of junk | Saved to `config.json` with status 200 |

During this audit a leftover bad settings file also made an unrelated browser test fail. It only passed after the file was restored, which shows how easily this happens.

*Fix:* check the values in `/update-config` before saving: whole numbers, limits 1 to 20, workers 1 to 10, speed 0.1 to 2.0, no other keys. Answer 400 otherwise. Use a schema, as the thesis rules require. About 1.5 h with tests.

**N2. Any website can read the board and change the settings.** *Tested.*

`CORS(app)` (`app.py` 14) allows every origin. A request from `https://any-website.example` was allowed for both reading `/board` and posting `/update-config`. Today the board holds made-up tasks, so the risk is small. **Once a CV profile is on the board, any page open in the same browser could read it.**

*Fix:* delete `CORS(app)` and the `flask-cors` package. The page is served by the same Flask server (`script.js` line 11), so it does not need CORS. About 15 minutes.

**N3. Stop then Start forgets the settings.** *Tested.*

Set the Analysis limit to 2, start, stop, start again: the engine was back at **5**, while the page still showed 2. `main()` rebuilds the board with defaults (`Kanban.py` 362) and only reads the saved settings when the "updated" flag is set (365), and that flag was cleared at the first run. A demo run after a reset would silently use the wrong settings.

*Fix:* always load the last valid settings when a run starts. About 30 minutes.

## 2. Untangle

These work today, sometimes by accident. Clean them up while doing the fixes above, not separately.

| No. | Where | What is tangled | Fix |
|---|---|---|---|
| U1 | `config.json`, `export.json` | Tracked by Git but rewritten by every run, so the project always shows changes (it does now) | Stop tracking both; keep a `config.example.json` |
| U2 | `TESTS/__pycache__` | Four compiled files were committed before the ignore rule. The last line of `.gitignore` is saved in a different encoding (harmless, line 1 covers it) | Remove them from Git; delete the broken line |
| U3 | `app.py` 3, 78; `api_service.py` 142–160 | Three functions called `update_config`. The route replaces the imported one, which is broken (`col.wip_limit` does not exist) and never used | Delete the one in `api_service.py` |
| U4 | `Kanban.py` 267–277 | Settings changes are logged only if the speed "changed". It works because the page sends the speed as text, and "1.1" never equals 1.1. Send a number and changes stop being logged | Log every change, outside the `if` |
| U5 | `script.js` 158 | HTML names don't match the columns: `col-doing-4` is Testing, `col-testing` is Done | Name them after the columns |
| U6 | `Kanban.py`, `app.py` | Unused imports (`random`, `datetime`), unused variables (`running`, `paused`, `initial_gen`, `average_cycle_time_column`), unused `test_board()`, 49 `print` lines, one on every board request (two lines per second). The variable `id` hides Python's own `id()` | Delete; rename `id` to `next_id` |
| U7 | `Kanban.py` 383, 279–326 | Averages are recalculated six times per step, once per column; only the last one counts. Correct by accident | Calculate once per step |
| U8 | `Praxisprojekt.md` | Two lines. No instructions to install, run or test | Five short sections |
| U9 | `TESTS/conftest.py` | Tests use the real settings file, and the browser tests share one server, so one test's leftovers can break another | Give tests their own temporary folder |

## 3. Can wait

Real problems that do not affect the thesis numbers. Do them after the thesis.

| No. | Where | Problem | Note |
|---|---|---|---|
| W1 | `Kanban.py` 169–170 vs 196 | The export records the Backlog wait in **steps**, every other column in **minutes**, under the heading "Minutes". *Tested:* task 6 shows [7, 200, 110, 110, 110]; the real Backlog wait is 70 minutes | One-line fix. **Becomes must-fix if any CSV number goes into the thesis** |
| W2 | `script.js` 26–29 | Speed "2.0x" is 11 times faster than "1.0x", not twice (1.1 s against 0.1 s per step) | Goes away with K6 |
| W3 | `Kanban.py` 83–101, 239–277 | The engine thread changes the board without the lock while the server reads it with the lock | Rare; goes away with K6 |
| W4 | `api_service.py` 32–37 | Pause while stopped answers `null` (*tested*) | Return a status |
| W5 | `script.js` hold to reset | Reset needs a mouse held for 3 seconds; no keyboard or touch | Accessibility |
| W6 | `index.html` 7–8 | Bootstrap and icons load from a CDN, so the page needs the internet and contacts jsdelivr | Host the two files locally if the defence room may be offline |
| W7 | `api_service.py` 163–244 | The whole history is rewritten to `export.json` every half second; the CSV can be half a second old | Goes away with K6 |

## 4. Nice to have

Only if time is left after week 9. None of these is needed for a good grade.

| Idea | Why it helps |
|---|---|
| Tests for the pull rule and for N1–N3 | Today no test checks that a card waits for a free worker. One test per fix stops it from coming back |
| Show "3 / 5" and the worker count in each column header | The reader sees the limit and the bottleneck at a glance |
| A small flow chart (CFD) under the board after a run | The standard Kanban picture; makes the worker-placement result easy to see |
| Keyboard: Space to start or pause, Esc to close dialogs | Matches what users expect |
| Put the settings and revision into the CSV export | Each export says how it was made |
| One input for the time of each column | Makes K4 visible on the page instead of only in the settings file |

## 5. Leave out

Tempting, but not worth the time for this thesis.

| Idea | Why not |
|---|---|
| A variable number of board columns | The thesis uses six fixed columns. Six is written in four places (`Kanban.py` 356, `app.py` 108, `script.js`, `index.html`), which is fine for this purpose |
| Live updates over WebSockets | K6 returns all steps at once, so neither polling nor live updates are needed |
| Rewriting the engine (classes, global variables, a simulation library) | The audit says repair. A rewrite would need its own validation chapter |
| Changing the metric definitions (for example throughput per part-day) | The thesis compares runs with each other; a shared definition is enough |
| Reworking the daily CI job | It runs the same tests; nothing in the thesis depends on it |
| Rewriting `CHANGES.md` and `AUTOMATED_TESTING_STRATEGY.md` (950 lines) | Not read by examiners; describe the tests in the thesis instead |

## Order of work

1. **Week 7, together with K1–K6:** N1, N2, N3, and U1–U9 while the files are open. About 4.45 h on top of the planned fixes.
2. **Before writing results:** decide whether any number comes from the CSV. If yes, W1 becomes a must-fix.
3. **After the thesis:** W2–W7 and anything from "Nice to have".

## How this was checked

- Read in full: `Kanban.py`, `app.py`, `api_service.py`; read the parts of `script.js`, `index.html`, `export_service.py` and the tests that matter.
- Ran on a copy, never on the project: all 32 tests, two scripts that drove the engine directly, and the server's test client for settings, reset, CORS and pause.
- Times are rough estimates for one person who knows the code.
