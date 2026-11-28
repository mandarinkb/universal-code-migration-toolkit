---
name: universal-code-analysis
description: Analyze an unfamiliar or legacy codebase in any language (PHP, Classic ASP, JSP/Struts, Perl, COBOL, VB6, …) and produce an evidence-backed model of its architecture, entry points, runtime semantics, data, encodings, tests and risks, without changing code. Use this before any migration, rewrite or modernization, when asked to 'understand', 'map' or 'audit' an old system, or when the legacy-migrate workflow reaches its analysis phase.
---

# Universal Code Analysis

## Mission
Produce an evidence-backed model of an unfamiliar source system without changing application code.

## Workflow
1. Establish repository boundaries and identify languages from manifests, source files, build files, and runtime configuration.
2. Identify language/framework versions and toolchain using manifests and executable version commands when safe.
3. Map entry points: HTTP routes, CLI commands, workers, scheduled jobs, event consumers, startup hooks.
4. Trace important flows from entry point through business logic to persistence and external effects.
5. Identify module boundaries, dependency direction, shared state, and framework lifecycle.
6. Inspect tests and determine what behavior is currently covered.
7. Analyze relevant runtime semantics: type/coercion rules, nullability, error handling, numeric precision, dates, concurrency, memory/resource lifecycle, serialization, initialization.
8. Record risks, unknowns, and evidence.

## Legacy-stack depth
Generic checklists miss the quirks that actually break ports. Once the stack is known, read its hazard catalogue in `../legacy-migrate/references/legacy-web/` (`php-legacy.md`, `classic-asp.md`, `jsp-struts.md`, `perl-cgi.md`) and record, item by item, which hazards this codebase uses, with evidence. If the system handles Thai text, also read `thai-locale.md` and run `../legacy-migrate/scripts/detect_encoding.py <source-root>`. If the database holds procedures, functions, triggers or jobs, inventory them from the catalog as in `../legacy-migrate/references/database/db-logic-migration.md`, using the matching dialect file. For a stack without a catalogue, build the same kind of list yourself and cite evidence for each item.

## Evidence standard
Every material finding should include:
- File path and symbol; line range if available
- What the evidence demonstrates
- Confidence: high / medium / low
- Migration impact

Never claim a behavior is confirmed based only on a filename or naming convention. Distinguish static inference from runtime-observed behavior.

## Outputs
Prefer structured Markdown:
- System overview
- Source architecture
- Language/runtime semantics
- Framework and dependency inventory
- Data/integration map
- Testing/operations overview
- Risks and open questions

## Safety
- Read-only by default.
- Do not print secret values. Redact them.
- Do not run destructive commands or production operations.
- Do not install packages without approval.
- If tests cannot be run, state why and mark behavior unverified.
