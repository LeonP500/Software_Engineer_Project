# S4 · Reproducibility and evidence

**Review gate on `work/adham-quality-audit`.** This stage addresses E1–E4 in the [correction plan](CORRECTION_PLAN.md). It preserves the S1 release, S2 decision rules and S3 numerical checks. No live service, full final comparison, report generation or slide generation was run.

## Accepted S3 baseline and two corrections

The owner reported independent S3 acceptance with 107/107 direct regression cases, 160/160 additional enumerated optimization cases, 10,000/10,000 random repair cases, 142/142 reconciled historical rows and successful certified solves on frozen S1. These are independent review results. The S4 suite includes the repository tests. It does not repeat the external enumeration or repair campaigns.

Both additional counterexamples failed first. Previously a supplied schedule silently expanded to include extra groups, and each group could choose its own internally consistent OPT. The following changes close those gaps.

1. `summarize_runs` distinguishes an omitted plan from an explicitly empty plan. Preserve unexpected groups for inspection and fail the publication gate. Materialize missing planned groups. The runner supplies the **entire** schedule, including deterministic methods.
2. The S3 validator now propagates the independently checked Exact problem ID alongside OPT. A primary row requires an eligible Exact-ILP row with certified status, matching solver identity, objective, dual bound, gap and coverage. One radius and requested budget must resolve to one ordered problem identity. One identity must resolve to one optimum across all groups. A mislabeled problem, absent certificate or conflict blocks publication, even if the submitted ratios and bounds agree internally. The separately labeled minimum policy has no primary ratio. S3 success statistics still exclude invalid observations.

The aggregation fixture now supplies an Exact row for a successful standalone LEG comparison. A group containing only self-reported reference numbers is insufficient. See `tests/test_aggregation.py`, especially `test_unplanned_group_rejected` and `test_cross_group_reference_must_match_exact`.

## Execution modes

Use the repository root with the pinned environment. The default output root is `runs/`, ignored by Git. A fresh run creates a new mode directory and random run ID. Exports have separate, exclusive names. The historical `results/` tree, data, documentation and Git metadata are protected output locations.

| Mode | Inputs, activity and permitted interpretation |
|---|---|
| `archive` (default) | Pin the original 1,082-site CSV, advice and historical raw results by SHA-256. Recompute the 142 final observations at their stored precision. No solver, model, cache promotion, claim of provider activity or retroactive certificate |
| `simulation` | Local S2 simulator with an actual RNG seed for each stochastic task. Only offline simulation evidence |
| `scripted` | Fixed local proposal and feedback fixtures. Replicate IDs identify protocol tests. Repeated fixtures do not constitute independent experimental observations |
| `replay` | Read the specified S4 manifest and validated journal. Use original backend labels and original elapsed measurements, with separate replay accounting. No provider, client factory or optimization. Missing or suspect records stop the replay |
| `live` | Requires an explicit model, live mode, affirmative authorization and an environment credential. The standalone demonstration uses the same gate and journal. A live resume also requires explicit authorization. No automatic fallback between modes |

Offline commands with the virtual environment active follow.

```sh
python scripts/run_experiments.py
python scripts/run_experiments.py --mode simulation --dry-run
python scripts/run_experiments.py --mode scripted --profile rehearsal --runs 2 --iterations 2 --workers 3
python scripts/run_experiments.py --mode replay --source runs/scripted/RUN_ID
```

Replace `RUN_ID` with the printed ID. To resume an incomplete but clean run, repeat its original options with `--source` pointing to that run. A worker count can change. A new experiment without a source always gets a new identity. Dry planning verifies frozen inputs and counts tasks without executing them. A dry replay validates the source without exporting. The default archive and S4 replay cannot upgrade legacy records to live evidence.

## Identity, protocol and timing

`src/run_store.py` loads `data/frozen/s1-2024-v1/localities.csv` explicitly for all corrected modes. Its SHA-256 remains `50cf0749aef3d0fb14b53861474258e92241006da29ca59aab2eaed20fc44e85`. The 1,219 ordered IDs, 10,963,973 represented weight and inclusive neighborhood hashes are checked against S1 at each planned radius. The ordered site records include coordinates. The manifest includes hashes of the actual weight array, parsed advice including thresholds, original advice file, Python implementation and CLI, prompt source and version. The S1 demographic date, representation and licensing limitations remain in [S1_FROZEN.md](S1_FROZEN.md).

`src/experiment_protocol.py` separates a task from its figure memberships. SHA-256 of canonical JSON binds each execution to its run manifest and task. This includes the schedule, backend, model, provider, temperature, retry and pacing settings, implementation, Python/platform and package versions, solver, policy, input hashes, method, radius, budget, α, β, iteration count, replicate and actual seed where applicable. A changed environment or implementation can intentionally prevent reuse. Keep the original environment and checkout for later replay.

- The simulator uses base seed plus zero-based replicate offset. LEG replicate IDs start at one. Deterministic methods have replicate ID zero and no seed. Scripted and live tasks have no RNG seed. Live requests use separate client instances per task and no provider seed argument. Request separation cannot establish statistical independence.
- The α = 1 endpoint is one Greedy execution at the default problem. It retains the deterministic backend, time and sample size. It represents a baseline. S2 permits different choices on guided ties. Figure memberships reuse execution IDs without multiplying observations. A dry plan with ten repetitions gives 142 figure rows, 105 distinct executions, 37 reuses and five distinct Exact references.
- Each fresh execution uses a monotonic wall clock from solver dispatch through result construction. Client creation, pacing, feedback, retries and durable request logging fall within that boundary. Measure and subtract nested numerical validation once. The start claim and terminal write, input preprocessing, journal reading, record checks and replay are outside solver time. The metadata records preprocessing, new execution, new validation and replay costs. Concurrent sums are worker times and need not equal elapsed session time. No cache hit is assigned a fresh solver time. Runtime comparability still depends on hardware, libraries, warm caches and worker settings.
- `complete` in run metadata means every planned identity reached a terminal state. Check failure counts separately. Group completeness additionally requires valid observations, matching references and sufficient repetitions. Scripted and reduced profiles cannot pass publication. A simulation gate applies only to explicitly labeled simulation results.

## Durable execution and failure handling

Each run has a canonical `manifest.json`, a hash-chained `journal.jsonl`, exclusive per-execution `claims/` and terminal `receipts/`. A Linux advisory file lock excludes other writers, and a thread lock serializes journal writes within the process. A claim and start event are persisted before execution. A request event is flushed and synced before dispatch. The receipt independently binds that execution's complete event sequence. The runner checks the source before new work, including when multiple workers are requested.

Reject duplicate JSON keys, noncanonical or truncated lines, inconsistent chain links, unplanned IDs, misplaced or duplicate terminal events, changed receipts, altered settings, invalid booleans, wrong solver evidence, different reference result digests, missing calls or history, unexpected fields and stale numerical claims. Reconstruct typed results and rerun S3 validation, including the full proposal, repair and realization trajectory. Compare recomputed derived fields against the saved values. CSVs are exports, never authoritative resume inputs.

A clean stop between executions permits remaining tasks to run. A terminal failure is retained and counted once. An unfinished claim or request has uncertain outcome. Stop without automatically resending it, preserve the files and reconcile the external evidence before any decision to authorize new work. Serial dispatch does not queue future tasks. Parallel dispatch limits outstanding jobs to the worker count. Already-running work may finish during interruption. Local checksums detect corruption and disagreement. They are neither signed attestations nor protection against a party rewriting all evidence. These filesystem guarantees assume local Linux locking and sync semantics.

## Request evidence and output labels

`RecordedClient` logs UTC times, operation, iteration, attempt, prompt digest and outcome. Received text has a SHA-256 digest. Live response IDs are hashed when supplied. An allowlist retains model revision and available token counts. Missing fields stay unavailable. There are no stored API keys, raw request bodies, raw response text or provider exception messages. The checkpoint stores parsed district proposals, repair notes, repaired and realized allocations, all iteration metrics and digests of feedback summaries. The digest of the complete response is distinct from that of the summary.

An explicit rate-limit rejection is eligible for bounded retry. The live SDK is configured for one attempt per wrapper dispatch. Other transport failures are uncertain. Empty, malformed, partial or exhausted requests become visible failures. No substitute repetition is generated. Request counts refer to wrapper dispatches, not invoices. **Exactly-once external billing cannot be guaranteed.** No live provider behavior or billing was tested.

Raw rows distinguish source mode, backend, replicate, RNG seed, execution ID, cache hit and reused membership. Summary rows, figures and map legends carry the evidence label. Mixed or inconsistent backend labels fail. The map uses the actual budget and current population. The historical PDF and presentation builders contain fixed live narratives and speaker notes. They reject simulation, scripted, uncertified archive and incompatible dataset inputs before generation. The templates still require later scientific and editorial review. The original report, slides, maps and figures remain unchanged.

## Verification evidence

| Check | Status and evidence |
|---|---|
| Offline regression suite | **PASS** · Python 3.12.3, `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider` with temporary Matplotlib configuration. 125 passed in 49.05 s, including 18 added cases. `git diff --check` passed |
| Historical reconciliation | **PASS** · 142/142 final rows at original precision. Archived OPT and provider provenance remain **UNVERIFIED** |
| Identity and corruption | **PASS** · `test_checkpoint_mismatch_and_corruption` changes order, coordinate, advice, prompt, terminal fields, metrics, OPT, notes and history. It also exercises duplicate keys, duplicate terminal entries and truncation. Selected semantic mutations are tested even after recomputing the local checksums |
| Isolation, timing and decisions | **PASS** · `test_resume_and_backend_isolation`, `test_alpha_one_provenance`, exclusive writer, seed mismatch, fresh-run separation and failed-solver replay tests |
| Provider failures and safeguards | **PASS** · Instrumented offline calls cover malformed JSON, missing districts, empty responses, retry success, exhaustion, timeout, redaction, authorization denial and interruption during a request. A mid-request interruption left one dispatch and no automatic redraw |
| Presentation safeguards | **PASS** · `test_simulated_publication_labels` checks both offline backends, label consistency, temporary HTML legends and refusal by both historical generators before output |
| External and full-scale behavior | **UNVERIFIED** · No live call, external billing, independence study, full final benchmark, performance claim or final submission generation |

### Independent offline rehearsal

The additional isolated run used frozen S1 at 15 km, budget 2, two scripted replicates and two iterations. It tested execution mechanics only. A serial pause after four completed executions was followed by a three-worker resume and read-only replay.

| Phase | Fresh executions | Validated hits | Scripted requests | External attempts |
|---|---:|---:|---:|---:|
| Initial partial run | 4 | 0 | 4 | 0 |
| Resume | 3 | 4 | 8 | 0 |
| Replay | 0 | 7 | 0 | 0 |

Seven unique executions produced ten rows, including three reused memberships. No executions failed. A separate calculation read the terminal records by execution ID, used Python's `statistics.mean` and `statistics.stdev` and checked six metrics in seven groups. All **84/84** mean and sample dispersion checks matched, including undefined singleton dispersion. Replay left the journal byte-identical and produced the same summary. Its SHA-256 was `541367d0cec0090aae525b91372f8237f1568c9c5d5daa7477bc4ed358a88906`. Temporary evidence was written outside the repository under `/tmp/leg-s4.ZFeNMWWg/final/`. Temporary files may expire.

The pre-S4 inventory covered 85 files. Twelve existing code, test, README and ignore files changed. The remaining 73 retained their hashes. New files are the three protocol, storage and publication modules, the S4 test file and this document.

## S5 handoff

**Stop for independent S4 review.** No S5 run or scientific result selection has begun. Before collecting final observations, obtain owner approval of the backend, provider/model availability, request and cost limits, independent-request protocol, iterations, replication count, timing conditions and handling of uncertainty. Freeze the protocol before examining outcomes. Keep live evidence separate from simulation and historical rows. The S1 geography and corrected S3 objectives require fresh matched references for any future corrected comparisons.
