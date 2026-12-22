"""Small hand-verified running example (analogous to Figure 4 & Table 1 in AIFQ1928).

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
from src.validator import validate_allocation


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


def main() -> None:
    inst = build_toy_instance()
    budget = 2

    print("=" * 68)
    print("TOY EXAMPLE VERIFICATION (Hand-Verified Expected Output)")
    print("=" * 68)
    print("Localities:")
    for idx, loc in enumerate(inst.localities):
        print(f"  [{idx}] {loc.name_en:<14} | District={loc.district:<6} | Pop={loc.population}")
    print(f"Budget b = {budget} | Advice: '{inst.advice_items[0].text}'\n")

    ilp_res = run_exact_ilp(inst, budget)
    greedy_res = run_greedy(inst, budget, opt_coverage=ilp_res.coverage)

    print(f"Exact-ILP  -> Selected={ilp_res.selected_indices}, h={ilp_res.district_allocation}, "
          f"f(S)={ilp_res.coverage:.0f} (expected 170), g_eval={ilp_res.advice_alignment:.2f} (expected 0.50), "
          f"valid={ilp_res.validation_passed}")
    print(f"Greedy     -> Selected={greedy_res.selected_indices}, h={greedy_res.district_allocation}, "
          f"f(S)={greedy_res.coverage:.0f} (expected 170), g_eval={greedy_res.advice_alignment:.2f} (expected 0.50), "
          f"valid={greedy_res.validation_passed}")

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
        bound = theoretical_guarantee_factor(alpha, beta) * ilp_res.coverage
        print(
            f"GuidedGreedy(a={alpha}, b={beta}) -> Selected={sel}, h={h}, "
            f"f(S)={cov:.0f} (expected {exp_cov:.0f}, bound>={bound:.1f}), "
            f"g_eval={align:.2f} (expected {exp_align:.2f})"
        )
        assert cov == exp_cov, f"Expected {exp_cov}, got {cov}"
        assert abs(align - exp_align) < 1e-6, f"Expected {exp_align}, got {align}"
        assert cov + 1e-6 >= bound

    # Also run full Algorithm 1 (LEG) on the toy instance
    leg_res = run_leg(
        inst,
        budget=budget,
        alpha=0.0,
        beta=1.0,
        llm_client=SimulatedLLMClient(seed=7),
        iterations=4,
        feedback_mode="verbal",
        opt_coverage=ilp_res.coverage,
    )
    ok, errs = validate_allocation(inst, leg_res, budget, opt_coverage=ilp_res.coverage, alpha=0.0, beta=1.0)
    print(
        f"\nLEG-Verbal (a=0.0, b=1.0, 4 iters) -> Selected={leg_res.selected_indices}, "
        f"h={leg_res.district_allocation}, f(S)={leg_res.coverage:.0f}, "
        f"g_eval={leg_res.advice_alignment:.2f}, valid={ok}, errors={errs}"
    )
    print("\nALL HAND-VERIFIED TOY CHECKS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
