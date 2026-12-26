# S5B · Corrected live protocol, offline implementation

**The final run is complete (26 December 2026).** Section 7 records the pilot, section 8 the authorization and one approved protocol change, and section 9 the final result. The provider results in section 4 come from a fake network layer and are not live evidence.

## 1. Approval

Adham approved these changes on 25 December 2026. **Leon has not separately reviewed them.** Adham's approval replaces the earlier rule that both students approve before coding. The implementation is by Claude Code (Claude Opus 5.6). The line-by-line [human code review](S5B_DECISIONS.md#5-pre-pilot-code-review-gate) is **NOT DONE**. The pilot ran before it, and Adham moved it to after the final run.

## 2. What changed and why

| Topic | Rule now | Reason |
|---|---|---|
| Seeds | `1000 × configuration + replicate ID`, configurations 1–9, IDs 1–13. Sent with every request and retry, saved in the journal and results. Pilot and demo use separate ranges. | The lecturer requires saved seeds. A rejected seed stops the run after one request. |
| Model settings | `gemini-3.5-flash-lite`, 4,096 output tokens, thinking level `MINIMAL` sent explicitly. No temperature is sent or claimed. | Google documents that this model [silently ignores in-range temperature values](https://aistudio.google.com/docs/whats-new-gemini-3.6?generate-content=true). Reporting 0.7 would be wrong. |
| Saved text | Full proposal and feedback replies stay in the local journal and are checked against SHA-256 digests on every read. A reply that contains the key is withheld. Provider error messages are never stored. | Real examples can be quoted and checked. `runs/` is excluded from Git. |
| Retries | Per-minute 429, 500, 502 and 503: at most 6 attempts. The server's suggested delay is used, up to 120 s. Otherwise 10, 20, 40, 60 and 60 s. | One transient error no longer ends the run. |
| Timeout, 408, 504 | That repetition fails and the run continues. | The provider may have processed the request, so it is not repeated. |
| Daily 429 | The repetition is recorded as a technical failure. The run stops until midnight Pacific time. It does not count toward the failure limit. | Google documents a [per-project quota that resets at that time](https://aistudio.google.com/docs/rate-limits). |
| 429 without quota details | Retried like a per-minute 429. If all six attempts fail, the day stops. | Forum users report such replies. |
| Connection failure | That repetition fails and the session stops. Resume when the network works. | Avoids failing every remaining repetition. |
| 401, 403, invalid key, unknown error | The run stops. Resuming needs `--acknowledge-stop REASON`, which is logged. | An owner must look at the cause. |
| 400, 404 and other 4xx | The run ends. A new run is required. | The settings are wrong for the provider. |
| Replacements | IDs 11–13 run only when lower IDs leave fewer than 10 valid runs. The first 10 valid IDs are used. The decision reads validity and failure class only, never a score. | Technical and model failures no longer block all figures, and nothing is selected by outcome. |
| Failure reporting | Every failure stays in the exports. Empty, malformed and truncated replies are counted as model failures, separately from technical ones. Each figure states the failure counts. | Results cover valid replies only, so readers must see what was excluded. |
| Order | Deterministic baselines first, then replicate 1 of all configurations, replicate 2, and so on. Replacements come last. | A provider change between days affects all configurations alike. |
| Daily cap | 450 by default. A repetition starts only if its 10 or 5 nominal requests fit. | The largest possible overshoot is 440 + 60 = 500 requests. |
| Pacing | One worker and at least 5 s from the end of one request to the start of the next, across repetitions, retries and sessions. | At most 12 requests per minute against a limit of 15. Counting from the end means transport delay cannot shorten the gap. |
| Limits | Pause at 10 counted failures. At most 1,300 dispatches. A repetition starts only if 60 or 30 attempts still fit. | The limit can no longer fail a repetition midway. |
| Runtime | Pacing and backoff are saved per request. Exports show runtime with and without waiting. | Waiting is a quota rule, not a property of the method. |
| Interruption | `--recover-interrupted` records the unfinished repetition as a technical failure and continues. It is never repeated. | A crash or shutdown previously blocked the run permanently. |
| Advice A7 | "more than 300 small localities (under 2,000 residents) across the North district" replaces "nearly 400 dispersed rural localities across the Galilee and Golan Heights". | The frozen data has 326 such localities in the North district. 96 of them are in the Afula subdistrict, so the old region name would not fit the count. No rule or threshold changed. |

These rules replace the [S4](S4_REPRODUCIBILITY.md) and [S5A](S5_PREFLIGHT.md) rules on digest-only text, live retries, failures and interrupted runs. The rest of those stages still applies.

A validation error inside our own code is never replaced. It blocks publication until it is explained.

## 3. Digests

| Item | S5A | S5B |
|---|---|---|
| Schedule | `a6dffdc909947aeffcca9bd2d3ab8f6f72fe4a66ba9eb38c1be9f35e11293cc4` | `16e1240994be9d1cdb602d1fae2512e8aeb6cf7ec6e5289794570c46e5c41e36` |
| Advice file | `bc6c60c5543acb4799704b06a87a8fbc5426a140cc46c2db5b5864053b9be96e` | `9e3e003c9f3fadf0b759064ea9b66075adf82d5a46494324d3f07097b992cd16` |
| Locality data, coverage graphs, site order | `50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85` | unchanged |

The new schedule digest covers memberships, all 117 seeds, the replacements and the execution order. Code hashes, the run schema and execution IDs also changed. No live run existed under S5A, so no collected evidence is affected.

**Plotting is outside the run identity** (approved by Adham, 25 December 2026). The run identity holds the hash of every Python file in `src/` except `src/visualization.py`, plus `scripts/run_experiments.py`. An edit to the plotting file still allows resume and replay. An edit to any other hashed file blocks both.

- [`src/figure_data.py`](../../src/figure_data.py) is hashed. It holds the run selection, statistics, theoretical bound, map numbers and failure notes. `src/visualization.py` imports no project code and only draws the finished values.
- Every export saves the plotting file hash and the Matplotlib and Folium versions under `plotting` in `experiment_config.json`. The drawn values are saved in `figure_data.json`.
- To redraw figures after a plotting edit, replay the run. The replay makes no requests and writes a new export.

**The S5A record is kept.** [S5_PREFLIGHT.json](S5_PREFLIGHT.json), [S5_PREFLIGHT.md](S5_PREFLIGHT.md) and `data/expert_advice.json` are byte-identical. The code keeps the old digests as `S5A_SCHEDULE` and `S5A_ADVICE`, and a test still checks the old record against the original advice.

## 4. Verification

Performed by Claude Code on 25 December 2026, with networking disabled for the rehearsals and the preflight. **Human review is pending.**

| Check | Result |
|---|---|
| Native test suite | PASS. 223 passed, no skips. The toy example and the archive replay (142 rows) also passed. [`tests/test_live_protocol.py`](../../tests/test_live_protocol.py) covers each rule in section 2 through the real SDK client and a fake network layer. |
| Preflight | PASS. 10/10 ILP certificates with zero gap and five Greedy trajectories. All 15 site lists, coverages and optima equal S5A. [Record](S5_PREFLIGHT_V2.json), SHA-256 `d7e4dcae2ef49037236aa28fde0b84c4390a70f40c09f558463f1e7a05bc855d`. |
| Pinned SDK 3.12.0 | PASS. It supports `seed` and thinking level `MINIMAL`. No package changed. |
| A7 count | PASS. 326 of 420 North localities have fewer than 2,000 residents. |

**Full rehearsal.** The real command line, SDK client, frozen data and solvers ran against a fake network and a simulated clock. The temporary script is not in the repository. A separate check of each journal confirmed seeds, spacing, text digests and that neither the key nor provider messages were stored.

| Scenario | Requests | Result |
|---|---:|---|
| No failures | 850 | Two quota days, 450 and 400. All groups ready, figures made. |
| Nine kinds of trouble | 895 | Six sessions over three days, resumed after a connection failure, an authentication stop, a daily quota, Ctrl-C and the daily cap. 6 technical and 2 model failures, 8 replacements, all configurations at 10 valid runs, figures disclose the failures. |
| Four malformed runs in one configuration | 844 | Three replacements used, 9 valid runs, no figures, exit with an error. |
| Pilot | 25 | Complete, 0 failures, no figures. |

The smallest gap between any two requests was 5.003 s. Pacing alone adds about 70 minutes to 850 requests, plus the provider's reply time.

A first rehearsal measured 4.988 s, because pacing counted from before the SDK sent the request. It now counts from the end of the previous request. All results above come from the corrected code. The suite, preflight and first two scenarios were rerun after the figure change below. The last two scenarios stop before any figure is drawn and were not rerun.

~~~sh
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B scripts/preflight_s5.py
~~~

### Figures

The old figures were checked by eye and by a new test, then corrected. No metric, selection or plotted value changed, except the axis scope and the missing-dispersion fix below.

| Figure | Problem found | Fix |
|---|---|---|
| 1 | Legends covered bars. Fonts were small. | One legend in its own row. |
| 2 | The legend covered the theoretical bound at α = 0.25. Greedy looked like an LEG run. | Legend in its own row. Greedy has its own color. |
| 3 | The legend covered error bars. Two LEG settings looked the same. Equal values hid each other. The axis said "% of Israel". | Legend in an empty panel. Distinct hollow and filled marks, small sideways shifts that are stated in the figure. The axis says "% of represented population". |
| 4 | Legends hid the southernmost site and the South bars. Methods drawn on one map hid each other. | One map per method. Legend above the bars, with every count printed. |
| Map | Shared sites hid each other. Only the 250 largest localities were shown, without saying so. The box could cover sites. | Rings of different sizes, all 1,219 localities, narrower boxes and units in the pop-ups. |

A missing standard deviation is no longer drawn as zero. The smallest text is 9 points on a 9-inch-wide figure. [`tests/test_figures.py`](../../tests/test_figures.py) checks for clipped, overlapping and small text, legends over data, and that every site and count is drawn. The map was also viewed in a browser at several window sizes.

## 5. Limits

- Google's Cloud guide says the model supports `seed`. The Developer API page read for this work does not mention it. The pilot requests with seeds were accepted, but a silently ignored seed cannot be detected. Report seeds as sent and recorded, not as proof of reproducible output.
- The pinned SDK writes the thinking level as `thinking_level` inside `thinkingConfig`. The provider accepted it in the pilot.
- The daily count covers this run only. Other use of the same project on a run day also uses the quota.
- The daily quota classification relies on the quota ID in Google's structured error details. Its live format is still **UNVERIFIED**, because the pilot hit no quota limit.
- The certificates use the same SciPy/HiGHS engine as the primary solves.
- Code, settings, package versions and the platform string must stay the same between days. Do not update WSL, Windows or packages during the run.
- Recovery does not cover a claim, receipt or ledger file that is itself cut off by a power loss. The run then stays blocked for manual review.
- Rehearsal exports carry the label "Live Gemini" because they use the live code path with a fake network. They are kept outside the repository and must never be used as results.
- Only `src/visualization.py` may change after the final run starts. An edit to any other file in `src/`, or to `scripts/run_experiments.py`, blocks resume and replay of that run.
- The interactive map loads its tiles and scripts from the internet when opened. The PNG figures do not. On a very narrow window the information boxes can still cover sites until the map is moved.
- Figure 4 is now taller than before. The slide and report layouts must be adjusted in S6. The old report and slides still use the historical figures.
- `scripts/build_submission_zip.py` now lists the new advice file but still omits the frozen dataset, as before. S7 must fix this.

## 6. Pilot plan

This is the plan written before the pilot. It asked for the code review first. Adham authorized the pilot without it. Section 7 has the result.

| Repetition | Settings | Seed | Requests |
|---|---|---:|---:|
| Verbal | α = 0, 15 sites, 15 km | 91001 | 10 |
| Quantitative | α = 0, 15 sites, 15 km | 92001 | 5 |
| Verbal | α = 0.5, 20 sites, 15 km | 93001 | 10 |

At most 100 dispatches, on a different quota day from the final run ([changed later](#8-final-run-authorization--25-december-2026)). The key must already be in the environment. The program does not read `.env`.

~~~sh
python scripts/run_experiments.py --mode live --profile pilot --authorize-live \
  --model gemini-3.5-flash-lite --authorization-id PILOT_ID --dispatch-limit 100 \
  --failure-limit 10 --timeout-ms 60000 --max-output-tokens 4096
~~~

**Pass:** seeds and thinking level accepted, the expected model name returned, no truncated or malformed reply, saved text matches its digests, spacing of at least 5 s, and our request count agrees with AI Studio. Record token use and latency. **Coverage and alignment scores are not criteria**, and pilot results never enter the final data.

The final run uses `--profile full --dispatch-limit 1300` and its own authorization ID. Add `--source RUN_DIRECTORY` with the same options to resume.

## 7. Pilot result · 25 December 2026

**PASS, with one check OPEN.** Adham authorized and ran the pilot at commit `5e4857a`. The chat supervisor (Claude) reviewed it from the output, as reported by Adham. Claude Code then checked the local run files without changing them or contacting the provider. **Pilot scores are never used.**

| Check | Result | Confirmed in the local files |
|---|---|---|
| Runs | 3 of 3 LEG runs and 6 of 6 baselines succeeded | Yes |
| Requests | 28: 25 valid replies and three 503 errors, each retried successfully | Yes. Every retry succeeded on the second attempt. |
| Model | `gemini-3.5-flash-lite` | Yes, returned with all 25 replies |
| Seeds and minimal thinking | Accepted | Yes. Seeds 91001, 92001 and 93001 were sent with every request of their run. |
| Reply format | No truncated or malformed reply | Yes |
| Digests | Match | Yes, for all 25 saved replies, the journal, the authorization record and the code at `5e4857a` |
| Smallest wait between requests | 5.000 s | Yes |
| Median reply time | 1.7 s reported | 1.8 s (1.792 s) from the journal times of the 25 valid replies |
| Tokens | 25,624 in, 3,264 out | Yes |
| Request count in AI Studio | **OPEN** | Not possible from local files |

The human code review had **not** been done when the pilot ran. See the [review record](S5B_DECISIONS.md#5-pre-pilot-code-review-gate).

## 8. Final run authorization · 25 December 2026

**Adham authorized the final run on 25 December 2026, to start the same evening.** This was recorded before the run started. The authorization covers this run only. Under the existing protocol, the run resumes on later days with the same ID.

| Item | Authorized value |
|---|---|
| Code | The current code. `src/`, `scripts/`, `tests/` and `data/` are identical to the pilot commit `5e4857a`. |
| Authorization ID | `final-2026-12-25` |
| Dispatch limit | 1,300 |
| Daily limit | 450 |
| Failure limit | 10 |

**One approved protocol change: the final run may start on the same quota day as the pilot.** Section 6 required a different day.

- **Reason:** the pilot used 28 of the 500 daily requests, and the run's own cap is 450. The expected total for the day is about 475.
- **Worst case:** the run could reach 500 requests if its last repetition needed every retry. With the pilot that is 528, above the provider's limit.
- **If the provider's daily limit is reached:** the daily 429 rule in section 2 applies. That repetition is recorded as a technical failure, and the run stops until midnight Pacific time.
- **Unchanged:** code, settings, seeds, schedule and data. Pilot scores were not used in this decision.

The program counts only its own requests, so the pilot's 28 are not part of its daily count. The quota day changes at midnight Pacific time, which is 10:00 in Israel in winter. Two quota days allow about 900 requests, and 850 are needed before retries and replacements, so a third day may be needed.

The human code review is still **NOT DONE** and follows the final run. The AI Studio request count for the pilot is still **OPEN**.

~~~sh
python scripts/run_experiments.py --mode live --profile full --authorize-live \
  --model gemini-3.5-flash-lite --authorization-id final-2026-12-25 --dispatch-limit 1300 \
  --daily-limit 450 --failure-limit 10 --timeout-ms 60000 --max-output-tokens 4096
~~~

## 9. Final run result · 26 December 2026

**COMPLETE.** Adham ran the final run on 25 and 26 December 2026. Run ID: `2a9697594dc747149f4f0c36a9dd9e68`. Claude Code (Claude Opus 5.6) then checked it offline. **Human review of these checks and of section 3 of the report is pending.** The human code review and the AI Studio count comparison are still OPEN.

| Check | Result |
|---|---|
| Runs | 92 LEG attempts, 90 valid. 15 deterministic runs. All 105 used plans passed validation, and the guarantee held in all 90 LEG runs. |
| Failures | Two malformed replies, each with unescaped quotes in the JSON: LEG-Verbal α=0.25, 15 stations, ID 10, and LEG-Verbal α=0.5, 20 stations, ID 8. ID 11 replaced each. |
| Requests | 891: 854 valid replies, 2 malformed, 35 server errors (503). All 35 were followed by a successful retry. 448 requests on the first day and 443 on the second. |
| Offline replay | PASS. The summary table, iteration table and `figure_data.json` are byte-identical to the live export. The run table differs only in `cache_hit` and `record_check_sec`, which describe the replay itself. |

**Published results.** [`final/results/`](../../final/results/) comes from a replay after the figure change below. It holds tables, settings, figures and the map, without model replies. The run folder stays local and is not in the repository. The ZIP builder now takes the results from `final/results/` and refuses them if the numbers differ from the run or the figures come from another version of `src/visualization.py`. The ZIP itself would still include the run folder with the replies, as the README says.

**Raw run archive.** The raw run stays outside GitHub. Adham keeps it as `leg-final-run.tar.gz`, SHA-256 `d044bbc8854fe7bf2a5d2db9e8d07a3dfdbc9f7463690af61d6f9e8a17ebfa1f`. On 26 December 2026 Claude Code confirmed this hash and found the extracted files identical to the local run folder. The submission ZIP also contains the run evidence.

**Second separate check.** As reported by Adham, the chat supervisor (Claude) checked the raw run with its own code on 26 December 2026: 645 plans, 184 summary values, the log chain, seeds and reply digests all matched. This is an AI check, not a human one.

**Figure change after the run.** Only `src/visualization.py` changed, which section 3 allows. Figures 1 and 2 use points with error bars on zoomed axes and say so. Figure 2C shows the guarantee from zero. Figure 3D adds alignment by radius. `figure_data.json` does not contain these values and `src/figure_data.py` is frozen, so the drawing code reads them from `experiment_summary.csv` of the same export and checks that the coverage values match. The code identity of the run is unchanged.

**Second figure change, 26 December 2026.** Titles no longer say "Live Gemini", and the labels say "advice score" and "number of stations". The text is larger. `final/results/` was replaced by the export of a new replay. Its summary table, iteration table and `figure_data.json` are byte-identical to the first one.

**Third figure change, 26 December 2026.** `fig4_maps.png` was added for the report. It shows the same sites as the maps in `fig4_spatial_and_district_comparison.png`. `final/results/` again comes from a new replay with the same tables and `figure_data.json`.

**Example run in the report and slides.** LEG-Verbal, 15 stations, 15 km, α = 0, replicate 1, execution `d6e48cf5e36a`. District counts, scores, coverage and the quoted feedback were read from the run journal. It is one run and does not show a cause.

**Separate recalculation.** A temporary script that imports no project code recalculated coverage, advice score, Gini and district counts for 645 plans in the raw log: 105 final plans and 540 plans from the LEG iterations. It then recalculated the means and standard deviations of these measures in all 34 summary rows. Coverage and advice score matched exactly, and Gini within 1e-16. The script was written by Claude Code, so it does not replace a check by the students.

**Extra offline analysis, added after the run.** [`scripts/best_alignment.py`](../../scripts/best_alignment.py) checks every division of the stations among districts. The highest possible advice scores are 0.9051, 0.9720 and 0.9787 for 10, 15 and 20 stations. It ignores coverage.

**The 10-station result, added after the run on 26 December 2026.** The same script now also covers LEG with 10 stations, 15 km, α = 0.5 and β = 1. Five picks are protected there. With β = 1 a protected pick must have the highest gain. The script reads the first five sites from the Greedy row in `final/results/` and checks that each one is the only best site:

| Pick | Site | District | Gain | Next best gain |
|---:|---|---|---:|---:|
| 1 | Ganne Tiqwa | Center | 3,248,551 | 3,234,752 |
| 2 | Ma'ale HaHamisha | Jerusalem | 1,762,552 | 1,760,914 |
| 3 | Basmat Tab'un | North | 1,068,652 | 1,023,490 |
| 4 | Gan Yoshiyya | Center | 873,385 | 855,478 |
| 5 | Gedera | Center | 756,131 | 755,924 |

There are no ties, so no proposal can change these picks. With them fixed, the highest advice score over the 462 divisions of the other five stations is 0.8614476. Exact-ILP has 0.8918. ChatGPT found the same values, as reported by Adham. A separate temporary script confirmed in the raw run: all 50 rounds start with these five sites, Center got 3 stations in all 50, and 26 repaired proposals asked for only 2 in Center. In the other 24 rounds the plan had the same district counts as the repaired proposal. This explanation covers only this setting.

**How other numbers in the report were found.** A temporary read-only script, not in the repository, read the run journal:

- 72 of 80 final verbal runs have different district counts after iterations 4 and 5. The same 72 have different sites. For the quantitative runs it is 3 of 10.
- Iteration 1 share of the final mean gain in advice score: 85% to 152% in eight configurations, 0% with 20 stations.
- At 25 km, swapping one site at a time found more than 400 plans with the best coverage of 10,954,116 residents, with scores from 0.6245 to 0.6812. In the other four settings the same search found no second plan. This is not a proof that none exists.
- Equity-ILP against Exact-ILP, change in district coverage in percentage points:

| Setting | North | South | Judea & Samaria |
|---|---:|---:|---:|
| 10 stations, 15 km | +0.9 | 0.0 | 0.0 |
| 15 stations, 15 km | +0.8 | +4.7 | −19.9 |
| 20 stations, 15 km | +2.1 | −0.45 | −3.8 |
| 15 stations, 8 km | +10.2 | +8.5 | −26.0 |
| 15 stations, 25 km | 0.0 | 0.0 | 0.0 |

**Limits.** No significance tests. One model, one advice set, one country. Replay needs the same computer environment.
