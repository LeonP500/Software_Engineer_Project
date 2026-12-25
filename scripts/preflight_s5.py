"""Deterministic S5A checks only. Print JSON evidence, never create a provider."""
from dataclasses import asdict
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import experiment_protocol as protocol
from src.run_store import frozen_inputs, require
from src.solvers.greedy import run_greedy
from src.solvers.ilp import run_exact_ilp, run_equity_weighted_ilp
from src.validator import validate_allocation


def uncovered_certificate(inst, budget, weights):
    """Independent binary minimization of uncovered demand with at most b sites."""
    n = len(weights)
    rows, cols = [], []
    for site, covered in enumerate(inst.coverage_sets):
        for demand in covered:
            rows.append(demand)
            cols.append(site)
    # For each demand point, uncovered_i + sum of covering site decisions >= 1.
    rows.extend(range(n))
    cols.extend(range(n, 2*n))
    rows.extend([n]*n)
    cols.extend(range(n))
    A = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n+1, 2*n)).tocsc()
    cost = np.r_[np.zeros(n), weights]
    result = milp(cost, integrality=np.ones(2*n), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(A, np.r_[np.ones(n), 0], np.r_[np.full(n, np.inf), budget]),
                  options={"mip_rel_gap": 0., "time_limit": 30.})
    require(result.status == 0 and result.success and result.mip_gap == 0, "Uncertified cross-check")
    x = np.rint(result.x)
    require(np.max(np.abs(result.x-x)) <= 1e-6 and np.all((x == 0) | (x == 1))
            and np.all((A @ x)[:n] >= 1) and x[:n].sum() <= budget)
    uncovered = int(cost @ x)
    require(abs(result.fun-uncovered) <= 1e-6 and abs(result.mip_dual_bound-uncovered) <= 1e-6)
    return dict(uncovered=uncovered, dual_bound=float(result.mip_dual_bound),
                optimum=sum(weights)-uncovered, status=int(result.status), gap=float(result.mip_gap))


def check_case(inst, budget, results):
    exact = results["Exact-ILP"]
    evidence = {}
    for method in ("Exact-ILP", "Equity-ILP", "Greedy"):
        res = results[method]
        reference = None if method == "Exact-ILP" else exact
        require(res.method == method and validate_allocation(inst, res, budget, reference)[0],
                f"{method} validation failed")
        require(res.optimum == exact.coverage and res.reference_problem_id == exact.solver.problem_id)
        sites = res.selected_indices
        covered = set().union(*(inst.coverage_sets[j] for j in sites))
        population = [loc.population for loc in inst.localities]
        require(sum(population[i] for i in covered) == res.coverage)
        row = dict(coverage=int(res.coverage), site_ids=[inst.localities[j].locality_id for j in sites],
                   reference_problem_id=res.reference_problem_id)
        if method == "Greedy":
            available = set(range(len(population)))
            seen = set()
            for chosen in sites:
                best = max(available, key=lambda j: (sum(population[i] for i in inst.coverage_sets[j]-seen), -j))
                require(chosen == best)
                available.remove(best)
                seen.update(inst.coverage_sets[best])
            require(res.guarantee_status == "passed" and
                    res.coverage >= (1-math.exp(-1))*exact.coverage)
            row["guarantee"] = res.guarantee_status
        else:
            weights = population
            if method == "Equity-ILP":
                require(res.params["min_one_per_district"] is False)
                weights = [(p+2*loc.elderly_65plus)*(2 if loc.district in {"North","South"} else 1)
                           for p, loc in zip(population, inst.localities)]
            certificate = uncovered_certificate(inst, budget, weights)
            actual = sum(weights[i] for i in covered)
            require(certificate["optimum"] == actual and abs(res.solver.objective-actual) <= 1e-6)
            row.update(primary=asdict(res.solver), independent=certificate)
        evidence[method] = row
    return evidence


def preflight():
    config = protocol.configuration("scripted", "full", 10, 5, None, None, 0)
    plan = protocol.schedule(config)
    counts = protocol.verify_final_plan(plan, config)
    problems = sorted({(t.radius, t.budget) for _, t in plan})
    instances, inputs = frozen_inputs({r for r, _ in problems})
    require(inputs["advice_file_sha256"] == protocol.FINAL_ADVICE and len(problems) == 5)
    cases = []
    for radius, budget in problems:
        inst = instances[radius]
        exact = run_exact_ilp(inst, budget)
        greedy = run_greedy(inst, budget, opt_coverage=exact)
        equity = run_equity_weighted_ilp(inst, budget, opt_coverage=exact)
        results = check_case(inst, budget, {r.method: r for r in (exact, greedy, equity)})
        cases.append(dict(radius_km=radius, budget=budget, results=results))
    return dict(stage="S5A offline verification only", schedule_sha256=protocol.FINAL_SCHEDULE,
                counts=counts, dataset_sha256=inputs["dataset_sha256"], graphs=inputs["graphs"],
                advice_sha256=inputs["advice_file_sha256"], solver=inputs["solver"],
                environment=inputs["environment"], cases=cases)


if __name__ == "__main__":
    print(json.dumps(preflight(), ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))
