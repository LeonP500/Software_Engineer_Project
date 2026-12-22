"""Constraint and invariant verification for every allocation result."""

from __future__ import annotations

from src.evaluator import compute_coverage, theoretical_guarantee_factor
from src.models import AllocationResult, ProblemInstance


def validate_allocation(
    instance: ProblemInstance,
    result: AllocationResult,
    budget: int,
    opt_coverage: float | None = None,
    alpha: float | None = None,
    beta: float | None = None,
    tolerance: float = 1e-6,
) -> tuple[bool, list[str]]:
    """Verify all hard constraints and theoretical guarantees on an allocation.

    Returns (passed, list_of_error_messages). Never hides failures.
    """
    errors: list[str] = []
    selected = result.selected_indices

    # 1. Valid budget constraint
    max_possible = min(budget, instance.num_localities - len(instance.existing_facilities))
    if budget < 0:
        errors.append(f"Negative budget requested: {budget}")
    elif len(selected) > budget:
        errors.append(f"Budget exceeded: selected {len(selected)} > budget {budget}")
    elif len(selected) < max_possible and max_possible > 0:
        errors.append(
            f"Under-allocated: selected {len(selected)} < expected {max_possible}"
        )

    # 2. Valid indices & uniqueness
    if len(set(selected)) != len(selected):
        errors.append("Duplicate facility indices selected in allocation.")

    for idx in selected:
        if not isinstance(idx, int) or idx < 0 or idx >= instance.num_localities:
            errors.append(f"Out-of-range locality index: {idx}")
        elif idx in instance.existing_facilities:
            errors.append(f"Selected locality {idx} already has an existing facility.")

    # 3. District allocation consistency check
    if not errors:
        expected_sum = len(selected)
        actual_sum = sum(result.district_allocation.values())
        if actual_sum != expected_sum:
            errors.append(
                f"District allocation sum ({actual_sum}) != |S| ({expected_sum})."
            )

        recomputed_cov = compute_coverage(instance, selected)
        if abs(recomputed_cov - result.coverage) > max(tolerance, 1e-4 * max(1.0, recomputed_cov)):
            errors.append(
                f"Reported coverage ({result.coverage:.2f}) != recomputed ({recomputed_cov:.2f})."
            )

    # 4. Theoretical alpha-beta coverage guarantee check (Theorem 4.1)
    if (
        not errors
        and opt_coverage is not None
        and opt_coverage > 0
        and alpha is not None
        and beta is not None
    ):
        bound_ratio = theoretical_guarantee_factor(alpha, beta)
        required_cov = bound_ratio * opt_coverage
        if result.coverage + tolerance < required_cov:
            errors.append(
                f"Theoretical guarantee violated: coverage {result.coverage:.1f} "
                f"< (1 - exp(-{alpha}*{beta})) * OPT ({required_cov:.1f})."
            )

    result.validation_passed = len(errors) == 0
    result.validation_errors = errors
    return result.validation_passed, errors
