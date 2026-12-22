"""Integer Linear Programming (ILP) baselines using SciPy HiGHS MILP solver.

Implements two baselines:
1. Exact Maximum Coverage ILP (computes true OPT_b for Theorem 4.1 validation).
2. Equity-Weighted Scalarized ILP (classic multi-objective baseline from Section 2.2
   with periphery/elderly weights and hard min-1-per-district constraints).
"""

from __future__ import annotations

import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from src.evaluator import (
    compute_advice_alignment,
    compute_coverage,
    compute_covered_indices,
    compute_district_allocation,
    compute_equity_gini,
)
from src.models import AllocationResult, ProblemInstance
from src.validator import validate_allocation


def _build_and_solve_milp(
    instance: ProblemInstance,
    budget: int,
    node_objective_weights: np.ndarray,
    min_per_district: dict[str, int] | None = None,
    max_per_district: dict[str, int] | None = None,
    time_limit_sec: float = 30.0,
) -> tuple[list[int], bool, str]:
    """Solve Maximum Coverage ILP over variables [x_0..x_{n-1}, y_0..y_{n-1}]."""
    n = instance.num_localities
    available = n - len(instance.existing_facilities)
    eff_budget = min(max(0, budget), available)
    if eff_budget == 0 or n == 0:
        return [], True, "trivial_zero_budget"

    # Build reverse coverage map: for each locality i, which facilities j cover i?
    covered_by: list[list[int]] = [[] for _ in range(n)]
    for j in range(n):
        if j in instance.existing_facilities:
            continue
        for i in instance.coverage_sets[j]:
            covered_by[i].append(j)

    already_covered = compute_covered_indices(instance, [])

    # Decision vector z = [x_0..x_{n-1}, y_0..y_{n-1}] of length 2n
    # Minimize c^T z  <=>  Maximize sum_i node_objective_weights[i] * y_i
    c = np.zeros(2 * n, dtype=float)
    for i in range(n):
        if i not in already_covered:
            c[n + i] = -float(node_objective_weights[i])

    # Variable bounds
    lb = np.zeros(2 * n, dtype=float)
    ub = np.ones(2 * n, dtype=float)
    for j in instance.existing_facilities:
        ub[j] = 0.0

    # Integrality: x_j binary (1), y_i can be continuous in [0, 1] since upper bounded by binary sum & maximized!
    # Keeping y_i continuous makes HiGHS solve 1082-locality instances in milliseconds while remaining 100% exact!
    integrality = np.zeros(2 * n, dtype=int)
    integrality[:n] = 1

    # Constraints:
    # Row 0: sum_j x_j == eff_budget (or <= eff_budget)
    # Rows 1..n: y_i - sum_{j in covered_by[i]} x_j <= 0
    # Optional district min/max rows
    extra_rows = (len(min_per_district) if min_per_district else 0) + (
        len(max_per_district) if max_per_district else 0
    )
    num_rows = 1 + n + extra_rows
    A = lil_matrix((num_rows, 2 * n), dtype=float)
    row_lb = np.full(num_rows, -np.inf, dtype=float)
    row_ub = np.zeros(num_rows, dtype=float)

    # Budget constraint: exact eff_budget
    for j in range(n):
        if j not in instance.existing_facilities:
            A[0, j] = 1.0
    row_lb[0] = float(eff_budget)
    row_ub[0] = float(eff_budget)

    # Coverage constraints: y_i - sum_{j covers i} x_j <= 0
    for i in range(n):
        row = 1 + i
        A[row, n + i] = 1.0
        for j in covered_by[i]:
            A[row, j] = -1.0
        row_ub[row] = 0.0

    # Optional district constraints
    cur_row = 1 + n
    if min_per_district:
        for d, min_cnt in min_per_district.items():
            idxs = [j for j in instance.district_to_indices.get(d, []) if j not in instance.existing_facilities]
            for j in idxs:
                A[cur_row, j] = 1.0
            row_lb[cur_row] = float(min(min_cnt, len(idxs)))
            row_ub[cur_row] = np.inf
            cur_row += 1

    if max_per_district:
        for d, max_cnt in max_per_district.items():
            idxs = [j for j in instance.district_to_indices.get(d, []) if j not in instance.existing_facilities]
            for j in idxs:
                A[cur_row, j] = 1.0
            row_lb[cur_row] = 0.0
            row_ub[cur_row] = float(max_cnt)
            cur_row += 1

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(A.tocsc(), row_lb, row_ub),
        options={"time_limit": time_limit_sec},
    )

    if res.x is None:
        return [], False, f"MILP failed: {res.message}"

    selected = [j for j in range(n) if res.x[j] > 0.5]
    return selected, bool(res.success), str(res.message)


def run_exact_ilp(
    instance: ProblemInstance,
    budget: int,
    time_limit_sec: float = 30.0,
) -> AllocationResult:
    """Exact Maximum Coverage ILP baseline (finds true OPT_b)."""
    t0 = time.perf_counter()
    selected, ok, msg = _build_and_solve_milp(
        instance,
        budget,
        node_objective_weights=instance.weights,
        time_limit_sec=time_limit_sec,
    )
    runtime = time.perf_counter() - t0

    cov = compute_coverage(instance, selected)
    cov_pct = (100.0 * cov / instance.total_population) if instance.total_population > 0 else 0.0
    align, breakdown = compute_advice_alignment(instance, selected, budget)
    h = compute_district_allocation(instance, selected)
    gini = compute_equity_gini(instance, selected)

    result = AllocationResult(
        method="Exact-ILP",
        selected_indices=selected,
        district_allocation=h,
        coverage=cov,
        coverage_pct=cov_pct,
        advice_alignment=align,
        advice_breakdown=breakdown,
        equity_gini=gini,
        runtime_sec=runtime,
        params={"budget": budget, "solver": "HiGHS-MILP", "time_limit_sec": time_limit_sec},
        notes=msg,
    )
    validate_allocation(instance, result, budget)
    if not ok:
        result.validation_passed = False
        result.validation_errors.append(f"ILP solver status: {msg}")
    return result


def run_equity_weighted_ilp(
    instance: ProblemInstance,
    budget: int,
    periphery_boost: float = 2.0,
    elderly_boost: float = 3.0,
    enforce_min_one_per_district: bool = True,
    opt_coverage: float | None = None,
    time_limit_sec: float = 30.0,
) -> AllocationResult:
    """Classical Multi-Objective Scalarized ILP baseline (Remark 1 in paper).

    Demonstrates the classical weighted-scalarization alternative: boosts weights
    for periphery districts (North, South) and elderly residents (65+), and optionally
    enforces >= 1 facility per district (when budget >= num_districts).
    """
    t0 = time.perf_counter()
    weighted = np.array(
        [
            (
                loc.population
                + elderly_boost * loc.elderly_65plus
            )
            * (periphery_boost if loc.district in ("North", "South") else 1.0)
            for loc in instance.localities
        ],
        dtype=float,
    )

    min_per_d: dict[str, int] | None = None
    if enforce_min_one_per_district and budget >= instance.num_districts:
        min_per_d = {d: 1 for d in instance.districts if len(instance.district_to_indices[d]) > 0}

    selected, ok, msg = _build_and_solve_milp(
        instance,
        budget,
        node_objective_weights=weighted,
        min_per_district=min_per_d,
        time_limit_sec=time_limit_sec,
    )
    runtime = time.perf_counter() - t0

    cov = compute_coverage(instance, selected)
    cov_pct = (100.0 * cov / instance.total_population) if instance.total_population > 0 else 0.0
    align, breakdown = compute_advice_alignment(instance, selected, budget)
    h = compute_district_allocation(instance, selected)
    gini = compute_equity_gini(instance, selected)

    result = AllocationResult(
        method="Equity-ILP",
        selected_indices=selected,
        district_allocation=h,
        coverage=cov,
        coverage_pct=cov_pct,
        advice_alignment=align,
        advice_breakdown=breakdown,
        equity_gini=gini,
        runtime_sec=runtime,
        params={
            "budget": budget,
            "periphery_boost": periphery_boost,
            "elderly_boost": elderly_boost,
            "min_one_per_district": enforce_min_one_per_district,
        },
        notes=msg,
    )
    validate_allocation(instance, result, budget, opt_coverage=opt_coverage)
    if not ok:
        result.validation_passed = False
        result.validation_errors.append(f"Equity-ILP solver status: {msg}")
    return result
