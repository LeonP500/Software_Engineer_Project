# S2 · Algorithms and mathematical verification

**Scope.** Static, single-round, greenfield placement. Reference is [Trabelsi et al., AAMAS 2026](https://doi.org/10.65109/AIFQ1928), PDF pages 3–8, §§3.1–4.2, Fig. 4 and §§5.1–5.4. The [S1 release](S1_FROZEN.md) defines the eligible Israeli locality set. S2 changes no data, stored results, checkpoints, report or slides. The active loader default still points to the historical CSV.

## Coverage and Algorithm 2

Each locality is a candidate site and a demand point. The districts partition the sites. For a fixed coverage set $C_v$ and nonnegative finite weights $w_u$, Eq. 1 gives

$$
f(S)=\sum_{u\in\bigcup_{v\in S} C_v}w_u,\qquad
h_j(S)=|S\cap T_j|,\qquad
\Delta(v\mid S)=f(S\cup\{v\})-f(S).
$$

The covered union counts each demand weight once. The greedy matrix-vector product sums only uncovered weights. Coverage sets and district membership must stay fixed for the lifetime of an instance, including its cached matrix. The project uses spherical radius neighborhoods, replacing the paper's travel-time grid.

[Greedy and GuidedGreedy](../../src/solvers/greedy.py) start with the empty set. Write $b=\min(b_{requested},|V|)$ for the effective budget. A nonempty prefix or existing station set raises an error. Budgets and quota counts must be nonnegative integers, excluding booleans. An oversized request selects all sites. The result records the requested and effective budgets. Zero budget or no sites gives the empty solution without a model call. This is an operational convention outside the positive-budget theorem.

1. For each pick compute the largest marginal gain $M$ among unselected sites and the largest gain $D$ among unselected sites in districts with positive remaining guidance. Each maximization breaks ties by lowest input index. In frozen S1 this is ascending numeric locality ID.
2. Let $k=\lceil\alpha b\rceil$. While $|S|<k$, choose the guided maximizer only when available and $D\ge\beta M$. Equality favors guidance. After those $k$ picks, take the guided candidate whenever available. Otherwise take the unrestricted maximizer.
3. Debit a district quota only when taking the guided branch (Algorithm 2, lines 9–10). Missing districts default to zero in a direct guidance call. Unknown districts and invalid quota values are rejected. Exhausted or unusable guidance falls back to the unrestricted choice. Even zero gains fill the effective budget with distinct sites. Quotas are soft. Algorithm 1 repairs a proposal before invoking this selector.

### The printed cutoff

The adopted release test is $|S|\ge\lceil\alpha b\rceil$ **before** the next selection. Section 4.1 calls for at least that many protected gains. This implementation protects exactly that initial block, and later gains can also satisfy the threshold. Figure 4 allows guidance from the first step at α = 0. At α = 1 every pick is protected. At β = 0 every nonnegative gain qualifies. At β = 1 a guided tie can change the chosen site relative to ordinary Greedy.

Algorithm 2 line 8 prints $|S|>\lceil\alpha b\rceil$. Taken literally, it also tests the next pick if one exists. Table 1 instead compares size with zero when αb = 0.75. At iteration 2 the printed size test fails, **but 4 ≥ 0.5 × 8 holds**, so either interpretation can choose the same site. Table 1 alone cannot settle the discrepancy. Nor is a strict comparison with the floor equivalent to the chosen rule at integral αb.

A discriminating test gives A weights [2, 1], B weights [10, 9], disjoint coverage, d = (2, 0), b = 2, α = 0.5 and β = 1. After picking 10, the adopted rule accepts 2, while the printed rule still tests 2 against 9 and picks 9. Both choices preserve the mathematical lower bound.

### Numerical convention

Parameters must be finite real numbers in [0, 1], excluding booleans. Convert their string representations to exact rational numbers for the ceiling and threshold comparison. Thus 0.14 × 100 gives 14 protected picks, and α values 0, .25, .5, .75 and 1 at b = 15 give 0, 4, 8, 12 and 15. The former additive tolerance of 1e−9 could accept a strictly insufficient gain. With gains 70 and 100, β = .7 passes, but the next representable float above .7 fails. This compares the decimal representations of the computed gains. Integer registry sums in the supported range are exact in binary64. Arbitrary noninteger weights can still incur summation error before comparison.

### Table 1 · constructed reference

[The example command](../../scripts/run_toy_example.py) uses singleton coverage for T1 weights **[4, 3, 3]** and T2 weights **[10, 8]** in that order. This is one construction consistent with the reported gains. The table does not determine a unique underlying graph. Inputs are b = 3, α = .25, β = .5 and d = (3, 0).

| Pick | Quotas before | Best | Guided | Protected | Index and district | Gain | Coverage |
|---:|---|---:|---:|---|---|---:|---:|
| 1 | (3, 0) | 10 | 4 | Yes | 3 in T2 | 10 | 10 |
| 2 | (3, 0) | 8 | 4 | No | 0 in T1 | 4 | 14 |
| 3 | (2, 0) | 8 | 3 | No | 1 in T1 | 3 | **17** |

The realized vector is (2, 1). This construction has optimum 22 from 10 + 8 + 4. The exponential coverage floor is approximately 2.585. The previous [4, 4, 3, 10, 8] example yielded 18 because its third pick gained 4. Changing the construction has no effect on real input data or solver policy.

## Theorem 4.1

Assume a fixed finite ground set, normalized monotone submodular coverage, a positive feasible effective budget, an empty start and distinct picks subject only to cardinality. In this project nonnegative weighted union satisfies the assumptions because each marginal is the sum over a shrinking set of uncovered points. Let $F^*=f(OPT_b)$ be the **true maximum coverage on the same sites, weights, neighborhoods and budget**. The unrestricted maximum must be available on every protected step, independently of the proposed district counts.

For a prefix $S$ of size below $b$, monotonicity and diminishing returns give

$$
F^*-f(S)\le f(S\cup OPT_b)-f(S)
\le\sum_{v\in OPT_b\setminus S}\Delta(v\mid S)\le b M.
$$

Each protected pick gains at least $\beta M$, so it multiplies the residual gap by at most $1-\beta/b$. Starting from zero and using monotonicity after step $k$ gives

$$
f(S_{limit})\ge [1-(1-\beta/b)^k]F^*
\ge [1-(1-\beta/b)^{\alpha b}]F^*
\ge [1-e^{-\alpha\beta}]F^*.
$$

The second inequality uses $k\ge\alpha b$ and the third uses $1-x\le e^{-x}$. For zero protected steps the bound is zero, including the zero-exponent corner b = β = 1, α = 0. For zero OPT use absolute inequalities without dividing. The proof applies afresh to the last guided solve regardless of the feedback trajectory. With limit zero the returned initial Greedy solution meets the stronger ordinary greedy condition.

The runtime helper evaluates the exponential factor with `-expm1(-αβ)`. The validator checks that weaker bound only when given a positive reference. Passing this check cannot certify a supplied optimum. The independent tests also check both stronger bounds. An arbitrary prefix can invalidate the argument. For example with b = α = β = 1, forcing the 40-weight site when 100 is possible violates the 63.21 floor. There is no S2 guarantee for extra hard quotas, occupied sites, arbitrary prefixes, changing objectives, the online extension, alignment, fairness, a fixed coverage percentage or actual emergency response.

## Algorithm 1 · single planning round

[LEG](../../src/solvers/leg.py) keeps the original district-level client, repair function and feedback modes. Iterations are refinements of one allocation for the same budget. They never accumulate new sites across planning periods.

| Paper step | Implementation and interpretation |
|---|---|
| Lines 3–4 | Compute ordinary Greedy $S_0$, its coverage and counts. Store selected indices in the history. The fixed prompt uses counts, district populations, elderly totals, capacities, advice and parameters. Initial coverage enters the editable prompt. Although line 4 mentions $S_0$, §4.1 Step 1 describes district counts without exact cells. The project sends that summary to keep the model at the district level. |
| Line 6 | The client returns a proposed vector. The existing repair clamps counts, adjusts the sum to the effective budget and limits proposed transfers from the previous realized vector to two. For equal totals, the move count is the sum of positive count changes. This rule governs the repaired proposal. The subsequent low-level solution can deviate from it. |
| Line 7 | Run GuidedGreedy from empty with the repaired desired vector. Store client proposal, repaired target, repair notes, selected indices and realized counts separately. The optional Remark 2 heuristic is disabled. The previous variant fixed a prefix without telling the model its minimum and still ran a guided solve. S2 uses the standard Algorithm 1 path even for β = 1. |
| Lines 8–9 and Eq. 5 | Compute $\Delta f$ and $\Delta h$ as current minus previous **realized** values. Verbal reflection uses both allocations, coverages, changes, advice and $f(S_i\cap T_j)$ for each district. These contributions can overlap across districts. The quantitative branch skips the reflection query and supplies numeric coverage, normalized alignment and changes. Both proposal prompts contain the advice. Numeric score access differs, so these are two protocols with different information. |
| Line 10 and Eqs. 6–7 | Keep the fixed template and replace the editable text with the latest transition and feedback. This truncates the cumulative reading of Eq. 7 to the one-step history adopted in §5.4. Reflection at iteration i can first affect proposal i+1. The final reflection is still generated per the loop and cannot change the returned allocation. |
| Line 11 | Return the **last iterate**, even if earlier coverage was higher. Nonnegative integer limit zero returns the initial solution. Invalid limits or parameters fail before any call, including at budget zero. |

The [scripted test](../../tests/test_leg_protocol.py) uses the separate four-cell Fig. 4 analogue with North weights 40, 70 and Center weights 50, 100. At b = 2, α = .5 and β = 1, the following counts use (Center, North) order.

| Iteration | Proposal | Desired after repair | Realized | Coverage | Δf | Δh |
|---:|---|---|---|---:|---:|---|
| 0 | — | — | (1, 1) | 170 | — | — |
| 1 | (0, 2) | (0, 2) | (1, 1) | 170 | 0 | (0, 0) |
| 2 | (2, 0) | (2, 0) | (2, 0) | 150 | −20 | (1, −1) |
| 3 | (1, 0) | (1, 1) | (1, 1) | 170 | +20 | (−1, 1) |
| 4 | (2, 0) | (2, 0) | (2, 0) | **150** | −20 | (1, −1) |

The tests inspect call order, prompt contents, per-district contributions, feedback isolation and the final metrics. A separate quantitative script with α = 0 goes 170 → 110 → 170. The simulator's population proxy now handles all-zero populations. Neither scripted nor simulated responses measure live model behavior. The stored proposal is the dictionary returned by the client, which may already reflect parsing or fallback. Raw provider provenance and independent checks of each repaired transition remain outside S2.

## Advice alignment · Eq. 2

> **Note of 26 December 2026.** This page describes the state of 24 December 2026. The project now uses [expert_advice_v2.json](../../data/advice/expert_advice_v2.json). Only the wording of advice A7 changed there: "more than 300 small localities (under 2,000 residents)" instead of "nearly 400 dispersed rural localities". The rules, limits and weights below are the same.

The paper sums per-sentence functions and §5.1 describes a synthesized proxy using 20 sentences. The project uses ten [local rules](../../data/expert_advice.json) across four roles. [Evaluation](../../src/evaluator.py) takes the equal-weight arithmetic mean of component scores rounded individually by Python `round(score, 6)` (nearest, ties to even on the represented value). No further rounding is applied to the in-memory mean. This gives each sentence one vote without claiming expert-specific weights. The normalized unrounded sum preserves rankings for a fixed number of rules. Component rounding may merge or change close comparisons. Scores across different rule subsets need qualification.

Let h be the realized counts, n their sum and b the effective budget. For positive n and b, the functions below are clipped to [0, 1].

| Rule | Score |
|---|---|
| A1 | North plus South share divided by .45 |
| A2 | One through .30 combined Tel Aviv and Center share, then one minus excess share divided by .70 |
| A3 | Mean across all districts of count capped at one, including unrepresented districts |
| A4 | One minus half the L1 distance between allocation shares and district shares of all residents aged 65+ |
| A5, A7, A8, A10 | Haifa / 2, North / 3, Jerusalem / 2, Center / 2 respectively |
| A6 | For x = South count minus Tel Aviv count, one minus max(0, 2 − x) divided by (2 + max(2, b/4)) |
| A9 | For gap = maximum minus minimum count, one minus max(0, gap − 4) divided by max(1, b − 4) |

At zero budget or zero allocations each present rule scores zero. No advice gives the explicit neutral convention 1 and empty breakdown. A4 gives 1 for no elderly weight with a positive allocation. A nonpositive per-district minimum is vacuous. Missing, blank or duplicate IDs and unknown requested IDs are errors. Contradictory rules remain separate.

**Worked example.** In order North, South, Tel Aviv, Center, Haifa, Jerusalem, Judea & Samaria, take [1, 1, 1, 4, 2, 1, 0] with elderly shares [.6, .4, 0, 0, 0, 0, 0]. For example A6 gives $1-2/4.5=5/9$. The ten scores before rounding are [4/9, 5/7, 6/7, 1/5, 1, 5/9, 1/3, 1/2, 1, 1]. [Hand-score tests](../../tests/test_advice_scores.py) check five allocations, all ten components, denominators, contradictions and rule identity.

## Verification and handoff

From the project root with Python 3.12.3 and the existing pinned environment, on 24 December 2026.

~~~sh
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B scripts/run_toy_example.py
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -O scripts/run_toy_example.py
~~~

- **80 passed** across the complete suite. The new checks first exposed the threshold tolerance, invalid-input paths, missing trace evidence, ineffective toy exit checks, duplicate IDs and zero-denominator errors. Both toy command modes passed. Injected failures in Exact-ILP alignment, Greedy coverage and LEG validity prevent success.
- [Algorithm 2 tests](../../tests/test_guidance.py) independently enumerate every size-b subset of five small overlapping instances with unique, tied and zero optima. They compare the exact solver to direct set-union sums, then check **300** parameter and quota combinations, each protected marginal and all three bounds. A further 20 scripted two-iteration LEG cases check the final bound against enumeration. These finite checks complement the proof.
- The S1 test replays protected gains on the frozen 1,219-site graph at 15 km, b = 3, α = .5 and β = .7. It makes no optimum claim. Existing legacy-data tests still exercise the original loader default. No full experiment or live model call was run.
- **S3 remains open.** Independently validate full realized district vectors and metrics, proposal feasibility and transfers, certification of OPT and fair feasible sets for Equity. Current runtime validation alone cannot establish those properties. The experiment serializer still retains a narrower history than the in-memory trace. Future runs need explicit frozen input identity, new checkpoint identity, provenance and preservation of the relevant transitions.
- **Future interpretation.** Distinguish a Greedy reference from a true α = 1 guided run. At β = 1 ties can differ. Threshold, decimal-ceiling and effective-budget changes can affect decisions. Recompute affected comparisons under the approved frozen dataset before updating claims. The historical report and presentation still need their separate Table 1 correction. Do not relabel archived results as S2 runs.
