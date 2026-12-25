"""S4 experiment schedule, execution identity and strict terminal-record checks."""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime

from src.models import AllocationResult, SolverEvidence
from src.run_store import canonical, digest, require
from src.validator import validate_allocation


@dataclass(frozen=True)
class Task:
    method: str
    radius: float
    budget: int
    alpha: float = 1.
    beta: float = 1.
    replicate: int = 0
    rng_seed: int | None = None

    @property
    def leg(self):
        return self.method.startswith("LEG-")

    @property
    def exact(self):
        return Task("Exact-ILP", self.radius, self.budget)

    def group(self, name):
        return name, self.method, self.radius, self.budget, self.alpha, self.beta


def configuration(mode, profile, num_runs, iterations, base_seed, model, interval, *,
                  authorization_id=None, dispatch_limit=None, timeout_ms=None,
                  max_output_tokens=None, failure_limit=None):
    require(mode in ("live", "simulation", "scripted") and profile in ("full", "rehearsal", "demo"))
    require(type(num_runs) is type(iterations) is int and num_runs > 0 and iterations > 0)
    control = dict(authorization_id=authorization_id, dispatch_limit=dispatch_limit,
                   timeout_ms=timeout_ms, max_output_tokens=max_output_tokens,
                   failure_limit=failure_limit)
    if mode == "live":
        require(isinstance(authorization_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", authorization_id),
                "A unique nonsecret live authorization ID is required")
        for key, value in control.items():
            if key != "authorization_id":
                require(type(value) is int and value > 0, f"Explicit positive integer required for {key}")
        if profile == "full":
            require(num_runs == 10 and iterations == 5, "Live final protocol requires ten runs and five iterations")
        require(profile != "rehearsal" and isinstance(model, str)
                and re.fullmatch(r"gemini-[a-zA-Z0-9.\-]+", model), "Specify a Gemini model")
        require(type(interval) in (float, int) and math.isfinite(interval) and interval >= 0)
    else:
        require(model is None and all(v is None for v in control.values()),
                "Offline runs cannot claim a provider or live authorization")
    if mode == "simulation":
        require(type(base_seed) is int)
    return dict(**control, mode=mode, profile=profile, num_runs=num_runs, iterations=iterations,
                base_seed=base_seed if mode == "simulation" else None, model=model,
                provider={"simulation": "local-simulator", "live": "google-genai",
                          "scripted": "local-fixed-fixture-v1"}[mode],
                temperature=.7 if mode == "live" else None,
                min_interval_sec=interval if mode == "live" else 0.,
                max_attempts=6 if mode == "live" else 3, sdk_attempts=1 if mode == "live" else None)


def schedule(config):
    """Return figure memberships. The same task in two groups runs only once."""
    rows = []

    def baselines(group, radius, budget):
        for name in ("Exact-ILP", "Greedy", "Equity-ILP"):
            rows.append((group, Task(name, radius, budget)))

    def leg(group, radius, budget, alpha, name="LEG-Verbal"):
        for i in range(config["num_runs"]):
            seed = config["base_seed"] + i if config["mode"] == "simulation" else None
            rows.append((group, Task(name, radius, budget, alpha, 1., i+1, seed)))

    profile = config["profile"]
    if profile == "demo":
        baselines("demo", 15., 15)
        leg("demo", 15., 15, 0.)
        return rows
    b = 2 if profile == "rehearsal" else 15
    baselines("exp1_feedback", 15., b)
    leg("exp1_feedback", 15., b, 0.)
    leg("exp1_feedback", 15., b, 0., "LEG-Quantitative")
    for alpha in ((0.,) if b == 2 else (0., .25, .5, .75)):
        leg("exp2_alpha", 15., b, alpha)
    rows.append(("exp2_alpha", Task("Greedy", 15., b)))
    if profile == "full":
        for budget in (10, 15, 20):
            baselines("exp3_budget", 15., budget)
            leg("exp3_budget", 15., budget, .5)
        for radius in (8., 15., 25.):
            baselines("exp4_radius", radius, 15)
            leg("exp4_radius", radius, 15, .5)
    return rows


# S5A scientific protocol. A provider authorization is separate from this digest.
FINAL_SCHEDULE = "a6dffdc909947aeffcca9bd2d3ab8f6f72fe4a66ba9eb38c1be9f35e11293cc4"
FINAL_ADVICE = "bc6c60c5543acb4799704b06a87a8fbc5426a140cc46c2db5b5864053b9be96e"


def verify_final_plan(plan, config):
    require(config["profile"] == "full" and config["iterations"] == 5 and config["num_runs"] == 10
            and digest([[group, asdict(task)] for group, task in plan]) == FINAL_SCHEDULE,
            "Schedule differs from frozen S5 protocol")
    tasks = set(task for _, task in plan)
    stochastic = [t for t in tasks if t.leg]
    groups = {t.group("") for t in stochastic}
    for group in groups:
        require({t.replicate for t in stochastic if t.group("") == group} == set(range(1, 11)))
    calls = sum(config["iterations"] * (2 if t.method == "LEG-Verbal" else 1) for t in stochastic)
    require((len(groups), len(stochastic), len(tasks), calls, len(plan)) == (9, 90, 105, 850, 142))
    return dict(stochastic_configurations=len(groups), repetitions=config["num_runs"],
                iterations=config["iterations"], deterministic=len(tasks)-len(stochastic),
                stochastic=len(stochastic), executions=len(tasks), nominal_requests=calls, rows=len(plan))


def execution_ids(manifest, tasks):
    protocol = digest(manifest)
    return {task: digest([protocol, asdict(task)]) for task in tasks}


def _hex(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def _fields(event, expected):
    require(set(event) == {"kind", "execution_id", "timestamp", *expected}, "Unexpected event fields")


def _check_calls(events, config, task, result):
    require(len(events) % 2 == 0, "Uncertain request")
    if not task.leg:
        require(not events)
        return
    operations = ["proposal", "feedback"] if task.method == "LEG-Verbal" else ["proposal"]
    expected = [(i, op) for i in range(1, config["iterations"]+1) for op in operations]
    step, attempt = 0, 1
    for pos in range(0, len(events), 2):
        request, response = events[pos:pos+2]
        require(step < len(expected) and request["kind"] == "request" and response["kind"] == "response")
        iteration, operation = expected[step]
        fields = {"iteration", "operation", "attempt"}
        _fields(request, fields | {"prompt_sha256"})
        require(_hex(request["prompt_sha256"]))
        for event in (request, response):
            require(canonical([event[k] for k in ("iteration", "operation", "attempt")])
                    == canonical([iteration, operation, attempt]))
        outcome = response["outcome"]
        fields.add("outcome")
        if outcome in ("ok", "empty", "malformed"):
            fields.add("response_sha256")
            require(_hex(response["response_sha256"]))
            if config["mode"] == "live":
                fields.update(("usage", "model_revision", "response_id_sha256"))
                rev, usage, rid = (response[k] for k in ("model_revision", "usage", "response_id_sha256"))
                require(rev is None or re.fullmatch(r"gemini-[a-zA-Z0-9.\-]+", rev))
                require(rid is None or _hex(rid))
                require(usage is None or (isinstance(usage, dict) and usage.keys() <= {
                    "prompt_token_count", "candidates_token_count", "total_token_count",
                    "cached_content_token_count", "thoughts_token_count"
                } and all(type(v) is int and v >= 0 for v in usage.values())))
            if outcome == "ok" and operation == "proposal":
                fields.add("proposal")
                if result.validation_passed:
                    row = result.iterations_history[iteration]
                    require(canonical(response["proposal"]) == canonical(row["proposed_allocation"]))
        _fields(response, fields)
        if outcome == "rate_limit":
            require(attempt < config["max_attempts"] and
                    (pos+2 < len(events) or (config["mode"] == "live" and not result.validation_passed)))
            attempt += 1
        elif outcome == "ok":
            step += 1
            attempt = 1
        else:
            require(outcome in ("exhausted", "empty", "malformed", "uncertain")
                    and pos+2 == len(events) and result.validation_passed is False)
            require(outcome != "exhausted" or attempt == config["max_attempts"])
    if result.validation_passed:
        require(step == len(expected), "Missing request evidence")


def _duration(x):
    return type(x) in (float, int) and math.isfinite(x) and x >= 0


def restore(events, task, key, inst, config, reference):
    """Check canonical types and recompute all numerical claims before accepting a hit."""
    try:
        start, final = events[0], events[-1]
        require(start["kind"] == "start" and final["kind"] == "finish")
        _fields(start, {"task"})
        _fields(final, {"result", "state", "validation_sec", "reference_sha256"})
        require(canonical(start["task"]) == canonical(asdict(task)))
        for event in events:
            require(event["execution_id"] == key and datetime.fromisoformat(event["timestamp"]).tzinfo)
        require(_duration(final["validation_sec"]))
        require(final["reference_sha256"] == (digest(asdict(reference)) if reference else None),
                "Reference changed")
        raw = final["result"]
        fields = dict(raw)
        if fields["solver"] is not None:
            fields["solver"] = SolverEvidence(**fields["solver"])
        res = AllocationResult(**fields)
        require(res.method == task.method and _duration(res.runtime_sec))
        require(type(res.validation_passed) is bool and
                final["state"] == ("success" if res.validation_passed else "failed"))
        require(type(res.params["budget"]) is int and res.params["budget"] == task.budget)
        if res.params.get("worker_failed") is True:
            require(res.validation_passed is False and isinstance(res.validation_errors, list)
                    and res.validation_errors and all(isinstance(x, str) and x for x in res.validation_errors))
            placeholder = AllocationResult(task.method, [], {}, 0., 0., 0., {}, 0., res.runtime_sec,
                params=dict(budget=task.budget, iterations=config["iterations"] if task.leg else None,
                            worker_failed=True), validation_passed=False, validation_errors=res.validation_errors)
            require(canonical(raw) == canonical(asdict(placeholder)))
        else:
            params = dict(budget=task.budget, effective_budget=min(task.budget, inst.num_localities))
            notes = ""
            if task.method.endswith("ILP"):
                params.update(solver="HiGHS-MILP", time_limit_sec=30.)
                if task.method == "Equity-ILP":
                    params.update(elderly_boost=3., periphery_boost=2., min_one_per_district=False)
                require(res.solver.time_limit_sec == 30 and res.solver.state in
                        ("certified_optimal", "timed_out", "failed", "infeasible", "feasible_uncertified"))
                notes = res.solver.message
            else:
                params.update(alpha=task.alpha, beta=task.beta)
            if task.leg:
                backend = {"live": f"gemini:{config['model']}", "simulation": "simulated_offline",
                           "scripted": "scripted_offline"}[config["mode"]]
                params.update(llm_backend=backend, iterations=config["iterations"],
                              feedback_mode=task.method[4:].lower(), use_beta1_heuristic=False)
                common = {"iteration", "selected_indices", "district_allocation", "coverage",
                          "coverage_pct", "advice_alignment", "equity_gini", "delta_f", "feedback_summary"}
                changes = {"proposed_allocation", "desired_allocation", "repair_notes", "delta_h"}
                repairs = []
                for index, row in enumerate(res.iterations_history):
                    require(set(row) == (common | changes if index else common))
                    if index:
                        require(_hex(row["feedback_summary"]), "Missing feedback digest")
                        repairs.extend(row["repair_notes"])
                    else:
                        require(row["feedback_summary"] == "Initial Greedy baseline S_0")
                notes = "; ".join(repairs[:5]) if repairs else "Clean execution"
            require(canonical(params) == canonical(res.params) and res.notes == notes)
            was_valid = res.validation_passed
            if not was_valid:
                require(res.solver is not None and res.solver.state != "certified_optimal")
                res = AllocationResult(**dict(fields, validation_passed=True, validation_errors=[]))
            valid, _ = validate_allocation(inst, res, task.budget, reference, task.alpha, task.beta)
            require(valid is was_valid, "Invalid solution")
            require(canonical(raw) == canonical(asdict(res)), "Stale metrics or certification")
        _check_calls(events[1:-1], config, task, res)
        return res
    except (AttributeError, ArithmeticError, IndexError, KeyError, TypeError) as exc:
        raise ValueError("Malformed checkpoint") from exc
