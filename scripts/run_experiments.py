"""Isolated experiment CLI. The default only reconciles the historical CSV."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.experiment_protocol import FINAL_DAILY_LIMIT
from src.experiments import run_full_benchmark
from src.figure_data import figure_data
from src.run_store import canonical, create
from src.visualization import draw_all


def live_options(parser):
    parser.add_argument("--authorization-id", help="Unique nonsecret ID for one owner authorization")
    parser.add_argument("--dispatch-limit", type=int, help="Approved total dispatches, including retries")
    parser.add_argument("--timeout-ms", type=int, help="Explicit HTTP timeout in milliseconds")
    parser.add_argument("--max-output-tokens", type=int, help="Explicit output token bound per request")
    parser.add_argument("--failure-limit", type=int, help="Pause at this many failed stochastic repetitions")
    parser.add_argument("--daily-limit", type=int, help="Requests per Pacific-time day, retries included. "
                        f"A repetition starts only if it fits (live default {FINAL_DAILY_LIMIT})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LEG-Israel comparative experiments.")
    parser.add_argument("--mode", choices=["archive", "replay", "simulation", "scripted", "live"],
                        default="archive")
    parser.add_argument("--profile", choices=["full", "rehearsal", "pilot"], default="full")
    parser.add_argument("--source", type=Path, help="Run directory for replay or explicit resume")
    parser.add_argument("--authorize-live", action="store_true",
                        help="Authorize new external requests in live mode, including on resume")
    parser.add_argument("--dry-run", action="store_true", help="Verify inputs and count tasks only")
    parser.add_argument("--model", help="Required in live mode")
    parser.add_argument("--runs", type=int, help="Replicates per stochastic configuration (default 10, pilot 1)")
    parser.add_argument("--iterations", type=int, default=5)
    live_options(parser)
    parser.add_argument("--seed", type=int, default=100, help="Simulation base RNG seed")
    parser.add_argument("--output-dir", type=Path, default=ROOT/"runs")
    parser.add_argument("--min-interval", type=float, default=5., help="Seconds between all live requests")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--recover-interrupted", action="store_true",
                        help="With --source: record an interrupted repetition as a failure and continue")
    parser.add_argument("--acknowledge-stop", metavar="REASON",
                        help="With --source: log the owner's review of an authentication or unknown stop")
    args = parser.parse_args()
    if args.mode == "live" and args.daily_limit is None:
        args.daily_limit = FINAL_DAILY_LIMIT
    if args.runs is None:
        args.runs = 1 if args.profile == "pilot" else 10
    try:
        out = run_full_benchmark(
            output_dir=args.output_dir, mode=args.mode, profile=args.profile, source=args.source,
            authorize_live=args.authorize_live, dry_run=args.dry_run, gemini_model=args.model,
            num_runs=args.runs, leg_iterations=args.iterations, base_seed=args.seed,
            min_interval_sec=args.min_interval, workers=args.workers,
            authorization_id=args.authorization_id, dispatch_limit=args.dispatch_limit,
            timeout_ms=args.timeout_ms, max_output_tokens=args.max_output_tokens, failure_limit=args.failure_limit,
            daily_limit=args.daily_limit, recover_interrupted=args.recover_interrupted,
            acknowledge_stop=args.acknowledge_stop,
        )
    except (ValueError, PermissionError, BlockingIOError, FileExistsError) as exc:
        parser.error(str(exc))
    meta = out["meta"]
    if meta.get("dry_run"):
        print(meta)
        return
    if meta.get("mode") == "archive":
        print(f"Reconciled {meta['reconciled']} historical observations in {out['run_dir']}")
        return
    if "run_dir" in out:
        print(f"{meta['evidence_label']} · {out['run_dir']} · exports in {out['output_dir']}")
    if meta.get("pause_reason"):
        raise SystemExit(f"Paused after {meta['dispatches_used']} dispatches. {meta['pause_reason']}")
    if not meta["publication_ready"]:
        if (meta.get("complete") and not meta.get("failed_executions")
                and meta["config"]["profile"] == "pilot"):
            print("Pilot complete. Its scores never enter the final data. No publication figures.")
            return
        if (meta.get("complete") and not meta.get("failed_executions")
                and meta["config"]["profile"] == "rehearsal"):
            print("Offline rehearsal only. No publication figures.")
            return
        raise SystemExit("Incomplete or test-only comparison. See experiment_summary.csv.")
    export = out["output_dir"]
    print("\nGenerating publication figures and interactive Israel map...")
    data = figure_data(out)
    create(export/"figure_data.json", canonical(data))
    draw_all(data, export)

    print("\n=== EXPERIMENT SUMMARY ===")
    print(out["summary"].to_string(index=False))
    print(f"\nAll validations passed: {out['meta']['all_constraints_validated']} "
          f"(failures: {out['meta']['failed_validations_count']})")
    print(f"Failed repetitions, all disclosed: {meta['technical_failures']} technical, "
          f"{meta['model_failures']} model, {meta['other_failures']} other")
    print(f"Recorded deliberate waiting: {meta['waiting_sec']:.0f} s")
    print(f"Outputs saved to {export}")


if __name__ == "__main__":
    main()
