"""Independent checks on the static coverage problem. No solver or evaluator metrics trusted."""
from __future__ import annotations

import hashlib
import json
import math
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from functools import wraps
from time import perf_counter
from fractions import Fraction
from itertools import combinations
from numbers import Real

from src.models import AllocationResult, ProblemInstance, SolverEvidence


def problem_id(instance, budget, method, params):
    """Bind the certificate to the effective cardinality and ordered demand/site graph."""
    sites = [(loc.locality_id, loc.district, loc.population, loc.elderly_65plus,
              float(instance.weights[i]), sorted(instance.coverage_sets[i]))
             for i, loc in enumerate(instance.localities)]
    policy = [params.get(k) for k in ("min_one_per_district", "periphery_boost", "elderly_boost")]
    model = [method, policy, budget, sites]
    return hashlib.sha256(json.dumps(model, allow_nan=False).encode()).hexdigest()


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _number(x):
    return isinstance(x, Real) and not isinstance(x, bool) and math.isfinite(x)


def _match(value, expected, name, tolerance=1e-9):
    _require(_number(value) and abs(value - expected) <= tolerance, f"Inconsistent {name}")


def _advice(rule, p, h, b, elderly):
    """Independent specification of the eight bounded auxiliary scores."""
    if not b:
        return 0.
    def minimum(actual, target):
        return 1. if target <= 0 else min(1., actual / target)

    def maximum(actual, target, scale):
        return max(0., 1 - max(0, actual - target) / scale)

    if rule == "min_facilities":
        return minimum(h.get(p["district"], 0), p["min_count"])
    if rule == "max_facilities":
        cap = p["max_count"]
        return maximum(h.get(p["district"], 0), cap, max(1, b - cap))
    if rule in ("min_group_share", "max_group_share"):
        share = sum(h.get(d, 0) for d in p["districts"]) / b
        if rule == "min_group_share":
            return minimum(share, p["min_share"])
        cap = p["max_share"]
        return maximum(share, cap, max(1e-6, 1 - cap))
    if rule == "compare_districts":
        margin = p.get("margin", 1)
        diff = h.get(p["higher_district"], 0) - h.get(p["lower_district"], 0)
        return maximum(margin, diff, max(1, margin + max(2, b / 4)))
    if rule == "proportional_to_elderly":
        total = sum(elderly.values())
        return max(0., 1 - sum(abs(h[d]/b - elderly[d]/total) for d in h)/2) if total else 1.
    values = [h.get(d, 0) for d in p.get("districts", h)]
    if rule == "min_every_district":
        return sum(minimum(x, p.get("min_each", 1)) for x in values)/len(values) if values else 1.
    if rule == "max_disparity":
        cap = p["max_gap"]
        return maximum(max(values)-min(values), cap, max(1, b-cap)) if values else 1.
    raise ValueError("Unknown advice rule")


def _selection(instance, sites, b):
    _require(isinstance(sites, list) and all(type(i) is int and 0 <= i < instance.num_localities
                                             for i in sites), "Invalid selected indices")
    issues = []
    if len(sites) != b:
        issues.append("Budget exceeded" if len(sites) > b else "Budget underfilled")
    if len(set(sites)) != len(sites):
        issues.append("Duplicate selected sites")
    _require(not issues, ", ".join(issues))
    return set().union(*(instance.coverage_sets[i] for i in sites))


def recompute_metrics(instance, sites, b):
    """Return full precision metrics, including counts derived only from selected sites."""
    covered = _selection(instance, sites, b)
    h = dict.fromkeys(instance.districts, 0)
    for i in sites:
        h[instance.localities[i].district] += 1
    population, reached, elderly = (dict.fromkeys(h, 0) for _ in range(3))
    for i, loc in enumerate(instance.localities):
        population[loc.district] += loc.population
        elderly[loc.district] += loc.elderly_65plus
        if i in covered:
            reached[loc.district] += loc.population
    rates = [reached[d]/p if p else 0. for d, p in population.items()]
    pair_sum = sum(abs(x-y) for x, y in combinations(rates, 2))
    gini = pair_sum / (len(rates)*sum(rates)) if sum(rates) else 0.
    scores = {}
    for item in instance.advice_items:
        key = item.advice_id
        _require(isinstance(key, str) and key.strip() and key not in scores, "Invalid advice ID")
        scores[key] = round(_advice(item.rule_type, item.params, h, b, elderly), 6)
    coverage = math.fsum(instance.weights[i] for i in covered)
    total = math.fsum(instance.weights)
    return dict(district_allocation=h, coverage=coverage, coverage_pct=100*coverage/total if total else 0.,
                advice_alignment=sum(scores.values())/len(scores) if scores else 1.,
                advice_breakdown=scores, equity_gini=gini)


def _counts(actual, expected, label):
    _require(isinstance(actual, dict) and actual == expected
             and all(type(x) is int for x in actual.values()), f"Inconsistent {label}")


def _metrics(instance, row, b, final=False):
    expected = recompute_metrics(instance, row["selected_indices"], b)
    _counts(row["district_allocation"], expected["district_allocation"], "district allocation")
    _match(row["coverage"], expected["coverage"], "coverage", 0)
    for name, limit in (("coverage_pct", 100), ("advice_alignment", 1), ("equity_gini", 1)):
        _match(row[name], expected[name], name)
        _require(0 <= row[name] <= limit, f"Invalid {name}")
    if final:
        scores = row["advice_breakdown"]
        _require(isinstance(scores, dict) and scores.keys() == expected["advice_breakdown"].keys(),
                 "Inconsistent advice keys")
        for key, score in scores.items():
            _match(score, expected["advice_breakdown"][key], key, 0)
    return expected


def _replay(instance, sites, alpha=1, beta=1, target=None):
    """Check every maximizer and threshold by set difference, independent of BLAS."""
    quota = dict(target or {})
    covered = set()
    weights = instance.weights.tolist()
    k = math.ceil(Fraction(str(alpha))*len(sites))
    threshold = Fraction(str(beta))
    remaining = dict.fromkeys(range(instance.num_localities))
    for step, site in enumerate(sites):
        gains = {i: sum(weights[j] for j in instance.coverage_sets[i] - covered) for i in remaining}
        best = max(gains, key=gains.get)
        guided = max((i for i in remaining if quota.get(instance.localities[i].district, 0)),
                     key=gains.get, default=None)
        if guided is not None and (step >= k or
                Fraction(str(gains[guided])) >= threshold * Fraction(str(gains[best]))):
            best = guided
            quota[instance.localities[best].district] -= 1
        _require(site == best, f"Incorrect greedy choice at step {step + 1}")
        covered.update(instance.coverage_sets[site])
        del remaining[site]


def _history(instance, result, b, alpha, beta):
    from src.solvers.llm_client import repair_district_allocation

    params = result.params
    mode = params["feedback_mode"]
    _require(mode in ("verbal", "quantitative") and result.method == f"LEG-{mode.title()}"
             and params["use_beta1_heuristic"] is False, "Unsupported LEG settings")
    count, history = params["iterations"], result.iterations_history
    _require(type(count) is int and count >= 0 and isinstance(history, list)
             and len(history) == (count if b else 0)+1, "Incomplete history")
    capacities = {d: sum(loc.district == d for loc in instance.localities) for d in instance.districts}
    for t, row in enumerate(history):
        _require(type(row["iteration"]) is int and row["iteration"] == t
                 and isinstance(row["feedback_summary"], str), "Invalid iteration record")
        metrics = _metrics(instance, row, b)
        current = metrics["district_allocation"]
        if t == 0:
            _match(row["delta_f"], 0, "initial delta", 0)
            _require(not {"delta_h", "desired_allocation", "proposed_allocation", "repair_notes"}
                     .intersection(row), "Unexpected initial proposal")
            _replay(instance, row["selected_indices"])
        else:
            raw = row["proposed_allocation"]
            _require(isinstance(raw, dict) and raw.keys() == capacities.keys()
                     and all(type(x) is int for x in raw.values()), "Malformed proposal")
            desired = row["desired_allocation"]
            repaired, notes = repair_district_allocation(
                raw, previous, instance.districts, b, capacities)
            _counts(desired, repaired, "repaired proposal")
            _require(desired.keys() == capacities.keys() and sum(desired.values()) == b
                     and all(0 <= desired[d] <= capacities[d] for d in capacities)
                     and sum(abs(desired[d]-previous[d]) for d in capacities) <= 4
                     and row["repair_notes"] == notes, "Invalid repair or transfer count")
            _counts(row["delta_h"], {d: current[d]-previous[d] for d in current}, "delta_h")
            _match(row["delta_f"], metrics["coverage"] - prior_coverage, "delta_f", 0)
            _replay(instance, row["selected_indices"], alpha, beta, desired)
        previous, prior_coverage = current, metrics["coverage"]
    _require(history[-1]["selected_indices"] == result.selected_indices, "Wrong final iterate")


def _certificate(instance, result, b, metrics):
    evidence, params = result.solver, result.params
    _require(isinstance(evidence, SolverEvidence), "Missing solver evidence")
    _require(evidence.state == "certified_optimal", f"ILP {evidence.state}: {evidence.message}")
    _require(evidence.success is True and evidence.has_incumbent is True
             and (type(evidence.status) is int and evidence.status == 0 if b else evidence.status is None)
             and evidence.problem_id == problem_id(instance, b, result.method, params)
             and params["solver"] == "HiGHS-MILP" and isinstance(evidence.message, str)
             and _number(evidence.time_limit_sec) and evidence.time_limit_sec > 0, "Invalid solver status")
    _match(params["time_limit_sec"], evidence.time_limit_sec, "solver time limit", 0)
    objective = metrics["coverage"]
    if result.method != "Exact-ILP":
        policy = result.method == "Equity-ILP-Min1"
        _require(params["min_one_per_district"] is policy, "Incorrect policy label")
        if policy:
            _require(all(metrics["district_allocation"].values()), "District minimum violated")
        mult, age = params["periphery_boost"], params["elderly_boost"]
        _require(all(_number(x) and x >= 0 for x in (mult, age)), "Invalid policy weights")
        covered = _selection(instance, result.selected_indices, b)
        objective = math.fsum(
            ((loc.population-loc.elderly_65plus) + age*loc.elderly_65plus)
            * (mult if loc.district in ("North", "South") else 1)
            for i, loc in enumerate(instance.localities) if i in covered)
    _match(evidence.objective, objective, "solver objective", 1e-6)
    _match(evidence.dual_bound, objective, "solver dual bound", 1e-6)
    _match(evidence.gap, 0, "solver gap", 0)


def _validate(instance, result, budget, reference, alpha, beta):
    _require(not instance.existing_facilities, "Only unoccupied greenfield sites are supported")
    _require(type(budget) is int and budget >= 0, "Invalid budget")
    b = min(budget, instance.num_localities)
    p = result.params
    for key, value in (("budget", budget), ("effective_budget", b)):
        _require(type(p[key]) is int and p[key] == value, f"Invalid {key}")
    _require(_number(result.runtime_sec) and result.runtime_sec >= 0, "Invalid runtime")
    _require(all(_number(w) and w >= 0 for w in instance.weights)
             and len(instance.weights) == instance.num_localities, "Invalid demand weights")
    metrics = _metrics(instance, vars(result), b, final=True)
    coverage = metrics["coverage"]
    method = result.method
    guided = method in ("LEG-Verbal", "LEG-Quantitative")
    if not guided:
        _require(result.iterations_history == [], "Unexpected history")
    if method != "Equity-ILP-Min1":  # The primary feasible set has only cardinality.
        _require(p.get("min_one_per_district", False) is False, "Unexpected mandatory minimum")
    if method in ("Exact-ILP", "Equity-ILP", "Equity-ILP-Min1"):
        _certificate(instance, result, b, metrics)
        result.guarantee_status = "not_applicable"
        if method == "Exact-ILP":
            result.reference_problem_id = result.solver.problem_id
            result.optimum = coverage
            return
        if method == "Equity-ILP-Min1":
            return
    else:
        _require(result.solver is None and (guided or method == "Greedy"), "Unknown method or status")
        for key, requested in (("alpha", alpha), ("beta", beta)):
            _require(_number(p[key]) and 0 <= p[key] <= 1, f"Invalid {key}")
            if requested is not None:
                _match(requested, p[key], key, 0)
        alpha, beta = p["alpha"], p["beta"]
        if guided:
            _history(instance, result, b, alpha, beta)
        else:
            _require(alpha == beta == 1, "Incorrect Greedy parameters")
            _replay(instance, result.selected_indices)

    if not isinstance(reference, AllocationResult):
        _require(reference is None or (_number(reference) and reference >= 0), "Invalid reference")
        return  # Bare numbers carry no optimality evidence.
    if reference.method != "Exact-ILP":
        return
    checked = replace(reference)
    if not validate_allocation(instance, checked, budget)[0]:
        return
    optimum = checked.optimum
    _require(coverage <= optimum, "Coverage exceeds certified optimum")
    result.reference_problem_id = checked.reference_problem_id
    result.optimum = optimum
    if not (guided or method == "Greedy"):
        return
    if not optimum:
        result.guarantee_status = "zero_optimum"
        return
    k = math.ceil(Fraction(str(alpha))*b)
    finite = (1 - (1 - Fraction(str(beta))/b)**k) * Fraction(str(optimum))
    result.theoretical_bound = -math.expm1(-float(alpha)*float(beta))*optimum
    _require(Fraction(str(coverage)) >= finite and coverage + 1e-9 >= result.theoretical_bound,
             "Theorem 4.1 bound violated")
    result.guarantee_status = "passed"


_timing = ContextVar("validation_timing", default=None)


@contextmanager
def measure_validation():
    """Accumulate outer validation calls per worker, excluding nested reference checks."""
    elapsed = [0.]
    token = _timing.set(elapsed)
    try:
        yield elapsed
    finally:
        _timing.reset(token)


def _timed(function):
    @wraps(function)
    def timed(*args, **kwargs):
        elapsed = _timing.get()
        if elapsed is None:
            return function(*args, **kwargs)
        token = _timing.set(None)
        start = perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            elapsed[0] += perf_counter() - start
            _timing.reset(token)
    return timed


@_timed
def validate_allocation(instance: ProblemInstance, result: AllocationResult, budget: int,
                        opt_coverage: AllocationResult | float | None = None,
                        alpha=None, beta=None) -> tuple[bool, list[str]]:
    """Fail closed. Revalidation never upgrades failed runs or trusts cached derived claims."""
    if not isinstance(result, AllocationResult):
        return False, ["Malformed allocation result"]
    errors = result.validation_errors
    if not isinstance(errors, list) or not all(isinstance(e, str) and e.strip() for e in errors):
        errors = ["Invalid validation errors"]
    else:
        errors = list(errors)
    if result.validation_passed is not True and not errors:
        errors.append("Prior validation failed or malformed")
    result.reference_problem_id = None
    result.optimum = result.theoretical_bound = None
    result.guarantee_status = "unavailable"
    try:
        _validate(instance, result, budget, opt_coverage, alpha, beta)
    except (KeyError, ValueError, TypeError, AttributeError, IndexError, ArithmeticError) as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
    if errors:
        result.reference_problem_id = None
        result.optimum = result.theoretical_bound = None
        result.guarantee_status = "unavailable"
    result.validation_errors = list(dict.fromkeys(errors))
    result.validation_passed = not errors
    return result.validation_passed, result.validation_errors
