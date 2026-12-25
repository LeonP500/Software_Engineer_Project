"""HiGHS coverage models with explicit termination evidence for the static benchmark."""
from __future__ import annotations

import math
import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from src.evaluator import (
    compute_advice_alignment, compute_coverage, compute_district_allocation, compute_equity_gini,
)
from src.models import AllocationResult, ProblemInstance, SolverEvidence
from src.solvers.greedy import nonnegative_count
from src.validator import problem_id, validate_allocation

TOL = 1e-6  # Absolute feasibility tolerance in solver units, never relative to population.


def equity_weights(instance: ProblemInstance, periphery_boost=2.0, elderly_boost=3.0) -> np.ndarray:
    """Each elderly resident already contributes one unit to P."""
    if any(isinstance(x, bool) or not math.isfinite(x) or x < 0
           for x in (periphery_boost, elderly_boost)):
        raise ValueError("Expected finite nonnegative policy weights")
    if any(not 0 <= loc.elderly_65plus <= loc.population for loc in instance.localities):
        raise ValueError("Invalid age count")
    return np.array([
        (loc.population + (elderly_boost - 1) * loc.elderly_65plus)
        * (periphery_boost if loc.district in ("North", "South") else 1)
        for loc in instance.localities
    ], dtype=float)


def _finite(value):
    if isinstance(value, (float, int, np.number)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    return None


def _build_and_solve_milp(instance, budget, weights, method, params, limit):
    """Maximize covered demand weight. Binary x selects sites, continuous y marks coverage."""
    n = instance.num_localities
    minimum = params.get("min_one_per_district", False)
    identity = problem_id(instance, budget, method, params)
    if minimum and (budget < instance.num_districts or any(
        not instance.district_to_indices[d] for d in instance.districts
    )):
        return [], SolverEvidence("infeasible", None, False, "Mandatory district minimum infeasible",
                                  False, None, None, None, limit, identity)
    if budget == 0:
        return [], SolverEvidence("certified_optimal", None, True, "Empty selection by cardinality",
                                  True, 0., 0., 0., limit, identity)

    # sum(x) = budget, y_i <= sum(x_j for j covering i), optional district lower bounds.
    size = 1 + n + (instance.num_districts if minimum else 0)
    matrix = lil_matrix((size, 2*n), dtype=float)
    lower, upper = np.full(size, -np.inf), np.full(size, np.inf)
    matrix[0, :n] = 1
    lower[0] = upper[0] = budget
    for i in range(n):
        matrix[1+i, n+i] = 1
        upper[1+i] = 0
    for j, neighbors in enumerate(instance.coverage_sets):
        for i in neighbors:
            matrix[1+i, j] = -1
    if minimum:
        for row, district in enumerate(instance.districts, n+1):
            matrix[row, instance.district_to_indices[district]] = 1
            lower[row] = 1
    matrix = matrix.tocsc()
    try:
        raw = milp(
            c=np.r_[np.zeros(n), -weights], integrality=np.r_[np.ones(n), np.zeros(n)],
            bounds=Bounds(np.zeros(2*n), np.ones(2*n)),
            constraints=LinearConstraint(matrix, lower, upper),
            options={"time_limit": limit, "mip_rel_gap": 0.0},
        )
    except Exception as exc:
        return [], SolverEvidence("failed", None, False, f"HiGHS exception: {type(exc).__name__}",
                                  False, None, None, None, limit, identity)

    status = getattr(raw, "status", None)
    success = getattr(raw, "success", False) is True
    msg = str(getattr(raw, "message", "Missing solver message"))
    # scipy minimizes the negative objective. Negate BOTH reported bounds.
    fun = _finite(getattr(raw, "fun", None))
    dual = _finite(getattr(raw, "mip_dual_bound", None))
    objective = -fun if fun is not None else None
    bound = -dual if dual is not None else None
    gap = _finite(getattr(raw, "mip_gap", None))
    try:
        x = np.asarray(getattr(raw, "x", None))
        if x.dtype.kind not in "fiu":
            x = np.empty(0)
    except (TypeError, ValueError, OverflowError):
        x = np.empty(0)
    feasible = False
    chosen = []
    if x.shape == (2*n,) and np.isfinite(x).all():
        activity = matrix @ x
        feasible = bool(
            (x >= -TOL).all() and (x <= 1 + TOL).all()
            and (np.abs(x[:n] - np.rint(x[:n])) <= TOL).all()
            and (activity >= lower - TOL).all() and (activity <= upper + TOL).all()
        )
        if feasible:
            chosen = np.flatnonzero(x[:n] > .5).tolist()

    covered = set().union(*(instance.coverage_sets[i] for i in chosen))
    achieved = math.fsum(weights[i] for i in covered)
    consistent = (feasible and objective is not None and abs(objective - achieved) <= TOL
                  and abs(objective - float(weights @ x[n:])) <= TOL)
    if type(status) is not int:
        state = "failed"
    elif status == 2 and not feasible:
        state = "infeasible"
    elif status == 1 and "time" in msg.lower():
        state = "timed_out"
    elif status == 0 and success and consistent and bound is not None and gap == 0 and (
        abs(bound - objective) <= TOL
    ):
        state = "certified_optimal"
    elif status in (0, 1) and consistent:
        state = "feasible_uncertified"
    else:
        state = "failed"
    return chosen, SolverEvidence(state, status, success, msg, feasible, objective, bound, gap, limit, identity)


def _run(instance, budget, method, weights, limit, params, reference=None):
    budget = nonnegative_count(budget, "budget")
    if _finite(limit) is None or limit <= 0:
        raise ValueError("Time limit must be positive and finite")
    if instance.existing_facilities:
        raise ValueError("S3 supports only greenfield ILPs")
    if weights.shape != (instance.num_localities,) or not np.isfinite(weights).all() or (weights < 0).any():
        raise ValueError("Invalid ILP weights")
    effective = min(budget, instance.num_localities)
    start = time.perf_counter()
    selected, solver = _build_and_solve_milp(
        instance, effective, weights, method, params, limit
    )
    runtime = time.perf_counter() - start
    cov = compute_coverage(instance, selected)
    alignment, breakdown = compute_advice_alignment(instance, selected, effective)
    result = AllocationResult(
        method=method, selected_indices=selected,
        district_allocation=compute_district_allocation(instance, selected),
        coverage=cov, coverage_pct=100*cov/instance.total_population if instance.total_population else 0.,
        advice_alignment=alignment, advice_breakdown=breakdown,
        equity_gini=compute_equity_gini(instance, selected), runtime_sec=runtime,
        params={**params, "budget": budget, "effective_budget": effective,
                "solver": "HiGHS-MILP", "time_limit_sec": limit},
        solver=solver, notes=solver.message,
    )
    validate_allocation(instance, result, budget, opt_coverage=reference)
    return result


def run_exact_ilp(instance: ProblemInstance, budget: int, time_limit_sec: float = 30.) -> AllocationResult:
    """Only a validated zero-gap certificate exposes result.optimum."""
    return _run(instance, budget, "Exact-ILP", instance.weights, time_limit_sec, {})


def run_equity_weighted_ilp(
    instance: ProblemInstance,
    budget: int,
    periphery_boost: float = 2.,
    elderly_boost: float = 3.,
    enforce_min_one_per_district: bool = False,
    opt_coverage: AllocationResult | float | None = None,
    time_limit_sec: float = 30.,
) -> AllocationResult:
    """Weighted coverage on the primary feasible set, or a distinct minimum-one policy."""
    if type(enforce_min_one_per_district) is not bool:
        raise ValueError("District minimum policy must be Boolean")
    weights = equity_weights(instance, periphery_boost, elderly_boost)
    method = "Equity-ILP-Min1" if enforce_min_one_per_district else "Equity-ILP"
    params = {"periphery_boost": periphery_boost, "elderly_boost": elderly_boost,
              "min_one_per_district": enforce_min_one_per_district}
    return _run(instance, budget, method, weights, time_limit_sec, params, opt_coverage)
