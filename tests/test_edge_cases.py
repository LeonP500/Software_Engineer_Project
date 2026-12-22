"""Edge-case tests: empty input, zero budget, over-capacity budget, zero pop, impossible advice."""

from __future__ import annotations

import numpy as np

from src.models import AdviceItem, Locality, ProblemInstance
from src.solvers.greedy import run_greedy
from src.solvers.ilp import run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import SimulatedLLMClient, repair_district_allocation


def _empty_instance() -> ProblemInstance:
    return ProblemInstance(
        name="Empty",
        localities=[],
        districts=[],
        district_to_indices={},
        coverage_sets=[],
        weights=np.array([], dtype=float),
        coverage_radius_km=10.0,
        advice_items=[],
    )


def test_edge_case_empty_input() -> None:
    inst = _empty_instance()
    for res in [
        run_greedy(inst, budget=5),
        run_exact_ilp(inst, budget=5),
        run_leg(inst, budget=5, alpha=0.5, beta=1.0, llm_client=SimulatedLLMClient(1), iterations=3),
    ]:
        assert res.validation_passed, res.validation_errors
        assert res.selected_indices == []
        assert res.coverage == 0.0


def test_edge_case_zero_budget() -> None:
    locs = [Locality("1", "A", "א", "North", "S", 32.0, 35.0, 1000)]
    inst = ProblemInstance(
        name="SingleZeroBudget",
        localities=locs,
        districts=["North"],
        district_to_indices={"North": [0]},
        coverage_sets=[frozenset({0})],
        weights=np.array([1000.0]),
        coverage_radius_km=10.0,
    )
    for res in [
        run_greedy(inst, budget=0),
        run_exact_ilp(inst, budget=0),
        run_leg(inst, budget=0, alpha=0.5, beta=1.0, llm_client=SimulatedLLMClient(1), iterations=2),
    ]:
        assert res.validation_passed, res.validation_errors
        assert res.selected_indices == []
        assert res.coverage == 0.0


def test_edge_case_budget_exceeds_available_localities() -> None:
    locs = [
        Locality("1", "A", "א", "North", "S", 32.0, 35.0, 100),
        Locality("2", "B", "ב", "South", "S", 31.0, 34.8, 200),
    ]
    inst = ProblemInstance(
        name="SmallCap",
        localities=locs,
        districts=["North", "South"],
        district_to_indices={"North": [0], "South": [1]},
        coverage_sets=[frozenset({0}), frozenset({1})],
        weights=np.array([100.0, 200.0]),
        coverage_radius_km=5.0,
    )
    # Budget=10 > 2 localities: solvers must gracefully select all 2 without crashing or duplicating
    for res in [run_greedy(inst, budget=10), run_exact_ilp(inst, budget=10)]:
        assert res.validation_passed, res.validation_errors
        assert set(res.selected_indices) == {0, 1}
        assert res.coverage == 300.0


def test_edge_case_contradictory_advice_and_llm_repair() -> None:
    locs = [
        Locality("1", "A1", "א1", "North", "S", 32.9, 35.3, 500),
        Locality("2", "A2", "א2", "North", "S", 32.8, 35.4, 400),
        Locality("3", "B1", "ב1", "South", "S", 31.2, 34.8, 600),
    ]
    # Directly contradictory advice: North >= 2 AND North <= 0
    contradictory = [
        AdviceItem("C1", "Expert 1", "Put >= 2 in North", "min_facilities", {"district": "North", "min_count": 2}),
        AdviceItem("C2", "Expert 2", "Put 0 in North", "max_facilities", {"district": "North", "max_count": 0}),
    ]
    inst = ProblemInstance(
        name="ContradictoryAdvice",
        localities=locs,
        districts=["North", "South"],
        district_to_indices={"North": [0, 1], "South": [2]},
        coverage_sets=[frozenset({i}) for i in range(3)],
        weights=np.array([500.0, 400.0, 600.0]),
        coverage_radius_km=5.0,
        advice_items=contradictory,
    )
    res = run_leg(
        inst, budget=2, alpha=0.5, beta=1.0, llm_client=SimulatedLLMClient(3), iterations=3
    )
    assert res.validation_passed, res.validation_errors
    assert 0.0 <= res.advice_alignment <= 1.0

    # Test malformed / over-budget LLM repair + 2-move stability clamping
    repaired, notes = repair_district_allocation(
        proposed={"North": 99, "South": -5},
        prev_allocation={"North": 0, "South": 2},
        districts=["North", "South"],
        budget=2,
        capacities={"North": 2, "South": 2},
        max_step_moves=1,
    )
    assert sum(repaired.values()) == 2
    assert repaired == {"North": 1, "South": 1}
    assert len(notes) >= 1
