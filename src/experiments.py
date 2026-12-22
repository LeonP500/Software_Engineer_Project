"""Experimental benchmark runner for LEG-Israel (3 variables x 3+ levels, 10 seeds, checkpointed)."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pandas as pd

from src.data_loader import load_israel_instance
from src.evaluator import theoretical_guarantee_factor
from src.models import AllocationResult, ProblemInstance
from src.solvers.greedy import run_greedy
from src.solvers.ilp import run_equity_weighted_ilp, run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import BaseLLMClient, GeminiLLMClient, SimulatedLLMClient


def make_llm_client(
    backend: str,
    seed: int,
    model: str | None = None,
    min_interval_sec: float = 0.4,
) -> BaseLLMClient:
    if backend == "gemini":
        return GeminiLLMClient(model=model, min_interval_sec=min_interval_sec)
    if backend == "simulated":
        return SimulatedLLMClient(seed=seed)
    raise ValueError(f"Unknown LLM backend: {backend}")


def _result_to_row(
    exp_group: str,
    radius_km: float,
    budget: int,
    alpha: float,
    beta: float,
    seed: int,
    opt_cov: float,
    res: AllocationResult,
) -> dict[str, Any]:
    bound = theoretical_guarantee_factor(alpha, beta) * opt_cov if opt_cov > 0 else 0.0
    return {
        "exp_group": exp_group,
        "method": res.method,
        "llm_backend": res.params.get("llm_backend", "deterministic"),
        "radius_km": radius_km,
        "budget": budget,
        "alpha": alpha,
        "beta": beta,
        "seed": seed,
        "coverage": round(res.coverage, 2),
        "coverage_pct": round(res.coverage_pct, 4),
        "opt_coverage": round(opt_cov, 2),
        "coverage_ratio_to_opt": round(res.coverage / opt_cov, 6) if opt_cov > 0 else 1.0,
        "theoretical_bound": round(bound, 2),
        "advice_alignment": round(res.advice_alignment, 6),
        "equity_gini": round(res.equity_gini, 6),
        "runtime_sec": round(res.runtime_sec, 6),
        "validation_passed": res.validation_passed,
        "validation_errors": "; ".join(res.validation_errors),
        "district_allocation": json.dumps(res.district_allocation, sort_keys=True),
        "selected_indices": json.dumps(res.selected_indices),
    }


def _load_checkpoint(ckpt_path: Path) -> dict[str, dict[str, Any]]:
    cache: dict[str, dict[str, Any]] = {}
    if not ckpt_path.exists():
        return cache
    for line in ckpt_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        cache[rec["run_key"]] = rec
    return cache


def _append_checkpoint(ckpt_path: Path, record: dict[str, Any]) -> None:
    with ckpt_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _result_from_checkpoint_row(row: dict[str, Any]) -> AllocationResult:
    return AllocationResult(
        method=row["method"],
        selected_indices=json.loads(row["selected_indices"]),
        district_allocation=json.loads(row["district_allocation"]),
        coverage=float(row["coverage"]),
        coverage_pct=float(row["coverage_pct"]),
        advice_alignment=float(row["advice_alignment"]),
        advice_breakdown={},
        equity_gini=float(row["equity_gini"]),
        runtime_sec=float(row["runtime_sec"]),
        params={"llm_backend": row["llm_backend"]},
        validation_passed=bool(row["validation_passed"]),
        validation_errors=[e for e in row["validation_errors"].split("; ") if e],
    )


def run_full_benchmark(
    output_dir: Path,
    llm_backend: str = "simulated",
    gemini_model: str | None = None,
    num_runs: int = 10,
    leg_iterations: int = 10,
    base_seed: int = 100,
    min_interval_sec: float = 0.4,
    workers: int = 1,
    resume: bool = True,
) -> dict[str, Any]:
    """Run all comparative experiments with deduplicated configs & JSONL checkpointing.

    Experiments cover 3 experimental variables x >=3 levels:
      Var 1: alpha in {0.0, 0.25, 0.5, 0.75, 1.0} (at default b=15, R=15 km)
      Var 2: budget b in {10, 15, 20} (at R=15 km, alpha=0.5)
      Var 3: coverage radius R in {8, 15, 25} km (at b=15, alpha=0.5)
    Plus Experiment 1: Verbal vs. Quantitative iteration convergence (b=15, R=15 km, alpha=0.0).
    Shared configs (e.g. R=15, b=15, alpha=0.5 verbal) are computed once and reused cleanly!
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    seeds = [base_seed + i for i in range(num_runs)]
    ckpt_name = f"checkpoint_{llm_backend}_{(gemini_model or 'sim').replace(':', '_')}_it{leg_iterations}.jsonl"
    ckpt_path = output_dir / ckpt_name
    ckpt_cache = _load_checkpoint(ckpt_path) if resume else {}
    if ckpt_cache:
        print(f"Resuming from checkpoint {ckpt_path.name} ({len(ckpt_cache)} cached LEG runs).", flush=True)

    raw_rows: list[dict[str, Any]] = []
    iter_rows: list[dict[str, Any]] = []
    map_snapshots: dict[str, AllocationResult] = {}

    instances: dict[float, ProblemInstance] = {}
    opt_cache: dict[tuple[float, int], AllocationResult] = {}
    greedy_cache: dict[tuple[float, int], AllocationResult] = {}
    eq_ilp_cache: dict[tuple[float, int], AllocationResult] = {}

    def get_instance(radius_km: float) -> ProblemInstance:
        if radius_km not in instances:
            instances[radius_km] = load_israel_instance(coverage_radius_km=radius_km)
        return instances[radius_km]

    def get_deterministic_baselines(
        radius_km: float, budget: int
    ) -> tuple[AllocationResult, AllocationResult, AllocationResult]:
        key = (radius_km, budget)
        inst = get_instance(radius_km)
        if key not in opt_cache:
            opt_cache[key] = run_exact_ilp(inst, budget)
            greedy_cache[key] = run_greedy(inst, budget, opt_coverage=opt_cache[key].coverage)
            eq_ilp_cache[key] = run_equity_weighted_ilp(inst, budget, opt_coverage=opt_cache[key].coverage)
        return opt_cache[key], greedy_cache[key], eq_ilp_cache[key]

    ckpt_lock = threading.Lock()

    def run_or_load_leg(
        exp_group: str,
        radius_km: float,
        budget: int,
        alpha: float,
        beta: float,
        feedback_mode: str,
        seed: int,
        opt_cov: float,
        record_iterations: bool = False,
    ) -> tuple[dict[str, Any], AllocationResult]:
        run_key = f"R{radius_km:g}_b{budget}_a{alpha:g}_be{beta:g}_{feedback_mode}_s{seed}"
        with ckpt_lock:
            cached = ckpt_cache.get(run_key)
        if cached is not None:
            row = dict(cached["row"])
            row["exp_group"] = exp_group
            if record_iterations and cached.get("iterations"):
                with ckpt_lock:
                    iter_rows.extend(cached["iterations"])
            return row, _result_from_checkpoint_row(row)

        inst = get_instance(radius_km)
        client = make_llm_client(
            llm_backend, seed=seed, model=gemini_model, min_interval_sec=min_interval_sec
        )
        res = run_leg(
            inst,
            budget=budget,
            alpha=alpha,
            beta=beta,
            llm_client=client,
            iterations=leg_iterations,
            feedback_mode=feedback_mode,
            opt_coverage=opt_cov,
        )
        row = _result_to_row(exp_group, radius_km, budget, alpha, beta, seed, opt_cov, res)
        step_list = [
            {
                "feedback_mode": feedback_mode,
                "seed": seed,
                "iteration": h_step["iteration"],
                "coverage": h_step["coverage"],
                "coverage_pct": h_step["coverage_pct"],
                "advice_alignment": h_step["advice_alignment"],
                "equity_gini": h_step["equity_gini"],
            }
            for h_step in res.iterations_history
        ]
        ckpt_rec = {"run_key": run_key, "row": row, "iterations": step_list}
        with ckpt_lock:
            ckpt_cache[run_key] = ckpt_rec
            _append_checkpoint(ckpt_path, ckpt_rec)
            if record_iterations:
                iter_rows.extend(step_list)
        return row, res

    def run_seed_batch(
        exp_group: str,
        radius_km: float,
        budget: int,
        alpha: float,
        beta: float,
        feedback_mode: str,
        opt_cov: float,
        record_iterations: bool = False,
    ) -> list[tuple[int, dict[str, Any], AllocationResult]]:
        # Pre-warm instance & coverage matrix on main thread before spawning workers
        get_instance(radius_km)
        if workers <= 1:
            out_list = []
            for seed in seeds:
                row, res = run_or_load_leg(
                    exp_group, radius_km, budget, alpha, beta, feedback_mode, seed, opt_cov, record_iterations
                )
                out_list.append((seed, row, res))
            return out_list

        results_by_seed: dict[int, tuple[dict[str, Any], AllocationResult]] = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {
                pool.submit(
                    run_or_load_leg,
                    exp_group,
                    radius_km,
                    budget,
                    alpha,
                    beta,
                    feedback_mode,
                    seed,
                    opt_cov,
                    record_iterations,
                ): seed
                for seed in seeds
            }
            for fut in as_completed(futs):
                seed = futs[fut]
                results_by_seed[seed] = fut.result()
        return [(s, results_by_seed[s][0], results_by_seed[s][1]) for s in seeds]

    # ------------------------------------------------------------------
    # Experiment 1: Verbal vs. Quantitative Feedback Convergence (R=15km, b=15, alpha=0.0)
    # ------------------------------------------------------------------
    print("[Exp 1/4] Verbal vs. Quantitative feedback (R=15km, b=15, alpha=0.0)...", flush=True)
    inst_def = get_instance(15.0)
    opt_15, greedy_15, eq_15 = get_deterministic_baselines(15.0, 15)
    map_snapshots["Exact-ILP"] = opt_15
    map_snapshots["Greedy"] = greedy_15
    map_snapshots["Equity-ILP"] = eq_15

    for res_det in (opt_15, greedy_15, eq_15):
        raw_rows.append(_result_to_row("exp1_feedback", 15.0, 15, 1.0, 1.0, 0, opt_15.coverage, res_det))

    for fb_mode in ("verbal", "quantitative"):
        batch = run_seed_batch("exp1_feedback", 15.0, 15, 0.0, 1.0, fb_mode, opt_15.coverage, record_iterations=True)
        for s_idx, (seed, row, res) in enumerate(batch):
            raw_rows.append(row)
            if fb_mode == "verbal" and s_idx == 0:
                map_snapshots["LEG-Verbal (a=0.0)"] = res
        mean_align = sum(r.advice_alignment for _, _, r in batch) / len(batch)
        mean_cov = sum(r.coverage_pct for _, _, r in batch) / len(batch)
        print(f"   exp1 {fb_mode:<12} ({len(batch)} seeds) -> mean cov={mean_cov:.1f}%, mean align={mean_align:.3f}", flush=True)

    # ------------------------------------------------------------------
    # Experiment 2: Trade-off parameter alpha sweep (0.0, 0.25, 0.5, 0.75, 1.0)
    # ------------------------------------------------------------------
    print("[Exp 2/4] Alpha trade-off sweep (0.0, 0.25, 0.5, 0.75, 1.0)...", flush=True)
    for alpha in (0.0, 0.25, 0.5, 0.75, 1.0):
        if alpha == 1.0:
            g_row = _result_to_row("exp2_alpha", 15.0, 15, 1.0, 1.0, seeds[0], opt_15.coverage, greedy_15)
            g_row["method"] = "LEG-Verbal"
            g_row["llm_backend"] = f"gemini:{gemini_model}" if llm_backend == "gemini" else "simulated_offline"
            raw_rows.append(g_row)
            continue

        batch = run_seed_batch("exp2_alpha", 15.0, 15, alpha, 1.0, "verbal", opt_15.coverage)
        for s_idx, (_seed, row, res) in enumerate(batch):
            raw_rows.append(row)
            if alpha == 0.5 and s_idx == 0:
                map_snapshots["LEG-Verbal (a=0.5)"] = res
        mean_align = sum(r.advice_alignment for _, _, r in batch) / len(batch)
        mean_cov = sum(r.coverage_pct for _, _, r in batch) / len(batch)
        print(f"   exp2 alpha={alpha:<4g} ({len(batch)} seeds) -> mean cov={mean_cov:.1f}%, mean align={mean_align:.3f}", flush=True)

    # ------------------------------------------------------------------
    # Experiment 3: Budget sensitivity (Var 2: b in {10, 15, 20}, R=15km, alpha=0.5)
    # ------------------------------------------------------------------
    print("[Exp 3/4] Budget sensitivity (b = 10, 15, 20)...", flush=True)
    for b in (10, 15, 20):
        opt_b, gr_b, eq_b = get_deterministic_baselines(15.0, b)
        for res_det in (opt_b, gr_b, eq_b):
            raw_rows.append(_result_to_row("exp3_budget", 15.0, b, 1.0, 1.0, 0, opt_b.coverage, res_det))
        batch = run_seed_batch("exp3_budget", 15.0, b, 0.5, 1.0, "verbal", opt_b.coverage)
        for _seed, row, _res in batch:
            raw_rows.append(row)
        mean_align = sum(r.advice_alignment for _, _, r in batch) / len(batch)
        mean_cov = sum(r.coverage_pct for _, _, r in batch) / len(batch)
        print(f"   exp3 budget={b:<2d}   ({len(batch)} seeds) -> mean cov={mean_cov:.1f}%, mean align={mean_align:.3f}", flush=True)

    # ------------------------------------------------------------------
    # Experiment 4: Coverage radius sensitivity (Var 3: R in {8, 15, 25} km, b=15, alpha=0.5)
    # ------------------------------------------------------------------
    print("[Exp 4/4] Coverage radius sensitivity (R = 8, 15, 25 km)...", flush=True)
    for rad in (8.0, 15.0, 25.0):
        opt_r, gr_r, eq_r = get_deterministic_baselines(rad, 15)
        for res_det in (opt_r, gr_r, eq_r):
            raw_rows.append(_result_to_row("exp4_radius", rad, 15, 1.0, 1.0, 0, opt_r.coverage, res_det))
        batch = run_seed_batch("exp4_radius", rad, 15, 0.5, 1.0, "verbal", opt_r.coverage)
        for _seed, row, _res in batch:
            raw_rows.append(row)
        mean_align = sum(r.advice_alignment for _, _, r in batch) / len(batch)
        mean_cov = sum(r.coverage_pct for _, _, r in batch) / len(batch)
        print(f"   exp4 radius={rad:<4g} ({len(batch)} seeds) -> mean cov={mean_cov:.1f}%, mean align={mean_align:.3f}", flush=True)

    df_raw = pd.DataFrame(raw_rows)
    df_iter = pd.DataFrame(iter_rows)
    # Drop selected_indices column from compact CSV? Actually keep it for full auditability!
    df_raw.to_csv(output_dir / "experiment_runs_raw.csv", index=False)
    df_iter.to_csv(output_dir / "experiment_iterations.csv", index=False)

    summary = (
        df_raw.groupby(["exp_group", "method", "radius_km", "budget", "alpha", "beta"], as_index=False)
        .agg(
            runs=("seed", "count"),
            coverage_mean=("coverage", "mean"),
            coverage_std=("coverage", "std"),
            coverage_pct_mean=("coverage_pct", "mean"),
            opt_ratio_mean=("coverage_ratio_to_opt", "mean"),
            alignment_mean=("advice_alignment", "mean"),
            alignment_std=("advice_alignment", "std"),
            gini_mean=("equity_gini", "mean"),
            runtime_mean_sec=("runtime_sec", "mean"),
            all_valid=("validation_passed", "all"),
        )
        .fillna(0.0)
    )
    summary.to_csv(output_dir / "experiment_summary.csv", index=False)

    meta = {
        "llm_backend": llm_backend,
        "gemini_model": gemini_model if llm_backend == "gemini" else None,
        "num_stochastic_runs": num_runs,
        "leg_iterations": leg_iterations,
        "random_seeds": seeds,
        "dataset": {
            "source": "Israel Population & Immigration Authority (data.gov.il) + GeoNames",
            "localities_count": inst_def.num_localities,
            "districts": inst_def.districts,
            "total_population": int(inst_def.total_population),
            "advice_count": len(inst_def.advice_items),
        },
        "variables_tested": {
            "alpha": [0.0, 0.25, 0.5, 0.75, 1.0],
            "budget": [10, 15, 20],
            "coverage_radius_km": [8.0, 15.0, 25.0],
        },
        "all_constraints_validated": bool(df_raw["validation_passed"].all()),
        "failed_validations_count": int((~df_raw["validation_passed"]).sum()),
    }
    (output_dir / "experiment_config.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )

    return {
        "raw": df_raw,
        "iterations": df_iter,
        "summary": summary,
        "meta": meta,
        "instance_default": inst_def,
        "map_snapshots": map_snapshots,
    }
