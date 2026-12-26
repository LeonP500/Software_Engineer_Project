# LEG-Israel: Placing Emergency Medical Stations with Optimization and Expert Advice

**Team:** Leon Pasternak and Adham Hamoudy

**Course:** Software Engineering, Semester A, 2026–2027

## 1. Topic

**The problem.** A health planner can open only a small number of new emergency medical stations. Where should they go? One clear goal is coverage: as many residents as possible should live near a station. Planners also hear advice in everyday language, such as "do not neglect the periphery". This advice is hard to turn into a formula, and advisors can disagree with each other.

**The paper.** We build on "Health Facility Location in Ethiopia" by Trabelsi et al. [1]. Ethiopia is upgrading basic health posts under a limited budget. The paper presents a method called LEG (Large language model and Extended Greedy). It combines two tools. A greedy algorithm is strong on coverage and has a mathematical guarantee, but it cannot read advice. A language model can read advice, but it gives no guarantee.

**The main idea.** LEG starts with a greedy plan that looks only at coverage. The language model then reads the advice and suggests how many facilities each district should get. It does not choose the exact places. A second algorithm, GuidedGreedy, turns the district numbers into exact places. The model gets feedback on what changed, and the loop repeats.

Two numbers between 0 and 1 control the balance. **α** sets the share of picks that is protected for coverage. **β** sets how close a protected pick must be to the best available pick. The final plan always reaches at least (1 − e^(−αβ)) of the best possible coverage [1, Theorem 4.1]. At α = 0 this bound is 0, so it promises nothing there. The guarantee is about coverage only. It does not promise that the advice is followed.

**Our adaptation.** We ask a hypothetical question about Israel: if no stations existed, where should a fixed number of them be placed? We use public data on 1,219 localities in seven district groups, with 10,963,973 registered residents [3, 4]. This is 98.76% of the residents in the source register. We left out records that did not match an eligible locality in the 2024 data of the Central Bureau of Statistics (CBS).

Ten advice sentences represent four planning roles. They are a scenario for this project, not the policy of Magen David Adom or the Ministry of Health. We run LEG with two kinds of feedback, in words and in numbers. We compare it with three methods that do not use a language model. This lets us study how coverage and the advice score change when a language model guides the plan.

## 2. Design and first version

### 2.1 The model

**Input.** A list of localities with location, district, population and residents aged 65+, the number of stations *b*, a coverage radius, and the advice sentences.

**Output.** The chosen localities, the number of stations per district, and four measures: coverage, advice score, running time, and the Gini index of district coverage rates, where 0 means equal.

**Hard constraints.** Every valid plan has exactly *b* different sites, all from the list. If *b* is larger than the list, all sites are chosen. A plan that breaks a rule is rejected.

**Soft preferences.** The ten advice sentences and the model's district numbers guide the plan but may be missed. Some sentences pull in different directions.

**Assumptions.** All data is known in advance, and there is one planning round. Each locality is one point, and any locality can host a station. A station serves everyone inside the radius, also across district borders, with no capacity limit. Each resident is counted once. The population comes from a register with an unknown reference date and is not an official population estimate.

### 2.2 Objectives and weights

We report our two goals, coverage and the advice score, separately. In LEG, α controls the balance. Each advice sentence scores from 0 to 1, with partial credit: one station in Haifa instead of two gives 0.5 for that sentence. The advice score is their average.

All values below are **our scenario assumptions**, not estimates from data.

| Choice | Value | Our reason |
|---|---|---|
| Residents aged 65+ (Equity-ILP) | Count 3 times | Assumed to need emergency care more often |
| Residents of North and South (Equity-ILP) | Count 2 times | Gives the periphery priority |
| Ten advice scores | Equal weight per sentence | Our simple choice. The four advisor roles have 3, 3, 2 and 2 sentences, so 30%, 30%, 20% and 20% of the score. The paper also uses a plain sum [1, Eq. 2] |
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
5. **LEG-Quantitative** is the same loop with numeric feedback: coverage, advice score and their changes.

**The two LEG versions differ in more than wording.** Both see the advice text. LEG-Quantitative also sees its advice score. LEG-Verbal sees its own written reflection, but not the score. It also needs 10 model requests per run instead of 5, before any retries.

**Using the solver.** We call the HiGHS solver through SciPy [5]. It does the search, and our code builds the constraints and checks the answer. A result counts as optimal only if the solver reports success with zero gap within 30 seconds. Otherwise the run is reported as failed. The Exact-ILP result is the reference for the coverage guarantee.

**GuidedGreedy.** Each step compares the best site overall with the best site in a district that still has stations left in the proposal. This is the repaired proposal (Section 2.4), not the model's raw one. In the first ⌈α*b*⌉ picks, the second site is taken only if its gain is at least β times the best gain. After that, it is taken whenever one exists.

### 2.4 Differences from the paper

- **Setting:** new stations in Israel, not upgrades in three Ethiopian regions. Localities replace map grid cells.
- **Distance:** a straight-line radius of 8, 15 or 25 km, not two hours of walking. It ignores roads, traffic and terrain.
- **No existing stations:** our plans do not extend the real network.
- **5 iterations:** the paper shows 10. Our present justification is practical: 10 iterations would need 1,700 requests instead of 850, before retries, and our account showed a free limit of 500 a day.
- **β = 1 heuristic not used:** for β = 1, the paper gives the model a partial greedy plan and skips GuidedGreedy [1, Remark 2]. We also use β = 1, but always run GuidedGreedy from an empty plan, as in the paper's Algorithm 1.
- **One round:** we did not build the paper's version for budgets over several years.
- **Advice:** 10 sentences with fixed scoring rules, not 20 with a scoring function written by a language model. We average the scores. The paper sums them.
- **Language model:** Gemini 3.5 Flash-Lite, not Gemini 2.5 Flash.
- **Protected picks:** we protect exactly ⌈α*b*⌉ picks. The paper's printed condition can check one more. The guarantee holds in both cases.
- **Repair:** our code corrects totals and district limits. It applies the paper's limit: the model's district proposal may move at most two stations between districts per round, compared with the previous plan. GuidedGreedy may still change more exact sites. In the final run, 22 of 450 rounds changed three sites.

### 2.5 Software components

![Components](component_diagram.png)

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

The total is 17. The best possible is 10 + 8 + 4 = 22. The guarantee requires only about 2.6. Checked by hand by: [TO CONFIRM]

**Constraint tests.** The validator rejects duplicate sites, too many or too few sites, wrong district counts, and coverage that is wrong by one resident. On five small inputs, a test lists every plan and confirms that Exact-ILP finds the best one.

**Edge cases.** We test an empty input, a budget of zero, more stations than sites, contradictory advice, and model proposals with missing districts or impossible numbers.

## 3. Experiments and analysis

### 3.1 Question

How much coverage does it cost to follow the advice, and does LEG follow it better than methods that do not read it? We also ask whether the type of feedback, α, the number of stations or the radius changes the answer.

### 3.2 Data

We use one real dataset: 1,219 localities with 10,963,973 registered residents [3, 4]. Locality sizes are very uneven. They range from 1 to 1,121,271 residents, the median is 965, and the ten largest localities hold 35.5% of all residents. Residents aged 65+ are 14.8% of the total. The districts hold: Center 24.0%, Tel Aviv 16.2%, North 15.7%, South 14.3%, Jerusalem 13.1%, Haifa 11.7%, and Judea & Samaria 5.0%.

### 3.3 Setup

All methods get the same localities, station limit and radius, and are scored by the same code. Our base case has 15 stations and a 15 km radius. We change one variable at a time:

- **α:** 0, 0.25, 0.5 and 0.75, with Greedy as the α = 1 case (15 stations, 15 km)
- **Stations:** 10, 15 and 20 (15 km)
- **Radius:** 8, 15 and 25 km (15 stations)
- **Feedback:** verbal or quantitative, at α = 0 (15 stations, 15 km)

LEG uses β = 1 and 5 iterations. Tests of stations and radius use LEG-Verbal with α = 0.5. Each of the nine LEG configurations has 10 valid runs with saved seeds. A seed does not guarantee the same model reply. The other methods are deterministic and run once per setting.

### 3.4 Measures

- **Coverage:** residents within the radius of a station, in people or as % of all residents in the data.
- **Advice score:** average of the ten advice scores, from 0 to 1, no unit.
- **Gini:** inequality of the district coverage rates, no unit, 0 means equal. Every district counts equally.
- **Running time:** seconds per run, with and without our planned waiting between requests and before retries. Both include client setup, the model's answers and saving the evidence, but not loading data or the separate validation. Deterministic methods were timed once.

### 3.5 Results

**Table 1. Base case: 15 stations, 15 km. LEG values are mean ± sample standard deviation of 10 runs.**

| Method | Coverage (%) | Advice score | Gini | Time (s) | Time without waiting (s) |
|---|---|---|---|---|---|
| Exact-ILP | 95.97 | 0.905 | 0.036 | 0.7 | 0.7 |
| Equity-ILP | 95.36 | 0.889 | 0.058 | 8.5 | 8.5 |
| Greedy | 95.12 | 0.892 | 0.037 | 0.03 | 0.03 |
| LEG-Verbal, α = 0 | 94.39 ± 0.63 | 0.954 ± 0.004 | 0.044 ± 0.006 | 72.5 ± 18.4 | 20.2 ± 12.1 |
| LEG-Verbal, α = 0.25 | 93.77 ± 1.25 | 0.951 ± 0.014 | 0.052 ± 0.015 | 72.1 ± 17.5 | 17.0 ± 13.4 |
| LEG-Verbal, α = 0.5 | 94.15 ± 0.76 | 0.956 ± 0.005 | 0.045 ± 0.006 | 65.9 ± 11.3 | 14.8 ± 7.8 |
| LEG-Verbal, α = 0.75 | 94.92 ± 0.11 | 0.945 ± 0.028 | 0.039 ± 0.001 | 66.5 ± 10.9 | 16.4 ± 8.8 |
| LEG-Quantitative, α = 0 | 94.86 ± 0.00 | 0.958 ± 0.000 | 0.039 ± 0.000 | 33.1 ± 6.0 | 8.4 ± 5.3 |

**Failures.** We made 92 LEG attempts and got 90 valid runs. Two runs failed because the model's reply was malformed. Planned replacement runs took their place. The server also returned 35 errors, and we solved all of them by sending the request again. With these retries and the replacement runs, we sent 891 requests instead of the planned 850. All 105 plans used in the results passed the constraint checks.

**Running time.** On average, a LEG-Verbal run took 66 to 75 seconds with waiting and 15 to 20 without it. The ILPs took 0.2 to 20 seconds, depending on the setting.

![Figure 1](../final/results/fig1_verbal_vs_quantitative.png)

**Figure 1.** Verbal and quantitative feedback in each iteration.

![Figure 2](../final/results/fig2_alpha_tradeoff.png)

**Figure 2.** Effect of α, and the coverage guarantee.

![Figure 3](../final/results/fig3_budget_and_radius_comparison.png)

**Figure 3.** All methods, by number of stations and by radius.

### 3.6 Analysis

**Following the advice costs some coverage.** In the base case, LEG-Verbal (α = 0.5) beats Greedy by 0.064 on advice but covers 0.97 percentage points less, about 107,000 residents. Against Exact-ILP it gains 0.052 and loses 1.82 points, about 199,000 residents. In our experiment, no LEG run covered more than Greedy.

**When is each method better?** Exact-ILP is best when only coverage matters. Greedy reached at least 98.8% of the best coverage in every setting, in under 0.1 seconds. For 10 and 20 stations and 8 and 25 km, we tested LEG only as LEG-Verbal with α = 0.5. Its average advice score beat the three methods without a model at 15 and 20 stations and at every radius. With 20 stations it beat Greedy only slightly: 0.952 against 0.937.

**A surprising case: 10 stations.** Here LEG-Verbal with α = 0.5 is worse than Exact-ILP on both goals. It covers 87.2% against 90.3%, and scores 0.852 against 0.892. This happened in all 10 runs. An *analysis added after the run* explains the score. With α = 0.5 and β = 1, the first five picks are protected. For each of them, one site had the highest gain, without a tie, so no proposal could change it. All 50 rounds contain these five sites: three in Center, one in Jerusalem and one in the North. With them fixed, no choice of the other five stations scores above 0.861. So no proposal could beat Exact-ILP's score here. In 26 rounds the repaired proposal asked for only two stations in Center, but Center always got three. This covers only this setting. We also checked every division of the stations among the districts, ignoring coverage and protected picks. Then the highest possible scores are 0.905, 0.972 and 0.979 for 10, 15 and 20 stations. LEG-Verbal with α = 0.5 averaged 0.852, 0.956 and 0.952.

**Most of the gain comes early, but the plans do not settle.** In eight of nine configurations, iteration 1 gave about 85% or more of the final gain in advice score. With 20 stations it gave none. Still, 72 of the 80 final verbal runs changed the plan in the last iteration. LEG returns its last plan, not always its best one.

**One real run.** This is LEG-Verbal in the base case with α = 0, replicate 1. Iteration 1 moved one station from North to Haifa. The score rose from 0.892 to 0.958, and coverage fell by 28,495 residents. The model's feedback included: "For the next iteration, move 1 facility back from Haifa to the North district to restore its count to 5 …". Iteration 2 did so, and the score returned to 0.892. This is one run, not proof of a cause.

**Verbal or quantitative feedback?** All 10 quantitative runs ended with the same plan. Its advice score was slightly above the verbal average, 0.958 against 0.954, with higher coverage. In the paper, verbal feedback scored higher on advice [1, Section 5.2]. Our comparison is not a fair test of wording alone: only LEG-Quantitative sees its own score, and it uses 5 requests per run instead of 10.

**We saw no steady trend across the α values we tested.** From α = 0 to 0.75, the averages stay between 93.8% and 94.9% coverage and between 0.945 and 0.956 in score. The paper reports more coverage and a lower score as α grows. The guarantee held in all 90 runs but is far below the results. It promises 0% to 53% of the best coverage for these α values, while our lowest run reached 92.7%.

**Equity-ILP helps some districts and hurts another.** In the base case, coverage rises from Exact-ILP's 92.3% to 93.1% in the North and from 88.0% to 92.7% in the South. In Judea & Samaria, which has no extra regional weight, it falls from 82.5% to 62.6%. The Gini gets worse, from 0.036 to 0.058. The pattern differs between settings: with 20 stations, the South also loses slightly. In Figure 4, only Equity-ILP has a station near Eilat.

![Figure 4](../final/results/fig4_maps.png)

**Figure 4.** Sites chosen in the base case. The run with α = 0 is the one described above.

**Tel Aviv rarely gets a station.** One advice sentence asks for a station in every district. Only 14 of the 90 LEG runs placed one in Tel Aviv, and no other method did. In the other methods' plans, stations in nearby districts still covered at least 99.8% of its residents.

**Ties at 25 km.** Several plans reach the best possible coverage. Exact-ILP and Equity-ILP both cover 10,954,116 residents with different plans, and score 0.681 and 0.625. The ILP advice score there depends on which plan the solver returns, so read the large gap to LEG in Figure 3D with care.

**Limits.** We tested one country, one set of advice written for this project, and one language model on two days. The advice score is our own formula, not an expert judgment. Distances are straight lines. The data leaves out 137,394 registered residents. Of these, 93,448 (68%) are in the South, 5.6% of its registered residents, so results there need care. We changed one variable at a time, so we cannot say how variables act together. We ran no statistical tests. These findings describe our experiment, not LEG in general.

## 4. Summary

### 4.1 The problem and the paper

A planner can open only a few new emergency stations and wants to cover many residents. Planners also get advice in everyday language, which is hard to turn into a formula. The paper's method, LEG, combines the two [1]. A language model reads the advice and suggests how many stations each district gets. A greedy algorithm then chooses the places and protects a minimum level of coverage.

### 4.2 The model

We asked where to place stations in Israel if none existed. The input is 1,219 real localities, a number of stations, a radius and ten advice sentences. The output is a list of sites. Every plan must have the exact number of different sites. The advice is a preference that a plan may miss. We report coverage and the advice score separately, and add inequality between districts and running time.

### 4.3 Methods and simplifications

We compared two versions of LEG, with verbal and with quantitative feedback, to three methods that do not read the advice. Greedy adds the best site one at a time. Exact-ILP finds the best coverage. Equity-ILP gives more weight to older residents and to the North and South. We simplified the real problem: distances are straight lines, stations have no capacity limit, there is one planning round, and existing stations are ignored.

### 4.4 Software structure and tests

Separate components load the data, choose sites, calculate the measures, check each plan, run the experiments and draw the figures. The checker uses its own code and rejects any plan that breaks a rule. We tested a small example with a known answer, the main constraints and edge cases such as a budget of zero. All model replies and seeds are saved, so the results can be rebuilt without new requests.

### 4.5 Experiments and findings

We changed α, the number of stations, the radius and the type of feedback, with 10 valid runs for each LEG configuration. In our experiment:

- With 15 stations and 15 km, LEG-Verbal (α = 0.5) raised the advice score from Greedy's 0.892 to 0.956. It covered about 107,000 fewer residents, or 0.97 percentage points.
- With 10 stations, LEG-Verbal (α = 0.5) was worse than Exact-ILP on both goals.
- Most of the gain in advice score usually came in the first iteration, but many plans still changed in the last one.
- We saw no steady trend across the α values we tested. Coverage was far above the guarantee.
- Equity-ILP helped the North and South in the base case, but coverage in Judea & Samaria fell.

### 4.6 Limitations and conclusions

With 15 and 20 stations, LEG-Verbal with α = 0.5 followed the advice better on average than the three methods without a model, for a small loss of coverage. With 10 stations it did not. When only coverage matters, Exact-ILP is the right choice, and Greedy comes close in far less time. These conclusions hold for one country, one set of advice, one language model and our own score. The data leaves out 5.6% of the South's registered residents, so results there need care. The advice is a scenario, not official policy, so the plans are not recommendations for real stations.

**Future work.** LEG returns its last plan, even when an earlier one was better. It could return its best plan instead. We did not test this.

### 4.7 Contributions

- **Leon:** first version of the project, its data and code, the original experiments, and the advice scenario. [TO CONFIRM]
- **Adham:** leading the corrections and the new dataset, decisions on the final protocol, and running the pilot and the final run. [TO CONFIRM]
- **Both:** report review and presentation. [TO CONFIRM]

### 4.8 Use of AI tools

| Tool | Tasks |
|---|---|
| Antigravity / Gemini | Understanding the paper, first code, first advice sentences, first report and slides (reported by Leon) |
| ChatGPT and Codex | Audit, corrected data, algorithms and tests |
| Claude and Claude Code | Independent checks, final protocol code, figures, report drafts and slides |
| Gemini 3.5 Flash-Lite | Part of the method: suggests district numbers and writes feedback |

**How the output was checked.** 301 automatic tests pass. The full experiment was rehearsed with a fake provider before the real run. Separate code, also written with AI, recalculated coverage, advice score and Gini for all 645 saved plans from the raw log, and all values matched. Checks by the students: Leon [TO CONFIRM], Adham [TO CONFIRM].

### Sources

1. Y. Trabelsi, G. Xiong, F. Getnet, S. Verguet and M. Tambe. "Health Facility Location in Ethiopia: Leveraging LLMs to Integrate Expert Knowledge into Algorithmic Planning". AAMAS 2026, pp. 929–937. https://doi.org/10.65109/AIFQ1928
2. G. L. Nemhauser, L. A. Wolsey and M. L. Fisher. "An analysis of approximations for maximizing submodular set functions—I". Mathematical Programming 14(1), 1978, pp. 265–294. As cited in [1].
3. Population and Immigration Authority, Israel. "Residents in Israel by localities and age groups" and "List of localities in Israel" (titles translated). Archived copies, original download date unknown, checked on 24 December 2026. https://data.gov.il/api/3/action/datastore_search?resource_id= with the resource IDs 64edd0ee-3d5d-43ce-8562-c336c24dbc1f and 5c78e9fa-c2e2-4771-93ff-7f400a12f7ba
4. The Central Bureau of Statistics (CBS), `Localities_2024.gdb.zip`, `bycode2024.xlsx` and `bycode2025.xlsx`, 24 December 2026, available online: https://www.cbs.gov.il/he/publications/DocLib/2019/ishuvim/bycode2024.xlsx (all links are in `source_manifest.json`), copied and distributed as is according to the CBS license at https://www.cbs.gov.il/en/Pages/Enduser-license.aspx. Our dataset was built from these files.
5. SciPy 1.18.1, function `scipy.optimize.milp`, which uses the HiGHS 1.12.0 solver.
6. Other Python libraries: NumPy 2.5.5, pandas 3.1.2, Matplotlib 3.11.2, Folium 1.0.0, google-genai 3.12.0, httpx2 2.18.1, fpdf2 2.9.0, fontTools 4.69.1, Pillow 13.0.0, python-pptx 1.0.2, lxml 6.2.1, requests 2.34.2 and pytest 9.2.0.

---

## Claims we could not verify (remove before submission)

1. **Origin of the advice.** The project files say that Leon reported the drafting with Antigravity/Gemini. The original prompt is missing.
2. **Reasons for the weights.** The 3× and 2× reasons were written down after the values were chosen. The equal weight per sentence is our simple choice. The reasons for the advice limits come from the advice sentences. Leon still needs to confirm them.
3. **Facts behind the advice.** We have no source showing that residents aged 65+ need emergency care more often or faster, that the Haifa hills slow ambulances, or that Negev and Arava distances justify the chosen limit.
4. **Population date.** The date of the register is unknown, and it can include people living abroad. The number is not an official population estimate. The age table's own page could not be opened, so its reuse permission is UNVERIFIED. See `docs/quality-audit/S8_AUDIT_CORRECTIONS.md`.
5. **Five iterations.** The request limit is our present justification. We found no record of the original reason. The limit of 500 a day was read by Adham in the provider account, not checked by the program.
6. **The paper's full prompts.** They are in an extended version that we did not read, so other prompt differences are possible.
7. **The 1 − 1/e result.** We took it from the main paper, which cites [2]. We did not read [2] itself.
8. **Checking by hand.** The program gives 10, 4, 3, and the steps in Section 2.6 show the arithmetic. Whether a student did it by hand is not confirmed. Section 2.6 has a marker for the name.
9. **Page limits.** They must be checked in the final PDF, with the real diagram.
