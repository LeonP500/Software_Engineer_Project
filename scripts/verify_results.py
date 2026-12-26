"""Check the saved final run and the published results. Portable, offline and read-only.

    python scripts/verify_results.py                 checks runs/live/RUN_ID and final/results/
    python scripts/verify_results.py --run FOLDER    uses a run folder in another place

It needs only Python (3.9 or newer) without packages. It does not use the project code in src/.
All measures are calculated again with separate code, partly with other formulas.
At the end, all 11 files in final/results/ must be the reviewed ones: their SHA-256 values are fixed below.
Exit code 0: everything passed. 1: a check failed. 2: the raw run is missing, so nothing is confirmed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, ADVICE = "data/frozen/s1-2024-v1/localities.csv", "data/advice/expert_advice_v2.json"
EARTH_RADIUS_KM = 6371.0088
BASE = (15., 15)  # Radius and stations of the base case.
BASELINES = ("Exact-ILP", "Greedy", "Equity-ILP")
MODEL_FAILURES = ("empty", "malformed", "truncated")
MEASURES = ("coverage", "coverage_pct", "advice_alignment", "equity_gini")
NOT_CHECKED = """Not checked here:
  - solving the ILPs again (only their saved certificates and objective values are checked)
  - choosing the sites again with Greedy and GuidedGreedy
  - the prompt texts (the run keeps only their digests)
  - drawing the pictures and the map again (only that the files are the reviewed ones)
  - the private authorization record, which is not in the ZIP
  - Google's own count of our requests"""

# What the final run must be. Configurations are (method, radius, stations, alpha). Never reorder them:
# the position gives the seed, 1000 x position + replicate. A number in a group points to a configuration.
FINAL = dict(
    run="2a9697594dc747149f4f0c36a9dd9e68",
    manifest_sha="164c28464333874e3c0819932fa02bf6a1be12585a621e31272bd0cf60aa0660",
    journal_sha="4da31022356fa32b4c5766841f092f38a54cb6f85fb5ab8661695b6cce3db646",
    data_sha="50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85",
    advice_sha="9e3e003c9f3fadf0b759064ea9b66075adf82d5a46494324d3f07097b992cd16",
    configurations=(
        ("LEG-Verbal", 15., 15, 0.), ("LEG-Quantitative", 15., 15, 0.), ("LEG-Verbal", 15., 15, .25),
        ("LEG-Verbal", 15., 15, .5), ("LEG-Verbal", 15., 15, .75), ("LEG-Verbal", 15., 10, .5),
        ("LEG-Verbal", 15., 20, .5), ("LEG-Verbal", 8., 15, .5), ("LEG-Verbal", 25., 15, .5)),
    groups=(
        ("exp1_feedback", ((BASELINES, 15., 15), 0, 1)),
        ("exp2_alpha", (0, 2, 3, 4, (("Greedy",), 15., 15))),
        ("exp3_budget", ((BASELINES, 15., 10), 5, (BASELINES, 15., 15), 3, (BASELINES, 15., 20), 6)),
        ("exp4_radius", ((BASELINES, 8., 15), 7, (BASELINES, 15., 15), 3, (BASELINES, 25., 15), 8))),
    counts=dict(runs=107, requests=891, replies=856, valid_leg=90, failed_leg=2, plans=645, table_rows=144),
    # SHA-256 of the files in final/results/ at commit f4acd71, which was checked separately (S8_AUDIT_CORRECTIONS.md).
    # Never fill these in from the folder that is being checked. New results need a new review first.
    files={
        "experiment_config.json": "2dc19c87e2e8de7004ad2630a12c68ded9aa35b9866a4ca39594ec872a3e6490",
        "experiment_iterations.csv": "13c29c679a30fc9e0b25f55491a01ec0bd2c2ff99ecfc0816e58e213f7f02b88",
        "experiment_runs_raw.csv": "b36df65759107bb2e2a29ad1067f56235a10645ed0fab4b092c86115b2e3ba42",
        "experiment_summary.csv": "431dc1060fcb95f7e44bca4d2790263fbe678aa54c70867d62ffe337386f9ef9",
        "fig1_verbal_vs_quantitative.png": "49a9933a8532d70d7ed0d0a4bdcce0e75380d1dc7ef208c1492a9f17af3592c0",
        "fig2_alpha_tradeoff.png": "30c53295043aa11f3d43b8f4a2e29bfec70c271598e0362925263d02430add6f",
        "fig3_budget_and_radius_comparison.png": "9d6e4470ca53e3a0807483735329e07bc580f36205f7c72b65b94902b518145d",
        "fig4_maps.png": "79ab8dfc988cdf40451c965abf888afd9613f46a64822a088aa0f39ea2d815da",
        "fig4_spatial_and_district_comparison.png": "f04344365e1b0cf4501a0345c3dcb89f82a24cd887c151003d8ee57145ab7cc1",
        "figure_data.json": "42cd1f2dc219359aefe4c4821542babb14e52370db37df3e1eca838f045ab7e4",
        "israel_allocation_map.html": "6607d54929efe5a855b5ca77d56ecdc8405c0f6ea76549957c0dd9830689aeeb",})


class Problem(Exception):
    """A check failed."""


class Missing(Exception):
    """The raw run is not here."""


def require(condition, message):
    if not condition:
        raise Problem(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def text_sha(path):
    """Git on Windows may change the line endings of a text file. The content is what counts."""
    return sha(path.read_bytes().replace(b"\r\n", b"\n"))


def canonical(value):
    """The exact JSON form that the run used for its digests."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha(canonical(value))


def decode(data, name):
    value = json.loads(data)
    require(canonical(value) == data, f"{name}: changed or malformed JSON")
    return value


def sample_sd(values):
    """The sample standard deviation. One value has none, and the tables leave it empty."""
    return statistics.stdev(values) if len(values) > 1 else None


def match(found, expected, where):
    """Compare nested values. Numbers may differ only by rounding in the last digits (1e-9)."""
    if isinstance(expected, dict):
        require(isinstance(found, dict) and set(found) == set(expected), f"{where}: different fields")
        for key in expected:
            match(found[key], expected[key], f"{where}, {key}")
    elif isinstance(expected, (list, tuple)):
        require(isinstance(found, list) and len(found) == len(expected), f"{where}: different length")
        for k, (a, b) in enumerate(zip(found, expected)):
            match(a, b, f"{where}, item {k+1}")
    elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
        number = isinstance(found, (int, float)) and not isinstance(found, bool)
        require(number and math.isclose(found, expected, rel_tol=1e-9, abs_tol=1e-9),
                f"{where}: {found} instead of {expected}")
    else:
        require(type(found) is type(expected) and found == expected, f"{where}: {found!r} instead of {expected!r}")


# ---------------------------------------------------------------- data and measures

class Instance:
    """The localities, the advice, and which localities each site reaches."""

    def __init__(self, root):
        with open(root/DATA, encoding="utf-8-sig", newline="") as file:
            self.rows = list(csv.DictReader(file))
        self.ids = [r["locality_id"] for r in self.rows]
        self.people = [int(r["population"]) for r in self.rows]
        self.old = [int(r["elderly_65plus"]) for r in self.rows]
        self.district = [r["district"] for r in self.rows]
        self.districts = sorted(set(self.district))
        self.total = sum(self.people)
        self.advice = json.loads((root/ADVICE).read_text(encoding="utf-8"))["advice_items"]
        self.points = []
        for row in self.rows:
            lat, lon = math.radians(float(row["lat"])), math.radians(float(row["lon"]))
            self.points.append((math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat)))
        self.reach = {}

    def add_radius(self, radius):
        """Compare straight lines through the globe. This gives the same circles as distances on its surface."""
        limit = 2*math.sin(radius/(2*EARTH_RADIUS_KM))
        self.reach[radius] = [[j for j, q in enumerate(self.points) if math.dist(p, q) <= limit] for p in self.points]

    def graph_sha(self, radius):
        lines = (self.ids[i] + ":" + ",".join(self.ids[j] for j in sites) + "\n"
                 for i, sites in enumerate(self.reach[radius]))
        return sha("".join(lines).encode())

    def by_district(self, values, chosen=None):
        totals = dict.fromkeys(self.districts, 0)
        for i in range(len(self.rows)) if chosen is None else chosen:
            totals[self.district[i]] += values[i]
        return totals

    def measure(self, sites, radius):
        """Every measure of a plan, from its list of sites."""
        covered = set().union(*(self.reach[radius][i] for i in sites))
        coverage = sum(self.people[i] for i in covered)
        counts = self.by_district([1]*len(self.rows), sites)
        inside, all_people = self.by_district(self.people, covered), self.by_district(self.people)
        rates = [inside[d]/all_people[d] for d in self.districts]
        spread = sum(abs(a-b) for a in rates for b in rates)
        scores = {a["advice_id"]: round(self.score(a["rule_type"], a["params"], counts), 6) for a in self.advice}
        return dict(coverage=coverage, coverage_pct=100*coverage/self.total, district_allocation=counts,
                    advice_breakdown=scores, advice_alignment=sum(scores.values())/len(scores),
                    equity_gini=spread/(2*len(rates)*sum(rates)) if spread else 0.)

    def score(self, rule, p, counts):
        """One advice score between 0 and 1."""
        total = sum(counts.values())
        if rule == "min_facilities":
            value = counts[p["district"]]/p["min_count"]
        elif rule == "min_group_share":
            value = sum(counts[d] for d in p["districts"])/total/p["min_share"]
        elif rule == "max_group_share":
            value = (1 - sum(counts[d] for d in p["districts"])/total)/(1 - p["max_share"])
        elif rule == "min_every_district":
            value = sum(min(1, n/p["min_each"]) for n in counts.values())/len(counts)
        elif rule == "compare_districts":
            short = p["margin"] - counts[p["higher_district"]] + counts[p["lower_district"]]
            value = 1 - short/(p["margin"] + max(2, total/4))
        elif rule == "max_disparity":
            gap = max(counts.values()) - min(counts.values())
            value = 1 - (gap - p["max_gap"])/max(1, total - p["max_gap"])
        elif rule == "proportional_to_elderly":
            old, everyone = self.by_district(self.old), sum(self.old)
            value = sum(min(counts[d]/total, old[d]/everyone) for d in counts)
        else:
            raise Problem(f"unknown advice rule {rule}")
        return max(0., min(1., value))

    def equity_value(self, sites, radius):
        """Objective of Equity-ILP: age 65+ counts 3 times, North and South count 2 times."""
        covered = set().union(*(self.reach[radius][i] for i in sites))
        return sum((self.people[i] + 2*self.old[i])*(2 if self.district[i] in ("North", "South") else 1) for i in covered)


# ---------------------------------------------------------------- plan of the experiment

def is_leg(task):
    return task["method"].startswith("LEG-")


def memberships(final, replicates, baselines=True):
    """All (table group, task) pairs in the planned order. A task can be in several groups but runs once."""
    rows = []
    for group, items in final["groups"]:
        for item in items:
            if isinstance(item, int):
                method, radius, budget, alpha = final["configurations"][item]
                rows += [(group, dict(method=method, radius=radius, budget=budget, alpha=alpha, beta=1., replicate=r,
                                      rng_seed=1000*(item+1) + r)) for r in replicates]
            elif baselines:
                names, radius, budget = item
                rows += [(group, dict(method=m, radius=radius, budget=budget, alpha=1., beta=1., replicate=0,
                                      rng_seed=None)) for m in names]
    return rows


def run_order(rows):
    """Exact-ILP first, then the other baselines, then run 1 of every configuration, run 2, and so on."""
    unique = {canonical(task): task for _, task in rows}.values()
    return sorted(unique, key=lambda t: (t["method"] != "Exact-ILP", is_leg(t), t["replicate"]))


class Check:
    """The checks in order. Each one returns the text for its PASS line."""

    def __init__(self, root, run, final):
        self.root, self.run, self.final = root, run, final
        self.results = root/"final/results"

    def data(self):
        for name, expected in ((DATA, self.final["data_sha"]), (ADVICE, self.final["advice_sha"])):
            require(text_sha(self.root/name) == expected, f"{name}: the file was changed")
        self.inst = Instance(self.root)
        return (f"{len(self.inst.rows):,} localities, {self.inst.total:,} residents, "
                f"{len(self.inst.advice)} advice sentences, both files unchanged")

    def manifest(self):
        path = self.run/"manifest.json"
        if not path.is_file() or not (self.run/"journal.jsonl").is_file():
            raise Missing
        data = path.read_bytes()
        require(self.final["manifest_sha"] in (None, sha(data)), "manifest.json was changed")
        self.info = decode(data, "manifest.json")
        self.config, protocol = self.info["config"], self.info["protocol"]
        require(self.info["run_id"] == self.final["run"], "this is not the final run")
        require(protocol["dataset_sha256"] == self.final["data_sha"]
                and protocol["advice_file_sha256"] == self.final["advice_sha"], "the run used other data or advice")
        for name, expected in protocol["implementation"].items():
            require((self.root/name).is_file() and text_sha(self.root/name) == expected,
                    f"{name}: differs from the program that made the run")
        for radius, graph in protocol["graphs"].items():
            self.inst.add_radius(float(radius))
            require(self.inst.graph_sha(float(radius)) == graph["graph_sha256"], f"other coverage areas at {radius} km")
        self.plan = memberships(self.final, range(1, self.config["num_runs"]+1))
        first = self.config["num_runs"] + 1
        self.spares = memberships(self.final, range(first, first+self.config["max_replacements"]), baselines=False)
        whole = dict(memberships=self.plan, replacements=self.spares, order=run_order(self.plan),
                     replacement_order=run_order(self.spares))
        require(digest(whole) == self.info["schedule_sha256"], "the planned runs or seeds are different")
        seeds = [t["rng_seed"] for t in run_order(self.plan + self.spares) if is_leg(t)]
        require(len(set(seeds)) == len(seeds), "two planned runs share a seed")
        return (f"{len(protocol['implementation'])} program files unchanged, coverage areas equal at "
                f"{len(protocol['graphs'])} radii, {len(seeds)} planned seeds")

    def journal(self):
        data = (self.run/"journal.jsonl").read_bytes()
        require(data.endswith(b"\n"), "the journal is cut off")
        previous, self.events, last = "", {}, None
        for number, line in enumerate(data[:-1].split(b"\n"), 1):
            record = decode(line, f"journal line {number}")
            event = record["event"]
            previous = digest([previous, event])
            require(record == dict(event=event, sha256=previous), f"journal line {number}: the hash chain is broken")
            key = event["execution_id"]
            require(key == last or key not in self.events, f"journal line {number}: mixed runs")
            self.events.setdefault(key, []).append(event)
            last = key
        require(self.final["journal_sha"] in (None, sha(data)), "journal.jsonl is not the journal of the final run")
        for folder in ("claims", "receipts"):
            names = {p.name for p in (self.run/folder).iterdir()} if (self.run/folder).is_dir() else set()
            wrong = names ^ set(self.events)
            require(not wrong, f"{folder}: {len(wrong)} files are missing or unexpected")
        for key, events in self.events.items():
            require((self.run/"claims"/key).read_bytes() == canonical(events[0]), f"claim {key[:12]}: changed")
            require((self.run/"receipts"/key).read_bytes() == canonical(digest(events)), f"receipt {key[:12]}: changed")
        return f"{number:,} linked entries, {len(self.events)} claims and {len(self.events)} receipts match"

    def order(self):
        """The recorded runs must be the planned ones, in order. A replacement needs a failed earlier run."""
        identity = digest(self.info)
        waiting, spares = run_order(self.plan), run_order(self.spares)
        self.done, self.used = {}, {}
        for key, events in self.events.items():
            task, valid = events[0]["task"], events[-1]["result"]["validation_passed"]
            if waiting:
                expected = waiting.pop(0)
            else:
                expected = next((s for s in spares if self.replacement_needed(s)), None)
                require(expected is not None, "a run was added without need")
                spares.remove(expected)
            match(task, expected, f"run {len(self.done)+1}, plan")
            require(key == digest([identity, expected]), f"run {len(self.done)+1}: wrong identity")
            self.done[key] = expected
            if is_leg(task):
                chosen = self.used.setdefault(self.setting(task), [])
                if valid and len(chosen) < self.config["num_runs"]:
                    chosen.append(key)
        require(not waiting and not any(self.replacement_needed(s) for s in spares), "planned runs are missing")
        legs = [k for k, t in self.done.items() if is_leg(t)]
        good = sum(len(v) for v in self.used.values())
        extra = sum(self.done[k]["replicate"] > self.config["num_runs"] for k in legs)
        self.count(runs=len(self.done), valid_leg=good, failed_leg=len(legs)-good)
        return (f"{len(self.done)} runs in the planned order: {len(self.done)-len(legs)} without a model, "
                f"{good} valid and {len(legs)-good} failed LEG runs, {extra} replacements")

    @staticmethod
    def setting(task):
        return task["method"], task["radius"], task["budget"], task["alpha"]

    def replacement_needed(self, spare):
        """Only validity and the kind of failure count, never a score."""
        lower = [self.events[k][-1] for k, t in self.done.items()
                 if self.setting(t) == self.setting(spare) and t["replicate"] < spare["replicate"]]
        return (len(lower) == spare["replicate"] - 1
                and sum(e["result"]["validation_passed"] for e in lower) < self.config["num_runs"]
                and all(e["failure"] not in ("internal", "baseline") for e in lower))

    def count(self, **found):
        for name, value in found.items():
            require(value == self.final["counts"][name], f"{name}: {value} instead of {self.final['counts'][name]}")

    def replies(self):
        """Requests with their seeds and attempts, and saved replies against their digests."""
        requests, errors, digests, reply_ids = 0, 0, 0, []
        self.waited = {}
        for key, task in self.done.items():
            start, *middle, end = self.events[key]
            require(start["kind"] == "start" and end["kind"] == "finish" and len(middle) % 2 == 0,
                    f"run {key[:12]}: incomplete")
            result, history = end["result"], end["result"]["iterations_history"]
            kinds = ("proposal", "feedback") if task["method"] == "LEG-Verbal" else ("proposal",)
            steps = [(i, k) for i in range(1, self.config["iterations"]+1) for k in kinds] if is_leg(task) else []
            at, attempt, outcome = 0, 1, None
            for request, response in zip(middle[::2], middle[1::2]):
                where = f"run {key[:12]}, request {requests+1}"
                require((request["kind"], response["kind"]) == ("request", "response") and at < len(steps), where)
                for event in (request, response):
                    require((event["iteration"], event["operation"], event["attempt"]) == (*steps[at], attempt),
                            f"{where}: wrong order")
                require(request["seed"] == task["rng_seed"], f"{where}: wrong seed")
                requests, outcome = requests+1, response["outcome"]
                if outcome == "ok" or outcome in MODEL_FAILURES:
                    require(sha(response["text"].encode()) == response["response_sha256"], f"{where}: changed reply")
                    require(response["model_revision"] == self.config["model"], f"{where}: other model")
                    reply_ids.append(response["response_id_sha256"])
                    digests += 1
                if outcome == "ok" and response["operation"] == "proposal":
                    text = response["text"]
                    said = json.loads(text[text.index("{"):text.rindex("}")+1])["allocation"]
                    require(said == response["proposal"], f"{where}: the proposal differs from the reply")
                if outcome == "ok":
                    at, attempt = at+1, 1
                elif outcome in ("server_error", "rate_limit"):
                    errors, attempt = errors+1, attempt+1
                    require(attempt <= self.config["max_attempts"], f"{where}: too many attempts")
                else:
                    require(response is middle[-1], f"{where}: the run went on after a failure")
            if result["validation_passed"]:
                require(at == len(steps) and end["failure"] is None, f"run {key[:12]}: missing requests")
                answers = {(e["iteration"], e["operation"]): e for e in middle if e.get("outcome") == "ok"}
                for before, row in zip(history, history[1:]):
                    i = row["iteration"]
                    require(row["proposed_allocation"] == answers[i, "proposal"]["proposal"], f"run {key[:12]}: other proposal")
                    text = answers[i, "feedback"]["text"] if len(kinds) == 2 else self.numbers(before, row)
                    require(row["feedback_summary"] == sha(text.encode()), f"run {key[:12]}: other feedback")
            else:
                require(is_leg(task) and end["failure"] == outcome and not history and not result["selected_indices"],
                        f"run {key[:12]}: unclear failure")
            self.waited[key] = math.fsum(e["waited_sec"] for e in middle[::2])
            require(self.waited[key] <= result["runtime_sec"] + 1e-6, f"run {key[:12]}: more waiting than running time")
        require(len(set(reply_ids)) == len(reply_ids), "a reply was used twice")
        self.count(requests=requests, replies=digests)
        return (f"{requests} requests with the planned seeds, {digests} saved replies match their digests, "
                f"{errors} server errors were repeated")

    @staticmethod
    def numbers(before, row):
        """The numeric feedback that LEG-Quantitative gets."""
        gain = row["advice_alignment"] - before["advice_alignment"]
        return (f"Numeric evaluation \u2014 Coverage: {row['coverage']:,.0f} (Delta_f={row['delta_f']:+,.0f}), "
                f"Advice Alignment Score: {row['advice_alignment']:.3f} (Delta_g={gain:+.3f}), "
                f"Delta_h={json.dumps(row['delta_h'])}.")

    def check_plan(self, saved, task, where):
        sites = saved["selected_indices"]
        require(all(type(i) is int and 0 <= i < len(self.inst.rows) for i in sites), f"{where}: unknown site")
        require(len(set(sites)) == len(sites) == task["budget"], f"{where}: wrong number of different sites")
        for name, value in self.inst.measure(sites, task["radius"]).items():
            if name in saved:
                match(saved[name], value, f"{where}, {name}")

    def plans(self):
        """All final plans and all plans from the LEG iterations."""
        total, self.changed = 0, {}
        self.best = {(t["radius"], t["budget"]): self.events[k][-1]["result"] for k, t in self.done.items()
                     if t["method"] == "Exact-ILP"}
        greedy = {(t["radius"], t["budget"]): self.events[k][-1]["result"] for k, t in self.done.items()
                  if t["method"] == "Greedy"}
        capacity = self.inst.by_district([1]*len(self.inst.rows))
        moves, held, lowest = 0, 0, 1.
        for key, task in self.done.items():
            result, where = self.events[key][-1]["result"], f"{task['method']} {key[:12]}"
            if not result["validation_passed"]:
                continue
            require(set(MEASURES) | {"district_allocation", "advice_breakdown"} <= set(result), f"{where}: missing measure")
            self.check_plan(result, task, where)
            total += 1
            self.check_reference(result, task, key, where)
            if not is_leg(task):
                continue
            held, lowest = held+1, min(lowest, result["coverage"]/result["optimum"])
            history = result["iterations_history"]
            require([h["iteration"] for h in history] == list(range(self.config["iterations"]+1)), f"{where}: iterations")
            for h in history:
                self.check_plan(h, task, f"{where}, iteration {h['iteration']}")
                total += 1
            require(history[0]["selected_indices"] == greedy[task["radius"], task["budget"]]["selected_indices"],
                    f"{where}: does not start from Greedy")
            require(all(history[-1][f] == result[f] for f in ("selected_indices", *MEASURES)), f"{where}: other last plan")
            for before, row in zip(history, history[1:]):
                old, asked, said = before["district_allocation"], row["desired_allocation"], row["proposed_allocation"]
                name = f"{where}, iteration {row['iteration']}"
                def moved(new):
                    return sum(max(0, new[d]-old[d]) for d in capacity)
                require(set(asked) == set(said) == set(capacity) and sum(asked.values()) == task["budget"]
                        and all(0 <= asked[d] <= capacity[d] for d in asked), f"{name}: impossible proposal")
                require(moved(asked) <= 2, f"{name}: the proposal moves more than two stations")
                fine = (sum(said.values()) == task["budget"] and moved(said) <= 2
                        and all(0 <= said[d] <= capacity[d] for d in said))
                require((said == asked) == fine == (not row["repair_notes"]), f"{name}: unexplained repair")
                match(row["delta_f"], row["coverage"] - before["coverage"], f"{name}, change in coverage")
                match(row["delta_h"], {d: row["district_allocation"][d]-old[d] for d in old}, f"{name}, change in districts")
                changed = len(set(row["selected_indices"]) - set(before["selected_indices"]))
                self.changed[changed] = self.changed.get(changed, 0) + 1
                moves += 1
        self.count(plans=total)
        three = sum(n for k, n in self.changed.items() if k > 2)
        self.guarantee = f"holds in all {held} valid LEG runs. Lowest coverage: {100*lowest:.1f}% of the best possible"
        return (f"{total} plans calculated again: sites, districts, coverage, advice score, Gini",
                f"{moves} proposals move at most 2 stations between districts. "
                f"{three} of these rounds changed 3 or more sites")

    def check_reference(self, result, task, key, where):
        """The best coverage of the same setting, its certificate, and the coverage guarantee."""
        best = self.best[task["radius"], task["budget"]]
        optimum, solver = best["coverage"], result["solver"]
        if task["method"].endswith("-ILP"):
            exact = task["method"] == "Exact-ILP"
            value = result["coverage"] if exact else self.inst.equity_value(result["selected_indices"], task["radius"])
            require(solver["state"] == "certified_optimal" and solver["success"] is True and solver["gap"] == 0,
                    f"{where}: no certificate")
            match([solver["objective"], solver["dual_bound"]], [value, value], f"{where}, solver value")
        else:
            bound = (1 - math.exp(-task["alpha"]*task["beta"]))*optimum
            require(result["coverage"] >= bound - 1e-6, f"{where}: below the coverage guarantee")
            match(result["theoretical_bound"], bound, f"{where}, guarantee")
        require(result["coverage"] <= optimum, f"{where}: better than the optimum")
        match(result["optimum"], optimum, f"{where}, best coverage")
        reference = None if task["method"] == "Exact-ILP" else digest(best)
        require(self.events[key][-1]["reference_sha256"] == reference, f"{where}: other reference")

    def bound(self):
        return self.guarantee

    # ------------------------------------------------------------ published tables

    def read(self, name, expected, ignored=()):
        """Compare a CSV file with the expected rows, in the same order."""
        with open(self.results/name, encoding="utf-8", newline="") as file:
            found = list(csv.DictReader(file))
        require(len(found) == len(expected), f"{name}: {len(found)} rows instead of {len(expected)}")
        values = 0
        for k, (row, right) in enumerate(zip(found, expected), 2):
            require(set(row) == set(right) | set(ignored), f"{name}: different columns")
            for column, value in right.items():
                text, where = row[column], f"{name}, line {k}, {column}"
                if value is None or isinstance(value, (str, bool)):
                    require(text == ("" if value is None else str(value)), f"{where}: {text!r} instead of {value!r}")
                else:
                    match(json.loads(text or "null"), value, where)
                    values += isinstance(value, (int, float))
        return values

    def failure_class(self, key):
        kind = self.events[key][-1]["failure"]
        return None if kind is None else "model" if kind in MODEL_FAILURES else "technical"

    def raw_table(self):
        self.rows, seen = [], set()
        by_task = {canonical(t): k for k, t in self.done.items()}
        for group, task in self.plan + self.spares:
            key = by_task.get(canonical(task))
            if key is None:
                continue  # A replacement that was not needed.
            end = self.events[key][-1]
            result, valid = end["result"], end["result"]["validation_passed"]
            def keep(name):
                return result[name] if valid else None
            row = dict(exp_group=group, method=task["method"], radius_km=task["radius"], budget=task["budget"],
                       alpha=task["alpha"], beta=task["beta"], effective_budget=result["params"].get("effective_budget"),
                       llm_backend=result["params"].get("llm_backend", "unknown") if is_leg(task) else "deterministic",
                       opt_coverage=keep("optimum"), problem_id=result["reference_problem_id"],
                       coverage_ratio_to_opt=result["coverage"]/result["optimum"] if valid else None,
                       guarantee_status=result["guarantee_status"], theoretical_bound=keep("theoretical_bound"),
                       runtime_sec=result["runtime_sec"], validation_passed=valid,
                       validation_errors="; ".join(result["validation_errors"]),
                       **{f: keep(f) for f in (*MEASURES, "district_allocation", "selected_indices", "advice_breakdown")},
                       **{f"solver_{f}": (result["solver"] or {}).get(f) for f in (
                           "state", "status", "success", "message", "has_incumbent", "objective", "dual_bound", "gap",
                           "time_limit_sec", "problem_id")},
                       execution_id=key, replicate_id=task["replicate"], rng_seed=task["rng_seed"],
                       used_in_summary=valid and (not is_leg(task) or key in self.used[self.setting(task)]),
                       failure=end["failure"], failure_class=self.failure_class(key), wait_sec=self.waited[key],
                       runtime_excluding_wait_sec=max(0., result["runtime_sec"]-self.waited[key]), backend_mode="live",
                       reused_row=key in seen, validation_sec=end["validation_sec"])
            seen.add(key)
            self.rows.append(row)
        # These two columns describe the replay on our computer, not the run.
        self.read("experiment_runs_raw.csv", self.rows, ignored=("cache_hit", "record_check_sec"))
        self.count(table_rows=len(self.rows))
        return f"{len(self.rows)} rows equal the raw run"

    def summary_table(self):
        columns = dict(coverage="coverage", coverage_pct="coverage_pct", alignment="advice_alignment", gini="equity_gini",
                       runtime="runtime_sec", runtime_excluding_wait="runtime_excluding_wait_sec",
                       opt_ratio="coverage_ratio_to_opt")
        names = ("exp_group", "method", "radius_km", "budget", "alpha", "beta")
        self.summary, statistics_count = [], 0
        for key in sorted({tuple(r[n] for n in names) for r in self.rows}):
            rows = [r for r in self.rows if tuple(r[n] for n in names) == key]
            used, failed = [r for r in rows if r["used_in_summary"]], [r for r in rows if not r["validation_passed"]]
            line = dict(zip(names, key))
            for name, column in columns.items():
                values = [r[column] for r in used]
                line[name + "_mean"] = statistics.fmean(values)
                line[name + "_std"] = sample_sd(values)
                statistics_count += 1 + (len(values) > 1)
            size = self.config["num_runs"] if key[1].startswith("LEG-") else 1
            require(len(used) == size, f"{key}: {len(used)} valid runs instead of {size}")
            kinds = [r["failure_class"] for r in failed]
            reasons = " | ".join(f"replicate {r['replicate_id']}: {r['validation_errors']}" for r in failed)
            line.update(runtime_mean_sec=line["runtime_mean"], expected=size, attempted=len(rows), successful=size, runs=size,
                        failed=len(failed), missing=0, used_ids=[r["replicate_id"] for r in used],
                        technical_failures=kinds.count("technical"), model_failures=kinds.count("model"), other_failures=0,
                        all_valid=not failed, failure_reasons=reasons, complete=True, publication_ready=True,
                        evidence_label="Live Gemini")
            self.summary.append(line)
        self.read("experiment_summary.csv", self.summary)
        return f"{len(self.summary)} rows, {statistics_count} means and sample standard deviations"

    def iteration_table(self):
        self.steps = [dict(execution_id=r["execution_id"], feedback_mode=r["method"][4:].lower(), replicate_id=r["replicate_id"],
                           backend_mode="live", iteration=h["iteration"], **{f: h[f] for f in MEASURES})
                      for r in self.rows if r["exp_group"] == "exp1_feedback" and r["used_in_summary"] and r["method"][:4] == "LEG-"
                      for h in self.events[r["execution_id"]][-1]["result"]["iterations_history"]]
        self.read("experiment_iterations.csv", self.steps)
        return f"{len(self.steps)} rows equal the raw run"

    def settings(self):
        """The published settings file describes this run."""
        found = json.loads((self.results/"experiment_config.json").read_text(encoding="utf-8"))
        failures = [self.failure_class(k) for k in self.done]
        extra = sum(t["replicate"] > self.config["num_runs"] for t in self.done.values())
        expected = dict(source_run_id=self.info["run_id"], config=self.config, protocol=self.info["protocol"], complete=True,
                        backend_mode="live", gemini_model=self.config["model"], publication_ready=True,
                        unique_executions=len(self.done), replacement_executions=extra,
                        failed_executions=len(self.done)-failures.count(None), model_failures=failures.count("model"),
                        technical_failures=failures.count("technical"), observed_rows=len(self.rows),
                        dispatches_used=self.final["counts"]["requests"], waiting_sec=math.fsum(self.waited.values()))
        match({k: found.get(k) for k in expected}, expected, "experiment_config.json")
        return f"{len(expected)} settings and counts belong to this run"

    def figure_numbers(self):
        def lines(group, *fields):
            short = dict(coverage_sd="coverage_std", coverage_pct_sd="coverage_pct_std", alignment_sd="alignment_std")
            rows = sorted((r for r in self.summary if r["exp_group"] == group),
                          key=lambda r: (r["method"], r["radius_km"], r["budget"], r["alpha"]))
            return [dict(method=r["method"], n=r["runs"], alpha=r["alpha"], budget=r["budget"], radius_km=r["radius_km"],
                         **{f: r[short.get(f, f)] for f in fields}) for r in rows]
        coverage, share = ("coverage_mean", "coverage_sd"), ("coverage_pct_mean", "coverage_pct_sd")
        score = ("alignment_mean", "alignment_sd")
        legs = [k for k, t in self.done.items() if is_leg(t)]
        kinds = [self.failure_class(k) for k in legs]
        failed = ", ".join(f"{kinds.count(k)} {k}" for k in ("technical", "model") if k in kinds) or "none"
        note = f"Failed runs excluded: {failed} (of {len(legs)} attempted)."
        modes = {}
        for mode, step in sorted({(r["feedback_mode"], r["iteration"]) for r in self.steps}):
            rows = [r for r in self.steps if (r["feedback_mode"], r["iteration"]) == (mode, step)]
            line = dict(iteration=step, n=len(rows))
            for name, column in (("coverage", "coverage"), ("alignment", "advice_alignment")):
                values = [r[column] for r in rows]
                line[name + "_mean"], line[name + "_sd"] = statistics.fmean(values), sample_sd(values)
            modes.setdefault(mode, []).append(line)
        shown = {t["method"]: self.events[k][-1]["result"] for k, t in self.done.items()
                 if not is_leg(t) and (t["radius"], t["budget"]) == BASE}
        for alpha in (0., .5):
            shown[f"LEG-Verbal (a={alpha})"] = self.events[self.used[("LEG-Verbal", *BASE, alpha)][0]][-1]["result"]
        alphas = sorted(lines("exp2_alpha", *coverage, *score), key=lambda r: r["alpha"])
        optimum = self.best[BASE]["coverage"]
        for row in alphas:
            row["bound"] = (1 - math.exp(-row["alpha"]))*optimum
        places = [dict(name_en=r["name_en"], name_he=r["name_he"], district=r["district"], subdistrict=r["subdistrict"],
                       lat=float(r["lat"]), lon=float(r["lon"]), population=int(r["population"]),
                       elderly=int(r["elderly_65plus"])) for r in self.inst.rows]
        reach = self.inst.reach[BASE[0]]
        maps = {name: dict(coverage_pct=r["coverage_pct"], alignment=r["advice_alignment"], gini=r["equity_gini"],
                           districts=r["district_allocation"],
                           sites=[dict(places[i], catchment=sum(self.inst.people[j] for j in reach[i]))
                                  for i in r["selected_indices"]]) for name, r in shown.items()}
        expected = dict(
            label="Live Gemini", alpha=alphas, budget=lines("exp3_budget", *score), radius=lines("exp4_radius", *share),
            notes=dict(means=f"LEG: first {self.config['num_runs']} valid runs per configuration, by run ID. {note}",
                       single=f"LEG sites: one run per setting, the first valid run by ID. {note}"),
            tradeoff=lines("exp1_feedback", *share, *score) + [
                r for r in lines("exp3_budget", *share, *score) if r["budget"] == BASE[1] and r["method"][:4] == "LEG-"],
            convergence=dict(modes=modes, greedy_coverage=shown["Greedy"]["coverage"], opt_coverage=optimum,
                             greedy_alignment=shown["Greedy"]["advice_alignment"]),
            map=dict(label="Live Gemini", budget=BASE[1], radius_km=BASE[0], districts=self.inst.districts, localities=places,
                     total_population=self.inst.total, methods=maps))
        match(json.loads((self.results/"figure_data.json").read_text(encoding="utf-8")), expected, "figure_data.json")
        points = sum(map(len, modes.values())) + sum(len(expected[k]) for k in ("alpha", "budget", "radius", "tradeoff"))
        return f"{points} graph points and {len(maps)} maps equal the raw run"


    def published_files(self):
        """The folder holds exactly the reviewed files. This also finds what the comparisons above do not read."""
        require(not self.results.is_symlink(), "final/results is a symbolic link")
        found, expected = {p.name: p for p in self.results.iterdir()}, self.final["files"]
        wrong = sorted(set(found) ^ set(expected))
        require(not wrong, f"final/results: missing or unexpected: {', '.join(wrong)}")
        for name, path in found.items():
            require(not path.is_symlink(), f"{name}: is a symbolic link")
            value = sha(path.read_bytes()) if path.suffix == ".png" else text_sha(path)
            require(value == expected[name], f"{name}: differs from the reviewed file")
        return f"all {len(found)} files in final/results/ are the reviewed ones"


def verify(root=ROOT, run=None, final=FINAL, say=print):
    """Run all checks. Later checks use the results of earlier ones, so the first failure ends the run."""
    check = Check(root, run or root/"runs/live"/final["run"], final)
    steps = [("Data and advice", check.data), ("Program and plan", check.manifest), ("Journal", check.journal),
             ("Runs", check.order), ("Requests and replies", check.replies), ("Plans", check.plans),
             ("Guarantee", check.bound), ("Raw table", check.raw_table), ("Summary table", check.summary_table),
             ("Iteration table", check.iteration_table), ("Settings file", check.settings),
             ("Figure data", check.figure_numbers), ("Published files", check.published_files)]
    for number, (title, step) in enumerate(steps):
        try:
            details = step()
        except Missing:
            say(f"MISSING  The raw run is not in {check.run}")
            say("The raw run is in the submission ZIP, not on GitHub. The results are NOT confirmed.")
            return 2
        except (Problem, OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ArithmeticError) as error:
            say(f"FAIL  {title}: {error if isinstance(error, Problem) else type(error).__name__ + ': ' + str(error)}")
            say(f"CHECK FAILED. {len(steps)-number-1} later checks were not run.")
            return 1
        for text in [details] if isinstance(details, str) else details:
            say(f"PASS  {title}: {text}")
    say(f"ALL {len(steps)} CHECKS PASSED")
    say(NOT_CHECKED)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", type=Path, help="The run folder, if it is not in runs/live/")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")  # Old Windows terminals cannot print every letter.
    sys.exit(verify(run=args.run))


if __name__ == "__main__":
    main()
