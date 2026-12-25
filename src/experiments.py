"""Experimental benchmark runner for LEG-Israel (3 variables x 3+ levels, 10 valid repetitions, checkpointed)."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import pandas as pd

from src import run_store as store
from src.publication import LABELS
from src.run_store import ROOT, require
from src.dispatch import DispatchGate
from src.experiment_protocol import (
    FINAL_ADVICE, MODEL_FAILURES, S5A_ADVICE, TECHNICAL_FAILURES, configuration, execution_ids, execution_order,
    failure_kind, next_task, nominal_requests, plan_digest, replacement_needed, replacements, restore, schedule,
    verify_final_plan, verify_live_limits)
from src.models import AllocationResult, SolverEvidence
from src.solvers.greedy import run_greedy
from src.solvers.ilp import run_equity_weighted_ilp, run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import ProposalError, RecordedClient, text_digest
from src.validator import measure_validation, validate_allocation


GROUP = ("exp_group", "method", "radius_km", "budget", "alpha", "beta")


def _attempt(method, instance, budget, solve, reference=None, alpha=None, beta=None, iterations=None):
    """One scheduled attempt. Replacements are separate, preassigned executions."""
    start = store.ticks()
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
    return AllocationResult(method, [], {}, 0., 0., 0., {}, 0., store.ticks() - start,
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


def failure_class(kind):
    if kind in MODEL_FAILURES:
        return "model"
    return "technical" if kind in TECHNICAL_FAILURES else "other"


def summarize_runs(rows, seeds, planned=None, replacement_ids=()):
    """Aggregate the first valid observations by ID, retaining every scheduled group and failure."""
    allowed = set(planned) if planned is not None else None
    grouped = {key: [] for key in sorted(allowed or ())}
    references = _references(rows)
    for row in rows:
        grouped.setdefault(tuple(row[k] for k in GROUP), []).append(row)
    summaries = []
    for key, attempts in grouped.items():
        stochastic = key[1].startswith("LEG-")
        expected = set(seeds) if stochastic else {0}
        spare = set(replacement_ids) if stochastic else set()
        field = "replicate_id" if any("replicate_id" in r for r in attempts) else "seed"
        attempts = sorted(attempts, key=lambda r: r[field] if type(r.get(field)) is int else -1)
        frequencies = Counter(r[field] for r in attempts if type(r.get(field)) is int)
        identity = "replicate" if field == "replicate_id" else "seed"
        # A replacement ID may only follow all lower IDs.
        reached = max((i for i in frequencies if i in spare), default=None)
        required = expected | {i for i in spare if reached is not None and i <= reached}
        missing = sorted(required - frequencies.keys())
        reasons = [f"missing {identity}s {missing}"] if missing else []
        disclosed = []
        if allowed is not None and key not in allowed:
            reasons.append("unexpected group outside plan")
        if stochastic and len(expected) < 10:
            reasons.append("fewer than ten scheduled repetitions")
        successes = []
        for row in attempts:
            seed = row.get(field)
            if type(seed) is not int or seed not in expected | spare:
                reasons.append(f"unexpected {identity} {seed}")
            elif frequencies[seed] != 1:
                reasons.append(f"duplicate {identity} {seed}")
            elif not _valid_observation(row):
                note = f"{identity} {seed}: {row.get('validation_errors') or 'invalid observation'}"
                replaceable = spare and failure_class(row.get("failure")) != "other"
                (disclosed if replaceable else reasons).append(note)
            elif len(successes) == len(expected):
                reasons.append(f"unneeded replacement {seed}")
            else:
                successes.append(row)
        if disclosed and len(successes) < len(expected):
            reasons.append(f"only {len(successes)} of {len(expected)} valid repetitions")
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
        for name, column in (("coverage", "coverage"), ("coverage_pct", "coverage_pct"),
                             ("alignment", "advice_alignment"), ("gini", "equity_gini"),
                             ("runtime", "runtime_sec"), ("runtime_excluding_wait", "runtime_excluding_wait_sec"),
                             ("opt_ratio", "coverage_ratio_to_opt")):
            values = [r.get(column) for r in successes] if name != "opt_ratio" or comparable else []
            sample = pd.Series(values, dtype=float)
            stats[name + "_mean"] = sample.mean()
            stats[name + "_std"] = sample.std(ddof=1)
        failures = Counter(failure_class(r.get("failure")) for r in attempts if not _valid_observation(r))
        summaries.append({
            **dict(zip(GROUP, key)), **stats, "runtime_mean_sec": stats["runtime_mean"],
            "expected": len(expected), "attempted": len(attempts), "successful": len(successes),
            "runs": len(successes), "failed": len(attempts)-len(successes), "missing": len(missing),
            "used_ids": json.dumps([r.get(field) for r in successes]),
            "technical_failures": failures["technical"], "model_failures": failures["model"],
            "other_failures": failures["other"],
            "all_valid": len(attempts) == len(successes) and not missing,
            "failure_reasons": " | ".join(dict.fromkeys(reasons + disclosed)),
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
    require(store.sha(DEFAULT_ADVICE.read_bytes()) == S5A_ADVICE)
    start = store.ticks()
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
                fresh_executions=0, replay_sec=store.ticks()-start,
                plotting=store.plotting_identity())
    out = dict(meta=meta, raw=pd.DataFrame(rows))
    if not dry_run:
        out["run_dir"] = folder = store.new_directory(output_dir, "archive")
        out["raw"].to_csv(folder/"archived_metrics.csv", index=False)
        store.create(folder/"experiment_config.json", store.canonical(meta))
    return out


def _execute(task, key, inst, reference, config, log, authorized, gate, started=False):
    if not started:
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
        start = store.ticks()
        res = _attempt(task.method, inst, task.budget, solve, reference, task.alpha, task.beta,
                       config["iterations"] if task.leg else None)
        res.runtime_sec = max(0., store.ticks()-start-validation[0])
    kind = failure_kind(task, log.events[key], res.validation_passed)
    if gate and kind:
        gate.failed_run(key, kind)
    for step in res.iterations_history[1:]:
        # The full text is stored once, in the response event. The history keeps its digest.
        step["feedback_summary"] = text_digest(step["feedback_summary"])
    log.add(key, "finish", result=asdict(res), state="success" if res.validation_passed else "failed",
            validation_sec=validation[0], reference_sha256=store.digest(asdict(reference)) if reference else None,
            failure=kind)


def _waited(events):
    return math.fsum(e["waited_sec"] for e in events if e["kind"] == "request")


def _close_interrupted(task, key, config, log, reference):
    """Record an interrupted repetition once as a failure. It is never continued or repeated."""
    events = log.events[key]
    if events[-1]["kind"] == "request":
        log.add(key, "response", outcome="interrupted",
                **{k: events[-1][k] for k in ("iteration", "operation", "attempt")})
    times = [datetime.fromisoformat(e["timestamp"]) for e in events]
    elapsed = max(0., (times[-1]-times[0]).total_seconds(), _waited(events))
    res = AllocationResult(task.method, [], {}, 0., 0., 0., {}, 0., elapsed,
                           params={"budget": task.budget, "iterations": config["iterations"], "worker_failed": True},
                           validation_passed=False, validation_errors=[f"{task.method} interrupted before completion"])
    kind = failure_kind(task, events, False)
    log.add(key, "finish", result=asdict(res), state="failed", validation_sec=0.,
            reference_sha256=store.digest(asdict(reference)) if reference else None,
            failure="interrupted" if kind == "internal" else kind)


def _run_tasks(tasks, spares, ids, instances, config, log, replay, workers, stop_after, authorized, fresh,
               acknowledge=None):
    done, checks, kinds = {}, {}, {}
    order, spares = execution_order(tasks), execution_order(spares)
    num_runs = config["num_runs"]
    cached = set(log.events)
    require(cached <= set(ids.values()), "Unexpected execution identity")
    if replay:
        require({ids[t] for t in order} <= cached, "Replay missing scheduled records")
    recovered = bool(log.interrupted)

    def check(task):
        key = ids[task]
        ref = None if task == task.exact else done[task.exact]
        start = store.ticks()
        res = restore(log.events[key], task, key, instances[task.radius], config, ref)
        return res, store.ticks()-start

    def accept(task):
        done[task], checks[task] = check(task)
        kinds[task] = log.events[ids[task]][-1]["failure"]

    # Validate every pre-existing record before allowing even one new request.
    for task in [*order, *spares]:
        key = ids[task]
        if key not in cached:
            continue
        require(task == task.exact or task.exact in done, "Missing certified reference record")
        if task in spares:
            require(replacement_needed(task, done, kinds, num_runs), "Replacement without a preceding failure")
        if key in log.interrupted:
            ref = None if task == task.exact else done[task.exact]
            if task.leg:
                _close_interrupted(task, key, config, log, ref)
            else:
                # A deterministic solve has no external request, so finishing it redraws nothing.
                _execute(task, key, instances[task.radius], ref, config, log, authorized, None, started=True)
        accept(task)
    if config["mode"] == "live":
        seen = {}
        for key in log.events:
            planned = next_task(order, spares, seen, kinds, num_runs)
            require(planned is not None and ids[planned] == key, "Recorded order differs from the plan")
            seen[planned] = done[planned]

    gate = paused = None
    left = math.inf if stop_after is None else stop_after

    def run(task):
        ref = None if task == task.exact else done[task.exact]
        _execute(task, ids[task], instances[task.radius], ref, config, log, authorized, gate)

    for task in order:
        if not task.leg and task not in done and left > 0:
            run(task)
            accept(task)
            left -= 1
    if config["mode"] == "live" and not replay:
        gate = DispatchGate(log, config, tasks, done, fresh, acknowledge=acknowledge, recovered=recovered)
    if replay:
        require(next_task(order, spares, done, kinds, num_runs) is None, "Replay missing scheduled replacements")
    elif workers == 1:
        while (task := next_task(order, spares, done, kinds, num_runs)) is not None:
            if gate and (paused := gate.start_reason(task)):
                break
            if left <= 0:
                break
            run(task)
            accept(task)
            left -= 1
    else:
        remaining = [t for t in order if t not in done]
        queue = iter(remaining if left == math.inf else remaining[:left])
        # Do not pre-queue the entire plan. On interruption only in-flight work can finish.
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pending = {}
            while True:
                while len(pending) < workers and (task := next(queue, None)) is not None:
                    pending[pool.submit(run, task)] = task
                if not pending:
                    break
                completed, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in completed:
                    task = pending.pop(future)
                    future.result()
                    accept(task)
    complete = next_task(order, spares, done, kinds, num_runs) is None
    return done, checks, cached, kinds, complete, paused


def _tables(schedule, done, ids, cached, checks, log, config, kinds):
    rows, steps, snapshots = [], [], {}
    observed, used = set(), {}
    # Select by replicate ID and validity only, before any score is read.
    for task in sorted((t for t in done if t.leg), key=lambda t: t.replicate):
        chosen = used.setdefault(task.group(""), [])
        if done[task].validation_passed and len(chosen) < config["num_runs"]:
            chosen.append(task)
    for group, task in schedule:
        if task not in done:
            continue
        selected = not task.leg or task in used[task.group("")]
        res, key = done[task], ids[task]
        row = _result_to_row(group, task.radius, task.budget, task.alpha,
                              task.beta, task.replicate, res)
        row.pop("seed")
        waited = _waited(log.events[key])
        row.update(execution_id=key, replicate_id=task.replicate, rng_seed=task.rng_seed,
                   used_in_summary=selected and res.validation_passed, failure=kinds[task],
                   failure_class=failure_class(kinds[task]) if kinds[task] else None,
                   wait_sec=waited, runtime_excluding_wait_sec=max(0., res.runtime_sec-waited),
                   backend_mode=config["mode"], reused_row=key in observed,
                   cache_hit=key in cached, validation_sec=log.events[key][-1]["validation_sec"],
                   record_check_sec=checks[task])
        observed.add(key)
        rows.append(row)
        if group == "exp1_feedback" and task.leg and selected:
            for step in res.iterations_history:
                steps.append(dict(execution_id=key, feedback_mode=res.params["feedback_mode"],
                                  replicate_id=task.replicate, backend_mode=config["mode"],
                                  **{field: step[field] for field in (
                                      "iteration", "coverage", "coverage_pct", "advice_alignment", "equity_gini")}))
        if task.radius == 15 and task.budget == 15 and res.validation_passed:
            if not task.leg:
                snapshots[task.method] = res
            elif task.method == "LEG-Verbal" and task == used[task.group("")][0] and task.alpha in (0., .5):
                snapshots[f"LEG-Verbal (a={task.alpha})"] = res
    groups = {task.group(name) for name, task in schedule}
    first = config["num_runs"]+1
    summary = summarize_runs(rows, list(range(1, first)), groups, range(first, first+config["max_replacements"]))
    summary["evidence_label"] = LABELS[config["mode"]]
    if config["profile"] != "full" or config["mode"] == "scripted":
        summary["publication_ready"] = False
    raw = pd.DataFrame(rows)
    if rows:
        raw["rng_seed"] = pd.array([r["rng_seed"] for r in rows], dtype="Int64")
    return dict(raw=raw, iterations=pd.DataFrame(steps), summary=summary, map_snapshots=snapshots)


def run_full_benchmark(output_dir: Path, *, mode="archive", profile="full", source=None,
                       num_runs=10, leg_iterations=5, base_seed=100, gemini_model=None,
                       min_interval_sec=5., workers=1, authorize_live=False,
                       dry_run=False, stop_after=None, authorization_id=None, dispatch_limit=None,
                       timeout_ms=None, max_output_tokens=None, failure_limit=None, daily_limit=None,
                       recover_interrupted=False, acknowledge_stop=None):
    """Fresh runs always get a new directory. Only explicit source permits resume or replay."""
    start = store.ticks()
    root = store.safe_path(output_dir)
    if mode == "archive":
        require(source is None, "Archive replay always uses the pinned historical CSV")
        return _archive(root, dry_run)
    replay = mode == "replay"
    if mode == "live" and authorize_live is not True and not dry_run:
        raise PermissionError("Live mode requires explicit authorization")
    require(type(workers) is int and workers >= 1 and type(dry_run) is bool)
    require(mode != "live" or workers == 1, "Live mode allows one worker only")
    require(type(recover_interrupted) is bool and not (recover_interrupted and (source is None or replay)),
            "Recovery needs an explicit source run to resume")
    require(acknowledge_stop is None or (mode == "live" and source is not None),
            "An acknowledgement needs an explicit live source run")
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
                                   failure_limit=cfg["failure_limit"], daily_limit=cfg["daily_limit"])
        except KeyError as exc:
            raise ValueError("Missing replay configuration") from exc
    else:
        config = configuration(mode, profile, num_runs, leg_iterations, base_seed, gemini_model, min_interval_sec,
                               authorization_id=authorization_id, dispatch_limit=dispatch_limit,
                               timeout_ms=timeout_ms, max_output_tokens=max_output_tokens, failure_limit=failure_limit,
                               daily_limit=daily_limit)
    plan = schedule(config)
    spare_plan = replacements(config)
    tasks = list(dict.fromkeys(task for _, task in plan))
    spares = list(dict.fromkeys(task for _, task in spare_plan))
    instances, protocol = store.frozen_inputs({task.radius for task in tasks})
    if config["mode"] == "live":
        verify_live_limits(config)
        if config["profile"] == "full":
            verify_final_plan(plan, config)
        require(protocol["advice_file_sha256"] == FINAL_ADVICE, "Unapproved advice change")
    nominal = sum(nominal_requests(t, config["iterations"]) for t in tasks)
    manifest = dict(protocol=protocol, config=config, schedule_sha256=plan_digest(plan, config))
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
    ids = execution_ids(manifest, tasks + spares)
    preprocessing = store.ticks()-start
    read_start = store.ticks()
    with store.journal(folder, readonly=replay, recover=recover_interrupted) as log:
        read_sec = store.ticks()-read_start
        done, checks, cached, kinds, complete, paused = _run_tasks(
            tasks, spares, ids, instances, config, log, replay, workers, stop_after, authorize_live,
            source is None, acknowledge_stop)
        tables = _tables(plan + spare_plan, done, ids, cached, checks, log, config, kinds)
        failures = Counter(failure_class(k) for k in kinds.values() if k)
        summary = tables["summary"]
        meta = dict(
            mode=mode, backend_mode=config["mode"], source_run_id=folder.name,
            gemini_model=config["model"], config=config, protocol=protocol,
            evidence_label=LABELS[config["mode"]], provider_mode=config["mode"] == "live",
            dataset=dict(version=protocol["dataset"],
                localities_count=instances[15.].num_localities, total_population=instances[15.].total_population),
            publication_ready=bool(summary.publication_ready.all()),
            all_constraints_validated=bool(summary.all_valid.all()),
            complete=complete, planned_executions=len(tasks), unique_executions=len(done),
            replacement_executions=sum(t in done for t in spares),
            technical_failures=failures["technical"], model_failures=failures["model"],
            other_failures=failures["other"],
            waiting_sec=math.fsum(_waited(e) for e in log.events.values()),
            interrupted_recovered=len(log.interrupted),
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
            workers=workers, checkpoint_validation="complete" if complete else "partial", checked_at=store.now(),
        )
        used = sum(e["kind"] == "request" for events in log.events.values() for e in events)
        if config["mode"] == "live":
            require(used <= config["dispatch_limit"], "Dispatch allowance exceeded")
            meta.update(dispatches_used=used, dispatches_remaining=config["dispatch_limit"]-used,
                        pause_reason=paused)
        meta["nominal_requests"] = nominal
        meta["plotting"] = store.plotting_identity()
        meta["model_revisions"] = sorted({e["model_revision"] for events in log.events.values() for e in events
                                          if e.get("model_revision")})
    meta["fresh_external_attempts"] = meta["fresh_requests"] if meta["provider_mode"] else 0
    if dry_run:
        return dict(meta=dict(meta, dry_run=True), manifest=manifest)
    export = store.new_directory(root, "replay") if replay else store.new_directory(folder, "exports")
    for key, filename in (("raw", "runs_raw"), ("iterations", "iterations"), ("summary", "summary")):
        tables[key].to_csv(export/f"experiment_{filename}.csv", index=False, mode="x")
    store.create(export/"experiment_config.json", store.canonical(meta))
    return dict(**tables, meta=meta, run_dir=export if replay else folder, output_dir=export,
                instance_default=instances[15.])
