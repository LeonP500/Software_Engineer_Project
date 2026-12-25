"""Scripted single-round Algorithm 1 checks. Neither a provider nor a simulator is needed."""
import json
import math
from dataclasses import replace
from itertools import combinations, product

import pytest

from scripts.run_toy_example import build_toy_instance
from src.solvers.leg import run_leg
from src.solvers.llm_client import BaseLLMClient, SimulatedLLMClient

SPLIT = {"Center": 1, "North": 1}
ALL_CENTER = {"Center": 2, "North": 0}
ALL_NORTH = {"Center": 0, "North": 2}


class Script(BaseLLMClient):
    backend_name = "scripted_test"

    def __init__(self, *proposals):
        self.responses = iter(proposals)
        self.calls = []
        self.proposals = []
        self.reflections = []

    def propose_district_allocation(self, **kwargs):
        self.calls.append("proposal")
        self.proposals.append(kwargs)
        return next(self.responses).copy(), "private script marker"

    def generate_verbal_feedback(self, **kwargs):
        self.calls.append("reflection")
        self.reflections.append(kwargs)
        return f"review-{len(self.reflections)}"


def test_leg_trace_with_scripted_client():
    # The first proposed North-only vector loses one pick to the protected maximum.
    # The third proposal is short by one. North has more spare capacity.
    short = {"Center": 1, "North": 0}
    client = Script(ALL_NORTH, ALL_CENTER, short, ALL_CENTER)
    res = run_leg(build_toy_instance(), 2, .5, 1, client, iterations=4)
    history = res.iterations_history
    assert client.calls == ["proposal", "reflection"] * 4
    assert [h["iteration"] for h in history] == [0, 1, 2, 3, 4]
    assert [h["selected_indices"] for h in history] == [[3, 1], [3, 1], [3, 2], [3, 1], [3, 2]]
    assert [h["coverage"] for h in history] == [170, 170, 150, 170, 150]
    assert [h["delta_f"] for h in history] == [0, 0, -20, 20, -20]
    assert [h["advice_alignment"] for h in history] == [.5, .5, 0, .5, 0]
    assert [h["proposed_allocation"] for h in history[1:]] == [ALL_NORTH, ALL_CENTER, short, ALL_CENTER]
    assert [h["desired_allocation"] for h in history[1:]] == [ALL_NORTH, ALL_CENTER, SPLIT, ALL_CENTER]
    assert history[3]["repair_notes"] and not history[1]["repair_notes"]
    actual = [SPLIT, SPLIT, ALL_CENTER, SPLIT, ALL_CENTER]
    assert [h["district_allocation"] for h in history] == actual
    for i, (proposal, reflection) in enumerate(zip(client.proposals, client.reflections, strict=True), 1):
        prompt = proposal["prompt"]
        assert proposal["prev_allocation"] == reflection["prev_allocation"] == actual[i - 1]
        assert proposal["iteration"] == i and proposal["feedback_mode"] == "verbal"
        assert f"Current iteration: {i}." in prompt
        assert "TOY_A1" in prompt and "total_pop=110" in prompt
        assert f"Initial Greedy district allocation h(S_0): {json.dumps(SPLIT)}" in prompt
        assert "private script marker" not in prompt and "Advice Alignment Score" not in prompt
        assert json.dumps(actual[i - 1]) in prompt.split(f"Current iteration: {i}.")[1]
        if i == 1:
            assert "Coverage: 170" in prompt and "Feedback from iteration" not in prompt
        else:
            assert f"Previous district allocation: {json.dumps(actual[i - 2])}" in prompt
        for j in range(1, 5):
            assert (f"review-{j}" in prompt) == (j == i - 1)
        delta = {d: actual[i][d] - actual[i - 1][d] for d in SPLIT}
        assert history[i]["delta_h"] == delta
        assert reflection["curr_allocation"] == actual[i]
        assert reflection["delta_f"] == history[i]["delta_f"]
        message = reflection["reflection_prompt"]
        assert f"Delta_h = {json.dumps(delta)}" in message
        assert f"Delta_f = {history[i]['delta_f']:+.0f} residents" in message
        assert json.dumps({"Center": 100, "North": 70} if actual[i] == SPLIT
                          else {"Center": 150, "North": 0}) in message
        assert "TOY_A1" in message and "Advice Alignment Score" not in message
        assert history[i]["feedback_summary"] == f"review-{i}"
    # A worse final solution must not be replaced by an earlier best.
    assert res.validation_passed and res.selected_indices == [3, 2]
    assert res.district_allocation == ALL_CENTER and res.coverage == 150
    assert res.advice_alignment == 0 and res.advice_breakdown == {"TOY_A1": 0}


def test_quantitative_protocol_and_zero_iterations():
    client = Script(ALL_NORTH, SPLIT)
    result = run_leg(build_toy_instance(), 2, 0, 1, client, 2, "quantitative")
    assert client.calls == ["proposal", "proposal"]
    first, second = client.proposals
    assert "Advice Alignment Score" not in first["prompt"]
    assert "TOY_A1" in first["prompt"] and "TOY_A1" in second["prompt"]
    assert second["prev_allocation"] == ALL_NORTH
    assert "Coverage: 110 (Delta_f=-60)" in second["prompt"]
    assert "Advice Alignment Score: 1.000 (Delta_g=+0.500)" in second["prompt"]
    assert 'Delta_h={"Center": -1, "North": 1}' in second["prompt"]
    assert result.coverage == 170 and result.district_allocation == SPLIT
    idle = Script()
    initial = run_leg(build_toy_instance(), 2, 0, 1, idle, 0)
    assert not idle.calls and initial.selected_indices == [3, 1]
    assert len(initial.iterations_history) == 1


def test_budget_cap_precedes_prompt_and_repair():
    client = Script({"Center": 2, "North": 2})
    result = run_leg(build_toy_instance(), 5, .5, 1, client, 1)
    assert result.params["budget"] == 5 and result.params["effective_budget"] == 4
    assert client.proposals[0]["budget"] == client.reflections[0]["budget"] == 4
    assert "EXACTLY 4" in client.proposals[0]["prompt"]
    assert result.iterations_history[1]["desired_allocation"] == {"Center": 2, "North": 2}
    assert result.validation_passed and result.coverage == 260


def test_final_iterate_bound_on_overlapping_neighborhoods():
    inst = build_toy_instance()
    covers = [{0, 1}, {0, 1, 2}, {1, 2, 3}, {2, 3}]
    inst.coverage_sets = list(map(frozenset, covers))

    def objective(indices):
        return sum(inst.localities[j].population for j in set().union(*(covers[i] for i in indices)))

    optimum = max(objective(s) for s in combinations(range(4), 2))
    assert optimum == 260
    for alpha, beta in product((0, .25, .5, .75, 1), (0, .5, .7, 1)):
        result = run_leg(inst, 2, alpha, beta, Script(SPLIT, ALL_NORTH), 2, opt_coverage=optimum)
        k = math.ceil(alpha * 2)
        assert result.validation_passed
        assert result.coverage == objective(result.selected_indices)
        assert result.coverage >= (1 - (1 - beta / 2) ** k) * optimum - 1e-12
        for row in result.iterations_history[1:]:
            for i in range(k):
                picks = row["selected_indices"]
                prefix = picks[:i]
                best = max(objective(prefix + [j]) - objective(prefix) for j in range(4) if j not in prefix)
                assert objective(picks[:i+1]) - objective(prefix) >= beta * best


def test_simulated_zero_population_has_no_division_by_zero():
    inst = build_toy_instance()
    inst.weights.fill(0)
    inst.localities = [replace(loc, population=0, elderly_65plus=0, children_0_5=0)
                       for loc in inst.localities]
    result = run_leg(inst, 2, .5, 1, SimulatedLLMClient(7), 1)
    assert result.validation_passed and result.coverage == result.coverage_pct == 0
    assert len(set(result.selected_indices)) == 2


@pytest.mark.parametrize("override", [
    {"iterations": -1}, {"iterations": 1.5}, {"iterations": True}, {"iterations": math.inf},
    {"alpha": 1.2}, {"beta": math.nan}, {"feedback_mode": "unknown"},
    {"use_beta1_heuristic": True}, {"budget": -1}, {"budget": True},
])
def test_invalid_leg_arguments_before_any_call(override):
    args = dict(budget=0, alpha=.5, beta=1, iterations=0)
    client = Script()
    with pytest.raises(ValueError):
        run_leg(build_toy_instance(), llm_client=client, **(args | override))
    assert not client.calls
