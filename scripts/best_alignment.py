"""Extra offline analysis, added after the final run. It is not part of the experiment protocol.

    python scripts/best_alignment.py

For 10, 15 and 20 stations it lists every way to divide the stations among the seven districts and
reports the highest possible advice score. The score depends only on the district counts, so this is
a ceiling for every method and radius. It ignores coverage. No request is sent and nothing is saved.
"""

from __future__ import annotations

import argparse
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


def best(instance, budget):
    """Return the highest score, every allocation that reaches it, and how many were checked."""
    elderly = instance.district_elderly_populations()
    limits = [len(instance.district_to_indices[d]) for d in instance.districts]
    # The scoring rules read only these fields. Fixed age totals avoid summing them again each time.
    light = SimpleNamespace(districts=instance.districts, advice_items=instance.advice_items,
                            district_elderly_populations=lambda: elderly)
    top, winners, checked = -1.0, [], 0
    for counts in allocations(budget, limits):
        checked += 1
        value = score(light, counts, budget)
        if value > top + 1e-9:
            top, winners = value, [counts]
        elif value > top - 1e-9:
            winners.append(counts)
    return top, winners, checked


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


if __name__ == "__main__":
    main()
