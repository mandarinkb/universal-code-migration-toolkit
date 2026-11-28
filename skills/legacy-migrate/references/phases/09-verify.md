# 09 — Verify parity (per feature)

**Use:** `behavior-parity-testing` (classification, verdict).
**Scripts:** `../behavior-parity-testing/scripts/http_parity.py` and `table_diff.py`, relative to this skill's directory.

## Steps
1. Reset the fixture DB, run `http_parity.py capture` against the target with the same `cases.json`, and snapshot the same tables.
2. Run `http_parity.py diff` (responses) and `table_diff.py` (DB state) against the source baseline, using the same `normalize.json`. If you need a new normalization rule now, justify it. A rule added just to make a diff disappear is hiding a regression.
3. Classify every difference: EXPECTED_IMPLEMENTATION_DIFFERENCE / APPROVED_BEHAVIOR_CHANGE / REGRESSION / INCONCLUSIVE / UNVERIFIED.
4. Give the verdict: PROVEN / PARTIALLY_PROVEN / NOT_PROVEN. UNVERIFIED baseline cases cap the verdict at PARTIALLY_PROVEN.

## Deliverables (`migration/features/<feature>/`)
`PARITY_REPORT.md`, `parity/` (script outputs), `REMAINING_GAPS.md`.

Do not change the implementation to make diffs go away without approval. Explain the root cause first.

## Gate
The user accepts the verdict and any remaining gaps.
