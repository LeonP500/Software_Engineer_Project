"""S3 counterexamples. No experiments, providers or archived writes."""
from copy import deepcopy
from dataclasses import replace
import math

import numpy as np
import pytest

from scripts.run_toy_example import build_toy_instance
from src.models import Locality, ProblemInstance
from src.solvers.greedy import run_greedy
from src.solvers.leg import run_leg
from src.solvers.llm_client import BaseLLMClient, repair_district_allocation
from src.validator import validate_allocation


def check_rejected(inst, result, budget=2):
    ok, errors = validate_allocation(inst, result, budget)
    assert not ok and not result.validation_passed and errors


def test_same_total_wrong_district_counts():
    inst = build_toy_instance()
    good = run_greedy(inst, 2)
    assert good.selected_indices == [3, 1] and good.validation_passed
    for counts in ({"Center": 0, "North": 2}, {"X": 2}, {"Center": 2},
                   {"Center": 1, "North": 1, "X": 0}, {"Center": -1, "North": 3},
                   {"Center": True, "North": 1}, {"Center": 1., "North": 1},
                   {"Center": .5, "North": 1.5}, None, []):
        check_rejected(inst, replace(good, district_allocation=counts))


def test_corrupt_metrics_and_status():
    inst = build_toy_instance()
    good = run_greedy(inst, 2)
    for selection in ([3, True], [3, 3], [3, -1], [3, 4], [3, 1.0], [3, {}],
                      [3], [3, 1, 2], None, "31"):
        check_rejected(inst, replace(good, selected_indices=selection))
    for metric in ("coverage", "coverage_pct", "advice_alignment", "equity_gini", "runtime_sec"):
        for bad in (math.nan, math.inf, -math.inf, -1, True, "0", None):
            check_rejected(inst, replace(good, **{metric: bad}))
    for update in (dict(coverage_pct=round(good.coverage_pct, 4)), dict(equity_gini=0),
                   dict(advice_alignment=.6), dict(advice_breakdown={}),
                   dict(advice_breakdown={"TOY_A1": math.nan}), dict(params={"budget": 3}),
                   dict(validation_passed="False"), dict(validation_errors=["solver failed"])):
        check_rejected(inst, replace(good, **update))
    for b in (False, 2., -1, None, math.nan):
        check_rejected(inst, deepcopy(good), b)
    bad = replace(good, validation_passed=False, validation_errors=["failed earlier"])
    check_rejected(inst, bad)
    check_rejected(inst, bad)
    assert "failed earlier" in bad.validation_errors
    inst.existing_facilities = frozenset({3})
    check_rejected(inst, good)

    big = build_toy_instance()
    big.localities = [replace(loc, population=loc.population * 100000) for loc in big.localities]
    big.weights *= 100000
    good = run_greedy(big, 2)
    assert good.validation_passed
    check_rejected(big, replace(good, coverage=good.coverage + 1))


class Proposals(BaseLLMClient):
    def __init__(self, *counts):
        self.counts = iter(counts)

    def propose_district_allocation(self, **kwargs):
        return next(self.counts), ""

    def generate_verbal_feedback(self, **kwargs):
        return "next"


def two_districts():
    sites = [Locality(str(i), "", "", "A" if i < 3 else "B", "", 0, 0, p)
             for i, p in enumerate([100, 99, 98, 3, 2, 1])]
    return ProblemInstance("two", sites, ["A", "B"], {"A": [0, 1, 2], "B": [3, 4, 5]},
                           [frozenset({i}) for i in range(6)],
                           np.array([loc.population for loc in sites], dtype=float), 1.)


def test_repair_and_transition_history():
    before = {"A": 3, "B": 0}
    capacities = {"A": 3, "B": 3}
    for move in range(4):
        target = {"A": 3 - move, "B": move}
        repaired, notes = repair_district_allocation(target, before, ["A", "B"], 3, capacities)
        assert repaired == {"A": 3 - min(2, move), "B": min(2, move)}
        assert bool(notes) == (move > 2)
    for proposed in [None, [], {"A": 1}, {"A": 1, "B": 2, "X": 0},
                     *({"A": x, "B": 2} for x in [None, True, 1., "1", math.nan, math.inf])]:
        with pytest.raises(ValueError):
            repair_district_allocation(proposed, before, ["A", "B"], 3, capacities)
    for previous, caps in [(before, {"A": 1, "B": 1}), ({"A": 1, "B": 0}, capacities),
                           ({"A": 4, "B": -1}, capacities)]:
        with pytest.raises(ValueError):
            repair_district_allocation(before, previous, ["A", "B"], 3, caps)
    high = {"A": 0, "B": 3}
    inst = two_districts()
    result = run_leg(inst, 3, 1, 1, Proposals(high, high), iterations=2)
    assert result.validation_passed
    for row in result.iterations_history[1:]:
        assert row["proposed_allocation"] == high
        assert row["desired_allocation"] == {"A": 1, "B": 2}
        assert row["district_allocation"] == before
    for key, value in [("desired_allocation", high), ("desired_allocation", before),
                       ("proposed_allocation", {"A": False, "B": 3}),
                       ("selected_indices", [0, 1, True]), ("iteration", 0),
                       ("district_allocation", high), ("delta_h", high), ("delta_f", 4),
                       ("coverage", 298), ("coverage_pct", 0), ("advice_alignment", 0),
                       ("equity_gini", math.nan), ("repair_notes", [])]:
        bad = deepcopy(result)
        bad.iterations_history[2][key] = value
        check_rejected(inst, bad, 3)
    check_rejected(inst, replace(result, iterations_history=result.iterations_history[:-1]), 3)
    # With no protected picks, two repaired transitions reach the target.
    moved = run_leg(inst, 3, 0, 1, Proposals(high, high), iterations=2)
    assert moved.validation_passed and moved.district_allocation == high
    assert moved.iterations_history[2]["desired_allocation"] == high
    check_rejected(inst, replace(moved, selected_indices=[3, 5, 4]), 3)


def test_ambiguous_json_and_capacity_repair():
    from src.solvers.llm_client import _extract_json_dict
    with pytest.raises(ValueError):
        _extract_json_dict('{"allocation":{"A":1,"B":1,"B":2}}')
    with pytest.raises(ValueError):
        _extract_json_dict('[{"A":1,"B":2}]')
    previous = {"A": 2, "B": 1, "C": 0}
    caps = {"A": 2, "B": 2, "C": 0}
    for raw in ({"A": 99, "B": -3, "C": 8}, dict.fromkeys(caps, 0), caps):
        repaired, notes = repair_district_allocation(raw, previous, list(caps), 3, caps)
        assert notes and sum(repaired.values()) == 3
        assert all(0 <= repaired[d] <= caps[d] for d in caps)


def test_validation_on_unmodified_s1_input():
    from pathlib import Path
    from src.data_loader import load_israel_instance
    inst = load_israel_instance(Path(__file__).resolve().parents[1] / "data/frozen/s1-2024-v1/localities.csv")
    assert inst.total_population == 10_963_973
    good = run_greedy(inst, 2)
    assert good.validation_passed and len(good.advice_breakdown) == 10
    check_rejected(inst, replace(good, coverage=good.coverage - 1))
    check_rejected(inst, replace(good, selected_indices=good.selected_indices[::-1]))
