"""Read-only replay of rounded archived metrics, never of certification or provenance."""
import csv
import hashlib
import json
import math
from pathlib import Path

from src.data_loader import load_israel_instance
from src.validator import recompute_metrics


def test_historical_final_metrics_only():
    root = Path(__file__).resolve().parents[1]
    source = root / "data/israel_localities.csv"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == (
        "39e1fcefb73682f4765adab1e2df23bab909246ccc08f384405e08f298e12706")
    instances = {}
    with (root / "results/experiment_runs_raw.csv").open(encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 142
    for row in rows:
        radius = float(row["radius_km"])
        if radius not in instances:
            instances[radius] = load_israel_instance(csv_path=source, coverage_radius_km=radius)
        metrics = recompute_metrics(instances[radius], json.loads(row["selected_indices"]), int(row["budget"]))
        counts = json.loads(row["district_allocation"])
        assert counts == metrics["district_allocation"] and all(type(c) is int for c in counts.values())
        for key, precision in (("coverage", 2), ("coverage_pct", 4), ("advice_alignment", 6), ("equity_gini", 6)):
            assert float(row[key]) == round(metrics[key], precision)
        assert math.isfinite(float(row["runtime_sec"])) and float(row["runtime_sec"]) >= 0
