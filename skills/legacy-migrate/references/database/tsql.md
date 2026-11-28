# SQL Server (T-SQL) — hazards when moving logic to the app

Confirm the version (`SELECT @@VERSION`), the database compatibility level, the server and database default collations, and the settings stored with each module (`sys.sql_modules.uses_ansi_nulls`, `uses_quoted_identifier`).

## Inventory queries
```sql
-- procedures, functions, triggers, views with their definitions
SELECT s.name AS schema_name, o.name, o.type_desc, m.uses_ansi_nulls, m.definition
FROM sys.sql_modules m JOIN sys.objects o ON o.object_id = m.object_id
JOIN sys.schemas s ON s.schema_id = o.schema_id ORDER BY o.type_desc, s.name, o.name;
-- dependencies (static only; dynamic SQL is invisible)
SELECT OBJECT_NAME(referencing_id) AS referencing, referenced_schema_name, referenced_entity_name
FROM sys.sql_expression_dependencies ORDER BY 1;
-- triggers per table
SELECT t.name AS trigger_name, OBJECT_NAME(t.parent_id) AS table_name, t.is_disabled, t.is_instead_of_trigger
FROM sys.triggers t WHERE t.parent_class = 1;
-- SQL Agent jobs that run T-SQL
SELECT j.name, s.step_name, s.command FROM msdb.dbo.sysjobs j JOIN msdb.dbo.sysjobsteps s ON s.job_id = j.job_id;
-- which procedures actually run (since the last restart)
SELECT OBJECT_NAME(object_id, database_id) AS proc_name, execution_count, last_execution_time
FROM sys.dm_exec_procedure_stats ORDER BY execution_count DESC;
```

## Transactions and errors
- With `XACT_ABORT OFF` (the default), most runtime errors (constraint violations, conversion errors) **abort only the failing statement**. The transaction stays open and later statements still run and commit. With `XACT_ABORT ON`, the whole transaction is rolled back. `[V-TSQL-01]`
- `RAISERROR(..., 16, 1)` does **not** roll back anything. Execution continues after it unless the code returns. `[V-TSQL-02]`
- Nested `BEGIN TRAN` only increments `@@TRANCOUNT`. An inner `COMMIT` commits nothing (it decrements the count), and **any `ROLLBACK` rolls back to the outermost transaction** and sets `@@TRANCOUNT` to 0. Target code with real nested transactions or savepoints behaves differently. `[V-TSQL-03]`
- In `TRY…CATCH` with `XACT_ABORT ON`, the transaction is doomed (`XACT_STATE() = -1`). It can only be rolled back. `[V-TSQL-15]`
- `TRY…CATCH` does not catch severity ≤ 10 messages, or compile/name-resolution errors at the same level.
- `@@ERROR` resets after every statement. Legacy code that checks it one statement too late silently misses errors, and that missed error is the current behavior.
- The procedure's return value is an `int` only. Callers often check `RETURN -1` as a status code.

## NULLs, strings, comparison
- `ANSI_NULLS` is stored with the procedure. If it was created with `ANSI_NULLS OFF`, then `@x = NULL` is true when `@x` is NULL, and the same SQL run from the app (always `ON`) gives a different result. `[V-TSQL-05]`
- `'a' + NULL` is NULL (`CONCAT_NULL_YIELDS_NULL ON`), but `CONCAT('a', NULL)` is `'a'`. `ISNULL(x, y)` takes the **type and length of x** (`ISNULL(@varchar5, 'longer text')` truncates), while `COALESCE` does not. `[V-TSQL-06]`
- Trailing spaces are ignored in `=` comparisons (`'a' = 'a  '` is true), and `LEN` ignores trailing spaces while `DATALENGTH` counts bytes. App string equality is exact. `[V-TSQL-06b]`
- The default collations (`SQL_Latin1_General_CP1_CI_AS`, `Thai_CI_AS`) are **case-insensitive**. Lookups and uniqueness in the DB ignore case, but app-side comparisons and maps do not. `[V-TSQL-11]`
- **Thai in `VARCHAR`**: with a `Thai_*` collation, `VARCHAR` stores code page 874 (1 byte per Thai character). With a Latin collation, Thai literals written **without the `N` prefix** turn into `?` before they reach the column. `NVARCHAR` is UTF-16. The app driver must send parameters with the right type (NVARCHAR vs VARCHAR), or Thai turns into `?`, or index use changes because of implicit conversion. `[V-TSQL-12]` See `../legacy-web/thai-locale.md`.

## Numbers and dates
- Integer division: `5/2 = 2`. Any decimal operand switches to decimal arithmetic (`5/2.0 = 2.500000`). `[V-TSQL-07]`
- `ROUND(2.5, 0) = 3` and `ROUND(2.675, 2) = 2.680` on decimals (half away from zero). `CAST(2.7 AS int) = 2` (truncates). `FLOAT` values behave differently from decimals. `[V-TSQL-08]`
- Decimal multiply and divide follow precision/scale rules that can **reduce the result scale (down to 6)** when precision would exceed 38. Variables declared `DECIMAL(10,2)` round each assignment. Reproduce the intermediate types, not just the formula.
- `DATETIME` is accurate only to 1/300 s: `'23:59:59.999'` **rounds up to the next day**. `DATETIME2` does not. "End of day" filters built that way include midnight. `[V-TSQL-09]`
- `GETDATE()` is server local time. `DATEDIFF` counts **boundaries crossed**, not elapsed time (`DATEDIFF(year, '2024-12-31', '2025-01-01') = 1`).
- `SET DATEFORMAT` / `SET LANGUAGE` change how string dates are parsed. `'01/02/2024'` can mean either 1 Feb or 2 Jan.

## Identity, temp tables, triggers
- `@@IDENTITY` returns the last identity value in the session, **including inserts done by triggers into other tables**. `SCOPE_IDENTITY()` does not. Legacy code using `@@IDENTITY` may return the wrong ID, and that wrong ID is the current behavior. `[V-TSQL-14]`
- `#temp` tables created by a caller are visible to nested procedures. Procedures that read a `#temp` they never created rely on the caller. `[V-TSQL-16]`
- **Triggers fire once per statement, not once per row.** `inserted` / `deleted` can hold many rows. Triggers written as if there were one row (`SELECT @id = id FROM inserted`) are buggy for multi-row writes, and that bug is the current behavior. `[V-TSQL-13]`
- `INSTEAD OF` triggers on views turn a view into a write API.
- `SET NOCOUNT OFF` makes "rows affected" messages appear. Older ADO/ODBC clients see them as extra empty result sets, and legacy code may skip those with `NextRecordset`.

## Locking hints
`WITH (NOLOCK)` (dirty reads), `UPDLOCK`, `HOLDLOCK` / `SERIALIZABLE`, `READPAST`, and `sp_getapplock`. Each one encodes a concurrency rule. Map it to the target's transaction isolation or locking explicitly, and add a concurrency case.

## Capture recipe (baseline)
```bash
sqlcmd -S host -d appdb -U user -P '***' -C -W -s $'\t' \
  -Q "SET NOCOUNT ON; DECLARE @rc int, @out int; EXEC @rc = dbo.usp_X @a = 1, @o = @out OUTPUT; SELECT @rc AS rc, @out AS out_param;" \
  | sed '2d' > case-01.tsv     # line 2 is the ---- separator; NULL prints as NULL
```
With several result sets, `sqlcmd` separates them with a blank line, so split on blank lines before diffing. `-C` trusts the server certificate (needed by sqlcmd 18). `[V-TSQL-CLI]`

## If porting T-SQL to another engine instead
The things that break: `TOP` / `OFFSET` syntax, `ISNULL` vs `COALESCE` typing, `+` string concatenation, `IDENTITY` vs sequences, `#temp` tables, `MERGE` differences, error-handling model (statement-level vs block-level), and case-insensitive default collation vs case-sensitive defaults (PostgreSQL).
