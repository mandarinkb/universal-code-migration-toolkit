---
name: business-logic-extraction
description: Extract the business rules a legacy feature actually implements — validations, calculations, rounding, state transitions, authorization, error and side-effect behavior, including odd-but-observable quirks — into evidence-backed rule records with confidence and owner questions. Use before migrating or rewriting a feature, when someone asks 'what does this old code really do', or when behavior is unclear or undocumented.
---

# Business Logic Extraction

## Mission
Describe what the system does, independent of how the source language happens to implement it.

## Process
1. Define one feature boundary and its entry points.
2. Trace the full execution path, including middleware, validation, services, persistence, and external integrations.
3. Extract rules for:
   - Inputs, defaults, normalization, and validation
   - Authorization and ownership checks
   - Decisions, formulas, rounding, thresholds, and limits
   - State transitions and invariants
   - Database writes, transaction boundaries, locking
   - Events, notifications, files, and external calls
   - Error conditions, retries, idempotency, and ordering
4. Inspect edge semantics from the source language/runtime that can affect results.
   For legacy web stacks, go through the matching hazard file in `../legacy-migrate/references/legacy-web/` (loose comparison, `"0"` falsy, banker's rounding, NULL-as-0, lenient date parsing, byte-length strings, Thai encoding/Buddhist years) and pin down the actual behavior for each one the feature touches.
   For logic inside stored procedures and triggers, follow `../legacy-migrate/references/database/db-logic-migration.md` §5. Error paths, which writes survive an error, and the result-set contract are rules too.
5. Separate intended policy from observed implementation quirks.
6. Attach evidence to each rule and identify unresolved questions.

## Rule record
Use this shape:

| Field | Meaning |
|---|---|
| ID | Stable identifier, e.g. BR-001 |
| Rule | Plain-language behavior |
| Trigger/input | When it applies |
| Preconditions | Required state/permissions |
| Decision | Validation/calculation/branch |
| Outcome | Response or state change |
| Side effects | DB/events/external calls |
| Failure behavior | Error/status/rollback |
| Evidence | Path, symbol, lines |
| Status | CONFIRMED / AMBIGUOUS / ASSUMED / NEEDS_OWNER |
| Confidence | HIGH / MEDIUM / LOW |

## Important distinctions
- A source-code branch is not automatically a business rule.
- A strange behavior may be an externally relied-upon legacy behavior; do not silently correct it.
- Do not infer missing rules from what would be conventional.
- Do not fabricate rules when execution or evidence is unavailable.

## Outputs
Create business rules, decision log, test matrix, and owner questions for the selected feature. No source modifications.
