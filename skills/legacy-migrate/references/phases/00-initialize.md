# 00 — Initialize

**Goal:** a factual workspace before any code changes. Runs once per project.

## Steps
1. Inspect the workspace structure without modifying application code. Identify likely source root(s), any existing target root, build files, test commands, CI files, docs and repository boundaries.
2. If several repositories are present, map them and ask which are in scope. Do not guess.
3. Do not assume source language, framework or target language. Mark unknowns `TBD`.
4. Create `migration/` with:
   - `STATUS.md` (from `templates/STATUS_TEMPLATE.md`): current phase `00`, no feature yet
   - `PROJECT_CONTEXT.md`: what the system appears to be, who uses it, repo map
   - `MIGRATION_POLICY.md`: copy the ground rules from SKILL.md, plus any team policy the user gives you
   - `OPEN_QUESTIONS.md`
5. Redact any credential values you see.

## Constraints
No code changes, no dependency installs, no destructive commands.

## Close
Summarize what you found, list the files you created and the open questions. The next phase is 01, which needs the target language from the user.
