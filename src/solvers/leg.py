"""Algorithm 1: LEG (Large language model and Extended Greedy) Framework.

Implements:
- Step 1: Initial Greedy grid/locality allocation S_0 and district vector h(S_0).
- Step 2: LLM-powered district allocation (with <=2 facility move stability limit).
- Step 3: GuidedGreedy(alpha, beta, b, V, S, d) (Algorithm 2).
- Step 4: Verbal Reinforcement (or Quantitative Feedback ablation per Section 5.2).
- Step 5: Prompt Optimization Prompt_{i+1} = P_Fix || P_Editable_{i+1} (Eq. 6-7, 1-step window).
"""

from __future__ import annotations

import json
import math
import time
from typing import Any

from src.evaluator import (
    compute_advice_alignment,
    compute_coverage,
    compute_district_allocation,
    compute_district_coverage_contributions,
    compute_equity_gini,
)
from src.models import AllocationResult, ProblemInstance
from src.solvers.greedy import greedy_select, guided_greedy_select
from src.solvers.llm_client import BaseLLMClient, repair_district_allocation
from src.validator import validate_allocation


def _build_fixed_prompt(
    instance: ProblemInstance,
    budget: int,
    alpha: float,
    beta: float,
    initial_h: dict[str, int],
) -> str:
    """Build P_Fix (static task template in Eq. 6)."""
    district_stats_lines = []
    pops = instance.district_populations()
    elderly = instance.district_elderly_populations()
    caps = instance.district_capacities()
    for d in instance.districts:
        e_pct = 100.0 * elderly[d] / max(1, pops[d])
        district_stats_lines.append(
            f"  - {d}: {caps[d]} candidate localities, total_pop={pops[d]:,}, "
            f"elderly_65+={elderly[d]:,} ({e_pct:.1f}%)"
        )

    advice_lines = [
        f"  [{a.advice_id} | {a.expert_role}]: {a.text}" for a in instance.advice_items
    ]

    return (
        "You are an expert public-health operations planner optimizing emergency medical "
        "station locations across Israel's districts.\n"
        f"Total facility budget b = {budget}. Coverage radius = {instance.coverage_radius_km:g} km.\n"
        f"GuidedGreedy parameters: alpha={alpha}, beta={beta}.\n\n"
        "District Demographics & Capacities:\n"
        + "\n".join(district_stats_lines)
        + "\n\n"
        f"Initial Greedy district allocation h(S_0): {json.dumps(initial_h)}\n\n"
        "Stakeholder & Expert Advice Sentences (note: some may be in tension):\n"
        + ("\n".join(advice_lines) if advice_lines else "  (None provided)")
        + "\n\n"
        "Constraints for your proposed district allocation d:\n"
        f"1. Integers for every district summing to EXACTLY {budget}.\n"
        "2. Each district count must be between 0 and its candidate locality capacity.\n"
        "3. Stability rule: modify the districts of AT MOST 2 facilities compared to the current allocation.\n"
        'Return ONLY a JSON object of the form: {"allocation": {"DistrictName": count, ...}, "rationale": "brief reason"}.\n'
    )


def _build_reflection_prompt(
    prev_h: dict[str, int],
    curr_h: dict[str, int],
    delta_h: dict[str, int],
    prev_f: float,
    curr_f: float,
    delta_f: float,
    district_contrib: dict[str, float],
    advice_items_text: str,
) -> str:
    """Build Prompt_reflection for Step 4 verbal reinforcement."""
    return (
        "You are reviewing one optimization iteration of emergency medical facility placement in Israel.\n"
        f"Previous district allocation h(S_prev): {json.dumps(prev_h)} (Coverage f = {prev_f:,.0f})\n"
        f"Current  district allocation h(S_curr): {json.dumps(curr_h)} (Coverage f = {curr_f:,.0f})\n"
        f"Allocation difference Delta_h = {json.dumps(delta_h)}\n"
        f"Coverage difference   Delta_f = {delta_f:+,.0f} residents\n"
        f"Per-district coverage contributions: {json.dumps({k: round(v) for k, v in district_contrib.items()})}\n\n"
        "Expert Advice Criteria:\n"
        f"{advice_items_text}\n\n"
        "In 3 concise sentences: (i) describe how the allocation and coverage changed, and "
        "(ii) recommend specific, concrete district adjustments (up to 2 facilities) for the next iteration "
        "to improve alignment with expert advice while keeping strong population coverage."
    )


def run_leg(
    instance: ProblemInstance,
    budget: int,
    alpha: float,
    beta: float,
    llm_client: BaseLLMClient,
    iterations: int = 10,
    feedback_mode: str = "verbal",
    use_beta1_heuristic: bool = False,
    opt_coverage: float | None = None,
) -> AllocationResult:
    """Execute Algorithm 1 (LEG) with either 'verbal' or 'quantitative' feedback."""
    if feedback_mode not in ("verbal", "quantitative"):
        raise ValueError(f"feedback_mode must be 'verbal' or 'quantitative', got {feedback_mode}")

    t0 = time.perf_counter()

    # Step 1 (Init): Classic Greedy allocation S_0
    s_prev = greedy_select(instance, budget)
    h_prev = compute_district_allocation(instance, s_prev)
    f_prev = compute_coverage(instance, s_prev)
    align_prev, breakdown_prev = compute_advice_alignment(instance, s_prev, budget)
    gini_prev = compute_equity_gini(instance, s_prev)

    history: list[dict[str, Any]] = [
        {
            "iteration": 0,
            "coverage": f_prev,
            "coverage_pct": (100.0 * f_prev / instance.total_population) if instance.total_population > 0 else 0.0,
            "advice_alignment": align_prev,
            "equity_gini": gini_prev,
            "district_allocation": dict(h_prev),
            "delta_f": 0.0,
            "feedback_summary": "Initial Greedy baseline S_0",
        }
    ]

    # Trivial edge case: zero budget or empty instance
    if budget <= 0 or instance.num_localities == 0:
        runtime = time.perf_counter() - t0
        res = AllocationResult(
            method=f"LEG-{feedback_mode.title()}",
            selected_indices=s_prev,
            district_allocation=h_prev,
            coverage=f_prev,
            coverage_pct=0.0,
            advice_alignment=align_prev,
            advice_breakdown=breakdown_prev,
            equity_gini=gini_prev,
            runtime_sec=runtime,
            params={
                "budget": budget,
                "alpha": alpha,
                "beta": beta,
                "iterations": iterations,
                "feedback_mode": feedback_mode,
                "llm_backend": llm_client.backend_name,
            },
            iterations_history=history,
        )
        validate_allocation(instance, res, budget, opt_coverage=opt_coverage, alpha=alpha, beta=beta)
        return res

    # Optional Remark 2 pre-allocation when beta == 1.0
    min_greedy_selected: list[int] = []
    if use_beta1_heuristic and math.isclose(beta, 1.0) and alpha > 0.0:
        min_greedy_selected = greedy_select(instance, math.ceil(alpha * budget))

    p_fix = _build_fixed_prompt(instance, budget, alpha, beta, h_prev)
    p_editable = (
        f"\nCurrent iteration: 1.\n"
        f"Current district allocation: {json.dumps(h_prev)} (Coverage: {f_prev:,.0f}).\n"
        "Propose your refined district allocation."
    )

    advice_text_block = "\n".join(
        f"- [{a.advice_id}] {a.text}" for a in instance.advice_items
    )
    caps = instance.district_capacities()
    repair_logs: list[str] = []

    s_curr = list(s_prev)
    h_curr = dict(h_prev)
    f_curr = f_prev
    align_curr = align_prev
    breakdown_curr = breakdown_prev
    gini_curr = gini_prev

    for it in range(1, iterations + 1):
        prompt_i = p_fix + p_editable

        # Step 2 (LLM): propose district-level budget vector d
        raw_d, _raw_reason = llm_client.propose_district_allocation(
            prompt=prompt_i,
            instance=instance,
            budget=budget,
            prev_allocation=h_curr,
            iteration=it,
            feedback_mode=feedback_mode,
        )
        d_repaired, repair_notes = repair_district_allocation(
            proposed=raw_d,
            prev_allocation=h_curr,
            districts=instance.districts,
            budget=budget,
            capacities=caps,
            max_step_moves=2,
        )
        repair_logs.extend(repair_notes)

        # Step 3 (Solve): GuidedGreedy(alpha, beta, b, V, S_base, d)
        if use_beta1_heuristic and min_greedy_selected:
            # Subtract already-placed greedy facilities from district budget
            h_min = compute_district_allocation(instance, min_greedy_selected)
            rem_d = {d: max(0, d_repaired[d] - h_min[d]) for d in instance.districts}
            s_next = guided_greedy_select(
                instance=instance,
                alpha=0.0,
                beta=1.0,
                budget=budget,
                district_budget=rem_d,
                initial_selected=min_greedy_selected,
            )
        else:
            s_next = guided_greedy_select(
                instance=instance,
                alpha=alpha,
                beta=beta,
                budget=budget,
                district_budget=d_repaired,
                initial_selected=None,
            )

        h_next = compute_district_allocation(instance, s_next)
        f_next = compute_coverage(instance, s_next)
        align_next, breakdown_next = compute_advice_alignment(instance, s_next, budget)
        gini_next = compute_equity_gini(instance, s_next)

        # Step 4 (Compare & Feedback): Eq. (5)
        delta_f = f_next - f_curr
        delta_h = {d: h_next[d] - h_curr[d] for d in instance.districts}
        contrib = compute_district_coverage_contributions(instance, s_next)

        if feedback_mode == "verbal":
            refl_prompt = _build_reflection_prompt(
                prev_h=h_curr,
                curr_h=h_next,
                delta_h=delta_h,
                prev_f=f_curr,
                curr_f=f_next,
                delta_f=delta_f,
                district_contrib=contrib,
                advice_items_text=advice_text_block,
            )
            feedback_text = llm_client.generate_verbal_feedback(
                reflection_prompt=refl_prompt,
                instance=instance,
                prev_allocation=h_curr,
                curr_allocation=h_next,
                delta_f=delta_f,
                budget=budget,
            )
        else:
            # Quantitative feedback ablation (Section 5.2): numeric signals only
            feedback_text = (
                f"Numeric evaluation — Coverage: {f_next:,.0f} (Delta_f={delta_f:+,.0f}), "
                f"Advice Alignment Score: {align_next:.3f} (Delta_g={align_next - align_curr:+.3f}), "
                f"Delta_h={json.dumps(delta_h)}."
            )

        # Step 5 (Optimize Prompt): 1-step window update (Eq. 6-7, Section 5.4)
        p_editable = (
            f"\nCurrent iteration: {it + 1}.\n"
            f"Previous district allocation: {json.dumps(h_curr)} (Coverage: {f_curr:,.0f}).\n"
            f"Current  district allocation: {json.dumps(h_next)} (Coverage: {f_next:,.0f}).\n"
            f"Feedback from iteration {it}: {feedback_text}\n"
            "Propose your updated district allocation (modifying at most 2 facilities)."
        )

        s_curr, h_curr, f_curr = s_next, h_next, f_next
        align_curr, breakdown_curr, gini_curr = align_next, breakdown_next, gini_next

        history.append(
            {
                "iteration": it,
                "coverage": f_curr,
                "coverage_pct": (100.0 * f_curr / instance.total_population) if instance.total_population > 0 else 0.0,
                "advice_alignment": align_curr,
                "equity_gini": gini_curr,
                "district_allocation": dict(h_curr),
                "delta_f": delta_f,
                "feedback_summary": feedback_text[:200],
            }
        )

    runtime = time.perf_counter() - t0
    cov_pct = (100.0 * f_curr / instance.total_population) if instance.total_population > 0 else 0.0

    result = AllocationResult(
        method=f"LEG-{feedback_mode.title()}",
        selected_indices=s_curr,
        district_allocation=h_curr,
        coverage=f_curr,
        coverage_pct=cov_pct,
        advice_alignment=align_curr,
        advice_breakdown=breakdown_curr,
        equity_gini=gini_curr,
        runtime_sec=runtime,
        params={
            "budget": budget,
            "alpha": alpha,
            "beta": beta,
            "iterations": iterations,
            "feedback_mode": feedback_mode,
            "use_beta1_heuristic": use_beta1_heuristic,
            "llm_backend": llm_client.backend_name,
        },
        iterations_history=history,
        notes="; ".join(repair_logs[:5]) if repair_logs else "Clean execution",
    )
    validate_allocation(
        instance, result, budget, opt_coverage=opt_coverage, alpha=alpha, beta=beta
    )
    return result
