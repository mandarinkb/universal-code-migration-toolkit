# MySQL / MariaDB — hazards when moving logic to the app

Confirm which engine and version (`SELECT VERSION()`). MariaDB has diverged from MySQL since about 10.x / 5.7. Also confirm the global `sql_mode`, **the `sql_mode` stored with each routine**, the storage engine of every table touched, and the default and column collations.

## Inventory queries
```sql
SELECT ROUTINE_SCHEMA, ROUTINE_NAME, ROUTINE_TYPE, SQL_MODE, ROUTINE_DEFINITION
FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA = 'appdb';
SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING, EVENT_MANIPULATION, SQL_MODE, ACTION_STATEMENT
FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = 'appdb';
SELECT EVENT_NAME, STATUS, INTERVAL_VALUE, INTERVAL_FIELD, EVENT_DEFINITION
FROM information_schema.EVENTS WHERE EVENT_SCHEMA = 'appdb';
SELECT TABLE_NAME, ENGINE, TABLE_COLLATION FROM information_schema.TABLES WHERE TABLE_SCHEMA = 'appdb';
```
For a complete, readable dump: `mysqldump --no-data --no-create-info --routines --triggers --events appdb > db_logic.sql`. MySQL has no dependency catalog, so grep the dump for table and routine names.

## Settings frozen into routines
- **Routines and triggers run with the `sql_mode` that was in effect when they were created**, not the caller's. A procedure created under `sql_mode = ''` silently truncates strings and stores `0000-00-00` even on a strict server. The same SQL issued from the app under strict mode raises errors instead. `[V-MY-01]`
- The routine's `CHARACTER SET` / collation context also comes from creation time.

## Errors, handlers, cursors
- `SELECT … INTO var` with **no rows leaves `var` unchanged** (it is not set to NULL) and raises warning 1329. Code that reuses a variable silently keeps the old value, and the app port must reproduce or consciously fix that. `[V-MY-02]`
- `DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = 1` is meant for the cursor loop, but **a `SELECT … INTO` with no rows inside the loop fires it too**, which ends the loop early. The result is a classic "processes only some rows" bug, and it is the current behavior. `[V-MY-03]`
- `DECLARE CONTINUE HANDLER FOR SQLEXCEPTION` silently continues after any error. An `EXIT HANDLER` without `ROLLBACK` exits but keeps the writes made so far.
- `SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = …`: callers may match the message text.

## Transactions and engines
- Autocommit is on. A procedure without `START TRANSACTION` commits statement by statement, so a failure halfway leaves the earlier writes in place.
- **MyISAM (and other non-transactional engines) ignore `ROLLBACK`.** Mixed InnoDB/MyISAM transactions roll back only partially. `[V-MY-07]`
- DDL and `LOCK TABLES` commit implicitly.

## Triggers
- Triggers are `FOR EACH ROW` only, and cannot modify the table they fire on.
- **Rows deleted or updated by foreign-key cascades do not fire triggers.** An audit trigger on the child table misses cascaded deletes. The legacy audit data is incomplete in exactly that way. `[V-MY-04]`
- One trigger per timing and event before 5.7.2. From 5.7.2 there can be several, ordered by `FOLLOWS` / `PRECEDES`.

## Comparison, numbers, strings
- String-to-number comparison converts the string to a number: `'abc' = 0` and `'1abc' = 1` are true (with a warning). The same trap as PHP. `[V-MY-05]`
- `/` always returns a decimal (`5/2 = 2.5000`). `DIV` is integer division. `ROUND(2.5) = 3` and `ROUND(2.675, 2) = 2.68` on exact values, but **`ROUND` on `DOUBLE` follows the C library (usually half to even)**: `ROUND(2.5E0) = 2`. `[V-MY-05]`
- The default collations are case-insensitive. **Trailing spaces**: `PAD SPACE` collations (all pre-8.0 collations, `utf8mb4_general_ci`) ignore them in `=`, but 8.0's default `utf8mb4_0900_ai_ci` is `NO PAD`. Upgrading MySQL can change uniqueness and lookups. `[V-MY-06]`
- `utf8` means `utf8mb3`, which can't store emoji. Thai stored in `latin1` columns: see `../legacy-web/thai-locale.md`.
- Without `ONLY_FULL_GROUP_BY` (the default before 5.7.5), `GROUP BY` returns **arbitrary values** for columns that aren't aggregated. Reports built on that are nondeterministic. Flag them in the baseline determinism check.

## Session state and IDs
- User variables (`@var`) persist for the connection. With pooling, they leak between requests. Routines that read `@var` set by the caller have a hidden input parameter.
- `LAST_INSERT_ID()` after a multi-row `INSERT` returns the **first** generated ID. `ROW_COUNT()` counts only rows that actually changed, unless the client sets `CLIENT_FOUND_ROWS`.

## MariaDB differences to check
`sql_mode = ORACLE` (PL/SQL-like syntax), native `SEQUENCE` objects, `JSON` as an alias of `LONGTEXT`, `RETURNING` on `INSERT` / `DELETE`, and differing defaults for `sql_mode` and collations across versions.

## Capture recipe (baseline)
```bash
mysql -h host -u app -p'***' -B appdb -e "CALL usp_x(1, @o); SELECT @o AS out_param;" > case-01.tsv
```
`-B` prints tab-separated values with a header row per result set, and NULL as the text `NULL` (the `table_diff.py` default). Several result sets are printed one after another, each with its own header line, so split them before diffing. `[V-MY-CLI]`

## If porting to another engine instead
The things that break: `sql_mode` leniency, implicit string/number comparison, `PAD SPACE` collations, `0000-00-00` dates, `AUTO_INCREMENT` vs sequences, `ON DUPLICATE KEY UPDATE` (use `ON CONFLICT` / `MERGE`), `LIMIT` in subqueries, and handler semantics.
