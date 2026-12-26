# CLAUDE.md — LEG-Israel Claude Code handoff

@AGENTS.md

Follow the imported shared rules. AGENTS.md is the single source of agent policy; this file adds Claude-specific workflow only. Neither file replaces the lecturer's instructions or the paper.

## Session startup

- Open the existing WSL repository `~/software_engineering_project/leg-israel`, not the old HealthAlloc starter or KarGo. Work on `work/adham-quality-audit`, remote `LeonP500/Software_Engineer_Project`. Confirm clean Git status, branch, HEAD and remote before edits; coordinate with Leon and stop if another agent is editing the same checkout.
- Read PROJECT_STATUS.md first, then the pertinent rows of docs/quality-audit/REQUIREMENTS_MATRIX.md and the relevant stage in CORRECTION_PLAN.md. Consult the newer lecturer PDF, original DOCX and AIFQ1928.pdf directly to resolve any uncertainties. Re-read relevant source passages before claiming compliance or mathematical guarantees.
- For a fresh handoff, start with read-only verification and present a short evidence-backed result before changing anything. Do not redo S0–S5B from scratch or treat earlier test reports as your own execution. The authoritative current milestone and pending approvals are in PROJECT_STATUS.md.
- Verify the WSL Python 3.12 environment, pinned dependencies, frozen manifest, hand-checked toy and offline regression suite. Run offline commands with `PYTHON_DOTENV_DISABLED=1`, e.g. `.venv/bin/python -B -m pytest -q -p no:cacheprovider`; use a temporary MPLCONFIGDIR if needed. Record actual counts, timings and failures, and label checks NOT RUN if skipped.

## Execution and approvals

- Start in plan mode for scientific changes or a new milestone; keep normal permissions and do not bypass approval safeguards. Work on one bounded authorized milestone at a time. Stop at scientific, privacy, cost or release gates. Routine offline verification is permitted within the assigned task.
- The corrected benchmark uses the approved frozen S1 data. Never change data, advice, alpha/beta semantics, constraints, metrics, model or collection plan silently. Keep source texts, historical outputs and all prior evidence intact.
- The experiments are finished. The pilot ran on 25 December 2026 and the final run ended on 26 December 2026. No new live request is authorized. Do not change `src/` (except `src/visualization.py`), `scripts/run_experiments.py`, `data/` or `final/results/`, because this would block the replay. Verify current status in PROJECT_STATUS.md before proceeding. Owner experiment/API budget is $0.
- Claude's already authorized subscription is for development and review, not a research-provider authorization. Do not enable usage credits, add API keys or use any paid provider, external experiment request, synthetic replacement presented as live evidence, or subscription automation as a substitute for the approved research protocol. If access is unavailable, propose defensible alternatives for explicit review, not fabricated results.
- Never push to main, force push, merge, publish unreviewed artifacts or submit. Commit/push approved changes only to the audit branch, verify the remote, and keep Leon informed. Do not publish private identifiers, secrets or source files lacking reuse permission.

## Handoff and independent review

- Update PROJECT_STATUS.md, current dispositions in REQUIREMENTS_MATRIX.md and relevant stage documentation on each task. Record actual Claude Code/Claude Chat involvement and human verification separately. Preserve all earlier evidence and limitations. Include code/version/dataset identity, commands, results, approval state, and next action. Before usage exhaustion, leave a clear restart point.
- Use Claude Chat only as a separate, read-only reviewer of the synchronized audit branch and authoritative permitted sources. Provide the exact reviewed commit SHA and changed files; never assume web chat has local files, current commits, execution logs or unpushed changes. Model agreement is not independent proof: reproduce key calculations and tests; both students review and understand the system.
- Use the strongest verified evidence for the typed English report (10 total pages, section caps 1/3/4/2), presentation (3–5 minutes per student), and final single ZIP. Re-check the lecturer instructions and current requirements at release. Focus on correctness and clear analysis, not a promised grade.
