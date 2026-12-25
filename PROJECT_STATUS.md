# LEG-Israel — shared project status

**Last updated:** 25 December 2026

**Development branch:** `work/adham-quality-audit`

**Reviewed implementation snapshot:** `b6f0346fd3bd8777a1f9d449db2674432376e4d8`

**Original baseline:** `7f2b80c03f3ee7ac6a5f0b261f73569b2827471f`

This is the living handoff for both teammates. The target is the strongest defensible submission, not a promised grade. Offline preparation is approved; the project is **not submission-ready**. The live pilot passed on 25 December 2026. No final live results have been collected on the corrected benchmark.

## Key dates

| Date | Event |
|---|---|
| 2 January 2027 | Internal target: everything ready |
| Wednesday, 6 January 2027 | Submission due |
| 7 and 10 January 2027 | Presentations |

Dates reported by Adham on 25 December 2026. Adham also reports that the instructions PDF downloaded from Moodle is byte-identical to the lecturer PDF already in this repository.

## Start here

- [Correction plan](docs/quality-audit/CORRECTION_PLAN.md): scope, dependencies, rationale and acceptance tests.
- [Requirements and evidence matrix](docs/quality-audit/REQUIREMENTS_MATRIX.md): every lecturer requirement; retain the original assessment and update the current dispositions.
- [Baseline audit](docs/quality-audit/BASELINE_AUDIT.md): original defects and evidence.
- [Agent working rules](AGENTS.md): mandatory status, verification and collaboration workflow.
- The binding sources are the newer lecturer PDF, the compatible original DOCX requirements, and AIFQ1928. Verify source wording when in doubt. The newer instructions allow two variables at two levels; we retain the stronger three-variable/three-level design. The consolidated English PDF must be within 10 pages and the section limits 1/3/4/2. Presentation: 3–5 minutes per student, excluding questions.

## Milestones: what changed and why

| Stage | Status | Work completed / reason | Evidence |
|---|---|---|---|
| S0 — Baseline audit | Complete (audit only) | Reproduced original package; identified incorrect Table 1 claim, data/identity risks, comparison and validation weaknesses, and missing provenance. Preserve historical findings. | [Audit](docs/quality-audit/BASELINE_AUDIT.md), [plan](docs/quality-audit/CORRECTION_PLAN.md) |
| S1 — Dataset | Approved | Corrected geography using ID-linked CBS 2024 locality evidence; froze strict statistical-locality benchmark. Prevented duplicate coordinates and unstable row identity; increased represented registered weight from 93.8111% to 98.7624%. | [Geography](docs/quality-audit/S1_GEOGRAPHY.md), [evidence closure](docs/quality-audit/S1_EVIDENCE_CLOSURE.md), [frozen scope](docs/quality-audit/S1_FROZEN.md) |
| S2 — Algorithms | Approved | Corrected GuidedGreedy protected-step threshold, tie handling, advice edge cases and LEG protocol. Table 1 is now a constructed trace with gains 10, 4, 3 (total 17), not an unsupported exact dataset reproduction. Independent review: 80 direct test cases and 5,490 extra brute-force cases. | [Algorithm specification](docs/quality-audit/S2_ALGORITHMS.md) |
| S3 — Validation | Approved | Independent counts and metrics; aligned hard constraints; total elderly multiplier 3×; separate optional district-minimum policy; certified OPT and failure accounting. Independent review: 107 direct cases, 160 enumerated optimization cases, 10,000 repair checks; 142 historical final rows reconciled. | [Validation](docs/quality-audit/S3_VALIDATION.md) |
| S4 — Reproducibility | Approved offline | Bound run identity to data and code; isolated archive/replay/simulation/live; journal integrity, concurrency and resume checks, explicit backend labels; closed two aggregation gaps. Native suite 125 passed; 123 independently executed, two rendering cases not independently executable. | [Reproducibility](docs/quality-audit/S4_REPRODUCIBILITY.md) |
| S5A — Preflight | Approved offline | Ten ILP certificates and five Greedy trajectories in B's pinned environment; freeze the schedule; block dispatch without all certified baselines; persistent attempt allowance, timeout/output bounds, pause on uncertainty. Native suite 145 passed; independent review 142 executable cases, five Exact-ILP optima and four Equity-ILP optima with zero gap. The fifth independent Equity re-solve reached its time limit with the same objective; B's certificate passed validation. Separate fake-SDK reservation-cap test passed. | [Preflight](docs/quality-audit/S5_PREFLIGHT.md), [certificate record](docs/quality-audit/S5_PREFLIGHT.json) |
| S5B — Final experiments | Pilot PASS. Final run on HOLD | Added seeds, saved reply text, bounded retries, replacements, replicate order, daily cap, pacing, recovery and the A7 correction. Adham approved the change. Leon has not separately reviewed it. The [pilot](docs/quality-audit/S5B_PROTOCOL.md#7-pilot-result--25-december-2026) ran before Adham's code review, which is NOT DONE and now follows the final run. Next: Adham's separate authorization of the final run. | [Protocol and verification](docs/quality-audit/S5B_PROTOCOL.md), [preflight record](docs/quality-audit/S5_PREFLIGHT_V2.json), [decisions](docs/quality-audit/S5B_DECISIONS.md) |
| S6 — Final report and presentation | Pending | Generate all claims, figures, map, English PDF, Hebrew deck and notes from one validated final evidence version. Confirm actual team/AI contributions and citations. | S6 acceptance criteria in plan |
| S7 — Package and rehearsal | Pending | Check final ZIP in clean environment; run offline replay; render report/deck, rehearse both speakers, independently verify every requirement and submit by 6 January 2027. | S7 acceptance criteria in plan |

## Current scientific contract

- Static, single-round, greenfield hypothetical planning: no assumed existing facilities. Each eligible locality is a demand point and candidate site. Radius uses straight-line spherical distance; not actual ambulance travel times or clinical capacity. Coverage counts the union of represented demand once.
- Frozen dataset `data/frozen/s1-2024-v1/localities.csv`: 1,219 localities, 10,963,973 registered population weight. 81 of 1,300 source records held out (137,394 registered weight). Representation is 98.7624%, not facility coverage. SHA-256: `50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85`.
- Five primary methods on the same cardinality feasible set: Exact-ILP, Greedy, Equity-ILP, LEG-Verbal, LEG-Quantitative. Equity maximizes periphery-adjusted demand weight (P+2E), reporting common unweighted outcome metrics. Mandatory district minimum is a separate policy. Theorem 4.1 is a coverage lower bound under stated assumptions, not a guarantee for advice alignment, equity or clinical impact.
- Frozen final schedule: nine distinct stochastic configurations × ten replicate IDs, five iterations, 15 unique deterministic executions, 105 distinct executions and 142 figure memberships; 850 nominal model requests before retries. The deterministic Greedy alpha=1 point remains labeled Greedy. Each stochastic repetition has a preassigned seed that is sent and recorded, without a claim of reproducible output. Up to three replacement IDs per configuration run only after failures, and all failures are reported. All 10 stochastic repetitions per configuration are still pending on the corrected benchmark.
- Primary metrics: represented population coverage (people and percent), advice alignment (unitless), district coverage-rate Gini (unitless), runtime (seconds); report means and sample SD for stochastic observations, failures, missing repetitions and actual sample sizes. No averaging failed attempts into performance metrics.

## Open decisions and blockers (do not silently resolve)

| Blocker | Current evidence / next action |
|---|---|
| Live model and $0 budget | Owner explicitly authorized a maximum API budget of $0. The model is fixed to `gemini-3.5-flash-lite`. The pilot and final run use a new AI Studio project of Adham's. Adham checked it on 25 December 2026: free tier, no billing attached, 0 requests used, 15 RPM, 250K TPM, 500 RPD. The pilot confirmed the answering model. Comparing its 28 requests with the AI Studio count is OPEN. Do not enable billing, share keys or make real requests without separate authorization. A local genuine LLM is a possible alternative requiring a documented protocol review, not a silent change. |
| Advice provenance | Leon reports that the advice was drafted with Antigravity/Gemini and that the thresholds are team scenario assumptions, not MDA or ministry policy. Only the A7 text changed, in a new versioned file. Rules, thresholds and equal weights are unchanged. Roles are hypothetical stakeholder perspectives. The drafting prompt is not available. No claim of MDA, clinician or authority endorsement without evidence. |
| Data limits and reuse | Demographic reference date and age-table licensing remain uncertain; South has lower representation. Keep exclusions visible; verify reuse terms before further redistribution of uncertain source material. Do not claim official health demand or national real-world coverage from this model. |
| Lecturer and team | Moodle paper selection owner-confirmed. Submission and presentation dates are recorded under [Key dates](#key-dates). Which of the two presentation days applies to the team, lecturer plan approval, and actual individual contributions/AI-use disclosures still require confirmation. |
| Historical artifacts | Original `results/`, example submission ZIP, report and deck reflect the old dataset/methods. They are retained for audit, not release evidence. Archived final metrics reconcile 142/142; archived provider provenance and complete trajectories/optimality remain unverified. |
| Final execution and cost protection | Only the 28 pilot requests have been made. The final run needs Adham's separate authorization and may need a third day, because retries use the daily cap. A request cap is not a monetary cap. Preserve failures and pauses. Replacements follow the fixed S5B rule and are always disclosed; no tuning. |
| Repository privacy review | A privacy matter in existing tracked content needs a joint decision. Details are kept outside this repository. No change has been made. See the [open decisions](docs/quality-audit/S5B_DECISIONS.md). |
| Human code review | Adham's line-by-line review of the live code is NOT DONE. The pilot ran before it. Adham moved it to after the final run. The AI review is separate and does not replace it. See the [decisions](docs/quality-audit/S5B_DECISIONS.md), section 5. |

## Next steps, in order

1. Ask Leon to review the committed [S5B change](docs/quality-audit/S5B_PROTOCOL.md). Settle the repository privacy review.
2. Compare the pilot's 28 requests with the AI Studio count. Pilot scores are never used.
3. After Adham's separate authorization, run the frozen protocol on a later quota day than the pilot. Allow for a third day. Verify all rows, summaries, failures and evidence independently.
4. Adham completes the [line-by-line code review](docs/quality-audit/S5B_DECISIONS.md#5-pre-pilot-code-review-gate) after the final run.
5. Complete S6 and S7 against the lecturer instructions and matrix. Both teammates must review and understand the code, model, experiments, limitations and claims.

## Update log

Append every completed task here, newest first. Include the date, actor/tool, scope, modified files or commit, reason, exact validation evidence and limits, remaining work, and approval state. A native test run is not the same as an independent direct-harness run. Record failures and unavailable checks honestly. Never claim a person performed work or review without their confirmation.

| Date | Actor / event | Evidence and disposition |
|---|---|---|
| 2026-12-25 | Adham — live pilot; Claude Code (Claude Opus 5.6) — record | Adham authorized and ran the pilot at 5e4857a. The chat supervisor reviewed the output: PASS. 28 requests, 25 valid replies, three 503 errors retried successfully, 3/3 LEG runs, 6/6 baselines. Claude Code confirmed the counts, tokens, spacing, seeds, model name and digests from the local run files, read-only. The median reply time was 1.8 s by its calculation, 1.7 s as reported. The AI Studio count comparison is OPEN. The pilot ran before Adham's line-by-line code review, which is NOT DONE and was moved to after the final run. The final run is not authorized. Documentation only: links and diff checked, test suite not rerun, no live request by Claude Code. Details are in [S5B_PROTOCOL.md](docs/quality-audit/S5B_PROTOCOL.md), section 7. |
| 2026-12-25 | Claude Code (Claude Opus 5.6) — dates and AI review record | Documentation only, requested by Adham. Recorded the submission and presentation dates, the internal target, the Moodle PDF comparison reported by Adham, and a separate AI review of commit f5fcf09 in [S5B_DECISIONS.md](docs/quality-audit/S5B_DECISIONS.md), section 5. Checked links and the diff. The test suite was not rerun. The human code review stays OPEN. No live request. |
| 2026-12-25 | Claude Code (Claude Opus 5.6) — figures and plotting identity, offline | As approved by Adham, removed `src/visualization.py` from the run identity and recorded its hash with every export. Moved run selection and statistics into `src/figure_data.py`, which stays in the identity. Fixed hidden sites and bars, legends over data, small fonts, a wrong axis scope and unlabeled map sampling. Native suite 223 passed, toy passed, archive replay 142 rows, preflight 10/10 certificates, and the no-failure (850 requests) and mixed-failure (895 requests) rehearsals passed on a fake network. Details are in [S5B_PROTOCOL.md](docs/quality-audit/S5B_PROTOCOL.md), section 4. Adham authorized committing all S5B changes and pushing them to the audit branch only. No live request. Leon has not separately reviewed it. Human line-by-line code review is NOT DONE. |
| 2026-12-25 | Claude Code (Claude Opus 5.6) — S5B protocol change, offline | Implemented the combined change approved by Adham: seeds, saved reply text, error classes and retries, replacements, replicate order, daily cap, pacing, limits, waiting time, interruption recovery, 4,096 output tokens, explicit minimal thinking, no temperature, and the A7 text in a new advice file. Leon has not separately reviewed it. Native suite 214 passed. New preflight: 10/10 certificates, same sites and optima as S5A. Four full offline rehearsals passed with a fake network. S5A record, original advice, frozen data and historical results are unchanged. Details and limits are in [S5B_PROTOCOL.md](docs/quality-audit/S5B_PROTOCOL.md). No provider request, commit or push at the time of this entry. Human code review pending. |
| 2026-12-25 | Claude Code (Claude Opus 5.6) — handoff verification and S5B decision record | Verified commit 901c085 offline: native suite 145 passed in 43.46 s, toy passed, 54/54 pins, frozen hashes and three coverage graphs matched, 10/10 ILP certificates re-solved with zero gap and the saved sites. Added [S5B_DECISIONS.md](docs/quality-audit/S5B_DECISIONS.md) with open protocol questions and a pre-pilot code review gate, and updated this file and matrix rows M02, M06, M08, D10 and T05. The suite was not rerun after these documentation edits. Provider-failure behavior was confirmed offline with a fake provider on the full schedule. No code, data, advice or historical artifact changes and no provider request. The owner approved these three documentation files for commit to the audit branch. Joint review and all listed decisions remain pending. S5B remains on hold. |
| 2026-12-25 | ChatGPT — Claude handoff preparation | Added CLAUDE.md importing AGENTS.md and linked it in README; updated the AI-disclosure tracking row without changing its status. Documentation-only; no new experiment, source/data or implementation changes. Claude installation, subscription login, initial verification and actual Claude work remain unverified until the team completes them. S5B remains on hold. |
| 2026-12-25 | ChatGPT — documentation synchronization | Added living status, agent workflow, current matrix dispositions and README entry point. Implementation snapshot remains b6f0346; no algorithm, dataset, historical artifact or live run changes. |
| 2026-12-25 | Adham / Codex B — publication, as reported and verified remotely | Approved implementation commit b6f0346 published to audit branch with owner authorization for public repository. Native 145/145 previously reported; frozen hash preserved. The remote branch existed at b6f0346 before this documentation update. `main` unchanged at that check. Public visibility and unresolved reuse restrictions require care; no keys or private data should be added. |
| 2026-12-24–25 | Codex B and ChatGPT — S0–S5A | See stage evidence above. Local preparation and independent review complete; genuine API execution and final course deliverables remain on hold. |

**Do not merge into main, publish new live results, or submit until both teammates review the applicable evidence and the owner explicitly approves that action.**
