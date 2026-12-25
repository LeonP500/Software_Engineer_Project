"""Hand calculations for the ten supplied rules, separate from coverage."""
from dataclasses import replace
import json

import numpy as np
import pytest

from src.data_loader import load_advice_items
from src.evaluator import compute_advice_alignment, evaluate_single_advice
from src.models import AdviceItem, Locality, ProblemInstance

DISTRICTS = ["North", "South", "Tel Aviv", "Center", "Haifa", "Jerusalem", "Judea & Samaria"]


def fixture():
    # Ten slots per district. Only North and South have 65+ weights (60:40).
    groups = {d: list(range(10*i, 10*i+10)) for i, d in enumerate(DISTRICTS)}
    sites = [Locality(str(i), d, "", d, "", 0, 0, 10, {"North": 6, "South": 4}.get(d, 0))
             for d, indices in groups.items() for i in indices]
    return ProblemInstance("advice", sites, DISTRICTS, groups,
                           [frozenset({i}) for i in range(70)], np.full(70, 10.), 1.,
                           load_advice_items())


def test_advice_scores_by_hand():
    inst = fixture()
    # Order N, S, TA, Center, Haifa, Jerusalem, J&S. Each allocation sums to 10.
    cases = [
        ([2, 3, 1, 2, 1, 0, 1], [1, 1, 6/7, 1/2, 1/2, 1, 2/3, 0, 1, 1]),
        ([1, 1, 1, 4, 2, 1, 0], [4/9, 5/7, 6/7, 1/5, 1, 5/9, 1/3, 1/2, 1, 1]),
        ([6, 4, 0, 0, 0, 0, 0], [1, 1, 2/7, 1, 0, 1, 1, 0, 2/3, 0]),
        ([0, 0, 10, 0, 0, 0, 0], [0, 0, 1/7, 0, 0, 0, 0, 0, 0, 0]),
        ([2, 1, 1, 1, 1, 2, 2], [2/3, 1, 1, 3/10, 1/2, 5/9, 2/3, 1, 1, 1/2]),
    ]
    for allocation, expected in cases:
        selected = [idx for district, n in zip(DISTRICTS, allocation, strict=True)
                    for idx in inst.district_to_indices[district][:n]]
        score, per_rule = compute_advice_alignment(inst, selected, 10)
        target = {f"A{i}": round(value, 6) for i, value in enumerate(expected, 1)}
        assert per_rule == target
        assert score == pytest.approx(sum(target.values()) / 10, abs=1e-14)


def test_denominators_and_conflicting_rules():
    inst = fixture()
    assert compute_advice_alignment(inst, [], 0) == (0, {f"A{i}": 0 for i in range(1, 11)})
    assert compute_advice_alignment(inst, [], 10)[0] == 0
    inst.localities = [replace(loc, elderly_65plus=0) for loc in inst.localities]
    assert compute_advice_alignment(inst, [0], 1)[1]["A4"] == 1
    trivial = AdviceItem("Z", "", "", "min_every_district", {"min_each": 0})
    assert evaluate_single_advice(trivial, {"North": 1}, 1, inst) == 1
    inst.advice_items = [
        AdviceItem("need", "", "", "min_facilities", {"district": "North", "min_count": 2}),
        AdviceItem("avoid", "", "", "max_facilities", {"district": "North", "max_count": 0}),
    ]
    assert compute_advice_alignment(inst, [0, 1], 2) == (.5, {"need": 1., "avoid": 0.})
    assert compute_advice_alignment(inst, [0, 10], 2) == (.5, {"need": .5, "avoid": .5})
    inst.advice_items = []
    assert compute_advice_alignment(inst, [], 0) == (1., {})


@pytest.mark.parametrize("invalid", ["", " ", None, "A1"])
def test_missing_or_duplicate_item_id(invalid):
    inst = fixture()
    inst.advice_items[1] = replace(inst.advice_items[1], advice_id=invalid)
    with pytest.raises(ValueError, match="advice"):
        compute_advice_alignment(inst, [0], 1)


def test_missing_or_duplicate_requested_rules(tmp_path):
    assert len(load_advice_items(advice_ids=["A1", "A2"])) == 2
    for ids in (["A1", "absent"], ["A1", "A1"]):
        with pytest.raises(ValueError, match="advice"):
            load_advice_items(advice_ids=ids)
    bad = tmp_path / "invalid.json"
    bad.write_text(json.dumps({"advice_items": [{}]}))
    with pytest.raises(ValueError, match="advice"):
        load_advice_items(bad)
