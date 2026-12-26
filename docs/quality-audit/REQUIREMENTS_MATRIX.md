# LEG-Israel requirements and evidence matrix

**Baseline 7f2b80c · 24 December 2026.** This is a readiness assessment, without a predicted grade. The [audit](BASELINE_AUDIT.md) gives the measurements behind the finding IDs. The [plan](CORRECTION_PLAN.md) defines stages S0–S7. Paths refer to the project root.

## Which requirements control

| Source | Use in this assessment |
|---|---|
| `__הנחיות_לפרויקט_בהנדסת_תוכנה_.pdf` (P1 and P2 below mean its pages 1 and 2) | Controlling document, independently verified by the owner. P1 covers delivery, report sections and class presentation. P2 covers model, implementation, testing, experiments, evaluation, credit and disclosure. |
| `הנחיות_לפרויקט_בהנדסת_תוכנה (2).docx` (D) | Byte-identical to the archived DOCX. Retain compatible details, including a typed English report and at least two edge cases. Use section headings below because Word pagination varies. |
| `AIFQ1928.pdf` (paper) | Trabelsi et al., AAMAS 2026. Compare §§3–5 with a justified single-round adaptation. The course allows adaptations and requires at least one alternative. It does not require every original experiment, novelty, or a win for LEG. |

The newer rules require **at least two variables, each with at least two values** unless fewer are justified. The team target remains **three variables with at least three levels each**, from D, “השוואה הוגנת בין השיטות”, and the owner's instruction. One-factor sweeps are acceptable evidence of levels. Neither document explicitly requires all combinations. P1 fixes 3–5 minutes per person excluding questions and one ZIP with one consolidated PDF. P2 allows a CLI and a baseline of choice. D's preferences for LP and a clear demo remain useful. Early lecturer review is recommended. It is separate from topic selection in Moodle.

**PASS** means the specified check is supported. **PARTIAL** means there is evidence with material gaps. **FAIL** means a counterexample or contradiction exists. **UNVERIFIED** requires evidence outside this inspection. A pass for artifact structure does not certify its claims.

## Delivery and report structure

| ID and source | Requirement | Status | Baseline evidence and next check |
|---|---|---|---|
| D01 · P1, D topic selection | Work in a group of 2–3 and identify the paper | PASS | `README.md:3-5` and report p. 1 name two students and AIFQ1928. Individual work is a separate check. |
| D02 · P1, P2 | Official Moodle paper selection | PASS | Owner-confirmed for AIFQ1928. Early plan review by email is a separate recommendation and remains unverified. |
| D03 · P1 | One ZIP by the day before the course's first presentation, subject to the stated reserve-duty exception | PARTIAL | One example submission ZIP at root, 44 readable entries. Final upload, actual course date and any exception are unverified. The cache ZIP under `data/raw/` is an input. S7. |
| D04 · P1, D final package | One printed English PDF ≤10 pages, caps 1/3/4/2 | PASS | `docs/LEG_Israel_Project_Report.pdf` is seven pages. Proposal p. 1, design pp. 2–3, experiments pp. 4–6, final summary p. 7. Counts 1/2/3/1 meet all limits. Recheck after rebuilding in S6. |
| D05 · P1 | Topic, model, alternative, component diagram with responsibilities, example and initial tests | PARTIAL | Report pp. 1–3 and `docs/component_diagram.png` cover these items. Table 1 is wrong and some verification claims exceed the tests. A1, V1, S2–S3. |
| D06 · P1 | Compare experimentally with graphs or tables, analyze outcomes and limitations | PARTIAL | Report pp. 4–6 have RQ1–3, a summary and four figures. R1–R5 identify false thresholds, causal overreach and scope errors. S5–S6. |
| D07 · P1, D report structure | Concise closing summary of problem, paper, model, simplifications, software, tests, results, limitations, conclusions, contributions, AI and references. Avoid long code extracts | PARTIAL | Report p. 7 includes conclusions, attribution and references. Model assumptions, component roles and limitations are mostly in earlier sections. Restate the key limits and corrected validation scope in the final section. D3, S6. |
| D08 · P1 | Code, tests, input files or acquisition directions, scripts for plots and tables | PASS | ZIP contains `src/`, `tests/`, `scripts/` and both direct input files. `scripts/build_submission_zip.py:14-33` lists them. Reconstructing the raw sources is a separate issue. |
| D09 · P1, D README | Team, installation, dependencies/versions, small command, experiment command, expected output and storage | PARTIAL | `README.md:3-5,56-121` includes these elements for Windows. Python minimum and iteration range are inaccurate. The ZIP lacks the raw cache referenced by the offline rebuild. D1, S6–S7. |
| D10 · P1 | Results, parameters, randomness records and class slides included | PARTIAL | Three CSVs, config, checkpoint, figures, map, PPTX and outline present. `results/experiment_config.json:1-54` lacks full execution identity. Gemini labels are not provider seeds. E1–E4, S4–S7. |

## Model, implementation and correctness

| ID and source | Requirement | Status | Baseline evidence and next check |
|---|---|---|---|
| M01 · P2, D problem definition | Inputs, outputs, decisions, offline information and resource availability | PARTIAL | Report p. 2, `src/models.py:11-28,47-85,89-106` and `src/data_loader.py:55-115` specify localities, counts and radius. Explain greenfield scope, service capacity assumption, omitted demand and candidate eligibility. G1–G4, S0–S1. |
| M02 · P2 | Separate constraints and preferences, justify priorities and weights | FAIL | A3 in `data/expert_advice.json:28-35` is hard only for Equity. Elderly total weight is misstated. Equal advice weights and periphery multipliers need rationale. V2, S0–S3. |
| M03 · P2, paper §§3.1–3.2 | Explicit coverage, advice proxy and optimization objective | PARTIAL | `src/evaluator.py:13-43,91-215` implements union coverage and normalized rule mean. Describe scoring, rounding, priorities, age data, absence of expert-panel validation and the difference from Eq. 2. A2, S2. |
| M04 · P2, paper §4.1 and §5.4 | Substantive implementation of Algorithm 1 or reasoned adaptation | PARTIAL | `src/solvers/leg.py:117-135,163-293,298-323` implements the loop and last iterate. Document prompt window, asymmetric feedback, proposal vs realized moves and unused heuristic. A2, E3, S2–S4. |
| M05 · P2, paper Algorithm 2, Table 1, Theorem 4.1 | Correct selections, reference example and justified bound | FAIL | Protected marginal gains check out on saved outputs. `tests/test_toy_example.py:50-75` substitutes 18 for 17. Explain threshold ambiguity, scope and rounding. A1, A3, S2. |
| M06 · P2, D baseline | Implement an alternative, explain solver, formulation and team contribution | PARTIAL | `src/solvers/ilp.py:28-171` and report p. 2 describe the MILP. Comparable Greedy and Exact exist. Zero-gap audit agrees on five instances. Solver evidence and ownership remain incomplete. V3, D3, S0–S3. |
| M07 · P2 | Separate loading, assignment, validation, evaluation and export | PASS | `src/data_loader.py`, `src/solvers/`, `src/validator.py`, `src/evaluator.py`, `src/experiments.py` and `src/visualization.py` separate responsibilities. CLI entry in `scripts/run_experiments.py:31-105`. |
| M08 · P2, D correctness tests | Hand-checkable small input and expected output, main constraint tests and edge cases | PARTIAL | Four-cell output agrees with calculation. `tests/test_edge_cases.py:27-119` covers empty, zero, excess and conflicting advice. `tests/test_constraints.py:28-70` covers bounds and duplicate plus excess. Same-total tampering passes. A1, V1, S2–S3. |
| M09 · P2 | Validate each result, state failures or absence of a solution explicitly | FAIL | `src/validator.py:36-79` accepts forged counts. `src/experiments.py:147-180,334-381` trusts cached flags and includes failures in statistics. Malformed proposals may be silent. V1, V3, E3, S3–S4. |

## Experimental design and interpretation

| ID and source | Requirement | Status | Baseline evidence and next check |
|---|---|---|---|
| X01 · P2 | Testable questions and appropriate original data | PASS | Report p. 4 defines feedback, α and sensitivity questions. Cached Israeli demographic records differ from the paper's Ethiopian dataset. Fitness and coverage are assessed separately. |
| X02 · P2, D data | Sources or generation method, instance sizes and input distributions | PARTIAL | `scripts/download_israel_data.py:26-61,107-200,232-303` and report pp. 1, 4, 7 identify sources and district totals. Missingness, match ambiguity, distributions of locality sizes and advice provenance need disclosure. G1–G4, S1. |
| X03 · P2 | Compare on identical inputs, constraints, metric definitions and available information | FAIL | Shared instances and metrics within scenarios, offline data known in advance. Equity changes feasibility. Feedback arms differ in information and calls. Timing includes different setup and caching. V2, A2, S3–S5. |
| X04 · P2 and stronger D target | ≥3 variables and ≥3 levels for each | PASS | `results/experiment_summary.csv:7-11,12-23,24-35` shows α 0/.25/.5/.75/1, b 10/15/20, R 8/15/25 km. Four stochastic α levels remain even without the mislabeled endpoint. β is fixed. No interaction conclusions. |
| X05 · P2, D repetitions | ≥10 independent runs per stochastic configuration, deterministic cases once | UNVERIFIED | Nine configurations × ten distinct IDs. Reuse across panels is identifiable. No proof of independent provider calls. Raw line 65 is deterministic. E1–E3, S4–S5. |
| X06 · P2 | At least two outcome metrics plus runtime with definitions and units | PASS | Populations in people and percent, alignment and district-rate Gini unitless, wall time in seconds (report p. 2, `src/evaluator.py:36-88,195-210`, raw header). Scope and timing comparability still need correction. |
| X07 · P2 | Means and dispersion for stochastic results | PARTIAL | `src/experiments.py:340-354` computes sample SD for coverage and alignment. Means alone for runtime and Gini. Zero fill obscures missing dispersion. Require sample sizes, failure counts and dispersion for all compared quantities. S4–S5. |
| X08 · P2 | Label axes, units, legends and comparisons | PARTIAL | `src/visualization.py:46-96,105-171,192-275` labels charts, but population scope is wrong on line 210. Clarify error bars, radius alignment evidence and representative map IDs. R2, R5, S6. |
| X09 · P2, D analysis | Explain when each method works, trade-offs and at least one surprise or limitation. Support general claims | FAIL | Valid budget reversal and proxy limitations are present. Per-run 98%, national coverage, equivalence and cost claims exceed available evidence. R1–R5, S5–S6. |

## Presentation, teamwork and disclosure

| ID and source | Requirement | Status | Baseline evidence and next check |
|---|---|---|---|
| T01 · P1 | Problem, paper idea, implementation, small I/O demo, a central graph and a limitation | PASS | `docs/LEG_Israel_Presentation_HE.pptx` slides 1–4, 5, 6–9 and 10 contain the requested components. Accuracy remains subject to A1, V2 and R1–R5. |
| T02 · P1, P2 | Clear 3–5 minutes per student excluding questions, meaningful roles and whole-system understanding | UNVERIFIED | Deck notes allocate two speakers. The older outline and results conflict. Timed rehearsal, RTL display and Q&A have no verification evidence. D2, S7. |
| T03 · P2, D team | Maintain understandable work history, document each person's substantive contribution | UNVERIFIED | Report §4.2 and slide 10 contain claims. A single Git commit is insufficient corroboration. **Both owners must confirm.** D3, S0 and S6. |
| T04 · P2 | Cite papers, data and external code | PARTIAL | Report §4.4 and `scripts/build_report_pdf.py:398-405` give core references. Confirm external code, source versions, advice generation and optional GitHub inputs. G4, D3, S1 and S6. |
| T05 · P2 | Disclose AI tools, tasks and checks. Present only results actually produced and verified | PARTIAL | Report §4.3 and slide 10 name tools and checks. Table 1 verification fails and live provenance is unresolved. Record actual Codex audit assistance and human checks. A1, E2, D3, S0 and S6. |

Original methods, real data, additional relevant experiments, thoughtful interpretation and clarity are grading opportunities. The geocoding review, fair equity comparison and documented sensitivity analysis address those aims directly. This matrix does not assign invented point weights or add an interface requirement.

---

## Current dispositions (26 December 2026 — living table)

The original table above is the baseline assessment and is deliberately retained. This table tracks commit `62a89212e5545b76e673c41f1918cbe87f719867`, which AI tools audited, plus the [corrections after that audit](S8_AUDIT_CORRECTIONS.md), and what remains before release. See [PROJECT_STATUS.md](../../PROJECT_STATUS.md) for the dated handoff and blockers. Status is scoped to the cited evidence; historical artifacts are not final deliverables.

| ID | Current status | Current evidence / remaining action |
|---|---|---|
| D01 | PASS | Two students and selected AIFQ1928 paper documented; individual work assessed separately. |
| D02 | PASS | Owner-confirmed official Moodle selection. Lecturer work-plan review recommendation remains unverified. |
| D03 | PARTIAL | The [ZIP builder](../../scripts/build_submission_zip.py) stops if a final file is missing or if `final/results/` does not match the final run. It also refuses a renamed draft and open `[TO CONFIRM]` markers. A [trial ZIP with the draft report](S7_TRIAL_ZIP.md) passed all 275 tests in a clean folder on 26 December 2026 and was compared with the lecturer's list. Only the final report is missing. Due 6 January 2027, reported by Adham. |
| D04 | PARTIAL | [report_draft.pdf](../report_draft.pdf) is typed English on A4 with 11 pt body text: 10 pages, 1/3/4/2 per section, which is the limit in every section. The [builder](../../scripts/build_report.py) stops if a section is too long. Scope, limits and sources were corrected after the [final audit](S8_AUDIT_CORRECTIONS.md). The final PDF waits for the students' confirmations. |
| D05 | PARTIAL | Topic, model, alternatives, component diagram with explanations, small example and first tests are on pages 1 to 4 of [report_draft.pdf](../report_draft.pdf). Human review pending. |
| D06 | PARTIAL | Section 3 has one table, four figures, a real example run, analysis and limits from the final run, on pages 5 to 8 of [report_draft.pdf](../report_draft.pdf). Human review pending. |
| D07 | PARTIAL | Section 4 covers the problem, paper, model, methods, simplifications, software, tests, experiments, findings, limits, conclusions, contributions, AI use and sources in 2 pages of [report_draft.pdf](../report_draft.pdf). Contributions and student checks are marked `[TO CONFIRM]`. |
| D08 | PARTIAL | Code, tests, frozen inputs with source notes, both advice files and figure scripts are in the trial ZIP and were verified after clean extraction. The final results are in [final/results/](../../final/results/). The run evidence is in the [trial ZIP](S7_TRIAL_ZIP.md) and not in the repository. Its archive hash is in the [S5B protocol](S5B_PROTOCOL.md), section 9. Permission to share the age table is [UNVERIFIED](S8_AUDIT_CORRECTIONS.md#data-permission). |
| D09 | PARTIAL | README has names, versions, installation, example, tests, replay with the final run ID, redraw command, live use and outputs. All paths were checked and all commands except the live run were tested, also after a fresh installation ([record](S7_TRIAL_ZIP.md)). It also explains the portable check and the expected replay output. `final/report.pdf` does not exist yet, and the strict replay needs the same environment. |
| D10 | PARTIAL | Final results, parameters, seeds and figures are in [final/results/](../../final/results/). Offline replay reproduced the tables exactly ([S5B protocol](S5B_PROTOCOL.md), section 9). The [portable check](../../scripts/verify_results.py) confirms them against the raw run in WSL and on Windows 11. The slides are in [final/presentation.pptx](../../final/presentation.pptx). Human review pending. |
| M01 | PASS | S1 frozen locality model, greenfield scope, candidate/demand eligibility and limitations explicit; explain in final report. |
| M02 | PARTIAL | S3 common hard cardinality constraints and weighted Equity policy corrected. Report section 2.2 separates constraints from preferences and gives a reason for every weight and threshold. The equal weight is per sentence and is called our simple choice. Leon still has to confirm the reasons. |
| M03 | PASS | S2 coverage, normalized advice rule mean and scoring/rounding specified and checked; disclose proxy limits and lack of expert validation. |
| M04 | PASS | S2 scripted Algorithm 1 loop, final iterate and proposal/realization verified; S4 reproducibility checks. The final live run gave 90 valid runs that passed validation. |
| M05 | PASS | S2 constructed Table 1 trace 10,4,3=17, cutoff and theorem assumptions documented; independent additional 5,490 cases passed. Historical report must be corrected. |
| M06 | PARTIAL | S3 validation and S5A certificates support the alternatives. Report section 2.3 gives the formulation, the use of the solver and what our code adds. Individual contributions still need confirmation. |
| M07 | PASS | Modular data, solver, validator, evaluation, protocol, run store and dispatch code. Component diagram refreshed on 25 December 2026. |
| M08 | PASS | Hand-verified toy and edge cases, malicious/corrupt records and independent small-set checks. B native suite 145 passed; independent 142 executable cases through a direct harness, not native pytest. Claude Code native rerun at 901c085: 145 passed, toy passed ([record](S5B_DECISIONS.md)). Suite after the S5B and figure changes: 223 passed ([record](S5B_PROTOCOL.md)). Rerun on 25 December 2026 after the diagram, README and ZIP changes: 223 passed in the repository and 223 in the extracted trial ZIP. On 26 December 2026, after the figure and ZIP changes: 230 passed in both places. After the report and wording changes the same day: 237 in both places. After the slides and the map figure: 242 in both places. Adham also ran the 242 tests and the small example at 6ff97b4, and the chat supervisor (Claude) ran the 242 tests in a separate copy at 3c5ee01. After the audit corrections: 275 in the repository and in the extracted trial ZIP. |
| M09 | PASS | Every one of the 105 plans used in the final results passed independent validation, again in the offline replay. Two malformed runs are reported in the tables, figures and report draft ([S5B protocol](S5B_PROTOCOL.md), section 9). |
| X01 | PASS | Testable feedback, alpha, budget and radius questions; independent real Israeli data; clinical/proxy limitations disclosed. |
| X02 | PARTIAL | S1 1,219-site freeze, source files, graph fingerprints and exclusion ledger. Input sizes and distributions are in report section 3.2. The report limits name the uneven left-out data (68% of it in the South). The demographic date is unknown and permission to share the age table is [UNVERIFIED](S8_AUDIT_CORRECTIONS.md#data-permission); AI-assisted advice drafting reported by Leon. |
| X03 | PASS | The final comparison uses the same localities, station limits, radii and metrics for all methods. The report states that the two feedback versions see different information and use different numbers of requests, so no claim is made about wording alone. |
| X04 | PASS | Final run: alpha 0/.25/.5/.75 plus Greedy endpoint, b 10/15/20, radius 8/15/25 and two feedback types, one variable at a time. No interaction claims. |
| X05 | PASS | Final run: 9 configurations with 10 valid runs each, 15 deterministic runs, saved seeds and saved replies ([S5B protocol](S5B_PROTOCOL.md), section 9). The runs used separate request sequences. Seeds are sent and recorded, not proof of independence or of reproducible replies. |
| X06 | PASS | Coverage in people and %, advice score and Gini unitless, runtime in seconds with and without waiting. Defined in report section 3.4 and reported in its table. Section 3.4 says what the running time includes and that deterministic methods were timed once. |
| X07 | PASS | Table 1 of report section 3 gives mean and sample SD for all measures, with 10 runs per LEG row. Failure counts are in the text, the figures and `experiment_summary.csv`. |
| X08 | PASS | Final figures have labeled axes, units and legends. Figures 1 to 3 state that zoomed axes do not start at zero, and Figure 2C shows the guarantee from zero. Checked by tests and by eye. Recheck in the final PDF. |
| X09 | PARTIAL | Report section 3.6 covers when each method is better, trade-offs, surprising cases and limits. Differences from the paper are stated without untested causes. Human review pending. |
| T01 | PARTIAL | [final/presentation.pptx](../../final/presentation.pptx) has 9 Hebrew slides: problem, paper idea, model, program, small example with input and output, main graph, a surprising real run, limitations and conclusions. Its numbers come from the final results. The feedback types are compared only at α = 0, and slide 9 names the tested version. All slides were viewed as rendered by PowerPoint. Human review pending. |
| T02 | UNVERIFIED | Speaker notes plan 4 minutes for each student, slides 1 to 4 and 5 to 9. [Ten likely questions](../presentation_qa_he.md) cover the whole system. No timed rehearsal has been done. |
| T03 | PARTIAL | Work history is in the branch and the stage notes. Report section 4.7 lists contributions that the chat supervisor suggested. Adham and Leon will decide on them. |
| T04 | PARTIAL | Paper, data sources with dataset titles, resource IDs, links and access dates, and SciPy/HiGHS are cited in the report. The CBS files are cited in the form its license asks for. Permission to share the age table is [UNVERIFIED](S8_AUDIT_CORRECTIONS.md#data-permission). |
| T05 | PARTIAL | The AI tools list in report section 4.8 is based on Leon's answers and the update log, and both students must confirm it. The section names only checks that were done: automatic tests, rehearsals with a fake provider, and two separate AI recalculations from the raw log ([S5B protocol](S5B_PROTOCOL.md), section 9). Checks by the students are marked `[TO CONFIRM]`. |

**Update rule:** every task must record affected rows with precise evidence and remaining limitations, retain baseline history, and update the living project status. No overall grade prediction or unsupported certification.
