"""S4 offline protocol tests. All run and replay files are isolated under tmp_path."""
import json
from dataclasses import replace
from pathlib import Path
from statistics import mean, stdev

import pytest

from src import experiments as exp
from src import run_store as store
from src.solvers import llm_client


def execute(tmp_path, **kwargs):
    return exp.run_full_benchmark(tmp_path, **dict(
        dict(mode="scripted", profile="rehearsal", num_runs=2, leg_iterations=1), **kwargs))


def replay(tmp_path, source):
    return exp.run_full_benchmark(tmp_path, mode="replay", source=source)


def test_resume_and_backend_isolation(tmp_path, monkeypatch):
    calls = []
    original = llm_client.scripted_response
    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(llm_client, "scripted_response", counted)
    def forbidden(*args, **kwargs):
        pytest.fail("Live client constructed during offline work")
    monkeypatch.setattr(llm_client, "GeminiLLMClient", forbidden)
    serial = execute(tmp_path)
    assert len(calls) == 6
    calls.clear()
    interrupted = execute(tmp_path, stop_after=4)
    assert not interrupted["meta"]["complete"] and 0 < len(calls) < 6
    source = interrupted["run_dir"]
    with pytest.raises(ValueError, match="missing"):
        replay(tmp_path, source)
    parallel = execute(tmp_path, workers=3, source=source)
    assert parallel["meta"]["cache_hits"] == 4
    assert parallel["meta"]["complete"] and len(calls) == 6
    assert parallel["meta"]["unique_executions"] == 7
    assert parallel["meta"]["reused_rows"] == 3
    assert parallel["meta"]["fresh_executions"] == 3
    assert serial["run_dir"] != source
    assert serial["raw"].coverage.tolist() == parallel["raw"].coverage.tolist()
    log = source / "journal.jsonl"
    previous = log.read_bytes()
    restored = replay(tmp_path, source)
    assert restored["meta"]["cache_hits"] == 7 and restored["meta"]["fresh_executions"] == 0
    assert restored["run_dir"] != source and log.read_bytes() == previous and len(calls) == 6
    assert restored["summary"].equals(parallel["summary"])
    # Read terminal values directly, bypassing the row serializer and pandas aggregation.
    terminals = {}
    for line in previous.splitlines():
        event = json.loads(line)["event"]
        if event["kind"] == "finish":
            terminals[event["execution_id"]] = event["result"]
    assert len(terminals) == 7 and restored["meta"]["fresh_requests"] == 0
    for _, g in restored["summary"].iterrows():
        subset = [r for r in restored["raw"].to_dict("records")
                  if all(r[k] == g[k] for k in exp.GROUP)]
        assert g.successful == len(subset)
        for name, field in (("coverage", "coverage"), ("alignment", "advice_alignment"),
                            ("runtime", "runtime_sec"), ("gini", "equity_gini"),
                            ("coverage_pct", "coverage_pct"), ("opt_ratio", "coverage_ratio_to_opt")):
            records = [terminals[r["execution_id"]] for r in subset]
            values = [r["coverage"]/r["optimum"] if name == "opt_ratio" else r[field] for r in records]
            assert g[name+"_mean"] == pytest.approx(mean(values))
            if len(values) > 1:
                assert g[name+"_std"] == pytest.approx(stdev(values))
    for change in [dict(mode="simulation"), dict(leg_iterations=2), dict(num_runs=4)]:
        with pytest.raises(ValueError):
            execute(tmp_path, source=source, **change)
    assert len(calls) == 6


def test_alpha_one_provenance(tmp_path):
    out = execute(tmp_path)
    data = out["raw"]
    greedy = data[data.method == "Greedy"]
    assert len(greedy) == 2 and greedy.execution_id.nunique() == 1
    assert greedy.runtime_sec.nunique() == 1 and greedy.runtime_sec.iloc[0] > 0
    assert set(greedy.llm_backend) == {"deterministic"} and greedy.rng_seed.isna().all()
    assert set(greedy.alpha) == {1} and set(greedy.replicate_id) == {0}
    assert not len(data[(data.alpha == 1) & data.method.str.startswith("LEG")])
    assert data.rng_seed.isna().all()
    assert not out["meta"]["publication_ready"]


def test_checkpoint_mismatch_and_corruption(tmp_path, monkeypatch):
    out = execute(tmp_path)
    source = out["run_dir"]
    journal = source / "journal.jsonl"
    original = journal.read_bytes()
    records = [json.loads(line) for line in original.splitlines()]
    def alter(mutator, reseal=True):
        entries = [json.loads(line)["event"] for line in original.splitlines()]
        final = next(e for e in entries if e["kind"] == "finish" and e["result"]["method"] == "LEG-Verbal")
        key = final["execution_id"]
        receipt = source/"receipts"/key
        prior = receipt.read_bytes()
        mutator(final)
        journal.write_bytes(store.encode_events(entries))
        if reseal:
            # Isolate semantic checks from the file-integrity checks.
            related = [e for e in entries if e["execution_id"] == key]
            receipt.write_bytes(store.canonical(store.digest(related)))
        with pytest.raises(ValueError):
            replay(tmp_path, source)
        receipt.write_bytes(prior)
    for change in [dict(coverage=1), dict(validation_passed=1), dict(validation_passed="False"),
                   dict(optimum=1), dict(iterations_history=[]), dict(guarantee_status="unavailable"),
                   dict(coverage_pct=0), dict(runtime_sec=-1)]:
        alter(lambda final: final["result"].update(change))
    alter(lambda final: final.update(state="failed"))
    alter(lambda final: final["result"].update(notes="different repair record"))
    alter(lambda final: final["result"]["params"].update(random_seed=0))
    alter(lambda final: final["result"]["iterations_history"][1].update(unplanned_field=True))
    alter(lambda final: final["result"].update(runtime_sec=123.456), reseal=False)
    alter(lambda final: final.update(execution_id="other"))
    for broken in (original[:-7], original + original.splitlines(True)[-1],
                   original.replace(b'{"event":', b'{"event":null,"event":', 1),
                   store.encode_events([r["event"] for r in records] + [records[-1]["event"]])):
        journal.write_bytes(broken)
        with pytest.raises(ValueError):
            replay(tmp_path, source)
    journal.write_bytes(original)
    load = store.load_israel_instance
    def modified(field):
        def loader(**kwargs):
            inst = load(**kwargs)
            if field == "coordinate":
                inst.localities[0] = replace(inst.localities[0], lat=1)
            elif field == "advice":
                inst.advice_items[0].params["min_count"] = 100
            else:
                inst.localities.reverse()
            return inst
        return loader
    for field in ("order", "coordinate", "advice"):
        monkeypatch.setattr(store, "load_israel_instance", modified(field))
        with pytest.raises(ValueError):
            replay(tmp_path, source)
    monkeypatch.setattr(store, "load_israel_instance", load)
    monkeypatch.setattr(store, "PROMPT_VERSION", "changed")
    with pytest.raises(ValueError):
        replay(tmp_path, source)


def test_uncertain_interruption_never_redrawn(tmp_path, monkeypatch):
    calls = []
    def interrupt(*args, **kwargs):
        calls.append(1)
        raise KeyboardInterrupt
    monkeypatch.setattr(llm_client, "scripted_response", interrupt)
    with pytest.raises(KeyboardInterrupt):
        execute(tmp_path)
    source = next((tmp_path/"scripted").iterdir())
    for operation in (execute, replay):
        with pytest.raises(ValueError, match="uncertain"):
            operation(tmp_path, source=source)
    assert calls == [1]
    monkeypatch.undo()
    out = execute(tmp_path, source=source, recover_interrupted=True)
    assert out["meta"]["interrupted_recovered"] == 1 and out["meta"]["technical_failures"] == 1
    assert out["raw"].failure.dropna().unique().tolist() == ["interrupted"]
    assert replay(tmp_path, source)["meta"]["technical_failures"] == 1


@pytest.mark.parametrize("response,reason", [
    ("", "empty"), ("{bad", "malformed"), ('{"North":1}', "proposal"),
    ("rate-limit", "exhausted"), ("timeout", "uncertain"), ("other", "uncertain")])
def test_provider_failure_evidence(tmp_path, monkeypatch, response, reason):
    def bad(*args, **kwargs):
        if response == "rate-limit":
            raise llm_client.ProviderError("rate_limit", code=429)
        if response in ("timeout", "other"):
            raise (TimeoutError if response == "timeout" else RuntimeError)("SECRET")
        return response
    monkeypatch.setattr(llm_client, "scripted_response", bad)
    out = execute(tmp_path, num_runs=1)
    journal = (out["run_dir"] / "journal.jsonl").read_text()
    assert reason in journal.lower() and "SECRET" not in journal
    assert not out["meta"]["publication_ready"] and out["meta"]["failed_executions"] == 2
    assert replay(tmp_path, out["run_dir"])["meta"]["failed_executions"] == 2


def test_archive_dry_run_and_live_guards(tmp_path, monkeypatch):
    historical = Path(exp.ROOT) / "results"
    before = {p: p.read_bytes() for p in historical.iterdir() if p.is_file()}
    monkeypatch.setattr(llm_client, "GeminiLLMClient", lambda *a, **kw: pytest.fail("live"))
    archived = exp.run_full_benchmark(tmp_path)
    assert archived["meta"]["reconciled"] == 142 and not archived["meta"]["publication_ready"]
    assert execute(tmp_path, dry_run=True)["meta"]["fresh_executions"] == 0
    with pytest.raises(PermissionError):
        execute(tmp_path, mode="live")
    with pytest.raises(ValueError):
        execute(historical / "unsafe")
    assert before == {p: p.read_bytes() for p in historical.iterdir() if p.is_file()}


@pytest.mark.parametrize("mode,label", [("simulation", "Offline simulation"), ("scripted", "Scripted test")])
def test_simulated_publication_labels(tmp_path, mode, label, monkeypatch):
    from src import publication, visualization
    from src.figure_data import map_data
    from scripts import build_presentation_he, build_report_pdf
    out = execute(tmp_path, mode=mode, num_runs=1)
    assert out["meta"]["evidence_label"] == label
    assert out["meta"]["gemini_model"] is None
    stochastic = out["raw"][out["raw"].method.str.startswith("LEG")]
    if mode == "simulation":
        assert set(stochastic.rng_seed) == {100}
    else:
        assert stochastic.rng_seed.isna().all()
    assert set(out["summary"].evidence_label) == {label}
    assert publication.frame_label(out["raw"]) == label
    with pytest.raises(ValueError):
        publication.frame_label(out["raw"].assign(backend_mode="live"))
    html = tmp_path/"map.html"
    instance = out["instance_default"]
    from src.solvers.leg import run_leg
    from src.solvers.llm_client import SimulatedLLMClient
    res = run_leg(instance, 2, 0, 1, SimulatedLLMClient(), iterations=1)
    res.params["llm_backend"] = stochastic.llm_backend.iloc[0]
    maps = map_data(instance, {"LEG-Verbal (a=0.0)": res})
    visualization.interactive_map(dict(map=maps, notes=dict(single="note"))).save(str(html))
    text = html.read_text()
    assert label in text and "Gemini" not in text and "b=15" not in text
    for builder in (build_report_pdf, build_presentation_he):
        monkeypatch.setattr(builder, "RESULTS_DIR", out["output_dir"])
        monkeypatch.setattr(builder, "OUT_PPTX" if builder is build_presentation_he else "OUT_PDF",
                            tmp_path/"must-not-generate")
        with pytest.raises(ValueError, match="evidence"):
            builder.main()


def test_evidence_redaction_and_backoff(tmp_path, monkeypatch):
    from types import SimpleNamespace
    events = []
    attempts = []
    def scripted(kind, kwargs):
        attempts.append(kind)
        if len(attempts) == 1:
            raise llm_client.ProviderError("rate_limit", code=429)
        return '{"allocation":{"A":1},"rationale":"SECRET"}'
    monkeypatch.setattr(llm_client, "scripted_response", scripted)
    client = llm_client.RecordedClient(
        dict(mode="scripted", max_attempts=3, min_interval_sec=0),
        None, lambda kind, **info: events.append((kind, info)))
    assert client.propose_district_allocation(iteration=1, instance=SimpleNamespace(districts=["A"]),
                                               prompt="SECRET")[0] == {"A":1}
    assert [e[1]["outcome"] for e in events if e[0] == "response"] == ["rate_limit", "ok"]
    # The reply text is saved in full with its digest. Prompts and errors are not.
    saved = events[-1][1]
    assert saved["text"] == '{"allocation":{"A":1},"rationale":"SECRET"}'
    assert saved["response_sha256"] == llm_client.text_digest(saved["text"])
    assert "SECRET" not in str(events[:-1])
    info = llm_client._response_metadata(SimpleNamespace(
        model_version="gemini-test-1", response_id="SECRET",
        usage_metadata=SimpleNamespace(total_token_count=50, prompt_token_count=20, key="SECRET")))
    assert info["usage"] == {"total_token_count":50, "prompt_token_count":20}
    assert info["model_revision"] == "gemini-test-1" and "SECRET" not in str(info)
    with pytest.raises(PermissionError):
        llm_client.GeminiLLMClient("gemini-test")


def test_exclusive_journal_and_plan_safety(tmp_path):
    out = execute(tmp_path, stop_after=0)
    with store.journal(out["run_dir"], False):
        with pytest.raises(BlockingIOError):
            with store.journal(out["run_dir"], False):
                pytest.fail("Two writers")
    plan = exp.run_full_benchmark(tmp_path, mode="simulation", dry_run=True)
    assert plan["meta"]["planned_rows"] == 142
    assert plan["meta"]["planned_executions"] == 105
    assert set(plan["manifest"]["protocol"]["graphs"]) == {"8","15","25"}
    assert not (tmp_path/"simulation").exists()


def test_failed_solver_replay_and_fresh_isolation(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from src.solvers import ilp
    monkeypatch.setattr(ilp, "milp", lambda **kw: SimpleNamespace(
        status=1, success=False, message="Time limit", x=None, fun=None))
    out = execute(tmp_path, num_runs=1)
    assert out["meta"]["failed_executions"] == 2
    assert not out["meta"]["publication_ready"]
    old = (out["run_dir"]/"journal.jsonl").read_bytes()
    restored = replay(tmp_path, out["run_dir"])
    assert restored["meta"]["failed_executions"] == 2
    assert restored["meta"]["fresh_requests"] == 0
    another = execute(tmp_path, num_runs=1)
    assert set(out["raw"].execution_id).isdisjoint(another["raw"].execution_id)
    assert old == (out["run_dir"]/"journal.jsonl").read_bytes()


def test_seed_identity_and_manifest_tamper(tmp_path):
    out = execute(tmp_path, mode="simulation", num_runs=1, base_seed=81, stop_after=1)
    folder = out["run_dir"]
    with pytest.raises(ValueError):
        execute(tmp_path, mode="simulation", num_runs=1, base_seed=82, source=folder)
    manifest = folder/"manifest.json"
    data = json.loads(manifest.read_bytes())
    data["config"]["mode"] = "live"
    manifest.write_bytes(store.canonical(data))
    with pytest.raises(ValueError):
        replay(tmp_path, folder)
