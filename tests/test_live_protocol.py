"""S5B live rules with the real SDK client and a fake network layer. No request can leave the machine."""
import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import httpx2
import pandas as pd
import pytest

from scripts.run_toy_example import build_toy_instance
from src import experiment_protocol as protocol
from src import experiments as exp
from src import run_store as store
from src.dispatch import DispatchGate, quota_day
from src.figure_data import figure_data
from src.solvers import llm_client
from src.visualization import FIGURES, draw_all

KEY = "fake-key-for-offline-tests"
NOON = datetime(2027, 1, 10, 20, tzinfo=timezone.utc)  # Noon in the Pacific quota zone.
LONG = "Shift one site to North. " * 40


def error_body(code, *details):
    return {"error": {"code": code, "message": "PRIVATE provider message", "status": "X", "details": list(details)}}


def quota_error(period, delay=None):
    details = [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
        {"quotaId": f"GenerateRequestsPer{period}PerProjectPerModel-FreeTier"}]}]
    if delay:
        details.append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay})
    return 429, error_body(429, *details)


def reply(text, finish="STOP"):
    return 200, {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}],
                 "usageMetadata": {"promptTokenCount": 7, "totalTokenCount": 9},
                 "modelVersion": protocol.FINAL_MODEL, "responseId": "PRIVATE-id"}


class World:
    """Fake network, clock and sleep. Each answer is a (code, body) pair or an exception."""
    def __init__(self):
        self.skew = 0.
        self.origin = time.perf_counter()
        self.start = NOON
        self.requests = []
        self.answers = {}
        self.default = None

    def ticks(self):
        return time.perf_counter() + self.skew

    def clock(self):
        return self.start + timedelta(seconds=self.ticks()-self.origin)

    def pause(self, seconds):
        self.skew += seconds

    def next_day(self):
        self.skew += 86400

    def handle(self, request):
        assert request.url.host == "generativelanguage.googleapis.com"
        body = json.loads(request.content)
        self.requests.append(SimpleNamespace(at=self.ticks(), body=body, url=str(request.url),
                                             seed=body["generationConfig"].get("seed")))
        answer = self.answers.get(len(self.requests), self.default)
        if answer is None:
            proposal = body["generationConfig"].get("responseMimeType") == "application/json"
            answer = reply('{"allocation":{"North":2,"Center":2},"rationale":"' + LONG + '"}' if proposal else LONG)
        if isinstance(answer, BaseException):
            raise answer
        return httpx2.Response(answer[0], json=answer[1], request=request)


@pytest.fixture
def world(monkeypatch, tmp_path):
    w = World()
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", lambda self, request: w.handle(request))
    monkeypatch.setattr(store, "frozen_inputs", lambda radii: (
        {r: build_toy_instance() for r in radii}, dict(dataset="fake", advice_file_sha256=protocol.FINAL_ADVICE)))
    monkeypatch.setattr(store, "AUTHORIZATIONS", tmp_path/"auth")
    for name in ("ticks", "clock", "pause"):
        monkeypatch.setattr(store, name, getattr(w, name))
    monkeypatch.setattr(store.os, "fsync", lambda _: None)  # Speed only. Durability is covered elsewhere.
    return w


def demo(root, **changes):
    args = dict(mode="live", profile="demo", num_runs=3, leg_iterations=1, authorize_live=True,
                gemini_model=protocol.FINAL_MODEL, min_interval_sec=5., authorization_id="offline",
                dispatch_limit=200, timeout_ms=7000, max_output_tokens=4096, failure_limit=10, daily_limit=450)
    return exp.run_full_benchmark(root, **(args | changes))


def final(root, **changes):
    return demo(root, **(dict(profile="full", num_runs=10, leg_iterations=5, timeout_ms=60000,
                              **protocol.FINAL_LIMITS) | changes))


def events(out):
    return [json.loads(line)["event"] for line in (out["run_dir"]/"journal.jsonl").read_bytes().splitlines()]


def outcomes(out):
    return [e["outcome"] for e in events(out) if e["kind"] == "response"]


def replay(root, out):
    return exp.run_full_benchmark(root, mode="replay", source=out["run_dir"])


# 1. Seeds, output bound and thinking level

def test_seeds_are_distinct_and_preassigned():
    args = [(m, r, b, a) for m, r, b, a in protocol.CONFIGURATIONS]
    seeds = {protocol.live_seed("full", *c, i) for c in args for i in range(1, 14)}
    pilot = {protocol.live_seed("pilot", *c, 1) for c in protocol.PILOT}
    demo_seeds = {protocol.live_seed("demo", *protocol.PILOT[0], i) for i in range(1, 14)}
    assert len(seeds) == 117 and len(pilot) == 3
    assert not seeds & pilot and not (seeds | pilot) & demo_seeds
    assert protocol.live_seed("full", "LEG-Verbal", 15., 15, .5, 13) == 4013


def test_wire_settings_and_saved_seed(world, tmp_path):
    world.answers[1] = (503, error_body(503))
    out = demo(tmp_path, num_runs=2)
    assert [r.seed for r in world.requests] == [96001]*3 + [96002]*2
    for request in world.requests:
        settings = request.body["generationConfig"]
        assert settings["maxOutputTokens"] == 4096 and list(settings["thinkingConfig"].values()) == ["MINIMAL"]
        assert not {"temperature", "topP", "topK"} & set(settings)
        assert protocol.FINAL_MODEL + ":generateContent" in request.url
    assert out["meta"]["model_revisions"] == [protocol.FINAL_MODEL]
    assert out["meta"]["config"]["temperature"] is None and out["meta"]["config"]["thinking_level"] == "MINIMAL"
    raw = pd.read_csv(out["output_dir"]/"experiment_runs_raw.csv")
    assert raw[raw.method == "LEG-Verbal"].rng_seed.tolist() == [96001, 96002]
    assert [e["seed"] for e in events(out) if e["kind"] == "request"] == [96001]*3 + [96002]*2


def test_rejected_seed_stops_after_one_request(world, tmp_path):
    world.default = (400, error_body(400, {"fieldViolations": [{"field": "generation_config.seed"}]}))
    out = demo(tmp_path)
    assert len(world.requests) == 1 and "new run" in out["meta"]["pause_reason"]
    world.next_day()
    again = demo(tmp_path, source=out["run_dir"])
    assert len(world.requests) == 1 and again["meta"]["pause_reason"] == out["meta"]["pause_reason"]


# 2. Saved text

def test_full_text_saved_and_checked(world, tmp_path):
    out = demo(tmp_path, num_runs=1)
    saved = [e for e in events(out) if e["kind"] == "response"]
    assert LONG in saved[0]["text"] and saved[1]["text"] == LONG and len(LONG) > 200
    assert all(store.sha(e["text"].encode()) == e["response_sha256"] for e in saved)
    assert replay(tmp_path, out)["meta"]["complete"]
    changed = events(out)
    target = next(e for e in changed if e["kind"] == "response")
    target["text"] = target["text"].replace("Shift", "shift", 1)
    (out["run_dir"]/"journal.jsonl").write_bytes(store.encode_events(changed))
    key = target["execution_id"]
    (out["run_dir"]/"receipts"/key).write_bytes(
        store.canonical(store.digest([e for e in changed if e["execution_id"] == key])))
    with pytest.raises(ValueError, match="digest"):
        replay(tmp_path, out)


def test_key_and_provider_messages_never_stored(world, tmp_path):
    world.answers = {2: reply("echo " + KEY), 3: (503, error_body(503)), 6: RuntimeError("PRIVATE " + KEY)}
    out = demo(tmp_path)
    withheld = [e for e in events(out) if e.get("text_withheld")]
    assert len(withheld) == 1 and withheld[0]["text"] is None
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert KEY.encode() not in path.read_bytes() and b"PRIVATE" not in path.read_bytes()


# 3. Failure classes

@pytest.mark.parametrize("exc,outcome,quota", [
    (quota_error("Minute"), "rate_limit", "minute"), (quota_error("Day"), "daily_quota", "day"),
    ((429, error_body(429)), "rate_limit", "unspecified"), ((500, error_body(500)), "server_error", None),
    ((502, error_body(502)), "server_error", None), ((503, error_body(503)), "server_error", None),
    ((504, error_body(504)), "timeout", None), ((401, error_body(401)), "auth", None),
    ((403, error_body(403)), "auth", None), ((400, error_body(400)), "invalid_request", None),
    ((400, error_body(400, {"reason": "API_KEY_INVALID"})), "auth", None),
    ((404, error_body(404)), "invalid_request", None), ((501, error_body(501)), "uncertain", None),
    (httpx2.ReadTimeout("PRIVATE"), "timeout", None), (httpx2.ConnectTimeout("PRIVATE"), "connection", None),
    (httpx2.ConnectError("PRIVATE"), "connection", None), (RuntimeError("PRIVATE"), "uncertain", None)])
def test_failure_classes_through_the_sdk(world, monkeypatch, exc, outcome, quota):
    monkeypatch.setattr(DispatchGate, "__init__", lambda self: None)
    monkeypatch.setattr(DispatchGate, "consume", lambda self, *a: None)
    client = llm_client.GeminiLLMClient(protocol.FINAL_MODEL, authorized=True, timeout_ms=1000, seed=1,
                                        max_output_tokens=10, thinking_level="MINIMAL",
                                        gate=DispatchGate(), execution_id="x")
    world.default = exc
    with pytest.raises(llm_client.ProviderError) as caught:
        client.generate("prompt", "feedback")
    assert (caught.value.outcome, caught.value.quota) == (outcome, quota)
    assert len(world.requests) == 1 and "PRIVATE" not in repr(vars(caught.value))


@pytest.mark.parametrize("answer,waits", [
    ((500, error_body(500)), [10, 20, 40, 60, 60]), (quota_error("Minute", "33s"), [33]*5),
    (quota_error("Minute", "9999s"), [120]*5), (quota_error("Minute", "0.5s"), [5]*5)])
def test_six_attempts_then_failure(world, tmp_path, answer, waits):
    world.answers = dict.fromkeys(range(1, 7), answer)
    out = demo(tmp_path, num_runs=2)
    gaps = [b.at-a.at for a, b in zip(world.requests, world.requests[1:])]
    assert outcomes(out)[5] == "exhausted" and out["meta"]["technical_failures"] == 1
    assert len(world.requests) == 8 and out["meta"]["complete"]  # The next repetition ran normally.
    assert gaps[:5] == pytest.approx(waits, abs=1.5)


def test_five_failures_then_success(world, tmp_path):
    world.answers = dict.fromkeys(range(1, 6), (503, error_body(503)))
    out = demo(tmp_path, num_runs=1)
    assert len(world.requests) == 7 and not out["meta"]["failed_executions"]


@pytest.mark.parametrize("answer", [httpx2.ReadTimeout("slow"), (504, error_body(504))])
def test_timeout_fails_one_repetition_only(world, tmp_path, answer):
    world.answers[1] = answer
    out = demo(tmp_path)
    assert len(world.requests) == 5 and outcomes(out)[0] == "timeout"
    assert out["meta"]["complete"] and out["meta"]["pause_reason"] is None
    assert out["meta"]["technical_failures"] == 1


@pytest.mark.parametrize("answers", [{2: quota_error("Day")},
                                     dict.fromkeys(range(2, 8), (429, error_body(429)))])
def test_daily_quota_stops_and_resumes(world, tmp_path, answers):
    world.answers = answers
    out = demo(tmp_path)
    sent = len(world.requests)
    assert sent == max(answers) and "Daily provider quota" in out["meta"]["pause_reason"]
    same_day = demo(tmp_path, source=out["run_dir"])
    assert len(world.requests) == sent and same_day["meta"]["fresh_executions"] == 0
    world.next_day()
    resumed = demo(tmp_path, source=out["run_dir"])
    assert resumed["meta"]["complete"] and len(world.requests) == sent+4
    assert resumed["meta"]["technical_failures"] == 1


@pytest.mark.parametrize("answer", [(401, error_body(401)), RuntimeError("odd")])
def test_review_stop_needs_logged_acknowledgement(world, tmp_path, answer):
    world.answers[1] = answer
    out = demo(tmp_path)
    source = out["run_dir"]
    world.next_day()
    assert "owner review" in demo(tmp_path, source=source)["meta"]["pause_reason"]
    assert len(world.requests) == 1
    with pytest.raises(ValueError, match="private"):
        demo(tmp_path, source=source, acknowledge_stop="key " + KEY)
    resumed = demo(tmp_path, source=source, acknowledge_stop="Checked the project settings")
    assert resumed["meta"]["complete"] and len(world.requests) == 5
    record = json.loads(next((source/"acknowledgements").iterdir()).read_bytes())
    assert record["reason"] == "Checked the project settings"
    with pytest.raises(ValueError, match="No provider stop"):
        demo(tmp_path, source=source, acknowledge_stop="again")


def test_connection_failure_stops_the_session_only(world, tmp_path):
    world.answers[1] = httpx2.ConnectError("offline")
    out = demo(tmp_path)
    assert len(world.requests) == 1 and "Connection" in out["meta"]["pause_reason"]
    assert demo(tmp_path, source=out["run_dir"])["meta"]["complete"]


@pytest.mark.parametrize("answer,kind", [(reply(""), "empty"), (reply("{bad"), "malformed"),
                                         (reply('{"allocation":{"North":1', "MAX_TOKENS"), "truncated")])
def test_model_failures_counted_separately(world, tmp_path, answer, kind):
    world.answers[1] = answer
    out = demo(tmp_path)
    assert outcomes(out)[0] == kind and len(world.requests) == 5
    assert (out["meta"]["model_failures"], out["meta"]["technical_failures"]) == (1, 0)
    assert replay(tmp_path, out)["meta"]["model_failures"] == 1


# 4. Replacements

@pytest.fixture(scope="module")
def sample():
    inst = build_toy_instance()
    exact = exp.run_exact_ilp(inst, 2)
    leg = exp.run_leg(inst, 2, .5, 1, llm_client.SimulatedLLMClient(), iterations=1, opt_coverage=exact)
    row = exp._result_to_row("g", 15., 2, .5, 1., 0, leg)
    reference = exp._result_to_row("reference", 15., 2, 1., 1., 0, exact)
    return dict(row, replicate_id=0), dict(reference, replicate_id=0)


def summary_of(sample, failed, last, kind="timeout", scores=None):
    row, reference = sample
    rows = [dict(row, replicate_id=i, failure=kind if i in failed else None,
                 advice_alignment=(scores or {}).get(i, .5),
                 validation_passed=i not in failed, validation_errors="failed" if i in failed else "")
            for i in range(1, last+1)]
    table = exp.summarize_runs([reference, *reversed(rows)], range(1, 11), replacement_ids=range(11, 14))
    return table[table.method == "LEG-Verbal"].iloc[0]


@pytest.mark.parametrize("failed,last,used", [
    (set(), 10, list(range(1, 11))), ({3}, 11, [1, 2, *range(4, 12)]),
    ({1, 2, 3}, 13, list(range(4, 14))), ({1, 11}, 12, [*range(2, 11), 12])])
def test_first_ten_valid_by_id(sample, failed, last, used):
    result = summary_of(sample, failed, last)
    assert result.publication_ready and json.loads(result.used_ids) == used
    assert result.technical_failures == result.failed == len(failed) and result.successful == 10
    assert all(f"replicate {i}:" in result.failure_reasons for i in failed)


def test_selection_ignores_scores_and_blocks_misuse(sample):
    best_last = summary_of(sample, {3}, 11, scores={11: 1.})
    assert best_last.alignment_mean == pytest.approx(.55) and best_last.publication_ready
    # A better but unneeded replacement is rejected, not substituted.
    extra = summary_of(sample, set(), 11, scores={11: 1.})
    assert not extra.publication_ready and extra.alignment_mean == .5
    four = summary_of(sample, {1, 2, 3, 4}, 13)
    assert not four.publication_ready and "only 9 of 10" in four.failure_reasons
    assert not summary_of(sample, {3}, 10).publication_ready
    assert not summary_of(sample, {3}, 11, kind="internal").publication_ready
    model = summary_of(sample, {3}, 11, kind="malformed")
    assert (model.model_failures, model.technical_failures) == (1, 0) and model.publication_ready


def test_replacement_decision_never_reads_scores():
    class Result:
        def __init__(self, valid):
            self.validation_passed = valid
        def __getattr__(self, name):
            raise AssertionError(f"Read {name}")
    config = protocol.configuration("live", "full", 10, 5, None, protocol.FINAL_MODEL, 5., authorization_id="x",
                                    timeout_ms=1, daily_limit=450, **protocol.FINAL_LIMITS)
    order = protocol.execution_order(t for _, t in protocol.schedule(config))
    spares = protocol.execution_order(t for _, t in protocol.replacements(config))
    group = next(t for t in order if t.leg).group("")
    def bad(task, ids):
        return task.leg and task.group("") == group and task.replicate in ids
    def step(ids, kind="timeout", extra=()):
        done = {t: Result(not bad(t, ids)) for t in [*order, *extra]}
        return protocol.next_task(order, spares, done, {t: kind if bad(t, ids) else None for t in done}, 10)
    assert step(set()) is None
    first = step({4})
    assert (first.replicate, first.rng_seed, first.group("")) == (11, 1011, group)
    assert step({4}, extra=[first]) is None
    second = step({4, 11}, extra=[first])
    third = step({4, 11, 12}, extra=[first, second])
    assert (second.replicate, third.replicate) == (12, 13)
    assert step({4, 11, 12, 13}, extra=[first, second, third]) is None
    assert step({4}, kind="internal") is None


# 5 to 9. The complete final schedule with injected failures

def test_full_schedule_over_days(world, tmp_path):
    # Replicate 1 of configurations 1, 2 and 4 fail in different ways.
    world.answers = {1: httpx2.ReadTimeout("x"), 2: reply("not json"), 13: reply("", "MAX_TOKENS")}
    out = final(tmp_path)
    days = [len(world.requests)]
    while out["meta"]["pause_reason"]:
        assert "Daily request cap" in out["meta"]["pause_reason"] and len(days) < 5
        world.next_day()
        out = final(tmp_path, source=out["run_dir"])
        days.append(len(world.requests)-sum(days))
    meta = out["meta"]
    assert len(days) == 2 and max(days) <= 450
    assert meta["complete"] and meta["publication_ready"] and meta["replacement_executions"] == 3
    assert (meta["technical_failures"], meta["model_failures"], meta["other_failures"]) == (1, 2, 0)
    # Order: every configuration finishes replicate n before n+1, then the replacements.
    starts = [e["task"] for e in events(out) if e["kind"] == "start"]
    assert [t["method"].startswith("LEG-") for t in starts] == [False]*15 + [True]*93
    assert [t["replicate"] for t in starts[15:]] == [i for i in range(1, 11) for _ in range(9)] + [11]*3
    assert [t["rng_seed"] for t in starts[15:24]] == [1000*i+1 for i in range(1, 10)]
    assert [t["rng_seed"] for t in starts[-3:]] == [1011, 2011, 4011]
    # Pacing holds between all requests, including across repetitions and sessions.
    assert min(b.at-a.at for a, b in zip(world.requests, world.requests[1:])) >= 5
    # Waiting is separate from runtime.
    raw = out["raw"]
    leg = raw[raw.method.str.startswith("LEG-")].drop_duplicates("execution_id")
    assert leg.wait_sec.sum() == pytest.approx(meta["waiting_sec"]) and leg.wait_sec.max() > 40
    assert (leg.runtime_sec-leg.wait_sec-leg.runtime_excluding_wait_sec).abs().max() < 1e-6
    assert (out["summary"].runtime_excluding_wait_mean <= out["summary"].runtime_mean).all()
    # Selection, exports and disclosure.
    assert len(leg) == 93 and leg.used_in_summary.sum() == 90
    chosen = out["summary"].set_index(["exp_group", "method", "alpha"]).used_ids
    assert json.loads(chosen["exp1_feedback", "LEG-Verbal", 0.]) == list(range(2, 12))
    assert set(out["map_snapshots"]) == {"Exact-ILP", "Greedy", "Equity-ILP",
                                         "LEG-Verbal (a=0.0)", "LEG-Verbal (a=0.5)"}
    data = figure_data(out)
    for note in data["notes"].values():
        assert "1 technical, 2 model" in note and "93 attempted" in note
    assert "first 10 valid" in data["notes"]["means"]
    # Figures use only the selected runs, recomputed here from the raw rows.
    picked = raw[raw.used_in_summary]
    for panel, group in (("alpha", "exp2_alpha"), ("budget", "exp3_budget"), ("radius", "exp4_radius")):
        assert len(data[panel]) == len(out["summary"][out["summary"].exp_group == group])
        for row in data[panel]:
            same = picked[(picked.exp_group == group) & (picked.method == row["method"]) & (picked.alpha == row["alpha"])
                          & (picked.budget == row["budget"]) & (picked.radius_km == row["radius_km"])]
            assert row["n"] == len(same) == (10 if row["method"].startswith("LEG") else 1)
            for field, column in (("coverage", "coverage"), ("coverage_pct", "coverage_pct"),
                                  ("alignment", "advice_alignment")):
                if f"{field}_mean" in row:
                    assert row[f"{field}_mean"] == pytest.approx(same[column].mean())
                    sd = row[f"{field}_sd"]
                    assert sd is None if len(same) == 1 else sd == pytest.approx(same[column].std(ddof=1))
    assert {r["n"] for rows in data["convergence"]["modes"].values() for r in rows} == {10}
    # Panel 3D takes its alignment values from the summary table of the same export.
    draw_all(json.loads(store.canonical(data)), tmp_path, out["output_dir"]/"experiment_summary.csv")
    assert all((tmp_path/name).stat().st_size for name in [*FIGURES, "israel_allocation_map.html"])
    restored = replay(tmp_path, out)
    assert restored["meta"]["publication_ready"] and restored["summary"].equals(out["summary"])


def test_fourth_failure_blocks_figures_and_tenth_pauses(world, tmp_path):
    world.default = reply("not json")
    out = final(tmp_path)
    assert len(world.requests) == 10 == out["meta"]["model_failures"]
    assert "failed repetition threshold" in out["meta"]["pause_reason"] and not out["meta"]["publication_ready"]
    world.next_day()
    assert final(tmp_path, source=out["run_dir"])["meta"]["fresh_executions"] == 0


# 6 to 8. Limits, checked at the boundary

@pytest.fixture
def gate(world, tmp_path):
    (tmp_path/"manifest.json").write_bytes(b"{}")
    config = dict(dispatch_limit=1300, failure_limit=10, daily_limit=450, max_attempts=6, iterations=5,
                  min_interval_sec=5., authorization_id="boundary")
    return DispatchGate(SimpleNamespace(folder=tmp_path, events={}), config, [], {}, True)


VERBAL = protocol.Task("LEG-Verbal", 15., 15, 0., 1., 1, 1001)
QUANTITATIVE = protocol.Task("LEG-Quantitative", 15., 15, 0., 1., 1, 2001)


def test_daily_cap_boundary(gate, world):
    today = quota_day(world.clock())
    for used, task, starts in ((440, VERBAL, True), (441, VERBAL, False), (445, QUANTITATIVE, True),
                               (446, QUANTITATIVE, False)):
        gate.by_day = {today: used}
        assert (gate.start_reason(task) is None) is starts
    world.next_day()
    assert gate.start_reason(VERBAL) is None


def test_dispatch_allowance_boundary(gate):
    for used, task, starts in ((1240, VERBAL, True), (1241, VERBAL, False), (1270, QUANTITATIVE, True),
                               (1271, QUANTITATIVE, False)):
        gate.used = used
        assert (gate.start_reason(task) is None) is starts


def test_failure_limit_counts_nine_and_ten(gate):
    for i in range(9):
        gate.failed_run(str(i), "timeout")
    gate.failed_run("quota", "daily_quota")
    assert gate.start_reason(VERBAL) is None
    gate.failed_run("9", "malformed")
    assert "threshold" in gate.start_reason(VERBAL)


def test_quota_day_follows_pacific_midnight():
    assert quota_day("2027-01-10T07:59:59+00:00") == date(2027, 1, 9)
    assert quota_day("2027-01-10T08:00:00+00:00") == date(2027, 1, 10)
    assert quota_day("2027-07-10T06:59:59+00:00") == date(2027, 7, 9)
    assert quota_day("2027-07-10T07:00:00+00:00") == date(2027, 7, 10)


def test_daily_count_and_pacing_survive_restart(world, tmp_path):
    out = demo(tmp_path, daily_limit=5, stop_after=4)
    out = demo(tmp_path, daily_limit=5, source=out["run_dir"])
    assert len(world.requests) == 4 and "Daily request cap" in out["meta"]["pause_reason"]
    assert min(b.at-a.at for a, b in zip(world.requests, world.requests[1:])) >= 5
    world.next_day()
    assert demo(tmp_path, daily_limit=5, source=out["run_dir"])["meta"]["complete"]


@pytest.mark.parametrize("change", [dict(gemini_model="gemini-other"), dict(dispatch_limit=1301),
                                    dict(failure_limit=9), dict(max_output_tokens=1024), dict(daily_limit=451),
                                    dict(min_interval_sec=4.9), dict(workers=2)])
def test_final_limits_are_fixed(world, tmp_path, change):
    with pytest.raises(ValueError):
        final(tmp_path, **change)
    assert not world.requests and not (tmp_path/"live").exists()


def test_pilot_scope(world, tmp_path):
    limits = dict(profile="pilot", num_runs=1, leg_iterations=5, dispatch_limit=100)
    with pytest.raises(ValueError):
        demo(tmp_path, **(limits | dict(dispatch_limit=101)))
    out = demo(tmp_path, **limits)
    assert len(world.requests) == 25 and out["meta"]["complete"] and not out["meta"]["publication_ready"]
    assert {r.seed for r in world.requests} == {91001, 92001, 93001}


# 9. Waiting

def test_waiting_evidence_is_bounded(world, tmp_path):
    world.answers[1] = (503, error_body(503))
    out = demo(tmp_path, num_runs=1)
    waits = [e["waited_sec"] for e in events(out) if e["kind"] == "request"]
    assert waits[0] == 0 and waits[1] == pytest.approx(10, abs=1) and 4 < waits[2] <= 5.01
    row = out["raw"][out["raw"].method == "LEG-Verbal"].iloc[0]
    assert row.wait_sec == math.fsum(waits) and 0 <= row.runtime_excluding_wait_sec < 5


# 10. Advice A7

def test_only_a7_text_changed():
    from src.data_loader import DEFAULT_ADVICE
    from src.evaluator import compute_advice_alignment
    old, new = (json.loads(p.read_bytes()) for p in (DEFAULT_ADVICE, store.ADVICE))
    assert store.sha(DEFAULT_ADVICE.read_bytes()) == protocol.S5A_ADVICE
    assert store.sha(store.ADVICE.read_bytes()) == protocol.FINAL_ADVICE
    changed = [i for i, (a, b) in enumerate(zip(old["advice_items"], new["advice_items"], strict=True)) if a != b]
    assert [old["advice_items"][i]["advice_id"][:2] for i in changed] == ["A7"]
    before, after = old["advice_items"][changed[0]], new["advice_items"][changed[0]]
    assert {k for k in before if before[k] != after[k]} == {"text"}
    assert "more than 300 small localities (under 2,000 residents) across the North district" in after["text"]
    after["text"] = before["text"]
    assert old == new
    instances, _ = store.frozen_inputs({15.})
    originals, _ = store.frozen_inputs({15.}, advice=DEFAULT_ADVICE)
    inst, base = instances[15.], originals[15.]
    small = [loc for loc in inst.localities if loc.district == "North" and loc.population < 2000]
    assert len(small) == 326 and sum(loc.subdistrict == "עפולה" for loc in small) == 96
    def first(district):
        return [i for i, loc in enumerate(inst.localities) if loc.district == district][:15]
    for sites in (exp.run_greedy(inst, 15).selected_indices, first("North"), first("Center")):
        assert compute_advice_alignment(inst, sites, 15) == compute_advice_alignment(base, sites, 15)


# D4. Interrupted repetitions

def interrupted(world, tmp_path):
    world.answers[2] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        demo(tmp_path)
    return next((tmp_path/"live").iterdir())


def test_interruption_logged_once_and_never_repeated(world, tmp_path):
    source = interrupted(world, tmp_path)
    with pytest.raises(ValueError, match="nterrupted"):
        demo(tmp_path, source=source)
    out = demo(tmp_path, source=source, recover_interrupted=True)
    assert out["meta"]["complete"] and out["meta"]["technical_failures"] == 1
    assert [r.seed for r in world.requests] == [96001]*2 + [96002]*2 + [96003]*2
    assert outcomes(out).count("interrupted") == 1
    assert replay(tmp_path, out)["meta"]["technical_failures"] == 1


@pytest.mark.parametrize("damage", ["request without response", "missing slot", "cut-off line"])
def test_recovery_after_hard_kill(world, tmp_path, damage):
    source = interrupted(world, tmp_path)
    journal = source/"journal.jsonl"
    lines = journal.read_bytes().splitlines(True)
    # Drop the logged interruption, as after a power loss.
    tail = lines[-1][:-20] if damage == "cut-off line" else b""
    journal.write_bytes(b"".join(lines[:-1]) + tail)
    if damage == "missing slot":
        (store.AUTHORIZATIONS/"offline"/"2.request").unlink()
    with pytest.raises(ValueError):
        demo(tmp_path, source=source)
    out = demo(tmp_path, source=source, recover_interrupted=True)
    assert out["meta"]["complete"] and out["meta"]["dispatches_used"] == 6 == len(world.requests)
    assert outcomes(out).count("interrupted") == 1
    assert len(list(source.glob("cut-off-*"))) == (damage == "cut-off line")
    assert replay(tmp_path, out)["meta"]["complete"]
    assert not demo(tmp_path, source=source, recover_interrupted=True)["meta"]["fresh_requests"]


def test_interrupted_baseline_is_finished_not_failed(world, tmp_path, monkeypatch):
    original = exp.run_equity_weighted_ilp
    def stop(*a, **kw):
        raise KeyboardInterrupt
    monkeypatch.setattr(exp, "run_equity_weighted_ilp", stop)
    with pytest.raises(KeyboardInterrupt):
        demo(tmp_path)
    monkeypatch.setattr(exp, "run_equity_weighted_ilp", original)
    out = demo(tmp_path, source=next((tmp_path/"live").iterdir()), recover_interrupted=True)
    assert out["meta"]["complete"] and not out["meta"]["failed_executions"] and len(world.requests) == 6


def test_recovery_needs_an_explicit_source(world, tmp_path):
    with pytest.raises(ValueError, match="source"):
        demo(tmp_path, recover_interrupted=True)
    with pytest.raises(ValueError, match="source"):
        demo(tmp_path, acknowledge_stop="reason")


# New preflight record

def test_v2_preflight_record_matches_code_and_s5a():
    from src.data_loader import ROOT_DIR
    folder = ROOT_DIR/"docs/quality-audit"
    old_bytes = (folder/"S5_PREFLIGHT.json").read_bytes()
    new, old = json.loads((folder/"S5_PREFLIGHT_V2.json").read_bytes()), json.loads(old_bytes)
    assert new["schedule_sha256"] == protocol.FINAL_SCHEDULE and new["advice_sha256"] == protocol.FINAL_ADVICE
    assert new["dataset_sha256"] == old["dataset_sha256"] == store.DATA_SHA
    assert new["s5a_comparison"]["record_sha256"] == store.sha(old_bytes)
    assert {s for row in new["seed_table"] for s in row["seeds"]} == {
        protocol.live_seed("full", *c, i) for c in protocol.CONFIGURATIONS for i in range(1, 14)}
    assert new["settings"]["dispatch_limit"] == 1300 and new["settings"]["max_output_tokens"] == 4096
    for before, after in zip(old["cases"], new["cases"], strict=True):
        assert (before["radius_km"], before["budget"]) == (after["radius_km"], after["budget"])
        for name, row in before["results"].items():
            assert row["site_ids"] == after["results"][name]["site_ids"]
