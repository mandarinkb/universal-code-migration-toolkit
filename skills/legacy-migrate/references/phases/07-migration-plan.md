# 07 — Semantic mapping and implementation plan (per feature)

**Use:** `universal-language-migration` (semantic mapping), `dependency-mapping`, `target-architecture-design`.

## Steps
1. Write the semantic mapping for the constructs this feature actually uses. For each one: source behavior (with evidence), target equivalent, what differs, how the difference is closed, and which baseline case proves it. Build it from the stack hazard file. A plain syntax-substitution table is not a mapping.
2. Break the work into small tasks. Each task has: ID, objective, files/components, prerequisites, acceptance criteria (naming the baseline case IDs that must pass), tests, risks and rollback, and whether it needs approval.

## Deliverables (`migration/features/<feature>/`)
`LANGUAGE_SEMANTIC_MAPPING.md`, `IMPLEMENTATION_PLAN.md`, `TASK_BREAKDOWN.md`, `ACCEPTANCE_CRITERIA.md`, `ROLLBACK_PLAN.md`.

## Gate
The user approves the plan and any change to schema, URLs, contracts or encoding.
