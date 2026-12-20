<h1>Thesis implementation plan</h1>

17 December 2026. This document goes with the revised exposé. It says what to build, with which tools and why, and in which order. The fixes to `Kanban.py` were tested on a copy. The Praxisprojekt itself has not been changed.

**Parts:** 1 Product requirements (PRD), 2 App flow, 3 UI/UX design brief, 4 Technical requirements and tech stack (TRD), 5 Audit of `Kanban.py`, 6 Backend schema, 7 Build order and tests, 8 Figures for the thesis, Annex with the tested code.

## 1. Product requirements (PRD)

**Problem.** Software can read a CV in the wrong order. An LLM may then attach a skill to the wrong job, or treat a planned skill as a used one.

**Product.** A local web page turns a CV into ordered text without layout templates or a fixed number of columns, lists every skill with its context and proof, and shows on a Kanban board where that person could help. A separate benchmark measures how correct the extraction is.

| ID | Requirement | Done when |
|---|---|---|
| **R1** | Accept English and German PDFs with selectable text, up to 10 MB and 5 pages | A three-column CV works without a special setting |
| **R2** | Extract every skill with type of experience, employer or course, dates and proof | Every skill shown links to existing text in the CV |
| **R3** | Reject invalid claims and say why | The page shows the number rejected and the reasons |
| **R4** | Show the reading order | Numbered boxes appear on the CV page |
| **R5** | Place one extra worker by E1 skills only | A CV without E1 evidence places nobody |
| **R6** | Play a pull-based board with and without the worker | Both completed-task totals are shown |
| **R7** | Run and resume 708 LLM runs and 240 keyword runs | Restarting never repeats a saved run |
| **R8** | Score all methods with the same code | One command rebuilds every results table |

R1 to R6 are the demonstration. R7 and R8 are the research, so they come first if time is short.

**Not included:** scans, other languages, ranking applicants, rating company size, editing or approving skills, user accounts, training a model, RAG, retry loops.

**Privacy.** An uploaded CV is read by the local LLM only, kept in memory and never saved. The cloud LLM receives only the fictional benchmark CVs.

## 2. App flow

<div class="flow"><span>Choose CV</span><i>→</i><span>Reading</span><i>→</i><span>Skills and proof</span><i>→</i><span>Place worker</span><i>→</i><span>Play board</span><i>→</i><span>Compare totals</span></div>
<p class="cap">Figure 1. The main path. Everything happens on one page.</p>

| Step | User does | App does |
|---|---|---|
| **1 Choose CV** | Drops a PDF or picks a sample | Checks type, size, pages and text |
| **2 Reading** | Waits, or presses Cancel | Orders the text, calls the local LLM, checks the answer; shows the step and seconds |
| **3 Skills** | Selects a skill, or switches on "Reading order" | Highlights the proof, or shows numbered boxes on the CV |
| **4 Place worker** | Chooses which column is slow | Puts the worker in the slowest column they may join, and explains why |
| **5 Play board** | Uses Start, Pause, Stop and Speed | Plays 36 steps, starting in the same state every time |
| **6 Compare** | Reads the result | Shows completed tasks with and without the worker |

### When something goes wrong

| Case | Message | Next step offered |
|---|---|---|
| Not a PDF, or too large | "Choose a PDF up to 10 MB and 5 pages." | Choose another file |
| No selectable text | "This PDF is a scan. Use one with selectable text." | Choose another file |
| Ollama is not running | "The local model is not running. Start Ollama, then try again." | Try again |
| Invalid LLM answer | "The model's answer could not be used." | Try again, or use keyword search |
| No E1 skill | "No practical experience found, so no worker was added." | Play the board without a worker |
| No suitable column | "These skills have no matching column on this board." | Play the board without a worker |

In the app, the user may start a failed reading again. In the benchmark, a failed answer is counted and never repeated.

## 3. UI/UX design brief

**Goal.** An examiner who has never seen the tool understands within a minute which skill was found, what proves it and what it changed.

**Direction.** Keep the Praxisprojekt design: dark background, light cards, six columns, controls at the top. Add one CV panel above the board. The controls and columns are already where people expect them, so there is no reason for a redesign.

<div class="wire">
<div class="w1">Kanban Simulator</div>
<div class="wr"><div><b>1 CV</b><br>Drop a PDF here<br><u>Choose file</u><br><br>Samples: Sidebar, Columns, German<br>☐ Reading order</div><div><b>2 Skills found</b><br>Code review: used, Nordwind, 2024<br>Python: used, Nordwind, 2024<br>Docker: planned<br>1 claim rejected: proof not found</div><div><b>3 Proof in the CV</b><br>"… <mark>I reviewed pull requests</mark> for the billing team …"<br>Jan 2024 to Jun 2024</div></div>
<div class="wb">Slow column: Review &nbsp;|&nbsp; Worker joins: Review, because of code review &nbsp;|&nbsp; Start &nbsp; Pause &nbsp; Stop &nbsp; Speed</div>
<div class="wc"><div>Backlog<br>#20 Gift cards</div><div>Analysis<br>#18 Login alerts</div><div>Development<br>#16 Sales report</div><div class="on">Review<br>+1 worker</div><div>Testing<br>#13 Address book</div><div>Done</div></div>
<div class="wb">Completed after 36 steps: 9 without the worker, 14 with the worker</div>
</div>
<p class="cap">Figure 2. Sketch of the page. The new parts are the CV panel, the worker line, the task titles and the comparison. Card positions are examples.</p>

### Visual rules

| Element | Value |
|---|---|
| Background, panel | `#0c1020`, `#171b2e` |
| Main text, secondary text | `#f6f7fb`, `#a8b0c3` |
| Cards | `#f7f8fb` with text `#1a2033` |
| Added worker and selected skill | `#26d7c4` outline, always with a text label |
| Error | `#ff6574`, always with a message |
| Font | Inter, then Arial; body text at least 14 px |
| Corners | 14 px on panels, as now |

All values already exist in `style.css`. The text pairs have a contrast of at least 5.9:1, above the 4.5:1 needed for normal text.

### Behaviour

- Show "used", "education", "only listed", "team" or "planned", never the code alone.
- Cards show a number and a title, such as "#7 Invoice download".
- Never rank, score or recommend a person. Show the note "Shows what the CV says, not how well someone works."
- Every control works with the keyboard and has a visible focus outline.
- Colour is never the only signal.
- Below 900 px, panels and columns stack. This breakpoint already exists.
- With reduced motion switched on, cards change column without sliding.

## 4. Technical requirements and tech stack (TRD)

| Module | Job |
|---|---|
| `extract/blocks.py` | Read the PDF into text blocks with positions and IDs |
| `extract/order.py` | P0: vertical, then horizontal sort. P1: recursive X-Y cut |
| `extract/models.py` | Local LLM, cloud LLM and keyword search behind one function |
| `extract/check.py` | Check format, proof, employer text, dates and duplicates |
| `extract/names.csv` | Equivalent skill names in English and German, with a board column if one fits |
| `bench/` | Generate PDFs, check the pipeline, run the LLMs, score, build tables |
| `Backend/Kanban.py` | Existing engine with the fixes from part 5 |
| `app/` | Flask page based on the Praxisprojekt |

**P1 rules.** Find the widest empty horizontal or vertical gap, split there and repeat inside each part. Gap thresholds are relative to the median font size. No column count appears in the code. With no clear gap, return the P0 order and log it. Order each page separately and keep the pages in sequence. Overlapping text, nested tables, floating text boxes and graphical skill bars are known limits.

**Checker rules.** The proof block must exist, the employer or course must appear in the CV text, the start must not be after the end, and duplicates are removed. The checker can't notice a misunderstood sentence.

### Tech stack with reasons

| Choice | Compared with | Reason | Weakness |
|---|---|---|---|
| **Python 3.12** | Java, TypeScript | The existing engine and all PDF and AI tools used here are in Python | Slower, which doesn't matter for this board |
| **Flask** | FastAPI, Django | The Praxisprojekt already uses it. Switching gains nothing for one local user. | No built-in data checks, so Pydantic does this |
| **PyMuPDF** | pdfplumber | Text blocks with positions, a built-in sort for P0, and page images for the numbered boxes | AGPL or commercial licence |
| **ReportLab** | Word templates, Chrome | Exact positions from code. With its `invariant` setting, two runs gave identical files, so fingerprints stay valid. | Layouts are written by hand |
| **Ollama** | llama.cpp or Transformers directly | Runs compressed models with a fixed output format and little setup | Less control over details |
| **Qwen3-4B, Q4_K_M** | See the exposé, section 5 | Fits in 4 GB and has no thinking phase | May be weaker on unclear sentences |
| **GPT-6.1 Terra** | See the exposé, section 5 | Reasoning can be switched off, and the test costs a few dollars | The provider can change it |
| **Pydantic** | Hand-written checks | One definition serves the output format and the checker | One more library |
| **SQLite** | CSV files, PostgreSQL | One file, no server, and a saved run can't be stored twice | One writer at a time, which is enough here |
| **NumPy** | A statistics package | The bootstrap needs only a few lines, and a fixed seed repeats it exactly | Own code must be tested |
| **Plain JavaScript, Bootstrap** | React | The page already exists and needs no build step | Harder to manage if the page grows |
| **One response with all steps** | Polling, WebSocket | The whole board run takes about 1 ms, so there is nothing to wait for | Settings can't change during a run |
| **Server-sent events** | Polling, WebSocket | Reading progress goes only from server to page, and browsers support this directly | One open connection per reading |
| **pytest, Playwright** | Testing by hand | Both are already in the project | Browser tests are slower |
| **SHA-256** | MD5 | MD5 is no longer collision-resistant; SHA-256 is in Python's standard library | Shows changes, doesn't prevent them |
| **Git tag** | Copied folders | Records the exact program version used for the test | None relevant here |

PyMuPDF was not used in the first trial, which read the PDFs with pdfplumber. Confirm its block grouping in week 1. Check its licence before publishing the code. Bootstrap and its icons currently load from the internet; store them locally so the defence works offline.

### Settings and quality requirements

| Area | Requirement |
|---|---|
| Local LLM | `qwen3:4b-instruct-2507-q4_K_M`, temperature 0, fixed seed, `num_ctx` 6144, JSON schema |
| Cloud LLM | GPT-6.1 Terra, reasoning effort `none`, structured output, benchmark only |
| Repeatability | Same input gives the same order, score and board; model digest and prompt version are saved with each run |
| Cost | Expected $1.51 to $3.02 for 336 cloud runs; the runner stops at €10 |
| Security | Server on 127.0.0.1 only, no open CORS, upload limits, CV text shown with `textContent` |
| Secrets | API key in an environment variable, never in code, logs or the database |

CV text is untrusted. The LLM gets no tools, and its answer can only contain the fields in the schema.

## 5. Audit of Kanban.py

**Result:** keep the engine and repair it. Six fixes are required. Together they replace 9 lines and add 54, mostly the task titles and three small functions. Line numbers refer to the current file.

### Required fixes

| No. | Line | Problem | Minimal fix | Why required |
|---|---|---|---|---|
| **K1** | 381 | Columns are processed from Backlog to Done, so work is pushed forward | Process from Done to Backlog | A slot freed downstream can be used in the same step |
| **K2** | 182, 223 | A finished task keeps its worker for one extra step | Free the worker when the task finishes | Every task lost one step in every column |
| **K3** | 163, 188, 199 | A column accepts tasks without a free worker, and only the first card may leave | Ask for a free slot **and** a free worker; let any finished card leave, oldest first | This is the pull rule of the thesis |
| **K4** | 122, 264 | Every working column takes 10 steps, and the settings can't change this | Read a time for each column | Without a slow column, an extra worker changes nothing |
| **K5** | 144, 148 | Cards are called "Task 123" and never run out | Use a fixed list of 24 titles | Every run needs the same work |
| **K6** | 372–398 | The engine waits in real time inside a thread | Add `simulate()`, which returns all steps at once | Allows a fair comparison and removes the need for polling |

### Effect

Both versions used the same settings: a limit of 2, one worker per column and 36 steps. Review took 3 steps and the other columns 2.

| Completed tasks | No extra worker | Extra in Review | Extra in Development |
|---|---|---|---|
| Current engine, with column times set by hand | 8 | 10 | 8 |
| **Repaired engine** | **9** | **14** | **9** |

Limits on tasks per column were never broken in either version. The pull fix is therefore about following the rule and using the worker properly, not about repairing a broken limit.

### Required outside Kanban.py

| File and line | Problem | Minimal fix |
|---|---|---|
| `script.js` 181 | The page writes "Task" and the number itself, and ignores the title | Show number and title |
| `script.js` 410–415 | Three requests every half second, even when stopped. At top speed, the page shows about one step in five. | Remove the three timers; play the steps from one response |
| `app.py` 14 | Any website may call the server, which matters once it holds a CV | Remove open CORS; page and server share one address |
| `app.py`, new | No way to send a profile | Add `POST /api/simulate` |
| Two tests | Expect the name "Task 1" | Expect "Password reset" |

### Found, but not required

| Place | Finding | Why it can wait |
|---|---|---|
| `main()`, 337–367 | Settings are lost when the simulation is started a second time. Confirmed: limit 3 and 1 worker became 5 and 2. | `simulate()` receives all settings each time |
| `tick_manager()`, 83–101 | A day has 49 steps instead of 48, because of decimal rounding | The demo counts steps, not hours |
| `test_board()`, 404–655 | Old manual tests; one uses a field that doesn't exist | Never called by the app |
| `api_service.py`, 142–160 | `update_config()` uses a field that doesn't exist | Never called by the app |
| Global variables | Only one simulation can run at a time | One local user |

**Test result.** With the fixes and the two updated names, all 26 existing tests without a browser pass. The browser tests were not run. In trial runs with each of the four columns as the slow one, the totals were always 9, 14 and 9, and repeated runs were identical.

## 6. Backend schema

### API

| Request | Purpose | Answer |
|---|---|---|
| `POST /api/extract` | Upload a PDF | `202` with `job_id` |
| `GET /api/extract/{job_id}/events` | Follow progress | Server-sent events: step, seconds, then the profile |
| `DELETE /api/extract/{job_id}` | Cancel, or remove the CV from memory | `204` |
| `POST /api/simulate` | Send the profile and column times | Column, both totals and all steps |

Pause, Stop and Speed only control the playback, so they can't change the result. Errors use one format: `{"error": {"code": "no_text", "message": "..."}}`.

### Skill profile

```json
{
  "profile_id": "cv_007",
  "language": "en",
  "claims": [
    {
      "skill": "code review",
      "experience": "E1",
      "place": "Nordwind GmbH",
      "start": "2024-01",
      "end": "2024-06",
      "block_ids": ["b12"]
    }
  ],
  "rejected": [{"skill": "sql", "reason": "unknown_block"}],
  "sha256": "..."
}
```

- `experience`: `E1` personal work, `E2` education, `E3` only listed, `E4` team, `E5` negated or planned
- `place`: employer or course as written in the CV, or `null`
- `start`, `end`: `YYYY-MM`, `YYYY` or `null`; "seit" and "heute" leave `end` empty
- `reason`: `unknown_block`, `unknown_place`, `bad_dates` or `duplicate`
- `sha256`: fingerprint of the claims. The board recalculates it and refuses a profile that doesn't match.

### Benchmark database

One SQLite file holds the fictional CVs, the answer key and every run. Uploaded CVs are never written to it.

```sql
CREATE TABLE cv (
  id              TEXT PRIMARY KEY,
  split           TEXT NOT NULL CHECK (split IN ('practice', 'test')),
  language        TEXT NOT NULL CHECK (language IN ('en', 'de')),
  kind            TEXT NOT NULL CHECK (kind IN ('ordinary', 'layout_dependent')),
  translated_from TEXT REFERENCES cv(id)
);
CREATE TABLE document (
  id     INTEGER PRIMARY KEY,
  cv_id  TEXT NOT NULL REFERENCES cv(id),
  layout TEXT NOT NULL CHECK (layout IN ('A', 'B', 'C', 'D', 'outside')),
  sha256 TEXT NOT NULL,
  UNIQUE (cv_id, layout)
);
CREATE TABLE block (
  document_id INTEGER NOT NULL REFERENCES document(id),
  block_id    TEXT NOT NULL,
  text        TEXT NOT NULL,
  group_id    TEXT NOT NULL,
  page_no     INTEGER NOT NULL CHECK (page_no >= 1),
  x0 REAL, y0 REAL, x1 REAL, y1 REAL,
  PRIMARY KEY (document_id, block_id)
);
CREATE TABLE key_claim (
  id         INTEGER PRIMARY KEY,
  cv_id      TEXT NOT NULL REFERENCES cv(id),
  labeller   TEXT NOT NULL CHECK (labeller IN ('author', 'second', 'agreed')),
  skill      TEXT NOT NULL,
  experience TEXT NOT NULL CHECK (experience IN ('E1', 'E2', 'E3', 'E4', 'E5')),
  place      TEXT,
  start_date TEXT,
  end_date   TEXT
);
CREATE TABLE key_block (
  claim_id    INTEGER NOT NULL REFERENCES key_claim(id),
  document_id INTEGER NOT NULL,
  block_id    TEXT NOT NULL,
  PRIMARY KEY (claim_id, document_id, block_id),
  FOREIGN KEY (document_id, block_id) REFERENCES block(document_id, block_id)
);
```

```sql
CREATE TABLE run (
  id             INTEGER PRIMARY KEY,
  document_id    INTEGER NOT NULL REFERENCES document(id),
  route          TEXT NOT NULL CHECK (route IN ('P0', 'P1')),
  method         TEXT NOT NULL CHECK (method IN ('local', 'cloud', 'keywords')),
  model_version  TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  pass_no        INTEGER NOT NULL CHECK (pass_no BETWEEN 1 AND 5),
  status         TEXT NOT NULL CHECK (status IN ('ok', 'invalid', 'timeout')),
  raw_response   TEXT,
  raw_sha256     TEXT,
  tokens_in      INTEGER,
  tokens_out     INTEGER,
  duration_ms    INTEGER NOT NULL,
  cost_micro_usd INTEGER NOT NULL DEFAULT 0,
  created_at     TEXT NOT NULL,
  UNIQUE (document_id, route, method, model_version, prompt_version, pass_no)
);
CREATE TABLE claim (
  id            INTEGER PRIMARY KEY,
  run_id        INTEGER NOT NULL REFERENCES run(id),
  skill         TEXT NOT NULL,
  experience    TEXT NOT NULL,
  place         TEXT,
  start_date    TEXT,
  end_date      TEXT,
  block_ids     TEXT NOT NULL,
  reject_reason TEXT
);
CREATE TABLE error_review (
  id           INTEGER PRIMARY KEY,
  run_id       INTEGER NOT NULL REFERENCES run(id),
  claim_id     INTEGER REFERENCES claim(id),
  key_claim_id INTEGER REFERENCES key_claim(id),
  field        TEXT NOT NULL CHECK (field IN ('skill', 'experience', 'place', 'dates', 'proof')),
  cause        TEXT NOT NULL CHECK (cause IN ('pipeline', 'llm', 'unresolved')),
  decided_by   TEXT NOT NULL CHECK (decided_by IN ('script', 'author')),
  note         TEXT,
  CHECK (claim_id IS NOT NULL OR key_claim_id IS NOT NULL)
);
```

- `page_no` and the coordinates together locate a block. Coordinates start again on every page.
- `group_id` says which heading or job a line belongs to. It lets a script check the pipeline without AI.
- `UNIQUE` on `run` makes a restart safe: a saved run can't be stored twice.
- `raw_response` is never edited, so scores can always be rebuilt.
- `reject_reason` is empty for valid claims, so results can be reported before and after the checker.
- Cost is a whole number of millionths of a dollar, which avoids rounding errors.
- `error_review` records why each wrong field happened. An extra claim uses `claim_id`, a missed claim uses `key_claim_id`. It feeds the error figure, so it must exist before the test.

**Cause rule** (fixed before the freeze):

| Cause | When |
|---|---|
| Pipeline | A pipeline check failed for a block the claim needs: the block is missing or repeated, or sits under the wrong heading or job |
| LLM | Every block the claim needs passed the pipeline checks, but the answer is still wrong |
| Unresolved | Neither can be shown, for example when the proof spans blocks with mixed results. Reported separately, never moved into either group |

A script decides where the pipeline checks give the answer. The author decides the rest and writes a note.

## 7. Build order and tests

| Week | Hours | Finished when |
|---|---|---|
| 1 | 35 | One CV runs from PDF to score; PyMuPDF confirmed; 10 local runs timed on the ASUS |
| 2 | 35 | The generator makes all four layouts; pipeline checks pass on layout A |
| 3 | 40 | Labelling rules, 36 CVs and answer key written |
| 4 | 35 | P1 and checker finished on practice CVs; local LLM chosen with 36 pilot runs |
| 5 | 30 | Second person has labelled 12 CVs; cause rule fixed; everything frozen with a Git tag; fingerprints sent |
| 6 | 30 | All LLM runs saved, including 6 German CVs |
| 7 | 40 | Scores, error table and leave-one-out check done; `Kanban.py` fixes applied; one CV plays on the board |
| 8 | 35 | Results and method chapters drafted |
| 9 | 35 | Full draft sent for feedback |
| 10 | 35 | Corrections made, submitted |

**Cut in this order if time runs short:** the German check, then the pilot (keep Qwen3-4B). Never cut the answer key, the second labeller, the frozen rules or the error analysis.

### Tests that must pass

1. Every entry in the key maps to a block in all 168 PDFs.
2. P0 and P1 contain the same blocks, with none lost or repeated.
3. P1 groups one, two and three columns correctly, so nothing depends on a fixed number. A two-page CV keeps its pages in sequence. A CV whose rows line up exactly across both columns is still read column by column, because a full-width gap between rows can be wider than the gap between columns.
4. The checker rejects unknown proof, unknown employers, reversed dates and duplicates.
5. The scorer gives F1 = 1 for a perfect answer, 0 for an empty one, and the right value on three cases worked out by hand. A claim with correct context but wrong proof gets no credit.
6. Equivalent names match in both languages.
7. `simulate()` gives 9, 14 and 9 completed tasks, and the same input always gives the same steps.
8. A profile without E1 skills places no worker.
9. A changed profile no longer matches its fingerprint and is refused.
10. An uploaded CV leaves no file or database entry.
11. `sample_size_check.py` gives the same table on every run.
12. On layout A, P0 and P1 give the same text.
13. The leave-one-out check names the CV whose removal changes the conclusion, on a small made-up example.
14. The cause rule labels three made-up errors correctly: one pipeline, one LLM and one unresolved.

**Before starting:** find the second labeller, confirm the graphics card, open an API account, and ask the supervisor about the pass marks, the page limit and how to declare AI help. State in the thesis which parts of the Praxisprojekt existed before and what is new.

## 8. Figures for the thesis

Each figure answers one question. A figure that one sentence can replace is left out. Main results get a figure **and** a table, because exact numbers are checked in tables. Result figures are made by a script from the database, so one command rebuilds them; method figures are drawn in draw.io with one colour per part, used the same way everywhere (for example P1 teal, checker navy).

### Core figures

| # | Chapter | Figure | Question it answers | Made with | Week |
|---|---|---|---|---|---|
| F1 | Method | Pipeline in three panels: reading order, extraction and checking, scoring | How does a PDF become a score? | draw.io | 2 |
| F2 | Method | The four layouts A to D | What changes between test PDFs? | Exists | – |
| F3 | Method | One CV with numbered boxes, P0 next to P1 | What does layout-aware order change? | Script | 2–4 |
| F4 | Method | One answer matched to the key, with correct, extra and missing claims marked | When is a claim correct? | draw.io | 3 |
| F5 | Design | System parts: page, Flask, Ollama, cloud LLM, SQLite, Kanban, and what goes online | What runs where? | draw.io | 4 |
| F6 | Design | Screenshot of the page: CV, skills, proof, board | What does the user see? | Screenshot | 7 |
| F7 | Results | The three comparisons as dots with 95% intervals | Does better order help, and how much of the gap closes? | Script | 7 |
| F8 | Results | Context F1 per layout, for each route and LLM | Where does order matter? | Script | 7 |
| F9 | Results | Errors by cause (pipeline or LLM) and by field | Why does it fail? | Script | 7 |
| F10 | Results | The result with each CV left out once | Do single CVs drive the result? | Script | 7 |

### Optional figures, in order of value

| # | Chapter | Figure | Question it answers | Made with |
|---|---|---|---|---|
| O1 | Introduction | The first-trial CV: "Used at work" beside "Want to learn", read in both orders | Why does reading order matter at all? | draw.io |
| O2 | Results | Type of experience E1 to E5: key against answer, local and cloud | Which types get confused? | Script |
| O3 | Results | Correct claims per cent against cost per CV, local and cloud | Is the cloud gain worth its price? | Script |
| O4 | Design | The pull rule before and after the fix, one card moving between two columns | What did the Kanban fix change? | draw.io |
| O5 | Results | Completed tasks with and without the extra worker | What does one extracted skill change on the board? | Script |
| O6 | Method | Chance of detecting a gain against number of CVs, realistic and harsh case | Why 24 CVs? | Script (from `sample_size_check.py`) |
| O7 | Results | Spread of the 5 repeat runs per CV, local and cloud | How much do answers vary with the same input? | Script |
| O8 | Results | Time per run (median and 95th percentile), local and cloud | Is the local LLM fast enough to use? | Script |
| O9 | Results | Context F1 against number of skills or text blocks per CV | Do longer CVs fail more? | Script |
| O10 | Results | English against German, the six translated CVs | Does German behave the same? (first look only) | Script |
| O11 | Method | Labeller agreement: where the second person differed | How reliable is the answer key? | Script |
| O12 | Annex | Database tables and keys | How are runs and claims stored? | Archify or draw.io |
| O13 | Annex | Reading progress: page, server and LLM over time (server-sent events) | How does the page show progress without polling? | Archify or draw.io |

**Budget:** core figures take about 15 to 20 hours and 5 to 6 pages. Add optional figures only after F7 is final, and stop at about 14 figures in total, so the 68 pages still hold.

<div style="break-before:page"></div>

## Annex: tested code for Kanban.py

These are the three new functions. K1, K2, K4 and K5 are small edits to existing lines.

```python
def can_pull(col):
    c = board_1.columns[col]
    return len(c.tasks) < c.max_tasks and c.workers > 0


def start_work(task, col):
    c = board_1.columns[col]
    task.status = c.processing_time
    task.worker_task = 1
    c.workers -= 1


def simulate(times, workers, wip=2, ticks=36):
    """Play a whole run at once. Returns one snapshot per tick, with no waiting and no threads."""
    global tick, id, clock, day, num_columns
    tick, id, clock, day, num_columns = 0, 0, 9.00, 1, 6
    generate_columns(num_columns)
    board_1.columns[5].max_tasks = len(TITLES)
    for i in range(1, 5):
        c = board_1.columns[i]
        c.processing_time, c.max_tasks = times[i - 1], wip
        c.workers = c.initial_workers = workers[i - 1]
    frames = []
    for _ in range(ticks):
        tick_manager()
        generate_task()
        for i in reversed(range(num_columns)):
            process_tasks(i)
        frames.append([[(t.id, t.name) for t in c.tasks] for c in board_1.columns])
    return frames
```
