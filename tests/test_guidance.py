"""Independent small-set checks for Algorithm 2 and Theorem 4.1."""
from fractions import Fraction
from itertools import combinations, product
import math
from pathlib import Path

import numpy as np
import pytest

from scripts.run_toy_example import build_toy_instance
from src.data_loader import load_israel_instance
from src.evaluator import compute_coverage, theoretical_guarantee_factor
from src.models import Locality, ProblemInstance
from src.solvers import greedy
from src.solvers.ilp import run_exact_ilp

NORTH = {"North": 2, "Center": 0}


def small(weights, coverage=None):
    n = len(weights)
    districts = {"A": list(range(n // 2)), "B": list(range(n // 2, n))}
    locations = [Locality(str(i), str(i), "", "A" if i < n // 2 else "B", "", 0, 0, w)
                 for i, w in enumerate(weights)]
    sets = coverage if coverage is not None else [{i} for i in range(n)]
    return ProblemInstance("small", locations, list(districts), districts,
                           list(map(frozenset, sets)), np.array(weights, dtype=float), 1.)


def test_guidance_boundaries():
    inst = build_toy_instance()
    for alpha, beta, expected in [
        (0, 1, 110), (1, 0, 110), (1, 1, 170), (.5, .7, 110),
        (.5, math.nextafter(.7, 0), 110), (.5, math.nextafter(.7, 1), 170),
        (.5, .7001, 170), (.5, .700000000005, 170),
    ]:
        picked = greedy.guided_greedy_select(inst, alpha, beta, 2, NORTH)
        assert compute_coverage(inst, picked) == expected

    # Here the second guided gain 1 is strictly below 9. Printed '>' would protect it.
    cutoff = small([2, 1, 10, 9])
    assert greedy.guided_greedy_select(cutoff, .5, 1, 2, {"A": 2}) == [2, 0]
    assert greedy.guided_greedy_select(cutoff, .50001, 1, 2, {"A": 2}) == [2, 3]
    assert [greedy.protected_steps(a, 15) for a in (0, .25, .5, .75, 1)] == [0, 4, 8, 12, 15]
    assert greedy.protected_steps(.14, 100) == 14
    # Check the actual release at step 15, not only the count helper.
    picked = greedy.guided_greedy_select(small([1] * 50 + [2] * 50), .14, 1, 100, {"A": 50})
    assert picked[:15] == [*range(50, 64), 0]


def test_ties_zero_gain_and_exhaustion():
    ties = small([5] * 4)
    assert greedy.greedy_select(ties, 2) == [0, 1]
    assert greedy.guided_greedy_select(ties, 1, 1, 2, {"B": 2}) == [2, 3]
    assert greedy.guided_greedy_select(ties, 0, 1, 3, {"B": 1}) == [2, 0, 1]
    assert greedy.guided_greedy_select(ties, 0, 1, 2, {}) == [0, 1]
    full = small([1] * 4, [set(range(4))] * 4)
    assert greedy.guided_greedy_select(full, 1, 1, 7, {"B": 5}) == [2, 3, 0, 1]
    assert greedy.guided_greedy_select(small([]), .5, 1, 2, {}) == []
    assert greedy.guided_greedy_select(ties, 1, 1, 0, {}) == []


@pytest.mark.parametrize("bad", [-1, 1.01, math.nan, math.inf, -math.inf, True, "0.5", None])
def test_parameter_domain(bad):
    for alpha, beta in [(bad, .5), (.5, bad)]:
        with pytest.raises(ValueError):
            greedy.guided_greedy_select(build_toy_instance(), alpha, beta, 0, NORTH)
        with pytest.raises(ValueError):
            theoretical_guarantee_factor(alpha, beta)


@pytest.mark.parametrize("bad", [-1, 1.5, True, math.inf, math.nan])
def test_bad_budgets_and_guidance(bad):
    inst = build_toy_instance()
    with pytest.raises(ValueError):
        greedy.greedy_select(inst, bad)
    with pytest.raises(ValueError):
        greedy.guided_greedy_select(inst, 1, 1, bad, NORTH)
    with pytest.raises(ValueError):
        greedy.guided_greedy_select(inst, 1, 1, 2, {"North": bad})


def test_uncertified_prefix_and_unsupported_data():
    inst = build_toy_instance()
    assert compute_coverage(inst, [0]) == 40 < (1 - math.exp(-1)) * 100
    with pytest.raises(ValueError):
        greedy.guided_greedy_select(inst, 1, 1, 1, NORTH, initial_selected=[0])
    with pytest.raises(ValueError):
        greedy.greedy_select(inst, 1, initial_selected=[0])
    with pytest.raises(ValueError):
        greedy.guided_greedy_select(inst, 1, 1, 1, {"Missing": 1})
    inst.existing_facilities = frozenset({0})
    with pytest.raises(ValueError):
        greedy.guided_greedy_select(inst, 1, 1, 1, NORTH)
    for invalid in (-1, math.nan, math.inf):
        inst = build_toy_instance()
        inst.weights[0] = invalid
        with pytest.raises(ValueError):
            greedy.guided_greedy_select(inst, 1, 1, 1, NORTH)
        with pytest.raises(ValueError):
            greedy.greedy_select(inst, 1)

    inst = build_toy_instance()
    inst.coverage_sets[0] = frozenset({-1})
    with pytest.raises(ValueError, match="coverage index"):
        greedy.greedy_select(inst, 1)


def test_frozen_greenfield_gain_replay():
    path = Path(__file__).resolve().parents[1] / "data/frozen/s1-2024-v1/localities.csv"
    inst = load_israel_instance(path, advice_path=None, coverage_radius_km=15)
    assert inst.num_localities == 1219 and not inst.existing_facilities
    picks = greedy.guided_greedy_select(inst, .5, .7, 3, {"South": 3})
    assert len(set(picks)) == 3
    covered = set()
    for site in picks[:2]:
        gains = [sum(inst.localities[j].population for j in neighbors - covered)
                 for neighbors in inst.coverage_sets]
        assert 10 * gains[site] >= 7 * max(gains)
        covered.update(inst.coverage_sets[site])


@pytest.mark.parametrize("weights,sets,b,number_of_optima", [
    ([7, 3, 5, 1, 2], [{0, 1}, {1, 2}, {2, 3, 4}, {3}, {4}], 2, 1),
    ([2, 2, 2, 2], [{0, 1}, {1, 2}, {2, 3}, {0, 3}], 2, 2),
    ([0, 0, 0, 0], [{0}, {0, 1}, {2, 3}, {3}], 2, 6),
    ([1, 5, 2, 4], [{0, 1}, {1}, {2}, {2, 3}], 1, 2),
    ([1, 2, 3, 4], [{0, 1}, {1}, {2}, {2, 3}], 3, 2),
])
def test_bound_against_enumeration(weights, sets, b, number_of_optima):
    inst = small(weights, sets)
    ground = range(len(weights))

    def value(indices):
        covered = set().union(*(sets[i] for i in indices))
        return sum(weights[i] for i in covered)

    values = [value(s) for s in combinations(ground, b)]
    optimum = max(values)
    assert values.count(optimum) == number_of_optima
    exact = run_exact_ilp(inst, b)
    assert exact.validation_passed and exact.coverage == value(exact.selected_indices) == optimum
    for alpha, beta, quota in product((0, .25, .5, .75, 1), (0, .5, .7, 1), range(b + 1)):
        selected = greedy.guided_greedy_select(inst, alpha, beta, b, {"A": quota, "B": b - quota})
        assert len(set(selected)) == len(selected) == b
        k = math.ceil(Fraction(str(alpha)) * b)
        for i in range(k):
            before = selected[:i]
            best = max(value(before + [j]) - value(before) for j in ground if j not in before)
            assert value(selected[:i+1]) - value(before) >= Fraction(str(beta)) * best
        finite = 1 - (1 - Fraction(str(beta)) / b) ** k
        paper = 1 - (1 - beta / b) ** (alpha * b)
        exponential = 1 - math.exp(-alpha * beta)
        assert value(selected) >= finite * optimum
        assert float(finite) + 1e-14 >= paper >= exponential - 1e-14
        assert theoretical_guarantee_factor(alpha, beta) == pytest.approx(exponential)
