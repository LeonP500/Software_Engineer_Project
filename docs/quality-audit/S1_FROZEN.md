# Frozen S1 geography · s1-2024-v1

The owner approved the strict **2024 CBS statistical-locality** scope on 24 December 2026. The [frozen CSV](../../data/frozen/s1-2024-v1/localities.csv) contains 1,219 distinct localities. Each is one demand point and one hypothetical facility candidate. Existing facilities are empty. No population was transferred. The version year identifies the geography only.

- CSV SHA-256 is `50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85`.
- [Release manifest](../../data/frozen/s1-2024-v1/manifest.json) SHA-256 is `715c45a7e3d12ae6cb5209c431aabaf9df26631d75841fa5377f1f6b7cbe5bc6`. It binds all four other files, ordinal-to-ID mapping and coverage graphs.
- [Source manifest](../../data/frozen/s1-2024-v1/source_manifest.json) records input hashes, URLs, source years, projection, classification rule and the metadata captured during [evidence closure](S1_EVIDENCE_CLOSURE.md). The [review ZIP](S1_CBS_REVIEW.zip) contains the original CBS files and the supporting tables.

The original loader default, [staging review](S1_GEOGRAPHY.md), historical results and checkpoints remain unchanged. Select the frozen CSV explicitly by path. Its positions are specific to this release. Do not use any historical positional checkpoint with it.

## Population reconciliation

The [ledger](../../data/frozen/s1-2024-v1/population_ledger.csv) is ordered by numeric locality ID. It records all six age bins, source and review evidence, 2024 and 2025 types, one decision per record and explicit demand and candidate flags. Only eligible rows have a zero-based frozen position and assigned latitude and longitude. For held rows, historical or source coordinates remain solely as evidence.

| Decision | Records | Registered weight |
|---|---:|---:|
| Eligible statistical localities | 1,219 | 10,963,973 |
| Held · layer type 510 | 12 | 1,258 |
| Held · 2024 workbook only, type 510 | 7 | 2,046 |
| Held · 2024 workbook only, type 460 | 28 | 92,345 |
| Held · appears only in 2025 | 18 | 1,968 |
| Held · no matching CBS ID | 15 | 1,245 |
| Held · unregistered ID 0 | 1 | 38,532 |
| **Held subtotal** | **81** | **137,394** |
| **All source rows** | **1,300** | **11,101,367** |

The 2024 [CBS codebook](https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/index2024.xlsx), sheet 8, distinguishes statistical localities from type 510 places. Of the 1,235 point-layer codes, 1,221 are statistical localities. Two of those (875 and 1144) lack registered weight in this archive. No synthetic records were created.

This freeze removes exactly IDs **392, 566, 1056, 1117, 1187, 1267, 1373, 3861, 3862, 3868, 3869 and 4035** from both roles relative to the 1,231-row staging review. The later reclassification of 3861, 3862 and 3869 does not change the 2024 decision. The previous 69 holds retain their original reasons. All retained rows preserve the reviewed coordinates, identity, administrative labels and original demographic weights.

## Interpretation and source limits

**98.7624%** of archived registered weight is represented. This measures input retention only. The [district totals](../../data/frozen/s1-2024-v1/district_totals.csv) provide each group's own denominator and age totals.

| Project group | Weight held | Retained |
|---|---:|---:|
| South | 93,448 | 94.3832% |
| Judea & Samaria | 4,235 | 99.2347% |
| North | 495 | 99.9713% |
| Center | 660 | 99.9749% |
| Jerusalem | 24 | 99.9983% |
| Haifa | 0 | 100% |
| Tel Aviv | 0 | 100% |
| Unknown | 38,532 | 0% |

The South is disproportionately affected by excluded dispersed populations. ID 0 alone accounts for 27,175 of 29,910 excluded people aged 65+. Interpret future equity measures only for represented groups. A single point per locality cannot resolve differences within merged or dispersed communities.

The Population and Immigration Authority register can include residents abroad. The byte-matched resources were modified on 20 December 2026 and checked on 24 December 2026. The demographic observation date and original retrieval time are unknown. Avoid attributing these weights to 2024 or treating them as a synchronized national estimate.

The [age package](https://data.gov.il/api/3/action/package_show?id=00172ee8-4433-4d5d-8fd4-11f0f08ce5c4) has blank license fields. The [locality package](https://data.gov.il/api/3/action/package_show?id=3fc54b81-25b3-4ac7-87db-248c3e1602de) reports `other-open`. The original retrieval terms remain unverified. Consult the [portal terms](https://data.gov.il/he/terms-of-use) and confirm any specific conditions before redistributing registry data. CBS source copies are subject to the [CBS license](https://www.cbs.gov.il/en/Pages/Enduser-license.aspx). GeoNames evidence is attributed in the review and plays no role in selecting coordinates.

## Verification

From the repository root in the pinned environment, the first command verifies the five frozen files in memory. The optional second command writes only to a new directory and refuses overwrites.

~~~sh
.venv/bin/python -B -m scripts.freeze_geography
.venv/bin/python -B -m scripts.freeze_geography --reconstruct "$(mktemp -d)/s1-2024-v1"
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/test_frozen_geography.py
~~~

The [builder](../../scripts/freeze_geography.py) checks the approved review hashes before applying 2024 statistical types. The original crosswalk can also be reproduced from the extracted review ZIP with the optional dependencies in the S1 guide. UTF-8 CSV uses LF and ascending numeric IDs. Each graph contains one line per eligible ID in that order, formatted `id:neighbor,neighbor` with a trailing LF. Neighbors include self and all points at spherical distance ≤ radius using 6,371.0088 km for Earth. The [tests](../../tests/test_frozen_geography.py) check every neighborhood independently using unit-sphere chords, compare loader output and reconstruct the complete release under shuffled inputs and Python hash seeds 0, 1, 2 and 42. Any scope or data change requires a new version.
