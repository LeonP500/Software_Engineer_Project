# LEG-Israel correction and verification plan

**Planning only · Baseline 7f2b80c · 24 December 2026**

Keep the [audited baseline](BASELINE_AUDIT.md) as historical evidence. Use the [requirements matrix](REQUIREMENTS_MATRIX.md) to track sign-off. S0–S7 below are proposed dependencies, not completed corrections. Resolve P0 scientific validity and attribution before claiming a submission result. Keep all original artifacts intact. No model call is authorized by this plan.

## S0 · Agree on scope and evidence before implementation

| Owner decision | Recommended choice | Consequence |
|---|---|---|
| Geographic scope, exclusions, disputed locations and existing stations | Use verified locality IDs, a reviewed coordinate crosswalk and a clearly bounded population. Keep the static greenfield problem unless an authoritative station inventory and a new incremental objective are approved. | Adding, removing, moving or merging demand or candidates changes the problem. Do not silently drop, relocate or double-count people. |
| Paper interpretation | Protect exactly `ceil(αb)` choices, state the printed conflict and keep a transparent one-transition prompt if intended. Label the α=1 Greedy reference explicitly. Decide whether a true α=1 LEG arm is also needed. | A different threshold or prompting policy requires new affected LEG runs. A renamed reference alone requires no API. |
| Fair Equity experiment and weights | Make the primary weighted ILP use the same feasible set as Exact, Greedy and LEG. Retain the hard-minimum version as a separate policy comparison. Confirm whether each elderly resident should count 3× or 4× before choosing the coefficient. | Affects Equity solves and the interpretation of the comparison. Applying hard minima to all methods would require a different design and bound analysis. |
| Gemini evidence and budget | Review existing authorized, redacted execution records first. Approve a specific model, experiment design, maximum requests, cost ceiling and stop conditions separately before any new live execution. | Without adequate provenance, qualify historic data and restrict simulator conclusions to offline behavior. No backfilled IDs, receipts or seeds. |
| Ownership, sources and AI | Leon and Adham each confirm their actual tasks, shared checks, source material, use of assistance and any real expert involvement. Official Moodle selection is owner-confirmed. Confirm the delivery date. | Credit only confirmed work. Authentic dated material may supplement the initial commit. Do not manufacture a contribution timeline. |

**Exit** — document the approved scope, primary comparisons, experiment identity and claim limits. Preserve baseline SHA, input and output hashes, versions and original checkpoint independently of future runs. The owner can resolve credit in parallel with technical work. Final claims depend on that confirmation.

## S1 · Stabilize data and identity before optimization (P0, G1–G4)

1. Separate source acquisition from offline processing. Record resource URLs and IDs, release dates when known, retrieval time, license, cache hashes and schema. Freeze any optional sources actually used. Missing offline input must stop with the exact missing file and no network request.
2. Reconcile every population ID into retained or one explicit exclusion reason. Preserve the unregistered row separately. Report population, age bins, district totals and retention by district. Document demand versus candidate eligibility and any administrative crosswalk.
3. Prefer authoritative ID-based coordinates. Preserve candidate GeoNames IDs, feature subtype, name variants, geographic checks and match reasons. Review ambiguous, historic and shared points against an independent reference. Stable tie-breaking is required for reproducibility but cannot decide an unresolved real-world match. Record approved overrides with source and reviewer.
4. Sort deterministically with an ID tie-break. Persist stable locality IDs and input hashes alongside any numerical positions. Make row reordering either safe by ID or a hard cache miss.

**Regression and acceptance**

- `test_population_ledger_conserves_counts` accounts for all 1,300 rows and 11,101,367 people on the archived inputs. The legacy reconciliation is 1,082 + 217 + 1. Do not force the corrected retained count to be 1,082. Every age total reconciles, identifiers are unique and weights are finite and nonnegative.
- `test_geocoding_order_independence` shuffles aliases and source order, repeats with hash seeds 0, 1, 2 and 42, and compares canonical CSV and coverage graph digests. Include IDs 413, 450, 708, all eight collision pairs and a conflicting high-population alias. No unexplained cross-district point reuse. No candidate decision based solely on a hash iteration order.
- `test_coverage_radius_and_existing_sites` checks a known distance, inclusion at R, exclusion just outside, overlap counted once and valid district membership. Greenfield runs must explicitly record an empty existing set. If existing stations are supported, toy sites 0 and 1 leave zero North capacity, pre-cover 110/260 and cannot be reselected. With b=0 total coverage remains 110 and incremental coverage is zero.
- Review the geographic exclusions and distribution plots before freezing the new input manifest. A final audit should be able to derive each plotted point and population from that manifest.

## S2 · Define the algorithm contract and independent examples (P1, A1–A3)

Depends on S0. Synthetic tests can run alongside S1, with the real-data check after S1.

- `test_table1_marginal_trace` uses an explicitly constructed disjoint example with T1 weights [4,3,3], T2 [10,8], d=(3,0), b=3, α=.25, β=.5. Under the chosen cutoff the unrestricted gains are [10,8,8], restricted gains [4,4,3] and chosen gains [10,4,3]. Require cumulative coverage [10,14,17] and district counts (2,1). State the tie rule. Preserve [4,4,3,10,8] as a separate 18-point example if useful. Avoid claiming a unique source instance.
- `test_guidance_boundaries` covers α and β at 0 and 1, exact gain equality, just below and above threshold, zero marginal gains, ties across districts, empty quotas and invalid or nonfinite values. On the four-cell toy require 110 at (.5,.7), 170 at (.5,.7001), and a declared numerical policy for extremely close comparisons. For b=15 the protected counts must be 0,4,8,12,15 in sweep order. Add .14 × 100 → 14 under decimal intent.
- `test_bound_against_enumeration` enumerates all feasible sets on small overlapping graphs, including a unique maximum and tied maxima. Compare exact objective, every protected gain, finite-step and exponential lower bounds. Test negative data rejection, empty and capped budgets, invalid iteration counts and an arbitrary weak prefix. Reject uncertified prefixes or explicitly disable their guarantee.
- `test_leg_trace_with_scripted_client` supplies fixed responses and records prompts without network use. Verify initialization, one-step versus cumulative policy, Δf and Δh, no hidden look-ahead, proposal repair, reflection use, ablation inputs and return of the final iterate. Test a worse last iterate. Distinguish desired district counts from actual placements. Disable or separately test the optional β=1 variant.
- `test_advice_scores_by_hand` checks A1–A10 at satisfied, partial and violated levels, including zero denominators, contradictory advice and missing/duplicate rule IDs. State a rounding convention and the equal-weight rationale. Make all expected toy metrics and validity assertions determine the example command's exit code.

**Exit** — record the adopted interpretation and prove or qualify every claimed guarantee. A different reference example alone must leave the real solver's decisions unchanged.

## S3 · Make validation independent and comparisons fair (P0, V1–V3)

Depends on S1 and S2 for final integration.

| Regression | Acceptance criterion |
|---|---|
| `test_same_total_wrong_district_counts` | For selection [3,1] require exactly Center 1 and North 1. Reject (0,2), unknown or missing keys, negative, Boolean, fractional and excessive counts. Derive h independently from selected IDs and check all declared hard policies. |
| `test_corrupt_metrics_and_status` | Reject duplicate, Boolean, out-of-range and occupied indices, underfill, overfill, NaN, infinities, a one-resident mismatch on integer data, wrong percentages, alignment and Gini. Check guarantees on recomputed values. Distinguish in-memory precision from serialized rounding. Revalidation cannot erase solver failure. |
| `test_repair_and_transition_history` | Exercise capacity exhaustion, sum-preserving moves of 0/1/2/3, missing fields, extra districts and invalid types. Repaired proposals must be feasible with at most two transfers from the previous realized counts or produce explicit failure. Record proposed, repaired and realized counts separately. |
| `test_equity_weights_and_feasible_sets` | For P=100, E=20, today's formula gives 160 or 320. A total 3× elderly policy gives 140 or 280. Verify the approved choice. Enumerate primary feasible sets on tiny cases. A zero-district solution must be admissible to all primary methods. Report an impossible mandatory minimum as infeasible in the separate policy arm. |
| `test_optimum_certification` | Compare to enumeration. Force timeout with and without incumbent, infeasibility and an open gap. Preserve solver status, objective, dual bound, gap, limit and time. Only a certified optimum can be labeled OPT. Mark ratios and theorem checks unavailable for uncertified references. Distinguish a true zero objective. |
| `test_failures_preserved_in_summary` | Inject one invalid, failed or incomplete run among ten. Show attempts, successes and reasons. Exclude invalid observations from success statistics, mark the configuration incomplete and return a failing publication status. Never silently replace a failed repetition. |

**Exit** — run the existing suite plus these counterexamples. Confirm that every accepted result has a traceable validator decision and every inapplicable claim is visibly marked. Test the historical CSV against the frozen historical input only.

## S4 · Separate replay, simulation and live execution (P0, E1–E4)

Depends on the S1 input manifest, S2 algorithm specification and S3 status contract.

- Keep immutable, separate output locations for archived replay, simulator and any authorized fresh run. Require explicit intent for fresh live mode. Replay must never obtain a live client when a record is absent. A dry run must leave every archived byte unchanged.
- Build run identity from ordered stable input IDs and hashes, advice, code and prompt versions, policy flags, parameter settings, backend, model, generation configuration, iteration count, replicate ID and actual RNG seed where applicable. Record environment, solver and timing policy. Shared configurations may appear in multiple figures with one execution ID.
- For provider work record redacted request metadata, timestamps, model revision when available, response identifiers or verifiable digests, outcomes, usage when available, retries, parsing failures and repairs. Preserve per-step decisions and metrics. Never archive credentials. If provider seeding is unsupported, use honest replicate IDs and document the independent-request protocol.
- `test_checkpoint_mismatch_and_corruption` changes one field at a time, including order, a coordinate, an advice threshold and a prompt. Exercise duplicate keys, truncated tails, invalid booleans, missing iterations, changed OPT, stale metrics and differing terminal states. Require validated reuse only for exact identities. Quarantine or report corruption. A fresh run cannot append to another experiment's log.
- `test_resume_and_backend_isolation` runs a scripted client serially and with multiple workers, interrupts, resumes and checks unique execution IDs, completeness and no duplicate charges in the fake-call ledger. A complete replay makes zero requests. A missing record fails offline. Malformed JSON, partial allocation, empty response and retry exhaustion must be visible.
- `test_alpha_one_provenance` requires the deterministic endpoint to retain its own method, backend, time and sample size of one. Any actual LEG endpoint has its own recorded calls. `test_simulated_publication_labels` rejects every live claim on simulator-only inputs, including notes and map legends.

**Exit** — complete an isolated offline rehearsal and recompute summary metrics from validated records. Confirm cache hits, reused rows, distinct executions and failures can be counted separately. Review live execution scope with the owner only after this evidence is available.

## S5 · Run only the experiments the corrected claims require (P0)

Depends on S1–S4. Freeze a protocol before inspecting new results.

| Change | Minimum experiment impact |
|---|---|
| Table 1 fixture, text, denominator label, per-run threshold, honest Greedy endpoint or outline only | Recalculate claims from intact records. No provider call. Update affected tests, diagrams and documents. |
| Stronger validation or archival metadata | Revalidate existing rows on their exact input. Missing provider or intermediate evidence cannot be recreated by relabeling. Recollect only if keeping claims that require it. |
| Equity weights or removal of its special constraint only | Re-solve Equity in all five distinct (R,b) cases, optionally keep the separate policy arm. Rebuild comparisons. Unchanged LEG and Exact runs can be reused if their identities and evidence permit. |
| Different order only | Prove a bijective ID remap, unchanged graph, tie order and identical decisions before reuse. Otherwise rerun affected methods. |
| Data, coordinates, population, eligibility, district, radius definition or existing-facility policy | Treat as a new problem. Rebuild graphs, all five reference optima, all baselines, affected LEG settings and all dependent outputs. Expect this path after S1. |
| Guidance cutoff, prompts, model, repair behavior or feedback information | Rerun affected LEG protocols and matched comparisons. A pure scoring change may allow rescoring saved final selections only if it never entered decisions or prompts. Quantitative feedback and the simulator use the scores. |

Keep the **three-variable, three-level minimum**. At β=1 vary α over 0/.25/.5/.75/1 with b=15 and R=15 km, b over 10/15/20 with α=.5 and R=15 km, and R over 8/15/25 km with α=.5 and b=15. Compare both feedback modes at α=0 on the same default problem. Label these as separate sweeps. Document what each mode observes, and limit causal claims accordingly.

For the existing design with a deterministic endpoint, nine unique stochastic configurations × ten independent completions give 90 runs. At five iterations and the current two calls per verbal step and one per quantitative step, the nominal workload is **850 logical calls** before retries (80 × 10 + 10 × 5). This is a planning estimate only. Actual charge, limits, access and execution are unverified. Without separate authorization, stay offline. A simulator benchmark must be labeled as a heuristic experiment throughout and cannot answer a live Gemini question.

**Exit** — count ten independently evidenced successes per stochastic configuration, disclose all failures, run deterministic methods once per fixed case and report sample sizes, means and sample SD for stochastic outcomes and time. Report timing boundaries, shared preprocessing, cache state, worker count and latency separately. Never include replay time as fresh inference. Show group-specific minima and below-threshold counts separately from means. Do not tune away unexpected outcomes or assume a 98% success criterion.

## S6 · Regenerate and reconcile deliverables (P1, R1–R5, D1–D3)

Depends on approved S5 evidence and owner-confirmed attribution.

1. Generate all tables, claims, plots, map, diagram, report, slides, notes and outline from one versioned results manifest. Explain mask and tie choices, model assumptions, proxy origin, missing population and alternative trade-offs. Retain the budget reversal and limitations where supported by the new evidence.
2. `test_historical_claims` must reproduce 8/40 below 98% in the archived alpha sweep, 15/90 overall, and 99.1568% represented versus 99.2013% of OPT at R=25. These are **historical fixtures**, not required new outcomes. Verify per-run wording against minima, prohibit unmeasured cost/equivalence claims, and show a representative map's execution ID and corresponding statistics.
3. Update README commands for tested Linux and Windows paths, supported Python and encoding, required inputs, optional acquisition, offline replay, separately isolated simulation and authorized live use. Include expected files, iteration ranges, failure behavior and slide/ZIP builds. Keep pins unless an explicit dependency decision is made.
4. Obtain both owners' confirmation of actual contributions, AI tasks and human verification. Cite exact data snapshots, advice origins and external code. Keep presentation timing to two speakers and remove obsolete claims. Check the typed English report by section and total page count, then render Hebrew slides and inspect equations, clipping, legends and projector readability.

**Exit** — one evidence version across published files, no unsubstantiated numerical or attribution claims, one PDF within 1/3/4/2 and 10 total pages, actual deck and notes aligned.

## S7 · Verify the submission package and rehearse (P2 delivery, P0 if evidence is missing)

Build only from an explicit manifest. Fail for absent required items, mixed backends, stale figures, duplicate evidence, secrets or environment files. Include permitted offline sources or document clearly which steps require download. Keep the processed inputs sufficient for a no-network toy and archived replay.

In a clean extraction, test archive integrity and hashes, install unchanged pins in an isolated environment, run `python -m pip check`, the entire suite, the toy and a network-disabled replay. Compare regenerated metrics and output labels with the manifest. Validate report pages, PPTX, links and static map fallback. Rehearse 3–5 minutes per student plus questions and verify both can explain the model, one failure, one trade-off and one limitation.

**Release criterion** — resolve every P0 finding and attach evidence to each remaining matrix entry or explicitly restrict the associated claim. Confirm the real deadline and final ZIP with the owners. No submission, commit, push or merge is part of this audit.
