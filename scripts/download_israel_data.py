"""Download and build the real Israel settlements dataset from data.gov.il + GeoNames/GitHub.

Sources:
1. Population & Immigration Authority (data.gov.il):
   - Residents in Israel by localities and age groups (resource_id: 64edd0ee-3d5d-43ce-8562-c336c24dbc1f)
   - Official list of localities & subdistricts (resource_id: 5c78e9fa-c2e2-4771-93ff-7f400a12f7ba)
2. Geographic coordinates (latitude / longitude):
   - GeoNames official Israel populated places dump (CC-BY 4.0) / open Israel localities coordinates.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT_CSV = ROOT / "data" / "israel_localities.csv"

POP_RESOURCE_ID = "64edd0ee-3d5d-43ce-8562-c336c24dbc1f"
LOC_RESOURCE_ID = "5c78e9fa-c2e2-4771-93ff-7f400a12f7ba"

# Mapping of Israeli administrative subdistricts (נפות) to the 7 official districts
SUBDISTRICT_TO_DISTRICT = {
    "ירושלים": "Jerusalem",
    "צפת": "North",
    "כנרת": "North",
    "יזרעאל": "North",
    "עפולה": "North",
    "נצרת": "North",
    "עכו": "North",
    "גולן": "North",
    "חיפה": "Haifa",
    "חדרה": "Haifa",
    "השרון": "Center",
    "פתח תקווה": "Center",
    "פתח תקוה": "Center",
    "רמלה": "Center",
    "רחובות": "Center",
    "תל אביב": "Tel Aviv",
    "רמת גן": "Tel Aviv",
    "חולון": "Tel Aviv",
    "אשקלון": "South",
    "באר שבע": "South",
    "יהודה ושומרון": "Judea & Samaria",
    "יהודה והשומרון": "Judea & Samaria",
    "ראמאללה": "Judea & Samaria",
    "חברון": "Judea & Samaria",
    "טול כרם": "Judea & Samaria",
    "בית לחם": "Judea & Samaria",
    "ג'נין": "Judea & Samaria",
    "שכם": "Judea & Samaria",
    "יריחו": "Judea & Samaria",
    "ירדן": "Judea & Samaria",
}


def fetch_ckan_all(resource_id: str, cache_path: Path, use_cache: bool = False) -> list[dict]:
    """Fetch all records from a data.gov.il CKAN datastore resource."""
    if use_cache and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    url = "https://data.gov.il/api/3/action/datastore_search"
    records: list[dict] = []
    offset = 0
    limit = 2000
    headers = {"User-Agent": "LEG-Israel-Academic-Project/1.0"}

    while True:
        resp = requests.get(
            url,
            params={"resource_id": resource_id, "limit": limit, "offset": offset},
            headers=headers,
            timeout=30,
        )
        resp.raise_for_status()
        payload = resp.json()
        batch = payload["result"]["records"]
        if not batch:
            break
        records.extend(batch)
        total = payload["result"].get("total", len(records))
        offset += len(batch)
        if offset >= total:
            break

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


def normalize_name(name: str) -> str:
    """Normalize Hebrew/English locality names for robust joining."""
    if not isinstance(name, str):
        return ""
    s = name.strip().lower()
    s = re.sub(r"[\"'`׳״()\[\]\-_,./]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def fetch_coordinates(use_cache: bool = False) -> pd.DataFrame:
    """Fetch real coordinates for Israeli localities from public open datasets."""
    headers = {"User-Agent": "LEG-Israel-Academic-Project/1.0"}
    rows: list[dict] = []

    # Source A: GeoNames Israel dump (CC-BY 4.0) - has Hebrew & English alternate names + exact lat/lon
    geonames_zip = RAW_DIR / "geonames_IL.zip"
    try:
        if use_cache and geonames_zip.exists():
            raw_bytes = geonames_zip.read_bytes()
        else:
            r = requests.get(
                "https://download.geonames.org/export/dump/IL.zip",
                headers=headers,
                timeout=45,
            )
            r.raise_for_status()
            raw_bytes = r.content
            geonames_zip.write_bytes(raw_bytes)
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            with zf.open("IL.txt") as f:
                for raw_line in f:
                    parts = raw_line.decode("utf-8", errors="ignore").rstrip("\n").split("\t")
                    if len(parts) < 15:
                        continue
                    fclass = parts[6]
                    if fclass != "P":  # Populated place
                        continue
                    name_en = parts[1].strip()
                    ascii_name = parts[2].strip()
                    alt_names = [a.strip() for a in parts[3].split(",") if a.strip()]
                    lat = float(parts[4])
                    lon = float(parts[5])
                    pop = int(parts[14]) if parts[14].isdigit() else 0
                    all_names = {name_en, ascii_name, *alt_names}
                    for nm in all_names:
                        rows.append(
                            {
                                "norm_name": normalize_name(nm),
                                "lat": lat,
                                "lon": lon,
                                "geo_pop": pop,
                                "source": "geonames",
                            }
                        )
        print(f"Loaded {len(rows)} GeoNames populated-place name mappings.")
    except Exception as exc:
        print(f"Warning: GeoNames fetch failed ({exc}). Trying fallback sources...")

    # Source B: Open GitHub Israeli cities coordinates (official semel_yeshuv / Hebrew names)
    github_urls = [] if use_cache else [
        "https://raw.githubusercontent.com/ilantnt/cities_coordinate-/main/city_latitude.csv",
        "https://raw.githubusercontent.com/yuvadm/geolocations-il/master/cities.csv",
    ]
    for url in github_urls:
        try:
            r = requests.get(url, headers=headers, timeout=20)
            if r.status_code == 200:
                df_g = pd.read_csv(io.StringIO(r.text))
                cols = {c.lower().strip(): c for c in df_g.columns}
                lat_col = next((v for k, v in cols.items() if "lat" in k), None)
                lon_col = next((v for k, v in cols.items() if "lon" in k or "lng" in k), None)
                if lat_col and lon_col:
                    for _, rec in df_g.iterrows():
                        try:
                            lat = float(rec[lat_col])
                            lon = float(rec[lon_col])
                        except (ValueError, TypeError):
                            continue
                        if not (29.0 <= lat <= 33.6 and 34.0 <= lon <= 36.0):
                            continue
                        for c in df_g.columns:
                            if c not in (lat_col, lon_col) and isinstance(rec[c], str):
                                rows.append(
                                    {
                                        "norm_name": normalize_name(rec[c]),
                                        "lat": lat,
                                        "lon": lon,
                                        "geo_pop": 1000000,  # prioritize explicit Israel list
                                        "source": "github_il",
                                    }
                                )
                print(f"Loaded extra coordinates from {url}")
        except Exception as exc:
            print(f"Note: Optional source {url} unavailable ({exc}).")

    if not rows:
        raise RuntimeError("Could not download any coordinate dataset.")

    df_coords = pd.DataFrame(rows)
    df_coords = df_coords[df_coords["norm_name"] != ""]
    # Keep highest-priority/highest-population match per normalized name
    df_coords = df_coords.sort_values("geo_pop", ascending=False).drop_duplicates("norm_name")
    return df_coords


def find_col(df: pd.DataFrame, candidates: list[str]) -> str:
    """Find first column whose stripped name matches any candidate substring."""
    for cand in candidates:
        for col in df.columns:
            if cand in col.strip():
                return col
    raise KeyError(f"None of {candidates} found in columns: {list(df.columns)}")


def main(use_cache: bool = False) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print("1/4 Fetching population & age-group data from data.gov.il...")
    pop_records = fetch_ckan_all(
        POP_RESOURCE_ID, RAW_DIR / "population_by_age.json", use_cache=use_cache
    )
    df_pop = pd.DataFrame(pop_records)
    print(f"   Fetched {len(df_pop)} population rows. Columns: {list(df_pop.columns)}")

    print("2/4 Fetching official localities & subdistricts from data.gov.il...")
    loc_records = fetch_ckan_all(
        LOC_RESOURCE_ID, RAW_DIR / "localities.json", use_cache=use_cache
    )
    df_loc = pd.DataFrame(loc_records)
    print(f"   Fetched {len(df_loc)} locality rows. Columns: {list(df_loc.columns)}")

    print("3/4 Fetching geographic coordinates (GeoNames / open IL coordinates)...")
    df_coords = fetch_coordinates(use_cache=use_cache)

    print("4/4 Cleaning, joining, and exporting data/israel_localities.csv...")
    pop_id_col = find_col(df_pop, ["סמל_ישוב", "סמל יישוב", "סמל_יישוב"])
    pop_total_col = find_col(df_pop, ["סהכ", "סה\"כ", "סך_הכל", "total"])
    elderly_col = find_col(df_pop, ["65", "בני_65", "גיל_65"])
    children_col = find_col(df_pop, ["0_5", "0-5", "גיל_0_5"])

    loc_id_col = find_col(df_loc, ["סמל_ישוב", "סמל יישוב", "סמל_יישוב"])
    loc_he_col = find_col(df_loc, ["שם_ישוב", "שם יישוב"])
    loc_en_col = find_col(df_loc, ["שם_ישוב_לועזי", "לועזי", "english"])
    loc_sub_col = find_col(df_loc, ["שם_נפה", "נפה"])

    df_pop["locality_id"] = df_pop[pop_id_col].astype(str).str.strip()
    df_loc["locality_id"] = df_loc[loc_id_col].astype(str).str.strip()

    loc_subset = df_loc[["locality_id", loc_he_col, loc_en_col, loc_sub_col]].rename(
        columns={
            loc_he_col: "name_he_clean",
            loc_en_col: "name_en_clean",
            loc_sub_col: "subdistrict_clean",
        }
    )
    merged = df_pop.merge(loc_subset, on="locality_id", how="inner")

    coord_map = df_coords.set_index("norm_name")[["lat", "lon"]].to_dict("index")

    cleaned_rows: list[dict] = []
    for _, row in merged.iterrows():
        pop_val = pd.to_numeric(row[pop_total_col], errors="coerce")
        if pd.isna(pop_val) or int(pop_val) <= 0:
            continue
        elderly_val = pd.to_numeric(row[elderly_col], errors="coerce")
        children_val = pd.to_numeric(row[children_col], errors="coerce")

        name_he = str(row["name_he_clean"]).strip()
        name_en = str(row["name_en_clean"]).strip()
        subdistrict = str(row["subdistrict_clean"]).strip()

        # Map subdistrict to official district
        district = None
        for key, dist_en in SUBDISTRICT_TO_DISTRICT.items():
            if key in subdistrict:
                district = dist_en
                break
        if district is None:
            continue

        # Match coordinates by Hebrew name first, then English name
        match = coord_map.get(normalize_name(name_he)) or coord_map.get(normalize_name(name_en))
        if match is None:
            continue

        lat, lon = float(match["lat"]), float(match["lon"])
        if not (29.4 <= lat <= 33.4 and 34.2 <= lon <= 35.9):
            continue

        cleaned_rows.append(
            {
                "locality_id": row["locality_id"],
                "name_en": name_en.title() if name_en else name_he,
                "name_he": name_he,
                "district": district,
                "subdistrict": subdistrict,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "population": int(pop_val),
                "elderly_65plus": 0 if pd.isna(elderly_val) else int(elderly_val),
                "children_0_5": 0 if pd.isna(children_val) else int(children_val),
            }
        )

    out_df = pd.DataFrame(cleaned_rows).drop_duplicates("locality_id")
    out_df = out_df.sort_values("population", ascending=False).reset_index(drop=True)
    out_df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print(f"\nSaved {len(out_df)} geocoded Israeli localities to {OUT_CSV}")
    print(f"Total population represented: {out_df['population'].sum():,}")
    print("\nBreakdown by District:")
    summary = out_df.groupby("district").agg(
        localities=("locality_id", "count"),
        population=("population", "sum"),
        elderly_65plus=("elderly_65plus", "sum"),
    )
    print(summary.to_string())


if __name__ == "__main__":
    import sys

    main(use_cache="--use-cache" in sys.argv)
