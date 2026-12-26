# LEG-Israel: Placing Emergency Medical Stations with Optimization and Expert Advice

**Team:** Leon Pasternak and Adham Hamoudy

**Course:** Software Engineering, Semester A, 2026–2027

**Paper:** Y. Trabelsi, G. Xiong, F. Getnet, S. Verguet and M. Tambe, "Health Facility Location in Ethiopia: Leveraging LLMs to Integrate Expert Knowledge into Algorithmic Planning", AAMAS 2026. https://doi.org/10.65109/AIFQ1928

## What the project does

The program chooses where to place a fixed number of emergency medical stations in Israel, as if no stations existed. It uses 1,219 localities with 10,963,973 registered residents. It has two goals: to cover as many residents as possible, and to follow ten advice sentences written in plain language.

We adapted LEG, the method from the paper. A language model reads the advice and suggests how many stations each district should get. An algorithm then chooses the exact places. We compare five methods:

| Method | What it does |
|---|---|
| Exact-ILP | Finds the best possible coverage with a solver |
| Greedy | Adds the best station one at a time |
| Equity-ILP | Gives more weight to older residents and to the North and South |
| LEG-Verbal | LEG with written feedback |
| LEG-Quantitative | LEG with numeric feedback |

The plans are a study, not a recommendation for real stations. Distances are straight lines, and the advice is a scenario written for this project.

## Requirements

- **Linux, or Windows with WSL.** The experiment program does not run directly on Windows.
- **Python 3.12.** We used Python 3.12.3 on Ubuntu 24.04 under WSL.
- **Exact package versions** are in `requirements.txt`. The main ones are NumPy 2.5.5, SciPy 1.18.1 (with the HiGHS solver), pandas 3.1.2, Matplotlib 3.11.2, Folium 1.0.0, google-genai 3.12.0 and pytest 9.2.0.

## Installation

Run all commands from the project folder.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

No key is needed for anything except the live experiments.

## Small example

```bash
python scripts/run_toy_example.py
```

It takes a few seconds and prints two small examples with results that can be checked by hand. The first follows Table 1 of the paper. The output should include these lines, and nothing is saved:

```text
Table 1 (constructed disjoint instance) -> gains=[10.0, 4.0, 3.0], cumulative=[10.0, 14.0, 17.0]
ALL HAND-VERIFIED TOY CHECKS PASSED SUCCESSFULLY!
```

## Tests

```bash
python -m pytest -q
```

Expected result: `301 passed`, in about one minute. The tests use no internet and no key.

## Check the saved results

```bash
python scripts/verify_results.py
```

This check works on other computers too, where the strict replay below can stop. It needs only Python, no packages and no internet, and it changes nothing. It does not use the code in `src/`. In a few seconds it checks the raw run and calculates all saved plans again. Then it compares them with the tables and `figure_data.json` in `final/results/`. Last, it compares all 11 files there, also the pictures and the map, with the fixed SHA-256 values of the reviewed results. The output should include these lines:

```text
PASS  Runs: 107 runs in the planned order: 15 without a model, 90 valid and 2 failed LEG runs, 2 replacements
PASS  Requests and replies: 891 requests with the planned seeds, 856 saved replies match their digests, 35 server errors were repeated
PASS  Plans: 645 plans calculated again: sites, districts, coverage, advice score, Gini
ALL 13 CHECKS PASSED
```

At the end it lists what it does not check, for example solving the ILPs again. If the raw run is missing, it prints `MISSING` and does not count as passed. It passed with Python 3.12 on Ubuntu 24.04 under WSL and on Windows 11, and with Python 3.13 on another Linux system. It is written to work on macOS too, but we did not test that. On Windows, the command can be `py` instead of `python`. Numbers may differ by at most one billionth because of rounding.

## Replay the saved experiments offline

The final run is in the submission ZIP, but not in the public repository.

```bash
python scripts/run_experiments.py --mode replay --source runs/live/2a9697594dc747149f4f0c36a9dd9e68
```

The replay sends no requests. It reads the saved model replies, checks every plan again, and writes new tables, figures and a map to a new folder in `runs/replay/`. The command prints the folder name.

At the end, these two lines are expected:

```text
All validations passed: False (failures: 2)
Failed repetitions, all disclosed: 0 technical, 2 model, 0 other
```

`False` does not mean that the replay failed. Two LEG runs got a malformed model reply, and we keep these failed attempts in the records. Two planned replacement runs took their place, and all 105 plans used in the results pass.

Replay is strict: the code, data, Python and package versions, and operating system must be the same as in the original run. On another computer it can stop with `Mismatched run identity`. The saved results can still be read there, and this command draws the figures again from the saved numbers:

```bash
python -c "import json, pathlib; from src.visualization import draw_all; p = pathlib.Path('redrawn'); p.mkdir(); r = pathlib.Path('final/results'); draw_all(json.load(open(r/'figure_data.json')), p, r/'experiment_summary.csv')"
```

## Highest possible advice score

```bash
python scripts/best_alignment.py
```

This is an extra offline analysis, added after the final run. In a few seconds it checks every way to divide 10, 15 or 20 stations among the districts and prints the highest possible advice score: 0.9051, 0.9720 and 0.9787. These values ignore coverage and protected picks.

It then explains the result with 10 stations, a 15 km radius, α = 0.5 and β = 1. There the first five picks are protected. The program reads them from the Greedy plan in `final/results/` and checks that each one is the only best site, without a tie. So no proposal of the language model can change them. With these five sites fixed, the highest possible advice score is 0.8614. It saves nothing.

## Try the whole program without a key

This short run uses fixed replies instead of a language model. It tests the program and is not an experiment result.

```bash
python scripts/run_experiments.py --mode scripted --profile rehearsal --runs 2 --iterations 1
```

It prints `Offline rehearsal only. No publication figures.` and saves its tables in `runs/scripted/`.

## Run the experiments live

A live run needs a Gemini API key with access to `gemini-3.5-flash-lite`. The full run needs 850 requests, plus retries. With the limit of 450 requests a day, it takes at least two days. Check the price and the limits of your account first.

Type the key into the terminal. Do not save it in a file.

```bash
read -rs GEMINI_API_KEY && export GEMINI_API_KEY
```

First, check the settings. With `--dry-run`, nothing is sent and no key is needed.

```bash
python scripts/run_experiments.py --mode live --profile full --dry-run \
  --model gemini-3.5-flash-lite --authorization-id MY_RUN_1 --dispatch-limit 1300 \
  --daily-limit 450 --failure-limit 10 --timeout-ms 60000 --max-output-tokens 4096
```

To start the run, use the same command with `--authorize-live` instead of `--dry-run`. Choose a new `--authorization-id` for every new run. To continue on the next day, repeat the command and add `--source runs/live/RUN_ID`. The random seeds are fixed in the code and saved with the results. New model replies can still differ from ours.

## Output

| Place | Content |
|---|---|
| `final/report.pdf` | The report in English, 10 pages |
| `final/presentation.pptx` | Hebrew slides with speaker notes |
| `final/results/` | Tables, settings, five figures and an interactive map of the final run |
| `final/results/israel_allocation_map.html` | The interactive map. It does not work properly without internet |
| `final/results/fig4_maps.png` | The map as an image, for use without internet |
| `runs/live/2a9697594dc747149f4f0c36a9dd9e68/` | Evidence of the final run: every request, model reply, seed and plan. Only in the ZIP |
| `runs/` | Every new run gets its own folder here |

The `final/` files and the run evidence are included in the submission ZIP. In a result folder, `experiment_runs_raw.csv` has one row per run, `experiment_summary.csv` has means and standard deviations, `experiment_iterations.csv` has the LEG steps, and `experiment_config.json` has the settings.

**Old files.** `results/`, `data/israel_localities.csv` and `data/expert_advice.json` belong to an earlier experiment on an older dataset. So do `scripts/build_report_pdf.py` and `scripts/build_presentation_he.py`. They are kept because tests use them. They are not results of this project.

## Project structure

![Components](docs/component_diagram.png)

| Folder | Content |
|---|---|
| `src/` | Data loader, solvers, language-model client, evaluator, validator, experiment runner and figures |
| `scripts/` | Commands for the example, the experiments, the data and the ZIP |
| `tests/` | Automatic tests |
| `data/frozen/s1-2024-v1/` | The dataset, with its sources in `source_manifest.json` |
| `data/advice/expert_advice_v2.json` | The ten advice sentences and their scoring rules |
| `data/raw/`, `data/staging/` | Source files and steps used to build the dataset |
| `docs/quality-audit/` | Notes on the data ([S1_FROZEN.md](docs/quality-audit/S1_FROZEN.md)) and the algorithms ([S2_ALGORITHMS.md](docs/quality-audit/S2_ALGORITHMS.md)) |

**Data sources:** the population and age register of the Population and Immigration Authority (data.gov.il), and the 2024 locality files of the Central Bureau of Statistics. The date of the population data is unknown, and it is not an official population estimate. The CBS files are unchanged copies under the [CBS license](https://www.cbs.gov.il/en/Pages/Enduser-license.aspx). The links, resource IDs and access dates are in `data/frozen/s1-2024-v1/source_manifest.json`. `data/raw/geonames_IL.zip` is from GeoNames ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).

## Build the report and the slides

```bash
python scripts/build_report.py
python scripts/build_presentation.py
```

The first command works only in the project repository, because the text of the report, `docs/report_draft.md`, is not in the submission ZIP. It writes `docs/report_draft.pdf`. With `--final` it writes `final/report.pdf`, but only when no `[TO CONFIRM]` is left in the text. Until then the repository has only the draft. The second command writes `final/presentation.pptx` with the numbers from `final/results/`. It replaces the file, so save changes made in PowerPoint under another name.

## Build the submission ZIP

```bash
python scripts/build_submission_zip.py --check
```

This lists what is missing or wrong for the submission. Without `--check`, the script builds the ZIP and prints the SHA-256 of the report, the slides and the ZIP. It stops if `scripts/verify_results.py` does not pass, or if a project file is not committed in Git or was changed. It works only in the project repository, on the computer with the original final run, and not inside the extracted ZIP.
