---
name: universal-language-migration
description: Implement behavior-preserving code migration between programming languages: semantic mapping of types, nulls, numbers, rounding, strings/encodings, dates, errors and concurrency from the legacy language to the user-chosen target, then idiomatic target code with tests. Use when actually writing the migrated code or the source→target semantic mapping, and whenever someone asks to 'convert', 'port' or 'translate' code between languages, even a single file (start the legacy-migrate workflow first if no rules or baseline exist).
---

# Universal Language Migration

## Mission
Migrate behavior, contracts, and data semantics—not syntax or class structures.

## Before implementation
Confirm that the following are available and approved:
- Source/target language and versions
- Source/target framework and versions
- Feature boundary and dependency map
- Extracted business rules
- Source behavior baseline
- Approved target architecture and implementation plan

If a critical item is missing, stop and ask.

## Semantic mapping
For the constructs relevant to this system, compare source and target behavior:
- Static/dynamic typing, inference, generics, coercion
- Null, missing, undefined, optional, zero values
- Numeric widths, decimal precision, overflow, rounding
- String encoding, collation, equality, locale
- Date/time, timezone, monotonic clocks
- Exceptions, result/error values, panic/fatal behavior
- Async, threads, goroutines/tasks, cancellation, scheduling
- Memory ownership, garbage collection, resource cleanup
- Serialization and backward compatibility
- Transactions, isolation, locks, database driver semantics
- Dependency injection, module initialization, framework lifecycle
- Testing and build/deployment model

Do not mechanically map syntax. Explain semantic mismatches and how each is handled and tested.

Build the mapping from the stack's hazard catalogue in `../legacy-migrate/references/legacy-web/`, not from general knowledge alone. Every hazard that the feature uses becomes a row: the source behavior (with evidence), the target equivalent, the gap, how it is closed, and the baseline case that proves it. When the source logic is a stored procedure, use the dialect file in `../legacy-migrate/references/database/` the same way, especially for transaction and error semantics. Watch for target-side traps too, such as PCRE vs RE2 regex, float vs decimal money, default rounding modes, and JSON encoding defaults.

## Target implementation
- Follow idiomatic conventions for the target language and framework.
- Respect the approved architecture and public contracts.
- Prefer simple designs over speculative abstractions.
- Make dependencies explicit where appropriate.
- Handle errors, cancellation, resource lifetimes, and concurrency according to target conventions.
- Preserve externally observable business behavior.
- Keep source code read-only.
- Implement only the approved task; avoid unrelated refactors.

## Validation
Run target formatting, static analysis, unit/integration tests, and parity cases that are available. For web features, run `../behavior-parity-testing/scripts/http_parity.py` against the source capture after each task. Report exact commands and outcomes. Never claim success without execution evidence.

## Outputs
Maintain semantic mapping, implementation plan, task log, and deviations. Flag every behavior change for approval.
