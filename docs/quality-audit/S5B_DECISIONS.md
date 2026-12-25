# S5B · Handoff verification and open decisions

**The pilot ran on 25 December 2026 and passed. Adham authorized the final run the same day.** The authorization is recorded in [S5B_PROTOCOL.md](S5B_PROTOCOL.md#8-final-run-authorization--25-december-2026), section 8. This document reports an independent offline check of commit `901c085` and tracks the decisions needed before any provider request.

**Update, 25 December 2026.** Adham approved a combined change that settles most items below. Leon supplied the advice and threshold facts in section 3. **Leon has not separately reviewed the changes.** Adham's approval replaces the earlier rule that both students approve before coding. The current protocol and its verification are in [S5B_PROTOCOL.md](S5B_PROTOCOL.md). Sections 4a, 4b, 4d and 4e keep the earlier analysis. Where they describe current behavior, they mean commit `901c085`.

## 1. Offline verification · 25 December 2026

Performed by Claude Code (Claude Opus 5.6) in the existing WSL environment. **Human review is pending.** Tests, toy, frozen-data verification and solver checks ran in a network namespace without connectivity. No provider was contacted.

| Check | Result | Evidence |
|---|---|---|
| Git | PASS | Clean tree on `work/adham-quality-audit`, local and remote heads equal at `901c085`. `main` unchanged at `7f2b80c`. Only documentation changed since `b6f0346`. |
| Source documents | PASS | Lecturer PDF, DOCX and paper read in full. Page caps, minimum experiment design, repetitions and presentation time agree with the project documents. |
| Environment | PASS | Python 3.12.3, 54 of 54 pins match, `pip check` clean. |
| Frozen dataset | PASS | Release verifier passed. Separately written code confirmed 1,219 unique localities, weight 10,963,973 and all three coverage-graph hashes. |
| Native test suite | PASS | 145 passed in 43.46 s, no skips. |
| Toy example | PASS | All assertions passed, including gains 10, 4, 3 with total 17. |
| Deterministic baselines | PASS | Five problems re-solved. 10/10 ILP certificates returned status 0 and zero gap. Coverage and selected sites equal the [saved record](S5_PREFLIGHT.json). Greedy trajectories also matched separately written code. |

Commands, from the repository root:

~~~sh
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B scripts/run_toy_example.py
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m scripts.freeze_geography
~~~

The baseline check called `check_case` from [the preflight script](../../scripts/preflight_s5.py) once per problem through a temporary wrapper. The separately written dataset and Greedy checks were also temporary and are not in the repository.

**Limits.** The certificates use the same SciPy/HiGHS engine as the primary solves, so they are not a second solver implementation. **NOT RUN:** README rehearsal commands, report and deck builds, clean ZIP extraction, native Windows and any live request.

## 2. Decisions required

Record the answer, who gave it and the date. Never enter a key, account identifier or other private value here.

| # | Decision | Known facts | Answer |
|---|---|---|---|
| 1 | Exact model identifier | Leon recalls a free Gemini 3.5 Flash model. Historical metadata names `gemini-3.5-flash-lite`. Neither is verified as available. | `gemini-3.5-flash-lite` (Adham, 25 Dec 2026). All 25 valid pilot replies named this model. |
| 2 | Free-tier eligibility, request and token limits, data-use terms | Budget is $0. Check privately in the provider account and record the date checked. | The pilot and final run use a new AI Studio project of Adham's. Checked by Adham on 25 Dec 2026: free tier, no billing attached, 0 requests used, 15 RPM, 250K TPM, 500 RPD. Google states that free-tier content is [used to improve its products](https://aistudio.google.com/docs/pricing). Prompts contain public aggregate data and the advice text only. |
| 3 | Total dispatch attempts, authorization ID and pacing | The plan has 850 nominal requests. Every retry consumes another attempt. A clean interruption can resume under the same authorization, so a daily quota may spread the run over several days. | 1,300 dispatches in total, at least 5 s apart (Adham, 25 Dec 2026). Final run: `final-2026-12-25`. |
| 4 | Operational settings | S5A proposes one worker, temperature 0.7, 60,000 ms timeout, 1,024 maximum output tokens, up to six attempts on explicit rate limits and a pause after three failed repetitions. | One worker, no temperature, thinking level minimal, 4,096 output tokens, at most six attempts, pause at 10 failures (Adham, 25 Dec 2026). The 60,000 ms timeout is kept. |
| 5 | Pause review and incomplete evidence | Decide who reviews pauses and what happens if ten successes cannot be documented. The no-redraw policy needs confirmation. See [section 4e](#4e-provider-failures-and-replacements), which proposes a change to it. | Up to three replacements per configuration. Figures need 10 valid runs in every configuration and disclose all failures (Adham, 25 Dec 2026). A provider stop for review needs a logged acknowledgement. |
| 6 | Pilot scope | Must be small, separately identified and excluded from final observations. Its purpose is to check schema validity, token use and failure behavior. | Planned in [S5B_PROTOCOL.md](S5B_PROTOCOL.md), section 6. Adham authorized and ran it on 25 Dec 2026 at commit `5e4857a`: PASS, see section 7 there. The comparison with the AI Studio request count is OPEN. |
| 7 | Advice provenance | See section 3. | Drafted with Antigravity/Gemini, as reported by Leon. See section 3. |
| 8 | Random seeds | See section 4a. Proposal: send and record a distinct seed per repetition. | Approved (Adham, 25 Dec 2026). Implemented. |
| 9 | Verbal feedback text | See section 4b. Proposal: save the text in the local run evidence. | Approved (Adham, 25 Dec 2026). Implemented. |
| 10 | Reasons for weights and thresholds | See section 4c. | Present justifications recorded in section 4c (Adham, 25 Dec 2026). |
| 11 | Daily quota plan | See section 4d. Proposal: one account, one model and a planned stop before the daily quota runs out. | Daily cap of 450 with a planned stop between repetitions (Adham, 25 Dec 2026). Implemented. |
| 12 | Repository privacy review | A privacy matter in existing tracked content needs a joint decision on the remedy and its scope. Details are kept outside this repository. No change has been made. | OPEN |
| 13 | Provider failures and replacements | See [section 4e](#4e-provider-failures-and-replacements). Proposals: bounded retries for transient server errors, reported replacements for technical failures and a schedule ordered by replicate. | Proposals A, B and C approved with fixed limits (Adham, 25 Dec 2026). Implemented. |
| 14 | Quota day of the final run | The protocol required a different quota day from the pilot. The pilot used 28 of 500 requests, and the run's own cap is 450, so about 475 are expected. | The final run may start on the pilot's quota day (Adham, 25 Dec 2026, before the run started). Code, settings, seeds, schedule and data are unchanged. Pilot scores were not used. See [S5B_PROTOCOL.md](S5B_PROTOCOL.md#8-final-run-authorization--25-december-2026), section 8. |

If no suitable free model is available, a local genuine LLM is a possible alternative. It changes the protocol and needs its own review. Simulated output cannot replace live evidence.

## 3. Questions about the advice

**Answers reported by Leon, 25 December 2026:** the advice was drafted with Antigravity/Gemini. The thresholds are team scenario assumptions, not MDA or ministry policy. The prompt, the editing history and any practitioner involvement remain unconfirmed.

Only the A7 text was changed afterwards, in the new file `data/advice/expert_advice_v2.json`. The original file is unchanged. The questions as first asked:

1. Who drafted and edited the ten statements, and when?
2. Did an AI tool help? If so, which tool, for what, and is the prompt available?
3. Where did each threshold come from, such as 45% for North and South or 30% for Tel Aviv and Center?
4. Why are the ten rules weighted equally?
5. Did any practitioner take part?

Paper §5.1 generated its 20 advice sentences and its alignment function with Gemini-2.5-Pro. Disclosed AI assistance would therefore be consistent with the paper's method. That observation does not establish how this project's statements were made. The advice file's domain label mentions MDA, while no MDA involvement is evidenced. Disclose the AI drafting and the scenario thresholds in the report.

## 4. Protocol questions

Items 8, 9, 11 and 13 changed the implementation and protocol. Adham approved them without a separate review by Leon. Code hashes are part of the run identity, so all changes must be finished before the final run starts.

### 4a. Random seeds

- The lecturer PDF requires saving the random seeds of random runs.
- The pinned `google-genai` 3.12.0 has an optional `seed` setting. The SDK describes it as a best effort to repeat a response, not a guarantee.
- The live client does not send a seed, and live tasks record none.
- **Proposal:** send a distinct, preassigned seed for each repetition, use it for every request in that repetition and record it with the results.
- The pilot confirmed that the setting is accepted. It cannot show that the model uses the seed.
- Seeds alone do not prove that repetitions are independent.
- Storing seeds in the task records changes the frozen schedule digest, which then needs approval again.

### 4b. Verbal feedback text

- The run evidence keeps only SHA-256 digests of the verbal feedback. S4 excluded provider text by design. Parsed district proposals are kept.
- **Proposal:** save the feedback text in the local run evidence so the report can quote real examples. The existing response digest can confirm that a quote is unchanged.
- The `runs/` directory is excluded from Git. Review any text before quoting or publishing it, and check the provider terms under item 2.

### 4c. Weights and thresholds

The lecturer PDF requires reasons for priorities or weights. **The reasons below are present justifications given by Adham on 25 December 2026. They are not the original sources of the values.** The thresholds follow Leon's report in section 3.

| Choice | Current value | Reason |
|---|---|---|
| Advice rule weights | Ten rules, equal weight | There is no evidence for ranking one stakeholder above another. The paper's Eq. 2 is also an unweighted sum. Our score divides that sum by ten. |
| Elderly weight in Equity-ILP | Residents aged 65+ count 3× in total | Scenario assumption that residents aged 65+ need emergency care more often. Not estimated from data. |
| Regional weight in Equity-ILP | North and South count 2× | Scenario assumption that gives the periphery priority. Not estimated from data. |
| A1 | North and South together at least 45% | Team scenario assumption |
| A2 | Tel Aviv and Center together at most 30% | Team scenario assumption |
| A3 | At least 1 site in every district | Team scenario assumption |
| A4 | Match district shares of residents aged 65+, no numeric threshold | Team scenario assumption |
| A5 | At least 2 sites in Haifa | Team scenario assumption |
| A6 | South at least 2 more sites than Tel Aviv | Team scenario assumption |
| A7 | At least 3 sites in North | Team scenario assumption |
| A8 | At least 2 sites in Jerusalem | Team scenario assumption |
| A9 | Largest and smallest district counts differ by at most 4 | Team scenario assumption |
| A10 | At least 2 sites in Center | Team scenario assumption |

[S3](S3_VALIDATION.md) records the Equity weights as an approved project preference with no claim of clinical benefit. It gives no reason for the specific values.

### 4d. Daily quota

**Proposal:** use one account and one model for all 850 nominal requests. Run whole repetitions only, one at a time, and stop each day before the quota runs out. A verbal repetition needs 10 requests and a quantitative one needs 5, before retries.

> Repetitions per day = floor((daily request quota − reserve) / 10), treating every repetition as verbal.

The quota was unverified when this section was written. Items 2 and 11 now record it. Any per-minute and token limits must also be respected, and other use of the account reduces the quota.

Behavior at commit `901c085` that the plan had to handle:

- **Quota reached:** an explicit rate-limit rejection is retried up to six attempts in total. The repetition is then recorded as failed and is not redrawn. Every attempt uses the dispatch allowance.
- **Dispatch limit reached during a repetition:** that repetition is also recorded as failed. The limit is fixed for the run, so it needs headroom above 850.
- **Failure limit:** failures accumulate across days. Reaching the limit pauses the run, and resuming does not clear it.
- **Planned stop:** the runner has an internal `stop_after` setting that stops between repetitions, but the command line does not expose it. It also counts the 15 deterministic runs in the first session. Exposing it is a code change.
- **Manual interruption:** stopping during a request leaves an uncertain outcome that blocks a normal resume.
- **Resume identity:** code, settings, package versions and the platform string must stay the same on every day. A system update between days could prevent a resume.
- **Order:** the schedule runs one configuration after another, so a provider-side change between days could affect configurations differently. Report the dates and any returned model revision. Proposal C in section 4e addresses this.

### 4e. Provider failures and replacements

**Behavior at commit `901c085`**

1. Any provider exception other than 429, including an explicit 503, is logged as `uncertain`. It fails the repetition and pauses the run. The pause persists on resume, and there is no supported way to clear it.
2. One failed repetition out of 90 makes the whole benchmark not publication-ready, so no figures are generated.

The supervisor reported reproducing both offline with a fake provider on the full schedule. Claude Code then checked them against the code and in a separate offline run at `901c085`, with networking disabled. The run used the full 105-execution schedule, a fake SDK client and the recorded certified ILP solutions, which the runner validated again. The temporary script is not in the repository. These are fake-provider results, not live evidence.

| Fake-provider case | Result |
|---|---|
| 503 on the first request | Logged as `uncertain`. Paused after 1 request with 16 of 105 executions recorded. |
| Resume of that run with a healthy provider | Still paused, 0 new requests. |
| One malformed response, all else valid | 105 of 105 executions recorded, 1 failed. 0 of 34 summary groups publication-ready. Replay through the command line exited with an error and produced no figures. |
| Control without failures | 850 requests, 34 of 34 groups publication-ready. |

The relevant code is `GeminiLLMClient.generate` and `RecordedClient._request` in `src/solvers/llm_client.py`, `DispatchGate` in `src/dispatch.py`, `summarize_runs` in `src/experiments.py` and the readiness check in `scripts/run_experiments.py`.

**Proposals, approved by Adham on 25 December 2026 and implemented**

- **A. Retries:** allow bounded, logged retries for explicit transient server errors. A timeout fails that repetition only, and the run continues up to the failure limit.
- **B. Replacements:** keep and report every failed repetition. Add replacement replicate IDs until 10 valid ones exist, up to a preset maximum. Replace technical failures only, never because of scores.
- **C. Order:** order the schedule by replicate across all configurations instead of one configuration at a time.

All three change the frozen protocol. [S5B_PROTOCOL.md](S5B_PROTOCOL.md) fixes these details:

- **For A:** which error codes count as transient, and the retry limit. Each retry uses the dispatch allowance. A timed-out request may still have been processed by the provider.
- **For B:** the maximum number of replacements and an exact list of technical failures. State whether malformed or empty responses count, because they may reflect model behavior. Replacements need requests beyond 850, so items 3 and 11 must allow for them.
- **For C:** the new order changes the frozen schedule digest.

## 5. Pre-pilot code review gate

**Status: OPEN. NOT DONE.**

- **The pilot ran before this review.** The rule was to finish the review first. Adham moved it to after the final run on 25 December 2026.
- The AI review below is separate and does not replace it.
- If the later review leads to a change in hashed code, the final run can no longer be resumed or replayed with the changed code. A serious finding could require a new run.

Adham still has to review these parts line by line:

| Code | Main questions | Reviewer, date, commit and result |
|---|---|---|
| [`src/dispatch.py`](../../src/dispatch.py) | Baseline gate, slot accounting, pauses and limits | OPEN |
| [`src/experiment_protocol.py`](../../src/experiment_protocol.py) | Seeds, order, replacements, limits and record checks | OPEN |
| [`src/run_store.py`](../../src/run_store.py) | Run identity, durable journal, claims, receipts and resume | OPEN |
| [`src/experiments.py`](../../src/experiments.py), live path | Authorization, order, stop, failure handling and export | OPEN |
| [`src/solvers/llm_client.py`](../../src/solvers/llm_client.py), live path | Credential handling, request settings, retries, parsing and stored evidence | OPEN |

Do the review on the exact commit used for the final run. The pilot used `5e4857a`. `src/experiment_protocol.py` also changed for S5B and is part of this review. A later change to reviewed code reopens this gate. Passing tests do not replace the review. The section 1 verification did not include it.

**AI review, recorded separately.** It does not close any row above. The human review stays **OPEN**.

| Field | Record |
|---|---|
| Reviewer and date | Claude (chat supervisor), 25 December 2026 |
| Commit | `f5fcf09521fd46b14460c2fd22cbff77ec7b4a7c` |
| Scope | Read the live code. Ran the test suite in a separate copy. Ran the full schedule four times with a fake provider. |
| Result | 223 tests passed. All four fake-provider runs passed. No blocking findings. |
| Source | Reported by Adham. Claude Code recorded it and did not see the review output. |

## 6. Gate

The pilot was meant to require all of the following. Status on 25 December 2026:

1. Recorded answers to items 1–11 and 13. **Done.** The pilot confirmed the answering model.
2. Approval of the implementation change, with tests and preflight repeated. **Done by Adham's approval.** Leon has not separately reviewed it.
3. The completed code review in section 5, with its findings resolved. **NOT DONE.** Adham ran the pilot without it and moved the review to after the final run.
4. A separate explicit authorization. **Given by Adham** for the pilot.

The chat supervisor reviewed the pilot from the output: **PASS**. Adham then authorized the final run separately, with ID `final-2026-12-25`, a dispatch limit of 1,300, a daily limit of 450 and a failure limit of 10. Details are in [S5B_PROTOCOL.md](S5B_PROTOCOL.md#8-final-run-authorization--25-december-2026), section 8. The run may need a third day, because retries use the daily cap. Item 12 is independent of the experiments and should be settled promptly.
