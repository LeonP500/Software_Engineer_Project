"""Unit tests verifying hand-calculated outputs on small toy instances (Figure 4 & Table 1)."""

from __future__ import annotations

import pytest

from scripts import run_toy_example as toy
from src.evaluator import compute_advice_alignment, compute_coverage
from src.solvers.greedy import guided_greedy_select, run_greedy
from src.solvers.ilp import run_exact_ilp


def test_toy_exact_ilp_and_greedy_match_hand_calculation() -> None:
    inst = toy.build_toy_instance()
    ilp_res = run_exact_ilp(inst, budget=2)
    greedy_res = run_greedy(inst, budget=2, opt_coverage=ilp_res.coverage)

    assert ilp_res.validation_passed
    assert greedy_res.validation_passed
    assert ilp_res.coverage == 170.0
    assert greedy_res.coverage == 170.0
    assert set(greedy_res.selected_indices) == {1, 3}
    assert greedy_res.district_allocation == {"Center": 1, "North": 1}
    assert abs(greedy_res.advice_alignment - 0.5) < 1e-9


def test_toy_guided_greedy_alpha_beta_tradeoff() -> None:
    inst = toy.build_toy_instance()
    d_llm = {"North": 2, "Center": 0}

    # alpha=0 -> 100% LLM district allocation {North: 2}
    sel_a0 = guided_greedy_select(inst, alpha=0.0, beta=1.0, budget=2, district_budget=d_llm)
    assert set(sel_a0) == {0, 1}
    assert compute_coverage(inst, sel_a0) == 110.0
    align_a0, _ = compute_advice_alignment(inst, sel_a0, budget=2)
    assert abs(align_a0 - 1.0) < 1e-9

    # alpha=0.5, beta=1.0 -> step 1 must match full greedy (100), step 2 follows LLM (70)
    sel_a05 = guided_greedy_select(inst, alpha=0.5, beta=1.0, budget=2, district_budget=d_llm)
    assert set(sel_a05) == {1, 3}
    assert compute_coverage(inst, sel_a05) == 170.0

    # alpha=0.5, beta=0.6 -> 70 >= 0.6 * 100 allows picking North cell 1 on step 1!
    sel_b06 = guided_greedy_select(inst, alpha=0.5, beta=0.6, budget=2, district_budget=d_llm)
    assert set(sel_b06) == {0, 1}
    assert compute_coverage(inst, sel_b06) == 110.0


def test_table1_marginal_trace() -> None:
    """A disjoint construction consistent with Table 1, not a unique inverse."""
    inst = toy.build_table1_instance()
    assert inst.weights.tolist() == [4, 3, 3, 10, 8]
    trace = []
    selected = guided_greedy_select(inst, .25, .5, 3, {"T1": 3, "T2": 0}, trace=trace)
    assert selected == [3, 0, 1]
    assert [step["best_gain"] for step in trace] == [10, 8, 8]
    assert [step["guided_gain"] for step in trace] == [4, 4, 3]
    assert [step["chosen_gain"] for step in trace] == [10, 4, 3]
    assert [step["protected"] for step in trace] == [True, False, False]
    assert [step["quota_before"]["T1"] for step in trace] == [3, 3, 2]
    assert [compute_coverage(inst, selected[:i]) for i in (1, 2, 3)] == [10, 14, 17]
    assert toy.compute_district_allocation(inst, selected) == {"T1": 2, "T2": 1}


@pytest.mark.parametrize("solver,field,bad", [
    ("run_greedy", "coverage", 169),
    ("run_exact_ilp", "advice_alignment", 1.),
    ("run_leg", "validation_passed", False),
])
def test_example_cannot_print_success_on_bad_result(monkeypatch, capsys, solver, field, bad):
    original = getattr(toy, solver)

    def corrupted(*args, **kwargs):
        result = original(*args, **kwargs)
        setattr(result, field, bad)
        return result

    monkeypatch.setattr(toy, solver, corrupted)
    with pytest.raises(AssertionError):
        toy.main()
    assert "CHECKS PASSED" not in capsys.readouterr().out
