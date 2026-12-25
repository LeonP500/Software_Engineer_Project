"""Data loading and geospatial coverage graph construction."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.evaluator import validate_advice_ids
from src.models import AdviceItem, Locality, ProblemInstance

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT_DIR / "data" / "israel_localities.csv"
DEFAULT_ADVICE = ROOT_DIR / "data" / "expert_advice.json"
EARTH_RADIUS_KM = 6371.0088


def haversine_distance_matrix(lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    """Compute pairwise great-circle Haversine distances in km (N x N)."""
    lat_rad = np.radians(lats)
    lon_rad = np.radians(lons)
    dlat = lat_rad[:, None] - lat_rad[None, :]
    dlon = lon_rad[:, None] - lon_rad[None, :]
    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat_rad)[:, None] * np.cos(lat_rad)[None, :] * np.sin(dlon / 2.0) ** 2
    )
    a = np.clip(a, 0.0, 1.0)
    return 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def load_advice_items(
    advice_path: Path = DEFAULT_ADVICE,
    advice_ids: list[str] | None = None,
) -> list[AdviceItem]:
    """Load qualitative expert advice items from JSON."""
    payload = json.loads(Path(advice_path).read_text(encoding="utf-8"))
    available = validate_advice_ids(entry.get("advice_id") for entry in payload["advice_items"])
    items = [
        AdviceItem(
            advice_id=entry["advice_id"],
            expert_role=entry["expert_role"],
            text=entry["text"],
            rule_type=entry["rule_type"],
            params=entry.get("params", {}),
        )
        for entry in payload["advice_items"]
    ]
    if advice_ids is not None:
        id_set = validate_advice_ids(advice_ids)
        if missing := id_set - available:
            raise ValueError(f"Unknown advice IDs: {sorted(missing)}")
        items = [it for it in items if it.advice_id in id_set]
    return items


def load_israel_instance(
    csv_path: Path = DEFAULT_CSV,
    advice_path: Path = DEFAULT_ADVICE,
    coverage_radius_km: float = 15.0,
    min_population: int = 0,
    advice_ids: list[str] | None = None,
    name: str | None = None,
) -> ProblemInstance:
    """Load real Israel settlements CSV and build a ProblemInstance."""
    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    if min_population > 0:
        df = df[df["population"] >= min_population].reset_index(drop=True)

    localities: list[Locality] = []
    for _, row in df.iterrows():
        localities.append(
            Locality(
                locality_id=str(row["locality_id"]),
                name_en=str(row["name_en"]),
                name_he=str(row["name_he"]),
                district=str(row["district"]),
                subdistrict=str(row["subdistrict"]),
                lat=float(row["lat"]),
                lon=float(row["lon"]),
                population=int(row["population"]),
                elderly_65plus=int(row.get("elderly_65plus", 0)),
                children_0_5=int(row.get("children_0_5", 0)),
            )
        )

    districts = sorted({loc.district for loc in localities})
    district_to_indices: dict[str, list[int]] = {d: [] for d in districts}
    for idx, loc in enumerate(localities):
        district_to_indices[loc.district].append(idx)

    lats = np.array([loc.lat for loc in localities], dtype=float)
    lons = np.array([loc.lon for loc in localities], dtype=float)
    weights = np.array([loc.population for loc in localities], dtype=float)

    if len(localities) > 0:
        dist_matrix = haversine_distance_matrix(lats, lons)
        coverage_sets = [
            frozenset(int(j) for j in np.where(dist_matrix[i] <= coverage_radius_km)[0])
            for i in range(len(localities))
        ]
    else:
        coverage_sets = []

    advice_items = load_advice_items(advice_path, advice_ids=advice_ids) if advice_path else []
    inst_name = name or f"Israel_R{coverage_radius_km:g}km_N{len(localities)}"

    return ProblemInstance(
        name=inst_name,
        localities=localities,
        districts=districts,
        district_to_indices=district_to_indices,
        coverage_sets=coverage_sets,
        weights=weights,
        coverage_radius_km=coverage_radius_km,
        advice_items=advice_items,
    )
