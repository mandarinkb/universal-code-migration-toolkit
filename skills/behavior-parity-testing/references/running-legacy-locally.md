# Running a legacy web system for baseline capture

A baseline needs the old system running in an environment you control, against fixture data, with outbound side effects caught. Before starting anything, agree with the user on **where** (local Docker, a VM, a staging copy) and **which data** (a sanitized dump). Containers, ports and installed packages on a shared machine need their approval.

## General rules
- **Match production versions** of the language runtime, extensions, web server and DB engine. Get them from `phpinfo()`, `web.config`, the server inventory, or by asking. A different minor version can change results (for example `htmlspecialchars` defaults, or `sql_mode`).
- **Copy production configuration**: `php.ini`, `.htaccess`, `web.xml` / `server.xml`, IIS settings, DB server settings (`sql_mode`, `character_set_server`, `collation_server`, `time_zone`, `lower_case_table_names`).
- **Same timezone and locale** as production (`TZ=Asia/Bangkok`, and the same OS locale if the code calls `setlocale`).
- **Fixture DB**: sanitized, small, and reproducible (a SQL file plus a reset script). Document it in `FIXTURES.md`. Never use a production DB, and never commit PII.
- **Catch side effects**: point SMTP at Mailpit or MailHog, external APIs at a stub, and file writes at a temp volume. Disable cron unless the case needs it.
- **Freeze time if you can**: if the output depends on "today", either run with a fixed clock (`faketime` / libfaketime in the container) or plan normalization rules for it.
- Check that an image tag exists before planning around it: `docker buildx imagetools inspect <image>:<tag>`. Old tags are often amd64 only, so run them on an x86 host or use `--platform linux/amd64`.

## PHP (4/5/7)
- Official images `php:<ver>-apache` exist for 5.6 and 7.x. Older 5.x tags have limited availability, so check them. For PHP 4 or early 5, build from a distro image of that era, or run on a VM.
- `mysql_*` is available up to 5.6. On 7+, the legacy code needs a shim, which modifies the source, so prefer the matching old runtime.
- In 5.3 and earlier, `register_globals` and `magic_quotes_gpc` must be set exactly as in production.
- MySQL: `mysql:5.5`, `5.6` and `5.7` images (amd64). Start them with the production charset and `sql_mode`, for example `--character-set-server=latin1 --collation-server=latin1_swedish_ci --sql-mode=""`.
- Sketch:
  ```yaml
  services:
    legacy:
      image: php:5.6-apache
      volumes: ["./legacy:/var/www/html:ro", "./php.ini:/usr/local/etc/php/php.ini:ro"]
      environment: {TZ: Asia/Bangkok}
      ports: ["8081:80"]
    db:
      image: mysql:5.6
      command: ["--character-set-server=latin1", "--sql-mode="]
      environment: {MYSQL_ROOT_PASSWORD: fixture-only, TZ: Asia/Bangkok}
      volumes: ["./fixture.sql:/docker-entrypoint-initdb.d/fixture.sql:ro"]
    mail:
      image: axllent/mailpit
  ```
  Mount the source **read-only** (`:ro`).

## Classic ASP
- It needs Windows and IIS. The choices are a Windows VM (IIS with the ASP feature enabled), Windows Server containers (which need a Windows host), or an existing non-production server.
- Inventory and install the same COM components (`regsvr32`) at the same versions. A missing component changes behavior.
- Access `.mdb` databases need the Jet/ACE OLEDB driver with the right bitness (the 32-bit app pool setting matters).
- If no runnable environment is possible, capture from an existing staging server only with approval and only with read-only cases. Mark stateful cases `UNVERIFIED`.

## JSP / Struts / Java EE
- `tomcat:<ver>-jre<ver>` images cover many old Tomcat/JRE pairs. Check the tag. Match the JVM default locale and timezone flags (`-Duser.timezone`, `-Duser.language`, `-Duser.country`), because they change date and number behavior (see `../../legacy-migrate/references/legacy-web/thai-locale.md`).
- Deploy the exact WAR or EAR that runs in production if you can, rather than rebuilding from source.
- For WebLogic/WebSphere/JBoss-specific apps, use a VM or a vendor dev image. Container differences such as URI encoding and session handling matter.

## Perl CGI
- `httpd` with `mod_cgi`, or a distro image of the right era with the matching Perl. Install the same CPAN module versions (from `cpanfile`, a `Carton` snapshot, or a list taken from the production server).
- mod_perl apps behave differently from plain CGI (globals persist between requests), so run them the same way production does.

## When the source cannot be run at all
Say so plainly and offer the best alternative evidence:
1. Recorded production traffic (access logs plus sanitized request/response samples), with approval
2. Existing manual test scripts or QA spreadsheets
3. Read-only cases against staging
4. Code reading, where every case is marked `UNVERIFIED`

The parity verdict can then be no better than PARTIALLY_PROVEN, and the report must say why.
