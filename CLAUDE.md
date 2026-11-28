# Project instructions

## Commit messages

Every commit follows [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/).

```text
<type>(<scope>)<!>: <description>

<body>

<footer(s)>
```

### Header
- **type** (required, lowercase), one of:

  | Type | Use for |
  |---|---|
  | `feat` | New capability: a new skill, reference file, script, script option, or new guidance in a skill |
  | `fix` | Correcting wrong guidance, a wrong fact in a reference, or a script bug |
  | `docs` | README, INSTALL_TH, CLAUDE.md, and other docs that skills don't load |
  | `refactor` | Restructuring skills/scripts without changing behavior or guidance |
  | `test` | Test plans, fixtures, verification results (`tests/`) |
  | `perf` | Making a script faster or lighter |
  | `style` | Formatting only |
  | `build` / `ci` | Packaging, CI configuration |
  | `chore` | Housekeeping (`.gitignore`, renames with no content change) |
  | `revert` | Reverting an earlier commit (body says `Reverts <sha>`) |

  Skill files (`SKILL.md`, `references/`, `scripts/`) are the product, so changes to them are `feat` / `fix` / `refactor`, not `docs`.
- **scope** (optional, lowercase noun), preferably one of: `legacy-migrate`, `parity`, `analysis`, `rules`, `deps`, `architecture`, `language-migration`, `db`, `legacy-web`, `agents`, `scripts`, `tests`. Leave it out when a change spans many areas.
- **description**: imperative mood ("add", not "added"/"adds"), lowercase first letter, no trailing period, the whole header no longer than 72 characters.
- **`!`** after the type/scope marks a breaking change.

### Body (optional)
A blank line after the header, then explain *what* and *why* (not how), wrapped at about 72 characters. Bullets are fine.

### Footers
- `BREAKING CHANGE: <what breaks and how to migrate>`. Use it together with `!` in the header.
- Breaking for this repo means renaming or removing a skill, changing a script's CLI flags or exit codes, changing the `cases.json` / `normalize.json` / schema formats, or moving a reference file that other skills link to by relative path.
- Other trailers use the `Token: value` form (`Refs: #12`, `Co-Authored-By: …`). Keep the attribution trailer Claude Code adds as the last footer.

### Scope of a commit
One logical change per commit. If a change needs two types (for example a script fix and a new reference file), make two commits.

### Examples
```text
feat(db): add stored-procedure migration guides for four engines

fix(parity): decode cp874 bodies before comparing HTML

feat(parity)!: rename --charset to --request-charset

BREAKING CHANGE: http_parity.py capture no longer accepts --charset;
use --request-charset.

test(db): add live-engine verification plan for [V-…] claims

docs: describe database references in INSTALL_TH
```
