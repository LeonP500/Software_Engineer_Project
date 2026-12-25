"""ILP status, primal evidence and independent objectives for S3."""
from dataclasses import replace
from itertools import combinations
from types import SimpleNamespace

import numpy as np
import pytest

from scripts.run_toy_example import build_toy_instance
from src.solvers import ilp
from src.solvers.greedy import run_greedy
from src.solvers.leg import run_leg
from src.solvers.llm_client import SimulatedLLMClient
from src.validator import validate_allocation


def test_equity_weights_and_feasible_sets():
    inst = build_toy_instance()
    inst.localities = [replace(loc, population=100, elderly_65plus=20) for loc in inst.localities]
    inst.weights.fill(100)
    assert list(ilp.equity_weights(inst)) == [280, 280, 140, 140]
    # Make the unique maximum for both objectives put both sites in North.
    inst.localities = [replace(loc, population=p) for loc, p in zip(inst.localities, [200, 150, 100, 80])]
    inst.weights[:] = [200, 150, 100, 80]
    all_sets = list(combinations(range(4), 2))
    mixed = [s for s in all_sets if s[0] < 2 <= s[1]]
    exact = ilp.run_exact_ilp(inst, 2)
    equity = ilp.run_equity_weighted_ilp(inst, 2)
    policy = ilp.run_equity_weighted_ilp(inst, 2, enforce_min_one_per_district=True)
    for r in (exact, equity, run_greedy(inst, 2),
              run_leg(inst, 2, 1, 1, SimulatedLLMClient(), iterations=1)):
        assert r.validation_passed and r.district_allocation == {"North": 2, "Center": 0}
    for result, feasible, weights in [(exact, all_sets, [200, 150, 100, 80]),
                                      (equity, all_sets, [480, 380, 140, 120]),
                                      (policy, mixed, [480, 380, 140, 120])]:
        best = max(sum(weights[i] for i in s) for s in feasible)
        assert result.validation_passed and result.solver.objective == best
        assert result.solver.state == "certified_optimal"
    assert policy.method != equity.method
    assert policy.district_allocation == {"North": 1, "Center": 1}
    assert not validate_allocation(inst, replace(equity, method=policy.method, params=policy.params), 2)[0]
    impossible = ilp.run_equity_weighted_ilp(inst, 1, enforce_min_one_per_district=True)
    assert impossible.solver.state == "infeasible" and not impossible.validation_passed
    inst.districts.append("Empty")
    inst.district_to_indices["Empty"] = []
    impossible = ilp.run_equity_weighted_ilp(inst, 3, enforce_min_one_per_district=True)
    assert impossible.solver.state == "infeasible" and not impossible.validation_passed


@pytest.mark.parametrize("status,incumbent,objective,dual,gap,expected", [
    (0, True, 170, 170, 0, "certified_optimal"),
    (1, True, 170, 171, .01, "timed_out"),
    (1, False, None, None, None, "timed_out"),
    (2, False, None, None, None, "infeasible"),
    (4, False, None, None, None, "failed"),
    (0, True, 170, 171, .01, "feasible_uncertified"),
    (0, True, 170, 170, .001, "feasible_uncertified"),
    (0, True, 170, 171, 0, "feasible_uncertified"),
    (0, True, 170, None, None, "feasible_uncertified"),
    (0, True, 169, 169, 0, "failed"),
    (0, True, float("nan"), 170, 0, "failed"),
])
def test_optimum_certification(monkeypatch, status, incumbent, objective, dual, gap, expected):
    def fake(**kwargs):
        assert kwargs["options"] == {"time_limit": 7, "mip_rel_gap": 0}
        return SimpleNamespace(success=status == 0, status=status,
                               message="Time limit reached" if status == 1 else "test",
                               x=np.array([0, 1, 0, 1]*2) if incumbent else None,
                               fun=-objective if objective is not None else None,
                               mip_dual_bound=-dual if dual is not None else None, mip_gap=gap)
    monkeypatch.setattr(ilp, "milp", fake)
    inst = build_toy_instance()
    result = ilp.run_exact_ilp(inst, 2, time_limit_sec=7)
    evidence = result.solver
    assert evidence.state == expected and evidence.status == status
    assert evidence.time_limit_sec == 7 and result.runtime_sec >= 0
    assert evidence.dual_bound == dual and evidence.gap == gap
    ok = expected == "certified_optimal"
    assert result.validation_passed is ok
    assert validate_allocation(inst, result, 2)[0] is ok
    if expected == "timed_out":
        assert evidence.has_incumbent == incumbent
    other = run_greedy(inst, 2, opt_coverage=result)
    assert other.validation_passed
    assert other.optimum == (170 if ok else None)
    assert other.guarantee_status == ("passed" if ok else "unavailable")


def test_false_certificates_and_zero_objective():
    inst = build_toy_instance()
    exact = ilp.run_exact_ilp(inst, 2)
    assert exact.optimum == 170
    for tamper in ({"objective": 171}, {"dual_bound": 171}, {"gap": 1e-9}, {"status": 1},
                   {"success": False}, {"has_incumbent": False}, {"state": "failed"}):
        bad = replace(exact, solver=replace(exact.solver, **tamper))
        assert not validate_allocation(inst, bad, 2)[0]
        assert run_greedy(inst, 2, opt_coverage=bad).optimum is None
    assert run_greedy(inst, 2, opt_coverage=exact.coverage).optimum is None
    assert run_greedy(inst, 1, opt_coverage=exact).optimum is None
    inst.localities = [replace(loc, population=0, elderly_65plus=0, children_0_5=0)
                       for loc in inst.localities]
    inst.weights.fill(0)
    zero = ilp.run_exact_ilp(inst, 2)
    assert zero.validation_passed and zero.optimum == 0
    result = run_greedy(inst, 2, opt_coverage=zero)
    assert result.optimum == 0 and result.guarantee_status == "zero_optimum"


def test_policy_cannot_be_relabeled_as_exact():
    inst = build_toy_instance()
    # An empty selection gives the same numerical objective under both models.
    equity = ilp.run_equity_weighted_ilp(inst, 0)
    exact = ilp.run_exact_ilp(inst, 0)
    assert equity.validation_passed and exact.validation_passed
    relabeled = replace(equity, method="Exact-ILP", params=exact.params)
    assert not validate_allocation(inst, relabeled, 0)[0]
    assert run_greedy(inst, 0, opt_coverage=relabeled).optimum is None


def test_asymmetric_overlap_by_independent_enumeration():
    inst = build_toy_instance()
    inst.coverage_sets = [frozenset(c) for c in ({0, 1}, {1, 2}, {1, 2, 3}, {3})]
    for budget in range(1, 5):
        exact = ilp.run_exact_ilp(inst, budget)
        weighted = ilp.run_equity_weighted_ilp(inst, budget, opt_coverage=exact)
        for result, weights in ((exact, [40, 70, 50, 100]), (weighted, [120, 200, 66, 140])):
            def score(sites):
                return sum(w for i, w in enumerate(weights) if any(i in inst.coverage_sets[j] for j in sites))
            optimum = max(map(score, combinations(range(4), budget)))
            assert result.validation_passed and score(result.selected_indices) == optimum
            assert result.solver.objective == result.solver.dual_bound == optimum
            assert result.optimum == exact.coverage
        greedy = run_greedy(inst, budget, opt_coverage=exact)
        assert greedy.guarantee_status == "passed"
        assert greedy.theoretical_bound == pytest.approx((1 - np.exp(-1))*exact.coverage)
        assert weighted.theoretical_bound is None
    inst.coverage_sets[0] = frozenset({0})
    assert run_greedy(inst, 4, opt_coverage=exact).optimum is None


def test_invalid_primal_and_solver_exception(monkeypatch):
    inst = build_toy_instance()
    for x in (["bad"], [0, 1], [0, 1, 0, 1, 1, 0, 0, 1], [.5, .5, 0, 1, 0, 1, 0, 1]):
        monkeypatch.setattr(ilp, "milp", lambda **kw: SimpleNamespace(
            status=0, success=True, x=x, fun=-170., mip_gap=0., mip_dual_bound=-170., message="ok"))
        result = ilp.run_exact_ilp(inst, 2)
        assert result.solver.state == "failed" and result.optimum is None
    def crash(**kwargs):
        raise RuntimeError("mock")
    monkeypatch.setattr(ilp, "milp", crash)
    failed = ilp.run_exact_ilp(inst, 2)
    assert failed.solver.state == "failed" and not failed.validation_passed
    assert "RuntimeError" in failed.solver.message
