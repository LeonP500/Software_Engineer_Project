# S3 · Validation, fair comparisons and certified references

**Review gate, 24 December 2026.** Branch `work/adham-quality-audit`, base `7f2b80c`. S3 covers V1–V3 and failure accounting in the [plan](CORRECTION_PLAN.md). The [baseline](BASELINE_AUDIT.md) and [matrix](REQUIREMENTS_MATRIX.md) describe the earlier state. The controlling lecturer PDF, page 2, and compatible DOCX sections on correctness and fair comparisons motivate the tests below. The project retains three variables at three or more levels, ten or more repetitions per stochastic configuration and one observation per deterministic method.

The owner reports independent acceptance of [S2](S2_ALGORITHMS.md) with **80/80 direct cases and 5,490/5,490 additional brute-force checks**. The latter count comes from independent review. This run repeated the repository suite only. The accepted S1 files, Greedy and GuidedGreedy selection rules, Table 1 construction, advice formulas and LEG feedback loop remain unchanged. The previous real-data test expected a mandatory Equity minimum. It now checks the primary arm without that restriction and passes actual Exact evidence into each comparison. The separate minimum policy has its own tests. No S2 coverage, alignment or threshold expectation changed.

## Validation contract

[Paper](../../AIFQ1928.pdf) §§3.1–3.2, Algorithm 1, Algorithm 2 and Theorem 4.1 apply to the static, single-round, greenfield model. The trusted problem input is the ordered site list, demand weights, district partition, coverage graph and advice. The checker verifies results against these inputs. S1 separately verifies geographical correctness.

- **M08, M09 and V1.** `src/validator.py` rebuilds coverage by set union and counts facilities by looking up each selected locality's district. The requested budget must be a nonnegative integer. The S2 effective size is $b=\min(b_{requested},|V|)$. Require exactly $b$ distinct integer indices in range, no existing facilities and exactly the district keys with integer counts $h_j=|S\cap T_j|$. This implies the capacities and total. Booleans fail integer checks. Runtime must be numeric, finite and nonnegative. That check cannot reconstruct wall time.
- For $U=\bigcup_{v\in S} C_v$, $f(S)=\sum_{i\in U}w_i$. Percentage is $100f/\sum_i w_i$, or zero for zero total. Registry weights are integers exactly representable here. Coverage and component scores require exact equality. Derived percentages, mean alignment and Gini use absolute tolerance $10^{-9}$ and bounded finite values. A relative tolerance could hide a one-resident error.
- The checker independently implements all eight advice rules in S2. The breakdown must match the entire advice ID set. Use the mean of scores rounded individually to six decimals, the project's normalized Eq. 2. No advice gives one. With no facilities each present rule scores zero. District rates $r_j$ count covered residents of district $j$, including service across boundaries, with zero for empty districts. Compute $G=\sum_{i<j}|r_i-r_j|/(m\sum_j r_j)$ for $m$ districts, or zero when the denominator vanishes. This pairwise formula independently checks the evaluator's sorted calculation.
- Prior errors and failed flags survive revalidation. OPT, theorem status and bound are derived anew. Solver and worker failures stay visible. Checkpoint flags alone cannot turn a failed observation into a success.

### Proposals and histories

Section 4.1 Step 2 concerns the proposal relative to the **previous realized** allocation. `src/solvers/llm_client.py` rejects ambiguous JSON, missing or extra districts and noninteger counts. It does not coerce strings or replace a malformed proposal with the previous allocation. For integer proposals, clip to capacities and restore the sum by adding to the greatest spare capacity or reducing the largest count. Ties follow instance district order. If the feasible target needs more than two transfers, move twice toward it using donors and recipients in that order. A malformed previous allocation, insufficient capacity or unsupported move limit fails explicitly.

For each transition the existing LEG fields have distinct meanings.

| History field | Meaning and check |
|---|---|
| `proposed_allocation` | Parsed, unmodified district vector before numerical repair |
| `desired_allocation`, `repair_notes` | Repaired guidance $d_t$ and recorded changes. Replay the repair and independently require full integer keys, sum $b$, capacities and $\frac12\sum_j \lvert d_{t,j}-h_{t-1,j}\rvert\le2$ |
| `district_allocation` | Realized $h_t$ derived from the selected sites. Soft quotas need not be realized |
| `delta_h`, `delta_f` | Differences between consecutive recomputed realizations and coverage values |

The validator checks initialization, consecutive iteration numbers, complete history length, per-step metrics, decisions and final ordered selection. Empty allocations have only initialization. It reconstructs marginal gains from uncovered sets, checks unrestricted and guided maximizers with first-index ties, applies the exact decimal threshold during the first $k=\lceil\alpha b\rceil$ picks, and debits quota only on guided picks. It checks the initial Greedy order separately. This validates the numerical trajectory. It does not authenticate the source of feedback text.

## Comparability and OPT

**M02, M06, X03 and V2.** All primary methods may select any $b$ distinct candidate sites. District minima are soft advice. Exact-ILP maximizes $f$. Equity-ILP maximizes weighted covered demand with $q_i=c_i[(P_i-E_i)+3E_i]=c_i(P_i+2E_i)$, where $c_i=2$ in North and South and one elsewhere. The multiplier applies to residents at the demand point. $P=100,E=20$ yields 140 or 280. Primary comparisons still report common unweighted population coverage, advice and Gini. The asymmetric weights are the approved project preference, with no empirical claim of clinical benefit.

The MILP uses binary site decisions $x$, $\sum x=b$, and $0\le y_i\le1$ with $y_i\le\sum_{j:i\in C_j}x_j$. Nonnegative weights make these continuous coverage variables sufficient. Only an explicit `enforce_min_one_per_district=True` selects **Equity-ILP-Min1**, adding $\sum_{j\in T_d}x_j\ge1$ in every district. Insufficient budget or an empty required district is infeasible. No relaxation, primary ratio or theorem claim is applied to that policy.

**V3.** `src/solvers/ilp.py` and `src/models.py` retain solver status, success, message, feasible incumbent flag, objective, dual bound, relative gap, time limit and problem digest, with elapsed seconds on the result. SciPy minimizes a negative objective, so both objective and dual bound are negated into maximization units. The problem digest binds the method, policy parameters, effective budget, ordered IDs, district and demographic values, weights and neighborhoods. This guards against accidental reference substitution. It is not proof of origin.

| State | Interpretation |
|---|---|
| `failed` | Solver error, invalid primal or inconsistent evidence without a usable termination |
| `infeasible` | Proven impossible policy or solver infeasibility |
| `timed_out` | Limit status with time-limit message. Incumbent availability reported separately |
| `feasible_uncertified` | Consistent feasible incumbent without all required optimality evidence, including an open gap |
| `certified_optimal` | For positive size, successful status 0, feasible primal, matching objective and dual bound, zero reported gap and independent objective check. Size zero is analytically optimal with null solver status and an explicit message |

The solver requests relative gap zero. Primal bounds, integrality, linear constraints, solver objective and bounds use absolute tolerance $10^{-6}$ in their own units. The raw gap must be zero. Certification relies on HiGHS termination evidence under these numerical checks. A feasible incumbent alone cannot establish optimality. Only a validated Exact result on the same problem supplies OPT. Passing a legacy numeric value keeps the solve usable but leaves the reference unavailable.

For positive certified $F^*$ and $b$, the validator checks $f\le F^*$ and, for Greedy or LEG, both $f\ge[1-(1-\beta/b)^k]F^*$ and $f\ge[1-\exp(-\alpha\beta)]F^*$. The finite check uses rational arithmetic on decimal representations. Greedy uses $\alpha=\beta=1$. The assumptions are normalized monotone submodular coverage with finite nonnegative weights, an empty start, a fixed graph, cardinality alone and the S2 protected picks. There is no theorem for alignment, Gini, additional hard quotas or a fixed population percentage. The status is `passed`, `unavailable`, `zero_optimum` or `not_applicable`. True zero OPT leaves the ratio undefined. The two ILPs have no Greedy bound.

## Attempts and publication gate

`src/experiments.py` validates each solver output and rechecks full LEG records on reuse. It records failures without a substitute draw. A malformed proposal has a local rejection reason. Other worker exceptions record their type without copying potentially sensitive provider text. A failed solver's diagnostics survive even when its performance fields are blank. Current LEG records include all iterations. A legacy compact row cannot establish a valid trajectory.

A group is identified by experiment, method, radius, budget, α and β. The summary reports expected, attempted, successful, failed and missing counts plus reasons. Only unique scheduled successes contribute to means and sample standard deviations. Duplicate identities are ambiguous and both observations are excluded. A missing seed is separate from an attempted failure. A singleton has undefined sample dispersion. Without certified OPT a valid allocation can still contribute absolute metrics, while ratios stay unavailable and the comparison is incomplete. The existing α = 1 Greedy endpoint counts once under its own method. Shared configurations across figures are not independent new repetitions.

Any invalid, missing, duplicate or unexpected observation, insufficient stochastic replication, or unavailable required reference blocks publication. `scripts/run_experiments.py` exits unsuccessfully before plots. The flag covers S3 numerical and completeness checks only. It cannot establish independence or live execution.

## Offline evidence

Python 3.12.3, SciPy 1.18.1. Tests were added before the corresponding changes. Early failures reproduced same-total district substitution, Boolean site acceptance, malformed repair, publication after failure, duplicate JSON keys, relabeled certificates, malformed solver vectors and stale status acceptance.

| Check | Result and evidence |
|---|---|
| Independent validation and transfer rule | **PASS** · `tests/test_validation.py` covers the three named S3 regressions, including [3,1] requiring Center 1 and North 1, transfer sizes 0–3, capacity exhaustion and altered history. A two-site Greedy check on the frozen S1 file rejects a one-resident error |
| Feasible sets and weights | **PASS** · `tests/test_certification.py` enumerates all six two-site pairs and the four policy-feasible pairs. Both primary optima may leave Center empty. Asymmetric overlapping coverage is enumerated for both objectives at budgets 1–4 |
| Certification | **PASS** · Eleven injected termination cases plus actual small solves, zero optimum, changed model, malformed primal, solver exception and altered evidence. Forced timeouts include both incumbent states |
| Failure accounting | **PASS** · `tests/test_aggregation.py` injects failures among ten scheduled observations, tests missing and duplicate seeds, absent groups, no valid observations, persistent proposal rejection and a stubbed CLI publication block |
| Archived final metrics | **PASS** · `tests/test_historical_metrics.py` independently recomputes 142/142 final rows using only `data/israel_localities.csv`, SHA-256 `39e1fcefb73682f4765adab1e2df23bab909246ccc08f384405e08f298e12706`. Compare coverage, percentage, alignment and Gini rounded to 2, 4, 6 and 6 places respectively, with exact counts and valid sites. Historical solver certificates and complete trajectories remain **UNVERIFIED** |
| Regression suite | **PASS** · `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider` with temporary Matplotlib configuration, 107 passed including 27 new cases. The optimized offline toy script retained gains 10, 4, 3, total 17 and four-cell Exact coverage 170. `git diff --check` passed |

The pre-S3 SHA-256 inventory covered 80 files. Eleven existing implementation, script and test files changed. The other 69 matched byte for byte, including all inventoried data, results and checkpoints. The frozen `data/frozen/s1-2024-v1/localities.csv` digest remains `50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85`.

## S4 handoff and limits

- **UNVERIFIED** · No full benchmark, live service, end-to-end resume rehearsal or independent provider repetitions were run. No publication or grade inference follows from the offline checks.
- The active loader and output defaults still point at historical locations. Before any benchmark, isolate output directories and bind the frozen S1 input explicitly. The S3 solver digest omits prompts, advice, implementation version and provider identity. S4 must handle complete run identity, corruption, separation of replay, simulation and live modes, and shared execution IDs.
- Runtime scopes still differ. Greedy times selection, ILP times model construction and solve, and LEG includes feedback and iterative evaluation. Independent post-validation is outside those timers. Establish a common timing protocol before comparative claims.
- Historical Equity uses a different feasible set and weights. Old rows cannot support new Equity comparisons or certify historical OPT. Future authorized runs must use the frozen input, corrected objectives and validated references. No historical files, final report or slides were updated.

**Gate.** Ready for independent S3 review. S4 remains pending.
