#!/usr/bin/env python3
"""agy PreToolUse hook: only the owner merges into main. Blocks PR merges and pushes to main/master.

Ported from the claude repo's plugins/workflow/hooks/guard-main.py, and stricter: it closes gaps the original still has.
agy differs: a denial is JSON on stdout with exit 0, and a hook that crashes lets the call through,
so any error here denies. Self-check: --test
"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

PROTECTED = {"main", "master"}


def block(why):
    print(json.dumps({"decision": "deny", "reason": f"Blocked by zero-g's merge guard: {why}. Work on a feature "
                      "branch and open a PR; only the owner merges into main."}))
    sys.exit(0)


def current_branch(cwd):
    r = subprocess.run(["git", "-C", cwd or ".", "branch", "--show-current"],
                       capture_output=True, text=True)
    return r.stdout.strip()


def check_push(args, cwd, moved):
    if any(a.startswith(("--al", "--mi", "--br")) for a in args):  # git takes shortened flags
        block("pushing every branch")
    args = args[:next((i for i, a in enumerate(args) if a.startswith("#")), None)]  # a trailing comment
    positional, skip = [], False
    for i, a in enumerate(args):
        if skip:
            skip = False
        elif set(a) <= set("<>&|") or a in ("-o", "--push-option", "--repo", "--receive-pack", "--exec"):
            skip = True  # a redirection's target, or the flag's value
        elif not a.startswith("-") and not (a.isdigit() and args[i + 1:i + 2] and set(args[i + 1]) <= set("<>&")):
            positional.append(a)
    refspecs = positional[1:]  # first positional is the remote
    # no refspec, or HEAD: pushes the current branch (to its same-named upstream)
    targets = [r.lstrip("+").split(":")[-1] for r in refspecs] or ["HEAD"]
    for t in targets:
        t = t.removeprefix("refs/").removeprefix("heads/")
        if not t or set(t) & set("*$`{"):
            block("a push whose target branch I can't tell; name the branch")
        if t in ("HEAD", "@"):
            if moved:
                block("a push whose branch I can't tell from this command; name the branch")
            t = current_branch(cwd)
            if not t:
                block("pushing from a folder whose branch I can't tell")
        if t in PROTECTED:
            block(f"pushing to {t}")


MERGE_PATTERNS = [
    r"\bgh\b[^\n;&|]*\bpr\s+merge\b",           # gh pr merge, also with flags in between
    r"/pulls/[^/\s]+/merge\b|/merges\b",           # REST merge (gh api, curl)
    r"\b(mergePullRequest|enablePullRequestAutoMerge|mergeBranch|updateRefs?|createCommitOnBranch)\b",  # GraphQL
    r"/git/refs/heads/(main|master)\b",             # moving the ref directly
]
GIT_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish", "eval", "xargs"}


def segments(cmd):
    """Yield each simple command as a token list; a line shlex can't parse only matters if it pushes."""
    for line in cmd.splitlines():
        lex = shlex.shlex(line, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""  # `a#b` is no comment in a shell
        try:
            toks = list(lex)
        except ValueError:
            if re.search(r"\bgit\b.*\bpush\b", line):
                block("a git push I can't parse; run it on its own line")
            continue
        seg = []
        for t in toks:
            if t and set(t) <= set(";&|()"):
                yield seg
                seg = []
            else:
                seg.append(t)
        yield seg


def main():
    d = json.load(sys.stdin)
    call = d["toolCall"]
    args = call.get("args") or {}
    # an MCP call names its tool in the arguments, not in `name`
    tools = [v for v in (call["name"], *args.values()) if isinstance(v, str)]
    if any(v.endswith("merge_pull_request") for v in tools):
        block("merging a pull request")
    if "mcp" in call["name"] and any(v.endswith(("push_files", "create_or_update_file", "delete_file")) for v in tools):
        block("writing files straight to GitHub; commit and push a branch with git")
    if call["name"] != "run_command":
        return
    cmd = args["CommandLine"].replace("\\\n", " ")  # join `\` continuations
    moved = "(" in cmd  # a subshell's cd ends with it; from here on a push must name its branch
    cwd = args.get("Cwd") or d.get("cwd")
    if any(re.search(p, cmd) for p in MERGE_PATTERNS):
        block("merging a pull request or moving main")
    for seg in segments(cmd):
        moved = moved or any(t in ("pushd", "popd") or t.startswith("GIT_") for t in seg)
        if seg[:1] == ["cd"] and len(seg) > 1:
            cwd = os.path.join(cwd or ".", os.path.expanduser(seg[1]))
            continue
        names = [os.path.basename(t) for t in seg]  # /usr/bin/git counts as git
        nested = SHELLS & set(names)
        joined = " ".join(seg)
        if (nested or "$(" in joined or "`" in joined) and re.search(r"\bgit\b.*\bpush\b", joined):
            block("a git push inside a nested shell; run it directly")
        if "gh" in names and "pr" in seg and "merge" in seg[seg.index("pr"):]:
            block("merging a pull request")
        for g in [n for n, name in enumerate(names) if name == "git"]:  # `env -C /x/git git push`: try each
            i, gcwd, unsure = g + 1, cwd, moved
            while i < len(seg) and seg[i].startswith("-"):
                # -c push.default=…, --git-dir: a bare push may not go where the folder's branch says
                unsure = unsure or seg[i] not in ("-C", "--no-pager")
                if seg[i] in GIT_OPTS_WITH_ARG and i + 1 < len(seg):
                    if seg[i] == "-C":
                        gcwd = os.path.join(gcwd or ".", os.path.expanduser(seg[i + 1]))
                    i += 2
                else:
                    i += 1
            if i < len(seg) and seg[i] == "push":
                check_push(seg[i + 1:], gcwd, unsure)
            moved = moved or bool({"switch", "checkout", "symbolic-ref", "branch"} & set(seg[i:i + 1]))


def self_test():
    def denied(call, cwd="/tmp"):
        payload = call if isinstance(call, str) else json.dumps({"toolCall": call, "cwd": cwd})
        p = subprocess.run([sys.executable, "-I", os.path.abspath(__file__)], input=payload,
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        return json.loads(p.stdout).get("decision") == "deny"

    def sh(cmd, **args):
        return {"name": "run_command", "args": {"CommandLine": cmd, **args}}

    for cmd in ("gh pr merge 3 --squash", "gh pr merge --auto 3", "gh -R o/r pr merge 3",
                "gh api -X PUT repos/o/r/pulls/3/merge", "gh api -X PATCH repos/o/r/git/refs/heads/main",
                "gh api graphql -f query=mutation{mergePullRequest(input:{})}", "git push origin main",
                "git push origin +HEAD:refs/heads/main", "cd x && git push --force origin master",
                "git push --all", "git -c x=y --no-pager push origin main", "/usr/bin/git push origin main",
                "git \\\npush origin main", "bash -c 'git push origin main'", "cd /nonexistent && git push",
                "/bin/bash -c 'git push origin main'", "echo a#b && git push origin main",
                "git push origin heads/main", "git push origin 'refs/heads/*'", "git push origin $B",
                "git push --mirr origin", "gh pr -R o/r merge 3", "gh pr \\\n merge 3",
                "gh api repos/o/r/merges -f base=main", "git switch main && git push"):
        assert denied(sh(cmd)), cmd
    for cmd in ("git push -u origin feature/x", "git push origin main:feature/x", "git log main..HEAD",
                "make check", "git push -u origin feature/x 2>&1 | tail -3",
                "gh pr create --title 'merge guard'", "git commit -m 'never git push to main'", "gh pr create --base main"):
        assert not denied(sh(cmd)), cmd
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["git", "init", "-q", "-b", "main", t], check=True)
        assert denied(sh("git push"), cwd=t)
        for cmd in ("git push", "git push # done", "echo main | xargs git push origin", "git push 2>&1", "git push origin > log", "git push -o x origin", "git push origin @"):
            assert denied(sh(cmd, Cwd=t)), cmd
        subprocess.run(["git", "-C", t, "symbolic-ref", "HEAD", "refs/heads/feature/x"], check=True)
        assert not denied(sh("git push", Cwd=t)) and not denied(sh("git push origin HEAD 2>&1", Cwd=t))
        for cmd in ("pushd /x && git push", "(cd /x) && git push", "git --git-dir=/x/.git push", "GIT_DIR=/x git push",
                    "git -c push.default=matching push", "env -C /x/git git push origin main"):
            assert denied(sh(cmd, Cwd=t)), cmd
    assert denied({"name": "call_mcp_tool", "args": {"ToolName": "merge_pull_request"}})
    assert not denied({"name": "call_mcp_tool", "args": {"ToolName": "create_pull_request"}})
    assert denied({"name": "call_mcp_tool", "args": {"ToolName": "push_files"}})
    assert not denied({"name": "view_file", "args": {}})
    assert denied("not json") and denied({"name": "run_command", "args": {}})
    print("guard-main: all checks pass")


if sys.argv[1:] == ["--test"]:
    self_test()
else:
    try:
        main()
    except Exception as e:
        block(f"the guard failed ({type(e).__name__})")
    print("{}")  # no decision: agy's normal permission checks apply
