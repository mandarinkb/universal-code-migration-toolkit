---
name: dependency-mapping
description: Map module, include, database-table, session-key, API, queue, cron and shared-state dependencies of a legacy system to find feature boundaries that can be migrated one at a time, and in what order. Use when planning an incremental (strangler) migration, choosing a pilot feature, or asking 'what else breaks if we move this part'.
---

# Dependency Mapping

## Mission
Identify coupling and propose bounded, incremental migration units.

## Analyze dependency types
- Imports/packages/modules
- Function, class, service, and runtime calls
- Database tables, views, procedures, transactions, and shared schemas
- HTTP/RPC APIs and external services
- Events, queues, topics, schedulers, and background jobs
- Cache keys, files, object storage, and shared state
- Configuration, secrets references, feature flags
- Framework lifecycle and global/singleton state
- Build/deployment and operational dependencies
- Database logic: endpoint → stored procedure → nested procedures → tables → triggers, plus DB jobs and external callers of the same procedures
- Legacy web specifics: shared session keys, include files that set globals, tables written by several pages, cron or batch scripts touching the same data, and cookies read across pages

## For each edge record
- Source component → dependent component
- Dependency type
- Evidence
- Criticality (critical/high/medium/low)
- Data/contract ownership
- Whether an adapter or stable contract can isolate it
- Failure and migration implications

## Boundary assessment
A good migration unit has:
- A coherent business capability
- Understandable inputs/outputs
- Limited hidden shared state
- Explicit data ownership
- Testable behavior
- A feasible routing/integration seam

Flag features that share transactions, tables, or side effects in ways that make isolated migration unsafe.

## Outputs
- Dependency map (Mermaid when useful)
- Candidate feature boundaries
- Shared component inventory
- Migration sequence with prerequisites
- Risks and unresolved dependencies

Do not invent dependency edges. No code changes.
