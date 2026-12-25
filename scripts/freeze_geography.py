"""Reconstruct or verify the approved S1 statistical-locality release offline."""
import argparse
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from scripts import stage_geography as review
from scripts.extract_cbs_points import CROSSWALK, DATA, csv_bytes, verified_bytes
from scripts.stage_geography import digest

VERSION = "s1-2024-v1"
FROZEN = DATA / "frozen" / VERSION
ROOT = DATA.parent
ARCHIVE = ROOT / "docs/quality-audit/S1_CBS_REVIEW.zip"
ARCHIVE_SHA = "ec2cdeda84aae19dc0f558098a1339f8c4a1ad987997729c23530d95fe9141ac"
REVIEW_SHA = "f629dff11fb366f21ee83bc973d8932d8889dcd6fef93caa4758d06a4abd7a5e"
CSV_SHA = "50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85"
MANIFEST_SHA = "715c45a7e3d12ae6cb5209c431aabaf9df26631d75841fa5377f1f6b7cbe5bc6"

# CBS index2024.xlsx, sheet 8, rows 5–20 and 22–29. Row 31 (510) is a place.
STATISTICAL_FORMS = frozenset("""
120 130 140 150 250 160 260 170 270 180 280 190 191 192 193 290
310 320 330 340 440 370 350 450
""".split())


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def read_inputs():
    """Validate source identity before reading the same archived inputs as S1."""
    parent = json.loads(verified_bytes(review.REVIEW / "manifest.json", REVIEW_SHA))
    verified_bytes(review.SOURCE_MANIFEST, parent["source_manifest_sha256"])
    return review.read_inputs()


def source_manifest(parent):
    original = verified_bytes(review.SOURCE_MANIFEST, parent["source_manifest_sha256"])
    sources = json.loads(original)
    with zipfile.ZipFile(io.BytesIO(verified_bytes(ARCHIVE, ARCHIVE_SHA))) as archive:
        if archive.read("manifest.json") != original:
            raise ValueError("Review ZIP and source manifest disagree")
        metadata = json.loads(archive.read("evidence/registry_metadata.json"))
        evidence = {name: digest(archive.read(name)) for name in (
            "evidence/index2024.xlsx", "evidence/st02_15x.pdf", "evidence/registry_metadata.json")}
    inputs = {
        ARCHIVE: ARCHIVE_SHA,
        review.SOURCE_MANIFEST: parent["source_manifest_sha256"],
        review.REVIEW / "manifest.json": REVIEW_SHA,
        CROSSWALK: sources["extract_sha256"],
        **{DATA / name: item["sha256"] for name, item in sources["archived"].items()},
    }
    return {
        "version": VERSION,
        "inputs": {path.relative_to(ROOT).as_posix(): sha for path, sha in inputs.items()},
        "archive_evidence_sha256": evidence,
        "classification": {
            "year": 2024, "workbook": "bycode2024.xlsx", "type_column": "S",
            "codebook": "https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/index2024.xlsx",
            "codebook_sheet": 8, "statistical_types": sorted(STATISTICAL_FORMS),
            "rule": "Require a reviewed layer point, positive registry weight and a 2024 statistical type.",
        },
        "baseline": sources["baseline"], "cbs": sources["cbs"], "projection": sources["projection"],
        "archived": sources["archived"], "registry_metadata": metadata,
        "limitations": [
            "Registration includes people abroad. The demographic observation date is unknown.",
            "Resource modification dates do not establish population vintage or original download time.",
            "No specific age-table license was established. Locality metadata says other-open.",
            "Original retrieval terms are unverified. See the registry terms and evidence before reuse.",
            "Held people are outside both roles. See district_totals.csv for regional differences.",
        ],
    }


def strict_scope(staged, ledger, points):
    """Keep the 2024 statistical intersection. Never distribute a held weight."""
    layer = {key for key, p in points.items() if p["layer_he"]}
    statistical = {key for key in layer if points[key]["form_2024"] in STATISTICAL_FORMS}
    if (len(layer), len(statistical)) != (1235, 1221) or any(
        points[key]["form_2024"] != "510" for key in layer - statistical
    ):
        raise ValueError("Unexpected 2024 statistical classification")

    eligible = [r for r in staged if r["locality_id"] in statistical]
    positions = {r["locality_id"]: i for i, r in enumerate(eligible)}
    for r in ledger:
        key = r["locality_id"]
        p = points.get(key, {})
        included = key in positions
        if r["decision"] == "staged" and not included:
            r.update(decision="layer_510", position="", lat="", lon="")
        if included:
            r["position"] = positions[key]
        r.update(form_2024=p.get("form_2024", ""), form_2025=p.get("form_2025", ""),
                 demand=int(included), candidate=int(included))

    # Reuse the reviewed aggregation while its positive label is still "staged".
    totals = [r for r in review.district_totals(ledger) if r["group"] != "legacy"]
    for r in totals:
        if r["group"] == "staged":
            r["group"] = "eligible"
    for r in ledger:
        if r["decision"] == "staged":
            r["decision"] = "eligible"
    counts = {r["group"]: [r["ids"], r["population"]] for r in totals if r["district"] == "All"}
    if counts != {"source": [1300, 11_101_367], "eligible": [1219, 10_963_973], "held": [81, 137_394]}:
        raise ValueError(f"Unexpected population reconciliation {counts}")
    return eligible, totals


def build(inputs):
    parent = json.loads(verified_bytes(review.REVIEW / "manifest.json", REVIEW_SHA))
    sources = source_manifest(parent)
    points = review.index(inputs["points"], "locality_id")
    ordered = [points[key] for key in sorted(points, key=int)]
    if digest(csv_bytes(ordered)) != sources["inputs"][CROSSWALK.relative_to(ROOT).as_posix()]:
        raise ValueError("Crosswalk differs from the reviewed CBS extract")
    staged, ledger, _ = review.reconcile(**inputs)
    for name, rows in (("localities.csv", staged), ("population_ledger.csv", ledger)):
        if digest(csv_bytes(rows)) != parent["sha256"][name]:
            raise ValueError(f"Cannot reconstruct reviewed {name}")

    eligible, totals = strict_scope(staged, ledger, points)
    files = {
        "localities.csv": csv_bytes(eligible),
        "population_ledger.csv": csv_bytes(ledger),
        "district_totals.csv": csv_bytes(totals),
        "source_manifest.json": json_bytes(sources),
    }
    if digest(files["localities.csv"]) != CSV_SHA:
        raise ValueError("Unexpected frozen localities.csv identity")
    manifest = review.fingerprints(eligible, files)
    manifest.update(
        status="frozen", version=VERSION, schema=2,
        source_manifest_sha256=digest(files["source_manifest.json"]),
        facility_model="Greenfield. Each eligible locality is one demand point and one candidate.",
        graph_encoding="Numeric ID order, id:comma-separated neighbor IDs, LF, inclusive radius and self.",
        reconciliation={r["group"]: {"ids": r["ids"], "population": r["population"]}
                        for r in totals if r["district"] == "All"},
        decisions=dict(Counter(r["decision"] for r in ledger)),
    )
    files["manifest.json"] = json_bytes(manifest)
    if digest(files["manifest.json"]) != MANIFEST_SHA:
        raise ValueError(f"Reconstructed files or coverage graphs differ from {VERSION}")
    return files


def verify(files, directory=FROZEN):
    for name, data in files.items():
        verified_bytes(directory / name, digest(data))


def create(directory, files):
    """Write only to a new directory. A published version must never be overwritten."""
    directory.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        with (directory / name).open("xb") as output:
            output.write(data)
    verify(files, directory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reconstruct", type=Path, metavar="NEW_DIRECTORY",
                        help="Write an identical copy to a new directory. Default is read-only verification.")
    args = parser.parse_args()
    release = build(read_inputs())
    if args.reconstruct is None:
        verify(release)
    else:
        create(args.reconstruct, release)
    print(release["manifest.json"].decode(), end="")
