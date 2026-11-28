# 01 — Configure source and target

**Goal:** pin down exactly what we are migrating from and to.

## Steps
1. Confirm the source and target paths exist, or mark them missing.
2. Detect from evidence (manifests, file headers, server config, `phpinfo`/`web.config`/`web.xml`, Dockerfiles, deploy scripts) the source language(s), versions, framework, web server, runtime, DB engine and version, package manager, test tools and deployment model. A file extension alone does not identify a framework.
3. **Target:** ask the user for target language, version and framework if they did not give them. Do not choose for them. If they ask for advice, give trade-offs, but the decision is theirs.
4. Record encoding and timezone facts early: source file encoding, HTML charset, DB/table/column charsets and collations, connection charset, server timezone, DB timezone. These cause the worst silent data bugs in legacy web ports.
5. Identify the legacy stack and read its `references/legacy-web/*.md` file now. Also read `thai-locale.md` if Thai text appears anywhere.
6. Create or update:
   - `migration/MIGRATION_CONFIG.yaml` (start from `schemas/MIGRATION_CONFIG.example.yaml`)
   - `migration/TOOLCHAIN_MATRIX.md`: source vs target runtimes and tools, versions, and how each will be run locally (see `../behavior-parity-testing/references/running-legacy-locally.md` for the source side)
7. Explain compatibility constraints and missing toolchains.

## Gate
The user confirms source/target languages, versions and paths. Ask only the questions you genuinely need answered.
