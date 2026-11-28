# 02 — Analyze the source system

**Use:** `universal-code-analysis` (method, evidence standard, output format).
**Also read:** the legacy-web hazard file for this stack, and `thai-locale.md` if relevant.

## Steps
1. Follow `universal-code-analysis` end to end.
2. Run `scripts/detect_encoding.py <source-root> --report migration/analysis/ENCODING_SCAN.md` and fold the findings into the semantics document.
3. For a legacy web system, also inventory:
   - Every URL entry point: front controller, or every directly reachable `.php` / `.asp` / `.jsp` / `.cgi` file. In page-per-file apps, each file is an entry point.
   - Includes/requires and how they are resolved, including dynamic includes
   - Session usage (keys read and written, timeout, storage) and cookies set
   - Global/application state (`$GLOBALS`, `Application(...)`, servlet context, static fields)
   - SQL: where it is built, whether by string concatenation, and which tables each page touches
   - Output that is not HTML: CSV/Excel exports, PDFs, emails, files written to disk
4. **Database logic**: query the catalog for procedures, functions, triggers, packages, views and DB jobs, even if the app code looks like plain SQL. If any exist, follow `references/database/db-logic-migration.md` §2 and the dialect file, and produce `migration/analysis/DB_OBJECTS.md`.
5. Go through each item in the hazard file and record which ones this codebase actually uses, with evidence. Skip the ones that don't apply and say so.

## Deliverables (`migration/analysis/`)
`SYSTEM_OVERVIEW.md`, `SOURCE_ARCHITECTURE.md`, `LANGUAGE_RUNTIME_SEMANTICS.md` (with the hazard checklist), `FRAMEWORKS_AND_LIBRARIES.md`, `DATA_AND_INTEGRATIONS.md`, `TESTING_AND_OPERATIONS.md`, `TECHNICAL_RISKS.md`, `ENCODING_SCAN.md`, and `DB_OBJECTS.md` when DB logic exists.

## Close
No gate. Present the top risks and go to 03.
