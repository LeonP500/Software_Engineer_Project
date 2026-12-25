# LEG-Israel scientific baseline audit

**24 December 2026 · Task 2 · Hold the submission for correction**

The checked-in data support the arithmetic of the saved results. They do **not** establish national coverage, an identical comparison across all five methods, or ten independently seeded Gemini executions per setting. The largest reproducibility risk is that an ordinary data rebuild silently changes which places the saved indices mean.

Scope is commit `7f2b80c03f3ee7ac6a5f0b261f73569b2827471f` on `work/adham-quality-audit`. Paths and one-based lines refer to that commit, including CSV headers. Selected indices are zero-based. See the [requirements matrix](REQUIREMENTS_MATRIX.md) for grading evidence and the [correction plan](CORRECTION_PLAN.md) for tests, rerun decisions and release criteria.

**P0** blocks reliance on a result or a submission claim. **P1** affects interpretation, repeatability or required documentation. **P2** concerns presentation and delivery. “Confirmed” means a file comparison, code path or reproducible counterexample establishes the finding. “Unverified” identifies missing evidence. The audit does not infer misconduct, real-world coordinates or authorship from missing evidence.

## Evidence retained from Task 1

| Check | Status and evidence |
|---|---|
| Workspace and Git | **PASS**. `pwd -P` returned `/home/adham-lnx/software_engineering_project/leg-israel`. `git remote -v` identified `https://github.com/LeonP500/Software_Engineer_Project.git`. `git branch --show-current` and `git rev-parse HEAD` matched the branch and SHA above. `git status --porcelain` was empty before and after Task 1. All 51 tracked file hashes matched. |
| GitHub | **PASS at Task 1**. `git ls-remote --symref origin HEAD refs/heads/main refs/heads/work/adham-quality-audit` returned main at this SHA and no matching remote audit branch. `gh repo view` reported WRITE. No publish operation tested. |
| References | **PASS for content, FAIL for paper byte identity**. `sha256sum` verified both originals against `../healthalloc/docs/sources/SHA256.json`. The DOCX matched (`2772606e…`). Paper SHA-256 prefixes were `02659294…` original and `5cf2c414…` repository. All nine pages had identical extracted text (`cmp`) and pixel buffers at 144 dpi (PyMuPDF). Both instruction documents, README and three test modules were read. The source directory lacks a second lecturer PDF. Its identity was **unverified locally** in Task 1 and is now **confirmed by the owner**. The two-page PDF controls. |
| Environment | **PASS on Linux x86-64**. `python3.12 -m venv .venv`, Python 3.12.3, pip 24.0. `file -i` and BOM inspection found UTF-16LE, FF FE, CRLF. `.venv/bin/python -m pip install -r requirements.txt` installed all 54 versions unchanged. Metadata comparison found no mismatches and `pip check` found no broken requirements. |
| Offline tests | **PASS for execution**. `.venv/bin/python -B -m pytest -v -p no:cacheprovider` gave 10/10 in 4.77 s (3 constraints, 4 edge, 3 toy). `.venv/bin/python -B scripts/run_toy_example.py` gave Exact and Greedy 170/0.50, guided 110/1.00, 170/0.50, 110/1.00 and simulated LEG 110/1.00. Credentials were omitted and dotenv disabled. See A1 for the failed reproduction claim. |
| Artifacts | **PASS for presence and integrity**. `unzip -t` passed on the example submission. All 44 members matched after newline normalization, 38 byte-for-byte. PDF 7 pages, PPTX 10 slides, diagram and 4 figures readable, HTML map present. Three CSVs contain 142, 120 and 34 data rows respectively for runs, iterations and summaries. Config and 90 JSONL records parsed. Live execution was not verified. |

Task 2 used read-only file inspection and in-memory Python probes with `-B`, no credentials and dotenv disabled. No network requests, benchmark exports, file rebuilds or live model calls were needed. In-memory captures intercepted the downloader's output before any write. The supplied PDF, deck including notes, outline, generators and ZIP were checked separately.

## G · Geography and the population denominator

### G1 · P0 · Confirmed exclusions and unequal representation

The cached tables contain 1,300 unique population IDs and 1,331 unique locality IDs. Each population row reconciles to its age bins. For retained IDs the total, 65+ and 0–5 fields agree with the source. The 1,082 retained IDs contain 1,578,945 people aged 65+. The losses arise in the join and name matching, not an age-field mismatch.

| Stage using the cached inputs | Records | Population |
|---|---:|---:|
| Original population table | 1,300 | 11,101,367 |
| No locality join, unregistered ID 0 | 1 | 38,532 |
| Joined but no coordinate name match | 217 | 648,520 |
| Retained | 1,082 | 10,414,315 |
| Excluded in total | 218 | 687,052 (6.19%) |

`scripts/download_israel_data.py:232-284` uses an inner join, skips unmatched rows and does not emit a rejection ledger. The cached replay found no additional nonpositive, unmapped-district or out-of-bounds losses. See `data/raw/population_by_age.json:4-18,19786-19794,21064-21072,23314-23322` for ID 0 and missing IDs 3616, 3780 and 9400. ID 3780 alone represents 76,082 people.

| Project district | Retained IDs | Retained population | Unmatched population after join |
|---|---:|---:|---:|
| Center | 233 | 2,586,360 | 41,354 |
| Haifa | 91 | 1,264,729 | 17,071 |
| Jerusalem | 67 | 1,435,152 | 50 |
| Judea & Samaria | 32 | 167,994 | 385,350 |
| North | 398 | 1,629,442 | 93,047 |
| South | 247 | 1,552,072 | 111,648 |
| Tel Aviv | 14 | 1,778,566 | 0 |

The district labels follow the project's mapping (`scripts/download_israel_data.py:29-61,268-275`). Only 30.36% of joined population in its Judea & Samaria group remains. Missing demand and missing candidate sites both affect optimization. Coverage, district Gini and the elderly distribution apply only to the retained population. The raw total also includes unregistered people and is not an independently established national denominator. Coverage of omitted people is unknown.

### G2 · P0 · Confirmed coordinate collisions, unresolved location identities

Grouping `data/israel_localities.csv` by the exact latitude and longitude gives **1,074 distinct points**, eight pairs of IDs (16 rows, 44,092 people), five pairs across districts. The following are CSV line pairs.

| Cross-district | Same district |
|---|---|
| 98/712 Daliyat Al-Karmel and Karmel | 151/1072 Qiryat Ye'arim and institution |
| 126/1026 Jaljulye and Gilgal | 840/994 two Zohar records |
| 548/1075 Avigedor and Ya'el | 1062/1080 Deir Rafat and Giv'at Shemesh |
| 660/814 Ma'on and Nirim | |
| 711/1039 Ramat Dawid and Ayanot | |

The Ma'on and Nirim rows share (31.33559, 34.39507), GeoNames ID 294027 named Nirim (`data/raw/geonames_IL.zip`, `IL.txt:1343`). The R=25 Equity run selects index 658, the Ma'on row, as its only Judea & Samaria placement (`results/experiment_runs_raw.csv:133`). District representation therefore depends on a disputed match. **No saved selection contained both members of a pair.** Different IDs can represent distinct populations at a common centroid. Neither deleting one population nor accepting both sites without review is supported.

The loader keeps every class P subtype, collapses normalized aliases by population, tries Hebrew before English and checks a broad bounding box (`scripts/download_israel_data.py:97-104,128-152,196-200,277-297`). Of the chosen lookup names, 26 have multiple distinct GeoNames points before collapse. CSV lines 849 and 1045 even map to feature code PPLQ (`IL.txt:2813,82`). For ID 450 there is also a PPL candidate at `IL.txt:2814`. These are review flags. The correct location for each ambiguous ID needs corroboration from an authoritative ID-linked source.

### G3 · P0 · Confirmed unstable rebuild and incompatible checkpoints

In fresh Python 3.12 processes, set `PYTHONHASHSEED` to 0, 1, 2 and 42. Call `scripts.download_israel_data.main(use_cache=True)` with `requests.get` forbidden, `Path.mkdir` suppressed and `DataFrame.to_csv` intercepted using an autospecced mock. Compare the captured frame by ID and then by position to the checked-in CSV. No disk output is necessary.

| CSV line / ID | Saved point | Cached replay with seed 0 | Distance from saved point |
|---|---|---|---:|
| 472 / 708 | 32.97987, 35.16331 | 32.99865, 35.52399 | 33.7 km |
| 849 / 450 | 31.46126, 34.50079 | 32.03991, 34.91038 | 75.1 km |
| 905 / 413 | 31.20303, 34.53473 | 29.56040, 34.93621 | 186.7 km |

Seeds 2 and 42 match seed 0. Seed 1 returns the saved point for 708 and still differs for 450 and 413. The alias set iterates in hash-dependent order and there is no total tie-break for equal GeoNames populations (`scripts/download_israel_data.py:141-142,198-200`). Both candidates for each of these three IDs have population zero in the dump (`IL.txt:443,2813-2814,2967-2968,6227`). Pinning one seed would freeze an arbitrary choice.

Two separate sensitivity checks isolate the effects.

- **Coordinates only.** Align by locality ID, retain the saved selections and recompute their coverage with seed 0 coordinates. The number of changed unordered coverage edges at 8, 15 and 25 km is 95, 258 and 483. Coverage changes in 137/142 exported rows, including −17,150 people on raw line 132. Seed 1 changes 125/142. These are sensitivity measures on reused rows, not new benchmark outcomes.
- **Order only.** All four rebuilds preserve the population sequence but move IDs at 245 positions. There are 424 rows tied on population and no secondary ID sort (`scripts/download_israel_data.py:301-303`). Reinterpreting saved positions on seed 0 changes at least one ID in 131/142 rows and 80/90 checkpoints. Index 796 on raw line 5 means ID 360 in the CSV and 257 in the rebuild (CSV lines 796–800). The original environment's exact ordering cause is unknown. The incompatibility is observed. `src/experiments.py:65-66,171-180` restores positions without checking identity.

### G4 · P1 · Provenance and facility assumptions

The two CKAN IDs and GeoNames URL are present (`scripts/download_israel_data.py:26-27,64-94,112-125`). Fresh downloads also try two mutable GitHub lists, assign a synthetic priority of 1,000,000 to arbitrary string fields and do not cache those responses (lines 156–191). Every saved point has a counterpart in the cached GeoNames class P records. Actual source choice per row, retrieval and demographic reference dates, optional-source use and any manual corrections remain **unverified**. No immutable source manifest or row-level match decisions are exported.

`src/models.py:47-59,85-86` defaults existing facilities to empty and counts all candidates. `src/data_loader.py:55-64,94-115` never loads stations. This is a static, greenfield, uncapacitated radius model. It measures covered population, not incremental service over an existing network or actual ambulance response. Existing-site exclusion on these data is vacuous. An in-memory toy with North sites 0 and 1 already occupied still reports North capacity 2. At zero new budget LEG reports 0% despite 110 of 260 already covered (`src/solvers/leg.py:137-160`, `src/evaluator.py:24-43`). These are latent extension defects, separate from current results.

## A · Paper fidelity and mathematical scope

### A1 · P1 · Confirmed Table 1 mismatch and a paper ambiguity

AIFQ1928 p. 5, Table 1 selects marginal gains **10, 4, 3**, totaling **17** from an empty set. `tests/test_toy_example.py:50-75` uses disjoint weights [4,4,3,10,8], so indices [3,0,1] yield **10, 4, 4 = 18**. This is a valid different example. It cannot verify the table's third gain. The paper does not uniquely specify a full coverage graph or the optimum from that trace. The displayed 2.6 bound fits a constructed OPT of 22. It is not an independently supplied paper value.

The error propagates to `README.md:47,95`, report p. 3 (`scripts/build_report_pdf.py:216-236`), slide 5 and its notes (`scripts/build_presentation_he.py:573-598`), and `scripts/generate_architecture_diagram.py:113-115`. The separate four-cell example analogous to Fig. 4 passes. Its script asserts the guided cases but only prints the two baselines and final LEG validity before unconditionally printing success (`scripts/run_toy_example.py:90-98,116-137`).

Algorithm 2 line 8 prints `|S| > ceil(αb)`. At α=0.25, b=3, iteration 2 still tests the gain threshold at size 1. Equality holds (4 ≥ 0.5 × 8), so the printed pseudocode can select the guided candidate too. This row does not distinguish the implementations. The rounding discrepancy remains. Table 1 tests size against 0, and §4.1 describes at least the first ceiling number of protected steps. `src/solvers/greedy.py:144-189` uses `>= ceil(αb)` to release the restriction after exactly that many steps. That interpretation agrees with the example's decisions and Fig. 4 at α=0. Document the discrepancy and test the chosen interpretation. A literal change to `>` would change experiments.

### A2 · P1 · Algorithm 1 implements a defensible adaptation

| Paper reference | Observed behavior and qualification |
|---|---|
| §4.1, Algorithm 1 lines 3–7 | Greedy starts the run. District statistics, advice, initial counts and current coverage reach the prompt. The full site list S₀ does not. A repaired proposal guides a fresh selection each iteration (`src/solvers/leg.py:31-71,117-135,168-231`). |
| Step 2, at most two transfers | `src/solvers/llm_client.py:35-75` clamps positive deltas relative to the preceding realized allocation when it sums to budget. This limits the **proposal**. The unrestricted fallback can depart from it. No independent check of realized transitions or persisted proposal history exists. With b=5 on four sites the repair returns a sum of 4, while the prompt demands 5. |
| Eq. 5, steps 3–4 | `src/solvers/leg.py:233-268` computes coverage and district deltas, overlapping district contributions and reflection. The quantitative arm gets the numeric alignment score and its change directly. The verbal arm receives advice and a separate reflection, with no identical score input. This compares two feedback protocols. It cannot isolate language alone. Both arms retain the advice text. |
| Eqs. 6–7, §5.4 | The editable prompt is replaced with one transition and feedback (lines 270–293), consistent with a short history window but different from literal cumulative concatenation shown on slide 2 (`scripts/build_presentation_he.py:447`). The last iterate is returned, as specified. The final reflection cannot affect that result. |
| Remark 2, §4.3 | Optional β=1 mode is off by default. It fixes a greedy prefix after prompting without conveying the minimum in the prompt and still calls GuidedGreedy (`src/solvers/leg.py:108,163-168,210-231`). This is a variant. The single-round scope excludes Algorithm 3 and Theorem 4.2. The lecturer permits that choice. |
| §3.1 Eq. 2, §5.1 | `data/expert_advice.json:1-104` defines 10 rules under four roles. `src/evaluator.py:91-210` implements their functions, rounds each to six places and averages with equal weight. Eq. 2 uses a sum, and the paper's experiment uses 20 generated statements and a synthesized proxy. The scale change preserves rankings for fixed rule counts before rounding. Report p. 2 should explain this choice, the demographic inputs and scoring code. The JSON alone lacks the functions. |

### A3 · P1 · Bound applies within a specific contract

For a fixed, nonnegative weighted union of coverage sets, marginal gains decrease as the selected set grows. With b positive and feasible, an empty start, no additional hard placement restrictions and a true maximum-coverage OPT on the same ground set, at least one available site gains at least `(OPT − f(S))/b`. This follows by upper-bounding the benefit of adding the optimal set by the sum of its at most b individual gains. Each protected choice therefore shrinks the remaining gap by a factor at most `1 − β/b`. After `k = ceil(αb)` protected choices, monotonicity preserves at least `[1 − (1 − β/b)^k] OPT`. This implies the paper's fractional-exponent and exponential lower bounds, taking the zero-step bound as zero. It proves nothing about alignment, fairness, real geography, or a 98% threshold.

`src/solvers/greedy.py:119-144,153-196` masks occupied sites, uses the unrestricted best on missing eligible districts and debits a quota only on a guided pick. `src/evaluator.py:213-215` and `src/validator.py:61-75` check only the weaker exponential form when parameters and a positive OPT are supplied. Replaying the saved ordered selections against independently rebuilt gains found no protected-step violation for Greedy or LEG and no final violation of the stronger fractional bound. All saved β values are 1. The α=0 bound is zero, so passing it alone supplies little evidence.

| In-memory boundary probe | Observation |
|---|---|
| Four-cell toy, b=2, d North 2 | (α,β) = (0,1) and (1,0) give [1,0]. (1,1) gives [3,1]. At α=.5 the threshold equality β=.7 selects 70 and β=.7001 selects 100. |
| Precision | β=.700000000005 also accepts 70 against 100 due to `+1e-9`. Exact inequalities require an explicit numerical convention. `ceil(.14 * 100)` returns 15 because the product is 14.000000000000002. Saved quarter-step α values avoid this issue. |
| Ties | With four equal gains and d Center 2, Greedy takes [0,1] while (1,1) GuidedGreedy takes [2,3]. Both have maximum step gains. Counts and alignment can differ. |
| Initial selections and invalid inputs | With b=1, α=β=1 and arbitrary prefix [0], the function returns 40 against OPT 100, below 63.21. Arbitrary prefixes cannot count as certified steps. Direct GuidedGreedy validates α and β. `run_leg` with zero iterations accepted α=1.2, β=−.1 via the loop bypass (`src/solvers/leg.py:111-118,188,320-323`). |

For b larger than availability the code caps the target. State the effective budget and use an optimum for that problem. Zero budget and empty inputs are conventions outside the theorem. For fixed existing coverage use a consistently defined residual objective and exclude occupied candidates. Negative or invalid data, unverified prefixes and extra feasibility constraints require explicit treatment.

## V · Validation and comparison

### V1 · P0 · Confirmed false positives

Using `build_toy_instance()` and `run_greedy(instance, 2)`, hold [3,1] and coverage 170 fixed. Use `dataclasses.replace` for each mutation and call `validate_allocation`. Each case below independently returned `(True, [])`.

- Replace true Center 1, North 1 with Center 0, North 2, with only an unknown district X=2, with Center −1 and North 3, or with fractional 0.5 and 1.5.
- Supply NaN coverage, or an alignment of 25 with Gini −4 and population percent −1, or replace index 1 by Boolean true.
- On the full R=15, b=15 Greedy allocation, increase 10,059,682 by 1,000. The validator still passes.

`src/validator.py:36-59` accepts Boolean integers, checks only the sum of district counts, tolerates a relative coverage error of 0.0001 and lacks finiteness and derived-metric checks. The guarantee uses reported coverage. Lines 77–79 replace validation state, so solver failures need their own durable status. The independent sum-preserving attack is absent from `tests/test_constraints.py:62-70`. Lines 21–25 use counts too broad to catch G1–G3. These tests expose validator weaknesses. The intact saved final vectors did reconcile.

### V2 · P0 · Equity-ILP comparison changes feasibility and weights

`src/solvers/ilp.py:174-211` defaults to a minimum of one placement per district whenever b≥7 here. This promotes soft rule A3 (`data/expert_advice.json:28-35`) to a hard condition only for Equity. Exact, Greedy and LEG can leave a district empty. Raw lines 2–4 illustrate this difference. The same-constraints claim in `README.md:13-16`, report pp. 2 and 7 and slide 4 is false. A common weighted-only comparator and a separately labeled policy scenario would separate objective effects from constraint effects. A common constraint on all methods would require a new feasibility and approximation analysis.

The objective is `(P + 3E) × m` with m=2 in North/South, 1 elsewhere. P already includes E. Relative to a nonelderly person outside the periphery the weights are 1, 4, 2 and 8 for ordinary, elderly, peripheral ordinary and peripheral elderly respectively. The report and slide say 3× elderly (`scripts/build_report_pdf.py:194-199`, `scripts/build_presentation_he.py:537-541`). Intended weights need approval. Minimum rows silently shrink to availability (`src/solvers/ilp.py:98-107`). With both North sites already occupied, b=2, Equity returned Center 2, North 0 and passed. In the saved greenfield rows all Equity minima hold.

**Timing also needs a common definition.** Greedy times selection, charging the first call for the cached coverage matrix (`src/solvers/greedy.py:21-32,81-89`). LEG starts with that cache already populated in the benchmark and times scoring, feedback and network waits, including a final reflection (`src/experiments.py:152-155,264-274`, `src/solvers/leg.py:115-122,238-295`). The ILPs time model construction and solution before scoring (`src/solvers/ilp.py:139-152,189-219`). The observed default mean of 106.766 s for verbal LEG has a sample SD of 58.127 s (raw lines 5–14). The reported times describe these implementations under this protocol. Separate setup, end-to-end time and inference before attributing differences to algorithm complexity.

### V3 · P0 · OPT evidence and failure handling

Binary placement and continuous coverage variables are appropriate for this nonnegative objective (`src/solvers/ilp.py:43-96`). A 30 s limit and solver success flag alone do not archive exactness. Status, objective bound and gap are absent from the CSV. A failed incumbent can be passed downstream as OPT even if marked invalid (lines 118–130,139–171 and `src/experiments.py:147-156`). The ratio falls back to 1 when OPT is nonpositive. A bound is written even for Equity despite its different objective (`src/experiments.py:35-66,270-271`).

**Positive cross-check.** In memory, captured the existing MILP formulation with the SciPy call requesting `mip_rel_gap=0` and an 80 s limit. All five distinct (R km, b) cases returned status 0 and gap 0 with matching primal and dual values to numerical precision. The saved optima on this CSV are supported.

| (R, b) | (8, 15) | (15, 10) | (15, 15) | (15, 20) | (25, 15) |
|---|---:|---:|---:|---:|---:|
| Covered residents | 8,135,555 | 9,614,869 | 10,119,335 | 10,314,866 | 10,409,642 |

`src/experiments.py:334-381` includes invalid rows in means, fills missing statistics with zero and separately exports flags. `scripts/run_experiments.py:78-105` still plots and prints success-path outputs. Uncaught worker errors propagate (`src/experiments.py:255-258`) without a complete failed-run record. These are confirmed failure paths. No saved final row has a false validation flag.

## E · Experiment provenance and reproducibility

### E1 · Confirmed internal consistency, limited external evidence

For `results/checkpoint_gemini_gemini-3.5-flash-lite_it5.jsonl:1-90`, reconstructed each key from radius, budget, α, β, feedback mode and label. Checked backend, labels 100–109, iterations 0–5, terminal metrics and matching CSV fields excluding the reused experiment group. All 90 keys are unique. All 540 iteration metric records have the expected indexing and final values at export precision. The 120 feedback records match `results/experiment_iterations.csv:2-121` as a multiset. All 34 grouped counts, means, saved sample standard deviations and validation flags reconcile to raw rows (`results/experiment_summary.csv:2-35`). The 9 stochastic settings have 10 labels each, **not** a complete factorial design.

| Source of the 142 displayed rows | Count | Interpretation |
|---|---:|---|
| Distinct checkpoint keys | 90 | 80 verbal, 10 quantitative. All carry the Gemini label. |
| Repeated checkpoint rows | 30 | Verbal α=0 appears in feedback and alpha. Default α=.5 appears in alpha, budget and radius. Shared values are reasonable within separate panels. Never count them as independent repeats. |
| Baseline entries | 21 | Three deterministic methods times five distinct (R,b) cases give 15 unique cases. Six entries repeat across panels. |
| Relabeled Greedy | 1 | Raw line 65 copies line 3 including 0.009136 s, with changed group, method, backend and seed. No LEG run occurred on this path. |

For each of 142 rows, recomputed spherical distances using the dot product of unit vectors and Earth radius 6371.0088 km. Rebuilt unions, cardinality, indices, district vectors, percentages, ratios, Gini via pairwise absolute differences, and the ten rules from counts and demographics. Counts, metrics at saved precision and applicable bounds agree with the checked-in CSV. This verifies the final allocations' arithmetic. Intermediate selected sites, repairs and provider interactions cannot be reconstructed from scalar trajectories.

### E2 · P0 · Backend and independent repetition claims

- `src/experiments.py:22-32,125-129,183-196` seeds only the simulator. `src/solvers/llm_client.py:124-167` sends temperature 0.7 and optionally JSON mode, with no run seed. The live numbers are **replicate IDs**. Distinct unseeded requests could be independent. Independence and actual network execution are **unverified**. Ten labels do not prove ten independent seeds.
- `src/experiments.py:287-293` explicitly rebrands Greedy as LEG-Verbal at α=1, even giving it a Gemini label. It is defensible to show a deterministic greedy endpoint, clearly identified. It supplies no live runtime or ten-replicate evidence. See A3 for ties.
- `src/solvers/llm_client.py:211-239,249-300` scores candidate allocations directly against the evaluator's rules. Verbal and quantitative simulator weights and noise differ by design. The proposal ignores the supplied prompt. With the same seed, changing only prompt text did not change proposals on the toy for seeds 0–4. A simulator comparison cannot establish an LLM reflection effect.
- As a diagnostic, ran `run_leg` in memory using `SimulatedLLMClient` with each checkpoint's label, mode, R, b, α, β and five iterations. Of 90, five matched final coverage, four matched the ordered sites, and one matched the entire coverage and alignment trajectory within 1e−8. Shared outcomes on a constrained problem do not authenticate or disprove a provider. No simulator output was saved or substituted.

### E3 · P0 · Checkpoint trust and silent degradation

`src/experiments.py:70-102,125-131,171-214` uses a filename with backend, model and iteration count, then a key without dataset, row order, advice, code, prompt, solver, generation settings or schema fingerprints. Cache hits trust stored validation and OPT and need not contain a complete trace. Duplicate keys overwrite earlier entries when loaded. A truncated JSON line aborts parsing. Disabling resume ignores old records while the writer still appends. The CLI exposes no explicit replay-only or fresh-run switch (`scripts/run_experiments.py:31-76`). The current file parsed cleanly. G3 demonstrates why stale reuse would be unsafe.

A malformed allocation response silently returns the preceding vector. Missing keys default to old values and floats can be truncated (`src/solvers/llm_client.py:189-197`). Calling this parser path with a local stub returning `broken` gave the unchanged toy counts. No provider was contacted. `src/solvers/leg.py:192-208,282-293,318` discards the raw response, truncates feedback and retains at most five repair notes. The checkpoint omits those notes, proposed and repaired counts, prompts, per-step sites, timestamps, request IDs, retries and usage. Rate pacing is per client, with multiple workers. Real call counts, quota, cost and fallback frequency remain unverified.

### E4 · P0 · Output contamination

Both README experiments default to `results/` (`README.md:97-114`, `scripts/run_experiments.py:48-52,78-95`). One dry run can replace published CSVs, config, plots and map while leaving old live checkpoints. Summary grouping omits backend. The PDF reads some metrics and a backend tag but hardcodes live conclusions, values and 90 runs (`scripts/build_report_pdf.py:101-132,255-285,298-347,368-375`). The slide builder also hardcodes live success (`scripts/build_presentation_he.py:294-315,405,583,629-650,731-744`). A simulated rebuild can therefore present simulated numbers as live. No evidence establishes that such an overwrite happened here.

## R · Claims checked against saved evidence

Raw and summary below mean `results/experiment_runs_raw.csv` and `results/experiment_summary.csv`. Use `100 f / 10,414,315` for represented population and `100 f / OPT(R,b)` for optimization performance. These are different percentages.

| Claim and location | Audit finding |
|---|---|
| **R1 · P0** Report p. 5, Fig. 2 and slide 7, `scripts/build_report_pdf.py:312-315`, `scripts/build_presentation_he.py:648-651` | **False as a per-run claim.** Of 40 stochastic alpha-sweep rows, 8 fall below 98% of OPT (raw 26, 34, 38, 46, 51, 60, 62, 64). The minimum is 97.5291% at α=.25, ID 103. The four stochastic means are 98.4245%, 98.3692%, 98.4018%, 98.1892%. The 99.4105% endpoint is Greedy. Across 90 unique checkpoint keys, 15 fall below 98%, with a minimum of 93.4211% at b=10 (raw 70, checkpoint 52). This is consistent with Theorem 4.1. |
| **R2 · P0** Report p. 5 and slide 8, `scripts/build_report_pdf.py:323-327`, `scripts/build_presentation_he.py:671-672`, `src/visualization.py:210` | **Wrong population scope.** At R=25, b=15, α=.5, verbal mean 10,326,501 equals 99.1568% of represented population and 99.2013% of OPT 10,409,642 (summary 29,35). Both round to 99.2%. The national claim is unsupported. At R=15 the same method gives 95.6146% of represented people versus 98.4018% of OPT (summary 9). |
| **R3 · P1** Report pp. 4, 6–7 and slide 6, `scripts/build_report_pdf.py:266-302,338-347,369-375` | The default table agrees at displayed precision. At α=0 quantitative alignment is 0.946780 ± 0.008881 versus verbal 0.944313 ± 0.013192 (sample SD, summary 5–6). Both mean OPT ratios exceed 98.4%, but 8/20 individual runs do not. A difference of 0.002467 establishes neither statistical superiority nor equivalence. At five iterations the code schedules 5 vs 10 logical calls before retries. This does not establish half the bill. The reported 57–114 s range describes configuration means. Individual observations span 5.468–492.417 s (raw 24,96). No account quota evidence is stored. |
| **R4 · P1** Report pp. 5–7, slide 7 notes and slide 8, `scripts/build_report_pdf.py:312-327,342-347` | At b=15, α=.5 and .75 protect 8 and 12 steps, leaving 7 and 3 unrestricted-by-threshold slots, not 4–8. Protection is not necessarily preselection. Alignment peaks at .955791 with SD .007424 and Gini .046535 at .75. The proposed causal explanation remains a hypothesis. At b=10 the alignment reversal .892442 vs .848602 is real. Even A3, A5–A8 and A10 require at least 14 stations together (North 3, South 3, Tel Aviv 1, Haifa 2, Jerusalem 2, Center 2, Judea & Samaria 1). This proves a tension, not the effect of lowering α at b=10, which was not swept. |
| **R5 · P1** Spatial example, `src/experiments.py:273-278,295-299`, `scripts/build_presentation_he.py:696-707` | The two verbal map snapshots use the first label 100. Raw lines 5 and 45 have exactly the same ordered sites. Against Greedy (line 3), district coverage improves in Jerusalem from 99.17% to 99.96% and Judea & Samaria from 65.52% to 65.83%, stays 92.45% in North and drops from 92.45% to 88.27% in South. A general expansion into all listed regions is unsupported. Plot these as one example, with group statistics separately. |

## D · Distribution, classroom evidence and attribution

**D1 · P1 · Installation and packaging.** `README.md:56-69` claims Python 3.10+. Comparing the 54 installed distributions' `Requires-Python` with 3.10, 3.11 and 3.12 found 15, 3 and 0 exclusions respectively. In particular `requirements.txt:8,27,44` (contourpy, NumPy, SciPy) require at least 3.12. UTF-16LE worked with the tested pip. Generic UTF-8 readers may fail. The README is PowerShell-only and does not cover POSIX use, generating slides or building the ZIP. The saved five-iteration feedback export is 0–5, while line 107 says 0–10.

The example archive contains both processed inputs. `scripts/build_submission_zip.py:14-36,41-66` omits `data/raw/`, skips missing files silently and sweeps all results. Thus the ZIP supports the small example's inputs, but its optional offline data rebuild (README 76–82) can attempt network access when caches are missing (`scripts/download_israel_data.py:64-75,113-125`). No fresh Windows run, network availability, or end-to-end Linux artifact regeneration was certified.

**D2 · P1/P2 · Presentation.** The actual ten-slide Hebrew deck includes notes and the five embedded PNGs match disk. No off-slide shape bounds were found. Text rendering and timing require rehearsal. Notes allocate about 4 min 45 s to Leon and 3 min 45 s to Adham before a shared 45 s close. Keep each within 3–5 min. `docs/presentation_outline.md:3-9,32-49,61-66` instead proposes nine slides, references a third speaker, claims verbal superiority and smooth improvement, and overstates validation. Figure 3 panel C charts radius versus coverage alone (`src/visualization.py:245-269`). Its R=25 alignment comparison is in the CSV, not that panel. The map loads external scripts and tiles (`results/israel_allocation_map.html:6-14,287`). Keep the embedded static chart available offline.

**D3 · P0 · Owner confirmation required.** Report p. 7 and slide 10 assign specific work to Leon and Adham and claim joint verification (`scripts/build_report_pdf.py:378-395`, `scripts/build_presentation_he.py:742-749`). `git log --all` shows a single initial commit. That history neither proves nor disproves any individual assignment, contribution or review. Both owners must verify their own work and the shared claims. No replacement history is inferred. The report names Antigravity and Gemini and describes checks. Confirm tools and uses, distinguish model execution from assistance, and disclose this Codex verification and audit where used. Correct the unsupported Table 1 check. References (`scripts/build_report_pdf.py:398-405`) cover the paper, algorithms, CKAN IDs, GeoNames and two libraries. Confirm advice authorship, whether any real experts reviewed it, any external code, optional coordinate sources and source dates. Role names in JSON alone do not establish expert participation.
