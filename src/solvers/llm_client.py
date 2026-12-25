"""LLM client abstraction for LEG: Real Google Gemini API + seeded offline simulator."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
from abc import ABC, abstractmethod
from typing import Any


from src.evaluator import compute_advice_alignment, evaluate_single_advice
from src.models import ProblemInstance



class ProposalError(ValueError):
    """Safe local reason for rejecting an allocation without logging provider text."""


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
    keys = set(districts)
    if len(keys) != len(districts) or type(budget) is not int or budget < 0:
        raise ProposalError("Invalid districts or effective budget")
    if type(max_step_moves) is not int or not 0 <= max_step_moves <= 2:
        raise ProposalError("Move limit must be an integer in [0, 2]")
    for label, vector in (("proposal", proposed), ("previous allocation", prev_allocation),
                          ("capacities", capacities)):
        if (not isinstance(vector, dict) or set(vector) != keys
                or any(type(count) is not int for count in vector.values())):
            raise ProposalError(f"Invalid {label}: expected one integer per district")
    if budget > sum(capacities.values()):
        raise ProposalError("Insufficient capacity for district allocation")
    if sum(prev_allocation.values()) != budget or any(
        not 0 <= prev_allocation[d] <= capacities[d] for d in districts
    ):
        raise ProposalError("Previous realized allocation is infeasible")

    notes: list[str] = []
    clean = {d: max(0, min(capacities[d], proposed[d])) for d in districts}
    if clean != proposed:
        notes.append("Clipped proposed counts to district capacities.")

    # 1. Fix total sum to match budget
    diff = budget - sum(clean.values())
    if diff != 0:
        notes.append(f"Adjusted proposed sum by {diff:+d} to match budget={budget}.")
    while diff > 0:
        elig = [d for d in districts if clean[d] < capacities[d]]
        if not elig:
            raise ProposalError("No district has spare capacity")
        # Add to district that was closest to proposed or has largest spare capacity
        d_add = max(elig, key=lambda d: capacities[d] - clean[d])
        clean[d_add] += 1
        diff -= 1
    while diff < 0:
        elig = [d for d in districts if clean[d] > 0]
        if not elig:
            raise ProposalError("Cannot reduce proposed allocation")
        d_sub = max(elig, key=lambda d: clean[d])
        clean[d_sub] -= 1
        diff += 1

    # 2. Enforce at most `max_step_moves` facility transfers from prev_allocation
    deltas = {d: clean[d] - prev_allocation[d] for d in districts}
    total_moved = sum(max(0, v) for v in deltas.values())
    if total_moved > max_step_moves:
        notes.append(f"Clamped LLM move size from {total_moved} to {max_step_moves} for stability.")
        # Move directly toward a feasible target. Each transfer stays within both endpoints.
        clean = dict(prev_allocation)
        for _ in range(max_step_moves):
            donor = next(d for d in districts if deltas[d] < 0)
            receiver = next(d for d in districts if deltas[d] > 0)
            clean[donor] -= 1
            clean[receiver] += 1
            deltas[donor] += 1
            deltas[receiver] -= 1
    return clean, notes


def _extract_json_dict(raw_text: str) -> dict[str, Any]:
    """Robustly parse a JSON object from an LLM response (handles code fences)."""
    def unique_keys(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ProposalError("Duplicate JSON field in proposal")
        return fields

    text = raw_text.strip()
    fence = re.fullmatch(r"`{3}(?:json)?\s*(\{.*\})\s*`{3}", text, flags=re.DOTALL)
    try:
        parsed = json.loads(fence.group(1) if fence else text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as exc:
        raise ProposalError("Malformed JSON proposal") from exc
    if not isinstance(parsed, dict):
        raise ProposalError("Expected an allocation object")
    return parsed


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


class ProviderError(Exception):
    """A classified request failure. It never carries the provider message."""
    def __init__(self, outcome, *, code=None, quota=None, cause="", retry_after=None):
        super().__init__(outcome)
        self.outcome, self.code, self.quota = outcome, code, quota
        self.cause, self.retry_after = cause, retry_after


BACKOFF = (10., 20., 40., 60., 60.)  # Seconds before attempts two to six.
MAX_RETRY_DELAY = 120.


def _error_details(exc):
    """Structured google.rpc details, or an empty list for any other shape."""
    body = getattr(exc, "details", None)
    if isinstance(body, dict):
        body = body.get("error", body)
        body = body.get("details") if isinstance(body, dict) else None
    return [d for d in body if isinstance(d, dict)] if isinstance(body, list) else []


def classify_failure(exc):
    """Decide from status codes, structured details and exception types, never from message text."""
    import httpx2

    code = getattr(exc, "code", None)
    code = code if type(code) is int else None
    cause = type(exc).__name__
    if code is None:
        # A connect timeout never reached the provider, so it is a connection failure.
        if isinstance(exc, (httpx2.TimeoutException, TimeoutError)) and not isinstance(exc, httpx2.ConnectTimeout):
            return ProviderError("timeout", cause=cause)
        if isinstance(exc, (httpx2.TransportError, ConnectionError)):
            return ProviderError("connection", cause=cause)
        return ProviderError("uncertain", cause=cause)
    details = _error_details(exc)
    if code == 429:
        quotas = [str(v.get("quotaId", "")) for d in details if isinstance(d.get("violations"), list)
                  for v in d["violations"] if isinstance(v, dict)]
        if any("PerDay" in q for q in quotas):
            return ProviderError("daily_quota", code=code, quota="day", cause=cause)
        delay = next((float(m.group(1)) for d in details
                      if (m := re.fullmatch(r"(\d{1,6}(?:\.\d+)?)s", str(d.get("retryDelay", ""))))), None)
        return ProviderError("rate_limit", code=code, cause=cause,
                             quota="minute" if any("PerMinute" in q for q in quotas) else "unspecified",
                             retry_after=None if delay is None else min(delay, MAX_RETRY_DELAY))
    if code in (500, 502, 503):
        return ProviderError("server_error", code=code, cause=cause)
    if code in (408, 504):
        return ProviderError("timeout", code=code, cause=cause)
    # Google reports a bad key as 400 with a structured reason.
    if code in (401, 403) or any(d.get("reason") == "API_KEY_INVALID" for d in details):
        return ProviderError("auth", code=code, cause=cause)
    if 400 <= code < 500:
        return ProviderError("invalid_request", code=code, cause=cause)
    return ProviderError("uncertain", code=code, cause=cause)


class GeminiLLMClient:
    """One SDK attempt per call. The recording layer controls retries."""
    def __init__(self, model, *, authorized=False, timeout_ms=None, max_output_tokens=None,
                 seed=None, thinking_level=None, gate=None, execution_id=None):
        if authorized is not True:
            raise PermissionError("Fresh live execution requires explicit authorization")
        if any(type(v) is not int or v <= 0 for v in (timeout_ms, max_output_tokens, seed)):
            raise ValueError("Explicit provider timeout, output bound and seed required")
        if thinking_level != "MINIMAL":
            raise ValueError("Unapproved thinking level")
        from src.dispatch import DispatchGate
        if not isinstance(gate, DispatchGate) or not execution_id:
            raise PermissionError("Live transport requires a validated dispatch gate")
        self.gate, self.execution_id = gate, execution_id
        self.settings = dict(max_output_tokens=max_output_tokens, seed=seed)
        self.thinking_level = thinking_level
        from google import genai
        from google.genai import types

        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key or key == "your_gemini_api_key_here":
            raise ValueError("Missing GEMINI_API_KEY")
        self._client = genai.Client(api_key=key, http_options=types.HttpOptions(
            timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1)))
        self._types = types
        self.model = model

    def generate(self, prompt, kind):
        cfg = dict(self.settings, thinking_config=self._types.ThinkingConfig(
            thinking_level=self._types.ThinkingLevel(self.thinking_level)))
        if kind == "proposal":
            cfg["response_mime_type"] = "application/json"
        cfg = self._types.GenerateContentConfig(**cfg)
        self.gate.consume(self.execution_id, kind, text_digest(prompt))
        try:
            return self._client.models.generate_content(model=self.model, contents=prompt, config=cfg)
        except Exception as exc:
            raise classify_failure(exc) from None


def scripted_response(kind, kwargs):
    """Fixed offline fixture. No sampling or external service."""
    if kind == "proposal":
        return json.dumps({"allocation": kwargs["prev_allocation"]})
    return "Keep the previous district counts."


def text_digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _response_metadata(response):
    usage = getattr(response, "usage_metadata", None)
    tokens = {}
    for name in ("prompt_token_count", "candidates_token_count", "total_token_count",
                 "cached_content_token_count", "thoughts_token_count"):
        value = getattr(usage, name, None)
        if type(value) is int and value >= 0:
            tokens[name] = value
    revision = getattr(response, "model_version", None)
    if not isinstance(revision, str) or not re.fullmatch(r"gemini-[a-zA-Z0-9.\-]+", revision):
        revision = None
    response_id = getattr(response, "response_id", None)
    candidates = getattr(response, "candidates", None) or [None]
    finish = getattr(candidates[0], "finish_reason", None)
    finish = getattr(finish, "name", finish)
    if not isinstance(finish, str) or not re.fullmatch(r"[A-Z_]{1,40}", finish):
        finish = None
    return dict(model_revision=revision, usage=tokens or None, finish_reason=finish,
                response_id_sha256=text_digest(response_id) if isinstance(response_id, str) else None)


def _saved_text(raw):
    """Keep the full reply for local evidence unless it would store the key."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    withheld = bool(key) and key in raw
    return dict(text=None if withheld else raw, text_withheld=withheld)


class RecordedClient(BaseLLMClient):
    """Request log with bounded metadata and the full reply text, never keys or provider errors."""
    def __init__(self, config, seed, emit, *, authorized=False, gate=None, key=None):
        self.mode = config["mode"]
        self.config = config
        self.seed = seed
        self.emit = emit
        self.wait = lambda backoff: 0.
        self.step = 0
        if self.mode == "live":
            if gate is None or not key or gate.pause_reason:
                raise ProposalError("No active dispatch allowance")
            self.emit = lambda kind, **data: gate.emit(key, kind, **data)
            self.wait = gate.wait
            self.live = GeminiLLMClient(config["model"], authorized=authorized, gate=gate, execution_id=key,
                                        timeout_ms=config["timeout_ms"], seed=seed,
                                        thinking_level=config["thinking_level"],
                                        max_output_tokens=config["max_output_tokens"])
            self.backend_name = "gemini:" + config["model"]
        elif self.mode == "simulation":
            self.sim = SimulatedLLMClient(seed=seed)
            self.backend_name = self.sim.backend_name
        elif self.mode == "scripted":
            self.backend_name = "scripted_offline"
        else:
            raise ValueError("No provider permitted in replay")

    def _send(self, kind, prompt, kwargs):
        if self.mode == "live":
            response = self.live.generate(prompt, kind)
            return response.text or "", _response_metadata(response)
        if self.mode == "scripted":
            return scripted_response(kind, kwargs), {}
        if kind == "proposal":
            proposal, _ = self.sim.propose_district_allocation(**kwargs)
            return json.dumps({"allocation": proposal}), {}
        return self.sim.generate_verbal_feedback(**kwargs), {}

    def _request(self, kind, kwargs):
        prompt = kwargs["prompt" if kind == "proposal" else "reflection_prompt"]
        backoff = 0.
        for attempt in range(1, self.config["max_attempts"] + 1):
            waited = self.wait(backoff)
            info = dict(operation=kind, iteration=self.step, attempt=attempt)
            self.emit("request", **info, prompt_sha256=text_digest(prompt), seed=self.seed, waited_sec=waited)
            try:
                raw, metadata = self._send(kind, prompt, kwargs)
                if not isinstance(raw, str):
                    raise TypeError("Invalid response text")
                evidence = dict(info, **metadata, **_saved_text(raw), response_sha256=text_digest(raw))
            except Exception as exc:
                failure = exc if isinstance(exc, ProviderError) else ProviderError(
                    "uncertain", cause=type(exc).__name__)
                retry = failure.outcome in ("rate_limit", "server_error")
                if retry and attempt == self.config["max_attempts"]:
                    failure.outcome, retry = "exhausted", False
                self.emit("response", **info, outcome=failure.outcome, code=failure.code,
                          quota=failure.quota, cause=failure.cause)
                if not retry:
                    raise ProposalError(f"Provider request failed: {failure.outcome}") from None
                backoff = BACKOFF[attempt-1] if failure.retry_after is None else failure.retry_after
                continue
            except BaseException:
                self.emit("response", **info, outcome="interrupted")
                raise
            if metadata.get("finish_reason") == "MAX_TOKENS":
                self.emit("response", **evidence, outcome="truncated")
                raise ProposalError("Truncated response")
            if not raw.strip():
                self.emit("response", **evidence, outcome="empty")
                raise ProposalError("Empty response")
            if kind == "feedback":
                self.emit("response", **evidence, outcome="ok")
                return raw
            try:
                parsed = _extract_json_dict(raw)
                if "allocation" in parsed and parsed.keys() - {"allocation", "rationale"}:
                    raise ProposalError("Unexpected proposal fields")
                proposal = parsed.get("allocation", parsed)
                districts = kwargs["instance"].districts
                if (not isinstance(proposal, dict) or proposal.keys() != set(districts)
                        or any(type(v) is not int for v in proposal.values())):
                    raise ProposalError("Invalid district proposal")
            except (ValueError, RecursionError):
                self.emit("response", **evidence, outcome="malformed")
                raise ProposalError("Malformed district proposal") from None
            self.emit("response", **evidence, outcome="ok", proposal=proposal)
            return proposal, ""

    def propose_district_allocation(self, **kwargs):
        self.step = kwargs["iteration"]
        return self._request("proposal", kwargs)

    def generate_verbal_feedback(self, **kwargs):
        return self._request("feedback", kwargs)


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
        max_pop = max(pops.values(), default=0) or 1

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
