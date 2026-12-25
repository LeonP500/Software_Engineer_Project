# LEG-Israel: LLM-Enhanced Guided Greedy Emergency Facility Location

**Course:** Software Engineering (7030910), Semester A, 2026–2027  
**Reference Paper:** Y. Trabelsi, G. Xiong, F. Getnet, S. Verguet, and M. Tambe, *"Health Facility Location in Ethiopia: Leveraging LLMs to Integrate Expert Knowledge into Algorithmic Planning"*, AAMAS 2026 (`AIFQ1928`).  
**Team Members:** Leon Pasternak (314789348), Adham Hamoudy (214225187)

---

## Current development status — start here

- [PROJECT_STATUS.md](PROJECT_STATUS.md): shared handoff for Leon and Adham, completed fixes, reasons, evidence, blockers and remaining work.
- [Correction plan](docs/quality-audit/CORRECTION_PLAN.md) and [requirements matrix](docs/quality-audit/REQUIREMENTS_MATRIX.md): acceptance criteria and current requirement dispositions.
- [AGENTS.md](AGENTS.md): mandatory verification and documentation workflow for every task.
- [CLAUDE.md](CLAUDE.md): Claude Code handoff, importing the same shared rules; no separate scientific plan.

The corrected implementation has passed offline preflight, including the [S5B live protocol](docs/quality-audit/S5B_PROTOCOL.md); the final experiment results and course submission are **not ready**. Historical outputs are not final evidence. Budget is $0; no external requests without verified free access and explicit authorization.

---

## 1. Project Overview

This project adapts LEG to hypothetical greenfield emergency facility placement in Israel. Corrected experiments use the [frozen S1 benchmark](docs/quality-audit/S1_FROZEN.md) with **1,219 localities and 10,963,973 registered population weight**. The statistical locality definition is from 2024. The demographic reference date remains uncertain. Historical runs used 1,082 localities and a different feasible set for Equity-ILP.

The corrected comparison uses five methods on the same feasible set.
1. **Exact-ILP (`HiGHS MILP`)** — computes the exact Maximum Coverage optimum $\text{OPT}_b$.
2. **Greedy** — classical Nemhauser et al. (1978) monotone submodular $(1-1/e)$-approximation.
3. **Equity-ILP** — weighted coverage with total elderly weight 3× and a 2× multiplier in North and South. A mandatory district minimum is a separate optional policy.
4. **LEG-Verbal** — Algorithm 1 & Algorithm 2 (`GuidedGreedy`) with iterative natural-language verbal reflection and prompt optimization.
5. **LEG-Quantitative** — ablation variant using numeric feedback only (Section 5.2 of the paper).

---

## 2. Project Structure

```text
├── data/
│   ├── raw/                             # Raw cached JSON/ZIP downloads from data.gov.il & GeoNames
│   ├── frozen/s1-2024-v1/               # Corrected input, manifest and population ledger
│   ├── israel_localities.csv            # Historical replay input only
│   ├── advice/expert_advice_v2.json     # Advice for corrected runs. Only the A7 text differs
│   └── expert_advice.json               # Original 10 advice sentences + scoring rules, kept for replay
├── src/
│   ├── models.py                        # Core data classes (Locality, AdviceItem, ProblemInstance, AllocationResult)
│   ├── data_loader.py                   # CSV/JSON loader + Haversine distance & coverage set builder
│   ├── evaluator.py                     # Coverage f(S), Alignment g_eval(S), Equity Gini, Theorem 4.1 bound
│   ├── validator.py                     # Hard constraint & theoretical guarantee verification
│   ├── experiments.py                   # 3-variable benchmark harness (10 stochastic replicate IDs, CSV/JSON export)
│   ├── figure_data.py                   # Selected runs, statistics and labels shown in the figures
│   ├── visualization.py                 # Drawing only: figures (PNG) + interactive Folium map (HTML)
│   └── solvers/
│       ├── greedy.py                    # Classic Greedy & GuidedGreedy (Algorithm 2)
│       ├── ilp.py                       # Exact Maximum Coverage ILP & Equity-Weighted ILP (SciPy HiGHS)
│       ├── llm_client.py                # Google Gemini API client (google-genai) + seeded offline simulator
│       └── leg.py                       # Full LEG iterative loop (Algorithm 1: Verbal & Quantitative modes)
├── scripts/
│   ├── download_israel_data.py          # Reproducible real-data downloader (data.gov.il + GeoNames)
│   ├── run_toy_example.py               # Small hand-verified example (expected output & assertions)
│   ├── run_experiments.py               # Full benchmark runner + figure & interactive map generator
│   ├── generate_architecture_diagram.py # Generates docs/component_diagram.png
│   └── build_report_pdf.py              # Builds the consolidated English PDF report (<=10 pages)
├── tests/                               # Pytest suite (toy checks, Table 1 reproduction, constraints, edge cases)
├── results/                             # Preserved historical artifacts
├── runs/                                # Local S4 run directories, excluded from Git
├── docs/                                # Component diagram, English PDF report, and presentation outline
├── requirements.txt                     # Exact pinned Python dependencies
└── .env.example                         # Gemini API key configuration template
```

---

## 3. Environment & Installation

- **Verified environment:** Python 3.12.3 on WSL Ubuntu 24.04 with the pinned dependencies. The corrected run store uses POSIX `fcntl` locking; native Windows execution of the full corrected protocol has not been verified. Use WSL/Linux for reproduction.
- **Key dependencies:** `numpy`, `scipy`, `pandas`, `matplotlib`, `folium`, `requests`, `pytest`, `google-genai`, `python-dotenv`, `fpdf2` (exact versions in `requirements.txt`).

```bash
# 1. Create and activate virtual environment
python3.12 -m venv .venv
source .venv/bin/activate

# 2. Install pinned dependencies
python -m pip install -r requirements.txt
python -m pip check

# Offline use needs no credentials.
```

---

## 4. Commands to Run & Reproduce

### A. Inputs

Corrected runs verify `data/frozen/s1-2024-v1/localities.csv` and its 1,219-site coverage graph. The older `data/israel_localities.csv` and `results/` are historical evidence. Keep both unchanged.

### B. Run Small Hand-Verified Toy Example
```bash
PYTHON_DOTENV_DISABLED=1 python scripts/run_toy_example.py
```
The [constructed Table 1 instance](docs/quality-audit/S2_ALGORITHMS.md) yields gains **10, 4, 3** and cumulative coverage **10, 14, 17**. The separate four-cell example checks Exact-ILP and Greedy (170), three GuidedGreedy cases (110, 170, 110) and simulated LEG-Verbal (110). The command exits unsuccessfully on a failed check.

### C. Run Automated Validation & Edge-Case Tests
```bash
PYTHON_DOTENV_DISABLED=1 python -m pytest -v
```
The offline suite checks geographic reconstruction, hand-calculated examples, small-set enumeration for Theorem 4.1, scripted LEG prompts and feedback, advice scores, constraints and edge cases.

### D. Isolated offline execution

With the virtual environment active, run these from the project root.

```sh
python scripts/run_experiments.py
python scripts/run_experiments.py --mode simulation --dry-run
python scripts/run_experiments.py --mode scripted --profile rehearsal --runs 2 --iterations 1 --workers 2
python scripts/run_experiments.py --mode replay --source runs/scripted/RUN_ID
```

The default reconciles the archived final metrics without verifying historical provider activity or optimality. Replace `RUN_ID` with the printed directory name. Corrected runs create separate directories under `runs/`. For resume, repeat the original mode and options with `--source` pointing to that run. Replay never creates a provider client. The offline simulator and scripted fixtures produce distinct evidence labels. The historical report and slide templates contain fixed live claims and reject incompatible evidence.

Live use is currently on hold. It requires verified free-tier access within the $0 ceiling, explicit authorization for the model and dispatch allowance, and a privately configured environment credential. No credential is needed for offline work. See [S4 reproducibility](docs/quality-audit/S4_REPRODUCIBILITY.md) for the execution contract. The [S5B protocol](docs/quality-audit/S5B_PROTOCOL.md) replaces its rules for live retries, failures, saved reply text and interrupted runs.
