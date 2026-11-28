# Project instructions

## Commit messages

Follow the Conventional Commits rules in the user-level `~/.claude/CLAUDE.md`. Additions for this repo:

- Skill files (`SKILL.md`, `references/`, `scripts/`) are the product, so changes to them are `feat` / `fix` / `refactor`, not `docs`. `docs` is for README, INSTALL_TH, CLAUDE.md and other files that skills don't load. `test` is for `tests/`.
- Preferred scopes: `legacy-migrate`, `parity`, `analysis`, `rules`, `deps`, `architecture`, `language-migration`, `db`, `legacy-web`, `agents`, `scripts`, `tests`.
- Breaking (`!` plus a `BREAKING CHANGE:` footer) includes renaming or removing a skill, changing a script's CLI flags or exit codes, changing the `cases.json` / `normalize.json` / schema formats, and moving a reference file that other skills link to by relative path.
