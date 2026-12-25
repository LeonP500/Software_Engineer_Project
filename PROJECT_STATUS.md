# LEG-Israel — shared project status

**Last updated:** 25 December 2026

**Development branch:** `work/adham-quality-audit`

**Reviewed implementation snapshot:** `b6f0346fd3bd8777a1f9d449db2674432376e4d8`

**Original baseline:** `7f2b80c03f3ee7ac6a5f0b261f73569b2827471f`

This is the living handoff for both teammates. The target is the strongest defensible submission, not a promised grade. Offline preparation is approved; the project is **not submission-ready**. No final live results have been collected on the corrected benchmark.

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
| S5B — Final experiments | HOLD | Verify free-tier access and model, quota and terms; answer advice provenance; authorize limited pilot then separately authorize final run. No paid API calls. | See blockers below, the [open decisions](docs/quality-audit/S5B_DECISIONS.md) and [S5 plan](docs/quality-audit/CORRECTION_PLAN.md) |
| S6 — Final report and presentation | Pending | Generate all claims, figures, map, English PDF, Hebrew deck and notes from one validated final evidence version. Confirm actual team/AI contributions and citations. | S6 acceptance criteria in plan |
| S7 — Package and rehearsal | Pending | Check final ZIP in clean environment; run offline replay; render report/deck, rehearse both speakers, independently verify every requirement and confirm submission deadline. | S7 acceptance criteria in plan |

## Current scientific contract

- Static, single-round, greenfield hypothetical planning: no assumed existing facilities. Each eligible locality is a demand point and candidate site. Radius uses straight-line spherical distance; not actual ambulance travel times or clinical capacity. Coverage counts the union of represented demand once.
- Frozen dataset `data/frozen/s1-2024-v1/localities.csv`: 1,219 localities, 10,963,973 registered population weight. 81 of 1,300 source records held out (137,394 registered weight). Representation is 98.7624%, not facility coverage. SHA-256: `50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85`.
- Five primary methods on the same cardinality feasible set: Exact-ILP, Greedy, Equity-ILP, LEG-Verbal, LEG-Quantitative. Equity maximizes periphery-adjusted demand weight (P+2E), reporting common unweighted outcome metrics. Mandatory district minimum is a separate policy. Theorem 4.1 is a coverage lower bound under stated assumptions, not a guarantee for advice alignment, equity or clinical impact.
- Frozen final schedule: nine distinct stochastic configurations × ten replicate IDs, five iterations, 15 unique deterministic executions, 105 distinct executions and 142 figure memberships; 850 nominal model requests before retries. The deterministic Greedy alpha=1 point remains labeled Greedy. No provider RNG seed claimed. All 10 stochastic repetitions per configuration are still pending on the corrected benchmark.
- Primary metrics: represented population coverage (people and percent), advice alignment (unitless), district coverage-rate Gini (unitless), runtime (seconds); report means and sample SD for stochastic observations, failures, missing repetitions and actual sample sizes. No averaging failed attempts into performance metrics.

## Open decisions and blockers (do not silently resolve)

| Blocker | Current evidence / next action |
|---|---|
| Live model and $0 budget | Owner explicitly authorized a maximum API budget of $0. Leon recalls using a free Gemini 3.5 Flash model and his own key; historical metadata names `gemini-3.5-flash-lite`. Neither current account eligibility nor exact available model, free quota, access or current terms have been verified. Check the team's eligible free project privately. Do not enable billing, share keys or make real requests without separate authorization. A local genuine LLM is a possible alternative requiring a documented protocol review, not a silent change. |
| Advice provenance | The ten statements and equal-weight scoring rules remain unchanged; roles are hypothetical stakeholder perspectives unless actual involvement is evidenced. Ask Leon to confirm authorship, AI assistance, sources and threshold rationale. No claim of MDA, clinician or authority endorsement without evidence. |
| Data limits and reuse | Demographic reference date and age-table licensing remain uncertain; South has lower representation. Keep exclusions visible; verify reuse terms before further redistribution of uncertain source material. Do not claim official health demand or national real-world coverage from this model. |
| Lecturer and team | Moodle paper selection owner-confirmed. Exact presentation date, submission deadline from schedule, lecturer plan approval, and actual individual contributions/AI-use disclosures still require confirmation. |
| Historical artifacts | Original `results/`, example submission ZIP, report and deck reflect the old dataset/methods. They are retained for audit, not release evidence. Archived final metrics reconcile 142/142; archived provider provenance and complete trajectories/optimality remain unverified. |
| Final execution and cost protection | No real requests yet under approved corrected protocol. Start with one worker and owner-reviewed bounds; preflight again in the actual pinned environment before external dispatch. A request cap is not a monetary cap. Free-tier verification must precede any pilot. Preserve failures and pauses; no silent replacement or tuning. |
| Repository privacy review | A privacy matter in existing tracked content needs a joint decision. Details are kept outside this repository. No change has been made. See the [open decisions](docs/quality-audit/S5B_DECISIONS.md). |
| Protocol questions and pre-pilot review | Seeds, stored feedback text, reasons for weights, the daily quota plan and provider-failure handling are open. In the current code a single non-429 provider error pauses the run permanently, and one failed repetition blocks all figures. Changes for seeds, feedback text or failure handling alter the frozen implementation or protocol and need approval by both students. A line-by-line review of the live code is required before the pilot. See the [open decisions](docs/quality-audit/S5B_DECISIONS.md), sections 4 and 5. |

## Next steps, in order

1. Answer the [open decisions](docs/quality-audit/S5B_DECISIONS.md). Confirm free access/quotas and advice provenance with both students. Decide genuine model and budget/dispatch limits, then document explicit owner authorization before any request.
2. Complete the [pre-pilot code review](docs/quality-audit/S5B_DECISIONS.md), then execute a small separately identified pilot (not part of the final observations) only after approval. Assess schema validity, actual token usage and failure behavior; do not choose settings based on desired outcomes.
3. After separate S5B authorization, run the frozen protocol in isolated output directories; certify the five deterministic references before live work. Verify all rows, summaries, failures and evidence independently.
4. Complete S6 and S7 against the lecturer instructions and matrix. Both teammates must review and understand the code, model, experiments, limitations and claims.

## Update log

Append every completed task here, newest first. Include the date, actor/tool, scope, modified files or commit, reason, exact validation evidence and limits, remaining work, and approval state. A native test run is not the same as an independent direct-harness run. Record failures and unavailable checks honestly. Never claim a person performed work or review without their confirmation.

| Date | Actor / event | Evidence and disposition |
|---|---|---|
| 2026-12-25 | Claude Code (Claude Opus 5.6) — handoff verification and S5B decision record | Verified commit 901c085 offline: native suite 145 passed in 43.46 s, toy passed, 54/54 pins, frozen hashes and three coverage graphs matched, 10/10 ILP certificates re-solved with zero gap and the saved sites. Added [S5B_DECISIONS.md](docs/quality-audit/S5B_DECISIONS.md) with open protocol questions and a pre-pilot code review gate, and updated this file and matrix rows M02, M06, M08, D10 and T05. The suite was not rerun after these documentation edits. Provider-failure behavior was confirmed offline with a fake provider on the full schedule. No code, data, advice or historical artifact changes and no provider request. The owner approved these three documentation files for commit to the audit branch. Joint review and all listed decisions remain pending. S5B remains on hold. |
| 2026-12-25 | ChatGPT — Claude handoff preparation | Added CLAUDE.md importing AGENTS.md and linked it in README; updated the AI-disclosure tracking row without changing its status. Documentation-only; no new experiment, source/data or implementation changes. Claude installation, subscription login, initial verification and actual Claude work remain unverified until the team completes them. S5B remains on hold. |
| 2026-12-25 | ChatGPT — documentation synchronization | Added living status, agent workflow, current matrix dispositions and README entry point. Implementation snapshot remains b6f0346; no algorithm, dataset, historical artifact or live run changes. |
| 2026-12-25 | Adham / Codex B — publication, as reported and verified remotely | Approved implementation commit b6f0346 published to audit branch with owner authorization for public repository. Native 145/145 previously reported; frozen hash preserved. The remote branch existed at b6f0346 before this documentation update. `main` unchanged at that check. Public visibility and unresolved reuse restrictions require care; no keys or private data should be added. |
| 2026-12-24–25 | Codex B and ChatGPT — S0–S5A | See stage evidence above. Local preparation and independent review complete; genuine API execution and final course deliverables remain on hold. |

**Do not merge into main, publish new live results, or submit until both teammates review the applicable evidence and the owner explicitly approves that action.**
