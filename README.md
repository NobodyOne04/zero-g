# zero-g

My Antigravity (agy) setup: the skills and rules agy needs to take over work from Claude Code,
kept in step with my [`claude`](https://github.com/NobodyOne04/claude) repo.

agy is the second coder: Claude gives it tasks through a launcher (ADR 0014 in `claude`,
[ADR 0002](docs/adr/0002-agy-is-the-second-coder.adr)). Once its merge guard exists, it is also the backup writer when Claude is
out of quota ([ADR 0012 in claude](https://github.com/NobodyOne04/claude/blob/main/docs/adr/0012-agy-is-the-backup-writer.adr)).
This repo is one agy plugin ([ADR 0001](docs/adr/0001-zero-g-is-an-agy-plugin-of-ported-skills.adr)):

| Part | What |
|---|---|
| `skills/` | `commit-style`, `github-flow`, `new-project`, `codex`, `adr-manager`, `architecture-review`, `security-audit`, `dotfiles`, ported from `claude` with agy's wording |
| `rules/agy-role.md` | agy's role next to Claude and Codex; read-only in sessions I start until its merge guard exists |

Install or update: `make install`. Check ports against `claude`: `make check`.
