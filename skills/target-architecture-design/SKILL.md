---
name: target-architecture-design
description: Design an idiomatic architecture in the user-chosen target language and framework for a feature being migrated from legacy code: domain model, persistence and legacy-DB compatibility, URL/form/session compatibility, error model, transactions, concurrency and operations, with ADRs. Use after rules and baseline exist and before implementing, or whenever someone asks how the migrated version should be structured.
---

# Target Architecture Design

## Mission
Design the target system around business capabilities and target ecosystem conventions, not a 1:1 copy of source classes or folders.

## Inputs
Use source analysis, dependency map, business rules, source baseline, target language/framework constraints, and operational requirements.

## Design concerns
Address only what is relevant, but explicitly consider:
- Domain model, invariants, and value representation
- Application/use-case orchestration
- Transport/API/CLI/event boundaries
- Persistence and data ownership
- External integrations and adapters
- Dependency direction and composition
- Validation and error model
- Transactions, consistency, locking, idempotency
- Concurrency, cancellation, timeouts, resource lifecycle
- Configuration and secrets
- Logging, metrics, tracing, health
- Security and authorization
- Testing strategy and test seams
- Packaging, deployment, compatibility, rollback
- Coexistence with the legacy system: the same URLs, form fields and cookies, a shared DB (encoding, NULL/empty conventions, `0000-00-00` dates), and session bridging. See `../legacy-migrate/references/legacy-web/web-cutover.md` and `../legacy-migrate/references/legacy-web/thai-locale.md`.

## Target idioms
Research conventions from the actual target language/framework version and repository. Do not assume a universal architecture pattern is always appropriate. Avoid imposing Clean Architecture, microservices, or extra layers without a concrete reason.

## Decision records
For significant decisions, record:
- Context/problem
- Options considered
- Decision
- Trade-offs
- Consequences
- Validation approach

## Outputs
Target architecture, domain model, package/module design, data mapping, API/event contracts, and ADRs.

Do not implement until the user approves the design and unresolved business decisions.
