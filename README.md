# LEG-Israel: LLM-Enhanced Guided Greedy Emergency Facility Location

**Course:** Software Engineering (7030910), Semester A, 2026–2027  
**Reference Paper:** Y. Trabelsi, G. Xiong, F. Getnet, S. Verguet, and M. Tambe, *"Health Facility Location in Ethiopia: Leveraging LLMs to Integrate Expert Knowledge into Algorithmic Planning"*, AAMAS 2026 (`AIFQ1928`).  
**Team Members:** Leon Pasternak (314789348), Adham Hamoudy (214225187)

---

## 1. Project Overview

This prototype implements the **LEG (Large language model and Extended Greedy)** framework and evaluates it on an **original, real-world Israeli public-health dataset**: placing emergency medical / MDA stations across **1,082 geocoded Israeli localities** (10,414,315 residents across all 7 administrative districts), combining official government demographic data (`data.gov.il`) with multi-stakeholder qualitative expert advice.

We compare five methods on identical inputs, constraints, and metrics:
1. **Exact-ILP (`HiGHS MILP`)** — computes the exact Maximum Coverage optimum $\text{OPT}_b$.
2. **Greedy** — classical Nemhauser et al. (1978) monotone submodular $(1-1/e)$-approximation.
3. **Equity-ILP** — classical multi-objective scalarized ILP (periphery & elderly 65+ weighting + universal district coverage constraint).
4. **LEG-Verbal** — Algorithm 1 & Algorithm 2 (`GuidedGreedy`) with iterative natural-language verbal reflection and prompt optimization.
5. **LEG-Quantitative** — ablation variant using numeric feedback only (Section 5.2 of the paper).

---

## 2. Project Structure

```text
├── data/
│   ├── raw/                             # Raw cached JSON/ZIP downloads from data.gov.il & GeoNames
│   ├── israel_localities.csv            # Cleaned real dataset (1,082 localities, 7 districts, age groups)
│   └── expert_advice.json               # 10 multi-stakeholder qualitative advice sentences + scoring rules
├── src/
│   ├── models.py                        # Core data classes (Locality, AdviceItem, ProblemInstance, AllocationResult)
│   ├── data_loader.py                   # CSV/JSON loader + Haversine distance & coverage set builder
│   ├── evaluator.py                     # Coverage f(S), Alignment g_eval(S), Equity Gini, Theorem 4.1 bound
│   ├── validator.py                     # Hard constraint & theoretical guarantee verification
│   ├── experiments.py                   # 3-variable benchmark harness (10 stochastic seeds, CSV/JSON export)
│   ├── visualization.py                 # Publication figures (PNG) + interactive Israel Folium map (HTML)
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
├── results/                             # Generated CSVs, JSON config, PNG figures, and interactive HTML map
├── docs/                                # Component diagram, English PDF report, and presentation outline
├── requirements.txt                     # Exact pinned Python dependencies
└── .env.example                         # Gemini API key configuration template
```

---

## 3. Environment & Installation

- **Tested with:** Python 3.14.4 on Windows (compatible with Python 3.10+)
- **Key dependencies:** `numpy`, `scipy`, `pandas`, `matplotlib`, `folium`, `requests`, `pytest`, `google-genai`, `python-dotenv`, `fpdf2` (exact versions in `requirements.txt`).

```powershell
# 1. Create and activate virtual environment
python -m venv .venv

# 2. Install pinned dependencies
.venv\Scripts\pip.exe install -r requirements.txt

# 3. (For live Gemini API runs) Copy .env.example to .env and paste your GEMINI_API_KEY
Copy-Item .env.example .env
```

---

## 4. Commands to Run & Reproduce

### A. Rebuild Real Israel Dataset (optional — `data/israel_localities.csv` is already included)
```powershell
# Re-download live from data.gov.il & GeoNames:
.venv\Scripts\python.exe scripts\download_israel_data.py

# Or rebuild offline from data/raw/ cache:
.venv\Scripts\python.exe scripts\download_israel_data.py --use-cache
```

### B. Run Small Hand-Verified Toy Example
```powershell
.venv\Scripts\python.exe scripts\run_toy_example.py
```
**Expected output:** Prints exact allocations for `Exact-ILP` ($f=170, g=0.50$), `Greedy` ($f=170, g=0.50$), `GuidedGreedy` at $(\alpha,\beta)\in\{(0,1),(0.5,1),(0.5,0.6)\}$, and `LEG-Verbal`, ending with `ALL HAND-VERIFIED TOY CHECKS PASSED SUCCESSFULLY!`.

### C. Run Automated Validation & Edge-Case Tests
```powershell
.venv\Scripts\pytest.exe -v
```
**Expected output:** `10 passed` covering toy verification, Paper Table 1 reproduction, real-dataset Theorem 4.1 checks, intentional violation detection, and 4 edge cases.

### D. Reproduce All Experiments, Charts & Interactive Map
```powershell
# Live Google Gemini API run (requires valid GEMINI_API_KEY in .env):
.venv\Scripts\python.exe scripts\run_experiments.py --llm gemini --model gemini-3.5-flash-lite --runs 10 --iterations 5

# Or fast offline seeded dry-run (no API key required; clearly tagged as simulated_offline):
.venv\Scripts\python.exe scripts\run_experiments.py --llm simulated --runs 10 --iterations 10
```
**Expected outputs saved in `results/`:**
- `results/experiment_runs_raw.csv` — every individual run, seed, metric, and validation flag.
- `results/experiment_iterations.csv` — per-iteration convergence trace (iterations 0–10).
- `results/experiment_summary.csv` — aggregated mean ± std summary table.
- `results/experiment_config.json` — exact run parameters, dataset metadata, and random seeds.
- `results/fig1_verbal_vs_quantitative.png` — convergence comparison (Verbal vs. Quantitative).
- `results/fig2_alpha_tradeoff.png` — $\alpha$ sweep with Exact-ILP OPT and Theorem 4.1 bound.
- `results/fig3_budget_and_radius_comparison.png` — Pareto trade-off, budget & radius sensitivity.
- `results/fig4_spatial_and_district_comparison.png` — Israel spatial placement + district bar chart.
- `results/israel_allocation_map.html` — interactive Folium map (open in any web browser).

### E. Regenerate Component Diagram & Consolidated PDF Report (<= 10 pages)
```powershell
.venv\Scripts\python.exe scripts\generate_architecture_diagram.py
.venv\Scripts\python.exe scripts\build_report_pdf.py
```
**Expected output:** `docs/LEG_Israel_Project_Report.pdf` (4 required sections in a single PDF, $\le 10$ pages).
