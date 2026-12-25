"""Release checks for the approved 2024 statistical-locality scope."""
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.data_loader import load_israel_instance

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "data/frozen/s1-2024-v1"
STAGE = ROOT / "data/staging/s1"
PLACES = {392, 566, 1056, 1117, 1187, 1267, 1373, 3861, 3862, 3868, 3869, 4035}
EXPECTED_CSV = "50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85"


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_frozen_membership_and_weights():
    raw = json.loads((ROOT / "data/raw/population_by_age.json").read_bytes())
    ledger = rows(RELEASE / "population_ledger.csv")
    by_id = {int(r["locality_id"]): r for r in ledger}
    assert len(raw) == len(ledger) == len(by_id) == 1300
    for record in raw:
        entry = by_id[int(record["סמל_ישוב"])]
        assert entry["population"] == record["סהכ"]
        for age in ("0_5", "6_18", "19_45", "46_55", "56_64", "65_plus"):
            assert entry["age_" + age] == record["גיל_" + age.replace("plus", "פלוס")]

    reviewed = rows(STAGE / "review/localities.csv")
    frozen = rows(RELEASE / "localities.csv")
    assert frozen == [r for r in reviewed if int(r["locality_id"]) not in PLACES]
    assert len(frozen) == 1219 and sum(int(r["population"]) for r in frozen) == 10_963_973
    assert len({(r["lat"], r["lon"]) for r in frozen}) == len(frozen)
    for position, row in enumerate(frozen):
        entry = by_id[int(row["locality_id"])]
        assert entry["decision"] == "eligible"
        assert entry["position"] == str(position)
        assert entry["demand"] == entry["candidate"] == "1"
        assert entry["form_2024"] and int(entry["form_2024"]) < 460
        for key in ("population", "lat", "lon", "district"):
            assert entry[key] == row[key]

    held = [r for r in ledger if r["decision"] != "eligible"]
    assert len(held) == 81 and sum(int(r["population"]) for r in held) == 137_394
    before = rows(STAGE / "review/population_ledger.csv")
    for r in before:
        if r["decision"] != "staged":
            assert by_id[int(r["locality_id"])]["decision"] == r["decision"]
    for r in held:
        assert r["demand"] == r["candidate"] == "0"
        assert not any(r[key] for key in ("position", "lat", "lon"))
    assert {int(r["locality_id"]) for r in held if r["decision"] == "layer_510"} == PLACES
    assert all(by_id[i]["form_2024"] == "510" for i in PLACES)
    assert sum(int(by_id[i]["population"]) for i in PLACES) == 1258
    assert {i for i in PLACES if by_id[i]["form_2025"] == "370"} == {3861, 3862, 3869}


def test_frozen_district_totals():
    summary = rows(RELEASE / "district_totals.csv")
    ledger = rows(RELEASE / "population_ledger.csv")
    assert len(summary) == 27
    for r in summary:
        group = [item for item in ledger if r["district"] in ("All", item["district"])]
        assert r["group"] in {"source", "eligible", "held"}
        if r["group"] != "source":
            group = [item for item in group if (item["decision"] == "eligible") == (r["group"] == "eligible")]
        assert len(group) == int(r["ids"])
        for key in ["population", *(field for field in r if field.startswith("age_"))]:
            assert sum(int(item[key]) for item in group) == int(r[key])
    assert next(r for r in summary if r["group"] == "held" and r["district"] == "South")["population"] == "93448"


def test_frozen_source_and_file_hashes():
    spec = json.loads((RELEASE / "manifest.json").read_bytes())
    assert spec["status"] == "frozen" and spec["version"] == RELEASE.name
    assert spec["sha256"]["localities.csv"] == EXPECTED_CSV
    assert spec["existing_facilities"] == []
    for filename, expected in spec["sha256"].items():
        assert hashlib.sha256((RELEASE / filename).read_bytes()).hexdigest() == expected
    assert spec["source_manifest_sha256"] == spec["sha256"]["source_manifest.json"]
    sources = json.loads((RELEASE / "source_manifest.json").read_bytes())
    assert sources["registry_metadata"]["observed_as_of"] is None
    for path, expected in sources["inputs"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected


def test_frozen_graphs_by_independent_spherical_distance():
    manifest = json.loads((RELEASE / "manifest.json").read_bytes())
    locations = rows(RELEASE / "localities.csv")
    ids = [r["locality_id"] for r in locations]
    assert ids == sorted(set(ids), key=int)
    assert hashlib.sha256(("\n".join(ids) + "\n").encode()).hexdigest() == manifest["ordered_ids_sha256"]
    # Compare unit-sphere chord lengths to radius cutoffs, independently of Haversine.
    xyz = []
    for r in locations:
        lat, lon = math.radians(float(r["lat"])), math.radians(float(r["lon"]))
        xyz.append((math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)))
    for km in (8, 15, 25):
        model = load_israel_instance(RELEASE / "localities.csv", None, km)
        assert not model.existing_facilities and model.total_population == 10_963_973
        assert [loc.locality_id for loc in model.localities] == ids
        threshold = 2 * math.sin(km / (2 * 6371.0088))
        graph = hashlib.sha256()
        for i, point in enumerate(xyz):
            neighbors = [j for j, other in enumerate(xyz) if math.dist(point, other) <= threshold]
            assert model.coverage_sets[i] == frozenset(neighbors)
            graph.update((ids[i] + ":" + ",".join(ids[j] for j in neighbors) + "\n").encode())
        assert graph.hexdigest() == manifest["coverage_graph_sha256_by_km"][str(km)]


@pytest.mark.parametrize("seed", [0, 1, 2, 42])
def test_frozen_reconstruction_under_permutations(seed):
    subprocess.run([sys.executable, "-B", "-c", """
import random, sys
from scripts import freeze_geography as release
rng = random.Random(int(sys.argv[1]))
inputs = release.read_inputs()
for records in inputs.values():
    rng.shuffle(records)
for feature in inputs['features']:
    aliases = feature[3].split(',')
    rng.shuffle(aliases)
    feature[3] = ','.join(aliases)
release.verify(release.build(inputs))
""", str(seed)], check=True, cwd=ROOT, env=dict(os.environ, PYTHONHASHSEED=str(seed)))


def test_frozen_refuses_drift_and_overwrite(tmp_path):
    from scripts import freeze_geography as release
    inputs = release.read_inputs()
    point = next(p for p in inputs["points"] if p["locality_id"] == "3861")
    point["form_2024"] = "370"
    with pytest.raises(ValueError):
        release.build(inputs)
    target = tmp_path / "copy"
    files = release.build(release.read_inputs())
    release.create(target, files)
    (target / "localities.csv").write_bytes(b"changed")
    with pytest.raises(FileExistsError):
        release.create(target, files)
    with pytest.raises(ValueError, match="localities.csv"):
        release.verify(files, target)
