"""Classic submodular Greedy (Nemhauser et al., 1978) and GuidedGreedy (Algorithm 2)."""

from __future__ import annotations

import math
import time
from fractions import Fraction
from numbers import Integral

import numpy as np

from src.evaluator import (
    compute_advice_alignment,
    compute_coverage,
    compute_district_allocation,
    compute_equity_gini,
    validate_balance,
)
from src.models import AllocationResult, ProblemInstance
from src.validator import validate_allocation


def nonnegative_count(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return int(value)


def protected_steps(alpha: float, budget: int) -> int:
    """Interpret the shortest decimal spelling exactly, e.g. ceil(.14 * 100) = 14."""
    validate_balance(alpha, 1)
    return math.ceil(Fraction(str(alpha)) * nonnegative_count(budget, "budget"))


def _selection_size(instance: ProblemInstance, budget: int, prefix: list[int] | None) -> int:
    if instance.existing_facilities or (prefix is not None and len(prefix)):
        raise ValueError("Single-round greenfield selection requires an empty start")
    n = instance.num_localities
    weights = instance.weights
    if (weights.shape != (n,) or not np.isfinite(weights).all() or np.any(weights < 0)
            or not np.isfinite(weights.sum(dtype=float))):
        raise ValueError("Expected one finite nonnegative weight per locality and a finite total")
    if any(not math.isfinite(loc.population) or loc.population < 0 for loc in instance.localities):
        raise ValueError("Locality populations must be finite and nonnegative")
    return min(nonnegative_count(budget, "budget"), n)


def _get_coverage_matrix(instance: ProblemInstance) -> np.ndarray:
    """Build and cache an (N x N) float64 coverage matrix M[u, v] = 1 iff u covers v."""
    cached = getattr(instance, "_cov_matrix_cache", None)
    if cached is not None:
        return cached
    n = instance.num_localities
    if len(instance.coverage_sets) != n:
        raise ValueError("Each site needs a coverage set")
    mat = np.zeros((n, n), dtype=np.float64)
    for u, cov_set in enumerate(instance.coverage_sets):
        if any(isinstance(i, bool) or not isinstance(i, Integral) or not 0 <= i < n
               for i in cov_set):
            raise ValueError(f"Invalid coverage index at site {u}")
        if cov_set:
            mat[u, list(cov_set)] = 1.0
    setattr(instance, "_cov_matrix_cache", mat)
    return mat


def greedy_select(
    instance: ProblemInstance,
    budget: int,
    initial_selected: list[int] | None = None,
) -> list[int]:
    """Run standard monotone submodular Greedy until |S| == min(budget, available)."""
    target_size = _selection_size(instance, budget, initial_selected)
    selected: list[int] = []
    if not target_size:
        return selected

    cov_mat = _get_coverage_matrix(instance)
    uncovered_weights = instance.weights.astype(np.float64)
    avail_mask = np.ones(instance.num_localities, dtype=bool)

    while len(selected) < target_size:
        if not np.any(avail_mask):
            break
        gains = cov_mat @ uncovered_weights
        gains[~avail_mask] = -1.0
        best_idx = int(np.argmax(gains))
        if gains[best_idx] < 0.0:
            break
        selected.append(best_idx)
        avail_mask[best_idx] = False
        cov_indices = list(instance.coverage_sets[best_idx])
        if cov_indices:
            uncovered_weights[cov_indices] = 0.0

    return selected


def run_greedy(
    instance: ProblemInstance,
    budget: int,
    opt_coverage: AllocationResult | float | None = None,
) -> AllocationResult:
    """Solve Maximum Coverage using standard Greedy and return a validated result."""
    t0 = time.perf_counter()
    selected = greedy_select(instance, budget)
    runtime = time.perf_counter() - t0

    cov = compute_coverage(instance, selected)
    cov_pct = (100.0 * cov / instance.total_population) if instance.total_population > 0 else 0.0
    align, breakdown = compute_advice_alignment(instance, selected, len(selected))
    h = compute_district_allocation(instance, selected)
    gini = compute_equity_gini(instance, selected)

    result = AllocationResult(
        method="Greedy",
        selected_indices=selected,
        district_allocation=h,
        coverage=cov,
        coverage_pct=cov_pct,
        advice_alignment=align,
        advice_breakdown=breakdown,
        equity_gini=gini,
        runtime_sec=runtime,
        params={"budget": budget, "effective_budget": len(selected), "alpha": 1.0, "beta": 1.0},
    )
    validate_allocation(
        instance, result, budget, opt_coverage=opt_coverage, alpha=1.0, beta=1.0
    )
    return result


def guided_greedy_select(
    instance: ProblemInstance,
    alpha: float,
    beta: float,
    budget: int,
    district_budget: dict[str, int],
    initial_selected: list[int] | None = None,
    *,
    trace: list[dict] | None = None,
) -> list[int]:
    """Algorithm 2, empty start, soft quotas and a cardinality constraint only.

    Protect the first ceil(alpha * effective_budget) picks. Theorem 4.1 concerns
    nonnegative weighted coverage relative to the same unconstrained site set.
    See docs/quality-audit/S2_ALGORITHMS.md for the printed cutoff discrepancy.
    """
    validate_balance(alpha, beta)
    target_size = _selection_size(instance, budget, initial_selected)
    if not isinstance(district_budget, dict) or district_budget.keys() - set(instance.districts):
        raise ValueError("Expected guidance keyed by known districts")
    remaining_d = {d: nonnegative_count(district_budget.get(d, 0), f"quota for {d}")
                   for d in instance.districts}
    selected: list[int] = []
    if not target_size:
        return selected

    n = instance.num_localities
    cov_mat = _get_coverage_matrix(instance)
    uncovered_weights = instance.weights.astype(np.float64)
    avail_mask = np.ones(n, dtype=bool)
    guaranteed_steps = protected_steps(alpha, target_size)
    threshold = Fraction(str(beta))

    while len(selected) < target_size:
        if not np.any(avail_mask):
            break

        # Compute all marginal gains in a single vectorized BLAS matrix-vector product
        gains = cov_mat @ uncovered_weights

        # Line 5: unrestricted best candidate c
        unrestricted_gains = np.where(avail_mask, gains, -1.0)
        c_idx = int(np.argmax(unrestricted_gains))
        gain_c = float(unrestricted_gains[c_idx])

        # Line 6: best candidate c_d within districts that still have d_j > 0
        district_mask = np.zeros(n, dtype=bool)
        for d, rem in remaining_d.items():
            if rem > 0:
                idxs = instance.district_to_indices.get(d, [])
                if idxs:
                    district_mask[idxs] = True
        district_mask &= avail_mask

        if np.any(district_mask):
            dist_gains = np.where(district_mask, gains, -1.0)
            cd_idx = int(np.argmax(dist_gains))
            gain_cd = float(dist_gains[cd_idx])
        else:
            cd_idx, gain_cd = None, -1.0

        # At equality the guided maximizer wins. Avoid additive slack and
        # binary multiplication artifacts on exact integer population gains.
        protected = len(selected) < guaranteed_steps
        use_llm_choice = cd_idx is not None and (
            not protected or Fraction(str(gain_cd)) >= threshold * Fraction(str(gain_c))
        )
        chosen = cd_idx if use_llm_choice else c_idx
        if trace is not None:
            trace.append({
                "quota_before": remaining_d.copy(), "protected": protected,
                "best_gain": gain_c, "guided_gain": gain_cd if cd_idx is not None else None,
                "chosen_gain": float(gains[chosen]), "guided": use_llm_choice,
            })
        if use_llm_choice:
            d_chosen = instance.localities[chosen].district
            remaining_d[d_chosen] -= 1

        selected.append(chosen)
        avail_mask[chosen] = False
        cov_indices = list(instance.coverage_sets[chosen])
        if cov_indices:
            uncovered_weights[cov_indices] = 0.0

    return selected
