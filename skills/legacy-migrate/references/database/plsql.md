# Oracle (PL/SQL) — hazards when moving logic to the app

Confirm the version, the database character set (`SELECT value FROM nls_database_parameters WHERE parameter = 'NLS_CHARACTERSET'`), `NLS_LENGTH_SEMANTICS`, and the NLS settings that app sessions run with (`NLS_DATE_FORMAT`, `NLS_NUMERIC_CHARACTERS`, `NLS_CALENDAR`, `NLS_LANGUAGE`). Clients set these too: the Oracle client's `NLS_LANG` environment variable, and JDBC locale defaults.

## Inventory queries
```sql
-- source of procedures, functions, packages (spec + body), triggers, types
SELECT owner, name, type, line, text FROM all_source
WHERE owner = 'APP' ORDER BY owner, name, type, line;
-- full DDL for one object
SELECT DBMS_METADATA.GET_DDL('PACKAGE_BODY', 'PKG_ORDERS', 'APP') FROM dual;
-- dependencies (static; EXECUTE IMMEDIATE is invisible)
SELECT name, type, referenced_owner, referenced_name, referenced_type
FROM all_dependencies WHERE owner = 'APP' ORDER BY name;
-- triggers
SELECT trigger_name, table_name, trigger_type, triggering_event, status FROM all_triggers WHERE owner = 'APP';
-- scheduled jobs
SELECT job_name, job_action, repeat_interval, enabled FROM all_scheduler_jobs WHERE owner = 'APP';
SELECT job, what, interval FROM all_jobs;                      -- legacy DBMS_JOB
-- invalid objects (the code you read may not even compile)
SELECT object_name, object_type FROM all_objects WHERE owner = 'APP' AND status = 'INVALID';
```

## NULLs and strings
- **An empty string is NULL.** `'' IS NULL` is true, `LENGTH('')` is NULL, and `WHERE col = ''` never matches. An app that writes `""` to Oracle stores NULL. When logic moves to the app, every "is empty" check has to treat `""` and NULL the same, and so does the target DB if it changes. `[V-ORA-01]`
- `NULL || 'a'` is `'a'`: concatenation ignores NULL, unlike SQL Server's `+` and PostgreSQL's `||`. `[V-ORA-02]`
- `VARCHAR2(n)` counts **bytes** by default (`NLS_LENGTH_SEMANTICS = BYTE`). In an AL32UTF8 database, a Thai character takes 3 bytes, so `VARCHAR2(3)` rejects 'ไทย' (ORA-12899). In a `TH8TISASCII` database it is 1 byte per character. Length validation in the app has to match the column's real limit. `[V-ORA-10]`
- Comparisons are case-sensitive by default (`NLS_COMP = BINARY`), unless sessions set `NLS_COMP = LINGUISTIC` / `NLS_SORT`.

## Numbers and dates
- `NUMBER` is decimal: `ROUND(2.5) = 3`, `ROUND(-2.5) = -3`, `ROUND(2.675, 2) = 2.68` (half away from zero). `BINARY_DOUBLE` values round half to even. `[V-ORA-03]`
- `DATE` **includes the time to the second**. `WHERE d = DATE '2024-01-15'` misses rows that have a time part, so legacy code is full of `TRUNC(d)`. `date + 1` adds one day, and `date1 - date2` gives days as a fraction.
- Implicit string ↔ date/number conversion uses the **session NLS** settings. `TO_DATE('15-JAN-24')` without a format depends on `NLS_DATE_FORMAT` and `NLS_DATE_LANGUAGE`, and `TO_CHAR(amount)` depends on `NLS_NUMERIC_CHARACTERS`. The same procedure gives different output for differently configured clients. Capture the NLS settings of the real calling sessions.
- `NLS_CALENDAR = 'Thai Buddha'` makes `TO_CHAR(date, 'YYYY')` return Buddhist-era years (2567) and makes parsing expect them. `[V-ORA-08]` See `../legacy-web/thai-locale.md`.
- `SYSDATE` is the DB server's OS time, and `SYSTIMESTAMP` includes the zone. `CURRENT_DATE` is session time.

## Transactions and errors
- There is no autocommit inside PL/SQL. The caller (client) commits. But **DDL commits implicitly**, including `EXECUTE IMMEDIATE 'CREATE …'` and `TRUNCATE` inside a procedure, which commits the caller's pending work. `[V-ORA-04]`
- `PRAGMA AUTONOMOUS_TRANSACTION` procedures (typically logging) commit independently, so their rows **survive the caller's rollback**. In the app, this becomes a separate transaction or connection. `[V-ORA-05]`
- If an unhandled exception escapes a top-level call, Oracle rolls back **that call's work only**. Earlier uncommitted work in the same transaction stays. `[V-ORA-06]`
- `SELECT … INTO` raises `NO_DATA_FOUND` (zero rows) or `TOO_MANY_ROWS` (more than one). Legacy logic often relies on catching these. Find the handlers. `[V-ORA-07]`
- `WHEN OTHERS THEN NULL` silently swallows every error. The behavior to preserve is "continue as if nothing happened", unless the owner approves changing it.
- `RAISE_APPLICATION_ERROR(-20001, 'msg')`: callers often parse the number or the message.

## Packages, cursors, security
- **Package variables keep their values for the whole DB session.** With connection pooling, state can leak between users. Recompiling a package raises ORA-04068 in sessions that hold its state. Moving this to the app means deciding the real scope (per request, per user, global).
- `SYS_REFCURSOR` OUT parameters return result sets to the client. The column order and names are the contract.
- `BULK COLLECT` / `FORALL` mean set-based intent. Don't turn them into per-row app calls.
- `ROWNUM` is assigned **before** `ORDER BY`: `WHERE ROWNUM <= 10 ORDER BY x` is not "the top 10". Legacy reports may depend on that quirk. `[V-ORA-09]`
- Procedures run with **definer's rights by default** (`AUTHID DEFINER`), meaning the owner's privileges. The app user may need grants it never needed before.
- Row-level triggers can't query the table they fire on (ORA-04091, mutating table). Legacy workarounds (compound triggers, package-state arrays) hide logic.
- Side-effect packages: `UTL_FILE`, `UTL_SMTP` / `UTL_MAIL`, `UTL_HTTP`, `DBMS_PIPE`, `DBMS_AQ`, `DBMS_OUTPUT` (sometimes read by clients). Inventory each one.

## Capture recipe (baseline)
```bash
sqlplus -s app/'***'@//host:1521/SERVICE <<'SQL' > case-01.csv
SET MARKUP CSV ON
SET FEEDBACK OFF
VARIABLE rc REFCURSOR
VARIABLE o NUMBER
EXEC pkg_orders.get_order(:rc, 1, :o)
PRINT rc
PRINT o
SQL
```
`SET MARKUP CSV ON` needs SQL*Plus 12.2 or later. NULL prints as an empty field, so use `table_diff.py --null-token ''` and remember that `''` is NULL in Oracle anyway. `[V-ORA-CLI]`

## If porting PL/SQL to another engine instead
The things that break: `'' = NULL` semantics, `DATE` with a time part, packages (no direct equivalent in PostgreSQL; use schemas plus functions), autonomous transactions (use `dblink` or the app in PostgreSQL), `ROWNUM`, `CONNECT BY` (use recursive CTEs), `DECODE` / `NVL`, `%TYPE` / `%ROWTYPE`, and exception names.
