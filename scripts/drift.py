#!/usr/bin/env python3
"""Fail when a ported skill's Claude original changed since it was ported (ADR 0001).

Each skills/<name>/SKILL.md carries, right after its frontmatter:
    <!-- ported-from: claude <path> @ blob <git blob sha> -->
The blob sha is a hash of the source file's content, so it survives squash merges.
This compares it with the same path on the claude repo's origin/main (override with CLAUDE_REF).

Usage: drift.py [--test]
"""
import glob
import os
import re
import subprocess
import sys

# the skills ADR 0001 ports and the one source each must point at; missing or mismatched fails
REQUIRED = {
    "commit-style": "plugins/workflow/skills/commit-style/SKILL.md",
    "github-flow": "plugins/workflow/skills/github-flow/SKILL.md",
    "new-project": "plugins/workflow/skills/new-project/SKILL.md",
    "codex": "plugins/workflow/skills/codex/SKILL.md",
    "adr-manager": "plugins/engineering/skills/adr-manager/SKILL.md",
    "architecture-review": "plugins/engineering/skills/architecture-review/SKILL.md",
    "security-audit": "plugins/engineering/skills/security-audit/SKILL.md",
    "dotfiles": "plugins/dotfiles/skills/dotfiles/SKILL.md",
}
MARK = re.compile(r"<!-- ported-from: claude (\S+) @ blob ([0-9a-f]{40}) -->")
# the claude repo lives in ~/.agents/claude (archminimal-setup ADR-0015); older machines: ~/projects/claude
_DEFAULT = next((p for p in ("~/.agents/claude", "~/projects/claude") if os.path.isdir(os.path.expanduser(p))), "~/.agents/claude")
CLAUDE = os.path.expanduser(os.environ.get("CLAUDE_REPO", _DEFAULT))
REF = os.environ.get("CLAUDE_REF") or "origin/main"  # empty would make git read the index


def parse(text):
    """Return (path, blob) from the line right after the frontmatter, or None if it isn't a mark."""
    if not text.startswith("---\n"):
        return None
    _, sep, body = text[4:].partition("\n---\n")
    m = MARK.fullmatch(body.split("\n", 1)[0]) if sep else None
    return (m.group(1), m.group(2)) if m else None


def current_blob(path):
    r = subprocess.run(["git", "-C", CLAUDE, "rev-parse", f"{REF}:{path}"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def check(skills_dir, blob_of=current_blob, required=REQUIRED):
    """Return a list of problems; empty means every required port exists and matches its source."""
    found = sorted(glob.glob(os.path.join(skills_dir, "*", "SKILL.md")))
    have = {os.path.basename(os.path.dirname(f)) for f in found}
    problems = [f"{name}: required skill missing" for name in sorted(set(required) - have)]
    for f in found:
        name = os.path.basename(os.path.dirname(f))
        mark = parse(open(f).read())
        if not mark:
            problems.append(f"{name}: no ported-from mark")
            continue
        path, blob = mark
        if name in required and path != required[name]:
            problems.append(f"{name}: mark points at {path}, expected {required[name]}")
            continue
        now = blob_of(path)
        if now is None:
            problems.append(f"{name}: {path} not found at {REF} in {CLAUDE}")
        elif now != blob:
            problems.append(f"{name}: {path} changed in claude since the port; re-port it")
    return problems


def main():
    if subprocess.run(["git", "-C", CLAUDE, "fetch", "-q", "--prune", "origin"]).returncode != 0:
        sys.exit("drift: git fetch in the claude repo failed; can't check")
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    problems = check(os.path.join(here, "skills"))
    for p in problems:
        print(f"drift: {p}")
    if problems:
        sys.exit(1)
    print("drift: every ported skill matches its source")


def selftest():
    import tempfile
    a, b = "a" * 40, "b" * 40
    assert parse(f"---\nname: x\n---\n<!-- ported-from: claude plugins/x/SKILL.md @ blob {a} -->\n") == ("plugins/x/SKILL.md", a)
    assert parse("---\nname: x\n---\nno mark\n") is None
    assert parse(f"---\nname: x\n---\nintro\n<!-- ported-from: claude p/x @ blob {a} -->\n") is None  # not first line
    with tempfile.TemporaryDirectory() as d:
        def put(name, body):
            os.makedirs(os.path.join(d, name))
            open(os.path.join(d, name, "SKILL.md"), "w").write(f"---\nname: {name}\n---\n{body}\n")
        put("same", f"<!-- ported-from: claude p/same @ blob {a} -->")
        put("moved", f"<!-- ported-from: claude p/moved @ blob {a} -->")
        put("gone", f"<!-- ported-from: claude p/gone @ blob {a} -->")
        put("bare", "no mark")
        put("swapped", f"<!-- ported-from: claude p/same @ blob {a} -->")  # another skill's mark
        blobs = {"p/same": a, "p/moved": b}
        req = {n: f"p/{n}" for n in ("same", "moved", "gone", "bare", "swapped", "lost")}
        got = check(d, blobs.get, required=req)
        assert got == ["lost: required skill missing",
                       "bare: no ported-from mark",
                       f"gone: p/gone not found at {REF} in {CLAUDE}",
                       "moved: p/moved changed in claude since the port; re-port it",
                       "swapped: mark points at p/same, expected p/swapped"], got
    print("drift: all checks pass")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--test"] else main()
