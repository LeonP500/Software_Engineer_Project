"""S1 review gate. All tests are offline and leave the staged files untouched."""
import csv
import hashlib
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from src.data_loader import haversine_distance_matrix, load_israel_instance
from src.evaluator import compute_coverage

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "data/staging/s1/review"


def rows(filename):
    with (STAGE / filename).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def test_population_ledger_conserves_counts():
    population = json.loads((ROOT / "data/raw/population_by_age.json").read_bytes())
    ledger = rows("population_ledger.csv")
    source = {r["סמל_ישוב"]: r for r in population}
    assert len(ledger) == len(source) == len(population) == 1300
    assert {r["locality_id"] for r in ledger} == set(source)
    assert sum(int(r["population"]) for r in ledger) == 11_101_367
    ages = ["0_5", "6_18", "19_45", "46_55", "56_64", "65_plus"]
    for r in ledger:
        raw = source[r["locality_id"]]
        bins = [int(r["age_" + a]) for a in ages]
        assert bins == [int(raw["גיל_" + a.replace("plus", "פלוס")]) for a in ages]
        assert min(bins) >= 0 and sum(bins) == int(raw["סהכ"]) == int(r["population"])
    old = [r for r in ledger if r["legacy"] == "1"]
    assert len(old) == 1082 and sum(int(r["population"]) for r in old) == 10_414_315
    assert sum(r["legacy"] == "0" and r["locality_id"] != "0" for r in ledger) == 217
    assert ledger[0]["decision"] == "unregistered" and ledger[0]["population"] == "38532"
    keep = [r for r in ledger if r["decision"] == "staged"]
    assert len(keep) == 1231 and sum(int(r["population"]) for r in keep) == 10_965_231
    staged = rows("localities.csv")
    assert [r["locality_id"] for r in staged] == [r["locality_id"] for r in keep]
    for i, (r, d) in enumerate(zip(keep, staged, strict=True)):
        assert int(r["position"]) == i
        assert (r["population"], r["age_65_plus"], r["age_0_5"]) == (
            d["population"], d["elderly_65plus"], d["children_0_5"])
    for r in ledger:
        if r["decision"] != "staged":
            assert r["decision"] and not r["position"] and not r["lat"] and not r["lon"]


def test_geographic_evidence():
    ledger = {int(r["locality_id"]): r for r in rows("population_ledger.csv")}
    pairs = [(494, 3656), (627, 3606), (1137, 2039), (819, 1117),
             (3657, 602), (135, 156), (1136, 44), (493, 566)]
    for a, b in pairs:
        assert ledger[a]["legacy_shared_with"] == str(b)
        assert ledger[b]["legacy_shared_with"] == str(a)
        assert ledger[a]["decision"] == ledger[b]["decision"] == "staged"
        assert ledger[a]["itm_2024"] != ledger[b]["itm_2024"]
    for key, itm in {413: "155578568217", 450: "191684660880", 708: "215481764906",
                     3657: "215597591309", 602: "142416582972"}.items():
        assert ledger[key]["itm_2024"] == itm
        assert ledger[key]["decision"] == "staged"
    assert len({(r["lat"], r["lon"]) for r in rows("localities.csv")}) == 1231
    candidates = rows("alias_evidence.csv")
    assert {int(r["locality_id"]) for r in candidates
            if r["legacy_point"] == "1" and r["subtype"] == "PPLQ"} == {450, 3620}
    assert sum(int(r["legacy_points"]) > 1 for r in ledger.values() if r["legacy"] == "1") == 26
    assert ledger[939]["decision"] == "workbook_460"
    assert ledger[3890]["decision"] == "only_2025"
    assert ledger[3400]["decision"] == "no_cbs_id"


def test_layer_labels_and_geographic_sanity():
    locations = {r["locality_id"]: r for r in rows("localities.csv")}
    assert locations["1102"]["name_en"] == "Zuqi Yam"
    assert locations["1136"]["name_en"] == locations["44"]["name_en"] == "Zohar"
    for r in locations.values():
        assert r["name_en"] and r["name_he"]
    # Both coordinate order and scale matter. Check points against from_crs output.
    for key, expected in {"413": (31.2036978, 34.5341735), "450": (32.0407959, 34.9104064),
                          "708": (32.9791700, 35.1619136), "3620": (31.9677882, 35.4552535)}.items():
        point = locations[key]
        assert (float(point["lat"]), float(point["lon"])) == pytest.approx(expected, abs=1e-7)


@pytest.mark.parametrize("seed", [0, 1, 2, 42])
def test_geocoding_order_independence(seed):
    # Exercise real source permutations, including alias order within each GeoNames row.
    subprocess.run([sys.executable, "-B", "-c", """
import random, sys
from scripts import stage_geography as s
rng = random.Random(int(sys.argv[1]))
inputs = s.read_inputs()
for items in inputs.values():
    rng.shuffle(items)
for feature in inputs['features']:
    aliases = feature[3].split(',')
    rng.shuffle(aliases)
    feature[3] = ','.join(aliases)
s.verify(s.build(**inputs))
""", str(seed)], check=True, cwd=ROOT, env=dict(os.environ, PYTHONHASHSEED=str(seed)))


def test_ambiguous_high_population_alias_cannot_decide_geography():
    from scripts import stage_geography as s
    inputs = s.read_inputs()
    bogus = inputs["features"][0].copy()
    bogus[:8] = ["999999999", "צאלים", "Ze'elim", "", "32.0", "35.0", "P", "PPL"]
    bogus[14] = "999999999"
    inputs["features"].append(bogus)
    files = s.build(**inputs)
    assert b"999999999" in files["alias_evidence.csv"]
    assert files["localities.csv"] == (STAGE / "localities.csv").read_bytes()


def test_fail_closed_on_input_errors(tmp_path):
    from scripts import stage_geography as s
    with pytest.raises(FileNotFoundError, match="absent.csv"):
        s.verified_bytes(tmp_path / "absent.csv", "bad")
    path = tmp_path / "changed.csv"
    path.write_bytes(b"x")
    with pytest.raises(ValueError, match="changed.csv"):
        s.verified_bytes(path, "bad")
    inputs = s.read_inputs()
    inputs["population"].append(inputs["population"][0])
    with pytest.raises(ValueError, match="duplicate"):
        s.build(**inputs)
    inputs["population"].pop()
    points = {r["locality_id"]: r for r in inputs["points"]}
    for field in ["lat", "lon"]:
        points["413"][field] = points["708"][field]
    with pytest.raises(ValueError, match="coordinate"):
        s.build(**inputs)


def test_coverage_radius_and_existing_sites(tmp_path):
    staged = STAGE / "localities.csv"
    identity = json.loads((STAGE / "manifest.json").read_bytes())
    assert identity["existing_facilities"] == []
    assert identity["sha256"]["localities.csv"] == hashlib.sha256(staged.read_bytes()).hexdigest()
    inst = load_israel_instance(staged, advice_path=None)
    assert not inst.existing_facilities
    assert np.isfinite(inst.weights).all() and min(inst.weights) > 0
    assert sorted(i for ids in inst.district_to_indices.values() for i in ids) == list(range(1231))
    for district, ids in inst.district_to_indices.items():
        assert all(inst.localities[i].district == district for i in ids)
    # One degree of latitude on the project's sphere, exactly R and one ULP below.
    toy = tmp_path / "two.csv"
    toy.write_text(staged.read_text().splitlines()[0] + "\n"
                   "1,A,A,North,N,31,35,100,5,2\n2,B,B,North,N,32,35,10,1,0\n")
    radius = haversine_distance_matrix(np.array([31., 32.]), np.array([35., 35.]))[0, 1]
    assert radius == pytest.approx(111.19508, abs=1e-5)
    at = load_israel_instance(toy, None, radius)
    outside = load_israel_instance(toy, None, np.nextafter(radius, 0))
    assert compute_coverage(at, [0]) == compute_coverage(at, [0, 1]) == 110
    assert compute_coverage(outside, [0]) == 100
    assert compute_coverage(at, []) == 0


def test_reordered_staging_fails_identity_check():
    from scripts import stage_geography as s
    files = s.build(**s.read_inputs())
    lines = files["localities.csv"].splitlines(keepends=True)
    lines[1], lines[2] = lines[2], lines[1]
    files["localities.csv"] = b"".join(lines)
    with pytest.raises(ValueError, match="localities.csv"):
        s.verify(files)


def test_graph_digests_match_loader():
    manifest = json.loads((STAGE / "manifest.json").read_bytes())
    for radius in (8, 15, 25):
        inst = load_israel_instance(STAGE / "localities.csv", None, radius)
        ids = [loc.locality_id for loc in inst.localities]
        assert ids == sorted(set(ids), key=int)
        graph = "".join(
            ids[i] + ":" + ",".join(ids[j] for j in sorted(neighbors)) + "\n"
            for i, neighbors in enumerate(inst.coverage_sets))
        assert hashlib.sha256(graph.encode()).hexdigest() == manifest["coverage_graph_sha256_by_km"][str(radius)]


def test_district_accounting_and_distribution():
    ledger = rows("population_ledger.csv")
    localities = rows("localities.csv")
    totals = rows("district_totals.csv")
    assert len(totals) == 36
    for district in {r["district"] for r in ledger} | {"All"}:
        groups = {r["group"]: r for r in totals if r["district"] == district}
        actual = [r for r in localities if district in ("All", r["district"])]
        assert int(groups["staged"]["ids"]) == len(actual)
        assert int(groups["staged"]["population"]) == sum(int(r["population"]) for r in actual)
        for field in ["ids", "population", *(k for k in ledger[0] if k.startswith("age_"))]:
            assert int(groups["source"][field]) == int(groups["staged"][field]) + int(groups["held"][field])
    svg = ET.parse(STAGE / "distribution.svg")
    marks = svg.findall(".//{*}circle[@data-id]")
    assert len(marks) == len(localities)
    assert {m.get("data-id"): m.get("data-population") for m in marks} == {
        r["locality_id"]: r["population"] for r in localities}


def test_conflicting_district_or_age_stops_build():
    from scripts import stage_geography as s
    inputs = s.read_inputs()
    point = next(r for r in inputs["points"] if r["locality_id"] == "413")
    point["district_2024"] = "2"
    with pytest.raises(ValueError, match="district.*413"):
        s.build(**inputs)
    point["district_2024"] = "6"
    inputs["population"][0]["גיל_0_5"] = "-1"
    with pytest.raises(ValueError, match="age bins"):
        s.build(**inputs)
