"""The portable check. A small fake run goes through the real program, then single parts of it are changed.

The fake run uses 35 localities, invented model replies and a fake network. The real raw run is not needed.
"""
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import httpx2
import pytest

from scripts import verify_results as check
from src import experiments as exp
from src import run_store as store
from src.data_loader import load_israel_instance
from src.experiment_protocol import FINAL_LIMITS, FINAL_MODEL
from src.figure_data import figure_data
from tests.test_live_protocol import KEY, World, error_body

ROOT = Path(__file__).resolve().parents[1]


class Provider(World):
    """Changing proposals. The first request fails with a server error, the second one gets a broken reply."""

    def handle(self, request):
        assert request.url.host == "generativelanguage.googleapis.com"
        self.requests.append(request)
        number, asks = len(self.requests), json.loads(request.content)["generationConfig"]
        if number == 1:
            return httpx2.Response(503, json=error_body(503), request=request)
        plan = dict(zip(self.districts, (3, 2, 2, 2, 2, 2, 2)))
        for step in range(number % 5):  # Sometimes more than two moves, so that the program must repair it.
            plan[self.districts[(number+step) % 7]] += 1
            plan[self.districts[(number+3*step+3) % 7]] -= 1
        text = json.dumps(dict(allocation=plan, rationale="invented")) if "responseMimeType" in asks else f"Feedback {number}"
        body = {"candidates": [{"content": {"role": "model", "parts": [{"text": "broken" if number == 2 else text}]},
                                "finishReason": "STOP"}], "modelVersion": FINAL_MODEL, "responseId": f"fake-{number}"}
        return httpx2.Response(200, json=body, request=request)


@pytest.fixture(scope="module")
def fake(tmp_path_factory):
    """A folder like the extracted ZIP, and the description of its run."""
    root = tmp_path_factory.mktemp("fake")/"a folder with spaces"
    for name in ("data/advice", "data/frozen/s1-2024-v1", "final/results"):
        (root/name).mkdir(parents=True)
    shutil.copy(ROOT/check.ADVICE, root/check.ADVICE)
    with open(ROOT/check.DATA, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    small = [r for d in sorted({r["district"] for r in rows}) for r in [r for r in rows if r["district"] == d][:5]]
    with open(root/check.DATA, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(small)
    data_sha = store.sha((root/check.DATA).read_bytes())

    def inputs(radii):
        instances = {r: load_israel_instance(root/check.DATA, root/check.ADVICE, r) for r in radii}
        graphs = {f"{r:g}": dict(graph_sha256=store.sha("".join(
            f"{x.localities[i].locality_id}:{','.join(x.localities[j].locality_id for j in sorted(cells))}\n"
            for i, cells in enumerate(x.coverage_sets)).encode())) for r, x in instances.items()}
        return instances, dict(dataset="fake", dataset_sha256=data_sha, advice_file_sha256=check.FINAL["advice_sha"],
                               graphs=graphs, implementation=store.code_identity())

    with pytest.MonkeyPatch.context() as patch:
        provider = Provider()
        provider.districts = sorted({r["district"] for r in small})
        patch.setenv("GEMINI_API_KEY", KEY)
        patch.setattr(httpx2.HTTPTransport, "handle_request", lambda self, request: provider.handle(request))
        patch.setattr(store, "frozen_inputs", inputs)
        patch.setattr(store, "AUTHORIZATIONS", root/"auth")
        patch.setattr(store.os, "fsync", lambda _: None)
        for name in ("ticks", "clock", "pause"):
            patch.setattr(store, name, getattr(provider, name))
        limits = dict(mode="live", num_runs=10, leg_iterations=5, authorize_live=True, gemini_model=FINAL_MODEL,
                      min_interval_sec=5., authorization_id="offline", timeout_ms=60000, daily_limit=450, **FINAL_LIMITS)
        out = exp.run_full_benchmark(root/"runs", **limits)
        while out["meta"]["pause_reason"]:
            provider.next_day()
            out = exp.run_full_benchmark(root/"runs", source=out["run_dir"], **limits)
        assert out["meta"]["publication_ready"], out["meta"]
        store.create(out["output_dir"]/"figure_data.json", store.canonical(figure_data(out)))
    for path in out["output_dir"].iterdir():
        shutil.copy(path, root/"final/results")
    for name in (n for n in check.FINAL["files"] if not (root/"final/results"/n).exists()):
        (root/"final/results"/name).write_bytes(b"\x89PNG\r\n\x1a\n invented" if name.endswith("png") else b"<p>\nInvented map\n</p>\n")
    files = {p.name: store.sha(p.read_bytes()) for p in (root/"final/results").iterdir()}
    for name in store.code_identity():
        (root/name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT/name, root/name)
    counts = dict(runs=106, requests=len(provider.requests), replies=len(provider.requests)-1, valid_leg=90, failed_leg=1,
                  plans=645, table_rows=144)  # The failed run is in two table groups.
    return root, check.FINAL | dict(run=out["run_dir"].name, manifest_sha=None, journal_sha=None, data_sha=data_sha,
                                    counts=counts, files=files)


@pytest.fixture
def copy(fake, tmp_path):
    root, final = fake
    return Path(shutil.copytree(root, tmp_path/"another folder")), final


def result(root, final):
    lines = []
    return check.verify(root, final=final, say=lines.append), "\n".join(lines)


def rewrite(root, final, change):
    """Change one event, then repair the hash chain, claim and receipt. Only the content is wrong afterwards."""
    folder = root/"runs/live"/final["run"]
    events = [json.loads(line)["event"] for line in (folder/"journal.jsonl").read_bytes().splitlines()]
    key = change(events)["execution_id"]
    lines, previous = [], ""
    for event in events:
        previous = check.digest([previous, event])
        lines.append(check.canonical(dict(event=event, sha256=previous)) + b"\n")
    (folder/"journal.jsonl").write_bytes(b"".join(lines))
    own = [e for e in events if e["execution_id"] == key]
    (folder/"claims"/key).write_bytes(check.canonical(own[0]))
    (folder/"receipts"/key).write_bytes(check.canonical(check.digest(own)))


def valid_leg(events):
    """A LEG-Verbal run. In LEG-Quantitative the saved feedback repeats the scores, so a change is found even earlier."""
    return next(e for e in events if e["kind"] == "finish" and e["result"]["iterations_history"]
                and e["result"]["method"] == "LEG-Verbal")


def test_valid_run_passes_and_nothing_is_written(fake):
    root, final = fake
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    code, text = result(root, final)
    assert code == 0, text
    assert "ALL 13 CHECKS PASSED" in text and "all 11 files" in text and "FAIL" not in text and "MISSING" not in text
    assert "645 plans" in text and "90 valid and 1 failed LEG runs, 1 replacements" in text
    assert "1 server errors were repeated" in text and "solving the ILPs again" in text
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before


def test_windows_line_endings_pass(copy):
    root, final = copy
    for path in [root/check.DATA, root/check.ADVICE, *(root/"src").rglob("*.py"),
                 *(p for p in (root/"final/results").iterdir() if p.suffix != ".png")]:
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    code, text = result(root, final)
    assert code == 0, text


def test_missing_run_is_not_a_success(copy):
    root, final = copy
    shutil.rmtree(root/"runs")
    code, text = result(root, final)
    assert code == 2 and "MISSING" in text and "NOT confirmed" in text and "ALL" not in text


def swap(path, old, new):
    data = path.read_bytes()
    assert old in data
    path.write_bytes(data.replace(old, new, 1))


def changed_data(root, final):
    row = (root/check.DATA).read_bytes().splitlines()[1]
    swap(root/check.DATA, row, row + b"0")


def changed_advice(root, final):
    swap(root/check.ADVICE, b"min_count", b"max_count")


def changed_program(root, final):
    with open(root/"src/evaluator.py", "a") as file:
        file.write("# changed\n")


def broken_journal(root, final):
    swap(root/"runs/live"/final["run"]/"journal.jsonl", b"Feedback 9", b"Feedback 8")


def cut_journal(root, final):
    path = root/"runs/live"/final["run"]/"journal.jsonl"
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))


def missing_receipt(root, final):
    next((root/"runs/live"/final["run"]/"receipts").iterdir()).unlink()


def changed_claim(root, final):
    next((root/"runs/live"/final["run"]/"claims").iterdir()).write_bytes(b"{}")


def wrong_seed(root, final):
    def change(events):
        event = next(e for e in events if e["kind"] == "request")
        event["seed"] += 1
        return event
    rewrite(root, final, change)


def wrong_planned_seed(root, final):
    def change(events):
        event = next(e for e in events if e["kind"] == "start" and e["task"]["rng_seed"])
        event["task"]["rng_seed"] += 1
        return event
    rewrite(root, final, change)


def changed_reply(root, final):
    def change(events):
        event = next(e for e in events if e.get("outcome") == "ok" and e["operation"] == "feedback")
        event["text"] += "!"
        return event
    rewrite(root, final, change)


def in_history(field, new):
    def damage(root, final):
        def change(events):
            event = valid_leg(events)
            row = event["result"]["iterations_history"][2]
            row[field] = new(row[field])
            return event
        rewrite(root, final, change)
    return damage


def three_moves(old):
    names = sorted(old, key=old.get)
    return old | {names[-1]: old[names[-1]]-3, names[0]: old[names[0]]+3}


def in_table(name, column, new):
    def damage(root, final):
        path = root/"final/results"/name
        with open(path, encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
        row = next(r for r in rows if r.get(column))
        row[column] = new(row[column])
        with open(path, "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    return damage


def more(text):
    return repr(float(text)+.001)


def changed_figure(root, final):
    path = root/"final/results/figure_data.json"
    data = json.loads(path.read_bytes())
    data["alpha"][0]["alignment_mean"] += .001
    path.write_text(json.dumps(data))


def changed_setting(root, final):
    """A field that the comparison with the raw run does not read."""
    path = root/"final/results/experiment_config.json"
    data = json.loads(path.read_bytes())
    data["nominal_requests"] = 13
    path.write_text(json.dumps(data))


def repeated_column(root, final):
    """The usual reader keeps the last of two columns with one name, so the wrong first one would be hidden."""
    path = root/"final/results/experiment_summary.csv"
    head, *lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(["coverage_mean," + head, *("1," + line for line in lines)]) + "\n", encoding="utf-8")


def damaged_picture(root, final):
    path = root/"final/results/fig1_verbal_vs_quantitative.png"
    path.write_bytes(path.read_bytes()[:-1])


def changed_map(root, final):
    swap(root/"final/results/israel_allocation_map.html", b"</p>", b"<!-- changed --></p>")


def extra_file(root, final):
    (root/"final/results/notes.txt").write_text("extra")


def missing_picture(root, final):
    (root/"final/results/fig4_maps.png").unlink()


def symbolic_link(root, final):
    """The content is right, but it is not in the folder."""
    path = root/"final/results/fig2_alpha_tradeoff.png"
    path.rename(root/"moved.png")
    path.symlink_to(root/"moved.png")


@pytest.mark.parametrize("damage, message", [
    (changed_data, "Data and advice: data/frozen"),
    (changed_advice, "Data and advice: data/advice"),
    (changed_program, "src/evaluator.py: differs"),
    (broken_journal, "hash chain is broken"),
    (cut_journal, "Journal: receipt"),
    (missing_receipt, "receipts: 1 files are missing"),
    (changed_claim, "changed"),
    (wrong_seed, "wrong seed"),
    (wrong_planned_seed, "plan, rng_seed"),
    (changed_reply, "changed reply"),
    (in_history("coverage", lambda x: x+1), "iteration 2, coverage:"),
    (in_history("advice_alignment", lambda x: x+.001), "iteration 2, advice_alignment:"),
    (in_history("equity_gini", lambda x: x+.001), "iteration 2, equity_gini:"),
    (in_history("selected_indices", lambda x: [*x[:-1], x[0]]), "wrong number of different sites"),
    (in_history("desired_allocation", three_moves), "moves more than two stations"),
    (in_table("experiment_runs_raw.csv", "coverage", more), "Raw table: experiment_runs_raw.csv, line 2, coverage"),
    (in_table("experiment_summary.csv", "alignment_mean", more), "Summary table"),
    (in_table("experiment_summary.csv", "coverage_std", more), "Summary table"),
    (in_table("experiment_iterations.csv", "equity_gini", more), "Iteration table"),
    (changed_figure, "Figure data"),
    # Small numbers: found by the recalculation. The real numbers are larger, and there the fingerprint finds it.
    (in_table("experiment_runs_raw.csv", "coverage", lambda x: f"{float(x)+.005:.3f}"), "experiment_runs_raw.csv"),
    (in_table("experiment_runs_raw.csv", "record_check_sec", more), "experiment_runs_raw.csv: differs"),
    (changed_setting, "experiment_config.json: differs"),
    (repeated_column, "experiment_summary.csv: differs"),
    (damaged_picture, "fig1_verbal_vs_quantitative.png: differs"),
    (changed_map, "israel_allocation_map.html: differs"),
    (extra_file, "unexpected: notes.txt"),
    (missing_picture, "unexpected: fig4_maps.png"),
    (symbolic_link, "fig2_alpha_tradeoff.png: is a symbolic link"),
], ids=lambda x: getattr(x, "__name__", None))
def test_one_change_is_found(copy, damage, message):
    root, final = copy
    damage(root, final)
    code, text = result(root, final)
    assert code == 1 and "FAIL" in text and "CHECK FAILED" in text and "ALL" not in text
    assert message in text, text


def test_only_the_real_final_run_is_accepted(copy):
    """The command line version knows the hashes of the real run. A fake run cannot pass it."""
    root, final = copy
    assert result(root, check.FINAL)[0] == 1
    assert result(root, final | dict(journal_sha="0"*64))[0] == 1
    assert result(root, final | dict(counts=final["counts"] | dict(requests=891)))[0] == 1


def test_standard_library_only(tmp_path):
    """-I and -S hide the installed packages and the project folder. The copy has no data, so it must fail."""
    script = tmp_path/"a b/scripts/verify_results.py"
    script.parent.mkdir(parents=True)
    shutil.copy(check.__file__, script)
    done = subprocess.run([sys.executable, "-I", "-S", "-B", str(script)], cwd=tmp_path, capture_output=True, text=True)
    assert done.returncode == 1 and "FAIL  Data and advice" in done.stdout and not done.stderr
