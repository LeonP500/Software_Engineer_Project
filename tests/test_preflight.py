"""S5 preparation. No network or real credentials."""
import time
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace

import pytest

from src import experiment_protocol as protocol
from src import experiments as exp
from src import run_store as store
from src.solvers import llm_client
from scripts.run_toy_example import build_toy_instance


def live_config(**changes):
    return protocol.configuration(**(dict(
        mode="live", profile="full", num_runs=10, iterations=5, base_seed=None, model=protocol.FINAL_MODEL,
        interval=5., authorization_id="offline-test", timeout_ms=60000, daily_limit=450,
        **protocol.FINAL_LIMITS) | changes))


def test_frozen_plan():
    config = live_config()
    plan = protocol.schedule(config)
    details = protocol.verify_final_plan(plan, config)
    assert details == dict(stochastic_configurations=9, repetitions=10, iterations=5,
                           deterministic=15, stochastic=90, executions=105,
                           nominal_requests=850, rows=142, conditional_replacements=27)
    tasks = set(task for _, task in plan)
    assert Counter(t.method for t in tasks) == {
        "LEG-Verbal": 80, "LEG-Quantitative": 10, "Exact-ILP": 5, "Greedy": 5, "Equity-ILP": 5}
    assert sum(5 * (1 + (t.method == "LEG-Verbal")) for t in tasks if t.leg) == 850
    for broken in (plan[1:], plan+plan[:1], [("changed", plan[0][1]), *plan[1:]]):
        with pytest.raises(ValueError):
            protocol.verify_final_plan(broken, config)
    for bad in (dict(iterations=6), dict(num_runs=11), dict(max_replacements=4)):
        with pytest.raises(ValueError):
            protocol.verify_final_plan(plan, config | bad)


@pytest.mark.parametrize("method", ["Exact-ILP", "Equity-ILP", "Greedy"])
def test_independent_baseline_check_rejects_bad_results(method):
    from scripts.preflight_s5 import check_case
    inst = build_toy_instance()
    exact = exp.run_exact_ilp(inst, 2)
    equity = exp.run_equity_weighted_ilp(inst, 2, opt_coverage=exact)
    greedy = exp.run_greedy(inst, 2, opt_coverage=exact)
    results = {r.method: r for r in (exact, equity, greedy)}
    check_case(inst, 2, results)
    bad = results[method]
    if method == "Greedy":
        bad = replace(bad, selected_indices=bad.selected_indices[::-1])
    else:
        bad = replace(bad, solver=replace(bad.solver, gap=.1))
    with pytest.raises(ValueError):
        check_case(inst, 2, results | {method: bad})


SDKTransport = llm_client.GeminiLLMClient


@pytest.fixture
def fake(monkeypatch, tmp_path):
    calls = []
    outcomes = []
    def inputs(radii):
        return {r: build_toy_instance() for r in radii}, dict(dataset="fake",
            advice_file_sha256=protocol.FINAL_ADVICE)

    class Fake:
        def __init__(self, model, **kwargs):
            self.kwargs = kwargs

        def generate(self, prompt, kind):
            calls.append((kind, self.kwargs))
            outcome = outcomes.pop(0) if outcomes else "ok"
            if outcome == "uncertain":
                raise TimeoutError
            if outcome == "rate":
                raise llm_client.ProviderError("rate_limit", code=429, quota="minute")
            text = '{"North":2,"Center":2}' if kind == "proposal" else "keep"
            return SimpleNamespace(text=text if outcome == "ok" else "", candidates=[
                SimpleNamespace(finish_reason="STOP")])

    monkeypatch.setattr(store, "frozen_inputs", inputs)
    monkeypatch.setattr(llm_client, "GeminiLLMClient", Fake)
    clock = [0.]
    monkeypatch.setattr(store, "ticks", lambda: time.perf_counter()+clock[0])
    monkeypatch.setattr(store, "pause", lambda sec: clock.__setitem__(0, clock[0]+sec))
    monkeypatch.setattr(store, "AUTHORIZATIONS", tmp_path/"auth", raising=False)
    return calls, outcomes


def run_fake(root, **changes):
    args = dict(mode="live", profile="demo", num_runs=3, leg_iterations=1, authorize_live=True,
                gemini_model=protocol.FINAL_MODEL, min_interval_sec=5.,
                authorization_id="test-approval", dispatch_limit=36, timeout_ms=7000,
                max_output_tokens=256, failure_limit=2, daily_limit=450)
    return exp.run_full_benchmark(root, **(args | changes))


@pytest.mark.parametrize("method", ["run_exact_ilp", "run_greedy", "run_equity_weighted_ilp"])
def test_no_dispatch_on_any_failed_baseline(tmp_path, fake, monkeypatch, method):
    def failed(*a, **kw):
        raise RuntimeError("injected")
    monkeypatch.setattr(exp, method, failed)
    out = run_fake(tmp_path)
    assert not fake[0] and not out["meta"]["complete"]
    assert "baseline" in out["meta"]["pause_reason"]
    resumed = run_fake(tmp_path, source=out["run_dir"])
    assert not fake[0] and resumed["meta"]["fresh_executions"] == 0


def test_all_problems_gate_before_first_request(tmp_path, fake, monkeypatch):
    original = exp.run_exact_ilp
    def fail_last(inst, budget):
        if inst.coverage_radius_km == 25.:
            raise RuntimeError("last problem")
        return original(inst, budget)
    load = store.frozen_inputs
    def with_radius(radii):
        instances, metadata = load(radii)
        for r, inst in instances.items():
            inst.coverage_radius_km = r
        return instances, metadata
    monkeypatch.setattr(store, "frozen_inputs", with_radius)
    monkeypatch.setattr(exp, "run_exact_ilp", fail_last)
    # Stop at the first potential stochastic task, even if the gate regresses.
    out = run_fake(tmp_path, profile="full", num_runs=10, leg_iterations=5, stop_after=16,
                   **protocol.FINAL_LIMITS)
    assert out["meta"]["unique_executions"] == 15 and not fake[0]


@pytest.mark.parametrize("option", ["dispatch_limit", "failure_limit", "timeout_ms", "max_output_tokens", "daily_limit"])
def test_no_implicit_limits_or_invalid_values(tmp_path, fake, option):
    for invalid in (None, 0, -1, 1.5, True):
        with pytest.raises(ValueError):
            run_fake(tmp_path, **{option: invalid})
    assert not fake[0]


def test_retry_resume_budget_and_exclusive_authorization(tmp_path, fake):
    calls, outcomes = fake
    outcomes.append("rate")
    first = run_fake(tmp_path, dispatch_limit=16, stop_after=4)
    assert len(calls) == first["meta"]["dispatches_used"] == 3
    assert first["meta"]["dispatches_remaining"] == 13
    assert calls[0][1]["timeout_ms"] == 7000 and calls[0][1]["max_output_tokens"] == 256
    source = first["run_dir"]
    with pytest.raises(ValueError):
        run_fake(tmp_path, dispatch_limit=17, source=source)
    with pytest.raises((ValueError, FileExistsError)):
        run_fake(tmp_path/"elsewhere", dispatch_limit=16)
    # Another repetition may need 12 attempts. It starts with 13 left, but not with 11 left.
    resumed = run_fake(tmp_path, dispatch_limit=16, source=source)
    assert len(calls) == resumed["meta"]["dispatches_used"] == 5
    assert "allowance" in resumed["meta"]["pause_reason"]
    assert not resumed["meta"]["publication_ready"] and not resumed["meta"]["failed_executions"]
    run_fake(tmp_path, dispatch_limit=16, source=source)
    assert len(calls) == 5


def test_one_live_worker_only(tmp_path, fake):
    for workers in (2, 3):
        with pytest.raises(ValueError, match="one worker"):
            run_fake(tmp_path, workers=workers)
    assert not fake[0]


@pytest.mark.parametrize("outcomes,expected", [(["uncertain"], 1), (["empty","empty"], 2)])
def test_persistent_pause_on_provider_failures(tmp_path, fake, outcomes, expected):
    calls, answers = fake
    answers.extend(outcomes)
    out = run_fake(tmp_path)
    assert len(calls) == expected and out["meta"]["pause_reason"]
    assert out["meta"]["failed_executions"] == expected
    again = run_fake(tmp_path, source=out["run_dir"])
    assert len(calls) == expected and again["meta"]["fresh_executions"] == 0


def test_sdk_bounds_wired_to_fake_transport(monkeypatch, tmp_path, fake):
    from google import genai
    configs = {}
    def client(**kwargs):
        configs["options"] = kwargs["http_options"]
        def generate(**kw):
            configs["generation"] = kw["config"]
            return SimpleNamespace(text='{"North":2,"Center":2}')
        return SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-fixture")
    monkeypatch.setattr(genai, "Client", client)
    monkeypatch.setattr(llm_client, "GeminiLLMClient", SDKTransport)
    with pytest.raises(PermissionError):
        SDKTransport("gemini-fake", authorized=True, timeout_ms=3000, max_output_tokens=123,
                     seed=1, thinking_level="MINIMAL")
    result = run_fake(tmp_path, timeout_ms=3000, max_output_tokens=123, num_runs=1)
    assert result["meta"]["dispatches_used"] == 2 and not result["meta"]["failed_executions"]
    assert configs["options"].timeout == 3000 and configs["options"].retry_options.attempts == 1
    assert configs["generation"].max_output_tokens == 123


def test_missing_ledger_blocks_resume(tmp_path, fake):
    out = run_fake(tmp_path, stop_after=4)
    assert len(fake[0]) == 2
    ledger = store.AUTHORIZATIONS/"test-approval"/"1.request"
    ledger.write_text("changed")
    with pytest.raises(ValueError, match="ledger"):
        run_fake(tmp_path, source=out["run_dir"])
    assert len(fake[0]) == 2


def test_live_timeout_certificate_with_incumbent(tmp_path, fake, monkeypatch):
    from src.solvers import ilp
    solve = ilp.milp
    def timeout(**kwargs):
        raw = solve(**kwargs)
        raw.status, raw.success, raw.message = 1, False, "Time limit reached"
        return raw
    monkeypatch.setattr(ilp, "milp", timeout)
    out = run_fake(tmp_path)
    assert not fake[0] and "baseline" in out["meta"]["pause_reason"]
    assert out["meta"]["dispatches_used"] == 0


def test_preflight_record_integrity():
    import json
    from pathlib import Path
    saved = json.loads((Path(__file__).resolve().parents[1]/"docs/quality-audit/S5_PREFLIGHT.json").read_bytes())
    # The historical record keeps its own schedule and the unchanged original advice.
    from src.data_loader import DEFAULT_ADVICE
    assert saved["schedule_sha256"] == protocol.S5A_SCHEDULE != protocol.FINAL_SCHEDULE
    assert saved["advice_sha256"] == protocol.S5A_ADVICE == store.sha(DEFAULT_ADVICE.read_bytes())
    assert saved["dataset_sha256"] == store.DATA_SHA
    assert {(c["radius_km"], c["budget"]) for c in saved["cases"]} == {
        (8., 15), (15., 10), (15., 15), (15., 20), (25., 15)}
    instances, hashes = store.frozen_inputs({8.,15.,25.}, advice=DEFAULT_ADVICE)
    assert saved["graphs"] == hashes["graphs"]
    for case in saved["cases"]:
        inst = instances[case["radius_km"]]
        index = {loc.locality_id: i for i, loc in enumerate(inst.localities)}
        for name, record in case["results"].items():
            selected = [index[i] for i in record["site_ids"]]
            assert len(selected) == len(set(selected)) == case["budget"]
            covered = set().union(*(inst.coverage_sets[i] for i in selected))
            assert record["coverage"] == sum(inst.localities[i].population for i in covered)
            if name == "Greedy":
                assert record["guarantee"] == "passed"
                continue
            weights = [loc.population if name == "Exact-ILP" else
                       (loc.population - loc.elderly_65plus + 3*loc.elderly_65plus)
                       * (2 if loc.district in ("North", "South") else 1) for loc in inst.localities]
            obj = sum(weights[i] for i in covered)
            primary, second = record["primary"], record["independent"]
            assert primary["state"] == "certified_optimal" and primary["success"] is True
            assert primary["status"] == second["status"] == primary["gap"] == second["gap"] == 0
            assert abs(primary["objective"]-obj) <= 1e-6 and abs(primary["dual_bound"]-obj) <= 1e-6
            assert second["optimum"] == obj == sum(weights)-second["uncovered"]
            assert abs(second["dual_bound"]-second["uncovered"]) <= 1e-6
