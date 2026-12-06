#!/usr/bin/env python3
"""Open the next task in a new agent session. See SKILL.md, step 4.

The agent decides the type, ID, subject, slug and whether the task changes the
repo. This script turns those into the session name, branch and worktree,
creates the worktree, opens the session in Herdr and sends the first prompt.

Example:
  open.py --type feat --id 42 --subject "登录页" --slug login-page --changes \
          --handoff /tmp/handoff-login-page.md
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

# Session types that are not conventional commits types, and the branch type
# each one gets when it changes the repo. Review works on the PR's own branch.
SESSION_TYPES = {
    "wayfinder": "docs",
    "grill": "docs",
    "retro": "docs",
    "research": "docs",
    "prototype": "feat",
    "review": None,
}
CC_TYPES = {"feat", "fix", "docs", "refactor", "perf", "test",
            "build", "ci", "chore", "style", "revert"}

# Same default as herdr-app's "New worktree" button.
WORKTREE_ROOT = Path.home() / ".herdr" / "worktrees"


def run(*cmd, cwd=None):
    """Run a command and return its stdout; stop the script if it fails."""
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"failed: {' '.join(cmd)}\n{p.stderr.strip()}")
    return p.stdout.strip()


# ---------------------------------------------------------------- names

def format_id(raw):
    """42 -> #42, PR57 -> PR#57, IAMEAIN-12345 stays, nothing -> Self."""
    if not raw:
        return "Self"
    raw = raw.strip().lstrip("#")
    if raw.isdigit():
        return f"#{raw}"
    m = re.fullmatch(r"(?i)pr\s*#?\s*(\d+)", raw)
    if m:
        return f"PR#{m.group(1)}"
    if re.fullmatch(r"[A-Z][A-Z0-9]*-\d+", raw):
        return raw
    sys.exit(f"unknown ID format: {raw}")


def session_name(type_, id_, subject):
    """#42: Feat - 登录页"""
    return f"{id_}: {type_.capitalize()} - {subject}"


def new_branch(type_, id_, slug):
    """feat/42-login-page, feat/IAMEAIN-12345-login-page, feat/login-page."""
    kind = type_ if type_ in CC_TYPES else SESSION_TYPES[type_]
    num = "" if id_ == "Self" else id_.lstrip("#") + "-"
    return f"{kind}/{num}{slug}"


# ---------------------------------------------------------------- git

def main_checkout(cwd):
    """The repo's main checkout, even when called from inside a worktree."""
    common = run("git", "rev-parse", "--path-format=absolute",
                 "--git-common-dir", cwd=cwd)
    return Path(common).parent


def existing_worktree(repo, branch):
    """Path of a worktree that already has this branch checked out, if any."""
    out = run("git", "worktree", "list", "--porcelain", cwd=repo)
    path = None
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line == f"branch refs/heads/{branch}":
            return Path(path)
    return None


def default_branch(repo):
    """origin's default branch, e.g. main."""
    ref = subprocess.run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
                         cwd=repo, capture_output=True, text=True).stdout.strip()
    return ref.split("/", 1)[1] if ref else "main"


def make_worktree(repo, branch, is_new):
    """Create (or reuse) the worktree for a branch. Returns its path and how
    it was got, for the card."""
    found = existing_worktree(repo, branch)
    if found:
        return found, "existing worktree, reused"
    run("git", "fetch", "origin", cwd=repo)
    path = WORKTREE_ROOT / repo.name / branch.replace("/", "-")
    path.parent.mkdir(parents=True, exist_ok=True)
    if is_new:
        base = f"origin/{default_branch(repo)}"
        run("git", "worktree", "add", "-b", branch, str(path), base, cwd=repo)
        how = f"new from {base}"
    else:
        # An existing branch, e.g. a PR's: git tracks origin/<branch> by itself.
        run("git", "worktree", "add", str(path), branch, cwd=repo)
        how = "new worktree"
    link_included(repo, path)
    return path, how


def checked_out(folder):
    """The branch checked out in a folder, as the card shows it."""
    out = subprocess.run(["git", "branch", "--show-current"], cwd=folder,
                         capture_output=True, text=True).stdout.strip()
    return out or "(detached HEAD)"


def link_included(repo, worktree):
    """Symlink what .worktreeinclude lists (.env, data folders, ...) into the
    worktree. Same file as Claude Code's, but linked instead of copied, so big
    data folders cost nothing. Plain paths and globs only, no ! patterns."""
    include = repo / ".worktreeinclude"
    if not include.exists():
        return
    for line in include.read_text().splitlines():
        pattern = line.strip().strip("/")
        if not pattern or pattern.startswith("#"):
            continue
        for src in repo.glob(pattern):
            dst = worktree / src.relative_to(repo)
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.symlink_to(src)


# ---------------------------------------------------------------- herdr

def herdr_open(folder, argv, prompt, tab_name, new_space):
    """Open the session beside this one, or in the worktree's space.
    Returns the new terminal's id. The user's focus stays where it is."""
    me = json.loads(run("hc", "get", os.environ["HC_TERMINAL_ID"]))
    my_space_id = me["labels"]["herdr.space"]
    spaces = json.loads(run("herdr-app", "ls"))["spaces"]
    # Space ids in `ls` may carry a machine prefix: "wsl/s3".
    my_space = next(s for s in spaces
                    if s["id"] == my_space_id or s["id"].endswith("/" + my_space_id))
    machine = my_space.get("machine") or ""

    args = {"folder": str(folder), "argv": argv, "task": prompt, "focus": False}
    if tab_name:
        args["name"] = tab_name

    if new_space:
        # A worktree that already has a space gets a tab there; else a new space,
        # named after its folder.
        target = next((s for s in spaces if s.get("folder") == str(folder)
                       and (s.get("machine") or "") == machine), None)
        if target:
            cmd, args["space"] = "tab.new", target["id"]
        else:
            cmd = "space.new"
            args.update(machine=machine, name=folder.name)
    else:
        cmd, args["space"] = "tab.new", my_space["id"]

    out = json.loads(run("herdr-app", "do", cmd, json.dumps(args)))
    terminal = out["terminal"].split("/")[-1]

    # herdr-app sends the prompt once the agent is ready; wait until it works.
    for _ in range(30):
        # status is null until the agent reports one.
        status = json.loads(run("hc", "get", terminal)).get("status") or {}
        state = status.get("state")
        if state == "working":
            return terminal
        if state == "blocked":
            # e.g. "trust this folder" for a folder Claude has not opened before.
            sys.exit(f"terminal {terminal} is blocked ({status.get('msg')}): hc read {terminal}")
        time.sleep(1)
    sys.exit(f"terminal {terminal} not working after 30s (state: {state}): hc read {terminal}")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Open the next task in a new session.")
    ap.add_argument("--type", required=True, help="cc type or wayfinder/grill/retro/research/prototype/review")
    ap.add_argument("--id", help="42, PR57 or IAMEAIN-12345; leave out for Self")
    ap.add_argument("--subject", required=True, help="short title in the user's language")
    ap.add_argument("--slug", help="english kebab-case, for a new branch")
    ap.add_argument("--branch", help="existing branch the task belongs to, e.g. an issue's or a PR's; "
                                     "opens in its worktree, made if missing, with or without --changes")
    ap.add_argument("--changes", action="store_true", help="the task commits: without --branch, make a new branch")
    ap.add_argument("--agent", default="claude", choices=["claude", "codex"])
    ap.add_argument("--skill", help="user-only skill to start with, e.g. mattpocock-skills:implement")
    ap.add_argument("--handoff", required=True)
    ap.add_argument("--dry-run", action="store_true", help="print the names, change nothing")
    a = ap.parse_args()

    type_ = a.type.lower()
    if type_ not in CC_TYPES and type_ not in SESSION_TYPES:
        sys.exit(f"unknown type: {a.type}")
    id_ = format_id(a.id)
    name = session_name(type_, id_, a.subject)

    # Which branch, if any. A task that belongs to a branch works in that
    # branch's worktree, whether or not it commits. Review never makes one.
    branch, is_new = a.branch, False
    if a.changes and not branch:
        if type_ == "review":
            sys.exit("review works on the PR's branch: pass --branch")
        if not a.slug:
            sys.exit("a new branch needs --slug")
        branch, is_new = new_branch(type_, id_, a.slug), True

    repo = main_checkout(os.getcwd())
    if not branch:
        folder, how = Path.cwd(), "current folder"
    elif a.dry_run:
        found = existing_worktree(repo, branch)
        folder = found or WORKTREE_ROOT / repo.name / branch.replace("/", "-")
        how = ("existing worktree, reused" if found
               else f"new from origin/{default_branch(repo)}" if is_new else "new worktree")
    else:
        folder = None
    if not a.dry_run:
        handoff = Path(a.handoff)
        if not handoff.is_file() or handoff.stat().st_size == 0:
            sys.exit(f"empty or missing handoff: {handoff}")
        if branch:
            folder, how = make_worktree(repo, branch, is_new)
    # A folder other than this one gets its own space.
    elsewhere = folder.resolve() != Path.cwd().resolve()

    prompt = f"Read {Path(a.handoff).resolve()} and follow it, beginning with First step"
    if a.skill:
        prompt = f"/{a.skill} {prompt}"

    # Claude shows its session name as the tab name and follows /rename, so the
    # tab stays unnamed. Codex has no session name: name its tab instead.
    if a.agent == "claude":
        argv, tab_name = ["claude", "--name", name], None
    else:
        argv, tab_name = ["codex"], name

    terminal = "-"
    if not a.dry_run:
        if os.environ.get("HC_TERMINAL_ID"):
            terminal = herdr_open(folder, argv, prompt, tab_name, new_space=elsewhere)
        else:
            # Outside Herdr: the user runs this in a new terminal.
            print("Run in a new terminal:")
            print(f"cd {shlex.quote(str(folder))} && {shlex.join(argv + [prompt])}")

    # The card the old session shows the user.
    print(f"Session  : {name}")
    print(f"Agent    : {a.agent}")
    # Always the branch the folder is on, so landing on main is never missed.
    shown = checked_out(folder) if folder.exists() else branch
    print(f"Branch   : {shown}  ({how})")
    print(f"Folder   : {folder}")
    print(f"Handoff  : {a.handoff}")
    print(f"Terminal : {terminal}")


if __name__ == "__main__":
    main()
