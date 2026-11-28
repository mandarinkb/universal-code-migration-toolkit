# 05 — Capture the source baseline (per feature)

**Use:** `behavior-parity-testing`, especially its golden-master workflow (`references/http-golden-master.md`).
**Scripts:** `../behavior-parity-testing/scripts/http_parity.py` and `table_diff.py`, relative to this skill's directory.

## Steps
1. Get the legacy system running somewhere safe (see `../behavior-parity-testing/references/running-legacy-locally.md`). Before running anything, agree with the user where (local Docker, a VM, a staging copy) and with which data.
2. Turn the test matrix from 04 into concrete cases in `baseline/cases.json` (the format is in `behavior-parity-testing`). Cover every rule, plus the stack hazards that apply.
3. Reset the DB to a known fixture, run `http_parity.py capture` against the source, and snapshot the affected tables after each stateful case (`table_diff.py` compares these later).
4. For each procedure the feature calls, also capture it at the DB boundary: call it through the engine CLI (recipes in `references/database/<dialect>.md`), save the result sets, OUT params, return codes and errors as TSV, and snapshot the written tables (including audit and log tables touched by triggers). See `db-logic-migration.md` §6.
5. Run the capture twice. Whatever differs between two source runs is nondeterministic: write a normalization rule for it and explain why. Do not normalize anything else.
6. Any case you could not execute stays `UNVERIFIED` with the reason. Never write an expected result by hand from reading the code and call it a baseline.

## Deliverables (`migration/features/<feature>/baseline/`)
`cases.json`, `normalize.json`, `source-capture/` (the script's output), `db-after/` snapshots, `FIXTURES.md` (how to rebuild the fixture DB), `EXECUTION_REPORT.md` (environment, versions, commands, what ran, what could not).

## Close
No gate, but if more than a few rules are UNVERIFIED, say so plainly. Parity in phase 09 can be no stronger than this baseline.
