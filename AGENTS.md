# AGENTS.md — LEG-Israel project instructions

**Short overview for people and AI tools:** [docs/HANDOFF.md](docs/HANDOFF.md)

Applies to the repository and every coding/AI agent working on it. Both teammates remain responsible for correctness, understanding and academic integrity.

## 1. Mandatory context

Before changing files, read [PROJECT_STATUS.md](PROJECT_STATUS.md), the [correction plan](docs/quality-audit/CORRECTION_PLAN.md), [requirements matrix](docs/quality-audit/REQUIREMENTS_MATRIX.md), relevant stage evidence and the original lecturer instructions and paper when needed. Use the current source documents as authority; resolve contradictions explicitly with the students. Aim for high quality, not a guaranteed grade. Do only the authorized task; use relevant skills rather than unrelated toolchains.

## 2. Git and teammate safety

- Work on `work/adham-quality-audit` unless the owner explicitly assigns another branch. Confirm current branch, remote, commit, and working-tree state before edits. Fetch and fast-forward only on a clean tree before starting; if branches diverge or edits overlap, pause and coordinate rather than overwrite.
- Preserve original `main`, historical evidence, approved frozen data, and other teammates' work. No force push, destructive reset, merge into main or submission without explicit authorization.
- After implementation and verification, update the documentation below and obtain the applicable review/approval. Commit and push only approved changes on the assigned branch (unless the current task expressly says stop before commit/push). Verify remote head and give the commit/link. Do not interrupt an active agent or assume its status.
- The repository is public. Never commit credentials, private settings, personal identifiers in new documentation, local environments, unreviewed run outputs, or source material with unresolved redistribution permission. Keep raw/derived data provenance and licensing limits honest. Escalate a conflict with existing tracked material; never silently delete it.

## 3. Verification and scientific controls

- Independently verify assumptions and constraint/metric calculations, run appropriate regression tests and reproductions in the pinned environment. Record exact command, counts, versions when relevant, and result. Separate PASS, PARTIAL, FAIL, UNVERIFIED and NOT RUN. Do not infer a completed check from a skipped one or report numerical results that were not measured.
- Preserve the frozen protocol and evidence identity. Changes to data, algorithms, advice, constraints, model/provider, seeds, runs or parameter settings require a reasoned review and explicit authorization when they affect scientific scope. Observe the fair-comparison, solver-certification, reproducibility and no-redraw policies in reviewed stage docs.
- Owner budget is **$0**. No genuine external model request, billing activation, paid service, or full live run without explicit task-specific authorization and verified free-tier eligibility/limits. Never output secrets. Use fake/scripted clients for offline tests. Record genuine, simulated, scripted and archived evidence separately.
- Do not reuse historical report/plots/checkpoints as if they were results on the frozen dataset; regenerate release materials only from approved evidence. Treat hypothetical stakeholder advice as such absent verified expert provenance.
- If uncertain about a requirement, stop at the relevant gate and ask. Keep factual claims, limitations, and all unresolved issues visible. Both students must understand and review the full system. Do not invent contributions, human reviews, or AI usage.

## 4. Mandatory living documentation after every task

1. Update [PROJECT_STATUS.md](PROJECT_STATUS.md): stage status, accomplishments, why the change was needed, validation evidence, blockers and next action. Append a dated update-log entry identifying the actor/tool and actual work, evidence, and approval state.
2. Update the **current dispositions** in [REQUIREMENTS_MATRIX.md](docs/quality-audit/REQUIREMENTS_MATRIX.md) for affected requirements. Preserve the original baseline assessment and historic evidence. No unsupported PASS.
3. Add or update the relevant stage note in `docs/quality-audit/` with exact changes, reasons, acceptance criteria, tests, results, limitations and handoff. Update the correction plan only through an explicitly reviewed scope change; do not rewrite prior audit history. Keep README commands/links accurate when an interface changes.
4. Include these updates in the same approved milestone commit where practical. Report resulting commit, changed files, PASS/FAIL/UNVERIFIED checks, known limitations, and remaining work. Final report must disclose actual AI assistance and human verification.

Documentation-only tasks use link/content/diff and integrity checks rather than pretending to rerun unchanged code. If a full test suite is not rerun, say so.
