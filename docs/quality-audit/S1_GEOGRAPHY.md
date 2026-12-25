# S1 geographic review · 24 December 2026

**Review only.** Baseline `7f2b80c03f3ee7ac6a5f0b261f73569b2827471f`. The [staged CSV](../../data/staging/s1/review/localities.csv) proposes 1,231 distinct locality points for 10,965,231 people. The active CSV, raw inputs, solvers, checkpoints, results and submission materials remain unchanged. No manual overrides or geographic approvals have been recorded.

## What changed

The [ledger](../../data/staging/s1/review/population_ledger.csv) has one row per archived population ID. All six age bins reconcile per ID. Each row is either `staged` or held under exactly one reason. Presence in the baseline is a separate column. Blank coordinates and positions in held rows mean no assignment.

| Population accounting | IDs | People | Age 0–5 | Age 65+ |
|---|---:|---:|---:|---:|
| Archived source | 1,300 | 11,101,367 | 1,118,319 | 1,654,758 |
| Legacy retained | 1,082 | 10,414,315 | 1,024,224 | 1,578,945 |
| Proposed retained | 1,231 | 10,965,231 | 1,096,362 | 1,624,872 |
| Held for review | 69 | 136,136 | 21,957 | 29,886 |

Legacy omitted 217 joined IDs (648,520 people) plus ID 0 (38,532). The proposal keeps 1,074 common IDs (10,413,058), adds 157 (552,173) and withholds eight legacy IDs (1,257). Net change is **+149 IDs and +550,916 people**. Newly represented IDs include 3780 (76,082), 3616 (41,044) and 9400 (33,254). Four layer codes 875, 1111, 1144 and 3865 have no population row. No demand or sites were imputed for them.

Population retention rises from **93.8111% to 98.7737%** using all source rows, or 99.1177% staged if ID 0 is removed from the denominator. These figures measure input representation only. They establish neither service coverage nor a national population estimate. No facility allocation was computed.

![Proposed locality points and district retention](../../data/staging/s1/review/distribution.svg)

[District totals and all age bins](../../data/staging/s1/review/district_totals.csv) show the largest change in the project's Judea & Samaria group (30.3598% to 99.4253%). The **South retains only 94.3907%**. Its 93,323 held people include 92,199 in form 460 and 1,124 in form 510. The other registered gaps are North 441, Center 660 and Judea & Samaria 3,180. The plot uses equal ITM scales, one mark per retained ID with population in its tooltip. Color and size encode review categories. A point may obscure a nearby point. Bars start at zero and show each group's share of its own source population.

## Source chain and proposed rule

The [source manifest](../../data/staging/s1/sources/manifest.json) records resource identifiers, URLs, fields, reference years, retrieval times in UTC where known, license evidence, conversion pipeline and byte hashes. Unknown values remain explicit. Data access for the CBS sources was on 24 December 2026.

- The original Population and Immigration Authority [age table](https://data.gov.il/api/3/action/datastore_search?resource_id=64edd0ee-3d5d-43ce-8562-c336c24dbc1f) and [locality register](https://data.gov.il/api/3/action/datastore_search?resource_id=5c78e9fa-c2e2-4771-93ff-7f400a12f7ba) are the archived JSON snapshots. The endpoints follow the original downloader. The original retrieval dates, demographic reference date, optional source usage and snapshot-specific licensing remain unverified. Do not substitute live rows or align years by assumption.
- The Central Bureau of Statistics (CBS), [Localities_2024.gdb.zip](https://www.cbs.gov.il/he/publications/doclib/2022/%D7%A7%D7%98%D7%9C%D7%95%D7%92/1.%20%D7%99%D7%99%D7%A9%D7%95%D7%91%D7%99%D7%9D%20%D7%95%D7%97%D7%9C%D7%95%D7%A7%D7%95%D7%AA%20%D7%92%D7%90%D7%95%D7%92%D7%A8%D7%A4%D7%99%D7%95%D7%AA/Localities_2024.gdb.zip) and [point-layer documentation, p. 1](https://www.cbs.gov.il/he/publications/doclib/2022/%D7%A7%D7%98%D7%9C%D7%95%D7%92/1.%20%D7%99%D7%99%D7%A9%D7%95%D7%91%D7%99%D7%9D%20%D7%95%D7%97%D7%9C%D7%95%D7%A7%D7%95%D7%AA%20%D7%92%D7%90%D7%95%D7%92%D7%A8%D7%A4%D7%99%D7%95%D7%AA/readme_localities_2024.pdf), end of 2024. CBS describes averaging building centers within the jurisdiction, with occasional adjustment inside it. These are representative locality points. The derived crosswalk uses the published integer ITM fields, with no claim of building-level precision or station feasibility.
- CBS [bycode2024.xlsx](https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/bycode2024.xlsx) and [bycode2025.xlsx](https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/bycode2025.xlsx) supply administrative and cross-year evidence. All 1,235 layer IDs agree exactly with 2024 column U on X and Y. The two workbooks and layer share a publisher. This checks consistency independently of GeoNames, without independent field verification. The [crosswalk](../../data/staging/s1/sources/cbs_points.csv) is a project extract and transformation under the [CBS terms](https://www.cbs.gov.il/en/Pages/Enduser-license.aspx). It is not a CBS publication or endorsement. Exact release dates were not established.
- [GeoNames IL dump](https://download.geonames.org/export/dump/IL.zip), archived in the project, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [alias evidence](../../data/staging/s1/review/alias_evidence.csv) is filtered and enriched for comparison only. [Feature definitions](https://www.geonames.org/export/codes.html) distinguish PPLQ (abandoned), PPLH (historical) and PPLX (section). The optional GitHub lists are unused.

**Eligibility.** Join the positive population record and registry on numeric locality code, then require that exact `SETL_CODE` in the documented 2024 point layer. Include each staged locality once as demand and once as a hypothetical greenfield candidate. One facility can cover multiple localities across districts. The existing set is explicitly empty. No baseline service, incremental coverage, response times or real sites are inferred. Holding an ID omits both roles pending review.

**Administrative checks.** Population and registry subdistrict codes agree for all 1,299 registered rows. Keep registry subdistrict labels. The first digit maps 1 Jerusalem, 2 North, 3 Haifa, 4 Center, 5 Tel Aviv, 6 South, 7 Judea & Samaria, using the project's grouping. ID 0 is separate. All staged district codes agree with both CBS workbooks. This is a code check, without a polygon containment test. Nineteen registry subdistrict codes differ from CBS within the same district. Filter `flags` for `subdistrict` and compare `subdistrict_code` with `subdistrict_2024` in the crosswalk.

**Identity checks.** Use CBS layer display names. Registry English is empty for 1331, 1347 and 3777 and appears truncated for several other IDs including 1102. Keep source labels for audit. Fifty-one staged Hebrew layer labels differ literally from the registry (`name` flag), including spelling, spacing and composite names. For 1224 the 2025 label includes צור יגאל. For 3652 the layer includes עופרים. For 3864 the layer includes a parenthetical variant. Verify entity scope before accepting these codes. Of the staged IDs, 1,048 have identical ITM fields in both years and 183 differ (`year_xy`), by at most 50.99 m at 3797. Use one documented snapshot consistently. Check the year mismatch against the unknown population vintage before adoption.

## Coordinate findings

The legacy lookup normalized Hebrew first, then English. The evidence table retains every matching class P variant in both languages, 2,305 rows for 1,145 distinct locality/GeoNames ID pairs. `preferred_key` identifies the first language yielding matches. `legacy_points` counts distinct coordinates for that key. `legacy_point` means exact coordinate agreement, without proving which source produced the old row. Each legacy point has at least one such match. `km_to_cbs` and `shift_km` use the loader's spherical radius and are rounded to 0.001 km. Feature population, bounding box, distance and alias order never select a staged location.

All 26 ambiguous preferred keys now have ID-linked proposals. Four move by at least 8 km (44, 156, 450, 1117). Specific checks follow.

| Locality ID | Evidence in archived GeoNames | CBS proposal and interpretation |
|---|---|---|
| 413 | 293106 PPL vs 8469559 PPLX | ITM 155578 568217, respectively 0.091 and 186.751 km away |
| 450 | 295532 PPLQ vs 295533 PPL | ITM 191684 660880, respectively 75.185 and 0.099 km away. Legacy used the abandoned point |
| 708 | 295690 vs 295691, both PPL | ITM 215481 764906, respectively 0.152 and 33.839 km away |
| 3620 | 166394 PPLQ | ITM 243165 652774, 119.990 km from the abandoned point |
| 3657 and 602 | Both match 294027 Nirim | ITM 215597 591309 and 142416 582972. Shifts are 73.500 and 0.044 km |

All eight shared pairs are separated by distinct CBS codes and coordinates. The figures are shifts from each pair's common legacy location, in ID order.

| IDs | Shift in km | IDs | Shift in km |
|---|---:|---|---:|
| 494 / 3656 | 0.410 / 140.946 | 627 / 3606 | 0.251 / 49.336 |
| 1137 / 2039 | 0.142 / 0.978 | 819 / 1117 | 0.131 / 107.535 |
| 3657 / 602 | 73.500 / 0.044 | 135 / 156 | 0.093 / 94.195 |
| 1136 / 44 | 0.604 / 47.271 | 493 / 566 | 0.441 / 0.035 |

There are no exact duplicate staged points. Nine unordered pairs lie within 500 m. The nearest cross-district pair is 1310 / 3796 at 489 m with distinct ITM codes in both workbooks. Keep close points separate for review. IDs 1136 and 44 even share the English name Zohar. Names are unsuitable as keys.

Twelve common IDs (4,816 people) move at least 8 km, the smallest evaluation radius. In addition to the cases above, check 3605 (73.422), 1259 (60.089), 1378 (59.049) and 3722 (39.425). All twelve have exact registry-to-layer Hebrew names and 2025 coordinates within one grid meter of 2024. Their shifts warrant independent review even where the old alias was unique. Moving a candidate can affect many more people than its own weight.

## Held cases and decisions

| Decision | IDs | People | Evidence and question for review |
|---|---:|---:|---|
| `unregistered` | 1 | 38,532 | ID 0 has no registry location. Keep separate, including 27,175 aged 65+. |
| `workbook_460` | 28 | 92,345 | Includes tribal records such as 939 (21,965). The 2024 workbook has points, often coarse. The layer lacks them and 2025 U is blank. Establish an appropriate representation for dispersed demand and separate candidate eligibility. |
| `workbook_510` | 7 | 2,046 | Camp labels 1411–1416 and 1418. The 2024 points are kilometer-rounded, absent in the layer and blank in 2025. Confirm whether these are appropriate demand or candidate units. |
| `only_2025` | 18 | 1,968 | All in project group 7 with matching Hebrew names and form 510. The 2025 workbook supplies U. Check vintage, geographic scope and eligibility before mixing releases. |
| `no_cbs_id` | 15 | 1,245 | Neither workbook nor layer supplied the ID. Seek documented mappings for 1298, 3400, 3729, 3757, 3758, 3863, 3877, 3879, 3880, 3898, 3899, 3905, 3906, 3909 and 3922. Absence does not establish that a place ceased to exist. |

Eight held IDs had legacy points. To reproduce the comparison, split the available 12-digit workbook U at six digits, apply the manifest pipeline, then use the same Haversine distance to the legacy pair. For 948, 1411, 1414, 1415 and 1416, 2024 differences are respectively 0.462, 2.787, 1.732, 3.555 and 2.571 km. For 3876 and 3890 the 2025 differences are 0.037 and **120.106 km**. Inspect the latter's GeoNames 8309793 and U 212001651277 before any reuse. For 3898 there is only a PPLX alias match (11551650) among the checked sources. No tentative workbook point enters the CSV.

**Review gate.** Confirm the snapshot, district and identity flags, geographic scope and the treatment of each held category. For any override record the ID, prior and proposed evidence, reason, source, reviewer and date before rebuilding. Revisit demand versus candidate eligibility if one locality point is inappropriate. Do not promote staged data or reuse baseline positional checkpoints. A later approved change of points, membership or ordering requires revalidated input identities and fresh affected experiments. The current ZIP builder omits staged and raw data while collecting scripts and tests. Resolve packaging separately before a future release.

## Offline reproduction

From the repository root with the baseline Python 3.12 environment, the default command regenerates in memory and checks every review file. `--write` targets only `data/staging/s1/review/`. Missing files report the path. Hash mismatches stop processing before writes. Neither command fetches data.

~~~sh
.venv/bin/python -B -m scripts.stage_geography
.venv/bin/python -B -m scripts.stage_geography --write
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/test_geography.py
~~~

**Optional upstream check.** The CBS archive, PDF and two spreadsheets were downloaded outside the working tree. Use the exact four URLs and filenames under `cbs` in the source manifest in a separate directory. An independent reviewer can download them as follows, then run the local extractor. An upstream HTML response or replacement file will fail verification. The archived project sources and staged extract suffice for routine offline use.

~~~sh
CBS_DIR=$(mktemp -d)
.venv/bin/python -B - "$CBS_DIR" <<'PY'
import json, pathlib, sys, urllib.request
spec = json.loads(pathlib.Path("data/staging/s1/sources/manifest.json").read_bytes())
for name, source in spec["cbs"].items():
    urllib.request.urlretrieve(source["url"], pathlib.Path(sys.argv[1]) / name)
PY
.venv/bin/python -m pip install --target "$CBS_DIR/tools" --no-deps pyogrio==0.11.1 pyproj==3.7.2
PYTHONPATH="$CBS_DIR/tools" PROJ_NETWORK=OFF .venv/bin/python -B -m scripts.extract_cbs_points "$CBS_DIR"
~~~

The extractor verifies all four hashes. `--write` may recreate only the derived `sources/cbs_points.csv` after it matches the expected digest. Tested on Python 3.12.3, GDAL 3.10.3 and PROJ 9.5.1. The crosswalk spans the 1,511 workbook codes across years, including other record types. Only point-layer rows get projected coordinates. Column U is retained verbatim even for other formats. The explicit ITM (EPSG:2039) to WGS84 pipeline returns longitude then latitude, stored by name at seven decimals. All 1,235 pairs also matched `Transformer.from_crs(2039, 4326, always_xy=True)` at that precision.

**Fingerprints.** [Review manifest](../../data/staging/s1/review/manifest.json) binds the source manifest, CSVs, distribution, ordered IDs and 8/15/25 km graphs to this review snapshot. SHA-256 is over exact bytes. CSV uses UTF-8, LF and ascending numeric locality ID for the ledger and candidate rows. `position` is zero-based in the staged CSV only. Ordered identity uses one decimal ID per line. Each graph line is `id:neighbor,neighbor` with a final LF, numeric order on both sides, self included and spherical distance ≤ radius (Earth radius 6,371.0088 km). Reordering a saved CSV fails verification. The legacy experiment cache has no such guard and remains untouched.

| Object | SHA-256 |
|---|---|
| Source manifest | `648f156eed6e7010e15872c11bd5b701b0855c81151f07fdfeca53fe30978735` |
| CBS extract | `93b73e54a4fb5c28208ded988862d988855ad9689ce87daaf6a9772667d51f05` |
| Staged CSV | `e89911986c6de5bd56a8e798bcf12c19c1c282ecf1e5d1a16ed41f57684935d7` |
| Ledger | `ee6cff6fda9a04205ed3bf43d61a966abe1f72727b5f02db4eb661f96fc4e3c7` |
| Review manifest | `f629dff11fb366f21ee83bc973d8932d8889dcd6fef93caa4758d06a4abd7a5e` |

[Regression tests](../../tests/test_geography.py) shuffle all parsed inputs and alternate names under Python hash seeds 0, 1, 2 and 42 and compare every generated byte. The loader separately reconstructs all three graphs. Other checks cover ID collisions, bad demographics and districts, misleading aliases, historical points, radius equality, overlap, empty existing sites, missing inputs, reordered artifacts, all age bins and plotted ID/population pairs. No support for occupied sites is introduced.
