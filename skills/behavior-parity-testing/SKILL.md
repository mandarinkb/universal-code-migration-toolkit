---
name: behavior-parity-testing
description: Prove (or disprove) that a migrated system behaves like the legacy one by capturing golden-master baselines from the running source and diffing source vs target. Includes ready scripts for HTTP request/response capture and diff (sessions, redirects, TIS-620/UTF-8 aware) and for DB table snapshot diffs (NULL vs empty kept distinct). Use when capturing legacy behavior before a rewrite, writing characterization tests for code with no tests, comparing old vs new outputs, or producing a parity verdict.
---

# Behavior Parity Testing

## Mission
Show, with executed evidence, whether the target preserves the required observable behavior. Parity cannot be stronger than the baseline it is compared against.

## Baseline first
Use executable source behavior, not assumptions or documentation alone. Record the source version, environment, commands, fixtures, dependency versions and outputs. To get a legacy web system running for this, see `references/running-legacy-locally.md`. If it cannot run at all, the affected cases are `UNVERIFIED`.

## Tooling (Python 3.8+, stdlib only)
- `scripts/http_parity.py capture | diff`: runs `cases.json` against a base URL with a cookie jar per case, records status, headers, cookies and raw body without following redirects, then diffs two captures after decoding each side with its own charset and applying documented normalization rules.
- `scripts/table_diff.py`: compares CSV/TSV table dumps by key column, ignoring row order, keeping NULL ≠ `''`, and supporting a cp874 source encoding.

Read `references/http-golden-master.md` for the full workflow, the `cases.json` / `normalize.json` formats and the determinism check. For non-HTTP systems (batch jobs, CLIs, libraries), apply the same idea: identical inputs, captured outputs and side effects, and a documented diff.

## Case coverage
Consider:
- Typical valid cases
- Boundaries and limits
- Missing/null/empty/malformed values
- Invalid states and transitions
- Authentication/authorization
- Database constraints and rollback
- External dependency success/failure/timeout
- Retries, duplicate requests, idempotency
- Concurrency, ordering, race conditions
- Numeric precision, date/time, timezone, encoding
- The stack-specific hazards the feature touches (`../legacy-migrate/references/legacy-web/`)

## Determinism check
Capture the source twice from the same fixture state and diff the two runs. Whatever differs is nondeterministic. Normalize exactly those fields, each with a written reason. Normalize nothing else. Never normalize meaningful business values.

## Differential comparison
Run equivalent logical inputs against source and target, with controlled external dependencies and sanitized fixtures. Compare:
- Responses and contracts (status, redirects, headers, cookies, body)
- Business decisions and calculated values
- State transitions and persisted state (table snapshots)
- Errors and status behavior
- Events and external side effects (mail sandbox, stubbed APIs, files)
- Ordering, retries and idempotency

## Classification
- EXPECTED_IMPLEMENTATION_DIFFERENCE
- APPROVED_BEHAVIOR_CHANGE
- REGRESSION
- INCONCLUSIVE
- UNVERIFIED

## Verdict
- PROVEN: required observable behavior has adequate evidence and no unexplained regression.
- PARTIALLY_PROVEN: meaningful coverage or evidence is still incomplete (including any UNVERIFIED baseline case).
- NOT_PROVEN: a material regression or an unexplained difference exists.

## Reporting
For every mismatch, give the input, source result, target result, classification, likely root cause, evidence, severity and next action. The script reports are raw input to this. They are not the verdict.

Never invent expected results. Never hide a mismatch. Do not change the implementation to make a diff disappear without authorization.
