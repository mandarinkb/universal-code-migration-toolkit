# DB behavior verification plan

> แผนทดสอบข้อเท็จจริงในไฟล์ `skills/legacy-migrate/references/database/*.md` กับ DB จริงทั้ง 4 ตัว
> เปิด Claude Code ที่ root ของ repo นี้ แล้วสั่ง: **"อ่าน tests/db-verification/DB_VERIFICATION_PLAN.md แล้วทำตาม"**

## Purpose

The dialect files in `skills/legacy-migrate/references/database/` (`tsql.md`, `plsql.md`, `mysql.md`, `plpgsql.md`) make behavioral claims tagged `[V-…]`. They were written from documentation and experience, not run against live engines. This plan runs each claim on a real engine, records the result, and corrects the reference files where reality differs.

You are done when:
1. Every `[V-…]` tag in those files has a row in `tests/db-verification/RESULTS.md` with the actual output and engine version.
2. Every FAIL has been fixed in the reference text (or the claim removed), and the fix is described in `RESULTS.md`.
3. Each dialect file has a line under its title: `Verified against <engine version> on <date> (tests/db-verification/RESULTS.md).`
4. Every container you created has been removed.

Get the full current tag list with:
```bash
grep -oh "\[V-[A-Z]*-[A-Za-z0-9]*\]" -r skills/legacy-migrate/references/database | sort -u
```
If a tag appears there but not in this plan, write a check for it in the same style.

## Where to run

The Mac has no Docker. Use the Docker host described in the user's global `~/.claude/CLAUDE.md` (the Mini PC, reached with `ssh minipc`). Follow its rules, in particular:

- **Before creating anything, state this plan and get the user's yes:**
  - a directory `~/ucmt-dbtest/` on the host
  - containers named `ucmt-mssql`, `ucmt-oracle`, `ucmt-mysql`, `ucmt-pg` (and optionally `ucmt-mariadb`), run **one at a time** and removed after use
  - images pulled: `mcr.microsoft.com/mssql/server:2022-latest`, `gvenzl/oracle-free:23-slim`, `mysql:8.4`, `postgres:16` (optional `mariadb:11.4`)
  - **no published ports**: everything runs through `docker exec`, so there are no port conflicts
- Never touch containers, volumes or images you did not create. The host runs the user's own mysql and postgres containers.
- Check that each tag exists first: `docker buildx imagetools inspect <image>`.
- Check memory with `free -h`. SQL Server and Oracle each need about 2 GB, which is why they run one at a time.
- Record which images were already present (`docker images`) before pulling, so cleanup removes only what you pulled.
- The passwords below are throwaway values for containers with no published ports. Never reuse them.

Copy the check scripts from this file into `~/ucmt-dbtest/` on the host (via `scp` or a heredoc over ssh), then run them.

## Recording results

Create `tests/db-verification/RESULTS.md`:

```markdown
| ID | Engine + version | Expected | Actual | Result | Note / fix applied |
|---|---|---|---|---|---|
| V-TSQL-01 | SQL Server 2022 (16.0.x) | off_rows=2; on_rows=0 | … | PASS/FAIL/PARTIAL | … |
```

Paste the raw output for each engine underneath, in a collapsible `<details>` block. For PARTIAL (true but with conditions you discovered), rewrite the claim to state the conditions. Do not soften a claim into vagueness. Either it is true as stated, or it gets corrected.

---

## 1. SQL Server (T-SQL)

```bash
docker run -d --name ucmt-mssql -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Ucmt-Test-2026!' mcr.microsoft.com/mssql/server:2022-latest
# wait until `docker logs ucmt-mssql` shows "SQL Server is now ready for client connections"
docker exec ucmt-mssql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P 'Ucmt-Test-2026!' -C -Q "CREATE DATABASE ucmt"
docker cp ~/ucmt-dbtest/tsql_checks.sql ucmt-mssql:/tmp/
docker exec ucmt-mssql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P 'Ucmt-Test-2026!' -C -d ucmt -e -i /tmp/tsql_checks.sql
```
(In older images the tools are at `/opt/mssql-tools/bin`, without `-C`.) Do **not** pass `-b`: several checks rely on the batch continuing after an error.

`tsql_checks.sql`:
```sql
SELECT @@VERSION AS version, SERVERPROPERTY('Collation') AS server_collation;
GO
-- V-TSQL-01  XACT_ABORT OFF: failed statement aborted, transaction continues
CREATE TABLE t01 (id int PRIMARY KEY);
GO
SET XACT_ABORT OFF;
BEGIN TRAN; INSERT t01 VALUES (1); INSERT t01 VALUES (1); INSERT t01 VALUES (2); COMMIT;
GO
SELECT COUNT(*) AS v01_off_rows FROM t01;                 -- expect 2
GO
CREATE TABLE t01b (id int PRIMARY KEY);
GO
SET XACT_ABORT ON;
BEGIN TRAN; INSERT t01b VALUES (1); INSERT t01b VALUES (1); INSERT t01b VALUES (2); COMMIT;
GO
SET XACT_ABORT OFF;
SELECT COUNT(*) AS v01_on_rows, @@TRANCOUNT AS trancount FROM t01b;   -- expect 0, 0
GO
-- V-TSQL-02  RAISERROR does not roll back
CREATE TABLE t02 (id int);
GO
BEGIN TRAN; INSERT t02 VALUES (10); RAISERROR('boom', 16, 1); COMMIT;
GO
SELECT COUNT(*) AS v02_rows_after_raiserror FROM t02;     -- expect 1
GO
-- V-TSQL-03  nested BEGIN TRAN; ROLLBACK goes to outermost
BEGIN TRAN; BEGIN TRAN; SELECT @@TRANCOUNT AS v03_before; ROLLBACK; SELECT @@TRANCOUNT AS v03_after;  -- expect 2, 0
GO
-- V-TSQL-05  ANSI_NULLS stored with the procedure
SET ANSI_NULLS OFF;
GO
CREATE PROCEDURE p05 AS BEGIN DECLARE @x int = NULL; SELECT CASE WHEN @x = NULL THEN 'eq' ELSE 'ne' END AS v05_inside_proc; END
GO
SET ANSI_NULLS ON;
GO
EXEC p05;                                                  -- expect eq
DECLARE @x int = NULL; SELECT CASE WHEN @x = NULL THEN 'eq' ELSE 'ne' END AS v05_adhoc;   -- expect ne
GO
-- V-TSQL-06  NULL concatenation, ISNULL typing
SELECT 'a' + NULL AS v06_plus_null, CONCAT('a', NULL) AS v06_concat_null;    -- expect NULL, a
DECLARE @v5 varchar(5) = NULL;
SELECT ISNULL(@v5, 'longer text') AS v06_isnull, COALESCE(@v5, 'longer text') AS v06_coalesce;  -- expect 'longe', 'longer text'
GO
-- V-TSQL-06b  trailing spaces
SELECT CASE WHEN 'a' = 'a  ' THEN 1 ELSE 0 END AS v06b_eq, LEN('a  ') AS v06b_len, DATALENGTH('a  ') AS v06b_dlen;  -- expect 1, 1, 3
GO
-- V-TSQL-07  integer division
SELECT 5/2 AS v07_int_div, 5/2.0 AS v07_dec_div;           -- expect 2, 2.500000
GO
-- V-TSQL-08  rounding / truncation
SELECT ROUND(2.5, 0) AS v08_r, ROUND(2.675, 2) AS v08_r2, CAST(2.7 AS int) AS v08_cast, ROUND(CAST(2.5 AS float), 0) AS v08_float;
-- expect 3.0, 2.680, 2, (record float result)
GO
-- V-TSQL-09  DATETIME rounding to 1/300 s
SELECT CAST('2024-01-01 23:59:59.999' AS datetime) AS v09_dt, CAST('2024-01-01 23:59:59.999' AS datetime2) AS v09_dt2;
-- expect 2024-01-02 00:00:00.000, 2024-01-01 23:59:59.9990000
GO
-- V-TSQL-11  default collation is case-insensitive
SELECT CASE WHEN 'abc' = 'ABC' THEN 1 ELSE 0 END AS v11_ci;   -- expect 1 (with SQL_Latin1_General_CP1_CI_AS)
GO
-- V-TSQL-12  Thai in VARCHAR: Thai collation stores cp874 bytes; Latin collation turns Thai into '?'
CREATE TABLE t12 (v_thai varchar(10) COLLATE Thai_CI_AS, v_latin varchar(10) COLLATE SQL_Latin1_General_CP1_CI_AS, n nvarchar(10));
GO
DECLARE @s nvarchar(10) = NCHAR(3652) + NCHAR(3607) + NCHAR(3618);   -- 'ไทย'
INSERT t12 VALUES (@s, @s, @s);
SELECT DATALENGTH(v_thai) AS v12_dl_thai, CAST(v_latin AS varbinary(10)) AS v12_latin_bytes, DATALENGTH(n) AS v12_dl_n,
       CASE WHEN CAST(v_thai AS nvarchar(10)) = @s THEN 'roundtrip-ok' ELSE 'lost' END AS v12_thai_roundtrip FROM t12;
-- expect 3, 0x3F3F3F ('???'), 6, roundtrip-ok
GO
-- V-TSQL-13  trigger fires once per statement
CREATE TABLE t13 (id int); CREATE TABLE t13_log (n int);
GO
CREATE TRIGGER trg13 ON t13 AFTER INSERT AS INSERT t13_log SELECT COUNT(*) FROM inserted;
GO
INSERT t13 VALUES (1), (2), (3);
SELECT COUNT(*) AS v13_trigger_runs, MAX(n) AS v13_rows_seen FROM t13_log;   -- expect 1, 3
GO
-- V-TSQL-14  @@IDENTITY vs SCOPE_IDENTITY with a trigger
CREATE TABLE a14 (id int IDENTITY(1,1), v int); CREATE TABLE b14 (id int IDENTITY(100,1), v int);
GO
CREATE TRIGGER trg14 ON a14 AFTER INSERT AS INSERT b14 (v) SELECT v FROM inserted;
GO
INSERT a14 (v) VALUES (1);
SELECT @@IDENTITY AS v14_at_identity, SCOPE_IDENTITY() AS v14_scope_identity;  -- expect 100, 1
GO
-- V-TSQL-15  doomed transaction in CATCH with XACT_ABORT ON
CREATE TABLE t15 (id int PRIMARY KEY);
GO
SET XACT_ABORT ON;
BEGIN TRY BEGIN TRAN; INSERT t15 VALUES (1); INSERT t15 VALUES (1); COMMIT; END TRY
BEGIN CATCH SELECT XACT_STATE() AS v15_xact_state; IF XACT_STATE() <> 0 ROLLBACK; END CATCH;
SET XACT_ABORT OFF;
GO
-- expect -1
-- V-TSQL-16  nested procedure sees caller's #temp
CREATE PROCEDURE inner16 AS SELECT COUNT(*) AS v16_rows_seen_by_inner FROM #t16;
GO
CREATE PROCEDURE outer16 AS BEGIN CREATE TABLE #t16 (x int); INSERT #t16 VALUES (1), (2); EXEC inner16; END
GO
EXEC outer16;                                               -- expect 2
GO
-- V-TSQL-CLI fixture: two result sets + OUT param + return code
CREATE PROCEDURE cli_demo @a int, @o int OUTPUT AS
BEGIN SET NOCOUNT ON; SELECT @a AS a, CAST(NULL AS varchar(5)) AS b, N'ไทย' AS c; SELECT 'second' AS s; SET @o = @a * 2; RETURN 7; END
GO
```

**V-TSQL-CLI**: run the capture recipe from `tsql.md` against `cli_demo` (the `sqlcmd ... -W -s $'\t' ... | sed '2d'` line) and check:
- the header line, the `----` separator line, NULL shown as `NULL`, and how the second result set is separated
- whether Thai survives (try `-f 65001` if it doesn't)
- that `python3 skills/behavior-parity-testing/scripts/table_diff.py` reads the output when compared against itself (copy it back to the Mac)

Correct the recipe in `tsql.md` to whatever actually works.

Cleanup: `docker rm -f ucmt-mssql`

## 2. Oracle (PL/SQL)

```bash
docker run -d --name ucmt-oracle -e ORACLE_PASSWORD=ucmt_test gvenzl/oracle-free:23-slim
# wait for "DATABASE IS READY TO USE!" in `docker logs -f ucmt-oracle` (can take minutes)
docker cp ~/ucmt-dbtest/plsql_checks.sql ucmt-oracle:/tmp/
docker exec ucmt-oracle sqlplus -s system/ucmt_test@localhost/FREEPDB1 @/tmp/plsql_checks.sql
```

`plsql_checks.sql`:
```sql
SET SERVEROUTPUT ON
SET ECHO ON
SET LINESIZE 200
SELECT banner_full FROM v$version;
SELECT value AS charset FROM nls_database_parameters WHERE parameter = 'NLS_CHARACTERSET';
-- V-ORA-01  '' is NULL
SELECT CASE WHEN '' IS NULL THEN 'null' ELSE 'not null' END AS v01_empty_is, NVL(TO_CHAR(LENGTH('')), '(null)') AS v01_len FROM dual;
-- expect null, (null)
-- V-ORA-02  concatenation ignores NULL
SELECT NULL || 'a' AS v02_cat FROM dual;                       -- expect a
-- V-ORA-03  NUMBER rounds half away from zero; BINARY_DOUBLE half to even
SELECT ROUND(2.5) AS v03_r1, ROUND(-2.5) AS v03_r2, ROUND(2.675, 2) AS v03_r3, ROUND(2.5d) AS v03_bd FROM dual;
-- expect 3, -3, 2.68, 2
-- V-ORA-04  DDL commits implicitly
CREATE TABLE o04a (id NUMBER);
INSERT INTO o04a VALUES (1);
CREATE TABLE o04b (id NUMBER);
ROLLBACK;
SELECT COUNT(*) AS v04_rows_survived FROM o04a;                -- expect 1
-- V-ORA-05  autonomous transaction survives caller rollback
CREATE TABLE o05_log (msg VARCHAR2(20));
CREATE TABLE o05_data (id NUMBER);
CREATE OR REPLACE PROCEDURE o05_logit(p VARCHAR2) AS PRAGMA AUTONOMOUS_TRANSACTION;
BEGIN INSERT INTO o05_log VALUES (p); COMMIT; END;
/
INSERT INTO o05_data VALUES (1);
EXEC o05_logit('kept')
ROLLBACK;
SELECT (SELECT COUNT(*) FROM o05_data) AS v05_data_rows, (SELECT COUNT(*) FROM o05_log) AS v05_log_rows FROM dual;
-- expect 0, 1
-- V-ORA-06  unhandled exception rolls back only that call's work
CREATE TABLE o06 (id NUMBER PRIMARY KEY);
INSERT INTO o06 VALUES (1);
BEGIN INSERT INTO o06 VALUES (2); INSERT INTO o06 VALUES (2); END;
/
SELECT LISTAGG(id, ',') WITHIN GROUP (ORDER BY id) AS v06_ids FROM o06;    -- expect 1
ROLLBACK;
-- V-ORA-07  SELECT INTO raises NO_DATA_FOUND / TOO_MANY_ROWS
CREATE TABLE o07 (id NUMBER);
INSERT INTO o07 VALUES (1); INSERT INTO o07 VALUES (2); COMMIT;
DECLARE v NUMBER;
BEGIN
  BEGIN SELECT id INTO v FROM o07 WHERE id = 999; EXCEPTION WHEN NO_DATA_FOUND THEN DBMS_OUTPUT.PUT_LINE('v07 NO_DATA_FOUND'); END;
  BEGIN SELECT id INTO v FROM o07; EXCEPTION WHEN TOO_MANY_ROWS THEN DBMS_OUTPUT.PUT_LINE('v07 TOO_MANY_ROWS'); END;
END;
/
-- V-ORA-08  Thai Buddha calendar
ALTER SESSION SET NLS_CALENDAR = 'Thai Buddha';
SELECT TO_CHAR(DATE '2024-01-15', 'DD/MM/YYYY') AS v08_be FROM dual;     -- expect 15/01/2567
ALTER SESSION SET NLS_CALENDAR = 'GREGORIAN';
-- V-ORA-09  ROWNUM before ORDER BY
CREATE TABLE o09 (id NUMBER);
INSERT INTO o09 VALUES (3); INSERT INTO o09 VALUES (1); INSERT INTO o09 VALUES (2); COMMIT;
SELECT id AS v09_first FROM o09 WHERE ROWNUM <= 1 ORDER BY id;   -- expect 3 (insertion order), not 1
-- V-ORA-10  VARCHAR2 byte semantics with Thai (AL32UTF8 DB)
CREATE TABLE o10 (v VARCHAR2(3));
INSERT INTO o10 VALUES (UNISTR('\0E44\0E17\0E22'));             -- expect ORA-12899
CREATE TABLE o10c (v VARCHAR2(3 CHAR));
INSERT INTO o10c VALUES (UNISTR('\0E44\0E17\0E22'));            -- expect success
SELECT LENGTHB(v) AS v10_bytes FROM o10c;                        -- expect 9
-- V-ORA-CLI fixture
CREATE OR REPLACE PROCEDURE cli_demo(p_rc OUT SYS_REFCURSOR, p_in NUMBER, p_out OUT NUMBER) AS
BEGIN OPEN p_rc FOR SELECT p_in AS a, CAST(NULL AS VARCHAR2(5)) AS b, UNISTR('\0E44\0E17\0E22') AS c FROM dual; p_out := p_in * 2; END;
/
EXIT
```

**V-ORA-CLI**: run the recipe from `plsql.md` against `cli_demo`. Check the CSV quoting (`SET MARKUP CSV ON QUOTE OFF` may be needed), the header, NULL rendering, how `PRINT o` appears in the file, and the Thai output (set `NLS_LANG=AMERICAN_AMERICA.AL32UTF8` in the exec environment if needed). Fix the recipe to what works.

Cleanup: `docker rm -f ucmt-oracle`

## 3. MySQL (and optionally MariaDB)

```bash
docker run -d --name ucmt-mysql -e MYSQL_ROOT_PASSWORD=ucmt_test -e MYSQL_DATABASE=ucmt mysql:8.4
# wait for "ready for connections" (port 3306) in docker logs
docker exec -i ucmt-mysql mysql -uroot -pucmt_test --force -vvv ucmt < ~/ucmt-dbtest/mysql_checks.sql
```
`--force` keeps going after the expected errors, and `-vvv` echoes each statement next to its output.

`mysql_checks.sql`:
```sql
SELECT VERSION() AS version, @@GLOBAL.sql_mode AS global_sql_mode;
-- V-MY-01  routine runs with the sql_mode stored at creation
SET SESSION sql_mode = '';
CREATE PROCEDURE p01() SELECT @@SESSION.sql_mode AS v01_inside_mode;
CREATE TABLE m01 (v VARCHAR(2));
CREATE PROCEDURE p01b() INSERT INTO m01 VALUES ('abcdef');
SET SESSION sql_mode = 'STRICT_TRANS_TABLES';
CALL p01();                                    -- expect '' (empty)
CALL p01b();                                   -- expect success (truncation warning)
SELECT v AS v01_stored FROM m01;               -- expect ab
INSERT INTO m01 VALUES ('abcdef');             -- expect ERROR 1406 (strict, ad hoc)
-- V-MY-02  SELECT INTO with no rows leaves the variable unchanged
CREATE TABLE m02 (id INT);
DELIMITER //
CREATE PROCEDURE p02() BEGIN DECLARE v INT DEFAULT 42; SELECT id INTO v FROM m02 WHERE id = 999; SELECT v AS v02_value; END//
DELIMITER ;
CALL p02();                                    -- expect 42 (warning 1329)
-- V-MY-03  NOT FOUND handler fired by SELECT INTO inside a cursor loop
CREATE TABLE m03 (id INT); INSERT INTO m03 VALUES (1), (2), (3);
CREATE TABLE m03_lookup (id INT);
DELIMITER //
CREATE PROCEDURE p03() BEGIN
  DECLARE done INT DEFAULT 0; DECLARE v INT; DECLARE x INT; DECLARE n INT DEFAULT 0;
  DECLARE c CURSOR FOR SELECT id FROM m03 ORDER BY id;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = 1;
  OPEN c;
  l: LOOP
    FETCH c INTO v;
    IF done THEN LEAVE l; END IF;
    SET n = n + 1;
    SELECT id INTO x FROM m03_lookup WHERE id = v;
  END LOOP;
  CLOSE c;
  SELECT n AS v03_rows_processed;
END//
DELIMITER ;
CALL p03();                                    -- expect 1 (not 3)
-- V-MY-04  FK cascades do not fire triggers
CREATE TABLE m04_parent (id INT PRIMARY KEY) ENGINE=InnoDB;
CREATE TABLE m04_child (id INT PRIMARY KEY, pid INT, FOREIGN KEY (pid) REFERENCES m04_parent(id) ON DELETE CASCADE) ENGINE=InnoDB;
CREATE TABLE m04_audit (child_id INT);
CREATE TRIGGER m04_trg AFTER DELETE ON m04_child FOR EACH ROW INSERT INTO m04_audit VALUES (OLD.id);
INSERT INTO m04_parent VALUES (1); INSERT INTO m04_child VALUES (10, 1);
DELETE FROM m04_parent WHERE id = 1;
SELECT (SELECT COUNT(*) FROM m04_child) AS v04_child_rows, (SELECT COUNT(*) FROM m04_audit) AS v04_audit_rows;  -- expect 0, 0
-- V-MY-05  comparison, division, rounding
SELECT 'abc' = 0 AS v05_abc_eq_0, '1abc' = 1 AS v05_1abc_eq_1, 5/2 AS v05_div, 5 DIV 2 AS v05_intdiv,
       ROUND(2.5) AS v05_r_exact, ROUND(2.5E0) AS v05_r_double, ROUND(2.675, 2) AS v05_r2;
-- expect 1, 1, 2.5000, 2, 3, 2, 2.68
-- V-MY-06  case-insensitivity and PAD SPACE vs NO PAD
SELECT 'abc' = 'ABC' AS v06_ci,
       'a' = 'a ' COLLATE utf8mb4_0900_ai_ci AS v06_nopad,
       'a' = 'a ' COLLATE utf8mb4_general_ci AS v06_pad;
-- expect 1, 0, 1
-- V-MY-07  MyISAM ignores ROLLBACK
CREATE TABLE m07 (id INT) ENGINE=MyISAM;
START TRANSACTION; INSERT INTO m07 VALUES (1); ROLLBACK;
SELECT COUNT(*) AS v07_rows_after_rollback FROM m07;   -- expect 1
-- V-MY-CLI fixture
DELIMITER //
CREATE PROCEDURE cli_demo(IN a INT, OUT o INT) BEGIN
  SELECT a AS a, NULL AS b, 'ไทย' AS c; SELECT 'second' AS s; SET o = a * 2; END//
DELIMITER ;
```

**V-MY-CLI**: run the recipe from `mysql.md` (`mysql -B ... -e "CALL cli_demo(1, @o); SELECT @o AS out_param;"`). Check how several result sets are laid out, NULL shown as `NULL`, and that Thai survives (the client may need `--default-character-set=utf8mb4`). Fix the recipe.

**MariaDB (optional)**: run the same script on `mariadb:11.4` (named `ucmt-mariadb`, root password env `MARIADB_ROOT_PASSWORD`, client `mariadb`). V-MY-06 needs a MariaDB collation instead of `utf8mb4_0900_ai_ci` (try `utf8mb4_uca1400_ai_ci`). Record any differences in `mysql.md`.

If V-MY-04 shows audit rows on a newer version, the claim depends on the version. Rewrite it with the version boundary.

Cleanup: `docker rm -f ucmt-mysql` (and `ucmt-mariadb`)

## 4. PostgreSQL (PL/pgSQL)

```bash
docker run -d --name ucmt-pg -e POSTGRES_PASSWORD=ucmt_test postgres:16
docker exec -i ucmt-pg psql -U postgres -X -e < ~/ucmt-dbtest/plpgsql_checks.sql
```

`plpgsql_checks.sql`:
```sql
SELECT version();
-- V-PG-01  exception block rolls back its own writes
CREATE TABLE p01 (id int PRIMARY KEY);
DO $$ BEGIN
  BEGIN
    INSERT INTO p01 VALUES (1);
    INSERT INTO p01 VALUES (1);
  EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'v01 caught';
  END;
END $$;
SELECT count(*) AS v01_rows FROM p01;          -- expect 0
-- V-PG-02  SELECT INTO without STRICT
CREATE TABLE p02 (id int); INSERT INTO p02 VALUES (1), (2);
DO $$ DECLARE v int := 42; BEGIN
  SELECT id INTO v FROM p02 WHERE id = 999; RAISE NOTICE 'v02 no rows -> %', v;
  SELECT id INTO v FROM p02 ORDER BY id;    RAISE NOTICE 'v02 many rows -> %', v;
END $$;
-- expect notices: <NULL>, 1
-- V-PG-03  division, rounding, NULL concatenation
SELECT 5/2 AS v03_int_div, round(2.5) AS v03_r_num, round(2.5::float8) AS v03_r_f8, round(2.675, 2) AS v03_r2,
       'a' || NULL AS v03_cat_null, concat('a', NULL) AS v03_concat_null;
-- expect 2, 3, 2, 2.68, NULL, a
-- V-PG-04  BEFORE trigger returning NULL silently skips the row
CREATE TABLE p04 (v int);
CREATE FUNCTION p04_skip() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.v < 0 THEN RETURN NULL; END IF; RETURN NEW; END $$;
CREATE TRIGGER p04_trg BEFORE INSERT ON p04 FOR EACH ROW EXECUTE FUNCTION p04_skip();
INSERT INTO p04 VALUES (-1);                   -- expect "INSERT 0 0", no error
SELECT count(*) AS v04_rows FROM p04;          -- expect 0
-- V-PG-05  now() fixed within a transaction
BEGIN;
SELECT now() AS n1, clock_timestamp() AS c1 \gset
SELECT pg_sleep(1);
SELECT now() = :'n1'::timestamptz AS v05_now_unchanged, clock_timestamp() > :'c1'::timestamptz AS v05_clock_moved;
COMMIT;
-- expect t, t
-- V-PG-06  procedure COMMIT only outside an explicit transaction
CREATE TABLE p06 (id int);
CREATE PROCEDURE p06_commit() LANGUAGE plpgsql AS $$ BEGIN INSERT INTO p06 VALUES (1); COMMIT; END $$;
CALL p06_commit();                             -- expect success
BEGIN; CALL p06_commit(); ROLLBACK;            -- expect ERROR: invalid transaction termination
SELECT count(*) AS v06_rows FROM p06;          -- expect 1
-- V-PG-07  case-sensitive text comparison
SELECT 'abc' = 'ABC' AS v07_eq;                -- expect f
-- V-PG-CLI fixture
CREATE FUNCTION cli_demo(a int) RETURNS TABLE (a_out int, b text, c text) LANGUAGE sql AS $$ SELECT a, NULL::text, 'ไทย' $$;
CREATE PROCEDURE cli_proc(IN a int, INOUT o int) LANGUAGE plpgsql AS $$ BEGIN o := a * 2; END $$;
```

**V-PG-CLI**: run both recipe lines from `plpgsql.md` (`psql -X -A -F $'\t' -P footer=off -P null=NULL ...`) against `cli_demo(1)` and `CALL cli_proc(1, NULL)`. Confirm the tab separation, the header, `NULL` rendering, that there is no footer, and that Thai survives. Feed the output to `table_diff.py`. Fix the recipe.

Cleanup: `docker rm -f ucmt-pg`

---

## Final steps

1. Cleanup on the host: confirm that `docker ps -a --filter name=ucmt-` is empty. Remove only the images you pulled (checked against the list you recorded before pulling), and remove `~/ucmt-dbtest/` if the user agrees.
2. Update the four dialect files: fix every FAIL, add the "Verified against …" line under each title, and keep the `[V-…]` tags so the claims stay traceable to `RESULTS.md`.
3. In `db-logic-migration.md`, update the paragraph about `[V-…]` tags to say which engines and versions were verified.
4. Show the user the summary (PASS / FAIL / PARTIAL counts per engine, plus what changed). Commit only if the user asks.
