"""Objective evaluation functions: Coverage f(S), Advice Alignment g_eval(S), Equity."""

from __future__ import annotations

import math
from numbers import Real
from typing import Iterable

import numpy as np

from src.models import AdviceItem, ProblemInstance


def compute_district_allocation(
    instance: ProblemInstance, selected_indices: Iterable[int]
) -> dict[str, int]:
    """Compute h(S): number of selected facilities in each district."""
    counts = {d: 0 for d in instance.districts}
    for idx in selected_indices:
        d = instance.localities[idx].district
        counts[d] = counts.get(d, 0) + 1
    return counts


def compute_covered_indices(
    instance: ProblemInstance, selected_indices: Iterable[int]
) -> set[int]:
    """Return the set of locality indices covered by existing + selected facilities."""
    covered: set[int] = set()
    for idx in instance.existing_facilities:
        covered.update(instance.coverage_sets[idx])
    for idx in selected_indices:
        covered.update(instance.coverage_sets[idx])
    return covered


def compute_coverage(
    instance: ProblemInstance, selected_indices: Iterable[int]
) -> float:
    """Monotone submodular coverage function f(S) = sum_{c in covered(S)} w_c (Eq. 1)."""
    covered = compute_covered_indices(instance, selected_indices)
    if not covered:
        return 0.0
    return float(instance.weights[list(covered)].sum())


def compute_district_coverage_contributions(
    instance: ProblemInstance, selected_indices: Iterable[int]
) -> dict[str, float]:
    """Compute per-district coverage f(S intersect T_j) as in Step 3 of the paper."""
    selected_set = set(selected_indices)
    contributions: dict[str, float] = {}
    for d, idxs in instance.district_to_indices.items():
        d_sel = [i for i in idxs if i in selected_set]
        contributions[d] = compute_coverage(instance, d_sel)
    return contributions


def compute_district_coverage_rates(
    instance: ProblemInstance, selected_indices: Iterable[int]
) -> dict[str, float]:
    """Fraction of each district's population covered by S."""
    covered = compute_covered_indices(instance, selected_indices)
    rates: dict[str, float] = {}
    for d, idxs in instance.district_to_indices.items():
        total_d = sum(instance.localities[i].population for i in idxs)
        if total_d <= 0:
            rates[d] = 0.0
        else:
            cov_d = sum(instance.localities[i].population for i in idxs if i in covered)
            rates[d] = cov_d / total_d
    return rates


def compute_equity_gini(
    instance: ProblemInstance, selected_indices: Iterable[int]
) -> float:
    """Gini coefficient of district coverage rates (0 = perfectly equal, 1 = unequal)."""
    rates = list(compute_district_coverage_rates(instance, selected_indices).values())
    if not rates or all(r == 0 for r in rates):
        return 0.0
    arr = np.sort(np.asarray(rates, dtype=float))
    n = len(arr)
    cum_idx = np.arange(1, n + 1, dtype=float)
    mean_val = float(np.mean(arr))
    if mean_val <= 0:
        return 0.0
    gini = float(np.sum((2.0 * cum_idx - n - 1.0) * arr) / (n * n * mean_val))
    return max(0.0, min(1.0, gini))


def evaluate_single_advice(
    advice: AdviceItem,
    h: dict[str, int],
    budget: int,
    instance: ProblemInstance,
) -> float:
    """Evaluate auxiliary scoring function g_a(h(S)) in [0, 1] for one advice item.

    Supported rule types (bounded scores for partial progress):
    - min_facilities: district must receive >= min_count facilities.
    - max_facilities: district must receive <= max_count facilities.
    - min_group_share: sum of facilities in target_districts >= min_share * budget.
    - max_group_share: sum of facilities in target_districts <= max_share * budget.
    - min_every_district: every district receives at least min_each facilities.
    - compare_districts: district_a receives >= district_b + margin facilities.
    - max_disparity: max(h) - min(h) <= max_gap across active districts.
    - proportional_to_elderly: alignment between district share and elderly pop share.
    """
    rule = advice.rule_type
    p = advice.params
    total_allocated = sum(h.values())

    if budget <= 0 or total_allocated <= 0:
        return 0.0

    if rule == "min_facilities":
        target = p["district"]
        required = float(p["min_count"])
        actual = float(h.get(target, 0))
        if required <= 0:
            return 1.0
        return min(1.0, actual / required)

    if rule == "max_facilities":
        target = p["district"]
        cap = float(p["max_count"])
        actual = float(h.get(target, 0))
        if actual <= cap:
            return 1.0
        excess = actual - cap
        return max(0.0, 1.0 - excess / max(1.0, float(budget) - cap))

    if rule == "min_group_share":
        targets = p["districts"]
        min_share = float(p["min_share"])
        actual_share = sum(h.get(d, 0) for d in targets) / total_allocated
        if min_share <= 0:
            return 1.0
        return min(1.0, actual_share / min_share)

    if rule == "max_group_share":
        targets = p["districts"]
        max_share = float(p["max_share"])
        actual_share = sum(h.get(d, 0) for d in targets) / total_allocated
        if actual_share <= max_share:
            return 1.0
        denom = max(1e-6, 1.0 - max_share)
        return max(0.0, 1.0 - (actual_share - max_share) / denom)

    if rule == "min_every_district":
        min_each = float(p.get("min_each", 1))
        active_districts = p.get("districts", instance.districts)
        if min_each <= 0 or not active_districts:
            return 1.0
        scores = [min(1.0, h.get(d, 0) / min_each) for d in active_districts]
        return float(sum(scores) / len(scores))

    if rule == "compare_districts":
        d_high = p["higher_district"]
        d_low = p["lower_district"]
        margin = float(p.get("margin", 1))
        diff = float(h.get(d_high, 0) - h.get(d_low, 0))
        if diff >= margin:
            return 1.0
        # Linear ramp from 0 at margin - span to 1 at margin.
        span = max(1.0, margin + max(2.0, budget * 0.25))
        return max(0.0, 1.0 - (margin - diff) / span)

    if rule == "max_disparity":
        max_gap = float(p["max_gap"])
        active_districts = p.get("districts", instance.districts)
        vals = [h.get(d, 0) for d in active_districts]
        if not vals:
            return 1.0
        gap = float(max(vals) - min(vals))
        if gap <= max_gap:
            return 1.0
        return max(0.0, 1.0 - (gap - max_gap) / max(1.0, float(budget) - max_gap))

    if rule == "proportional_to_elderly":
        elderly_pops = instance.district_elderly_populations()
        total_elderly = sum(elderly_pops.values())
        if total_elderly <= 0:
            return 1.0
        l1_dist = sum(
            abs((h.get(d, 0) / total_allocated) - (elderly_pops.get(d, 0) / total_elderly))
            for d in instance.districts
        )
        # Total variation distance is 0.5 * L1 in [0, 1]
        return max(0.0, 1.0 - 0.5 * l1_dist)

    raise ValueError(f"Unsupported advice rule_type: {rule}")


def validate_advice_ids(ids: Iterable[str]) -> set[str]:
    """Each advice component must contribute exactly once to the mean."""
    seen = set()
    for key in ids:
        if not isinstance(key, str) or not key.strip() or key in seen:
            raise ValueError(f"Missing or duplicate advice ID: {key!r}")
        seen.add(key)
    return seen


def compute_advice_alignment(
    instance: ProblemInstance,
    selected_indices: Iterable[int],
    budget: int,
) -> tuple[float, dict[str, float]]:
    """Normalize Eq. 2 by item count, rounding each component to six decimals."""
    if not instance.advice_items:
        return 1.0, {}
    validate_advice_ids(item.advice_id for item in instance.advice_items)
    h = compute_district_allocation(instance, selected_indices)
    breakdown: dict[str, float] = {}
    for item in instance.advice_items:
        breakdown[item.advice_id] = round(
            evaluate_single_advice(item, h, budget, instance), 6
        )
    overall = float(sum(breakdown.values()) / len(breakdown))
    return overall, breakdown


def validate_balance(alpha: float, beta: float) -> None:
    """Reject invalid parameters even for trivial budgets and zero iterations."""
    for name, value in (("alpha", alpha), ("beta", beta)):
        if isinstance(value, bool) or not isinstance(value, Real) or not 0 <= value <= 1:
            raise ValueError(f"{name} must be a finite number in [0, 1]")


def theoretical_guarantee_factor(alpha: float, beta: float) -> float:
    """Theorem 4.1 exponential lower bound factor: 1 - exp(-alpha * beta)."""
    validate_balance(alpha, beta)
    return -math.expm1(-float(alpha) * float(beta))
