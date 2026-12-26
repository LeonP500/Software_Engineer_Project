# S7 · Trial submission ZIP · 26 December 2026

**This is a trial, not the submission.** Performed offline by Claude Code (Claude Opus 5.6) at Adham's request. Human review is pending. The ZIP was built outside the repository with the real builder functions. Only `final/report.pdf` was replaced by the draft report, which still has open `[TO CONFIRM]` markers: five in the first two trials, six in the third.

## Third trial, after the second round of corrections

Built from commit `4aed0c5`, 316 files, 5.3 MB, SHA-256 `c0c562a355d26fa8af8be596a52804fa52c04415e677e37555250b6e0606094d`. The checks ran in a clean folder with a space in its name and without `.git`, with the project environment. The network was not blocked in this trial.

| Check | Result |
|---|---|
| Full test suite, in five parallel parts | PASS, 301 of 301 |
| Full test suite in the repository at the same commit | PASS, 301 of 301 |
| Small example | PASS, gains 10, 4 and 3 |
| Portable check, also without Git on the path | PASS, 13 of 13 checks |
| Strict replay | PASS. Summary, iterations, figure data and the five pictures are identical to `final/results/`. The raw table, settings and map differ, as the README explains |
| Best advice score | PASS, 0.9051, 0.9720 and 0.9787, and 0.8614 with the five protected picks |
| Keys, `.env` files, personal paths | None found by the builder |
| Windows, macOS, fresh installation, redraw command, scripted run, live dry run | NOT RUN in this trial |

The builder still reports one missing file: `final/report.pdf`.

## Second trial, after the audit corrections

Built from commit `64351af` in the same way, 316 files, 5.3 MB, SHA-256 `6b29ad7b37c60fbb58e7ee360620ae3d958da2b932e32a9b4339b4549f761d18`. It adds `scripts/verify_results.py`, `tests/test_verify_results.py` and `tests/test_submission_zip.py`. The check was done in a clean folder with a space in its name, with the separately installed environment and without network.

| Check | Result |
|---|---|
| Full test suite | PASS, 275 of 275 |
| Small example | PASS, gains 10, 4 and 3 |
| Portable check, WSL | PASS, 12 of 12 checks |
| Portable check, Windows 11 with Python 3.12.14 | PASS, 12 of 12 checks, and no file changed. Without the raw run it reports `MISSING` and exit code 2 |
| Strict replay | PASS. Summary, iterations and figure data are identical to `final/results/` |
| Keys, `.env` files, personal paths | None found by the builder |
| Redraw, best advice score, scripted run, live dry run, slides | PASS. The dry run sent nothing |
| macOS | NOT RUN |

The builder still reports one missing file: `final/report.pdf`. The sections from "First trial" on describe the first trial.

## First trial, at commit `3c5ee01`

| Check | Result |
|---|---|
| Installation from the README in a new, separate environment | PASS. `pip check` is clean and the packages equal the project environment. |
| Full test suite in the extracted folder with that environment, without network | PASS, 242 of 242 |
| Full test suite in the repository | PASS, 242 of 242 |
| Small example | PASS, gains 10, 4 and 3 |
| README commands in the extracted folder: replay, redraw, best advice score, scripted run, live dry run, slides | PASS. The dry run sent nothing. |
| Replay from the extracted folder, without network | PASS. Summary, iterations and figure data are identical to `final/results/`. Same computer and operating system. |
| Commands that work only in the repository | `build_report.py` and `build_submission_zip.py --check`. The README says so. |
| Keys, `.env` files, personal paths | None found, also inside nested ZIP files and the slides |
| ID numbers | None found. Other 9-digit numbers are parts of hashes, map scales, font tables or invented test values. |
| Live requests | NOT RUN, on purpose |
| Another computer or operating system | NOT RUN |

The text in the PDF is stored as glyph numbers, so the scan for ID numbers used its source, `docs/report_draft.md`. The official CBS file inside `S1_CBS_REVIEW.zip` contains two work e-mail addresses of CBS staff.

## Comparison with page 1 of the lecturer's instructions

| Requirement | In the ZIP | Result |
|---|---|---|
| One ZIP with all material | One file, 5.2 MB | PASS for the trial |
| One PDF, at most 10 pages, sections at most 1, 3, 4 and 2 | `final/report.pdf`, 10 pages, 1/3/4/2 | PARTIAL. It is the draft. |
| Code of the methods | `src/` | PASS |
| Tests | `tests/`, 242 tests | PASS |
| Scripts for graphs and tables | `src/visualization.py`, `scripts/run_experiments.py --mode replay`, the redraw command, `scripts/generate_architecture_diagram.py` | PASS |
| Input data, or how to get it | `data/frozen/`, `data/advice/`, sources in `data/raw/`, `data/staging/` and `S1_CBS_REVIEW.zip` | PASS. Reuse terms of the age table are still uncertain. |
| README: names, installation, dependencies and versions | `README.md`, `requirements.txt` | PASS |
| README: command for a small example and for the experiments, expected output and where it is saved | `README.md` | PASS |
| Experiment results | `final/results/`, 5 data files, 5 figures and a map | PASS |
| Run parameters | `final/results/experiment_config.json`, columns in `experiment_runs_raw.csv`, run `manifest.json` | PASS |
| Random seeds | `rng_seed` in `experiment_runs_raw.csv`, filled in all LEG rows, and every request in `journal.jsonl` | PASS |
| Presentation | `final/presentation.pptx`, 9 slides with notes | PASS. Human review pending. |

## What blocks the final ZIP

The builder reports one missing file: `final/report.pdf`. It can be written only when both students have replaced all `[TO CONFIRM]` markers, six since the third trial. Outside the builder, the human review of report, slides and code is open.

## All files

Sizes in bytes, uncompressed. The final ZIP will not have `TRIAL_NOT_FOR_SUBMISSION.txt`.

| File | Size |
|---|---:|
| `README.md` | 8,357 |
| `data/advice/expert_advice_v2.json` | 4,245 |
| `data/expert_advice.json` | 4,239 |
| `data/frozen/s1-2024-v1/district_totals.csv` | 1,896 |
| `data/frozen/s1-2024-v1/localities.csv` | 99,168 |
| `data/frozen/s1-2024-v1/manifest.json` | 1,597 |
| `data/frozen/s1-2024-v1/population_ledger.csv` | 233,311 |
| `data/frozen/s1-2024-v1/source_manifest.json` | 13,025 |
| `data/israel_localities.csv` | 81,682 |
| `data/raw/geonames_IL.zip` | 585,540 |
| `data/raw/localities.json` | 458,126 |
| `data/raw/population_by_age.json` | 647,524 |
| `data/staging/s1/review/alias_evidence.csv` | 203,959 |
| `data/staging/s1/review/distribution.svg` | 172,238 |
| `data/staging/s1/review/district_totals.csv` | 2,525 |
| `data/staging/s1/review/localities.csv` | 100,169 |
| `data/staging/s1/review/manifest.json` | 1,052 |
| `data/staging/s1/review/population_ledger.csv` | 215,638 |
| `data/staging/s1/sources/cbs_points.csv` | 178,330 |
| `data/staging/s1/sources/manifest.json` | 4,828 |
| `docs/component_diagram.png` | 154,657 |
| `docs/quality-audit/S1_CBS_REVIEW.zip` | 1,439,554 |
| `docs/quality-audit/S1_EVIDENCE_CLOSURE.md` | 14,959 |
| `docs/quality-audit/S1_FROZEN.md` | 6,073 |
| `docs/quality-audit/S1_GEOGRAPHY.md` | 16,072 |
| `docs/quality-audit/S2_ALGORITHMS.md` | 15,814 |
| `docs/quality-audit/S5_PREFLIGHT.json` | 17,143 |
| `docs/quality-audit/S5_PREFLIGHT_V2.json` | 22,316 |
| `final/presentation.pptx` | 140,793 |
| `final/report.pdf` | 633,984 |
| `final/results/experiment_config.json` | 5,357 |
| `final/results/experiment_iterations.csv` | 17,590 |
| `final/results/experiment_runs_raw.csv` | 116,444 |
| `final/results/experiment_summary.csv` | 10,408 |
| `final/results/fig1_verbal_vs_quantitative.png` | 150,848 |
| `final/results/fig2_alpha_tradeoff.png` | 114,202 |
| `final/results/fig3_budget_and_radius_comparison.png` | 250,394 |
| `final/results/fig4_maps.png` | 106,735 |
| `final/results/fig4_spatial_and_district_comparison.png` | 313,210 |
| `final/results/figure_data.json` | 280,445 |
| `final/results/israel_allocation_map.html` | 1,829,104 |
| `pytest.ini` | 42 |
| `requirements.txt` | 1,960 |
| `results/experiment_runs_raw.csv` | 49,045 |
| `runs/live/2a9697594dc747149f4f0c36a9dd9e68/journal.jsonl` | 1,997,848 |
| `runs/live/2a9697594dc747149f4f0c36a9dd9e68/manifest.json` | 4,192 |
| `scripts/best_alignment.py` | 3,143 |
| `scripts/build_presentation.py` | 31,559 |
| `scripts/build_presentation_he.py` | 39,792 |
| `scripts/build_report.py` | 14,835 |
| `scripts/build_report_pdf.py` | 28,498 |
| `scripts/build_submission_zip.py` | 11,582 |
| `scripts/download_israel_data.py` | 13,012 |
| `scripts/extract_cbs_points.py` | 4,287 |
| `scripts/freeze_geography.py` | 8,337 |
| `scripts/generate_architecture_diagram.py` | 3,674 |
| `scripts/preflight_s5.py` | 7,736 |
| `scripts/run_experiments.py` | 5,852 |
| `scripts/run_single_gemini_demo.py` | 1,570 |
| `scripts/run_toy_example.py` | 7,793 |
| `scripts/stage_geography.py` | 13,855 |
| `src/__init__.py` | 74 |
| `src/data_loader.py` | 4,300 |
| `src/dispatch.py` | 11,618 |
| `src/evaluator.py` | 8,843 |
| `src/experiment_protocol.py` | 21,570 |
| `src/experiments.py` | 33,578 |
| `src/figure_data.py` | 5,848 |
| `src/models.py` | 3,559 |
| `src/publication.py` | 1,844 |
| `src/run_store.py` | 10,250 |
| `src/solvers/__init__.py` | 59 |
| `src/solvers/greedy.py` | 8,288 |
| `src/solvers/ilp.py` | 8,358 |
| `src/solvers/leg.py` | 11,724 |
| `src/solvers/llm_client.py` | 22,207 |
| `src/validator.py` | 16,890 |
| `src/visualization.py` | 19,911 |
| `tests/test_advice_scores.py` | 3,688 |
| `tests/test_aggregation.py` | 7,358 |
| `tests/test_best_alignment.py` | 1,961 |
| `tests/test_certification.py` | 8,084 |
| `tests/test_constraints.py` | 2,675 |
| `tests/test_edge_cases.py` | 4,378 |
| `tests/test_figures.py` | 13,232 |
| `tests/test_frozen_geography.py` | 7,064 |
| `tests/test_geography.py` | 10,220 |
| `tests/test_guidance.py` | 7,081 |
| `tests/test_historical_metrics.py` | 1,463 |
| `tests/test_leg_protocol.py` | 7,985 |
| `tests/test_live_protocol.py` | 31,147 |
| `tests/test_preflight.py` | 12,126 |
| `tests/test_presentation.py` | 4,268 |
| `tests/test_report.py` | 2,567 |
| `tests/test_reproducibility.py` | 15,223 |
| `tests/test_toy_example.py` | 3,410 |
| `tests/test_validation.py` | 7,005 |
| `results/README.txt` | 208 |
| `TRIAL_NOT_FOR_SUBMISSION.txt` | 73 |
| `runs/live/2a9697594dc747149f4f0c36a9dd9e68/claims/` (107 files) | 27,339 |
| `runs/live/2a9697594dc747149f4f0c36a9dd9e68/receipts/` (107 files) | 7,062 |

313 files in total.
