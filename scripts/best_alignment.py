"""Extra offline analysis, added after the final run. It is not part of the experiment protocol.

    python scripts/best_alignment.py

For 10, 15 and 20 stations it lists every way to divide the stations among the seven districts and
reports the highest possible advice score. The score depends only on the district counts, so this is
a ceiling for every method and radius. It ignores coverage. No request is sent and nothing is saved.

It then looks at one setting of the final run: LEG with 10 stations, 15 km, alpha 0.5 and beta 1. There the
first five picks are protected. With beta 1, a protected pick must have the highest gain. If only one site has
it, the model's proposal cannot change the pick. The program checks this for the first five sites of the saved
Greedy plan, keeps them fixed, and reports the highest score that is still possible.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_loader import load_israel_instance
from src.evaluator import evaluate_single_advice
from src.run_store import ADVICE, RELEASE

LABEL = "Extra offline analysis, added after the final run"
RUNS = ROOT/"final/results/experiment_runs_raw.csv"
BUDGET, RADIUS, ALPHA = 10, 15., .5  # The setting with protected picks. Beta is 1.


def allocations(total, limits):
    """Every tuple of counts that sums to total and has at most limits[i] stations in district i."""
    if len(limits) == 1:
        if total <= limits[0]:
            yield (total,)
        return
    for first in range(min(total, limits[0]) + 1):
        for rest in allocations(total - first, limits[1:]):
            yield (first, *rest)


def score(instance, counts, budget):
    """The same score as compute_advice_alignment, from district counts instead of a site list."""
    h = dict(zip(instance.districts, counts))
    parts = [round(evaluate_single_advice(item, h, budget, instance), 6) for item in instance.advice_items]
    return sum(parts) / len(parts)


def best(instance, budget, fixed=()):
    """Return the highest score, every allocation that reaches it, and how many were checked.

    The sites in fixed are part of every allocation."""
    elderly = instance.district_elderly_populations()
    kept = [sum(instance.localities[i].district == d for i in fixed) for d in instance.districts]
    limits = [len(instance.district_to_indices[d]) - k for d, k in zip(instance.districts, kept)]
    # The scoring rules read only these fields. Fixed age totals avoid summing them again each time.
    light = SimpleNamespace(districts=instance.districts, advice_items=instance.advice_items,
                            district_elderly_populations=lambda: elderly)
    top, winners, checked = -1.0, [], 0
    for free in allocations(budget - len(fixed), limits):
        counts = tuple(k + n for k, n in zip(kept, free))
        checked += 1
        value = score(light, counts, budget)
        if value > top + 1e-9:
            top, winners = value, [counts]
        elif value > top - 1e-9:
            winners.append(counts)
    return top, winners, checked


def greedy_sites(path=RUNS, budget=BUDGET, radius=RADIUS):
    """The sites of the published Greedy plan, in the order in which they were picked."""
    with open(path, encoding="utf-8", newline="") as file:
        plans = {r["selected_indices"] for r in csv.DictReader(file) if r["method"] == "Greedy"
                 and int(r["budget"]) == budget and float(r["radius_km"]) == radius}
    if len(plans) != 1:
        raise SystemExit(f"ERROR: expected one Greedy plan with {budget} stations in {path}, found {len(plans)}.")
    return json.loads(plans.pop())


def forced_gains(instance, sites):
    """The gain of each site in turn, and the next best gain. Stop if a site is not the only best one."""
    people = [loc.population for loc in instance.localities]
    covered, pairs = set(), []
    for number, site in enumerate(sites, 1):
        gains = [sum(people[j] for j in cells - covered) for cells in instance.coverage_sets]
        rest = max(g for i, g in enumerate(gains) if i != site)
        if gains[site] <= rest:
            raise SystemExit(f"ERROR: protected pick {number} is not the only best site. The proposal could change it.")
        pairs.append((gains[site], rest))
        covered |= instance.coverage_sets[site]
    return pairs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--budgets", type=int, nargs="+", default=[10, 15, 20])
    args = parser.parse_args()
    instance = load_israel_instance(csv_path=RELEASE/"localities.csv", advice_path=ADVICE)
    print(LABEL)
    for budget in args.budgets:
        top, winners, checked = best(instance, budget)
        print(f"\n{budget} stations: highest advice score {top:.4f} ({checked:,} allocations checked)")
        for counts in winners:
            print("  " + ", ".join(f"{d} {n}" for d, n in zip(instance.districts, counts)))

    protected = greedy_sites()[:math.ceil(ALPHA*BUDGET)]
    print(f"\n{BUDGET} stations, {RADIUS:g} km, alpha {ALPHA}, beta 1: {len(protected)} protected picks")
    for site, (gain, rest) in zip(protected, forced_gains(instance, protected)):
        place = instance.localities[site]
        print(f"  {place.name_en} ({place.district}): gain {gain:,}, next best {rest:,}")
    top, winners, checked = best(instance, BUDGET, protected)
    print(f"No ties, so every proposal gives these picks. With them fixed, the highest advice score is {top:.4f} "
          f"({checked:,} allocations checked)")
    for counts in winners:
        print("  " + ", ".join(f"{d} {n}" for d, n in zip(instance.districts, counts)))


if __name__ == "__main__":
    main()
