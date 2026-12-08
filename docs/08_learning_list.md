# 08 — Learning list (new to software and Kanban)

Ordered by when you need it in the roadmap. **★ = start here.** Time estimates are rough.
Free resources are marked *free*. Check each link once before citing anything in the thesis; this list
is for learning, not the reference list of the thesis (that is in doc 01 §10).

## Week 1 (Phase 0–1): the basics you need right away

| What | Type | Why it matters for Proebezeit | Time |
|------|------|-------------------------------|------|
| ★ **CS50's Introduction to Programming with Python** (Harvard, David Malan) — cs50.harvard.edu/python | video course, *free* | Python from zero: functions, tests, files, classes. Watch lectures 0–5 first. | 10–15 h |
| ★ **The Python Tutorial** — docs.python.org/3/tutorial | reading, *free* | The official reference you'll look things up in daily. | dip in |
| ★ **The Missing Semester of Your CS Education** (MIT) — missing.csail.mit.edu | video, *free* | Shell, Git, debugging — the tools around the code. Watch "Shell", "Version control (Git)", "Debugging". | 4 h |
| **Pro Git** (Chacon & Straub), ch. 1–3 — git-scm.com/book | book, *free* | Commits, branches; you start the repo tomorrow. | 3 h |
| **pytest "Get Started"** — docs.pytest.org | reading, *free* | Pilot A is a test; you'll write it in week 2. | 1 h |

## Weeks 1–3 (Phase 1–2): Kanban, flow and queues

| What | Type | Why | Time |
|------|------|-----|------|
| ★ **The Kanban Guide** — kanbanguides.org | reading, *free*, ~10 pages | The shortest official definition: WIP limits, pull, flow metrics. | 30 min |
| ★ **Henrik Kniberg & Mattias Skarin, *Kanban and Scrum — Making the Most of Both*** (InfoQ, 2010) | short book, *free* PDF | Very visual intro to boards, WIP limits and pull. | 2 h |
| ★ **Eliyahu Goldratt, *The Goal*** (1984) | novel | Bottlenecks explained as a story — exactly your H5. | 6 h |
| **Daniel Vacanti, *Actionable Agile Metrics for Predictability*** (2015) | book | **Most relevant book for you**: CFD, cycle-time scatter, Little's Law, Monte Carlo forecasting — your metric set. | 8 h |
| **David J. Anderson, *Kanban: Successful Evolutionary Change for Your Technology Business*** (2010) | book | The origin of Kanban in software; read ch. 1–6. | 4 h |
| **Gene Kim et al., *The Phoenix Project*** (2013) | novel | IT flow, handoffs and WIP in story form; optional but easy. | 6 h |
| **Businessmap (formerly Kanbanize) knowledge base — Kanban analytics articles** | reading, *free* | The analytics set you're reproducing (CFD, aging WIP, flow efficiency). | 2 h |
| **SimPy documentation — "SimPy in 10 Minutes" + "Topical Guides"** — simpy.readthedocs.io | reading, *free* | The engine library. Do the bank/car-wash examples. | 3 h |

**Harder, for the theory chapter (read selected parts):**
- **Hopp & Spearman, *Factory Physics*** — CONWIP (your closed, pull-based batch), Little's Law, bottlenecks.
- **Mor Harchol-Balter, *Performance Modeling and Design of Computer Systems: Queueing Theory in Action*** (2013) — M/M/1, Jackson networks, MVA: the validation tests in Phase 2.
- **Donald Reinertsen, *The Principles of Product Development Flow*** (2009) — why queues and WIP matter.
- **John D. C. Little (1961), "A proof for the queuing formula L = λW"**, *Operations Research* 9(3) — the original paper.

## Phase 3–4: data, SQL and statistics

| What | Type | Why | Time |
|------|------|-----|------|
| ★ **SQLBolt** — sqlbolt.com | interactive, *free* | SELECT, JOIN, WHERE in small exercises — enough for the taxonomy DB. | 2 h |
| **Python `sqlite3` module docs** — docs.python.org/3/library/sqlite3.html | reading, *free* | How Python runs your SQL. | 1 h |
| **StatQuest with Josh Starmer** (YouTube): bootstrapping, p-values, confidence intervals, multiple-testing correction | video, *free* | The statistics in doc 07, explained very simply. | 2 h |
| **ESCO portal — "ESCO explained" pages** (esco.ec.europa.eu) | reading, *free* | What occupations, skills and essential/optional links are. | 1 h |

## Phase 5–6: web app, AI and UI

| What | Type | Why | Time |
|------|------|-----|------|
| ★ **Flask official tutorial** — flask.palletsprojects.com | reading, *free* | Routes, templates, JSON API — your Application layer. | 4 h |
| **Corey Schafer — Flask tutorial series** (YouTube) | video, *free* | Same topic, step by step on screen. | 4 h |
| **Pydantic docs — "Models"** — docs.pydantic.dev | reading, *free* | Validating every payload (CLAUDE.md rule). | 1 h |
| **Ollama docs — API + "Structured outputs"** — github.com/ollama/ollama (docs folder) | reading, *free* | `format` JSON schema, `seed`, `temperature`, `keep_alive`. | 1 h |
| **MDN Web Docs — "Learn web development"** (HTML, CSS, JavaScript basics) — developer.mozilla.org | reading, *free* | The frontend; you need DOM, `fetch`, events, `textContent`. | 6 h |
| **OWASP Top 10** and **OWASP "CSV Injection"** page — owasp.org | reading, *free* | XSS, injection, the CSV guard in the export. | 1 h |
| **Automate the Boring Stuff with Python** (Al Sweigart), PDF chapter — automatetheboringstuff.com | book, *free* online | Reading PDFs and files in Python, gently. | 1 h |

## Phase 7–8: evaluation and writing

| What | Type | Why |
|------|------|-----|
| **Hevner, March, Park & Ram (2004), "Design Science in Information Systems Research"**, *MIS Quarterly* 28(1) | paper | Your thesis method frame. |
| **Roel Wieringa, *Design Science Methodology for Information Systems and Software Engineering*** (2014) | book | How to structure a design-science thesis; read the treatment-validation chapters. |
| **Justin Zobel, *Writing for Computer Science*** (3rd ed.) | book | Clear CS writing, figures and experiments. |
| **Zhu et al. (2025), arXiv:2510.09722** (layout-aware resume parsing) | paper | The line-pointer method you build on. |
| **Van Iddekinge et al. (2019)**, *Personnel Psychology* 72(4) | paper | Why you never claim performance prediction. |
| **EU AI Act, Regulation (EU) 2024/1689** — EUR-Lex | law text | Annex III no. 4 and Art. 2 for the limitations section. |

## Suggested order for your first two weeks

1. Kanban Guide (30 min) → Kniberg & Skarin (2 h) → start *The Goal* in the evenings.
2. CS50P lectures 0–3 + Missing Semester "Git" → then do Phase 0 (repo, CI).
3. SimPy in 10 Minutes → pytest Get Started → write the Pilot A test (Phase 1).
4. Start Vacanti's *Actionable Agile Metrics* while building Phase 2.
