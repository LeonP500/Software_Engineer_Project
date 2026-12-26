# LEG-Israel: handoff

**26 December 2026.** For Leon, Adham, their AI tools and new readers. Status: [PROJECT_STATUS.md](../PROJECT_STATUS.md). AI rules: [AGENTS.md](../AGENTS.md).

## The project and its results

The program chooses where to place emergency medical stations in Israel, as if none existed. It uses 1,219 localities with 10,963,973 registered residents. LEG, the method of our paper, combines a greedy algorithm with a language model that reads ten advice sentences. We compare LEG with verbal and with quantitative feedback to Greedy, Exact-ILP (best coverage) and Equity-ILP (more weight to older residents and the North and South).

In our experiment:

- **15 stations, 15 km:** LEG-Verbal (α = 0.5) had an average advice score of 0.956, and Greedy had 0.892. LEG covered 94.15% of residents, and Greedy 95.12%. Exact-ILP covered 95.97% with a score of 0.905.
- **10 stations:** LEG-Verbal (α = 0.5) was worse than Exact-ILP on both goals. With α = 0.5 and β = 1, five protected picks are always the same here. With them, no proposal can score above 0.861, and Exact-ILP has 0.892. Only this version was tested with 10 and 20 stations and other radii.
- **α:** we saw no steady trend across the values we tested. The coverage guarantee held in all 90 LEG runs.

The advice is our own scenario, not official policy. We tested one country, one model and one set of advice. The data leaves out 5.6% of the South's registered residents.

## What was wrong in the first version, and what changed

| Problem | Change |
|---|---|
| 218 population records (6.19% of the people in the source table) were missing, and some places shared the same coordinates | New fixed dataset with official 2024 places and 98.76% of the residents |
| One step of the greedy algorithm used a wrong threshold, and the paper's Table 1 was not really reproduced | Algorithm corrected. The small example now gives gains 10, 4 and 3 |
| The five methods were not compared under the same rules | Same input and rules, separate checker |
| Saved files did not prove ten separate model runs per setting, and a new run could overwrite old results | New live run with saved replies and seeds, in its own folder |
| Some claims in the report and slides were not supported | Both written again from the new results |

Details: [baseline audit](quality-audit/BASELINE_AUDIT.md).

**History, not results of this project:** the old `results/`, the old outline `docs/presentation_outline.md`, the old report `docs/LEG_Israel_Project_Report.pdf`, the old slides `docs/LEG_Israel_Presentation_HE.pptx`, and the old example ZIP `LEG_Israel_Submission_Leon_Adham(דוגמא לזיפ מוכן).zip`. Do not use their numbers.

## Key decisions

| Decision | Reason |
|---|---|
| $0 budget | Set by Adham. Paying for more requests was considered and rejected |
| One account, one model (`gemini-3.5-flash-lite`) | Same conditions for all runs. Two accounts were rejected because of [Google's API terms](https://developers.google.com/terms), section 2(d): users must not try to get around API limits |
| 450 requests a day | Our account showed a free limit of 500 a day, so the run took two days |
| A saved seed per run | The lecturer asks for saved seeds. A seed does not guarantee the same reply |
| Up to 6 tries per request | A short server error should not end a run. This solved all 35 server errors |
| Up to 3 replacements | Per setting, only for failed runs, never because of a score. Two were needed |
| All model replies saved | Results can be checked and rebuilt without new requests |
| Run order | Run 1 of every setting, then run 2. A change between days affects all alike |

Details: [decisions](quality-audit/S5B_DECISIONS.md) and [protocol](quality-audit/S5B_PROTOCOL.md).

## Who did what

From the [update log](../PROJECT_STATUS.md#update-log). The chat supervisor suggested the contributions in the report. The students decide.

| Step | Who |
|---|---|
| First version, 22 December | Leon, with Antigravity / Gemini (reported by Leon) |
| Audit, new data, algorithms, checks (S0–S5A) | Codex and ChatGPT |
| Protocol approval, pilot and final run | Adham |
| Protocol code, figures, report, slides, README, ZIP | Claude Code |
| Reviews of code, pilot, raw run, report and slides | Chat supervisor (Claude), ChatGPT and Codex B. AI checks, not human ones |
| Second review of `f4acd71` | Codex B and Claude Code. Findings checked by the chat supervisor and ChatGPT. AI checks, not human ones |
| 242 tests and small example at `6ff97b4` | Adham. Not a code review |

**No human code review has been done yet. Leon has not yet reviewed the changes.**

## What remains

The owners are a proposal. Steps 1 to 6 should be ready by **2 January 2027**, our own target.

| # | Step | Owner |
|---|---|---|
| 1 | Review the changes, the final results, the report draft and the slides | Leon |
| 2 | Decide with Adham on the privacy question in the repository | Leon |
| 3 | Review the live code line by line | Adham |
| 4 | Compare 28 pilot and 891 final requests with the count in AI Studio | Adham |
| 5 | Check the small example by hand. Replace the six `[TO CONFIRM]` markers in the report and the two in the questions together with Leon, build the final PDF | Adham |
| 6 | Organize a rehearsal with a clock, 4 minutes each | Leon |
| 7 | Build and check the final ZIP, submit by **6 January 2027** | Adham |

Presentations are on **7 and 10 January 2027**. Our day is not confirmed.

**Final audit:** findings F01 to F12, the second round and what is open are in [S8_AUDIT_CORRECTIONS.md](quality-audit/S8_AUDIT_CORRECTIONS.md). **Trial ZIP:** the latest one is in [S7_TRIAL_ZIP.md](quality-audit/S7_TRIAL_ZIP.md). Only `final/report.pdf` is missing.

## How to check it

```bash
git clone https://github.com/LeonP500/Software_Engineer_Project.git
cd Software_Engineer_Project
git switch work/adham-quality-audit
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q                  # 301 passed
python scripts/run_toy_example.py    # gains 10, 4, 3
```

**The two checks of the results** need the raw run, which is not on GitHub. Get `leg-final-run.tar.gz` from Adham privately, compare its SHA-256 and extract it:

```bash
sha256sum leg-final-run.tar.gz    # d044bbc8854fe7bf2a5d2db9e8d07a3dfdbc9f7463690af61d6f9e8a17ebfa1f
mkdir -p runs/live && tar xzf leg-final-run.tar.gz -C runs/live
python scripts/verify_results.py    # ALL 13 CHECKS PASSED, also on Windows
python scripts/run_experiments.py --mode replay --source runs/live/2a9697594dc747149f4f0c36a9dd9e68
```

The first check is portable. It also compares all 11 files in `final/results/` with fixed fingerprints. The replay is strict and can stop on another computer. The [README](../README.md) explains both.

## What must not change

- `src/`, except `src/visualization.py`. Also `scripts/run_experiments.py`, `data/` and `final/results/`. Changes to the run code or data block the replay.
- The branch `main` and the old `results/`. Never put `runs/`, keys or ID numbers on GitHub.
- No new live requests. The final run is finished, and nobody has approved another one.

## Where things are

| Content | Place |
|---|---|
| Report text and draft PDF | [report_draft.md](report_draft.md), [report_draft.pdf](report_draft.pdf) |
| Slides, likely questions | [presentation.pptx](../final/presentation.pptx), [presentation_qa_he.md](presentation_qa_he.md) |
| Final tables, settings, figures, map | [final/results/](../final/results/) |
| Data and advice | [data/frozen/s1-2024-v1/](../data/frozen/s1-2024-v1/), [expert_advice_v2.json](../data/advice/expert_advice_v2.json) |
| Program, commands, tests | [src/](../src/), [scripts/](../scripts/), [tests/](../tests/) |
| Lecturer's requirements, one by one | [REQUIREMENTS_MATRIX.md](quality-audit/REQUIREMENTS_MATRIX.md) |
