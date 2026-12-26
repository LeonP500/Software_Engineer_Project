# S8 · Corrections after the final audit · 26 December 2026

Done offline by Claude Code (Claude Opus 5.6) at Adham's request. The audit looked at commit `62a8921`. ChatGPT, Codex B and the chat supervisor (Claude) made its checks. **These are AI checks, not human reviews.** The chat supervisor later checked the corrections at commit `aa5a6b9`, see [below](#check-of-the-corrections). No human has reviewed them yet. No model request was sent, and no protected file, dataset or result was changed.

## Findings

| Finding | Result | Evidence | What remains |
|---|---|---|---|
| F01 Two-station limit | Corrected in report 2.4. The limit applies to the model's district proposal, not to exact sites | `repair_district_allocation` in `src/solvers/llm_client.py`. The portable check counts 22 of 450 rounds with three changed sites | Human review |
| F02 Feedback at different α values | Slide 7 keeps its chart. The notes compare feedback only at α = 0 and name the two other differences | `experiment_summary.csv`. The slide builder now stops if the numbers do not support the comparison | Rehearsal |
| F03 Scope of results | Report 3.6, 4.5 and 4.6, slide 9, its notes, the questions and the handoff now say LEG-Verbal with α = 0.5. "No clear effect" is now "no steady trend across the α values we tested" | Schedule in `src/experiment_protocol.py` | Human review |
| F04 Advice weights | Report 2.2: equal per sentence, so 30%, 30%, 20% and 20% per role. Called our simple choice | `data/advice/expert_advice_v2.json` | Leon confirms the reasons |
| F05 Uneven left-out data | Added to report 3.6 and 4.6 and to question 4 | `district_totals.csv`: 93,448 of 137,394 people (68%), 5.6% of the South | None in the text |
| F06 Running time, request limit | Report 3.4 and 2.4 corrected | `_execute` in `src/experiments.py` times client setup, saving evidence and waiting, and subtracts validation. Data is loaded before | None in the text |
| F07 Portable check | Added [verify_results.py](../../scripts/verify_results.py) and 25 tests | Passed on the real run, see below | Test on macOS and on a third person's computer |
| F08 Human review | Not done here. All five `[TO CONFIRM]` markers are kept | [report_draft.md](../report_draft.md) | Both students |
| F09 Privacy and data permission | Privacy: joint decision pending. Data permission: recorded below, **UNVERIFIED** for the age table | Section "Data permission" | Both students |
| F10 Final report | Not built, on purpose. Draft: 10 pages, 1/3/4/2, 11 pt | [report_draft.pdf](../report_draft.pdf) | Replace the markers, then build |
| F11 Final ZIP and packaging | The ZIP builder refuses a renamed draft, a report built from an older text, and open markers in the report or slides. README and the paper link are corrected. A new trial ZIP passed | 8 tests in `tests/test_submission_zip.py`, [trial record](S7_TRIAL_ZIP.md) | Final ZIP |
| F12 AI Studio count, rehearsal, Moodle | Not possible here | None | Both students |

## The portable check

`python scripts/verify_results.py` needs only the Python standard library. It has no network code, imports nothing from `src/` and writes nothing. It stops with exit code 1 at the first failed check and with 2 if the raw run is missing.

*This describes the check at commit `64351af`. The second round below added a 13th check.*

- **Files:** hashes of data, advice, manifest, journal and the 17 program files in the run manifest. The journal hash chain, 107 claims and 107 receipts.
- **Runs:** 107 runs in the planned order, 90 valid and 2 failed LEG runs, both replacements, and every seed.
- **Requests:** 891 requests, 856 reply digests, 35 repeated server errors, and that each proposal is the one in the reply.
- **Plans:** for 645 plans, the sites, district counts, coverage, advice score and Gini. It uses other formulas for distance and Gini than the project. The two-station limit in 450 rounds and the guarantee in 90 runs.
- **Published results:** every column of the raw, summary and iteration tables, except two columns about the replay itself, plus `figure_data.json`. That includes 322 means and sample standard deviations. Numbers may differ by at most 1e-9 because of rounding.
- **Text files:** Windows line endings are accepted in the data, advice and program files, because Git can change them.

**Not checked:** solving the ILPs again, choosing the sites again with Greedy and GuidedGreedy, the prompt texts, the pictures, the private authorization record, and Google's own request count. The check was written with AI, like the program, so it is not a human review.

It is longer than the target of 300 lines (about 670). Shortening it would have removed checks.

| System | Result |
|---|---|
| Ubuntu 24.04 under WSL, Python 3.12.3, repository and extracted ZIP, folder with a space, no network | PASS |
| Windows 11, Python 3.12.14, repository and extracted ZIP, folder with a space | PASS |
| Another Linux system, Python 3.13.18, no network | PASS, checked by the chat supervisor (Claude), as reported by Adham |
| macOS, Python versions other than 3.12 and 3.13 | NOT RUN |

**Tests.** They use a small invented run with 35 localities, made by the real program with a fake network. One valid case passes. Each of 20 single changes is found, for example changed data, a broken journal, a missing receipt, a wrong seed and a changed summary.

## Check of the corrections

As reported by Adham, the chat supervisor (Claude) checked commit `aa5a6b9` on 26 December 2026:

- 275 of 275 tests passed.
- The portable check passed on another Linux system with Python 3.13.18, without network.
- The portable check also found a changed summary value, a deleted journal line and a missing receipt.

**This is an AI check, not a human review.** Claude Code recorded it and did not see the output.

**Wording fixed after this check.** Shortening report section 3.6 had removed some conditions. A comparison of sections 2 to 4 with commit `62a8921` led to these fixes, which nobody else has checked yet:

| Section | Fix |
|---|---|
| 2.4 | The limit of two stations is again called the paper's limit |
| 3.6, Equity-ILP | Judea & Samaria has no extra **regional** weight. Residents aged 65+ count 3 times in every district |
| 3.6, Equity-ILP | The pattern differs between settings. 20 stations is one example |
| 3.6, When is each method better | LEG was tested only as LEG-Verbal with α = 0.5 for the other settings. The other methods were tested there too |
| 3.6, α | The guarantee of 0% to 53% is for the α values we tested |
| 3.6, Feedback | "Our comparison" is not a fair test. "This" could mean the paper's |
| 3.6, One real run | The quote is part of the model's feedback, not all of it |
| 3.6, Running time | The ILP times depend on the setting, and both LEG times are averages |
| 3.6, Tel Aviv, ties, limits | "Nearby districts", "advice score" and "variables" are named again |

## Second round, after two reviews of `f4acd71`

Codex B and Claude Code each reviewed commit `f4acd71` on 26 December 2026. The chat supervisor (Claude) checked their findings, and ChatGPT added five requirements, both as reported by Adham. **All of these are AI checks, not human reviews.** No reviewer found a wrong number in the results or an error in the algorithms. Their files stay private. Claude Code made these corrections offline at Adham's request:

| Topic | Correction | Evidence |
|---|---|---|
| 10 stations | The cause of the lower advice score is now explained in report 3.6 and question 7 | [S5B protocol](S5B_PROTOCOL.md), section 9. Two new tests |
| Feedback in the paper | Question 8: only the advice score was the opposite in the paper. Its quantitative version also had slightly higher coverage | Paper, section 5.2 |
| Report wording | Example of partial credit (2.2), repaired proposal (2.3), marker for the check by hand (2.6), fixed radius and stations of each test (3.3), Gini (3.4), 891 sent and 850 planned requests (3.5), sources | [report_draft.md](../report_draft.md) |
| Slides 3, 7 and 9 | "Ours" next to 10 sentences and 5 rounds, the two LEG points have different α, radius 15 km | [presentation.pptx](../../final/presentation.pptx) |
| Portable check | A 13th check compares all 11 files in `final/results/` with fixed SHA-256 values. Before, small errors in the raw table, repeated columns, some settings, the pictures and the map were not noticed | 9 new cases. A coverage value that is wrong by 0.005 in the real raw table is now refused |
| ZIP builder | Runs the portable check first. Packs project files only if they are committed and unchanged. Stops on untracked files and symbolic links. Prints three fingerprints | 15 new tests |
| README and old files | No links to internal notes. The map needs internet. The old outline is marked as old, and the handoff lists the old files | |

**Where the fixed values come from.** They were calculated from commit `f4acd71`, not from the folder that is checked. The summary, the iteration table and `figure_data.json` equal the original live export. The five pictures equal a separate replay in an extracted ZIP, and so does the map, except for random IDs inside it. Codex B compared the raw table and the settings with replays: they differ only in replay times and caching fields. New results need a new review before these values are changed.

**To make space in report section 3,** the running time moved from 3.6 to 3.5, two paragraphs about the possible advice score were joined, and one detail of the example run was cut (the next feedback asked for 2 stations in Center, which had 3). It is still in the notes of slide 8. No limitation or condition was removed.

**Not done:** the optional points in the reviews. Checks of this round are in the update log in [PROJECT_STATUS.md](../../PROJECT_STATUS.md) and in the [trial record](S7_TRIAL_ZIP.md).

## Data permission

Read on 26 December 2026. This is not legal advice.

| Source | What we found |
|---|---|
| [Terms of data.gov.il](https://data.gov.il/he/terms-of-use), updated 30 August 2025 | Read in full. The general license allows copying, sharing and derived works, also commercially, if the source is named. The data must not be shown in a misleading way. If a dataset has its own license, that one comes first. The terms that count are those on the day the data was taken. |
| [Page of the age table](https://data.gov.il/dataset/residents_in_israel_by_communities_and_age_groups) | **UNVERIFIED.** This address shows "page not found". The [newer address](https://data.gov.il/he/datasets/population_and_immigration_authority/residents_in_israel_by_communities_and_age_groups) did not load its content. |
| [Official metadata of the age table](https://data.gov.il/api/3/action/package_show?id=residents_in_israel_by_communities_and_age_groups) | The license fields are empty and `isopen` is false. So the metadata names no license of its own, but this does not prove that none exists. |
| [Metadata of the list of localities](https://data.gov.il/api/3/action/package_show?id=citiesandsettelments) | Recorded on 24 December 2026 in `source_manifest.json`: `other-open`. |
| [CBS license](https://www.cbs.gov.il/en/Pages/Enduser-license.aspx), version 2.1 | Copying and sharing are allowed with a citation in a given form. Report source 4 follows it. The CBS files in the project are unchanged. |

**Conclusion.** The general license supports sharing the age table with its source named. We could not open the table's own page, and the day of the original download is unknown. So the permission stays **UNVERIFIED**, and the students decide. The frozen manifests were not edited.

## Checks

| Check | Result |
|---|---|
| Full test suite in the repository | PASS, 275 of 275 (242 before, 25 for the portable check, 8 for the ZIP builder) |
| Strict replay in the repository and in the extracted ZIP | PASS. Summary, iterations and figure data are identical to `final/results/` |
| 17 protected files against the run manifest | PASS |
| Report draft | All 10 pages viewed |
| Slides | All 9 viewed as rendered by PowerPoint |
