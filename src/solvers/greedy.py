"""Classic submodular Greedy (Nemhauser et al., 1978) and GuidedGreedy (Algorithm 2)."""

from __future__ import annotations

import math
import time

import numpy as np

from src.evaluator import (
    compute_advice_alignment,
    compute_coverage,
    compute_covered_indices,
    compute_district_allocation,
    compute_equity_gini,
)
from src.models import AllocationResult, ProblemInstance
from src.validator import validate_allocation


def _get_coverage_matrix(instance: ProblemInstance) -> np.ndarray:
    """Build and cache an (N x N) float64 coverage matrix M[u, v] = 1 iff u covers v."""
    cached = getattr(instance, "_cov_matrix_cache", None)
    if cached is not None:
        return cached
    n = instance.num_localities
    mat = np.zeros((n, n), dtype=np.float64)
    for u, cov_set in enumerate(instance.coverage_sets):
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
    selected = list(initial_selected) if initial_selected else []
    selected_set = set(selected) | set(instance.existing_facilities)

    n = instance.num_localities
    target_size = min(max(0, budget), n - len(instance.existing_facilities))
    if target_size <= len(selected) or n == 0:
        return selected

    cov_mat = _get_coverage_matrix(instance)
    uncovered_weights = instance.weights.astype(np.float64).copy()
    for idx in compute_covered_indices(instance, selected):
        uncovered_weights[idx] = 0.0

    avail_mask = np.ones(n, dtype=bool)
    for idx in selected_set:
        avail_mask[idx] = False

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
    opt_coverage: float | None = None,
) -> AllocationResult:
    """Solve Maximum Coverage using standard Greedy and return a validated result."""
    t0 = time.perf_counter()
    selected = greedy_select(instance, budget)
    runtime = time.perf_counter() - t0

    cov = compute_coverage(instance, selected)
    cov_pct = (100.0 * cov / instance.total_population) if instance.total_population > 0 else 0.0
    align, breakdown = compute_advice_alignment(instance, selected, budget)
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
        params={"budget": budget, "alpha": 1.0, "beta": 1.0},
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
) -> list[int]:
    """Algorithm 2: GuidedGreedy(alpha, beta, b, V, S, d) from Trabelsi et al. (2026).

    Ensures at least ceil(alpha * b) selections achieve a marginal gain >= beta times
    the unrestricted greedy marginal gain, guaranteeing:
        f(S_hat) >= (1 - exp(-alpha * beta)) * f(OPT_b)  (Theorem 4.1).
    """
    if not (0.0 <= alpha <= 1.0 and 0.0 <= beta <= 1.0):
        raise ValueError(f"alpha and beta must be in [0, 1], got ({alpha}, {beta})")

    selected = list(initial_selected) if initial_selected else []
    selected_set = set(selected) | set(instance.existing_facilities)
    remaining_d = {d: max(0, int(district_budget.get(d, 0))) for d in instance.districts}

    n = instance.num_localities
    target_size = min(max(0, budget), n - len(instance.existing_facilities))
    if target_size <= len(selected) or n == 0:
        return selected

    cov_mat = _get_coverage_matrix(instance)
    uncovered_weights = instance.weights.astype(np.float64).copy()
    for idx in compute_covered_indices(instance, selected):
        uncovered_weights[idx] = 0.0

    avail_mask = np.ones(n, dtype=bool)
    for idx in selected_set:
        avail_mask[idx] = False

    guaranteed_steps = math.ceil(alpha * target_size)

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

        # Line 8: pick c_d if we already satisfied ceil(alpha * b) steps OR c_d meets beta threshold
        use_llm_choice = (
            cd_idx is not None
            and (
                len(selected) >= guaranteed_steps
                or gain_cd + 1e-9 >= beta * gain_c
            )
        )

        if use_llm_choice:
            chosen = cd_idx
            d_chosen = instance.localities[chosen].district
            remaining_d[d_chosen] = max(0, remaining_d[d_chosen] - 1)
        else:
            chosen = c_idx

        selected.append(chosen)
        avail_mask[chosen] = False
        cov_indices = list(instance.coverage_sets[chosen])
        if cov_indices:
            uncovered_weights[cov_indices] = 0.0

    return selected
