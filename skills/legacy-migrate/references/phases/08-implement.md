# 08 — Implement one approved task

**Use:** `universal-language-migration`, `target-architecture-design`.
**Inputs:** approved architecture (06) and plan (07), resolved rules (04), baseline (05). If any is missing or contradictory, stop and ask.

## Steps
1. Confirm the task ID and its scope with the plan.
2. Follow target repository conventions.
3. Implement only that task. Write the tests next to the code, and include the hazard cases from the mapping as unit tests.
4. Run the formatter, linter/static analysis and tests. Then run `../behavior-parity-testing/scripts/http_parity.py capture` against the target for this task's baseline cases and `http_parity.py diff` against the source capture. Early diffs are cheap to fix.
5. Keep the source read-only. Make no unrelated refactors.
6. Append to `IMPLEMENTATION_LOG.md`: files changed, commands run with results, deviations, known limits. Update `STATUS.md`.

Report a test as passing only if you actually ran it.

## Close
Next is 08.1 (review) for this task, then the next task, or 09 once all tasks are done.
