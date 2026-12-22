"""Constraint verification and Theorem 4.1 coverage guarantee tests on real Israel data."""

from __future__ import annotations

import pytest

from src.data_loader import load_israel_instance
from src.evaluator import theoretical_guarantee_factor
from src.solvers.greedy import run_greedy
from src.solvers.ilp import run_equity_weighted_ilp, run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import SimulatedLLMClient
from src.validator import validate_allocation


@pytest.fixture(scope="module")
def israel_instance():
    return load_israel_instance(coverage_radius_km=15.0)


def test_real_dataset_loaded_completely(israel_instance) -> None:
    assert israel_instance.num_localities >= 1000
    assert israel_instance.num_districts == 7
    assert israel_instance.total_population > 9_000_000
    assert len(israel_instance.advice_items) == 10


def test_all_solvers_satisfy_constraints_and_theorem41(israel_instance) -> None:
    budget = 12
    ilp_res = run_exact_ilp(israel_instance, budget)
    assert ilp_res.validation_passed, ilp_res.validation_errors

    greedy_res = run_greedy(israel_instance, budget, opt_coverage=ilp_res.coverage)
    assert greedy_res.validation_passed, greedy_res.validation_errors
    assert greedy_res.coverage <= ilp_res.coverage + 1e-6

    eq_ilp_res = run_equity_weighted_ilp(
        israel_instance, budget, opt_coverage=ilp_res.coverage
    )
    assert eq_ilp_res.validation_passed, eq_ilp_res.validation_errors
    # Every district must have >= 1 facility under equity ILP
    for d in israel_instance.districts:
        assert eq_ilp_res.district_allocation[d] >= 1

    # Check LEG across (alpha, beta) pairs against exact OPT_b guarantee
    for alpha, beta in [(0.0, 1.0), (0.5, 1.0), (0.5, 0.5), (1.0, 1.0)]:
        leg_res = run_leg(
            israel_instance,
            budget=budget,
            alpha=alpha,
            beta=beta,
            llm_client=SimulatedLLMClient(seed=42),
            iterations=5,
            feedback_mode="verbal",
            opt_coverage=ilp_res.coverage,
        )
        assert leg_res.validation_passed, leg_res.validation_errors
        bound = theoretical_guarantee_factor(alpha, beta) * ilp_res.coverage
        assert leg_res.coverage + 1e-6 >= bound


def test_validator_explicitly_catches_constraint_violations(israel_instance) -> None:
    budget = 5
    res = run_greedy(israel_instance, budget)
    # Tamper with result: duplicate index + exceed budget
    res.selected_indices.append(res.selected_indices[0])
    passed, errors = validate_allocation(israel_instance, res, budget)
    assert not passed
    assert any("Budget exceeded" in e for e in errors)
    assert any("Duplicate" in e for e in errors)
