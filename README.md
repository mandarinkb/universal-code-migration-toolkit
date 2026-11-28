# Universal Code Migration Toolkit

Claude Code skills for incremental, behavior-preserving migration of legacy code to a modern language that **you choose**: PHP 5 → Go, Classic ASP → C#, JSP/Struts → Kotlin/Spring, Perl CGI → Python, and so on.

The workflow is language-agnostic. On top of it, the toolkit ships deep hazard catalogues for **legacy web stacks** (PHP 4/5, Classic ASP, JSP/Struts, Perl CGI), guides for **moving business logic out of stored procedures and triggers** (SQL Server, Oracle, MySQL/MariaDB, PostgreSQL), a guide to **Thai text, encodings and Buddhist-era dates**, and scripts that capture and diff the old and new systems' actual behavior.

## Core principles

1. **Behavior before syntax**: preserve externally observable behavior, not source code structure.
2. **Feature by feature**: migrate one bounded feature at a time while old and new run side by side.
3. **Evidence-based**: cite paths, symbols and lines, and separate CONFIRMED / INFERRED / ASSUMED.
4. **Quirks are features until an owner says otherwise**: never silently "fix" observable legacy behavior.
5. **Golden master first**: capture what the running source does before writing target code.
6. **Safe boundaries**: the source is read-only, and schema, URL, contract and encoding changes need approval.
7. **Parity is demonstrated**: PROVEN / PARTIALLY_PROVEN / NOT_PROVEN, backed by executed diffs.

## Contents

```text
skills/
├── legacy-migrate/                 ← entry point: phased, resumable workflow (state in migration/STATUS.md)
│   ├── SKILL.md
│   ├── references/phases/          00-initialize … 10-release (one file per phase, loaded on demand)
│   ├── references/legacy-web/      php-legacy, classic-asp, jsp-struts, perl-cgi, thai-locale, web-cutover
│   ├── references/database/        moving stored procs/triggers into app code: T-SQL, PL/SQL, MySQL, PL/pgSQL
│   ├── templates/                  STATUS, FEATURE, ADR
│   ├── schemas/                    MIGRATION_CONFIG.example.yaml, TEST_CASES.schema.json
│   └── scripts/detect_encoding.py  finds TIS-620/cp874 files, charset declarations, Thai mojibake
├── behavior-parity-testing/
│   ├── scripts/http_parity.py      capture + diff HTTP behavior (sessions, redirects, charset-aware)
│   ├── scripts/table_diff.py       diff DB table dumps by key (NULL ≠ '')
│   └── references/                 golden-master workflow, running legacy systems locally
├── universal-code-analysis/
├── business-logic-extraction/
├── dependency-mapping/
├── target-architecture-design/
└── universal-language-migration/
agents/                             optional subagents: analyst, architect, developer, qa, reviewer
tests/db-verification/              plan for checking the database claims against live engines
```

The skills reference each other by relative path (`../behavior-parity-testing/...`), so **install all of them together, side by side**.

## Requirements

- Claude Code.
- Python 3.8+ (the scripts use only the standard library).
- A way to run the legacy system for baseline capture, usually Docker on an x86 host for old PHP/Tomcat/MySQL images. Classic ASP needs Windows/IIS.
- Target-language toolchain.

## Installation

Per project (recommended):

```bash
mkdir -p /path/to/project/.claude/skills /path/to/project/.claude/agents
cp -R skills/* /path/to/project/.claude/skills/
cp -R agents/* /path/to/project/.claude/agents/
```

For all projects (user level):

```bash
mkdir -p ~/.claude/skills ~/.claude/agents
cp -R skills/* ~/.claude/skills/
cp -R agents/* ~/.claude/agents/
```

If files with the same names already exist, back them up and merge them deliberately.

## Usage

Just describe the task. `legacy-migrate` triggers on requests like:

- "Migrate this PHP 5 app in ./legacy to Go 1.23 with chi, starting with the report pages"
- "แปลงระบบ ASP เก่าในโฟลเดอร์ old-erp เป็น C# .NET 8"
- "Continue the migration" (it resumes from `migration/STATUS.md`)

The skill then:
1. Runs phases 00–03 once (initialize, configure, analyze, map dependencies, choose the first feature).
2. Loops phases 04–09 for each feature (rules, baseline, architecture, plan, implement, review, verify).
3. Runs phase 10 for cutover.
4. Stops at every approval gate and records your decision in `STATUS.md`.

For a single small script, it offers a **lite track** with four documents instead of about 23.

You can also invoke a companion skill directly, e.g. "use behavior-parity-testing to diff ./capture/source against ./capture/target".

## Safety and limitations

- Never point experimental code at a production database or production traffic without explicit authorization.
- Never put secrets, credentials or real personal data into prompts or fixtures.
- Expected results that couldn't be observed are `UNVERIFIED`, never invented.
- Skills provide guidance; they do not guarantee correctness. Human review and executed tests remain essential.

## Versioning

Keep this toolkit under version control and record which version each migration used.
