"""Explicit live demonstration using the same evidence and authorization as the experiment runner."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.experiments import run_full_benchmark
from src.experiment_protocol import FINAL_DAILY_LIMIT
from scripts.run_experiments import live_options


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--authorize-live", required=True, action="store_true")
    parser.add_argument("--output-dir", type=Path, default=ROOT/"runs")
    live_options(parser)
    args = parser.parse_args()
    out = run_full_benchmark(args.output_dir, mode="live", profile="demo", gemini_model=args.model,
                             authorize_live=args.authorize_live, num_runs=1, leg_iterations=5,
                             authorization_id=args.authorization_id, dispatch_limit=args.dispatch_limit,
                             timeout_ms=args.timeout_ms, max_output_tokens=args.max_output_tokens,
                             failure_limit=args.failure_limit,
                             daily_limit=FINAL_DAILY_LIMIT if args.daily_limit is None else args.daily_limit)
    print(f"Demonstration evidence saved to {out['run_dir']}")
    if out["meta"]["failed_executions"] or not out["meta"]["complete"]:
        raise SystemExit("Demonstration failed. Review the execution journal.")


if __name__ == "__main__":
    main()
