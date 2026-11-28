# 04 — Extract business rules (per feature)

**Use:** `business-logic-extraction` (rule record format, statuses).
**Inputs:** the feature boundary from 03, the analysis from 02, the stack hazard file.

## Steps
1. Follow `business-logic-extraction` for the selected feature only.
2. For each hazard from the stack file that this feature touches (loose comparison, rounding, empty-string-vs-null, date parsing, encoding, …), write a rule or note that pins down the actual behavior. These rules feed the baseline cases in 05.
3. For procedures and triggers on the feature's path, also extract the error paths (and which writes survive them), the result-set/OUT-parameter contract, frozen settings (`sql_mode`, `ANSI_NULLS`) and locking hints (`db-logic-migration.md` §5 and the dialect file).
4. Record observable quirks as rules with status `CONFIRMED` or `AMBIGUOUS`, never as bugs to fix. If one looks wrong, add an owner question to `OPEN_QUESTIONS.md`.

## Deliverables (`migration/features/<feature>/`)
`BUSINESS_RULES.md`, `BUSINESS_DECISIONS.md`, `BUSINESS_RULE_TEST_MATRIX.md` (rule ID → planned test case IDs), `OPEN_QUESTIONS.md`.

## Gate
Stop. Every rule marked `AMBIGUOUS` or `NEEDS_OWNER` that affects money, permissions, data integrity or an external contract needs a human answer before you continue. Others can be carried forward if they are listed explicitly.
