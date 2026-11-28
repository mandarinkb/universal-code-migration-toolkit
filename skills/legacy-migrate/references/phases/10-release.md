# 10 — Production readiness and cutover

**Use:** `target-architecture-design`, `behavior-parity-testing`.
**Also read:** `references/legacy-web/web-cutover.md`.

Never deploy or change production routing yourself unless you are explicitly told to.

## Readiness review
- Parity verdict and the approved exceptions
- Unit, integration, contract, end-to-end, security and performance results
- DB compatibility while both systems write: encoding, NULL/empty conventions, sequences, triggers
- Session and auth bridging, and cookie domain/path/name compatibility
- Logging, metrics, alerts, health checks; runbooks; on-call owner
- Duplicate side-effect prevention (emails, payments, files) if traffic is shadowed
- DB logic: every remaining caller of each moved procedure, the trigger disable/re-enable steps, and the definer-rights grants the app user now needs (`references/database/db-logic-migration.md` §8)
- Feature flags or routing rules, rollback triggers and rollback steps

## Strategy
Recommend only what fits the actual setup: strangler routing at the reverse proxy, a per-URL or per-cohort switch, shadow reads (never shadow writes), canary. For each one give prerequisites, monitoring, the rollback trigger and the rollback steps.

## Deliverables (`migration/release/`)
`PRODUCTION_READINESS.md`, `CUTOVER_PLAN.md`, `ROLLBACK_RUNBOOK.md`, `POST_RELEASE_CHECKLIST.md`.

## Gate
A go/no-go recommendation. Explicit human approval is required before any production deployment, routing change or irreversible data change.
