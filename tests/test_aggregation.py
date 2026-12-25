"""Offline failure accounting. No benchmark or live worker is executed."""
from dataclasses import asdict, replace
import math
import sys

import pytest

from scripts.run_toy_example import build_toy_instance
from src import experiments as exp
from src.models import AllocationResult
from src.solvers.ilp import run_exact_ilp
from src.solvers.leg import run_leg
from src.solvers.llm_client import SimulatedLLMClient


@pytest.fixture
def rows():
    inst = build_toy_instance()
    exact = run_exact_ilp(inst, 2)
    res = run_leg(inst, 2, .5, 1, SimulatedLLMClient(), iterations=1, opt_coverage=exact)
    return [exp._result_to_row("group", 15., 2, .5, 1., i, res) for i in range(10)]


def summarize(rows):
    if rows[0]["method"] != "Exact-ILP":
        exact = run_exact_ilp(build_toy_instance(), 2)
        rows = [*rows, exp._result_to_row("reference", 15., 2, 1., 1., 0, exact)]
    return exp.summarize_runs(rows, list(range(10))).iloc[0]


def test_failures_preserved_in_summary(rows):
    complete = summarize(rows)
    assert complete.publication_ready and complete.successful == complete.attempted == 10
    assert complete.coverage_std == 0
    for update, reason in [
        ({"validation_passed": False, "validation_errors": "timeout", "coverage": 0}, "timeout"),
        ({"validation_passed": "False"}, "invalid"),
        ({"advice_alignment": math.nan}, "invalid"),
        ({"runtime_sec": -1}, "invalid"),
        ({"validation_errors": "partial response"}, "partial response"),
    ]:
        summary = summarize(rows[:-1] + [dict(rows[-1], **update)])
        assert summary.attempted == 10 and summary.successful == 9 and summary.failed == 1
        assert not summary.complete and not summary.publication_ready
        assert reason in summary.failure_reasons and "9" in summary.failure_reasons
        assert summary.coverage_mean == rows[0]["coverage"]
    missing = summarize(rows[:-1])
    assert missing.attempted == missing.successful == 9 and missing.missing == 1
    assert not missing.publication_ready and "missing" in missing.failure_reasons
    duplicate = summarize(rows + rows[:1])
    assert duplicate.attempted == 11 and duplicate.successful == 9
    assert not duplicate.publication_ready and "duplicate" in duplicate.failure_reasons
    failed = summarize([dict(r, validation_passed=False) for r in rows])
    assert failed.successful == 0 and math.isnan(failed.coverage_mean)
    assert math.isnan(failed.coverage_std) and not failed.publication_ready
    assert not exp.summarize_runs(rows[:2], [0, 1]).iloc[0].publication_ready
    absent = exp.summarize_runs([], list(range(10)), [tuple(rows[0][k] for k in exp.GROUP)]).iloc[0]
    assert absent.missing == 10 and not absent.publication_ready


def test_worker_exception_and_uncertified_reference():
    inst = build_toy_instance()
    def broken():
        raise TimeoutError("sensitive")
    result = exp._attempt("LEG-Verbal", inst, 2, broken)
    assert not result.validation_passed and "TimeoutError" in str(result.validation_errors)
    row = exp._result_to_row("g", 15., 2, 1., 1., 0, result)
    assert row["coverage"] is None and "sensitive" not in str(row)
    exact = run_exact_ilp(inst, 2)
    bad = replace(exact, solver=replace(exact.solver, gap=.001))
    failed = exp._attempt("Exact-ILP", inst, 2, lambda: bad)
    assert not failed.validation_passed and failed.optimum is None
    row = exp._result_to_row("g", 15., 2, 1., 1., 0, failed)
    assert row["solver_gap"] == .001 and row["solver_status"] == 0
    assert not summarize([row]).publication_ready
    leg = run_leg(inst, 2, 1, 1, SimulatedLLMClient(), iterations=1, opt_coverage=failed)
    row = exp._result_to_row("g", 15., 2, 1., 1., 0, leg)
    assert row["coverage_ratio_to_opt"] is row["theoretical_bound"] is None
    summary = summarize([dict(row, seed=i) for i in range(10)])
    assert summary.successful == 10 and math.isnan(summary.opt_ratio_mean)
    assert not summary.publication_ready and "OPT" in summary.failure_reasons


def test_incomplete_publication_stops_before_plotting(monkeypatch):
    from scripts import run_experiments
    monkeypatch.setattr(sys, "argv", ["offline"])
    monkeypatch.setattr(run_experiments, "run_full_benchmark",
                        lambda **kw: {"meta": {"publication_ready": False}})
    with pytest.raises(SystemExit) as caught:
        run_experiments.main()
    assert caught.value.code not in (None, 0)


def test_reject_inconsistent_solver_rows():
    inst = build_toy_instance()
    exact = run_exact_ilp(inst, 2)
    row = exp._result_to_row("g", 15., 2, 1., 1., 0, exact)
    assert summarize([row]).publication_ready
    for change in (dict(solver_status=1), dict(solver_success=False), dict(solver_gap=.1),
                   dict(solver_objective=0), dict(solver_state="timed_out"), dict(solver_dual_bound=None)):
        summary = summarize([dict(row, **change)])
        assert not summary.publication_ready and summary.successful == 0
    zero = run_exact_ilp(inst, 0)
    row = exp._result_to_row("g", 15., 0, 1., 1., 0, zero)
    assert row["coverage_ratio_to_opt"] is None and summarize([row]).publication_ready


def test_malformed_proposal_is_one_persistent_failed_attempt():
    inst = build_toy_instance()
    client = SimulatedLLMClient()
    calls = []

    def invalid(**kwargs):
        calls.append(kwargs["iteration"])
        return {"North": 2}, ""

    client.propose_district_allocation = invalid
    def run():
        return run_leg(inst, 2, 1, 1, client, iterations=1)

    failed = exp._attempt("LEG-Verbal", inst, 2, run, iterations=1)
    assert not failed.validation_passed and "proposal" in str(failed.validation_errors)
    restored = exp._attempt("LEG-Verbal", inst, 2,
                            lambda: AllocationResult(**asdict(failed)), iterations=1)
    assert restored.validation_errors == failed.validation_errors
    assert restored.runtime_sec == failed.runtime_sec and calls == [1]


def test_unplanned_group_rejected():
    exact = run_exact_ilp(build_toy_instance(), 2)
    row = exp._result_to_row("planned", 15., 2, 1., 1., 0, exact)
    plan = [tuple(row[k] for k in exp.GROUP)]
    extra = dict(row, exp_group="unexpected")
    summary = exp.summarize_runs([row, extra], [], plan)
    assert not summary.publication_ready.all()
    assert "unexpected group" in str(summary.failure_reasons.tolist())
    assert not exp.summarize_runs([row], [], []).publication_ready.any()


def test_cross_group_reference_must_match_exact(rows):
    exact = run_exact_ilp(build_toy_instance(), 2)
    ref = exp._result_to_row("reference", 15., 2, 1., 1., 0, exact)
    assert exp.summarize_runs([ref, *rows], list(range(10))).publication_ready.all()
    forged = [dict(r, opt_coverage=200, coverage_ratio_to_opt=r["coverage"]/200,
                   theoretical_bound=-math.expm1(-.5)*200) for r in rows]
    for sample in (forged, [dict(r, problem_id="different") for r in rows]):
        assert not exp.summarize_runs([ref, *sample], list(range(10))).publication_ready.all()
    assert not exp.summarize_runs(rows, list(range(10))).publication_ready.any()
    duplicate = dict(ref, exp_group="reference_2", coverage=200, opt_coverage=200,
                     solver_objective=200, solver_dual_bound=200)
    assert not exp.summarize_runs([ref, duplicate], []).publication_ready.any()
