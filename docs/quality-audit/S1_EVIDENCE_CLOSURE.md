# S1 evidence closure · 24 December 2026

**I recommend rejecting a freeze of the staged CSV as a 2024 locality-only benchmark.** Keep the 2024 CBS coordinates and ID joins as review evidence. The file would give 12 points classified by CBS as non-localities the same facility eligibility as statistical localities. A small own population does not bound the neighboring demand a site could serve. Neither a successful regeneration nor agreement on distances settles eligibility.

The decision concerns the definition of the study population. No records have been removed or changed. The [S1 review](S1_GEOGRAPHY.md) and [staged CSV](../../data/staging/s1/review/localities.csv) remain as reviewed. SHA-256 of the staged CSV is `e89911986c6de5bd56a8e798bcf12c19c1c282ecf1e5d1a16ed41f57684935d7`. The owner reported independent verification of GitHub input hashes, exact regeneration, 14 tests and all three distance graph digests. This addendum covers the remaining evidence questions only.

## Why 1,235 codes and 1,221 localities both occur

1. The CBS [statistical table 2.15](https://www.cbs.gov.il/he/publications/DocLib/2025/2.ShnatonPopulation/st02_15x.pdf#page=1), published 31 December 2025, counts **1,221** localities at **31 December 2024**. Its note 1 excludes 28 Bedouin tribes. Those 28 codes are already absent from the point layer, so they cannot account for the 14 extra points.
2. The CBS [2024 codebook](https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/index2024.xlsx), sheet 8 (צורת יישוב), rows 30–33, distinguishes tribes (460), places outside the locality count (510), employment centers (520) and collective codes (530). The [explanatory notes, p. 6](https://www.cbs.gov.il/he/publications/doclib/2019/ishuvim/intro.pdf#page=6) explain how CBS treats places and people outside localities. The 510 classification is explicit. The specific reason for any one point's inclusion in the GIS product is undocumented here.
3. Join the original FileGDB `SETL_CODE` to column B of [bycode2024.xlsx](https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/bycode2024.xlsx), using column S for type and M for the CBS total. Of 1,490 workbook codes, 255 lack a layer point (28 × 460, 7 × 510, 56 × 520, 164 × 530). **All 1,235 layer codes match unique workbook rows.** Exactly 14 have S = 510 and all 14 have blank M. A blank is not zero. Every other layer code has a positive M and a statistical locality type.
4. Cross-check against the table's full breakdown. The 1,221 rows yield 286 urban and 935 rural. Binning M in ascending urban bands with lower limits 2,000, 5,000, 10,000, 20,000, 50,000, 100,000, 200,000 and 500,000 gives **93, 50, 44, 58, 23, 9, 8, 1**. Rural types 310, 320, 330, 340+440, 370 and 350+450 give **403, 41, 266, 33, 110, 82**. Every count matches the published column. This reconciles the count by classification. The aggregate table does not list the individual IDs.

| 2024 layer category | Codes | With archive weight | No archive weight | Archived population staged |
|---|---:|---:|---|---:|
| Statistical locality | 1,221 | 1,219 | 875, 1144 | 10,963,973 |
| Form 510 place | 14 | 12 | 1111, 3865 | 1,258 |
| Total | 1,235 | 1,231 | 4 IDs | 10,965,231 |

The 12 included 510 IDs are **392, 566, 1056, 1117, 1187, 1267, 1373, 3861, 3862, 3868, 3869 and 4035**. The [2025 workbook](https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/bycode2025.xlsx) and [2025 codebook](https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/index2025.xlsx) put 3861, 3862 and 3869 in type 370 (1,028 archived residents combined). The other nine remain 510 (230 residents). The later change cannot establish 2024 status. A 510 code alone does not mean a camp.

**Preferred decision for owner review.** Use the 1,219 positively weighted 2024 statistical locality codes for the primary greenfield benchmark if the intended universe is strictly localities. The arithmetic consequence would be 10,963,973 people (98.7624% of registry weight) and 81 held records (137,394 people). This is a hypothetical reconciliation only. Preserve the 12 populations in the ledger. Do not transfer them to nearby localities. If the team instead wants to include the 12 places as demand and candidates, explicitly approve a broader registry-and-layer definition, state why the 7 other 2024 places lack qualifying geometry, and disclose the separate count. Either design retains an empty existing facility set.

## Decisions on all flagged records

The review ZIP includes `evidence/decisions.csv` with 82 distinct IDs, source labels, district and subdistrict codes, year-specific points, population and a decision for each case. These are audit recommendations. The file records no owner sign-off. All coordinate choices are conditional on the eligibility decision above.

### Subdistrict disagreements · 19 IDs, 13,755 people

Keep the registry subdistrict for description and the common district for the seven project groups. Retain the CBS subdistrict in the crosswalk for geographic analysis. All 19 registry codes agree across the two government snapshots. Both CBS vintages agree with each other. All four sources agree at district level. No district reassignment, population shift or coordinate correction is justified by these discrepancies. The reason for the subdistrict differences is unresolved. Avoid claims about subdistrict equity or polygon containment.

| Registry → CBS subdistrict | Locality IDs |
|---|---|
| 21 → 24 | 578, 623, 667, 1067, 1213 |
| 22 → 21 | 1047, 1211, 1214, 1229, 1230, 1253, 1285 |
| 22 → 23 | 48, 305 |
| 24 → 21 / 23 / 25 | 546 / 1199 / 942 respectively |
| 31 → 32 | 427 |
| 62 → 61 | 1376 |

### Hebrew labels · 51 IDs, 1,352,652 people

Keep the immutable code as identity. Preserve both labels and display the CBS layer label with its ID. For 48 rows the visible differences are spelling, spaces, punctuation or combinations thereof. Each has an independent matching ID and district. No name normalization decides a join. The following list partitions all 51.

| Disposition | IDs |
|---|---|
| Accept spelling or orthography variants, including spacing where applicable | 49, 78, 171, 290, 300, 368, 412, 416, 447, 469, 489, 540, 594, 596, 610, 726, 768, 962, 1034, 1083, 1104, 1105, 1137, 1265, 1313, 1342, 1346, 2039, 2300, 2620, 2630, 2800, 3573, 3611, 3617, 3746, 3786, 6400, 6800, 8200, 9100, 9500, 9600 |
| Accept spacing or punctuation only | 801, 1316, 1339, 4003, 5000 |
| Preserve combined or alternate labels as explained below | 1224, 3652, 3864 |

- **1224, Kokhav Ya’ir and Zur Yig’al.** Count 10,301 once. The [government council profile, p. 9](https://www.gov.il/BlobFolder/generalpage/infrastructure_and_engineering_content_bank_2017_2/he/kohavyair.pdf#page=9) describes their 2003 union. CBS uses the shorter label in 2024 and both names in 2025. Both years have authority code 1224 and identical ITM coordinates. Show the combined registry label alongside the short label for interpretation.
- **3652, Bet Arye and Ofarim.** Count 6,343 once. The [CBS account of the 2004 union](https://www.cbs.gov.il/he/mediarelease/DocLib/2005/217/01_05_217b.pdf#page=4) supports the combined label in both workbooks, authority 3652. The registry uses the short form. Neither union has a second population row under the other component name. One point is a proxy for the whole code. Component-level access remains unknown.
- **3864, Bet Hogla.** Count 527 once. The parenthetical layer spelling matches the registry and both workbook labels. Both years give the same point. Treat the parenthesis as a label variant, with no evidence for a split.
- **Keep genuinely distinct codes separate.** 1137 and institution 2039 have different points and municipal affiliations. The 1342 and 1346 locality records remain separate from 968 and 970 tribal records. Do not merge the identically transliterated 44 and 1136. Hyphens do not authorize splitting a single registry row, including 195, 1200, 5000, 9400 and 9800.

### Shifts above 8 km · 12 IDs, 4,816 people

Accept the CBS ID-linked point for the 11 statistical localities. For 1117 accept the geographic identification only and withhold eligibility under the recommended rule. The archived registry and layer Hebrew labels match in all 12 cases. Both workbook coordinates agree within one ITM meter. This is cross-year consistency within CBS. GeoNames IDs identify the old coordinate counterpart, without proving the original downloader's source or establishing the cause of every mismatch.

| ID | Shift km | Legacy GeoNames ID | Evidence behind decision |
|---:|---:|---:|---|
| 44 | 47.271 | 8068393 | Tsohar point also used by 1136 |
| 156 | 94.195 | 293791 | Ramat David point also used by 135 |
| 450 | 75.185 | 295532 | Abandoned PPLQ. Active PPL 295533 lies 99 m from CBS |
| 1117 | 107.535 | 295605 | Avigdor point also used by 819. Ya’el is type 510 in both years |
| 1259 | 60.089 | 8142310 | Section of a populated place (PPLX) is weak evidence for the entire locality |
| 1378 | 59.049 | 293505 | Same-name Shezaf alias, no ID link. Cause uncertain |
| 3605 | 73.422 | 294313 | Same-name Massu’a alias, no ID link. Cause uncertain |
| 3606 | 49.336 | 294634 | Jaljūlya point also used by 627 |
| 3620 | 119.990 | 166394 | Abandoned PPLQ for Na’aran |
| 3656 | 140.946 | 295365 | Daliyat al Karmel point also used by 494 |
| 3657 | 73.500 | 294027 | Nirim point also used by 602 |
| 3722 | 39.425 | 294574 | Alias led to a point labeled Karmon. Cause uncertain |

## What the archived demographics establish

The Population and Immigration Authority [age dataset](https://data.gov.il/datasets/population_authority/residents_in_israel_by_communities_and_age_groups) covers living registered people, including those abroad. It differs from the CBS resident estimate. Use the term **registered population weights**. Avoid claiming a synchronized 2024 national population or facility coverage.

On 24 December 2026 the two official DataStore requests returned all 1,300 age rows and 1,331 locality rows in the same order, with exact totals rather than estimates. For each response, `json.dumps(result["records"], ensure_ascii=False, indent=2).encode("utf-8")` reproduced the project's archived file byte for byte. The ZIP includes the endpoint URLs, access times, response digests and selected metadata in `evidence/registry_metadata.json`. The separate direct CSV links returned HTTP 403. The successful comparison used the same API and serialization as `scripts/download_israel_data.py:64–94`.

| Source | Resource last_modified, as returned | Package evidence |
|---|---|---|
| [Age resource](https://data.gov.il/api/3/action/resource_show?id=64edd0ee-3d5d-43ce-8562-c336c24dbc1f) | 2026-12-20T01:30:24.990354 | [Package](https://data.gov.il/api/3/action/package_show?id=00172ee8-4433-4d5d-8fd4-11f0f08ce5c4) has empty license ID and title, `isopen=false` |
| [Locality resource](https://data.gov.il/api/3/action/resource_show?id=5c78e9fa-c2e2-4771-93ff-7f400a12f7ba) | 2026-12-20T01:30:23.613044 | [Package](https://data.gov.il/api/3/action/package_show?id=3fc54b81-25b3-4ac7-87db-248c3e1602de) says `other-open`, `isopen=true` and describes free public use |

**Date unresolved.** Both resources are automatic weekly updates. Neither current resource description, schema nor package supplies an observation date for these records. The modification timestamps have no timezone suffix. A matching publication version cannot establish the original download time or the population as-of date. Dates attached to historical resources do not carry over.

**Licensing evidence is partial.** [Data.gov.il terms](https://data.gov.il/he/terms-of-use), updated 30 August 2025, provide a general reuse license subject to conditions including attribution rules, privacy and accurate presentation. A specific attached license takes precedence and the version at retrieval matters. Cite the Authority, both resources, modifications and access date. The locality classification supplies positive open-use evidence. No specific age-table license, historical terms capture or distinct locality license text was established. An empty field does not by itself prove a ban or a named open license. Confirm any additional age-table conditions before redistributing raw records. No registry files are bundled here.

## The existing 69 holds and regional limits

Maintain the existing holds and the [full population ledger](../../data/staging/s1/review/population_ledger.csv). All weights stay visible. These are exclusions from both demand and candidate sets. They are not estimates of zero demand or uncovered people.

| Records | People | Recommendation |
|---|---:|---|
| 1 unregistered ID | 38,532 | No location. Do not allocate it across districts. It includes 27,175 aged 65+ |
| 28 form 460 | 92,345 | Outside the locality count. No defensible single candidate point from the layer. Evaluate dispersed demand separately if scope expands |
| 7 camp-labeled 2024 form 510 | 2,046 | No layer geometry. Keep the coarse workbook coordinates out of the model |
| 18 IDs appearing only in 2025 | 1,968 | All are 510 in 2025. Neither a 2024 layer point nor later statistical locality status supports inclusion |
| 15 without a CBS ID in either workbook | 1,245 | Require evidence of identity and time alignment. No nearest-name transfers |
| **69 total** | **136,136** | **Preserve for review** |

Staged retention is **98.7737%** of all archived weights. [District totals](../../data/staging/s1/review/district_totals.csv) show omissions of 93,323 in South (5.6093%), 3,180 in the project's Judea & Samaria group (0.5747%), 660 in Center (0.0251%) and 441 in North (0.0256%). Jerusalem, Haifa and Tel Aviv retain every registered row assigned to them in the current staging. The unknown district is separate. South accounts for 92,199 of the 92,345 form 460 weight. Report the missing denominator alongside any later comparisons. District or elderly equity for all residents cannot be inferred from this subset.

The proposed stricter rule would additionally hold 125 in South, 24 in Jerusalem, 54 in North and 1,055 in Judea & Samaria. This is arithmetic on the ledger only. No revised input, cache, experiment or submission artifact has been created.

## Independent inspection

[Download the review ZIP](S1_CBS_REVIEW.zip). The four original inputs sit at its root beside the byte-identical source manifest. Supporting material in `evidence/` was obtained for this audit and played no role in building the staged points. `SOURCES.md` gives attribution and provenance. Extract to a fresh directory and run `sha256sum -c SHA256SUMS` there. From the repository root use `python -B -m scripts.extract_cbs_points PATH_TO_EXTRACTED_DIRECTORY` with the optional geographic dependencies described in the S1 guide. Its default mode compares against the existing extract. No write flag is needed.
