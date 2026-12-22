"""LLM client abstraction for LEG: Real Google Gemini API + seeded offline simulator."""

from __future__ import annotations

import json
import os
import random
import re
import time
from abc import ABC, abstractmethod
from typing import Any

from dotenv import load_dotenv

from src.evaluator import compute_advice_alignment, evaluate_single_advice
from src.models import ProblemInstance

load_dotenv()


def repair_district_allocation(
    proposed: dict[str, int],
    prev_allocation: dict[str, int],
    districts: list[str],
    budget: int,
    capacities: dict[str, int],
    max_step_moves: int = 2,
) -> tuple[dict[str, int], list[str]]:
    """Enforce feasibility (sum==budget, 0<=d_i<=cap_i) and stability (<= max_step_moves).

    Section 4.1 (Step 2) of Trabelsi et al. (2026):
    'To maintain stability, we restrict the LLM to modify the districts of at most
    two facilities per iteration.'
    """
    notes: list[str] = []
    clean = {d: max(0, min(capacities.get(d, budget), int(round(proposed.get(d, 0))))) for d in districts}

    # 1. Fix total sum to match budget
    diff = budget - sum(clean.values())
    if diff != 0:
        notes.append(f"Adjusted proposed sum by {diff:+d} to match budget={budget}.")
    while diff > 0:
        elig = [d for d in districts if clean[d] < capacities.get(d, budget)]
        if not elig:
            break
        # Add to district that was closest to proposed or has largest spare capacity
        d_add = max(elig, key=lambda d: capacities.get(d, budget) - clean[d])
        clean[d_add] += 1
        diff -= 1
    while diff < 0:
        elig = [d for d in districts if clean[d] > 0]
        if not elig:
            break
        d_sub = max(elig, key=lambda d: clean[d])
        clean[d_sub] -= 1
        diff += 1

    # 2. Enforce at most `max_step_moves` facility transfers from prev_allocation
    if max_step_moves is not None and sum(prev_allocation.values()) == budget:
        deltas = {d: clean[d] - prev_allocation.get(d, 0) for d in districts}
        total_moved = sum(v for v in deltas.values() if v > 0)
        if total_moved > max_step_moves:
            notes.append(
                f"Clamped LLM move size from {total_moved} to {max_step_moves} for stability."
            )
            clamped = dict(prev_allocation)
            pos_list = [d for d in districts for _ in range(max(0, deltas[d]))]
            neg_list = [d for d in districts for _ in range(max(0, -deltas[d]))]
            for d_in, d_out in zip(pos_list[:max_step_moves], neg_list[:max_step_moves]):
                if clamped[d_out] > 0 and clamped[d_in] < capacities.get(d_in, budget):
                    clamped[d_out] -= 1
                    clamped[d_in] += 1
            clean = clamped

    return clean, notes


def _extract_json_dict(raw_text: str) -> dict[str, Any]:
    """Robustly parse a JSON object from an LLM response (handles code fences)."""
    text = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        brace = re.search(r"(\{.*\})", text, flags=re.DOTALL)
        if brace:
            text = brace.group(1)
    return json.loads(text)


class BaseLLMClient(ABC):
    """Abstract interface used by Algorithm 1 (LEG)."""

    backend_name: str = "base"

    @abstractmethod
    def propose_district_allocation(
        self,
        prompt: str,
        instance: ProblemInstance,
        budget: int,
        prev_allocation: dict[str, int],
        iteration: int,
        feedback_mode: str = "verbal",
    ) -> tuple[dict[str, int], str]:
        """Return (proposed_district_budget, raw_reasoning_text)."""

    @abstractmethod
    def generate_verbal_feedback(
        self,
        reflection_prompt: str,
        instance: ProblemInstance,
        prev_allocation: dict[str, int],
        curr_allocation: dict[str, int],
        delta_f: float,
        budget: int,
    ) -> str:
        """Return natural-language reflection feedback for prompt optimization (Step 4)."""


class GeminiLLMClient(BaseLLMClient):
    """Real Google Gemini API client using google-genai SDK (default: gemini-2.5-flash)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.7,
        max_retries: int = 6,
        min_interval_sec: float = 0.4,
    ) -> None:
        from google import genai
        from google.genai import types

        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        if not self.api_key or self.api_key == "your_gemini_api_key_here":
            raise ValueError(
                "Missing valid GEMINI_API_KEY. Set it in .env or environment variables."
            )
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.temperature = temperature
        self.max_retries = max_retries
        self.min_interval_sec = min_interval_sec
        self._last_call_ts = 0.0
        self.backend_name = f"gemini:{self.model}"
        self._client = genai.Client(api_key=self.api_key)
        self._types = types
        self.api_calls = 0

    def _call_with_retry(self, prompt: str, json_mode: bool = False) -> str:
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            elapsed = time.perf_counter() - self._last_call_ts
            if self.min_interval_sec > 0 and elapsed < self.min_interval_sec:
                time.sleep(self.min_interval_sec - elapsed)
            try:
                cfg_kwargs: dict[str, Any] = {"temperature": self.temperature}
                if json_mode:
                    cfg_kwargs["response_mime_type"] = "application/json"
                self._last_call_ts = time.perf_counter()
                resp = self._client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=self._types.GenerateContentConfig(**cfg_kwargs),
                )
                self.api_calls += 1
                return (resp.text or "").strip()
            except Exception as exc:
                last_err = exc
                err_str = str(exc)
                # Respect longer retry delay on 429 rate-limit errors
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    m = re.search(r"retry in (\d+(?:\.\d+)?)s", err_str, flags=re.IGNORECASE)
                    sleep_sec = float(m.group(1)) + 1.5 if m else min(60.0, 5.0 * (attempt + 1))
                else:
                    sleep_sec = min(20.0, 2.0 ** (attempt + 1))
                time.sleep(sleep_sec)
        raise RuntimeError(f"Gemini API call failed after {self.max_retries} retries: {last_err}")

    def propose_district_allocation(
        self,
        prompt: str,
        instance: ProblemInstance,
        budget: int,
        prev_allocation: dict[str, int],
        iteration: int,
        feedback_mode: str = "verbal",
    ) -> tuple[dict[str, int], str]:
        raw = self._call_with_retry(prompt, json_mode=True)
        try:
            parsed = _extract_json_dict(raw)
            alloc_obj = parsed.get("allocation", parsed)
            proposed = {d: int(alloc_obj.get(d, prev_allocation.get(d, 0))) for d in instance.districts}
        except Exception:
            # Safe fallback to previous allocation if malformed
            proposed = dict(prev_allocation)
        return proposed, raw

    def generate_verbal_feedback(
        self,
        reflection_prompt: str,
        instance: ProblemInstance,
        prev_allocation: dict[str, int],
        curr_allocation: dict[str, int],
        delta_f: float,
        budget: int,
    ) -> str:
        return self._call_with_retry(reflection_prompt, json_mode=False)


class SimulatedLLMClient(BaseLLMClient):
    """Seeded offline LLM simulator for unit tests and dry-run pipeline verification.

    Clearly tagged with backend_name='simulated_offline' so offline test runs are never
    confused with live Gemini API experiments.
    Models the empirical behavior of verbal vs. quantitative feedback:
    - 'verbal': uses structured natural-language gap diagnosis over unmet advice rules
      (higher alignment convergence, small stochastic exploration).
    - 'quantitative': relies only on aggregate scalar signal + local perturbation
      (slightly higher coverage retention, lower qualitative alignment, as in Section 5.2).
    """

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.backend_name = "simulated_offline"
        self.api_calls = 0

    def _score_district_vector(
        self, h: dict[str, int], instance: ProblemInstance, budget: int
    ) -> float:
        if not instance.advice_items:
            return 1.0
        scores = [
            evaluate_single_advice(item, h, budget, instance)
            for item in instance.advice_items
        ]
        return float(sum(scores) / len(scores))

    def propose_district_allocation(
        self,
        prompt: str,
        instance: ProblemInstance,
        budget: int,
        prev_allocation: dict[str, int],
        iteration: int,
        feedback_mode: str = "verbal",
    ) -> tuple[dict[str, int], str]:
        self.api_calls += 1
        districts = instance.districts
        caps = instance.district_capacities()
        pops = instance.district_populations()
        max_pop = max(pops.values()) if pops else 1

        # Generate candidate 1-move and 2-move neighbors around prev_allocation
        candidates: list[dict[str, int]] = [dict(prev_allocation)]
        for d_out in districts:
            if prev_allocation.get(d_out, 0) <= 0:
                continue
            for d_in in districts:
                if d_in == d_out or prev_allocation.get(d_in, 0) >= caps.get(d_in, budget):
                    continue
                cand = dict(prev_allocation)
                cand[d_out] -= 1
                cand[d_in] += 1
                candidates.append(cand)

        # Also sample some 2-facility moves
        for _ in range(min(25, len(districts) * 4)):
            cand = dict(prev_allocation)
            for _step in range(2):
                donors = [d for d in districts if cand[d] > 0]
                receivers = [d for d in districts if cand[d] < caps.get(d, budget)]
                if not donors or not receivers:
                    break
                d_out = self.rng.choice(donors)
                d_in = self.rng.choice(receivers)
                if d_in != d_out:
                    cand[d_out] -= 1
                    cand[d_in] += 1
            candidates.append(cand)

        # Verbal mode reads nuanced qualitative gaps; quantitative mode weights coverage proxy more & has higher noise
        if feedback_mode == "verbal":
            align_w, pop_w, noise_scale = 0.85, 0.15, 0.035
        else:
            align_w, pop_w, noise_scale = 0.42, 0.58, 0.085

        def eval_cand(h: dict[str, int]) -> float:
            align = self._score_district_vector(h, instance, budget)
            pop_proxy = sum((h[d] / max(1, budget)) * (pops[d] / max_pop) for d in districts)
            noise = self.rng.gauss(0.0, noise_scale)
            return align_w * align + pop_w * pop_proxy + noise

        best = max(candidates, key=eval_cand)
        reasoning = (
            f"[simulated_offline/{feedback_mode}] iter={iteration}: "
            f"proposed shift from {prev_allocation} to {best}."
        )
        return best, reasoning

    def generate_verbal_feedback(
        self,
        reflection_prompt: str,
        instance: ProblemInstance,
        prev_allocation: dict[str, int],
        curr_allocation: dict[str, int],
        delta_f: float,
        budget: int,
    ) -> str:
        self.api_calls += 1
        weak = []
        for item in instance.advice_items:
            sc = evaluate_single_advice(item, curr_allocation, budget, instance)
            if sc < 0.85:
                weak.append((sc, item.advice_id, item.text))
        weak.sort(key=lambda x: x[0])
        top_gaps = "; ".join(f"{aid} (score={sc:.2f})" for sc, aid, _ in weak[:3])
        if not top_gaps:
            top_gaps = "All major advice criteria are well satisfied; prioritize preserving coverage."
        return (
            f"Observed coverage change Delta_f={delta_f:+,.0f}. "
            f"Remaining qualitative alignment gaps: {top_gaps}. "
            f"Next iteration should shift up to 2 facilities toward underrepresented advice priorities "
            f"while avoiding steep drops in high-density districts."
        )
