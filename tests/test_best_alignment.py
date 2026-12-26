"""The offline ceiling on the advice score, checked against the project's own score function."""
from math import comb

import pytest

from scripts import best_alignment
from src.data_loader import load_israel_instance
from src.evaluator import compute_advice_alignment, compute_district_allocation
from src.run_store import ADVICE, RELEASE


@pytest.fixture(scope="module")
def instance():
    return load_israel_instance(csv_path=RELEASE/"localities.csv", advice_path=ADVICE)


def test_enumeration_is_complete_and_respects_limits():
    # Stars and bars gives the count without limits.
    every = list(best_alignment.allocations(10, [10]*7))
    assert len(every) == len(set(every)) == comb(16, 6)
    assert all(sum(counts) == 10 for counts in every)
    assert sorted(best_alignment.allocations(3, [1, 5])) == [(0, 3), (1, 2)]
    assert list(best_alignment.allocations(3, [1, 1])) == []


def test_score_equals_the_project_score(instance):
    for step in (1, 7, 83):
        sites = range(0, 15*step, step)
        h = compute_district_allocation(instance, sites)
        counts = [h[d] for d in instance.districts]
        assert best_alignment.score(instance, counts, 15) == pytest.approx(
            compute_advice_alignment(instance, sites, 15)[0], abs=1e-12)


@pytest.mark.parametrize("budget, expected", [(10, .9051), (15, .9720), (20, .9787)])
def test_highest_scores(instance, budget, expected):
    top, winners, checked = best_alignment.best(instance, budget)
    assert round(top, 4) == expected
    # Only Tel Aviv, with 14 localities, limits these budgets.
    assert checked == comb(budget+6, 6) - (comb(budget-15+6, 6) if budget >= 15 else 0)
    # Real sites with these counts reach the same score.
    for counts in winners:
        sites = [i for d, n in zip(instance.districts, counts) for i in instance.district_to_indices[d][:n]]
        assert compute_advice_alignment(instance, sites, budget)[0] == pytest.approx(top, abs=1e-9)
