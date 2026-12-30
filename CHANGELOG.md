# Changelog

## Unreleased

### Changed
- zero-g 0.3.0: agy is a full coder with the same access as Claude, in every session I start; a hook blocks PR merges and pushes to `main` (ADR 0003)
- zero-g 0.2.1: re-port `codex`, `github-flow` and `adr-manager`; Codex is the third coder (ADR 0015 in `claude`), in the skills and in agy's role rule; agy never writes in repos where Gemini writes the tests
- zero-g 0.2.0: agy's role rule: the second coder, tasks come through Claude's launcher; still read-only in sessions I start (ADR 0002)
- zero-g 0.1.1: the claude repo is `~/.agents/claude` (archminimal-setup ADR-0015): the `codex` skill's launcher path and the drift check follow (old `~/projects/claude` still found); `dotfiles` re-ported with the new repo locations

### Added
- zero-g 0.1.0: agy plugin with 8 skills ported from `claude` (commit-style, github-flow, new-project, codex, adr-manager, architecture-review, security-audit, dotfiles), the `agy-role` rule, `make install` and a drift check (ADR 0001)
