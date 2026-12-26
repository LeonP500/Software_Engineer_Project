**OLD: this outline is from an earlier experiment. It is not valid for the final results.** Use [the final slides](../final/presentation.pptx) and [the questions](presentation_qa_he.md).

# Class Presentation Outline (3–5 Minutes per Student + Q&A)

Designed for a **2-student (8–10 min)** or **3-student (10–13 min)** team, covering every mandatory element in the course rubric.

---

## Suggested Slide Structure (9 Slides)

### Slide 1 — Title & Motivation *(Student 1, ~1 min)*
- **Title:** *LEG-Israel: Integrating Qualitative Expert Knowledge into Emergency Medical Station Placement*
- **Paper:** Trabelsi et al. (AAMAS 2026) — *Health Facility Location in Ethiopia* (`AIFQ1928`).
- **Real-world Problem:** Where should we build $b$ new emergency/MDA stations in Israel? Pure optimization clusters stations in dense central cities (Tel Aviv/Center), ignoring periphery equity, rural dispersion, and geriatric priorities expressed in natural language by stakeholders.

### Slide 2 — Core Paper Idea: The LEG Framework *(Student 1, ~1.5 min)*
- Show the 5-step loop (Greedy init $\to$ LLM proposes district budget $d$ $\to$ `GuidedGreedy(α, β)` picks exact localities $\to$ Compute $\Delta f, \Delta h$ & verbal reflection $\to$ Prompt optimization).
- Highlight **Theorem 4.1**: $f(S) \ge (1 - e^{-\alpha\beta}) f(\text{OPT}_b)$ — controllable mathematical guarantee on coverage while following verbal expert advice!

### Slide 3 — Our Adaptation & Original Real Dataset *(Student 1 or 2, ~1.5 min)*
- **Dataset:** 1,082 geocoded Israeli localities from official **data.gov.il** (Population & Immigration Authority) + GeoNames — **10.41M residents**, 7 districts, with age 65+ demographics.
- **Qualitative Advice:** 10 realistic multi-stakeholder advice rules (Periphery Equity, Geriatric Care, Border/Emergency Readiness, Operations Balance — with intentional tensions).
- **Model Definition:** Inputs, decision variables ($S \subseteq V, |S|=b$), hard constraints vs. soft expert preferences, and 4 metrics (Coverage, Advice Alignment $g_{\text{eval}}$, Equity Gini, Runtime).

### Slide 4 — Software Architecture & Baselines *(Student 2, ~1.5 min)*
- Embed `docs/component_diagram.png` showing modular separation (Data Ingestion $\to$ Solvers $\to$ Evaluator/Validator $\to$ Analysis/UI).
- **Baselines implemented for fair comparison:**
  1. `Exact-ILP` (HiGHS MILP — true $\text{OPT}_b$)
  2. `Greedy` (Nemhauser et al.)
  3. `Equity-ILP` (classical scalarized multi-objective baseline)
  4. `LEG-Quantitative` (ablation without verbal reflection)
  5. `LEG-Verbal` (full paper framework)

### Slide 5 — Live/Short Toy Example & Validation *(Student 2, ~1.5 min)*
- Show the 2-district, 4-locality hand-verified example (`scripts/run_toy_example.py`) & Paper Table 1 reproduction.
- Show input $\to$ output side-by-side: Greedy gives $f=170, g=0.50$; GuidedGreedy ($\alpha=0$) gives $f=110, g=1.00$; GuidedGreedy ($\alpha=0.5, \beta=1$) enforces the coverage bound.
- Mention 10/10 passing automated `pytest` checks (constraints, Theorem 4.1, and edge cases).

### Slide 6 — Key Experimental Result 1: Controllable $\alpha$ Trade-Off *(Student 2 or 3, ~1.5 min)*
- Embed **`results/fig2_alpha_tradeoff.png`** (main chart!).
- Explain clearly: increasing $\alpha$ smoothly moves from high advice alignment (periphery equity) to maximum population coverage, while EVERY run stays strictly above the red Theorem 4.1 lower-bound curve.

### Slide 7 — Key Experimental Result 2: Verbal vs. Quantitative & Multi-Method Comparison *(Student 3, ~1.5 min)*
- Embed **`results/fig1_verbal_vs_quantitative.png`** and/or **`results/fig3_budget_and_radius_comparison.png`**.
- Highlight findings:
  - Verbal feedback converges to significantly higher advice alignment than quantitative-only feedback.
  - Compared to `Equity-ILP`, `LEG-Verbal` handles nuanced, conflicting verbal advice without manual weight tuning — though `Exact-ILP` & `Greedy` remain 100× faster.

### Slide 8 — Interactive Israel Map Demo! *(Student 3, ~1.5 min)*
- Open **`results/israel_allocation_map.html`** live in the browser (or embed `results/fig4_spatial_and_district_comparison.png` as backup!).
- Toggle between `Exact-ILP` (concentrated in dense cities) and `LEG-Verbal (α=0.5)` / `LEG-Verbal (α=0.0)` (balanced coverage into Galilee, Negev, Haifa, Jerusalem while keeping high national coverage).

### Slide 9 — Limitations, Surprising Findings & Conclusions *(All / Final Speaker, ~1 min)*
- **Key Limitations:**
  1. Straight-line Haversine radius approximates road travel time (does not capture traffic/topography friction).
  2. LLM API latency & cost make LEG slower than Greedy/ILP (seconds vs. milliseconds) and require stochastic averaging.
  3. Evaluation proxy $g_{\text{eval}}$ requires defining rule-based scoring functions to benchmark qualitative advice.
- **Takeaway:** LEG bridges mathematical guarantees and human policy language effectively when stakeholders cannot agree on fixed numerical weights.

---

## Likely Q&A Questions from the Lecturer (Make Sure ALL Team Members Can Answer!)
1. *"Why didn't you just add hard constraints to the ILP for all 10 advice rules?"*
   - Answer: Some advice rules are qualitative, non-linear (e.g., proportional to elderly / disparity caps), or mutually contradictory (so hard ILP constraints can become **infeasible**!). LEG gracefully negotiates soft trade-offs in natural language while keeping Theorem 4.1's provable coverage bound.
2. *"How does `GuidedGreedy` guarantee $f(S) \ge (1 - e^{-\alpha\beta})f(\text{OPT}_b)$?"*
   - Answer: For the first $\lceil \alpha b \rceil$ facilities, Algorithm 2 only accepts the LLM's district candidate $c_d$ if its marginal coverage gain is at least $\beta$ times the unrestricted greedy gain. By submodularity (generalizing Nemhauser et al. and Hochbaum & Pathria), $\alpha b$ steps of $\beta$-approximate greedy guarantee $(1 - (1-\beta/b)^{\alpha b}) \ge 1 - e^{-\alpha\beta}$ of $\text{OPT}_b$.
3. *"What happens if the LLM hallucinates an invalid district allocation (e.g., sum $\ne b$ or negative numbers)?"*
   - Answer: Our `repair_district_allocation()` layer validates capacity, normalizes the sum to $b$, clamps changes to $\le 2$ facilities per iteration (paper stability rule), logs repair notes, and `validator.py` independently verifies every constraint and reports any failure explicitly.
