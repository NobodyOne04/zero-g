# zero-g

My Antigravity CLI (`agy`) setup: one agy plugin with ported copies of my Claude skills and a
rule giving agy its role: a full coder with the same access as Claude (ADR 0003), behind a merge guard.

## Commands
- `make check`: `agy plugin validate --strict .`, the guard's and drift script's self-tests, then drift
  against `~/.agents/claude` `origin/main` (`CLAUDE_REF=<ref>` to compare with a branch)
- `make install`: copy `plugin.json`, `hooks.json`, `hooks/`, `skills/`, `rules/` into `build/` and
  `agy plugin install ./build`. Rerun after every change: agy copies, it doesn't link.

## Layout
- `plugin.json`: the agy plugin manifest
- `skills/<name>/SKILL.md`: ported skills, each marked `ported-from: claude <path> @ blob <sha>`
- `rules/agy-role.md`: always-on rule, agy's role and what it may do today
- `hooks.json`, `hooks/guard-main.py`: the merge guard, ported from `claude` by hand (drift doesn't check it)
- `scripts/drift.py`: compares each port's blob with the claude repo (stdlib, `--test`)
- `docs/adr/`: decisions

## Conventions
- agy reads everything this repo installs: write skills for agy, not Claude.
- Port, don't fork: change a skill in `claude` first, then re-port it here (copy, redo the
  agy edits, put the new blob in the mark). `make check` fails until ports match.
- Never point `make install` at the repo root: agy would copy `.git` and `docs/`.
