"""Core data structures for the Emergency Health Facility Location problem."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True)
class Locality:
    """A single candidate settlement / grid unit in Israel."""

    locality_id: str
    name_en: str
    name_he: str
    district: str
    subdistrict: str
    lat: float
    lon: float
    population: int
    elderly_65plus: int = 0
    children_0_5: int = 0

    @property
    def elderly_ratio(self) -> float:
        return self.elderly_65plus / self.population if self.population > 0 else 0.0


@dataclass(frozen=True)
class AdviceItem:
    """A single qualitative expert advice sentence paired with its evaluation rule.

    Matches Section 3.1 (Eq. 2) of Trabelsi et al. (AAMAS 2026):
    each natural-language advice sentence `a` has an auxiliary scoring function
    g_a(h(S)) in [0, 1] used for quantitative evaluation of advice alignment.
    """

    advice_id: str
    expert_role: str
    text: str
    rule_type: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProblemInstance:
    """Complete definition of a facility location instance."""

    name: str
    localities: list[Locality]
    districts: list[str]
    district_to_indices: dict[str, list[int]]
    coverage_sets: list[frozenset[int]]
    weights: np.ndarray
    coverage_radius_km: float
    advice_items: list[AdviceItem] = field(default_factory=list)
    existing_facilities: frozenset[int] = field(default_factory=frozenset)

    @property
    def num_localities(self) -> int:
        return len(self.localities)

    @property
    def num_districts(self) -> int:
        return len(self.districts)

    @property
    def total_population(self) -> float:
        return float(np.sum(self.weights))

    def district_populations(self) -> dict[str, int]:
        return {
            d: int(sum(self.localities[i].population for i in idxs))
            for d, idxs in self.district_to_indices.items()
        }

    def district_elderly_populations(self) -> dict[str, int]:
        return {
            d: int(sum(self.localities[i].elderly_65plus for i in idxs))
            for d, idxs in self.district_to_indices.items()
        }

    def district_capacities(self) -> dict[str, int]:
        return {d: len(idxs) for d, idxs in self.district_to_indices.items()}


@dataclass(frozen=True)
class SolverEvidence:
    """MILP termination and bounds in maximization units."""

    state: str
    status: int | None
    success: bool
    message: str
    has_incumbent: bool
    objective: float | None
    dual_bound: float | None
    gap: float | None
    time_limit_sec: float
    problem_id: str


@dataclass
class AllocationResult:
    """Structured output returned by any solver for a single run."""

    method: str
    selected_indices: list[int]
    district_allocation: dict[str, int]
    coverage: float
    coverage_pct: float
    advice_alignment: float
    advice_breakdown: dict[str, float]
    equity_gini: float
    runtime_sec: float
    params: dict[str, Any] = field(default_factory=dict)
    iterations_history: list[dict[str, Any]] = field(default_factory=list)
    validation_passed: bool = True
    validation_errors: list[str] = field(default_factory=list)
    notes: str = ""
    solver: SolverEvidence | None = None
    optimum: float | None = None
    guarantee_status: str = "unavailable"
    theoretical_bound: float | None = None
    reference_problem_id: str | None = None
