"""Experimental benchmark runner for LEG-Israel (3 variables x 3+ levels, 10 seeds, checkpointed)."""

from __future__ import annotations

import csv
import json
import math
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from src import run_store as store
from src.publication import LABELS
from src.run_store import ROOT, require
from src.dispatch import DispatchGate
from src.experiment_protocol import FINAL_ADVICE, verify_final_plan, configuration, execution_ids, restore, schedule
from src.models import AllocationResult, SolverEvidence
from src.solvers.greedy import run_greedy
from src.solvers.ilp import run_equity_weighted_ilp, run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import ProposalError, RecordedClient, text_digest
from src.validator import measure_validation, validate_allocation


GROUP = ("exp_group", "method", "radius_km", "budget", "alpha", "beta")


def _attempt(method, instance, budget, solve, reference=None, alpha=None, beta=None, iterations=None):
    """One scheduled attempt. Never draw a replacement after a failure."""
    start = time.perf_counter()
    try:
        res = solve()
        if not isinstance(res, AllocationResult) or res.method != method:
            raise ValueError("Unexpected solver output")
        if iterations is not None and res.params.get("iterations") != iterations:
            raise ValueError("Wrong iteration count")
        if (res.validation_passed is False and res.params.get("worker_failed") is True
                and isinstance(res.validation_errors, list) and res.validation_errors
                and all(isinstance(e, str) and e.strip() for e in res.validation_errors)
                and type(res.runtime_sec) in (int, float) and math.isfinite(res.runtime_sec)
                and res.runtime_sec >= 0):
            # No allocation exists to revalidate. Preserve this failed attempt verbatim.
            return res
        validate_allocation(instance, res, budget, reference, alpha, beta)
        if method.startswith("Equity-ILP") and (
            res.params.get("elderly_boost") != 3 or res.params.get("periphery_boost") != 2
        ):
            res.validation_passed = False
            res.validation_errors.append("Unexpected comparison weights")
            res.optimum = None
        if res.validation_passed or (isinstance(res.solver, SolverEvidence) and not method.startswith("LEG-")):
            return res
        errors = res.validation_errors
    except ProposalError as exc:
        errors = [f"{method} proposal rejected: {exc}"]
    except Exception as exc:
        # Provider exceptions may carry credentials, request bodies or URLs.
        errors = [f"{method} worker exception: {type(exc).__name__}"]
    return AllocationResult(method, [], {}, 0., 0., 0., {}, 0., time.perf_counter() - start,
                            params={"budget": budget, "iterations": iterations, "worker_failed": True},
                            validation_passed=False, validation_errors=errors)


def _result_to_row(exp_group, radius_km, budget, alpha, beta, seed, res):
    """Export validated values only. Failed solves retain their separate solver diagnostics."""
    valid = res.validation_passed is True and not res.validation_errors
    optimum = res.optimum if valid else None
    solver = asdict(res.solver) if isinstance(res.solver, SolverEvidence) else {}
    return {
        "exp_group": exp_group, "method": res.method, "radius_km": radius_km, "budget": budget,
        "alpha": alpha, "beta": beta, "seed": seed,
        "effective_budget": res.params.get("effective_budget") if isinstance(res.params, dict) else None,
        "llm_backend": res.params.get("llm_backend", "unknown") if res.method.startswith("LEG-")
                       else "deterministic",
        "coverage": res.coverage if valid else None,
        "coverage_pct": res.coverage_pct if valid else None,
        "opt_coverage": optimum, "problem_id": res.reference_problem_id,
        "coverage_ratio_to_opt": res.coverage / optimum if optimum else None,
        "guarantee_status": res.guarantee_status if valid else "unavailable",
        "theoretical_bound": res.theoretical_bound if valid else None,
        "advice_alignment": res.advice_alignment if valid else None,
        "equity_gini": res.equity_gini if valid else None,
        "runtime_sec": res.runtime_sec if type(res.runtime_sec) in (int, float) and math.isfinite(res.runtime_sec) else None,
        "validation_passed": valid,
        "validation_errors": "; ".join(res.validation_errors),
        "district_allocation": json.dumps(res.district_allocation, sort_keys=True) if valid else None,
        "selected_indices": json.dumps(res.selected_indices) if valid else None,
        "advice_breakdown": json.dumps(res.advice_breakdown, sort_keys=True) if valid else None,
        **{f"solver_{k}": v for k, v in solver.items()},
    }


def _valid_observation(row):
    if row.get("validation_passed") is not True or row.get("validation_errors") != "":
        return False
    for field, upper in (("coverage", math.inf), ("coverage_pct", 100), ("advice_alignment", 1),
                         ("equity_gini", 1), ("runtime_sec", math.inf)):
        x = row.get(field)
        if type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= upper:
            return False
    if row["method"] in ("Exact-ILP", "Equity-ILP", "Equity-ILP-Min1"):
        status = row.get("solver_status")
        b = row.get("effective_budget")
        if (type(b) is not int or not 0 <= b <= row["budget"]
                or row.get("solver_state") != "certified_optimal"
                or row.get("solver_success") is not True or row.get("solver_has_incumbent") is not True
                or (type(status) is not int or status != 0 if b else status is not None)):
            return False
        for key in ("solver_gap", "solver_objective", "solver_dual_bound", "solver_time_limit_sec"):
            value = row.get(key)
            if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                return False
        objective = row["solver_objective"]
        if (row["solver_gap"] != 0 or row["solver_time_limit_sec"] <= 0
                or abs(row["solver_dual_bound"] - objective) > 1e-6):
            return False
        if row["method"] == "Exact-ILP":
            return abs(objective-row["coverage"]) <= 1e-6 and row.get("opt_coverage") == row["coverage"]
    return True


def _reference_available(row):
    if row["method"] == "Equity-ILP-Min1":
        return True  # Separate policy with no primary ratio or theorem claim.
    opt = row.get("opt_coverage")
    if type(opt) not in (float, int) or not math.isfinite(opt) or opt < row["coverage"]:
        return False
    if row.get("coverage_ratio_to_opt") != (row["coverage"]/opt if opt else None):
        return False
    if row["method"] in ("Exact-ILP", "Equity-ILP"):
        return row.get("guarantee_status") == "not_applicable"
    if not opt:
        return row.get("guarantee_status") == "zero_optimum" and row.get("theoretical_bound") is None
    expected = -math.expm1(-float(row["alpha"])*float(row["beta"]))*opt
    return (row.get("guarantee_status") == "passed" and row.get("theoretical_bound") == expected
            and row["coverage"] + 1e-9 >= expected)


def _references(rows):
    """Only certified Exact rows establish a common reference, across all figures."""
    references = {}
    identities = {}
    for row in rows:
        if row["method"] != "Exact-ILP":
            continue
        pid = row.get("problem_id")
        if (not isinstance(pid, str) or not pid or row.get("solver_problem_id") != pid
                or not _valid_observation(row) or not _reference_available(row)):
            continue
        problem = (row["radius_km"], row["budget"])
        identities.setdefault(problem, set()).add(pid)
        references.setdefault(pid, set()).add(row["opt_coverage"])
    return {problem: (pid, next(iter(references[pid])))
            for problem, ids in identities.items() if len(ids) == 1
            for pid in ids if len(references[pid]) == 1}


def summarize_runs(rows, seeds, planned=None):
    """Aggregate full-precision validated observations, retaining every scheduled group."""
    allowed = set(planned) if planned is not None else None
    grouped = {key: [] for key in sorted(allowed or ())}
    references = _references(rows)
    for row in rows:
        grouped.setdefault(tuple(row[k] for k in GROUP), []).append(row)
    summaries = []
    for key, attempts in grouped.items():
        stochastic = key[1].startswith("LEG-")
        expected = set(seeds) if stochastic else {0}
        field = "replicate_id" if any("replicate_id" in r for r in attempts) else "seed"
        frequencies = Counter(r[field] for r in attempts if type(r.get(field)) is int)
        identity = "replicate" if field == "replicate_id" else "seed"
        missing = sorted(expected - frequencies.keys())
        reasons = [f"missing {identity}s {missing}"] if missing else []
        if allowed is not None and key not in allowed:
            reasons.append("unexpected group outside plan")
        if stochastic and len(expected) < 10:
            reasons.append("fewer than ten scheduled repetitions")
        successes = []
        for row in attempts:
            seed = row.get(field)
            if type(seed) is not int or seed not in expected:
                reasons.append(f"unexpected {identity} {seed}")
            elif frequencies[seed] != 1:
                reasons.append(f"duplicate {identity} {seed}")
            elif not _valid_observation(row):
                reasons.append(f"{identity} {seed}: {row.get('validation_errors') or 'invalid observation'}")
            else:
                successes.append(row)
        reference = references.get((key[2], key[3]))
        comparable = key[1] == "Equity-ILP-Min1" or all(
            _reference_available(r) and reference == (r.get("problem_id"), r.get("opt_coverage"))
            for r in successes)
        if not comparable:
            reasons.append("certified OPT or guarantee unavailable")
        if comparable and len({r.get("opt_coverage") for r in successes}) > 1:
            comparable = False
            reasons.append("inconsistent OPT")
        complete = not reasons and len(successes) == len(expected)
        stats = {}
        for name, field in (("coverage", "coverage"), ("coverage_pct", "coverage_pct"),
                            ("alignment", "advice_alignment"), ("gini", "equity_gini"),
                            ("runtime", "runtime_sec"), ("opt_ratio", "coverage_ratio_to_opt")):
            values = [r[field] for r in successes] if name != "opt_ratio" or comparable else []
            sample = pd.Series(values, dtype=float)
            stats[name + "_mean"] = sample.mean()
            stats[name + "_std"] = sample.std(ddof=1)
        summaries.append({
            **dict(zip(GROUP, key)), **stats, "runtime_mean_sec": stats["runtime_mean"],
            "expected": len(expected), "attempted": len(attempts), "successful": len(successes),
            "runs": len(successes), "failed": len(attempts)-len(successes), "missing": len(missing),
            "all_valid": len(attempts) == len(successes) and not missing,
            "failure_reasons": " | ".join(dict.fromkeys(reasons)),
            "complete": complete, "publication_ready": complete,
        })
    summary = pd.DataFrame(summaries)
    if not summary.empty and not summary.complete.all():
        summary["publication_ready"] = False
    return summary


def _archive(output_dir, dry_run):
    """Replay final numerical observations only. The archive lacks S4 request evidence."""
    from src.data_loader import DEFAULT_ADVICE, DEFAULT_CSV, load_israel_instance
    from src.validator import recompute_metrics

    source = ROOT/"results/experiment_runs_raw.csv"
    require(store.sha(source.read_bytes()) == "7897fbdd204d5226543993a12f5d22c2bfb2295a2bd59be892d19909d3cee568")
    require(store.sha(DEFAULT_CSV.read_bytes()) == "39e1fcefb73682f4765adab1e2df23bab909246ccc08f384405e08f298e12706")
    require(store.sha(DEFAULT_ADVICE.read_bytes()) == "bc6c60c5543acb4799704b06a87a8fbc5426a140cc46c2db5b5864053b9be96e")
    start = time.perf_counter()
    rows = []
    instances = {}
    with source.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            radius = float(row["radius_km"])
            if radius not in instances:
                instances[radius] = load_israel_instance(csv_path=DEFAULT_CSV, coverage_radius_km=radius)
            metrics = recompute_metrics(instances[radius], json.loads(row["selected_indices"]), int(row["budget"]))
            require(metrics["district_allocation"] == json.loads(row["district_allocation"]))
            for field, precision in (("coverage", 2), ("coverage_pct", 4), ("advice_alignment", 6), ("equity_gini", 6)):
                require(float(row[field]) == round(metrics[field], precision))
            rows.append(dict(archive_row=len(rows)+1, **metrics))
    meta = dict(mode="archive", reconciled=len(rows), publication_ready=False,
                provenance="Historical final metrics only. Provider and OPT unverified.",
                fresh_executions=0, replay_sec=time.perf_counter()-start)
    out = dict(meta=meta, raw=pd.DataFrame(rows))
    if not dry_run:
        out["run_dir"] = folder = store.new_directory(output_dir, "archive")
        out["raw"].to_csv(folder/"archived_metrics.csv", index=False)
        store.create(folder/"experiment_config.json", store.canonical(meta))
    return out


def _execute(task, key, inst, reference, config, log, authorized, gate):
    log.add(key, "start", task=asdict(task))

    def solve():
        if task.method == "Exact-ILP":
            return run_exact_ilp(inst, task.budget)
        if task.method == "Greedy":
            return run_greedy(inst, task.budget, opt_coverage=reference)
        if task.method == "Equity-ILP":
            return run_equity_weighted_ilp(inst, task.budget, opt_coverage=reference)
        client = RecordedClient(config, task.rng_seed, lambda *a, **kw: log.add(key, *a, **kw),
                                authorized=authorized, gate=gate, key=key)
        return run_leg(inst, task.budget, task.alpha, task.beta, client,
                       iterations=config["iterations"], feedback_mode=task.method[4:].lower(),
                       opt_coverage=reference)

    with measure_validation() as validation:
        start = time.perf_counter()
        res = _attempt(task.method, inst, task.budget, solve, reference, task.alpha, task.beta,
                       config["iterations"] if task.leg else None)
        res.runtime_sec = max(0., time.perf_counter()-start-validation[0])
    if gate and not res.validation_passed:
        gate.failed_run(key)
    for step in res.iterations_history[1:]:
        # Do not store any provider text, including summaries echoed into later prompts.
        step["feedback_summary"] = text_digest(step["feedback_summary"])
    log.add(key, "finish", result=asdict(res), state="success" if res.validation_passed else "failed",
            validation_sec=validation[0], reference_sha256=store.digest(asdict(reference)) if reference else None)


def _run_tasks(tasks, ids, instances, config, log, replay, workers, stop_after, authorized, fresh):
    done, checks = {}, {}
    cached = set(log.events)
    require(cached <= set(ids.values()), "Unexpected execution identity")
    if replay:
        require(cached == set(ids.values()), "Replay missing scheduled records")

    def check(task):
        key = ids[task]
        ref = None if task == task.exact else done[task.exact]
        start = time.perf_counter()
        res = restore(log.events[key], task, key, instances[task.radius], config, ref)
        return res, time.perf_counter()-start

    ordered = sorted(tasks, key=lambda t: (t != t.exact, t.leg))
    # Validate every pre-existing record before allowing even one new request.
    for task in ordered:
        if ids[task] in cached:
            require(task == task.exact or task.exact in done, "Missing certified reference record")
            done[task], checks[task] = check(task)
    remaining = [t for t in ordered if t not in done][:stop_after]

    gate = None

    def run(task):
        ref = None if task == task.exact else done[task.exact]
        _execute(task, ids[task], instances[task.radius], ref, config, log, authorized, gate)
        return check(task)

    for task in remaining:
        if not task.leg:
            done[task], checks[task] = run(task)
    if config["mode"] == "live" and not replay:
        gate = DispatchGate(log, config, tasks, done, fresh)
    stochastic = [task for task in remaining if task.leg]
    if workers == 1:
        for task in stochastic:
            if gate and gate.pause_reason:
                break
            done[task], checks[task] = run(task)
    elif stochastic:
        # Do not pre-queue the entire plan. On interruption only in-flight work can finish.
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pending = {}
            queue = iter(stochastic)
            while True:
                while (len(pending) < workers and not (gate and gate.pause_reason)
                       and (task := next(queue, None)) is not None):
                    pending[pool.submit(run, task)] = task
                if not pending:
                    break
                completed, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in completed:
                    task = pending.pop(future)
                    done[task], checks[task] = future.result()
    return done, checks, cached, gate


def _tables(schedule, done, ids, cached, checks, log, config):
    rows, steps, snapshots = [], [], {}
    observed = set()
    for group, task in schedule:
        if task not in done:
            continue
        res, key = done[task], ids[task]
        row = _result_to_row(group, task.radius, task.budget, task.alpha,
                              task.beta, task.replicate, res)
        row.pop("seed")
        row.update(execution_id=key, replicate_id=task.replicate, rng_seed=task.rng_seed,
                   backend_mode=config["mode"], reused_row=key in observed,
                   cache_hit=key in cached, validation_sec=log.events[key][-1]["validation_sec"],
                   record_check_sec=checks[task])
        observed.add(key)
        rows.append(row)
        if group == "exp1_feedback" and task.leg and res.validation_passed:
            for step in res.iterations_history:
                steps.append(dict(execution_id=key, feedback_mode=res.params["feedback_mode"],
                                  replicate_id=task.replicate, backend_mode=config["mode"],
                                  **{field: step[field] for field in (
                                      "iteration", "coverage", "coverage_pct", "advice_alignment", "equity_gini")}))
        if task.radius == 15 and task.budget == 15 and res.validation_passed:
            if not task.leg:
                snapshots[task.method] = res
            elif task.method == "LEG-Verbal" and task.replicate == 1 and task.alpha in (0., .5):
                snapshots[f"LEG-Verbal (a={task.alpha})"] = res
    groups = {task.group(name) for name, task in schedule}
    summary = summarize_runs(rows, list(range(1, config["num_runs"]+1)), groups)
    summary["evidence_label"] = LABELS[config["mode"]]
    if config["profile"] != "full" or config["mode"] == "scripted":
        summary["publication_ready"] = False
    raw = pd.DataFrame(rows)
    if rows:
        raw["rng_seed"] = pd.array([r["rng_seed"] for r in rows], dtype="Int64")
    return dict(raw=raw, iterations=pd.DataFrame(steps), summary=summary, map_snapshots=snapshots)


def run_full_benchmark(output_dir: Path, *, mode="archive", profile="full", source=None,
                       num_runs=10, leg_iterations=5, base_seed=100, gemini_model=None,
                       min_interval_sec=.4, workers=1, authorize_live=False,
                       dry_run=False, stop_after=None, authorization_id=None, dispatch_limit=None,
                       timeout_ms=None, max_output_tokens=None, failure_limit=None):
    """Fresh runs always get a new directory. Only explicit source permits resume or replay."""
    start = time.perf_counter()
    root = store.safe_path(output_dir)
    if mode == "archive":
        require(source is None, "Archive replay always uses the pinned historical CSV")
        return _archive(root, dry_run)
    replay = mode == "replay"
    if mode == "live" and authorize_live is not True and not dry_run:
        raise PermissionError("Live mode requires explicit authorization")
    require(type(workers) is int and workers >= 1 and type(dry_run) is bool)
    require(stop_after is None or (type(stop_after) is int and stop_after >= 0 and not replay))
    folder = store.safe_path(source) if source is not None else None
    if replay:
        require(folder is not None, "Replay requires a source run")
        cfg = store.read_manifest(folder)["config"]
        try:
            config = configuration(cfg["mode"], cfg["profile"], cfg["num_runs"], cfg["iterations"],
                                   cfg["base_seed"], cfg["model"], cfg["min_interval_sec"],
                                   authorization_id=cfg["authorization_id"], dispatch_limit=cfg["dispatch_limit"],
                                   timeout_ms=cfg["timeout_ms"], max_output_tokens=cfg["max_output_tokens"],
                                   failure_limit=cfg["failure_limit"])
        except KeyError as exc:
            raise ValueError("Missing replay configuration") from exc
    else:
        config = configuration(mode, profile, num_runs, leg_iterations, base_seed, gemini_model, min_interval_sec,
                               authorization_id=authorization_id, dispatch_limit=dispatch_limit,
                               timeout_ms=timeout_ms, max_output_tokens=max_output_tokens, failure_limit=failure_limit)
    plan = schedule(config)
    tasks = list(dict.fromkeys(task for _, task in plan))
    instances, protocol = store.frozen_inputs({task.radius for task in tasks})
    if config["mode"] == "live" and config["profile"] == "full":
        verify_final_plan(plan, config)
        require(protocol["advice_file_sha256"] == FINAL_ADVICE, "Unapproved advice change")
    nominal = sum(config["iterations"] * (2 if t.method == "LEG-Verbal" else 1) for t in tasks if t.leg)
    manifest = dict(protocol=protocol, config=config, schedule_sha256=store.digest(
        [[group, asdict(task)] for group, task in plan]))
    if folder is not None:
        require(not root.is_relative_to(folder), "Outputs must be outside the source")
        require(store.canonical(store.read_manifest(folder)) ==
                store.canonical(dict(manifest, run_id=folder.name)), "Mismatched run identity")
    if dry_run and not replay:
        return dict(meta=dict(mode=mode, dry_run=True, publication_ready=False, fresh_executions=0,
                              planned_executions=len(tasks), planned_rows=len(plan), nominal_requests=nominal),
                    manifest=manifest)
    if folder is None:
        folder = store.initialize(root, manifest)
    manifest["run_id"] = folder.name
    ids = execution_ids(manifest, tasks)
    preprocessing = time.perf_counter()-start
    read_start = time.perf_counter()
    with store.journal(folder, readonly=replay) as log:
        read_sec = time.perf_counter()-read_start
        done, checks, cached, gate = _run_tasks(tasks, ids, instances, config, log, replay, workers,
                                                stop_after, authorize_live, source is None)
        tables = _tables(plan, done, ids, cached, checks, log, config)
        summary = tables["summary"]
        meta = dict(
            mode=mode, backend_mode=config["mode"], source_run_id=folder.name,
            gemini_model=config["model"], config=config, protocol=protocol,
            evidence_label=LABELS[config["mode"]], provider_mode=config["mode"] == "live",
            dataset=dict(version=protocol["dataset"],
                localities_count=instances[15.].num_localities, total_population=instances[15.].total_population),
            publication_ready=bool(summary.publication_ready.all()),
            all_constraints_validated=bool(summary.all_valid.all()),
            complete=len(done) == len(tasks), planned_executions=len(tasks), unique_executions=len(done),
            scheduled_rows=len(plan), observed_rows=len(tables["raw"]),
            reused_rows=len(tables["raw"])-len(done), cache_hits=len(cached),
            fresh_executions=len(done)-len(cached), failed_executions=sum(
                not r.validation_passed for r in done.values()),
            failed_validations_count=sum(not r.validation_passed for r in done.values()),
            preprocessing_sec=preprocessing, journal_read_sec=read_sec,
            replay_sec=read_sec + sum(checks[t] for t in done if ids[t] in cached),
            fresh_validation_sec=sum(checks[t]+log.events[ids[t]][-1]["validation_sec"]
                                     for t in done if ids[t] not in cached),
            fresh_execution_sec=sum(r.runtime_sec for t, r in done.items() if ids[t] not in cached),
            fresh_requests=sum(e["kind"] == "request" for key, events in log.events.items()
                               if key not in cached for e in events),
            workers=workers, checkpoint_validation="complete" if len(done) == len(tasks) else "partial", checked_at=store.now(),
        )
        used = sum(e["kind"] == "request" for events in log.events.values() for e in events)
        if config["mode"] == "live":
            require(used <= config["dispatch_limit"], "Dispatch allowance exceeded")
            meta.update(dispatches_used=used, dispatches_remaining=config["dispatch_limit"]-used,
                        pause_reason=gate.pause_reason if gate and (not meta["complete"]
                                     or meta["failed_executions"]) else None)
        meta["nominal_requests"] = nominal
    meta["fresh_external_attempts"] = meta["fresh_requests"] if meta["provider_mode"] else 0
    if dry_run:
        return dict(meta=dict(meta, dry_run=True), manifest=manifest)
    export = store.new_directory(root, "replay") if replay else store.new_directory(folder, "exports")
    for key, filename in (("raw", "runs_raw"), ("iterations", "iterations"), ("summary", "summary")):
        tables[key].to_csv(export/f"experiment_{filename}.csv", index=False, mode="x")
    store.create(export/"experiment_config.json", store.canonical(meta))
    return dict(**tables, meta=meta, run_dir=export if replay else folder, output_dir=export,
                instance_default=instances[15.])
