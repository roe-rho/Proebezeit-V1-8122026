# 01 — Thesis design and scope

Source of truth: `drafts/Proebezeit — Thesis Concept` (2026-12-08) + locked decisions. Changes: `DECISION_LOG.md`.

## 1. Problem

CV screening judges candidates one at a time and ignores how a new hire changes a team's flow of
work. LLM-based CV parsing adds three problems: outputs are often not reproducible, models can
hallucinate or be steered by text hidden in the CV, and capable models usually need more hardware
than an ordinary laptop. A tool that wants to be usable in real life must therefore be
deterministic, verifiable, private (offline) and cheap to run.

## 2. Research question

> Can a deterministic, locally run CV pipeline produce trustworthy worker profiles, and how do
> placements and swarming policies built on those profiles change flow in a pull-based Kanban
> simulation?

Sub-questions: **RQ1** (extraction) — does the line-pointer method on a 4B CPU model give repeatable,
accurate, injection-resistant extraction? **RQ2** (simulation) — where in a team does documented
experience help the flow most, and does downstream swarming help?

## 3. Claim boundary (applies to UI and thesis text)

The profile describes **documented experience and fit to a stage**. It does **not** predict job
performance: the meta-analytic correlation between pre-hire experience and performance is about
.07 (Van Iddekinge et al. 2019 [U]). Forbidden wording: "performance", "best candidate", "will be
faster", "score", "rank people". Allowed: "documented months", "fit to stage", "simulated flow
under stated assumptions". Every results screen carries: *Simulated under stated assumptions · not a
judgement of the person.*

## 4. Hypotheses and measures

Thresholds are pre-registered in `07_evaluation_protocol.md` and frozen with the gold-set hash.

| ID | Hypothesis | Primary measure | Test |
|----|-----------|-----------------|------|
| H1 | Line pointers are more deterministic than free JSON and verbatim copy (same seed, repeated runs). | Identical-output rate over 10 uncached runs per CV; sealed-hash parity | McNemar (paired per CV), bootstrap CI |
| H2 | One-entry-at-a-time extraction has higher entry recall than whole-CV extraction. | Entry-level recall (Hungarian-matched) | Paired permutation, bootstrap CI |
| H3 | Python verification lowers the prompt-injection success rate. | Injection success rate (ISR) on the injection fixtures | McNemar |
| H4 | Pointers are faster at equal or better accuracy. | Median wall time per CV; field F1, non-inferiority margin −2 F1 pts | One-sided paired bootstrap |
| H5 | Placing a CV profile in the bottleneck stage reduces D_CFD and handoff freeze more than placing it in an uncongested stage. | D_CFD, freeze time | Paired (CRN) difference, 95 % CI vs MMD 5 % / 10 % |
| ~~H6~~ | *Future work (February plan, DECISION_LOG F1):* spreading several CV profiles across stages vs stacking. | — | — |
| H7 | Downstream swarming by eligible workers reduces starvation and freeze versus strict home seats. | S_up, freeze time | Paired difference, CI vs MMD 5 % / 10 % |

Bottleneck (H5) = stage with the highest utilisation in the baseline run. H1–H4 are tested with Holm
correction as one family; H5–H7 as a second family. Hardware fit (peak RAM < 12 GB) is a
non-functional criterion, not a hypothesis.

## 5. Contribution

1. A line-pointer extraction pipeline with per-entry calls, Python verification and click-only
   review, running on a CPU-only laptop (artifact + H1–H4 evidence).
2. Small, versioned, documented definition tables (role → stage → ESCO) so every number in a result
   traces to a rule.
3. An experience matrix grounded in the work-experience literature (Quiñones et al. 1995; Tesluk &
   Jacobs 1998; Arthur et al. 1998 [U]).
4. A CRN-paired SimPy Kanban engine with three thesis diagnostics (S_up, handoff freeze, D_CFD),
   validated against queueing theory.

Method frame: design-science research (Hevner et al. 2004 [U]); each artifact part is evaluated
separately (extraction, determinism, engine correctness, experiments, hardware).

## 6. Scope

**In**
- CV files: PDF (native or scanned), PNG, JPG; German and English; up to 3 CVs per team test.
- Facts only: roles, employers, dates, durations, concrete activities, certificates/degrees (evidence
  level only).
- ESCO v1.2.1 mapping with human confirmation.
- SimPy Kanban engine: 3 industry templates, 2 stages per industry (1–6 supported by the engine), auto-rotation, swarming on/off,
  experience rule off/mild/steep. Team mode = future work.
- Businessmap-style analytics + S_up, freeze, D_CFD; streaming CSV; audit log; board playback.
- Fully offline on one laptop.

**Out**
- Personality, motivation, soft skills, self-ratings (kept only as "unverified", never used), skill bars.
- Truth checking of claims, live human subjects, real hiring decisions, performance prediction.
- .doc/.docx, cloud services, multi-user deployment, authentication beyond the per-launch token.
- Context-switching costs, upstream swarming, fatigue, mentoring, learning during the simulation.
- Logo design (placeholder slot only).

## 7. Ethics and data protection (DSGVO/GDPR, AGG)

Real CVs are personal data (Art. 4(1) GDPR). Processing rests on **explicit written consent**
(Art. 6(1)(a)) collected before a CV is received, with a stated purpose (thesis evaluation), a
deletion date (thesis grade + 3 months) and a withdrawal route. **Minimisation** (Art. 5(1)(c)): the
pipeline never stores name, photo, birth date, age, gender, nationality, address, religion or marital
status; absolute years are dropped once month counts exist; the upload is deleted after text
extraction. **Local-only processing**: every component runs on 127.0.0.1, no cloud model ever sees
a real CV, real CVs and gold-set real files are git-ignored and live only in `workspaces/`. The CV hash
inside the seal makes a profile **pseudonymous**, not anonymous (Recital 26): profiles are therefore
treated as personal data and deleted with the workspace. Special categories (Art. 9) are never
extracted. **AGG**: no protected attribute is an input; because months and career gaps can act as
proxies for age and sex, the thesis reports this as a limitation, runs a proxy-bias check (months vs.
graduation year in the synthetic set) and never shows gaps as a penalty. A second annotator signs a
confidentiality note. Ethics-office approval is requested in Phase 0.

## 8. EU AI Act — limitation paragraph

AI systems intended for recruitment or selection, in particular to analyse and filter applications
and evaluate candidates, are high-risk under Annex III no. 4(a) of Regulation (EU) 2024/1689. The
obligations for Annex III systems apply from 2 December 2027 (Reg. (EU) 2026/1744 [U — verify]).
Proebezeit is a research prototype developed solely for scientific research and is neither placed on
the market nor put into service; Art. 2(6) and 2(8) exclude such activity, so it is likely outside the
Act's scope. This is a limitation, not a clearance: any real deployment would need a risk-management
system, data governance, logging, human oversight, accuracy/robustness documentation and a
conformity assessment. The design already anticipates several of these (append-only logs, human
confirmation, deterministic outputs, documented data), which the thesis discusses as a by-product,
not a compliance claim.

## 9. Threats to validity (summary)

- Main extraction results are on 30 synthetic CVs (February plan); synthetic CVs may be easier than
  real ones, so external validity is limited — up to 10 real CVs are reported descriptively only.
- Simulation timings are assumptions where no public data exist (Education) → sensitivity analysis.
- Experience → speed mapping is an assumption → off/mild/steep; findings that hold only under steep
  are labelled assumption-dependent.

## 10. References

All marked [U] until checked against the original (see `DECISION_LOG.md` §9).

- Arthur, W., Bennett, W., Stanush, P. L., & McNelly, T. L. (1998). Factors that influence skill decay and retention. *Human Performance*, 11(1). [U]
- European Commission. ESCO v1.2.1. [U]
- Hevner, A. R., March, S. T., Park, J., & Ram, S. (2004). Design science in information systems research. *MIS Quarterly*, 28(1). [U]
- Little, J. D. C. (1961). A proof for the queuing formula L = λW. *Operations Research*, 9(3). [U]
- Quiñones, M. A., Ford, J. K., & Teachout, M. S. (1995). The relationship between work experience and job performance. *Personnel Psychology*, 48(4). [U]
- Regulation (EU) 2024/1689 (Artificial Intelligence Act). [U]
- Regulation (EU) 2026/1744 (high-risk deferral). [U]
- Tesluk, P. E., & Jacobs, R. R. (1998). Toward an integrated model of work experience. *Personnel Psychology*, 51(2). [U]
- Van Iddekinge, C. H., Arnold, J. D., Frieder, R. E., & Roth, P. L. (2019). A meta-analysis of the criterion-related validity of prehire work experience. *Personnel Psychology*, 72(4). [U]
- Zhu et al. (2025). Layout-aware resume parsing. arXiv:2510.09722. [U]
