"""CLI entry point to reproduce all experiments, figures, and interactive Israel map.

Examples:
    # Offline verification run (10 stochastic seeds, no API key needed):
    python scripts/run_experiments.py --llm simulated --runs 10 --iterations 10

    # Full live Gemini API run (requires GEMINI_API_KEY in .env):
    python scripts/run_experiments.py --llm gemini --model gemini-2.5-flash --runs 10 --iterations 10
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.experiments import run_full_benchmark
from src.visualization import (
    build_interactive_israel_map,
    plot_alpha_tradeoff,
    plot_budget_and_radius_comparison,
    plot_spatial_and_district_comparison,
    plot_verbal_vs_quantitative,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LEG-Israel comparative experiments.")
    parser.add_argument(
        "--llm",
        choices=["gemini", "simulated"],
        default="simulated",
        help="LLM backend ('gemini' for live Gemini API, 'simulated' for seeded offline runs).",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.5-flash-lite",
        help="Gemini model name when --llm gemini is used.",
    )
    parser.add_argument("--runs", type=int, default=10, help="Independent stochastic runs per config.")
    parser.add_argument("--iterations", type=int, default=10, help="LEG iterations per run.")
    parser.add_argument("--seed", type=int, default=100, help="Base random seed.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "results",
        help="Directory where CSVs, JSON config, PNG figures, and HTML map are saved.",
    )
    parser.add_argument(
        "--min-interval",
        type=float,
        default=0.4,
        help="Minimum delay (sec) between Gemini API calls to avoid rate limits.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=3,
        help="Concurrent seed worker threads (recommended 2-4 for Gemini API).",
    )
    args = parser.parse_args()

    out = run_full_benchmark(
        output_dir=args.output_dir,
        llm_backend=args.llm,
        gemini_model=args.model,
        num_runs=args.runs,
        leg_iterations=args.iterations,
        base_seed=args.seed,
        min_interval_sec=args.min_interval,
        workers=args.workers,
    )

    print("\nGenerating publication figures and interactive Israel map...")
    plot_verbal_vs_quantitative(
        out["iterations"], out["raw"], args.output_dir / "fig1_verbal_vs_quantitative.png"
    )
    plot_alpha_tradeoff(out["raw"], args.output_dir / "fig2_alpha_tradeoff.png")
    plot_budget_and_radius_comparison(
        out["raw"], args.output_dir / "fig3_budget_and_radius_comparison.png"
    )
    plot_spatial_and_district_comparison(
        out["instance_default"],
        out["map_snapshots"],
        args.output_dir / "fig4_spatial_and_district_comparison.png",
    )
    build_interactive_israel_map(
        out["instance_default"],
        out["map_snapshots"],
        args.output_dir / "israel_allocation_map.html",
    )

    print("\n=== EXPERIMENT SUMMARY ===")
    print(out["summary"].to_string(index=False))
    print(f"\nAll validations passed: {out['meta']['all_constraints_validated']} "
          f"(failures: {out['meta']['failed_validations_count']})")
    print(f"Outputs saved to: {args.output_dir}")


if __name__ == "__main__":
    main()
