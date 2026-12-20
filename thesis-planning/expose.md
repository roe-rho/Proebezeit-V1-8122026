## Abstract

Two CVs can contain the same facts but arrange them differently. If software reads the columns in the wrong order, a language model can attach a skill to the wrong job, or treat a skill someone wants to learn as one they have used. Is it better to prepare the text properly, or to use a stronger model?

This thesis builds a pipeline that turns CVs into ordered text without layout templates, extracts every skill with its context and checks the result. It compares simple and layout-aware reading order on a small local language model (LLM) and on a cloud LLM, with keyword search as the baseline.

The main test uses 24 fictional CVs in four layouts. It measures whether the skill, type of experience, employer or course, and dates are all correct. An existing Kanban simulator then shows how an extracted skill changes the work completed.

<div class="box"><b>Scope decision</b><br>The research is the AI extraction. The Kanban board is its demonstration. The application supports text-based English and German CVs without predefined layout templates or a fixed number of columns. The main results apply to fictional English CVs from software development.</div>

## 1. Motivation and prior work

Zhu et al. [@zhu] tested a layout-aware résumé parser. Replacing their layout step with a simple top-to-bottom, left-to-right sort lowered overall accuracy from 93.2% to 91.6%, and accuracy on long text from 85.8% to 75.8%. Their system relied on a fine-tuned model and a trained layout detector. It remains open whether simple geometric rules help a model that has not been fine-tuned, and how far they make up for a weaker model.

Ling et al. [@ling] evaluated 24 models on 2,500 synthetic CVs with 50 templates in five languages. This thesis is much smaller. Its contribution is to keep the facts fixed across layouts and to trace each error to the pipeline or the model. SkillSpan [@skill] is a precedent for marking skills in source text, although it uses job adverts rather than CVs.

**Practical value.** If better preparation is enough, a small company could read CVs on its own computer without sending personal data to a provider. If the cloud model still wins, the company knows what it gains and what it gives up.

### First trial

Before fixing the design, a small trial checked whether reading order matters at all. It used six invented CVs, three English and three German, with the local model named in section 5. Context here meant used or not used, employer and start year; cited proof was not scored.

| | Simple order | Layout-aware order |
|---|---|---|
| Skills found | 27 of 27 | 27 of 27 |
| **Context correct** | **18 of 27** | **27 of 27** |

In one CV, "Used at work" stood beside "Want to learn". With simple order, the model said the person had used the skills they only wanted to learn. Two of the six CVs showed no difference. The trial is not a result: the CVs were tiny, mostly designed to be difficult, and used simplified ordering code. It led to one important decision: **the main measure is the context, because counting skills alone would have shown no difference.**

## 2. Research questions

| Question | What is asked |
|---|---|
| **Main question** | How much do reading order and the choice of LLM each affect how correctly skills and their context are extracted from CVs? |
| **Sub-question 1** | How much of the gap between a local and a cloud LLM closes when the local LLM receives layout-aware order? |
| **Sub-question 2** | Which errors come from the pipeline and which from the LLM, and which of them change the Kanban board? |

**Why these questions.** Asking only "which model is best?" gives an answer that expires with the next release. Testing the input and the model together shows how far careful preparation makes up for a weaker model.

**Working hypothesis:** layout-aware order improves context where a skill and its heading, employer or dates stand apart on the page. A zero or negative result is also useful, because it shows that the extra step can be left out.

**Limits of the claim.** The test shows whether a CV supports a statement, not whether the statement is true or how well someone works. It compares one local and one cloud LLM, not all free and paid models.

## 3. System design

<div class="flow"><span>PDF</span><i>→</i><span>Text blocks with positions</span><i>→</i><span>Ordered text</span><i>→</i><span>One LLM call</span><i>→</i><span>Checker</span><i>→</i><span>Skill profile</span></div>
<p class="cap">Figure 1. The pipeline. The profile goes to the scorer in the test and to the Kanban board in the demonstration.</p>

| Route | How it orders the text |
|---|---|
| **P0: simple** | Sorts blocks from top to bottom, then left to right, using PyMuPDF's own option [@pymu] |
| **P1: layout-aware** | Recursive X-Y cut [@xy]: finds the widest empty gap, splits the page there and repeats inside each part. With no clear gap, it returns the P0 order and logs the case. |

Each page is ordered separately, and the pages stay in sequence. No geometric rule can read every design correctly: overlapping text, nested tables, floating text boxes and graphical skill bars remain difficult and are listed as limitations.

Both routes send exactly the same text. Only the order differs, so a difference in score can be traced to the order. The application always uses P1; the test runs both.

### What is extracted

The model lists every skill it finds. Each claim holds the skill, the type of experience, the employer or course, start and end month, and the source block that proves it. Missing values stay empty.

| Code | Type of experience | Example |
|---|---|---|
| **E1** | Personal practical work | "I automated tests." |
| **E2** | Education | "Built a Python project in a university course." |
| **E3** | Only listed | "Skills: SQL, Git." |
| **E4** | Team context | "The team used Python." |
| **E5** | Negated or planned | "Planning to learn SQL." |

Company size and stated scale are not scored. A large employer says something about the company, not about the person, and the model would have to guess the size from outside knowledge.

### Why this design

| Choice | Compared with | Reason | Weakness |
|---|---|---|---|
| **P0 as baseline** | Text order stored in the PDF | Stored order depends on the program that made the file. Zhu et al. used the same kind of sort [@zhu]. | Known to mix columns, which is the effect being tested |
| **P1: X-Y cut** | Trained layout models such as LayoutLM [@layoutlm], or a trained detector as in [@zhu] | Needs no training data or graphics memory, works in any language, and each split can be inspected | May separate dates from jobs, tested with layout D; may cut between rows instead of columns when rows line up exactly, tested in week 4 |
| **Text input** | Page images and a vision model | The order can be changed while everything else stays equal | Ignores icons and skill bars |
| **Every skill** | A fixed list of six | A CV reader that finds 6 of 40 skills has little use | Needs clear labelling rules and a list of equivalent names |
| **Five types of experience** | Yes or no | "I used Python" and "the team used Python" must not count as equal | Borderline sentences are harder to label |
| **Source for each claim** | Accepting skills without proof | Every claim can be checked. Attribution to a source is an established way to assess generated text [@rashkin]. | Labelling takes longer |
| **Rule-based checker** | A second LLM as judge | Same input, same decision, no extra cost | Finds technical errors only, not misunderstandings |

## 4. Experiment

@@LAYS@@

| Item | Count |
|---|---|
| English CVs | 12 for practice and 24 for the test |
| PDFs | 36 CVs × 4 layouts = 144, plus 24 German PDFs |
| Main runs per LLM | 24 CVs × 4 layouts × 2 routes = 192 |
| Repeat runs per LLM | 12 CVs × layout B × 2 routes × 4 extra passes = 96 |
| German runs per LLM | 6 CVs × 4 layouts × 2 routes = 48 |
| **LLM runs in total** | **336 × 2 LLMs = 672**, plus 36 pilot runs |
| Keyword search | 240 runs |

**CVs.** All people are invented. They cover backend, frontend, testing, data and DevOps roles, with about 6 to 10 skills each. Half of the test CVs contain context that depends on the layout; the other half are ordinary. Both halves are also reported separately. The cloud LLM under test does not write the CVs.

**Answer key.** It is written before any test run, following one page of rules. A second person labels 12 of the 24 test CVs without seeing it. Differences are discussed and recorded. If an "extra" skill later turns out to be missing from the key, the correction is logged and the score is reported before and after.

**German.** Six test CVs are translated. This is a separate first look, too small for a general claim.

### Why this experiment

| Choice | Compared with | Reason | Weakness |
|---|---|---|---|
| **Fictional CVs** | Public CV datasets | None of the five sources checked was confirmed to offer both original PDFs and skill labels. One, for example, has labels but only extracted text [@ner]. The sources with real CVs did not describe consent. | May be cleaner than real CVs, so templates made by others are also checked |
| **Same CV in all layouts** | Different CVs per layout | Writing style cannot explain a difference in score | Four PDFs of one person are not four independent samples |
| **24 test CVs** | 12, 18, 30 or 48 | The smallest size tested that reaches 80% in the realistic case below | Fails in the harsh case; small gains may stay unclear |
| **Fixed number** | Adding CVs if the practice CVs vary a lot | 12 practice CVs measure the variation too roughly: in the realistic case such a rule chose 30 CVs in 44% of runs, although 24 reached 80% | No second chance if CVs vary more than expected |
| **12 practice CVs** | Tuning on the test CVs | Adjusting on test data would make the result look better than it is | Little data for tuning |
| **Software CVs only** | Several industries | Eight CVs per industry would say little, and the author can judge the terms | No claim for other industries |
| **Second labeller** | Author only | The author writes the CVs, key and program, so mistakes could stay hidden | Checks half of the test CVs |
| **5 passes on 12 CVs** | One pass | LLM output can vary even with settings meant to prevent it [@atil] | Measured on one layout only |

**Precision estimate.** Comparisons of systems should be planned with such a calculation before the test [@card]. The script `sample_size_check.py` simulates the test with a starting F1 of about 0.61 and a fixed random seed, and gives the same table on every run. Each row uses 2,000 simulated studies, so a percentage can be off by about 2 points. In the **realistic case**, each CV has 8 claims and better order helps only the layout-dependent half, by different amounts. In the **harsh case**, the help differs much more between CVs. These are planning assumptions, not results.

| Test CVs | Uncertainty of the difference (realistic) | Detects a gain of about 0.04 (realistic) | Detects a gain of about 0.07 (realistic) | Detects a gain of about 0.07 (harsh) | Shows equality if there is no difference (realistic) |
|---|---|---|---|---|---|
| 12 | ±0.061 | 27% | 59% | 33% | 3% |
| 18 | ±0.051 | 34% | 72% | 40% | 8% |
| **24** | **±0.045** | **40%** | **82%** | **47%** | **15%** |
| 30 | ±0.040 | 45% | 89% | 55% | 28% |
| 48 | ±0.032 | 64% | 98% | 75% | 65% |

**Why 24.** It is the smallest size tested that reaches 80% for a gain of about 0.07 in the realistic case. 80% is often taken as the minimum [@card], although it is a convention rather than a strict rule [@lakens]. The time needed to write and label CVs is a second reason, which counts only together with a statement of what the sample can detect [@lakens]. A comparable study of LLMs on CVs used 25 real CVs, also chosen to keep costs manageable [@quadros]; Zhu et al. tested on 100 real CVs [@zhu].

<div class="box"><b>Flagged limitation</b><br>If the effect of reading order differs a lot between CVs, 24 CVs detect a gain of about 0.07 only about half the time, and a gain of about 0.04 is usually missed. 24 CVs will also probably not show that two models are equal, even if they are. Sub-question 1 therefore asks how much of the gap closes, not whether the models are the same, and a result without a clear difference is reported as "not shown", never as "no effect".</div>

## 5. Choice of models

### Local LLM

It must fit in 4 GB of graphics memory, return a fixed format through Ollama [@oso], and answer without a long thinking phase.

| Candidate | Download | Instruction score* | Decision |
|---|---|---|---|
| **Qwen3-4B-Instruct-2507** | 2.5 GB | 83.4 | **First choice.** Fits, never produces a thinking phase [@q3card], open licence, worked in the first trial |
| Qwen3.5-4B | 3.3 GB | 89.8 | **Pilot.** Newer and scores higher, but thinks by default and leaves little memory for the CV [@q35card] |
| Qwen3.5-2B | 1.9 GB | 61.2 | **Pilot.** Fits easily, but follows instructions less well without thinking [@q352card] |
| Gemma 4 E2B | 4.6 GB | Not compared | **Rejected.** Larger than the graphics memory |
| Qwen2.5-3B | 1.9 GB | Not compared | **Rejected.** Two generations old, with a separate research licence |
| Llama 3.2 3B, Phi-4 Mini | 2.0 and 2.5 GB | Not compared | **Rejected.** Suitable in size but older; a longer list adds work without a new question |

<p class="cap">* IFEval, which tests how well a model follows instructions, as published by the maker. The 89.8 may have been measured with thinking on. None of these scores measures CV extraction.</p>

**Pilot.** The three candidates read the 12 practice CVs in layout A, which takes 36 runs. Reading order matters least there, so the choice favours neither route. The highest context F1 wins; within 0.05, the faster model wins.

### Cloud LLM

It must return a fixed format and allow reasoning to be switched off, because the local LLM also answers without a thinking phase.

| Candidate | Price per 1M tokens, in / out [@price] | Decision |
|---|---|---|
| **GPT-6.1 Terra** | $1 / $5 | **Chosen.** Meets both requirements [@terra] |
| GPT-6 Luna | $0.10 / $0.50 | **Rejected.** Meets both, but if the cheapest model scored badly, it would be unclear whether the task is hard or the model too weak |
| GPT-6.2 Sol | $2 / $10 | **Rejected.** Reasoning cannot be switched off |
| GPT-6.3 Astra | $8 / $40 | **Rejected.** No option to switch reasoning off is listed, so better results could come from the extra thinking. It would also cost $12 to $24 before reasoning. |
| GPT-5.4, GPT-5.4 mini | $2.50 / $15 and $0.75 / $4.50 | **Rejected.** Older generation. The mini version has a dated release and stays as a fallback. |

**What can be equal.** Both LLMs get the same CVs, instructions, output format, checker and scoring. Size, training, hardware and compression differ. A better cloud score would therefore not show that *paying* causes quality.

**Keyword search** shows what is possible without AI. If it scores as well as an LLM, the LLM is not justified.

The documentation lists no dated version for GPT-6.1 Terra. Its runs therefore take place within 48 hours, and every raw answer is saved. Only fictional CVs are sent to it.

## 6. Evaluation

| Score | A claim is correct when |
|---|---|
| **Context F1 (main)** | Skill, type of experience, employer or course, and dates all match the key, **and** the claim cites accepted proof |
| **Skill F1** | The skill matches and the claim cites accepted proof |

Both scores require accepted proof, so a lucky answer with unrelated proof gets no credit. Type of experience, employer, dates and proof are also reported one by one. Each entry in the key can be matched once. Only the first pass counts; repeat runs measure how much the answers vary. Equivalent names, such as "JS" and "JavaScript" or "Versionsverwaltung" and "version control", count as the same skill. Counts are pooled across CVs:

<p class="eq">F1 = 2TP / (2TP + FP + FN)</p>

### Comparisons fixed before the test

| Comparison | Question |
|---|---|
| **1. Local: P1 against P0 (primary)** | Does better reading order help? |
| **2. P0: cloud against local** | Does the stronger model help? |
| **3. Local with P1 against cloud with P0** | How much of the gap does better input close? |

All three use context F1 with layouts B, C and D pooled, and a 95% interval from 10,000 paired resamples of the 24 CVs. Only the first is primary, so that the best-looking of three results cannot be picked afterwards.

**Leave-one-out check.** After the test, the primary result is recalculated 24 times, each time without one CV, from the saved answers and with no new runs. If leaving out any single CV changes the conclusion in the table below, or whether P1 is recommended, the result is reported as depending on that CV, and that CV is examined in the error analysis. A graph of the result with 6, 12, 18 and 24 CVs shows how the uncertainty shrinks, but is not used for any decision.

| 95% interval of the difference | Conclusion | Example |
|---|---|---|
| Entirely above or below zero | One side is better. If the interval also lies within ±0.05, the difference is too small to matter. | +0.08 to +0.15 |
| Includes zero and lies entirely within ±0.05 | Practically equal | −0.02 to +0.03 |
| Includes zero and reaches beyond ±0.05 | Inconclusive: neither a difference nor equality is shown | −0.04 to +0.09 |

P1 is recommended if the measured gain is at least 0.05 and the interval lies above zero. On layout A, a difference above 0.02 between P0 and P1 is a warning, not a result (see the thresholds below).

### Checking the pipeline without AI

| Check | Pass mark |
|---|---|
| Every text block appears exactly once | 100% |
| Every line is under its correct heading or job | 100% on layout A; measured on B, C and D |
| The same PDF gives the same order | 100% |
| P0 and P1 give the same text on layout A | 100% |

This separates the two sources of error. If the pipeline grouped the lines correctly and the answer is still wrong, the LLM made the mistake. If neither can be shown, the error is counted as unresolved and reported separately. The same checks run on five CVs in templates made by other people.

### Why these measures

| Measure | Compared with | Reason | Weakness |
|---|---|---|---|
| **Context F1** | Skill F1 alone | In the first trial, all skills were found in both orders although the context was wrong | One wrong date makes the whole claim wrong, so each field is also reported |
| **F1** | Accuracy | Accuracy needs the number of correct "nothing here" decisions, which is not well defined when marking text [@hrip] | Hides which error occurred |
| | Precision or recall alone | Listing everything gives perfect recall; one safe answer can give perfect precision | Treats both errors as equal, so both are reported too |
| **Pooled counts** | Average F1 per CV | In a CV with few skills, one error would change the score sharply | CVs with many skills count more |
| **Bootstrap interval** | t-test | F1 is not an average, and the bootstrap works with any measure [@berg] | Less reliable with few CVs |
| **Labeller agreement: F1 for skills found** | Cohen's kappa | With an open list of skills, the number of correct omissions is unknown [@hrip] | Does not correct for chance |
| **Labeller agreement: kappa for type of experience** | Percentage agreement | Two people can agree by chance; kappa corrects for this [@cohen] | Uses only skills both people found |
| **Median and 95th percentile time** | Average | One very slow run distorts an average | Needs enough runs |
| **Cost per correct claim** | Price per token | A cheap model that is often wrong is not cheap | Leaves out electricity and hardware |

### Why these thresholds

- **0.05 gain:** it is about the expected uncertainty of ±0.045. Zhu et al. gained 1.6 percentage points overall and 10 on long text from their layout step [@zhu]; the value lies between them, although they measured accuracy.
- **0.02 on layout A:** on a single column, both routes should produce the same text. If they do, a larger difference comes from the LLM and is compared with the variation in the repeat runs. If the text differs, P1 has a programming error.
- **Kappa 0.80 and 0.67:** these levels are commonly used in language research, where 0.67 allows only tentative conclusions [@artstein]. Below 0.67, the rules are revised and the labels repeated.

The thresholds are proposals to be agreed with the supervisor before the test. Invalid answers count as failures and are not repeated.

### Reproducibility

| Part | Same result every time? |
|---|---|
| Reading order, checker, scoring and Kanban | Yes, by design; checked with automatic tests |
| Local LLM | Not assumed; measured with the repeat runs |
| Cloud LLM | Not guaranteed; measured over the same repeat runs |

Before the test, SHA-256 fingerprints of the answer key, PDFs, instructions, settings and program version are sent to the supervisor. A fingerprint shows that a file was changed. It does not prevent changes or prove that the content is correct. The CVs, key, code and raw answers are shared, and one command rebuilds every results table.

## 7. Kanban demonstration

The simulator comes from an earlier Praxisprojekt that was developed jointly. Its page and six columns are kept, and its engine needs only small changes: an audit found six required fixes, listed in the implementation plan. The most important is a proper pull, where a column takes a finished task only when it has a free slot and a free worker.

| Skill with E1 evidence | Column the extra worker may join |
|---|---|
| Requirements analysis | Analysis |
| Programming languages, frameworks, databases | Development |
| Code review | Review |
| Automated testing, continuous integration | Testing |
| Other skills, such as Excel or patient care | None; shown as "no matching column" |

The worker joins the slowest column they may work in. The corrected engine was tested on a copy with 24 tasks, a limit of two tasks and one permanent worker per column, for 36 steps:

| Extra worker | Completed tasks |
|---|---|
| None | 9 |
| In the slowest column | 14 |
| In another column | 9 |

These numbers follow from the chosen settings. They show how an extraction error can matter, but they prove nothing about real teams.

### Why this simulation

| Choice | Compared with | Reason |
|---|---|---|
| **Kanban board** | Reporting F1 only | Turns an extraction error into a visible consequence |
| **Placing a worker** | Ranking applicants | Ranking would need job adverts and proof of who was the better choice, and raises fairness questions |
| **Repairing the old engine** | Writing a new one | The small fixes were enough in a test, and all 26 non-browser tests passed after two expected card names were updated |
| **Pull** | Push | Work enters only when there is capacity; limits on work in progress are a core Kanban practice [@kg] |
| **Only E1 counts** | Any mentioned skill | A listed skill or a team's work does not show that this person did it |
| **Fixed task times** | Random times | Any difference comes from the worker, not from chance |
| **24 named tasks of an online shop** | Endless "Task 123" | Easier to follow, and every run gets the same work |

## 8. Scope, tools and resources

| Included | Excluded |
|---|---|
| English and German PDFs with selectable text | Scans and other languages |
| Every skill with its context | Ranking applicants, rating company size |
| One local LLM, one cloud LLM, keyword search | Training a model, retrieval (RAG), retry loops |
| Page showing skills, proof and reading order | Editing and approval screen |
| Pull-based board with one extra worker | More Kanban features, forecasting |

Retrieval is unnecessary because a CV fits into one prompt. Retry loops are excluded because they would hide first-pass mistakes.

### Tech stack

| Tool | Compared with | Reason |
|---|---|---|
| **Python, Flask** | A different language or FastAPI | The Praxisprojekt already uses both |
| **PyMuPDF** | pdfplumber | Gives text blocks with positions and has the built-in sort used as P0 |
| **ReportLab** | Word templates | Exact control of positions, and identical files on every run |
| **Ollama** | Using model libraries directly | Runs compressed models with a fixed output format and little setup |
| **Q4_K_M compression** | 8-bit or full precision | 2.5 GB instead of 4.3 or 8.1 GB [@qtags]; the larger versions do not fit |
| **Pydantic** | Hand-written checks | One definition serves both the output format and the checker |
| **SQLite** | Separate result files | Prevents storing a run twice and allows a safe restart |
| **Plain JavaScript, Bootstrap** | React | The page already exists and needs no build step |

The implementation plan gives the full list with weaknesses.

**Hardware and cost.** Local runs use one laptop, reported as having 4 GB of graphics memory, to be confirmed in week 1. At 60 seconds per run, the 372 local runs take about 6 hours. The 336 cloud runs are estimated at $1.51 to $3.02, with a stop at €10.

## 9. Timetable and length

| Weeks | Hours | Result |
|---|---|---|
| 1–2 | 70 | One CV runs from PDF to score; all four layouts can be generated |
| 3–4 | 75 | 36 CVs written and labelled; pipeline and checker finished; local LLM chosen |
| 5–6 | 60 | Second labels complete; everything frozen; all runs saved |
| 7–8 | 75 | Analysis and board demonstration finished; main chapters drafted |
| 9–10 | 70 | Feedback, corrections and submission |

The plan covers 350 hours over 10 weeks. The module handbook allows 8 to 12 weeks [@hb].

| Section | Pages | Section | Pages |
|---|---|---|---|
| Front matter | 4 | Results | 13 |
| Introduction | 4 | Discussion | 6 |
| Related work | 7 | Conclusion | 2 |
| Method | 12 | References | 5 |
| Design and build | 11 | Annex | 4 |

The total is **68 pages**, within the limit of 70.

## 10. Main risks

| Risk | Response |
|---|---|
| Reading order makes little difference on ordinary CVs | Report ordinary and layout-dependent CVs separately; a null result is still an answer |
| 24 CVs are too few to detect a real gain | Flagged in advance; leave-one-out check; no clear difference is reported as "not shown" |
| The author writes the CVs, the key and the pipeline | Second labeller, unseen layout D, templates made by others |
| The local LLM is too slow or does not fit | Time 10 full CVs in week 1; the pilot includes a 2B model |
| No second labeller is found | The author labels again after two weeks and states this as a limitation |
| Time runs short | Cut the German check first, then the pilot. Never cut the key, the second labeller or the error analysis. |
