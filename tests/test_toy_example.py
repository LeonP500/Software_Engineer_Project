"""Unit tests verifying hand-calculated outputs on small toy instances (Figure 4 & Table 1)."""

from __future__ import annotations

import numpy as np

from scripts.run_toy_example import build_toy_instance
from src.evaluator import compute_advice_alignment, compute_coverage
from src.models import Locality, ProblemInstance
from src.solvers.greedy import guided_greedy_select, run_greedy
from src.solvers.ilp import run_exact_ilp


def test_toy_exact_ilp_and_greedy_match_hand_calculation() -> None:
    inst = build_toy_instance()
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
    inst = build_toy_instance()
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


def test_reproduce_paper_table1_running_example() -> None:
    """Reproduce Table 1 (Page 5 of AIFQ1928.pdf): alpha=0.25, beta=0.5, b=3, d={T1: 3, T2: 0}."""
    localities = [
        Locality("a", "T1_a", "א", "T1", "T1", 32.0, 35.0, 4),
        Locality("b", "T1_b", "ב", "T1", "T1", 32.1, 35.0, 4),
        Locality("c", "T1_c", "ג", "T1", "T1", 32.2, 35.0, 3),
        Locality("d", "T2_a", "ד", "T2", "T2", 32.3, 35.0, 10),
        Locality("e", "T2_b", "ה", "T2", "T2", 32.4, 35.0, 8),
    ]
    inst = ProblemInstance(
        name="Paper_Table1",
        localities=localities,
        districts=["T1", "T2"],
        district_to_indices={"T1": [0, 1, 2], "T2": [3, 4]},
        coverage_sets=[frozenset({i}) for i in range(5)],
        weights=np.array([4.0, 4.0, 3.0, 10.0, 8.0]),
        coverage_radius_km=1.0,
    )
    sel = guided_greedy_select(
        inst, alpha=0.25, beta=0.5, budget=3, district_budget={"T1": 3, "T2": 0}
    )
    # Iter 1 (|S|=0 < ceil(0.75)=1): c=10 (idx 3), c_d=4 (idx 0); 4 < 0.5*10 -> pick idx 3 (10)
    # Iter 2 (|S|=1 >= 1): pick c_d = idx 0 (4)
    # Iter 3 (|S|=2 >= 1): pick c_d = idx 1 (4)
    assert sel == [3, 0, 1]
    assert compute_coverage(inst, sel) == 18.0
