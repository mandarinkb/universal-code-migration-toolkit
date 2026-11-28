# PostgreSQL (PL/pgSQL) — hazards when moving logic to the app

Confirm the version (PostgreSQL 11 introduced `PROCEDURE` with transaction control), the database collation and provider (libc or ICU), the server `TimeZone`, and the extensions in use (`\dx`).

## Inventory queries
```sql
SELECT n.nspname AS schema, p.proname, p.prokind,      -- f function, p procedure, a aggregate, w window
       p.prosecdef AS security_definer, p.provolatile, pg_get_functiondef(p.oid) AS definition
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') AND p.prokind IN ('f', 'p')
ORDER BY 1, 2;
SELECT tgname, tgrelid::regclass AS table_name, tgenabled, pg_get_triggerdef(oid)
FROM pg_trigger WHERE NOT tgisinternal;
-- rules rewrite queries silently
SELECT schemaname, tablename, rulename, definition FROM pg_rules WHERE schemaname NOT IN ('pg_catalog');
-- pg_cron jobs, if installed
SELECT jobname, schedule, command FROM cron.job;
```
`pg_dump --schema-only appdb` gives everything in one file. Function bodies are not tracked in `pg_depend`, so grep them for table names.

## Transactions and errors
- A function runs **inside the caller's transaction**. It cannot `COMMIT`. A `PROCEDURE` (PG 11+) can `COMMIT`, but only when `CALL`ed outside an explicit transaction block. `[V-PG-06]`
- **A `BEGIN … EXCEPTION … END` block is a subtransaction: when it catches an error, every change made inside the block is rolled back**, and execution continues after the block. This is the reverse of T-SQL's default, where earlier statements survive. When porting, the writes inside a caught block have to be undone (savepoint or rollback) in the app. `[V-PG-01]`
- `SELECT … INTO var` without `STRICT`: zero rows sets `var` to NULL, and several rows **silently take the first one**. With `STRICT`, it raises `NO_DATA_FOUND` / `TOO_MANY_ROWS`. `[V-PG-02]`
- `RAISE NOTICE` only produces messages. `RAISE EXCEPTION` aborts the transaction, and callers may match the `SQLSTATE` or the message.

## Values
- `''` and NULL are distinct (unlike Oracle). `'a' || NULL` is NULL, while `concat('a', NULL)` is `'a'`. `[V-PG-03]`
- Integer division: `5/2 = 2`. On `numeric`, `round(2.5) = 3` and `round(2.675, 2) = 2.68`, but `round(2.5::float8) = 2` (half to even). `[V-PG-03]`
- Text comparison is **case-sensitive** by default (`'abc' = 'ABC'` is false). `citext` or `ILIKE` show where the legacy code wanted case-insensitive matching. `[V-PG-07]`
- With libc collations, **sort order depends on the OS glibc version** (glibc 2.28 changed many collations). Restoring the DB on a different OS can reorder results and corrupt indexes. Thai sorting: see `../legacy-web/thai-locale.md`.
- `timestamp` vs `timestamptz`: `timestamptz` is converted using the session `TimeZone`. The app driver's session timezone changes the values it displays.

## Time inside transactions
- `now()` / `CURRENT_TIMESTAMP` are **fixed at the start of the transaction**, while `clock_timestamp()` keeps moving. Logic that uses `now()` for "created" and "updated" in one transaction gets identical values. The app's clock calls won't. `[V-PG-05]`

## Triggers and rules
- A `BEFORE` row trigger that `RETURN NULL`s **silently skips the row**. The insert reports `INSERT 0 0` with no error. Legacy "soft validation" is sometimes built this way. `[V-PG-04]`
- Triggers can be row-level or statement-level (with transition tables from PG 10). Several triggers fire in **alphabetical order of name**.
- `RULE`s rewrite statements before they run (for example, `INSERT` on a view goes somewhere else). Inventory them, because they're easy to miss.

## Functions and security
- Volatility labels (`IMMUTABLE` / `STABLE` / `VOLATILE`) affect caching and index use. A function wrongly marked `IMMUTABLE` that reads tables returns stale values, which may be the current behavior.
- `SECURITY DEFINER` functions run with the owner's privileges, and `search_path` affects which tables they resolve. Moving the logic means granting the app user exactly those permissions.
- Set-returning functions (`RETURNS TABLE` / `SETOF`) and `refcursor` outputs are result-set contracts.
- Side effects: `LISTEN/NOTIFY`, `dblink`, `postgres_fdw`, `COPY … TO PROGRAM`, `pg_background`.

## Capture recipe (baseline)
```bash
psql -X -h host -U app -d appdb -A -F $'\t' -P footer=off -P null=NULL \
  -c "SELECT * FROM fn_x(1)" > case-01.tsv
# procedure with OUT/INOUT params (PG 11+): CALL returns them as a one-row result
psql -X -h host -U app -d appdb -A -F $'\t' -P footer=off -P null=NULL -c "CALL usp_x(1, NULL)"
```
Unaligned mode with a tab separator and `null=NULL` matches the `table_diff.py` defaults. `[V-PG-CLI]`

## If porting to another engine instead
The things that break: exception blocks as subtransactions, `''` ≠ NULL (going to Oracle), `RETURNING`, arrays and `jsonb` operators, `ON CONFLICT`, case-sensitive identifiers when quoted, and `SERIAL` / identity columns.
