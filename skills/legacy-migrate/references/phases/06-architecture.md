# 06 — Target architecture (per feature)

**Use:** `target-architecture-design`, `universal-language-migration`.
**Also read:** `references/legacy-web/web-cutover.md`, because the design has to allow old and new to run side by side.

## Steps
1. Follow `target-architecture-design` using the target the user chose.
2. Decide explicitly, and record as ADRs:
   - **UI layer:** keep server-rendered HTML with the same URLs and form field names (safest), or split into API + frontend (only with an approved behavior change, because it changes what is observable).
   - **Data:** share the legacy DB during the transition (usual) or migrate data. If shared, the target must read and write the legacy encoding, types and conventions (empty string vs NULL, `0000-00-00` dates, TIS-620 bytes, …).
   - **Session/auth bridging** while both systems serve traffic.
3. For DB logic: decide per object whether it moves, stays, or becomes one set-based SQL statement in a repository, and record for each trigger whether it stays or is disabled at cutover (`references/database/db-logic-migration.md` §4 and §7).
4. Explain how each hazard identified in 04 is represented in the target.

## Deliverables (`migration/features/<feature>/`)
`TARGET_ARCHITECTURE.md`, `DOMAIN_MODEL.md`, `PACKAGE_DESIGN.md`, `DATA_MAPPING.md`, `API_AND_EVENT_CONTRACTS.md`, `ADRS/` (from `templates/ADR_TEMPLATE.md`).

## Gate
The user approves the architecture. Do not implement before that.
