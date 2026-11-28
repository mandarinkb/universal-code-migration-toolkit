# Moving logic out of the database (stored procedures, functions, triggers, jobs)

Read this whenever the legacy system keeps behavior in the database: stored procedures, functions, triggers, views with logic, packages, or scheduled DB jobs. Also read the dialect file:

| Engine | File |
|---|---|
| SQL Server (T-SQL) | `tsql.md` |
| Oracle (PL/SQL) | `plsql.md` |
| MySQL / MariaDB | `mysql.md` |
| PostgreSQL (PL/pgSQL) | `plpgsql.md` |

The default direction in this toolkit is **moving the logic into the target application language** while the database stays (usually the same engine). Porting procedures to another engine's dialect is covered briefly at the end of each dialect file.

Claims tagged `[V-…]` are scheduled for checking against a live engine (see the toolkit's `tests/db-verification/`). Until then, treat them as strong but unverified. When a claim decides a business rule, confirm it on the project's actual engine version in the baseline.

## Contents
1. Why DB logic is harder than app logic
2. Inventory (phase 02)
3. Call graph and boundaries (phase 03)
4. Classify each object: move, keep, or rewrite as SQL
5. Extracting rules from procedure bodies (phase 04)
6. Baseline for procedures (phase 05)
7. Design decisions (phase 06)
8. Coexistence and cutover (phase 10)

## 1. Why DB logic is harder than app logic
- **Hidden callers.** Other systems, reports, ETL jobs and DBAs may call the same procedures. Grepping the app finds only some of them.
- **Hidden side effects.** Triggers run on every write from every caller. When the app takes over a trigger's job, the trigger has to stop at exactly the same moment, or the effect happens twice (or not at all).
- **Transaction semantics belong to the engine.** Whether an error rolls back the statement, the block or the whole transaction differs per engine and per setting. The legacy behavior on partial failure *is* the behavior to preserve, or an approved change.
- **Settings are frozen at creation time.** `sql_mode` (MySQL) and `ANSI_NULLS` / `QUOTED_IDENTIFIER` (SQL Server) are stored with the procedure, so running the same SQL from app code can behave differently.
- **Set-based performance.** One `UPDATE … FROM …` over 100k rows becomes 100k round trips if it is translated into an app loop.

## 2. Inventory (phase 02)
Pull the real definitions from the catalog. The repo's `.sql` files may be stale. Each dialect file has the catalog queries. Record in `migration/analysis/DB_OBJECTS.md`:

| Object | Type | Lines | Called by (evidence) | Tables read | Tables written | Calls | Triggers fired | Txn / error handling | Class (section 4) |
|---|---|---|---|---|---|---|---|---|---|

Find callers in:
- **App code**: grep for the object names, and for `EXEC`, `EXECUTE`, `CALL`, `{call `, `prepareCall`, `CommandType.StoredProcedure`, `adCmdStoredProc`, `->query("CALL`, `mysqli_multi_query`, `sqlsrv_query`, `oci_parse`, ORM raw-SQL helpers.
- **Other DB objects**: procedure bodies, views and triggers (grep the dumped definitions).
- **Schedulers**: SQL Agent jobs, Oracle `DBMS_SCHEDULER` / `DBMS_JOB`, MySQL events, `pg_cron`, and OS cron running `sqlcmd` / `sqlplus` / `mysql` / `psql`.
- **Outside systems**: ask the DBA or owner, and check DB logins and audit or usage stats where available (for example SQL Server `sys.dm_exec_procedure_stats`, Oracle `V$SQL`). Record anything unknown as an open question. Do not assume the app is the only caller.

## 3. Call graph and boundaries (phase 03)
Extend the dependency map: page/endpoint → procedure → nested procedures → tables, and table → triggers → their writes. A feature boundary now includes every procedure and trigger on its write path. If two features share a procedure, they either move together or the procedure stays as a shared component until both have moved.

## 4. Classify each object
| Class | Typical content | Default decision |
|---|---|---|
| Business logic | Validation, pricing, status transitions, approvals | **Move to the app** (this toolkit's main path) |
| Thin data access | `SELECT … WHERE id = @id`, single-row CRUD | Move into the app's repository layer (trivial) |
| Set-based batch | Month-end close, bulk recalculation, archiving | **Keep set-based.** Either keep it as a procedure called by the app, or move the SQL into the app as one set-based statement. Don't turn it into row loops without measuring. |
| Integrity | Triggers that enforce invariants, audit columns | Prefer declarative constraints (FK, CHECK, UNIQUE, defaults). If it stays a trigger, the app must not duplicate it. |
| Reporting | Views and procedures feeding reports or exports | Often kept. Move only with a reason. |
| Integration / side effects | Mail, HTTP, files and queues from the DB (`sp_send_dbmail`, `UTL_HTTP`, `UTL_FILE`, `LISTEN/NOTIFY`) | Move to the app, with retry and idempotency designed in |
| Maintenance | Purge, reindex, statistics | Out of scope unless asked |

Record each decision and its reason. The user approves the list in phase 06.

## 5. Extracting rules from procedure bodies (phase 04)
Use `business-logic-extraction` as usual. Things specific to procedures:
- **Every error path is a rule**: `RAISERROR` / `THROW` / `RAISE_APPLICATION_ERROR` / `SIGNAL` / `RAISE EXCEPTION`, together with which writes before it are kept and which are rolled back (see the dialect file).
- **Return contract**: result sets (how many, the column names and order, row order and whether it is guaranteed), OUT parameters, return codes, messages and row counts the caller reads. App code often depends on a specific result set index or column position.
- **NULL handling**: `ISNULL` / `NVL` / `COALESCE` defaults, `'' = NULL` (Oracle), and comparisons with NULL parameters.
- **Implicit conversions and rounding** in assignments: a `DECIMAL(10,2)` variable silently rounds or truncates intermediate results.
- **Locking and concurrency**: `UPDLOCK`, `HOLDLOCK`, `NOLOCK`, `SELECT … FOR UPDATE`, `SKIP LOCKED`, application locks (`sp_getapplock`, `DBMS_LOCK`, `GET_LOCK`, `pg_advisory_lock`). These are concurrency rules, and need concurrency test cases.
- **Time**: `GETDATE()` / `SYSDATE` / `NOW()` are DB-server time, often local time. After the move, the app server's clock and timezone take over. Pin down which one is the truth.
- **Dynamic SQL**: string-built SQL inside the procedure hides table names and injection holes.

## 6. Baseline for procedures (phase 05)
Golden master at the DB boundary, alongside the HTTP baseline:
1. Reset the fixture DB.
2. Call the procedure with the case's parameters through the engine's CLI (the recipes are in the dialect files). Capture each result set as TSV, plus OUT parameters, the return value, and any error number and message.
3. Snapshot the tables the procedure (and its triggers) write. Snapshot audit and log tables too.
4. Run twice for the determinism check. `GETDATE()`, sequences, `NEWID()` and `SYS_GUID()` need normalization or a fixed fixture.
5. For the target, expose the new app logic through a small harness that takes the same inputs and prints the same shape (a test, a CLI command, or the HTTP endpoint that used to call the procedure). Compare with:
   - result sets: `table_diff.py src.tsv tgt.tsv --key @row` (positional, when order is part of the contract), or `--key <cols>` when it is not
   - tables: `table_diff.py db-after/src db-after/tgt --key id`
6. Error cases: the "expected output" is the error itself (code, message, and which rows survived). Capture it like any other output.

Record execution timings in the baseline too. A rule that ran in one set-based statement and now runs as N queries is a performance regression.

## 7. Design decisions (phase 06), as ADRs
- Where each moved rule lives in the target (domain service, repository, or one SQL statement in a repository).
- **Transaction boundary**: the procedure's implicit or explicit transaction becomes an app transaction. Keep the isolation level and locking that the rule relies on.
- **Error mapping**: engine error codes and messages become target errors. If callers or UI text depend on exact messages, keep them.
- **Partial-failure behavior**: if the legacy procedure left partial writes on error (no `XACT_ABORT`, a swallowed exception, MyISAM), decide with the owner whether to keep that or make it atomic. Making it atomic is an `APPROVED_BEHAVIOR_CHANGE`, not a silent fix.
- **Triggers**: for each trigger, decide whether it stays (the app must not duplicate it) or moves (it is disabled at cutover, and only when no legacy writer remains).
- **Security**: procedures often run with the owner's/definer's rights, which grant access the app login does not have. Moving the logic means the app's DB user needs exactly those permissions, and no more.

## 8. Coexistence and cutover (phase 10)
While the legacy app still calls a procedure and the new app has the same rule in code, there are **two implementations of one rule**. Keep that window short and choose one of these explicitly:

| Situation | Approach |
|---|---|
| All callers of the procedure move in the same feature | Switch callers, keep the procedure for rollback, and drop it later |
| Legacy callers remain for a while | The new app calls the procedure during the transition (logic stays in the DB), and the logic moves when the last legacy caller is gone |
| The rule has to change during the transition | Change both implementations together, guarded by the parity cases |

For triggers: list every writer to the table. A trigger can be disabled only when **all** writers implement its effect, so for an audit trigger, the legacy app *and* the new app. Disabling it is a cutover step with a rollback step (re-enable it), and data written in between may need repair. Put both steps in `CUTOVER_PLAN.md` and `ROLLBACK_RUNBOOK.md`.
