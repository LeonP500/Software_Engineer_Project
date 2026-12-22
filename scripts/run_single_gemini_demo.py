"""Run a single live Google Gemini LEG-Verbal demonstration on the real Israel dataset."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_loader import load_israel_instance
from src.solvers.ilp import run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import GeminiLLMClient


def main() -> None:
    inst = load_israel_instance(coverage_radius_km=15.0)
    budget = 15
    opt = run_exact_ilp(inst, budget)
    client = GeminiLLMClient(min_interval_sec=0.4)
    print(f"Running live LEG-Verbal with {client.backend_name} on Israel (N={inst.num_localities}, b={budget}, R=15km)...", flush=True)
    res = run_leg(
        inst,
        budget=budget,
        alpha=0.0,
        beta=1.0,
        llm_client=client,
        iterations=5,
        feedback_mode="verbal",
        opt_coverage=opt.coverage,
    )
    print("\nIteration Trace:")
    for step in res.iterations_history:
        print(
            f"  Iter {step['iteration']}: cov={step['coverage']:,.0f} ({step['coverage_pct']:.1f}%), "
            f"align={step['advice_alignment']:.3f}, gini={step['equity_gini']:.3f}, "
            f"h={step['district_allocation']}"
        )
    print(f"\nDone in {res.runtime_sec:.2f}s ({client.api_calls} Gemini API calls). Valid={res.validation_passed}, Errors={res.validation_errors}")


if __name__ == "__main__":
    main()
