"""S5B experiment schedule, execution identity and strict terminal-record checks."""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime

from src.models import AllocationResult, SolverEvidence
from src.run_store import canonical, digest, require, sha
from src.validator import validate_allocation


# (method, radius, budget, alpha). The position fixes the seed range, so never reorder.
CONFIGURATIONS = (
    ("LEG-Verbal", 15., 15, 0.), ("LEG-Quantitative", 15., 15, 0.), ("LEG-Verbal", 15., 15, .25),
    ("LEG-Verbal", 15., 15, .5), ("LEG-Verbal", 15., 15, .75), ("LEG-Verbal", 15., 10, .5),
    ("LEG-Verbal", 15., 20, .5), ("LEG-Verbal", 8., 15, .5), ("LEG-Verbal", 25., 15, .5))
PILOT = (("LEG-Verbal", 15., 15, 0.), ("LEG-Quantitative", 15., 15, 0.), ("LEG-Verbal", 15., 20, .5))
REPLACEMENTS = 3
MIN_INTERVAL = 5.
RETRYABLE = {"rate_limit", "server_error"}
MODEL_FAILURES = {"empty", "malformed", "truncated"}
TECHNICAL_FAILURES = {"exhausted", "daily_quota", "timeout", "connection", "interrupted",
                      "auth", "invalid_request", "uncertain"}


def live_seed(profile, method, radius, budget, alpha, replicate):
    """One preassigned value per configuration and replicate. Pilot and demo never share final seeds."""
    base, table = {"full": (0, CONFIGURATIONS), "pilot": (90, PILOT),
                   "demo": (95, PILOT[:1])}[profile]
    return 1000 * (base + 1 + table.index((method, radius, budget, alpha))) + replicate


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
                  max_output_tokens=None, failure_limit=None, daily_limit=None):
    require(mode in ("live", "simulation", "scripted")
            and profile in ("full", "rehearsal", "demo", "pilot"))
    require(type(num_runs) is type(iterations) is int and num_runs > 0 and iterations > 0)
    control = dict(authorization_id=authorization_id, dispatch_limit=dispatch_limit,
                   timeout_ms=timeout_ms, max_output_tokens=max_output_tokens,
                   failure_limit=failure_limit, daily_limit=daily_limit)
    if mode == "live":
        require(isinstance(authorization_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", authorization_id),
                "A unique nonsecret live authorization ID is required")
        for key, value in control.items():
            if key != "authorization_id":
                require(type(value) is int and value > 0, f"Explicit positive integer required for {key}")
        if profile == "full":
            require(num_runs == 10 and iterations == 5, "Live final protocol requires ten runs and five iterations")
        if profile == "pilot":
            require(num_runs == 1 and iterations == 5, "The pilot has one run per configuration and five iterations")
        require(profile != "rehearsal" and isinstance(model, str)
                and re.fullmatch(r"gemini-[a-zA-Z0-9.\-]+", model), "Specify a Gemini model")
        require(type(interval) in (float, int) and math.isfinite(interval) and interval >= MIN_INTERVAL,
                "Live requests need at least five seconds between them")
    else:
        require(profile != "pilot" and model is None and all(v is None for v in control.values()),
                "Offline runs cannot claim a provider or live authorization")
    if mode == "simulation":
        require(type(base_seed) is int)
    return dict(**control, mode=mode, profile=profile, num_runs=num_runs, iterations=iterations,
                base_seed=base_seed if mode == "simulation" else None, model=model,
                provider={"simulation": "local-simulator", "live": "google-genai",
                          "scripted": "local-fixed-fixture-v1"}[mode],
                # The approved model ignores temperature, so none is sent or claimed.
                temperature=None, thinking_level="MINIMAL" if mode == "live" else None,
                max_replacements=REPLACEMENTS if mode == "live" and profile == "full" else 0,
                min_interval_sec=interval if mode == "live" else 0.,
                max_attempts=6 if mode == "live" else 3, sdk_attempts=1 if mode == "live" else None)


def _seed(config, method, radius, budget, alpha, replicate):
    if config["mode"] == "simulation":
        return config["base_seed"] + replicate - 1
    if config["mode"] == "live":
        return live_seed(config["profile"], method, radius, budget, alpha, replicate)
    return None


def _memberships(config, replicates, baselines=True):
    """Return figure memberships. The same task in two groups runs only once."""
    rows = []

    def base(group, radius, budget):
        if baselines:
            for name in ("Exact-ILP", "Greedy", "Equity-ILP"):
                rows.append((group, Task(name, radius, budget)))

    def leg(group, radius, budget, alpha, name="LEG-Verbal"):
        for i in replicates:
            rows.append((group, Task(name, radius, budget, alpha, 1., i,
                                     _seed(config, name, radius, budget, alpha, i))))

    profile = config["profile"]
    if profile == "demo":
        base("demo", 15., 15)
        leg("demo", 15., 15, 0.)
        return rows
    if profile == "pilot":
        for radius, budget in dict.fromkeys((r, b) for _, r, b, _ in PILOT):
            base("pilot", radius, budget)
        for name, radius, budget, alpha in PILOT:
            leg("pilot", radius, budget, alpha, name)
        return rows
    b = 2 if profile == "rehearsal" else 15
    base("exp1_feedback", 15., b)
    leg("exp1_feedback", 15., b, 0.)
    leg("exp1_feedback", 15., b, 0., "LEG-Quantitative")
    for alpha in ((0.,) if b == 2 else (0., .25, .5, .75)):
        leg("exp2_alpha", 15., b, alpha)
    if baselines:
        rows.append(("exp2_alpha", Task("Greedy", 15., b)))
    if profile == "full":
        for budget in (10, 15, 20):
            base("exp3_budget", 15., budget)
            leg("exp3_budget", 15., budget, .5)
        for radius in (8., 15., 25.):
            base("exp4_radius", radius, 15)
            leg("exp4_radius", radius, 15, .5)
    return rows


def schedule(config):
    return _memberships(config, range(1, config["num_runs"]+1))


def replacements(config):
    """Conditional memberships. An ID runs only when lower IDs leave too few valid runs."""
    first = config["num_runs"] + 1
    return _memberships(config, range(first, first+config["max_replacements"]), baselines=False)


def execution_order(tasks):
    """Exact references, other baselines, then every configuration once per replicate."""
    return sorted(dict.fromkeys(tasks), key=lambda t: (t != t.exact, t.leg, t.replicate))


def replacement_needed(spare, done, kinds, num_runs):
    """Decide from validity and failure class of lower IDs only. Scores are never consulted."""
    lower = [t for t in done if t.leg and t.group("") == spare.group("") and t.replicate < spare.replicate]
    return (len(lower) == spare.replicate-1
            and sum(done[t].validation_passed for t in lower) < num_runs
            and all(kinds[t] is None or kinds[t] in TECHNICAL_FAILURES | MODEL_FAILURES for t in lower))


def next_task(order, spares, done, kinds, num_runs):
    for task in order:
        if task not in done:
            return task
    return next((s for s in spares if s not in done and replacement_needed(s, done, kinds, num_runs)), None)


def nominal_requests(task, iterations):
    return iterations * (2 if task.method == "LEG-Verbal" else 1) if task.leg else 0


def plan_digest(plan, config):
    """Memberships, conditional replacements with all seeds, and the execution order."""
    spare = replacements(config)
    def rows(members):
        return [[group, asdict(task)] for group, task in members]
    return digest(dict(memberships=rows(plan), replacements=rows(spare),
                       order=[asdict(t) for t in execution_order(t for _, t in plan)],
                       replacement_order=[asdict(t) for t in execution_order(t for _, t in spare)]))


# The approved S5A record keeps its own identity. No live run was ever made with it.
S5A_SCHEDULE = "a6dffdc909947aeffcca9bd2d3ab8f6f72fe4a66ba9eb38c1be9f35e11293cc4"
S5A_ADVICE = "bc6c60c5543acb4799704b06a87a8fbc5426a140cc46c2db5b5864053b9be96e"

# S5B scientific protocol. A provider authorization is separate from this digest.
FINAL_SCHEDULE = "16e1240994be9d1cdb602d1fae2512e8aeb6cf7ec6e5289794570c46e5c41e36"
FINAL_ADVICE = "9e3e003c9f3fadf0b759064ea9b66075adf82d5a46494324d3f07097b992cd16"
FINAL_MODEL = "gemini-3.5-flash-lite"
FINAL_LIMITS = dict(dispatch_limit=1300, failure_limit=10, max_output_tokens=4096)
FINAL_DAILY_LIMIT = 450
FINAL_CONFIG = dict(mode="live", profile="full", num_runs=10, iterations=5, base_seed=None,
                    max_replacements=REPLACEMENTS)


def verify_final_plan(plan, config):
    require(all(config[k] == v for k, v in FINAL_CONFIG.items())
            and plan_digest(plan, config) == FINAL_SCHEDULE,
            "Schedule differs from frozen S5 protocol")
    tasks = set(task for _, task in plan)
    stochastic = [t for t in tasks if t.leg]
    groups = {t.group("") for t in stochastic}
    for group in groups:
        require({t.replicate for t in stochastic if t.group("") == group} == set(range(1, 11)))
    spare = {t for _, t in replacements(config)}
    seeds = {t.rng_seed for t in spare | set(stochastic)}
    require(len(spare) == 27 and len(seeds) == 117 and None not in seeds, "Seeds must be distinct")
    calls = sum(nominal_requests(t, config["iterations"]) for t in stochastic)
    require((len(groups), len(stochastic), len(tasks), calls, len(plan)) == (9, 90, 105, 850, 142))
    return dict(stochastic_configurations=len(groups), repetitions=config["num_runs"],
                iterations=config["iterations"], deterministic=len(tasks)-len(stochastic),
                stochastic=len(stochastic), executions=len(tasks), nominal_requests=calls, rows=len(plan),
                conditional_replacements=len(spare))


def verify_live_limits(config):
    """The approved model for every live run, and the limits for the final run and the pilot."""
    require(config["model"] == FINAL_MODEL, "Unapproved model")
    if config["profile"] not in ("full", "pilot"):
        return
    require(config["max_output_tokens"] == FINAL_LIMITS["max_output_tokens"]
            and config["daily_limit"] <= FINAL_DAILY_LIMIT, "Unapproved output or daily limit")
    if config["profile"] == "full":
        require(all(config[k] == v for k, v in FINAL_LIMITS.items()), "Unapproved dispatch or failure limit")
    else:
        require(config["dispatch_limit"] <= 100, "The pilot allows at most 100 dispatches")


def execution_ids(manifest, tasks):
    protocol = digest(manifest)
    return {task: digest([protocol, asdict(task)]) for task in tasks}


def _hex(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def _fields(event, expected):
    require(set(event) == {"kind", "execution_id", "timestamp", *expected}, "Unexpected event fields")


def failure_kind(task, events, passed):
    """Classify one terminal record from its last provider outcome."""
    if passed:
        return None
    if not task.leg:
        return "baseline"
    responses = [e for e in events if e["kind"] == "response"]
    outcome = responses[-1]["outcome"] if responses else None
    return outcome if outcome in TECHNICAL_FAILURES | MODEL_FAILURES else "internal"


def _check_text(response):
    """Saved provider text must match the digest taken when it arrived."""
    text = response["text"]
    require(_hex(response["response_sha256"]) and type(response["text_withheld"]) is bool)
    if response["text_withheld"]:
        require(text is None, "Withheld text must stay out of the evidence")
    else:
        require(isinstance(text, str) and sha(text.encode()) == response["response_sha256"],
                "Saved provider text differs from its digest")


def _check_calls(events, config, task, result):
    require(len(events) % 2 == 0, "Uncertain request")
    if not task.leg:
        require(not events)
        return
    operations = ["proposal", "feedback"] if task.method == "LEG-Verbal" else ["proposal"]
    expected = [(i, op) for i in range(1, config["iterations"]+1) for op in operations]
    step, attempt, waited = 0, 1, 0.
    for pos in range(0, len(events), 2):
        request, response = events[pos:pos+2]
        require(step < len(expected) and request["kind"] == "request" and response["kind"] == "response")
        iteration, operation = expected[step]
        fields = {"iteration", "operation", "attempt"}
        _fields(request, fields | {"prompt_sha256", "seed", "waited_sec"})
        require(_hex(request["prompt_sha256"]) and _duration(request["waited_sec"]))
        require(canonical(request["seed"]) == canonical(task.rng_seed), "Request seed differs from the plan")
        waited += request["waited_sec"]
        for event in (request, response):
            require(canonical([event[k] for k in ("iteration", "operation", "attempt")])
                    == canonical([iteration, operation, attempt]))
        outcome = response["outcome"]
        fields.add("outcome")
        if outcome == "ok" or outcome in MODEL_FAILURES:
            fields |= {"response_sha256", "text", "text_withheld"}
            _check_text(response)
            if config["mode"] == "live":
                fields.update(("usage", "model_revision", "response_id_sha256", "finish_reason"))
                rev, usage, rid, finish = (response[k] for k in (
                    "model_revision", "usage", "response_id_sha256", "finish_reason"))
                require(rev is None or re.fullmatch(r"gemini-[a-zA-Z0-9.\-]+", rev))
                require(rid is None or _hex(rid))
                require(finish is None or re.fullmatch(r"[A-Z_]{1,40}", finish))
                require((outcome == "truncated") == (finish == "MAX_TOKENS"), "Undisclosed truncation")
                require(usage is None or (isinstance(usage, dict) and usage.keys() <= {
                    "prompt_token_count", "candidates_token_count", "total_token_count",
                    "cached_content_token_count", "thoughts_token_count"
                } and all(type(v) is int and v >= 0 for v in usage.values())))
            if outcome == "ok" and operation == "proposal":
                fields.add("proposal")
                if result.validation_passed:
                    row = result.iterations_history[iteration]
                    require(canonical(response["proposal"]) == canonical(row["proposed_allocation"]))
            if outcome == "ok" and operation == "feedback" and result.validation_passed:
                require(result.iterations_history[iteration]["feedback_summary"]
                        == response["response_sha256"], "Feedback differs from its response")
        elif outcome != "interrupted":
            fields |= {"code", "quota", "cause"}
            require(response["quota"] in (None, "minute", "day", "unspecified"))
            require(response["code"] is None or type(response["code"]) is int)
            require(isinstance(response["cause"], str))
        _fields(response, fields)
        if outcome in RETRYABLE:
            require(attempt < config["max_attempts"] and
                    (pos+2 < len(events) or (config["mode"] == "live" and not result.validation_passed)))
            attempt += 1
        elif outcome == "ok":
            step += 1
            attempt = 1
        else:
            require(outcome in TECHNICAL_FAILURES | MODEL_FAILURES
                    and pos+2 == len(events) and result.validation_passed is False)
            require(outcome != "exhausted" or attempt == config["max_attempts"])
    require(waited <= result.runtime_sec + 1e-6, "Recorded waiting exceeds runtime")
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
        _fields(final, {"result", "state", "validation_sec", "reference_sha256", "failure"})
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
        kind = failure_kind(task, events, res.validation_passed)
        require(final["failure"] == kind or (final["failure"] == "interrupted" and kind == "internal"),
                "Changed failure class")
        return res
    except (AttributeError, ArithmeticError, IndexError, KeyError, TypeError) as exc:
        raise ValueError("Malformed checkpoint") from exc
