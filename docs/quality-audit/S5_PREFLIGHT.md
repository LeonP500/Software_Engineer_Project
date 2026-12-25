# S5A · Offline preflight and live authorization gate

**Offline preparation passed. Live execution is on hold.** This is a deterministic check of the frozen protocol on `work/adham-quality-audit`. No genuine provider request, stochastic final benchmark or submission generation was performed. The preflight is separate from the final experiment, and supplies no live observations.

The owner accepted the [S4 infrastructure](S4_REPRODUCIBILITY.md) after independent review of 123/123 executable cases, both S3 aggregation fixes and a separate inspection of publication safeguards. Two rendering-dependent cases were not independently executable. The local test evidence below is separate from that review.

## 1. Frozen scientific protocol

The [correction plan](CORRECTION_PLAN.md) and owner instructions fix the following design before interpreting the deterministic results. The protocol uses the single-round greenfield model, the S1 eligibility boundary, S2 protected picks, S3 common cardinality constraints and the existing ten equally weighted soft advice rules. No mandatory-minimum policy enters the primary comparison.

| Input | Pin |
|---|---|
| Frozen locality file | `data/frozen/s1-2024-v1/localities.csv`, 1,219 sites and 10,963,973 represented population weight |
| Locality SHA-256 | `50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85` |
| Advice file SHA-256 | `bc6c60c5543acb4799704b06a87a8fbc5426a140cc46c2db5b5864053b9be96e` |
| Ordered schedule SHA-256 | `a6dffdc909947aeffcca9bd2d3ab8f6f72fe4a66ba9eb38c1be9f35e11293cc4` |
| Numerical policy | β = 1, five LEG iterations, ten distinct replicate IDs per stochastic configuration. HiGHS uses 30 seconds per solve and zero requested relative gap |

The schedule hash covers the ordered figure memberships and full task records in `src/experiment_protocol.py`. The full live runner checks the digest, repetitions, iterations and advice hash before creating a run. S4 additionally binds the run to the realized graph and ordered ID hashes, site and advice contents, implementation, prompt version, environment and provider configuration. The frozen schedule has no provider RNG seeds. Simulator seeds are separate. See [S1](S1_FROZEN.md) for the demographic date, representation and licensing caveats.

| Unique stochastic configurations | Radius in km | Budget | α | Feedback | Count |
|---|---:|---:|---|---|---:|
| Default verbal sweep | 15 | 15 | 0, .25, .5, .75 | Verbal | 4 |
| Feedback comparison | 15 | 15 | 0 | Quantitative | 1 |
| Additional budget cases | 15 | 10, 20 | .5 | Verbal | 2 |
| Additional radius cases | 8, 25 | 15 | .5 | Verbal | 2 |

The budget and radius sweeps reuse the default .5 configuration. The feedback comparison reuses the default verbal zero configuration. The α = 1 endpoint is deterministic Greedy, one observation per problem. Both feedback modes see the advice. Verbal feedback adds a separate reflection request with district contributions. Quantitative feedback sees numeric alignment and changes directly. Any comparison concerns these two protocols and cannot isolate the effect of language alone.

- **9 × 10 = 90 stochastic executions** comprising 80 verbal and 10 quantitative. Separate request sequences and replicate IDs do not establish provider-side statistical independence.
- **5 × 3 = 15 deterministic executions** comprising one Exact-ILP, one Equity-ILP and one Greedy per distinct problem.
- **105 unique executions** supply 142 figure rows, with 37 reused memberships.
- **850 nominal requests** comprising 80 × 5 × 2 verbal and 10 × 5 × 1 quantitative requests. This is a planning count before retries. It grants no dispatches and establishes no billable quantity.

The frozen schedule test checks all method counts and rejects altered group membership, order, repetitions and iterations. The simulation dry plan reported 105 executions, 142 rows, 850 requests and zero fresh executions. No stochastic final comparison was run.

## 2. Deterministic evidence

[Machine-readable preflight record](S5_PREFLIGHT.json) SHA-256 `cfc51a9b94e0e5abaccd550ae29b5c9cd2cd99497a07973c4f8bb51b49de1146`. This record contains ordered selected locality IDs, model and graph fingerprints, actual solver termination evidence, objective and dual bounds, gaps and independent cross-checks. The evidence was generated with `.venv/bin/python -B scripts/preflight_s5.py`. The script writes JSON to stdout and does not construct a provider. Preserve the reviewed record when repeating the check.

| R (km) | b | Exact population OPT | Greedy population | Equity population | Equity weighted optimum | Status |
|---:|---:|---:|---:|---:|---:|---|
| 8 | 15 | 8,426,815 | 8,403,919 | 8,249,255 | 13,546,311 | PASS |
| 15 | 10 | 9,898,808 | 9,786,551 | 9,889,491 | 16,262,597 | PASS |
| 15 | 15 | 10,521,879 | 10,429,455 | 10,454,971 | 17,453,685 | PASS |
| 15 | 20 | 10,815,252 | 10,714,363 | 10,807,908 | 18,067,278 | PASS |
| 25 | 15 | 10,954,116 | 10,917,348 | 10,954,116 | 18,351,649 | PASS |

Population columns count the union of represented demand once. Equity uses the approved demand weight $c_i(P_i+2E_i)$, with $c_i=2$ in North and South and one elsewhere. Weighted objective units differ from residents.

**10/10 ILP certificates passed.** Each primary solve returned success, status 0, a feasible incumbent, zero reported gap and a matching maximization objective and dual bound. The S3 absolute numerical tolerance is $10^{-6}$. For example, the 15 km, 15-site Equity objective reported 17,453,685.000000864 and the selected sites give exactly 17,453,685.

The independent formulation minimizes uncovered weight with binary variables $u_i$ and $x_j$, constraints $u_i+\sum_{j:i\in C_j}x_j\ge1$ and $\sum_j x_j\le b$. With nonnegative weights and enough sites a solution using fewer sites can be padded without loss. Total demand weight less the minimum uncovered weight must equal the primary maximum. These ten additional verification solves all returned status 0 and zero gap. They use a separately assembled formulation with the same SciPy/HiGHS engine and frozen graph. They are verification work outside the 15 planned deterministic observations. They do not constitute a second solver implementation or an exact-arithmetic proof.

**5/5 Greedy checks passed.** Rebuild integer marginal gains by set difference, enforce first-index ties, compare every ordered choice, recompute coverage and verify the S3 finite and exponential guarantees against certified population OPT. Saved-record tests independently map stable site IDs back to the frozen graphs and recalculate the population and weighted objectives without running the five problems again.

## 3. Live controls and failure policy

The pre-fix fake transport made a proposal and feedback call after an injected Exact failure. The corrected runner finishes and validates every required deterministic task before any live dispatch. A failed, missing, mismatched or uncertified baseline on **any** of the five problems stops the entire live schedule. The demonstration requires all three baselines for its problem. Preflight certificates are evidence for review, never reusable observations in a fresh final run.

| Control | Enforced behavior |
|---|---|
| Global authorization | Live use requires explicit authorization, model, nonsecret unique authorization ID and positive integer dispatch limit, request timeout, output limit and failure threshold. No monetary or request allowance is selected here. A new run cannot claim a previously bound ID |
| Persistent accounting | The exclusive S4 run lock and a worker mutex serialize claims. Before dispatch, persist the request and an exclusive numbered slot under `runs/authorizations/ID/`. Bind the ID to the canonical run path and manifest. Verify the entire slot set against the journal on resume. Missing, altered or inconsistent evidence fails closed |
| SDK boundary | Consume a one-use reservation bound to the execution, operation and prompt digest. Set the SDK HTTP timeout in milliseconds, explicit output-token bound and one SDK attempt. The wrapper may retry explicit rate-limit rejections up to six attempts total. Every retry consumes a new slot. No refund for an uncertain or unused reservation |
| Uncertainty | A transport exception immediately pauses new dispatches. An interrupted claim or unmatched journal entry blocks reuse. A timeout does not prove that remote processing stopped. Requests already in flight may still complete |
| Widespread failures | Pause at the explicitly authorized cumulative count of distinct failed stochastic executions. Count a repetition once even if its response and terminal record both describe failure. Preserve partial, malformed, empty, exhausted and uncertain outcomes. Do not silently replace a failed repetition |
| Resume and publication | A clean interruption can resume only with the same identity, authorization and remaining allowance. Reconstruct pauses from durable outcomes. Cap exhaustion or an incomplete plan cannot be published as a completed benchmark. Retain attempts, failures, reasons, actual successes and missing repetitions separately |

These controls scope one owner authorization across the local checkout, output directories, concurrent workers, retries and resumes. They depend on intact local files, exclusive creation, locking and sync semantics. They do not enforce provider-wide spending across unrelated machines or credentials. Do not delete or reset the ledger. Resolve uncertain requests with the owner and provider before considering further authorization. No exactly-once billing guarantee is possible.

## 4. Local readiness and proposed authorization

| Check | Evidence and status |
|---|---|
| Python and packages | **PASS** · Python 3.12.3, SciPy 1.18.1, NumPy 2.5.5, pandas 3.1.2. Local `google-genai` 3.12.0 matches the UTF-16 requirements pin. `.venv/bin/python -B -m pip check` found no broken requirements |
| Local SDK interface | **PASS** · Imported installed configuration types and used a fake client to verify timeout, one SDK attempt and output-token forwarding. No provider endpoint was contacted |
| Live environment | **FAIL — not configured** · The current shell has no usable `GEMINI_API_KEY` and no configured `GEMINI_MODEL`. The runner requires an explicit model argument. No credential values were printed or persisted. An environment variable alone would not verify access |
| Provider availability and terms | **UNVERIFIED** · Exact model identifier and revision, account eligibility, endpoint availability, quotas, rate and token limits, request latency, output truncation, actual token usage, retry billing and cost remain unknown |
| External execution | **UNVERIFIED** · Zero genuine requests. All dispatch and failure tests used fakes. The full comparison, external cancellation behavior and billing were outside S5A |

### Owner decisions required before live work

1. Approve the scientific schedule, the unchanged S1 scope and the advice description below. Confirm whether the intended evidence requires a live comparison. Offline tests cannot answer a live model question.
2. Identify the exact provider project and model available to the team, confirm permitted data use, quota and billing terms, and arrange credential injection privately. Never put a key in the protocol, CLI arguments, evidence or chat.
3. Supply a new nonsecret authorization ID and the maximum total number of **dispatch attempts including retries**. Decide the separate monetary ceiling, acceptable usage and provider-side cost controls. **Both the dispatch allowance and monetary ceiling remain unset.** The local gate counts attempts and cannot enforce a currency amount. Input, output, reasoning and retry usage may have different billing treatment.
4. Approve or revise the proposed operational settings. Start with one worker, temperature 0.7 and explicit rate-limit retries only, up to six attempts including the first. Set the minimum inter-request interval using verified account limits. Proposed technical settings for review are 60,000 ms HTTP timeout, 1,024 maximum output tokens per response and a pause after three failed repetitions. These are proposals, not live defaults. Any uncertain outcome pauses immediately. SDK HTTP timeout semantics cannot guarantee a total wall-clock deadline or cancellation. Worker-local pacing alone cannot guarantee account-wide rate compliance.
5. Confirm the no-redraw policy, who reviews pauses, and whether to stop with incomplete evidence if ten successes cannot be documented. Any revised collection plan requires separate review, preservation of failed observations and explicit authorization. Do not approve retrospective tuning based on outcomes.

No authorization has been provided by this document. The model, access and spending decisions must come from the owner.

## 5. Advice construction and provenance

The checked-in [advice file](../../data/expert_advice.json) describes ten statements under four stakeholder roles, inspired by §5.1 of the paper. The observable construction pairs each English preference with a role, an ID, a rule type and numerical parameters. It intentionally mixes regional equity, age distribution, emergency readiness and operational balance. The implementation gives equal weight to the ten individual bounded scores after six-decimal component rounding. Imperative wording such as “must” still denotes soft advice in the primary comparison.

| ID | Hypothetical perspective | Operational preference |
|---|---|---|
| A1 | Regional equity | North and South combined receive at least 45% |
| A2 | Regional equity | Tel Aviv and Center combined receive at most 30% |
| A3 | Regional equity | At least one site per district |
| A4 | Geriatric care | Match district facility shares to shares of residents aged 65+, using one minus total variation distance |
| A5 | Geriatric care | At least two sites in Haifa |
| A6 | Emergency readiness | South receives at least two more sites than Tel Aviv |
| A7 | Emergency readiness | At least three sites in North |
| A8 | Emergency readiness | At least two sites in Jerusalem |
| A9 | Operations | Largest and smallest district allocations differ by at most four |
| A10 | Operations | At least two sites in Center |

A3, A5–A8 and A10 together require at least 14 sites across the seven districts. The ten-site case therefore contains unavoidable tension. These targets do not establish clinical priorities, travel times or service standards.

**Provenance remains unverified.** The file history available here begins at the initial project import `7f2b80c`. It does not establish who drafted or edited each statement, when or how they were elicited, whether AI assisted, the sources of the thresholds and factual rationales, or whether any practitioner reviewed them. The paper's methodology cannot establish the origin of these particular statements. The owner must confirm authorship, AI assistance, source records, reasoning for the thresholds and any actual expert participation before stronger attribution. No advice text, parameter or weight was changed.

Recommended disclosure for future deliverables follows.

> We evaluate ten hypothetical stakeholder preferences defined for this Israeli locality benchmark. Each is paired with a scoring rule. The role labels illustrate competing policy perspectives. We have no verified evidence of interviews or endorsement by MDA, clinicians or public authorities.

## 6. Review evidence and stop condition

**PASS · 145 passed in 42.49 seconds**, including 20 S5A cases. The complete command was `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider` with `MPLCONFIGDIR` set to a temporary directory. `git diff --check` passed. The 90-file pre-S5A SHA-256 inventory showed six modified scripts or implementation files and 84 unchanged files, including all previously inventoried data, advice, historical evidence and submission artifacts.

S5A regression coverage includes the frozen schedule, independent certificate checks, forged results, a failure at the last radius, timeout with incumbent, failed Greedy and Equity baselines, refusal of missing and malformed limits, retry and resume accounting, a race for the last slot, a reused ID, altered ledger evidence, uncertain responses, cumulative failures and the fake SDK boundary. The earlier S4 rendering tests were included locally.

**Authorization gate.** Preserve this evidence and stop. No live run or final deliverable update is authorized by a successful offline preflight.
