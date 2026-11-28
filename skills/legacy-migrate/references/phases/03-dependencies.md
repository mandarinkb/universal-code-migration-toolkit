# 03 — Dependencies and migration boundaries

**Use:** `dependency-mapping`.

## Steps
1. Follow `dependency-mapping`.
2. For legacy web, the hidden couplings to look for are pages that share session keys, include files that set globals other pages read, tables written by several features, and cron or batch scripts that touch the same data as the web pages.
3. Extend the map through the database: endpoint → procedure → nested procedures → tables → triggers → their writes, and record every *other* caller (jobs, reports, other systems). See `references/database/db-logic-migration.md` §3.
4. Propose a migration order. Prefer starting with a feature that has clear URLs, few writes, and little shared session state. A read-only report page is often a good pilot.

## Deliverables (`migration/dependencies/`)
`DEPENDENCY_MAP.md` (Mermaid where useful), `FEATURE_CANDIDATES.md`, `MIGRATION_SEQUENCE.md`, `SHARED_COMPONENTS.md`.

## Gate
The user chooses the first feature. Record it in `STATUS.md` and create `migration/features/<feature>/FEATURE.md` from `templates/FEATURE_TEMPLATE.md`.
