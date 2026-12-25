"""Reproduce the S1 coordinate input from local, hash-checked CBS releases."""
import argparse
import csv
import hashlib
import io
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
SOURCES = DATA / "staging/s1/sources"
CROSSWALK = SOURCES / "cbs_points.csv"


def verified_bytes(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")
    return raw


def csv_bytes(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def workbook(path, year):
    """Read just the relevant columns of the two pinned OpenXML workbooks."""
    with zipfile.ZipFile(path) as archive:
        strings = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        shared = ["".join(s.itertext()) for s in strings]
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    result = {}
    for row in sheet.findall(".//{*}row")[1:]:
        cells = {}
        for cell in row:
            key = cell.get("r").rstrip("0123456789")
            value = cell.findtext("{*}v")
            if value:
                cells[key] = shared[int(value)] if cell.get("t") == "s" else value
        code = cells["B"]
        if code in result or cells["Y"] != year:
            raise ValueError(f"Unexpected or duplicate workbook entry {code} in {path}")
        result[code] = cells
    return result


def extract(directory, manifest):
    # The geographic dependencies are needed only when rebuilding the source extract.
    import pyogrio.raw
    import pyproj

    for name, spec in manifest["cbs"].items():
        verified_bytes(directory / name, spec["sha256"])
    books = {year: workbook(directory / f"bycode{year}.xlsx", year) for year in ("2024", "2025")}
    archive = directory / "Localities_2024.gdb.zip"
    meta, _, _, fields = pyogrio.raw.read(f"/vsizip/{archive}/Localities_2024.gdb")
    if meta["crs"] != "EPSG:2039" or meta["geometry_type"] != "Point":
        raise ValueError("Unexpected CBS point layer")
    columns = dict(zip(meta["fields"], fields, strict=True))
    transform = pyproj.Transformer.from_pipeline(manifest["projection"])
    points = {}
    keys = ["SETL_CODE", "HEB_NAME", "ENG_NAME", "X_COORD", "Y_COORD"]
    for number, he, en, x, y in zip(*(columns[k] for k in keys), strict=True):
        code = str(int(number))
        if number != int(number) or code in points:
            raise ValueError(f"Invalid or duplicate SETL_CODE {number}")
        if books["2024"][code]["U"] != f"{x:06d}{y:06d}":
            raise ValueError(f"Conflicting ITM coordinates for {code}")
        lon, lat = transform.transform(x, y, errcheck=True)
        points[code] = (he, en.strip(), f"{lat:.7f}", f"{lon:.7f}")

    records = []
    for code in sorted(set(books["2024"]) | set(books["2025"]), key=int):
        he, en, lat, lon = points.get(code, ("", "", "", ""))
        record = dict(locality_id=code, layer_he=he, layer_en=en, lat=lat, lon=lon)
        for year, book in books.items():
            row = book.get(code, {})
            for key, name in zip("ADFSU", ("name", "district", "subdistrict", "form", "itm")):
                record[f"{name}_{year}"] = row.get(key, "")
        records.append(record)
    return csv_bytes(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Directory containing four original CBS files")
    parser.add_argument("--write", action="store_true", help="Recreate the staging input only")
    args = parser.parse_args()
    manifest = json.loads((SOURCES / "manifest.json").read_bytes())
    data = extract(args.directory.resolve(), manifest)
    digest = hashlib.sha256(data).hexdigest()
    if digest != manifest["extract_sha256"]:
        raise ValueError(f"Unexpected CBS extract SHA-256 {digest}")
    if args.write:
        CROSSWALK.write_bytes(data)
    elif CROSSWALK.read_bytes() != data:
        raise ValueError(f"Mismatch for {CROSSWALK}")
    print(digest, CROSSWALK)
