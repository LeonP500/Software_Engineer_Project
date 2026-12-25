"""Offline S1 geography review build. Never reads or writes experiment caches."""
import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from collections import defaultdict

import numpy as np

from scripts.download_israel_data import normalize_name
from scripts.extract_cbs_points import CROSSWALK, DATA, SOURCES, csv_bytes, verified_bytes
from src.data_loader import EARTH_RADIUS_KM, haversine_distance_matrix

REVIEW = SOURCES.parent / "review"
SOURCE_MANIFEST = SOURCES / "manifest.json"
DISTRICTS = {"0": "Unknown", "1": "Jerusalem", "2": "North", "3": "Haifa",
             "4": "Center", "5": "Tel Aviv", "6": "South", "7": "Judea & Samaria"}
AGES = ("0_5", "6_18", "19_45", "46_55", "56_64", "65_plus")


def read_inputs():
    spec = json.loads(SOURCE_MANIFEST.read_bytes())
    archive = {name: verified_bytes(DATA / name, item["sha256"])
               for name, item in spec["archived"].items()}
    points = verified_bytes(CROSSWALK, spec["extract_sha256"])
    with zipfile.ZipFile(io.BytesIO(archive["raw/geonames_IL.zip"])) as geo:
        features = [line.split("\t") for line in geo.read("IL.txt").decode().splitlines()]
    return dict(
        population=json.loads(archive["raw/population_by_age.json"]),
        localities=json.loads(archive["raw/localities.json"]),
        legacy=list(csv.DictReader(io.StringIO(archive["israel_localities.csv"].decode("utf-8-sig")))),
        points=list(csv.DictReader(io.StringIO(points.decode()))),
        features=features,
    )


def index(records, field):
    result = {}
    for r in records:
        key = r[field]
        if not key.isdecimal() or key != str(int(key)) or key in result:
            raise ValueError(f"Invalid or duplicate {field} {key}")
        result[key] = r
    return result


def coordinates(r):
    return float(r["lat"]), float(r["lon"])


def distance_km(a, b):
    if not a or not b or not b["lat"]:
        return ""
    (lat1, lon1), (lat2, lon2) = a, coordinates(b)
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = (math.sin((lat1 - lat2) / 2) ** 2 +
         math.cos(lat1) * math.cos(lat2) * math.sin((lon1 - lon2) / 2) ** 2)
    return f"{2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h)):.3f}"


def alias_index(features):
    by_name = defaultdict(list)
    for f in features:
        if f[6] != "P":
            continue
        for variant in sorted({f[1], f[2], *f[3].split(",")}):
            key = normalize_name(variant)
            if key:
                by_name[key].append((f, variant))
    return by_name


def alias_review(code, locality, by_name, previous, point):
    """Retain every matching alias, even if the old lookup preferred another key."""
    evidence = []
    preferred = None
    distinct = set()
    for language, field in (("he", "שם_ישוב"), ("en", "שם_ישוב_לועזי")):
        key = normalize_name(locality.get(field, ""))
        for f, alias in sorted(by_name.get(key, []), key=lambda pair: (int(pair[0][0]), pair[1])):
            lat, lon = float(f[4]), float(f[5])
            if preferred is None:
                preferred = language
            if preferred == language:
                distinct.add((lat, lon))
            evidence.append(dict(
                locality_id=code, language=language, lookup=key, variant=alias,
                preferred_key=int(preferred == language), geonames_id=f[0], name=f[1],
                subtype=f[7], admin1=f[10], geo_pop=f[14], lat=f[4], lon=f[5],
                in_legacy_box=int(29.4 <= lat <= 33.4 and 34.2 <= lon <= 35.9),
                legacy_point=int((lat, lon) == previous), km_to_cbs=distance_km((lat, lon), point)))
    return evidence, len(distinct)


def decision(code, point):
    if code == "0":
        return "unregistered"
    if not point:
        return "no_cbs_id"
    if point["layer_he"]:
        return "staged"
    if not point["name_2024"]:
        return "only_2025"
    return "workbook_" + point["form_2024"]


def reconcile(population, localities, legacy, points, features):
    people = index(population, "סמל_ישוב")
    places = index(localities, "סמל_ישוב")
    old = index(legacy, "locality_id")
    cbs = index(points, "locality_id")
    if old.keys() - people.keys():
        raise ValueError("Legacy ID missing from population")
    shared = defaultdict(list)
    for key, row in old.items():
        shared[coordinates(row)].append(key)
    names = alias_index(features)
    staged, ledger, evidence = [], [], []
    used = {}
    for code in sorted(people, key=int):
        raw, loc, point, before = people[code], places.get(code, {}), cbs.get(code, {}), old.get(code)
        sub = raw["סמל_נפה"]
        district = DISTRICTS[sub[0]]
        if code != "0" and (not loc or str(loc["סמל_נפה"]) != sub or district == "Unknown"):
            raise ValueError(f"Missing or conflicting registry entry for {code}")
        total = int(raw["סהכ"])
        ages = {"age_" + a: int(raw["גיל_" + a.replace("plus", "פלוס")]) for a in AGES}
        if total <= 0 or min(ages.values()) < 0 or sum(ages.values()) != total:
            raise ValueError(f"Invalid population or age bins for {code}")
        if before and (int(before["population"]) != total or before["district"] != district):
            raise ValueError(f"Legacy demographic mismatch for {code}")

        previous = coordinates(before) if before else None
        matches, count = alias_review(code, loc, names, previous, point)
        evidence.extend(matches)
        peers = sorted((k for k in shared.get(previous, []) if k != code), key=int)
        reason = decision(code, point)
        he = loc.get("שם_ישוב", raw["שם_ישוב"]).strip()
        en = loc.get("שם_ישוב_לועזי", "").strip()
        position = lat = lon = ""
        flags = []
        if reason == "staged":
            xy = coordinates(point)
            if not (29.4 <= xy[0] <= 33.4 and 34.2 <= xy[1] <= 35.9) or xy in used:
                raise ValueError(f"Invalid or shared coordinate for {code}, prior ID {used.get(xy)}")
            used[xy] = code
            if any(point["district_" + year] != sub[0] for year in ("2024", "2025")):
                raise ValueError(f"Conflicting CBS district for {code}")
            if point["subdistrict_2024"] != sub:
                flags.append("subdistrict")
            if point["layer_he"] != he:
                flags.append("name")
            if point["itm_2025"] != point["itm_2024"]:
                flags.append("year_xy")
            position, lat, lon = len(staged), point["lat"], point["lon"]
            staged.append(dict(locality_id=code, name_en=point["layer_en"], name_he=point["layer_he"],
                               district=district, subdistrict=loc["שם_נפה"].strip(), lat=lat, lon=lon,
                               population=total, elderly_65plus=ages["age_65_plus"],
                               children_0_5=ages["age_0_5"]))
        if peers:
            flags.append("shared")
        if count > 1:
            flags.append("ambiguous")
        if any(r["legacy_point"] and r["subtype"] in ("PPLQ", "PPLH") for r in matches):
            flags.append("historical_or_abandoned")
        shift = distance_km(previous, point)
        if shift and float(shift) >= 8:
            flags.append("shift_8km")
        ledger.append(dict(
            locality_id=code, population_name=raw["שם_ישוב"], registry_he=loc.get("שם_ישוב", ""),
            registry_en=en, district=district, subdistrict_code=sub, population=total, **ages,
            legacy=int(bool(before)), legacy_lat=before["lat"] if before else "",
            legacy_lon=before["lon"] if before else "", legacy_shared_with="|".join(peers),
            legacy_points=count, decision=reason, position=position, lat=lat, lon=lon,
            itm_2024=point.get("itm_2024", ""), itm_2025=point.get("itm_2025", ""),
            shift_km=shift, flags="|".join(flags)))
    return staged, ledger, evidence


def district_totals(ledger):
    totals = []
    for district in [*DISTRICTS.values(), "All"]:
        source = [r for r in ledger if district in (r["district"], "All")]
        total = sum(r["population"] for r in source)
        for label, group in [
            ("source", source),
            ("legacy", [r for r in source if r["legacy"]]),
            ("staged", [r for r in source if r["decision"] == "staged"]),
            ("held", [r for r in source if r["decision"] != "staged"]),
        ]:
            counts = {field: sum(r[field] for r in group)
                      for field in ["population", *("age_" + age for age in AGES)]}
            totals.append(dict(district=district, group=label, ids=len(group), **counts,
                               population_pct=f"{100 * counts['population'] / total:.4f}" if total else ""))
    return totals


def distribution(ledger, totals):
    """Plot metric ITM points at equal scale and compare within-district retention."""
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="736" viewBox="0 0 960 736">',
        '<title>Locality distribution and share of source population retained by district</title>',
        '<rect width="960" height="736" fill="#f7f9fc"/>',
        '<g font-family="DejaVu Sans, sans-serif" fill="#162f47" font-size="14">',
        '<text x="32" y="44" font-weight="bold" font-size="24">S1 geographic review</text>',
        '<text x="32" y="76">2024 locality points · ITM</text>',
        '<text x="336" y="76">Share of recorded district population retained</text>',
        '<text x="702" y="76" fill="#64768c">Legacy</text>',
        '<text x="810" y="76" fill="#00756b">Staged</text>',
    ]

    def category(r):
        if not r["legacy"]:
            return 1
        return 2 if "shift_8km" in r["flags"] else 0

    retained = [r for r in ledger if r["decision"] == "staged"]
    for row in sorted(retained, key=category):
        xy = row["itm_2024"]
        x = 38 + (int(xy[:6]) - 120000) * .0013
        y = 100 + (810000 - int(xy[6:])) * .0013
        color, radius = [("#64768c", 1.75), ("#00756b", 2.25), ("#cd4c14", 3.5)][category(row)]
        code, pop = row["locality_id"], row["population"]
        lines.append(f'<circle data-id="{code}" data-population="{pop}" cx="{x:.4f}" cy="{y:.4f}" '
                     f'r="{radius}" fill="{color}"><title>ID {code} · {pop:,}</title></circle>')
    shares = {(r["district"], r["group"]): float(r["population_pct"]) for r in totals}
    for i, district in enumerate([*list(DISTRICTS.values())[1:], "All"]):
        y = 118 + 65 * i
        label = "All including unregistered" if district == "All" else district.replace("&", "&amp;")
        lines.append(f'<text x="336" y="{y}">{label}</text>')
        for group, color, offset, end in (("legacy", "#64768c", 9, 771), ("staged", "#00756b", 20, 883)):
            pct = shares[district, group]
            lines.append(f'<rect x="336" y="{y+offset}" width="340" height="8" fill="#e2e8f0"/>')
            lines.append(f'<rect x="336" y="{y+offset}" width="{pct*3.4:.4f}" height="8" fill="{color}"/>')
            lines.append(f'<text x="{end}" y="{y+19}" text-anchor="end" fill="{color}">{pct:.2f}%</text>')
    lines.extend([
        '<text x="336" y="635" fill="#64768c">● Common IDs, shift below 8 km</text>',
        '<text x="336" y="660" fill="#00756b">● Newly staged</text>',
        '<text x="520" y="660" fill="#cd4c14">● Common IDs, shift at least 8 km</text>',
        '<text x="32" y="708">Point size indicates review category. Held records have no plotted location.</text>',
        '</g></svg>',
    ])
    return ("\n".join(lines) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprints(staged, files):
    ids = [r["locality_id"] for r in staged]
    matrix = haversine_distance_matrix(*(np.array([float(r[k]) for r in staged]) for k in ("lat", "lon")))
    graphs = {}
    for radius in (8, 15, 25):
        lines = []
        for code, row in zip(ids, matrix, strict=True):
            neighbors = ",".join(ids[j] for j in np.flatnonzero(row <= radius))
            lines.append(f"{code}:{neighbors}\n")
        graphs[str(radius)] = digest("".join(lines).encode())
    return {
        "status": "review_only", "schema": 1, "existing_facilities": [],
        "source_manifest_sha256": digest(SOURCE_MANIFEST.read_bytes()),
        "ordered_ids_sha256": digest("".join(i + "\n" for i in ids).encode()),
        "sha256": {name: digest(data) for name, data in files.items()},
        "earth_radius_km": EARTH_RADIUS_KM, "coverage_graph_sha256_by_km": graphs,
    }


def build(**inputs):
    staged, ledger, aliases = reconcile(**inputs)
    totals = district_totals(ledger)
    files = {
        "localities.csv": csv_bytes(staged),
        "population_ledger.csv": csv_bytes(ledger),
        "alias_evidence.csv": csv_bytes(aliases),
        "district_totals.csv": csv_bytes(totals),
        "distribution.svg": distribution(ledger, totals),
    }
    manifest = fingerprints(staged, files)
    files["manifest.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    return files


def verify(files):
    for name, data in files.items():
        verified_bytes(REVIEW / name, digest(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write only to data/staging/s1/review")
    args = parser.parse_args()
    outputs = build(**read_inputs())
    if args.write:
        REVIEW.mkdir(parents=True, exist_ok=True)
        for filename, payload in outputs.items():
            (REVIEW / filename).write_bytes(payload)
    verify(outputs)
    print(outputs["manifest.json"].decode(), end="")
