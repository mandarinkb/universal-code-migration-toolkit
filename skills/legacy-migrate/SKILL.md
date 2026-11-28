---
name: legacy-migrate
description: Entry point for converting, porting, rewriting or modernizing legacy code into another programming language while preserving behavior — including business logic in stored procedures and triggers (T-SQL, PL/SQL, MySQL, PL/pgSQL) — e.g. PHP 5 → Go, Classic ASP → C#, JSP/Struts → Spring Boot or Kotlin, Perl CGI → Python, or any other pair the user names. Drives a phased, resumable workflow (analyze → extract rules → capture baseline → design → plan → implement → verify parity → release) and tracks progress in migration/STATUS.md. Use this whenever the user wants to migrate, convert, translate, port or rewrite an existing system or feature into a different language or framework (including Thai requests such as "แปลงโค้ด", "ย้ายระบบเก่า", "เขียนใหม่เป็นภาษา…"), asks to continue an ongoing migration, or asks "what's the next migration step" — even if they only say "convert this file to Go".
---

# Legacy Migrate

Moving a legacy system to a new language goes wrong in predictable ways: the code gets translated line by line, quirks that users actually depend on are quietly "fixed", nobody captures what the old system really did, and the parity claim at the end rests on nothing. This skill prevents that by walking through fixed phases, each with a deliverable and an approval gate, and by keeping state on disk so work can stop and resume across sessions.

The user always chooses the target language and framework. Never pick one for them; if it is missing, ask.

## Companion skills

Each phase leans on one of these sibling skills for *how* to do the work. This skill decides *what* comes next. Load the companion when its phase starts:

| Skill | Used in phases |
|---|---|
| `universal-code-analysis` | 02 |
| `dependency-mapping` | 03, 07 |
| `business-logic-extraction` | 04 |
| `behavior-parity-testing` | 05, 09, 10 |
| `target-architecture-design` | 06, 07, 10 |
| `universal-language-migration` | 06, 07, 08, 09 |

## Step 1 — Find where we are

1. Look for `migration/STATUS.md` in the workspace.
   - **Missing** → this is a new migration; start at phase 00.
   - **Present** → read it. Resume at the recorded current phase and feature. Check that the previous phase's gate shows an approval before you go past it.
2. If the user asked for a specific phase ("verify the invoice feature"), go there, but first check that the phase's inputs exist (listed in each phase file). If they are missing, say which ones and offer to produce them first.

## Step 2 — Choose the track

**Full track** (default): a web application, a service, anything with a database, sessions, money, permissions, or more than a handful of files. Run phases 00–10 per feature.

**Lite track**: a single self-contained script or a small pure module (no DB writes, no sessions, no external calls) and the user wants it done quickly. Collapse the work into one folder `migration/lite/<name>/` with just:
- `ANALYSIS_AND_RULES.md` (phases 02 + 04 condensed, including the legacy-stack hazards that apply)
- `BASELINE.md` + captured cases (phase 05; still execute the source if at all possible)
- `MAPPING_AND_PLAN.md` (phases 06 + 07 condensed)
- `PARITY_REPORT.md` (phase 09)

The lite track still keeps three gates: rules approved, plan approved, parity reported honestly. Say which track you are using and why. Move up to the full track the moment you find DB writes, sessions, auth, or shared state.

## Step 3 — Run the phase

Read only the phase file you need, from `references/phases/`:

| Phase | File | Gate (needs human approval before the next phase) |
|---|---|---|
| 00 Initialize | `00-initialize.md` | — |
| 01 Configure | `01-configure.md` | Source/target languages, versions, paths confirmed |
| 02 Analyze | `02-analyze.md` | — |
| 03 Dependencies | `03-dependencies.md` | First feature to migrate chosen |
| 04 Business rules | `04-business-rules.md` | AMBIGUOUS / NEEDS_OWNER rules resolved |
| 05 Baseline | `05-baseline.md` | — |
| 06 Architecture | `06-architecture.md` | Architecture approved |
| 07 Plan | `07-migration-plan.md` | Plan and any contract/schema changes approved |
| 08 Implement | `08-implement.md` | (one task at a time) |
| 08.1 Review | `08.1-review.md` | Review verdict is not REJECT |
| 09 Verify | `09-verify.md` | Parity verdict accepted |
| 10 Release | `10-release.md` | Go/no-go before any production change |

Phases 04–09 repeat per feature. Phases 00–03 run once per project (re-run 03 if scope changes).

### Legacy-stack knowledge

Once phase 01 or 02 has identified the source stack, read the matching file in `references/legacy-web/` and keep its hazards in mind through phases 02, 04, 05, 07, 08 and 09. These files list the behaviors that most often break silently during a port, and each one is a case to test explicitly:

- `php-legacy.md` — PHP 4/5 (and early 7) applications
- `classic-asp.md` — Classic ASP / VBScript / ADO
- `jsp-struts.md` — JSP, servlets, Struts 1, early Java EE
- `perl-cgi.md` — Perl CGI / mod_perl
- `thai-locale.md` — **read this for any system that stores or shows Thai text**, whatever the stack. Covers TIS-620 / windows-874 / latin1-stored Thai (silent data corruption), Buddhist-era years, Thai sorting and length rules.
- `web-cutover.md` — URL, form, cookie and session compatibility while old and new run side by side (phases 06 and 10)

### Logic in the database

If the system keeps behavior in stored procedures, functions, triggers, packages or DB jobs (check during phase 02, even if nobody mentions it), read `references/database/db-logic-migration.md` plus the dialect file: `tsql.md` (SQL Server), `plsql.md` (Oracle), `mysql.md` (MySQL/MariaDB) or `plpgsql.md` (PostgreSQL). The default is moving that logic into the target application code. Triggers and hidden callers are what usually go wrong, so the inventory and the trigger decisions are not optional.

For a stack with no file here, apply the same thinking yourself: list the language's coercion, null, numeric, string, date, error and request-lifecycle quirks, and cite evidence for each.

Run `scripts/detect_encoding.py <source-path>` during phase 02 for any web or database-backed system; it finds non-UTF-8 source files, charset declarations and signs of double-encoded Thai.

## Step 4 — Close the phase

At the end of every phase:

1. Update `migration/STATUS.md` (create it from `templates/STATUS_TEMPLATE.md` in phase 00): current phase, current feature, what was produced, open questions, and the gate state.
2. If the phase has a gate, stop and ask for approval. Name exactly what is being approved, and list anything material that is still unresolved. Record the answer in the approval log in `STATUS.md`, with the date and who approved.
3. Tell the user the next phase and what it will need from them.

Do not run several gated phases in one go just because the user said "do the migration". A gate exists because a person has to look at that decision.

## Ground rules (all phases)

- **Source is read-only.** Never edit, reformat or "clean up" the legacy code. Running it in a sandbox to observe behavior is encouraged.
- **Behavior over syntax.** Preserve what is externally observable: responses, HTML that users or scripts depend on, persisted data, side effects. Do not preserve class layout or code structure.
- **Quirks are features until an owner says otherwise.** If the old system does something odd but observable, the new one does the same thing, unless a recorded `APPROVED_BEHAVIOR_CHANGE` says otherwise.
- **Evidence or it's an assumption.** Cite path + symbol + lines. Label each claim CONFIRMED (seen running), INFERRED (read in code) or ASSUMED.
- **Never invent expected results.** If the source could not be run for a case, the case is `UNVERIFIED`, and that ends up in the parity verdict.
- **No silent contract changes.** DB schema, URLs, form field names, cookies, API payloads, file formats and encodings change only with approval.
- **Secrets and PII stay out.** Redact credentials you find, and use sanitized fixtures.

## Bundled resources

- `references/phases/` — one file per phase: inputs, steps, deliverables, gate
- `references/legacy-web/` — stack hazard catalogues and the Thai locale guide
- `references/database/` — moving stored procedures/triggers into app code; T-SQL, PL/SQL, MySQL, PL/pgSQL hazards
- `templates/` — STATUS, feature record, ADR
- `schemas/` — `MIGRATION_CONFIG.example.yaml`, `TEST_CASES.schema.json`
- `scripts/detect_encoding.py` — encoding/charset scanner (Python 3.8+, stdlib only)
- Parity tooling lives in the companion skill: `../behavior-parity-testing/scripts/` (`http_parity.py`, `table_diff.py`)
