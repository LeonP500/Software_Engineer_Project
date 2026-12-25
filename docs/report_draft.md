# LEG-Israel: Placing Emergency Medical Stations with Optimization and Expert Advice

**Team:** Leon Pasternak and Adham Hamoudy

**Course:** Software Engineering, Semester A, 2026–2027

## 1. Topic

**The problem.** A health planner can open only a small number of new emergency medical stations. Where should they go? One clear goal is coverage: as many residents as possible should live near a station. Planners also hear advice in everyday language, such as "do not neglect the periphery". This advice is hard to turn into a formula, and advisors can disagree with each other.

**The paper.** We build on "Health Facility Location in Ethiopia" by Trabelsi et al. [1]. Ethiopia is upgrading basic health posts under a limited budget. The paper presents a method called LEG (Large language model and Extended Greedy). It combines two tools. A greedy algorithm is strong on coverage and has a mathematical guarantee, but it cannot read advice. A language model can read advice, but it gives no guarantee.

**The main idea.** LEG starts with a greedy plan that looks only at coverage. The language model then reads the advice and suggests how many facilities each district should get. It does not choose the exact places. A second algorithm, GuidedGreedy, turns the district numbers into exact places. The model gets feedback on what changed, and the loop repeats.

Two numbers between 0 and 1 control the balance. **α** sets the share of picks that is protected for coverage. **β** sets how close a protected pick must be to the best available pick. The final plan always reaches at least (1 − e^(−αβ)) of the best possible coverage [1, Theorem 4.1]. At α = 0 this bound is 0, so it promises nothing there. The guarantee is about coverage only. It does not promise that the advice is followed.

**Our adaptation.** We ask a hypothetical question about Israel: if no stations existed, where should a fixed number of them be placed? We use public data on 1,219 localities in seven district groups, with 10,963,973 registered residents [3, 4]. This is 98.76% of the residents in the source register. We left out records that did not match an eligible locality in the 2024 data of the Central Bureau of Statistics (CBS).

Ten advice sentences represent four planning roles. They are a scenario for this project, not the policy of Magen David Adom or the Ministry of Health. We run LEG with two kinds of feedback, in words and in numbers. We compare it with three methods that do not use a language model. This lets us study how coverage and advice alignment change when a language model guides the plan.

## 2. Design and first version

### 2.1 The model

**Input.** A list of localities with location, district, population and residents aged 65+, the number of stations *b*, a coverage radius, and the advice sentences.

**Output.** The chosen localities, the number of stations per district, and four measures: coverage, advice alignment, running time, and the Gini index of district coverage rates, where 0 means equal.

**Hard constraints.** Every valid plan has exactly *b* different sites, all from the list. If *b* is larger than the list, all sites are chosen. A plan that breaks a rule is rejected.

**Soft preferences.** The ten advice sentences and the model's district numbers guide the plan but may be missed. Some sentences pull in different directions.

**Assumptions.** All data is known in advance, and there is one planning round. Each locality is one point, and any locality can host a station. A station serves everyone inside the radius, also across district borders, with no capacity limit. Each resident is counted once. The population comes from a register with an unknown reference date and is not an official population estimate.

### 2.2 Objectives and weights

We report our two goals, coverage and advice alignment, separately. In LEG, α controls the balance. Each advice sentence scores from 0 to 1, with partial credit, and alignment is the average.

All values below are **our scenario assumptions**, not estimates from data.

| Choice | Value | Our reason |
|---|---|---|
| Residents aged 65+ (Equity-ILP) | Count 3 times | Assumed to need emergency care more often |
| Residents of North and South (Equity-ILP) | Count 2 times | Gives the periphery priority |
| Ten advice scores | Equal weight | No evidence for ranking one advisor above another. The paper also uses a plain sum [1, Eq. 2] |
| North + South; Tel Aviv + Center | At least 45%; at most 30% | Smaller gap between center and periphery |
| Every district; largest gap | At least 1; at most 4 | Every district is represented, without extreme imbalance |
| North; Haifa; Jerusalem; Center | At least 3; 2; 2; 2 | Many small localities; older residents and hills; readiness in the capital; large population |
| South compared with Tel Aviv | At least 2 more | Long distances in the Negev and Arava |
| District shares | Follow the share of residents aged 65+ | Older residents are assumed to need the fastest response |

The Equity-ILP weights multiply: a resident aged 65+ in the North counts 6 times.

### 2.3 The five methods

1. **Exact-ILP** finds the best possible coverage. Let *x_j* = 1 if site *j* is chosen, *y_i* show whether locality *i* is covered, and *w_i* be its population:

   maximize Σ *w_i y_i*, subject to Σ *x_j* = *b*, *y_i* ≤ Σ *x_j* over the sites *j* that reach *i*, *x_j* ∈ {0, 1}, 0 ≤ *y_i* ≤ 1.

2. **Equity-ILP** has the same constraints but uses the weights from the table.
3. **Greedy** repeatedly adds the site that reaches the most uncovered residents. It guarantees at least 1 − 1/e of the best coverage [2].
4. **LEG-Verbal** starts from Greedy and runs the loop from Section 1. After each round, the model writes a short reflection, which enters the next prompt.
5. **LEG-Quantitative** is the same loop with numeric feedback: coverage, alignment and their changes.

**The two LEG versions differ in more than wording.** Both see the advice text. LEG-Quantitative also sees its alignment score. LEG-Verbal sees its own written reflection, but not the score. It also needs 10 model requests per run instead of 5, before any retries.

**Using the solver.** We call the HiGHS solver through SciPy [5]. It does the search, and our code builds the constraints and checks the answer. A result counts as optimal only if the solver reports success with zero gap within 30 seconds. Otherwise the run is reported as failed. The Exact-ILP result is the reference for the coverage guarantee.

**GuidedGreedy.** Each step compares the best site overall with the best site in a district that still has stations left in the model's proposal. In the first ⌈α*b*⌉ picks, the second site is taken only if its gain is at least β times the best gain. After that, it is taken whenever one exists.

### 2.4 Differences from the paper

- **Setting:** new stations in Israel, not upgrades in three Ethiopian regions. Localities replace map grid cells.
- **Distance:** a straight-line radius of 8, 15 or 25 km, not two hours of walking. It ignores roads, traffic and terrain.
- **No existing stations:** our plans do not extend the real network.
- **5 iterations:** the paper shows 10. Our present justification is practical: 10 iterations would need 1,700 requests instead of 850, before retries, against a free limit of 500 a day.
- **β = 1 heuristic not used:** for β = 1, the paper gives the model a partial greedy plan and skips GuidedGreedy [1, Remark 2]. We also use β = 1, but always run GuidedGreedy from an empty plan, as in the paper's Algorithm 1.
- **One round:** we did not build the paper's version for budgets over several years.
- **Advice:** 10 sentences with fixed scoring rules, not 20 with a scoring function written by a language model. We average the scores. The paper sums them.
- **Language model:** Gemini 3.5 Flash-Lite, not Gemini 2.5 Flash.
- **Protected picks:** we protect exactly ⌈α*b*⌉ picks. The paper's printed condition can check one more. The guarantee holds in both cases.
- **Repair:** our code corrects totals and district limits, and enforces the paper's limit of two moved facilities per round.

### 2.5 Software components

> **[DIAGRAM PLACEHOLDER]** Boxes: Data loader → Solvers → Evaluator → Validator → Experiment runner → Result files → Figures and map. A two-way arrow connects the LEG solver and the Language-model client.

- **Data loader:** reads localities and advice, and finds which localities each site reaches.
- **Solvers:** Greedy, the two ILPs and LEG.
- **Language-model client:** sends prompts and checks replies. An unreadable reply fails the run.
- **Evaluator:** calculates the measures.
- **Validator:** calculates them again with separate code and checks the constraints.
- **Experiment runner:** gives all methods the same input, and saves results, settings and random seeds.
- **Figures and map:** draw the saved results.

### 2.6 Small example and first tests

The paper's Table 1 gives the steps of one example but not its full input. We built a matching input. District T1 has sites worth 4, 3 and 3, and T2 has 10 and 8, with no shared residents. We use *b* = 3, α = 0.25 and β = 0.5, and the proposal is three stations in T1.

- **Pick 1** is protected, because ⌈0.25 × 3⌉ = 1. The best T1 site gives 4, less than 0.5 × 10, so we take **10**.
- **Picks 2 and 3** follow the proposal and take **4** and **3**.

The total is 17. The best possible is 10 + 8 + 4 = 22. The guarantee requires only about 2.6.

**Constraint tests.** The validator rejects duplicate sites, too many or too few sites, wrong district counts, and coverage that is wrong by one resident. On five small inputs, a test lists every plan and confirms that Exact-ILP finds the best one.

**Edge cases.** We test an empty input, a budget of zero, more stations than sites, contradictory advice, and model proposals with missing districts or impossible numbers.

## 3. Experiments and analysis (maximum 4 pages)

*Headings only. The notes list what the lecturer's instructions require.*

### 3.1 Experiment questions
- State a question that the runs can answer.

### 3.2 Data
- Source of the data, size of the inputs, and distribution of the input values.

### 3.3 Experiment setup
- The same inputs, constraints and measures for all methods.
- At least 2 variables, with at least 2 values each.
- At least 10 independent runs for each random configuration, with saved seeds. One run is enough for a deterministic method.

### 3.4 Measures
- At least two outcome measures, plus running time. Define each one and give its unit.
- Our equality measure is the Gini index of district coverage rates. It has no unit, and 0 means equal.

### 3.5 Results
- Graphs or tables that compare the methods, with labeled axes, units and a legend.
- Mean and a measure of spread for random methods.
- Constraint checks in every experiment, and a clear report of failures or missing solutions.

### 3.6 Analysis
- When is each method better?
- How does improving one measure affect the others?
- The two LEG versions get different information (score or written reflection) and use 5 or 10 requests per run. A difference between them may therefore not come from the wording of the feedback alone.
- Check whether the results had settled by iteration 5.
- At least one surprising case or limitation.
- General claims must rest on the paper and its assumptions, or on a proof.

## 4. Summary (maximum 2 pages)

*Headings only. Explain ideas in words, without long code. Sections 4.7 and 4.8 and the sources count toward the 2 pages.*

### 4.1 The problem and the paper
### 4.2 The model
### 4.3 Methods and simplifications
### 4.4 Software structure and tests
### 4.5 Experiments and findings
### 4.6 Limitations and conclusions

### 4.7 Contributions

Each student fills in their own column. Both students must be able to explain the whole system.

| Area | Leon | Adham |
|---|---|---|
| Planning and choice of paper | [TO CONFIRM] | [TO CONFIRM] |
| Data | [TO CONFIRM] | [TO CONFIRM] |
| Methods and code | [TO CONFIRM] | [TO CONFIRM] |
| Tests and checking | [TO CONFIRM] | [TO CONFIRM] |
| Experiments and analysis | [TO CONFIRM] | [TO CONFIRM] |
| Report and presentation | [TO CONFIRM] | [TO CONFIRM] |

### 4.8 Use of AI tools

The project files mention the tools below. The students must confirm the list, the tasks and the checks.

| Tool | Task | How we checked the output |
|---|---|---|
| Gemini 3.5 Flash-Lite | Part of the method: proposes district numbers and writes feedback | Code checks every reply and every plan. [TO CONFIRM: checks by the students] |
| Antigravity / Gemini | First draft of the advice sentences [TO CONFIRM] | [TO CONFIRM] |
| ChatGPT and Codex | [TO CONFIRM] | [TO CONFIRM] |
| Claude Code | Code changes, documentation and the first draft of this report. [TO CONFIRM: full list] | [TO CONFIRM] |
| Other tools | [TO CONFIRM] | [TO CONFIRM] |

- Code that Leon read and checked personally: [TO CONFIRM]
- Code that Adham read and checked personally: [TO CONFIRM]
- Small example calculated by hand by: [TO CONFIRM]

### Sources

1. Y. Trabelsi, G. Xiong, F. Getnet, S. Verguet and M. Tambe. "Health Facility Location in Ethiopia: Leveraging LLMs to Integrate Expert Knowledge into Algorithmic Planning". AAMAS 2026, pp. 929–937. https://doi.org/10.65109/AIFQ1928
2. G. L. Nemhauser, L. A. Wolsey and M. L. Fisher. "An analysis of approximations for maximizing submodular set functions—I". Mathematical Programming 14(1), 1978, pp. 265–294.
3. Population and Immigration Authority, Israel. Residents by locality and age group, and the list of localities. data.gov.il. Archived copies are included with the project.
4. Central Bureau of Statistics, Israel. Localities 2024: map layer and locality file. www.cbs.gov.il. Accessed 24 December 2026.
5. SciPy 1.18.1, function `scipy.optimize.milp`, which uses the HiGHS solver.

---

## Claims we could not verify (remove before submission)

1. **Origin of the advice.** The project files say that Leon reported the drafting with Antigravity/Gemini. The original prompt is missing.
2. **Reasons for the weights.** The 3×, 2× and equal-weight reasons were written down after the values were chosen. The reasons for the advice limits come from the advice sentences. Leon still needs to confirm them.
3. **Facts behind the advice.** We have no source showing that residents aged 65+ need emergency care more often or faster, that the Haifa hills slow ambulances, or that Negev and Arava distances justify the chosen limit.
4. **Population date.** The date of the register is unknown, and it can include people living abroad. The number is not an official population estimate. The reuse license of the age table is also unclear.
5. **Five iterations.** The request limit is our present justification. We found no record of the original reason. The limit of 500 a day was read by Adham in the provider account, not checked by the program.
6. **The paper's full prompts.** They are in an extended version that we did not read, so other prompt differences are possible.
7. **The 1 − 1/e result.** We took it from the main paper, which cites [2]. We did not read [2] itself.
8. **Checking by hand.** The program gives 10, 4, 3, and the steps in Section 2.6 show the arithmetic. Whether a student did it by hand is not confirmed.
9. **Page limits.** They must be checked in the final PDF, with the real diagram.
