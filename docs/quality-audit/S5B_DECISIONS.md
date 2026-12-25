# S5B · Handoff verification and open decisions

**Live execution remains on HOLD.** This record authorizes nothing. It reports an independent offline check of commit `901c085` and lists the decisions both students must make before any provider request. The frozen protocol, controls and proposed settings remain those in [S5A](S5_PREFLIGHT.md).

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

Every item is **OPEN**. Record the answer, who gave it and the date. Never enter a key, account identifier or other private value here.

| # | Decision | Known facts | Answer |
|---|---|---|---|
| 1 | Exact model identifier | Leon recalls a free Gemini 3.5 Flash model. Historical metadata names `gemini-3.5-flash-lite`. Neither is verified as available. | OPEN |
| 2 | Free-tier eligibility, request and token limits, data-use terms | Budget is $0. Check privately in the provider account and record the date checked. | OPEN |
| 3 | Total dispatch attempts, authorization ID and pacing | The plan has 850 nominal requests. Every retry consumes another attempt. A clean interruption can resume under the same authorization, so a daily quota may spread the run over several days. | OPEN |
| 4 | Operational settings | S5A proposes one worker, temperature 0.7, 60,000 ms timeout, 1,024 maximum output tokens, up to six attempts on explicit rate limits and a pause after three failed repetitions. | OPEN |
| 5 | Pause review and incomplete evidence | Decide who reviews pauses and what happens if ten successes cannot be documented. The no-redraw policy needs confirmation. See [section 4e](#4e-provider-failures-and-replacements), which proposes a change to it. | OPEN |
| 6 | Pilot scope | Must be small, separately identified and excluded from final observations. Its purpose is to check schema validity, token use and failure behavior. | OPEN |
| 7 | Advice provenance | See section 3. | OPEN |
| 8 | Random seeds | See section 4a. Proposal: send and record a distinct seed per repetition. | OPEN |
| 9 | Verbal feedback text | See section 4b. Proposal: save the text in the local run evidence. | OPEN |
| 10 | Reasons for weights and thresholds | See section 4c. | OPEN |
| 11 | Daily quota plan | See section 4d. Proposal: one account, one model and a planned stop before the daily quota runs out. | OPEN |
| 12 | Repository privacy review | A privacy matter in existing tracked content needs a joint decision on the remedy and its scope. Details are kept outside this repository. No change has been made. | OPEN |
| 13 | Provider failures and replacements | See [section 4e](#4e-provider-failures-and-replacements). Proposals: bounded retries for transient server errors, reported replacements for technical failures and a schedule ordered by replicate. | OPEN |

If no suitable free model is available, a local genuine LLM is a possible alternative. It changes the protocol and needs its own review. Simulated output cannot replace live evidence.

## 3. Questions about the advice

1. Who drafted and edited the ten statements, and when?
2. Did an AI tool help? If so, which tool, for what, and is the prompt available?
3. Where did each threshold come from, such as 45% for North and South or 30% for Tel Aviv and Center?
4. Why are the ten rules weighted equally?
5. Did any practitioner take part?

Paper §5.1 generated its 20 advice sentences and its alignment function with Gemini-2.5-Pro. Disclosed AI assistance would therefore be consistent with the paper's method. That observation does not establish how this project's statements were made. The advice file's domain label mentions MDA, while no MDA involvement is evidenced. The file is frozen and unchanged. Use the disclosure wording in [S5A section 5](S5_PREFLIGHT.md) unless better evidence is supplied.

## 4. Protocol questions

**Items 8, 9 and 13 change the frozen implementation or protocol. Both students must review and approve them before any code is edited.** Item 11 may also need a code change. An approved change needs updated tests, a new S5A preflight and updated S4 and S5A documentation. Code hashes are part of the run identity, so all changes must be finished before the final run starts.

### 4a. Random seeds

- The lecturer PDF requires saving the random seeds of random runs.
- The pinned `google-genai` 3.12.0 has an optional `seed` setting. The SDK describes it as a best effort to repeat a response, not a guarantee.
- The live client does not send a seed, and live tasks record none.
- **Proposal:** send a distinct, preassigned seed for each repetition, use it for every request in that repetition and record it with the results.
- Support by the chosen model is **UNVERIFIED**. The pilot should check that the setting is accepted.
- Seeds alone do not prove that repetitions are independent.
- Storing seeds in the task records changes the frozen schedule digest, which then needs approval again.

### 4b. Verbal feedback text

- The run evidence keeps only SHA-256 digests of the verbal feedback. S4 excluded provider text by design. Parsed district proposals are kept.
- **Proposal:** save the feedback text in the local run evidence so the report can quote real examples. The existing response digest can confirm that a quote is unchanged.
- The `runs/` directory is excluded from Git. Review any text before quoting or publishing it, and check the provider terms under item 2.

### 4c. Weights and thresholds

The lecturer PDF requires reasons for priorities or weights. Every reason below is **OPEN**. A reason written now must be labeled as a present justification, not as the original source.

| Choice | Current value | Reason |
|---|---|---|
| Advice rule weights | Ten rules, equal weight | OPEN |
| Elderly weight in Equity-ILP | Residents aged 65+ count 3× in total | OPEN |
| Regional weight in Equity-ILP | North and South count 2× | OPEN |
| A1 | North and South together at least 45% | OPEN |
| A2 | Tel Aviv and Center together at most 30% | OPEN |
| A3 | At least 1 site in every district | OPEN |
| A4 | Match district shares of residents aged 65+, no numeric threshold | OPEN |
| A5 | At least 2 sites in Haifa | OPEN |
| A6 | South at least 2 more sites than Tel Aviv | OPEN |
| A7 | At least 3 sites in North | OPEN |
| A8 | At least 2 sites in Jerusalem | OPEN |
| A9 | Largest and smallest district counts differ by at most 4 | OPEN |
| A10 | At least 2 sites in Center | OPEN |

[S3](S3_VALIDATION.md) records the Equity weights as an approved project preference with no claim of clinical benefit. It gives no reason for the specific values.

### 4d. Daily quota

**Proposal:** use one account and one model for all 850 nominal requests. Run whole repetitions only, one at a time, and stop each day before the quota runs out. A verbal repetition needs 10 requests and a quantitative one needs 5, before retries.

> Repetitions per day = floor((daily request quota − reserve) / 10), treating every repetition as verbal.

The quota is **UNVERIFIED**, so the reserve and the number of days are OPEN. Any per-minute and token limits must also be respected, and other use of the account reduces the quota.

Current behavior that the plan must handle:

- **Quota reached:** an explicit rate-limit rejection is retried up to six attempts in total. The repetition is then recorded as failed and is not redrawn. Every attempt uses the dispatch allowance.
- **Dispatch limit reached during a repetition:** that repetition is also recorded as failed. The limit is fixed for the run, so it needs headroom above 850.
- **Failure limit:** failures accumulate across days. Reaching the limit pauses the run, and resuming does not clear it.
- **Planned stop:** the runner has an internal `stop_after` setting that stops between repetitions, but the command line does not expose it. It also counts the 15 deterministic runs in the first session. Exposing it is a code change.
- **Manual interruption:** stopping during a request leaves an uncertain outcome that blocks a normal resume.
- **Resume identity:** code, settings, package versions and the platform string must stay the same on every day. A system update between days could prevent a resume.
- **Order:** the schedule runs one configuration after another, so a provider-side change between days could affect configurations differently. Report the dates and any returned model revision. Proposal C in section 4e addresses this.

### 4e. Provider failures and replacements

**Current behavior**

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

**Proposals, all OPEN**

- **A. Retries:** allow bounded, logged retries for explicit transient server errors. A timeout fails that repetition only, and the run continues up to the failure limit.
- **B. Replacements:** keep and report every failed repetition. Add replacement replicate IDs until 10 valid ones exist, up to a preset maximum. Replace technical failures only, never because of scores.
- **C. Order:** order the schedule by replicate across all configurations instead of one configuration at a time.

All three change the frozen protocol and need approval by both students before any code is edited. Fix these details before the pilot:

- **For A:** which error codes count as transient, and the retry limit. Each retry uses the dispatch allowance. A timed-out request may still have been processed by the provider.
- **For B:** the maximum number of replacements and an exact list of technical failures. State whether malformed or empty responses count, because they may reflect model behavior. Replacements need requests beyond 850, so items 3 and 11 must allow for them.
- **For C:** the new order changes the frozen schedule digest.

## 5. Pre-pilot code review gate

**Status: OPEN. NOT DONE.** Before the pilot, review these parts line by line:

| Code | Main questions | Reviewer, date, commit and result |
|---|---|---|
| [`src/dispatch.py`](../../src/dispatch.py) | Baseline gate, slot accounting, pauses and limits | OPEN |
| [`src/run_store.py`](../../src/run_store.py) | Run identity, durable journal, claims, receipts and resume | OPEN |
| [`src/experiments.py`](../../src/experiments.py), live path | Authorization, order, stop, failure handling and export | OPEN |
| [`src/solvers/llm_client.py`](../../src/solvers/llm_client.py), live path | Credential handling, request settings, retries, parsing and stored evidence | OPEN |

Do the review after any approved changes, on the exact commit intended for the pilot. If items 8, 9, 11 or 13 change `src/experiment_protocol.py` or other live-run code, include those changes. A later change to reviewed code reopens this gate. Passing tests do not replace the review. The section 1 verification did not include it.

## 6. Gate

The pilot requires all of the following:

1. Recorded answers to items 1–11 and 13, including verified free access.
2. Approval by both students of any implementation change, with tests and preflight repeated.
3. The completed code review in section 5, with its findings resolved.
4. A separate explicit authorization.

The final run needs its own authorization after the pilot is reviewed. Item 12 is independent of the experiments and should be settled promptly.
