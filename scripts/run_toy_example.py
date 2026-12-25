"""Two hand-verified constructions for Figure 4 and Table 1 in AIFQ1928.

Usage:
    python scripts/run_toy_example.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluator import (
    compute_advice_alignment,
    compute_coverage,
    compute_district_allocation,
    theoretical_guarantee_factor,
)
from src.models import AdviceItem, Locality, ProblemInstance
from src.solvers.greedy import guided_greedy_select, run_greedy
from src.solvers.ilp import run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import SimulatedLLMClient


def build_toy_instance() -> ProblemInstance:
    """Create a 2-district, 4-locality instance with hand-verifiable exact values.

    District North:
      - Cell 0 (Galilee-West): pop=40, covers {0}
      - Cell 1 (Galilee-East): pop=70, covers {1}
    District Center:
      - Cell 2 (Sharon-North): pop=50, covers {2}
      - Cell 3 (Tel-Aviv-Hub): pop=100, covers {3}

    Budget b = 2:
      - Optimal / Greedy picks {3 (100), 1 (70)} -> Coverage = 170, h = {Center: 1, North: 1}.
      - Advice: 'Place at least 2 facilities in North.'
      - Under alpha=0, beta=1 with d={North: 2, Center: 0}:
        GuidedGreedy picks {1 (70), 0 (40)} -> Coverage = 110, Advice Alignment = 1.00.
      - Under alpha=0.5, beta=1.0 with d={North: 2, Center: 0}:
        Step 1 (|S|=0 < ceil(0.5*2)=1): gain(c_d)=70 < 1.0*100 -> picks Cell 3 (Center, 100).
        Step 2 (|S|=1 >= 1): picks c_d = Cell 1 (North, 70) -> Coverage = 170, h = {Center: 1, North: 1}.
    """
    localities = [
        Locality("1", "Galilee-West", "גליל מערבי", "North", "Akko", 33.0, 35.1, 40, 10, 4),
        Locality("2", "Galilee-East", "גליל מזרחי", "North", "Safed", 33.0, 35.5, 70, 15, 6),
        Locality("3", "Sharon-North", "שרון צפון", "Center", "Hasharon", 32.3, 34.9, 50, 8, 5),
        Locality("4", "Tel-Aviv-Hub", "מוקד תל אביב", "Center", "Tel Aviv", 32.1, 34.8, 100, 20, 8),
    ]
    advice = [
        AdviceItem(
            advice_id="TOY_A1",
            expert_role="Periphery Advisor",
            text="To ensure regional readiness, place at least 2 facilities in the North district.",
            rule_type="min_facilities",
            params={"district": "North", "min_count": 2},
        )
    ]
    return ProblemInstance(
        name="Toy_2Districts_4Cells",
        localities=localities,
        districts=["Center", "North"],
        district_to_indices={"Center": [2, 3], "North": [0, 1]},
        coverage_sets=[frozenset({0}), frozenset({1}), frozenset({2}), frozenset({3})],
        weights=np.array([40.0, 70.0, 50.0, 100.0]),
        coverage_radius_km=5.0,
        advice_items=advice,
    )


def build_table1_instance() -> ProblemInstance:
    """One disjoint instance consistent with Table 1. The paper gives only a trace."""
    weights = [4, 3, 3, 10, 8]
    cells = [
        Locality(str(i), f"Cell {i}", "", "T1" if i < 3 else "T2", "", 0, 0, weight)
        for i, weight in enumerate(weights)
    ]
    return ProblemInstance(
        name="Table 1 disjoint construction", localities=cells, districts=["T1", "T2"],
        district_to_indices={"T1": [0, 1, 2], "T2": [3, 4]},
        coverage_sets=[frozenset({i}) for i in range(5)],
        weights=np.array(weights, dtype=float), coverage_radius_km=0.0,
    )


def _check(actual, expected) -> None:
    """Keep the command's exit status meaningful even under python -O."""
    if actual != expected:
        raise AssertionError(f"Expected {expected!r}, got {actual!r}")


def _check_table1() -> None:
    inst = build_table1_instance()
    trace = []
    selected = guided_greedy_select(inst, .25, .5, 3, {"T1": 3, "T2": 0}, trace=trace)
    _check(selected, [3, 0, 1])
    gains = [row["chosen_gain"] for row in trace]
    cumulative = [compute_coverage(inst, selected[:i]) for i in range(1, 4)]
    _check([row["best_gain"] for row in trace], [10, 8, 8])
    _check([row["guided_gain"] for row in trace], [4, 4, 3])
    _check(gains, [10, 4, 3])
    _check(cumulative, [10, 14, 17])
    _check(compute_district_allocation(inst, selected), {"T1": 2, "T2": 1})
    print(f"Table 1 (constructed disjoint instance) -> gains={gains}, cumulative={cumulative}")


def main() -> None:
    inst = build_toy_instance()
    budget = 2

    print("=" * 68)
    print("TOY EXAMPLE VERIFICATION (Hand-Verified Expected Output)")
    print("=" * 68)
    _check_table1()
    print("Four-cell example localities:")
    for idx, loc in enumerate(inst.localities):
        print(f"  [{idx}] {loc.name_en:<14} | District={loc.district:<6} | Pop={loc.population}")
    print(f"Budget b = {budget} | Advice: '{inst.advice_items[0].text}'\n")

    ilp_res = run_exact_ilp(inst, budget)
    _check(ilp_res.optimum, 170.)
    greedy_res = run_greedy(inst, budget, opt_coverage=ilp_res)

    print(f"Exact-ILP  -> Selected={ilp_res.selected_indices}, h={ilp_res.district_allocation}, "
          f"f(S)={ilp_res.coverage:.0f} (expected 170), g_eval={ilp_res.advice_alignment:.2f} (expected 0.50), "
          f"valid={ilp_res.validation_passed}")
    print(f"Greedy     -> Selected={greedy_res.selected_indices}, h={greedy_res.district_allocation}, "
          f"f(S)={greedy_res.coverage:.0f} (expected 170), g_eval={greedy_res.advice_alignment:.2f} (expected 0.50), "
          f"valid={greedy_res.validation_passed}")

    for result in (ilp_res, greedy_res):
        _check((result.validation_passed, result.validation_errors), (True, []))
        _check(sorted(result.selected_indices), [1, 3])
        _check(result.district_allocation, {"Center": 1, "North": 1})
        _check((result.coverage, result.advice_alignment), (170, .5))

    d_llm = {"North": 2, "Center": 0}
    for alpha, beta, exp_cov, exp_align in [
        (0.0, 1.0, 110.0, 1.0),
        (0.5, 1.0, 170.0, 0.5),
        (0.5, 0.6, 110.0, 1.0),  # 70 >= 0.6 * 100 -> picks North cell 1 first, then North cell 0!
    ]:
        sel = guided_greedy_select(inst, alpha, beta, budget, d_llm)
        cov = compute_coverage(inst, sel)
        align, _ = compute_advice_alignment(inst, sel, budget)
        h = compute_district_allocation(inst, sel)
        bound = theoretical_guarantee_factor(alpha, beta) * ilp_res.optimum
        print(
            f"GuidedGreedy(a={alpha}, b={beta}) -> Selected={sel}, h={h}, "
            f"f(S)={cov:.0f} (expected {exp_cov:.0f}, bound>={bound:.1f}), "
            f"g_eval={align:.2f} (expected {exp_align:.2f})"
        )
        _check((cov, align), (exp_cov, exp_align))
        _check(sel, [1, 0] if exp_cov == 110 else [3, 1])
        _check(h, d_llm if exp_cov == 110 else {"Center": 1, "North": 1})
        _check(cov >= bound, True)

    # Also run full Algorithm 1 (LEG) on the toy instance
    leg_res = run_leg(
        inst,
        budget=budget,
        alpha=0.0,
        beta=1.0,
        llm_client=SimulatedLLMClient(seed=7),
        iterations=4,
        feedback_mode="verbal",
        opt_coverage=ilp_res,
    )
    ok, errs = leg_res.validation_passed, leg_res.validation_errors
    _check((ok, errs), (True, []))
    _check(leg_res.selected_indices, [1, 0])
    _check(leg_res.district_allocation, d_llm)
    _check((leg_res.coverage, leg_res.advice_alignment), (110, 1.0))
    print(
        f"\nLEG-Verbal (a=0.0, b=1.0, 4 iters) -> Selected={leg_res.selected_indices}, "
        f"h={leg_res.district_allocation}, f(S)={leg_res.coverage:.0f}, "
        f"g_eval={leg_res.advice_alignment:.2f}, valid={ok}, errors={errs}"
    )
    print("\nALL HAND-VERIFIED TOY CHECKS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
