---
name: new-session
description: 'Start the next task in a new session: a Herdr tab with Claude running, named and briefed. Use when the user clearly says to start the next task, e.g. "开始下一个任务", "开新 tab 做 #N", "herdr 开一个新的 tab, claude, rename 成 Grill #N".'
argument-hint: "[type] [#issue|#pr] [short title]"
---

Asking for this skill authorises the tab, the Claude session and its first
prompt. Pushing, merging and deleting branches still need the user's own words
in the same request. Needs Herdr: the TUI (`HERDR_ENV=1`) or app mode
(`HC_TERMINAL_ID` set; see Herdr in `~/.claude/CLAUDE.md`). Otherwise say so
and stop.

Finishing the current task is not yet starting the next one. While the next
task is only implied, carry on in this session.

## 1. Name

| Thing | With an issue or PR | Without |
| --- | --- | --- |
| Tab label and Claude session name, always identical | `<Type> #<n> - <短标题>` | `<Type> - <短标题>` |
| Herdr agent name (TUI only) | `<type>-<n>` | `<type>-<slug>` |
| Branch | `<kind>/<n>-<slug>` | `<kind>/<slug>` |

The type says how the new session works:

| Type | The session | Branch kind | Skill |
| --- | --- | --- | --- |
| `Wayfinder` | splits a goal too big for one session into decisions | `docs` | `/mattpocock-skills:wayfinder` |
| `Grill` | settles a plan by questioning the user | `docs` | `mattpocock-skills:grilling` |
| `Research` | answers a question from sources or experiments | `research` | `mattpocock-skills:research` (sources only) |
| `Prototype` | builds something throwaway to settle a design | `prototype` | `mattpocock-skills:prototype` |
| `Implement` | builds what is already settled | `feat` | `/mattpocock-skills:implement` |
| `Fix` | finds and repairs a defect | `fix` | `mattpocock-skills:diagnosing-bugs` |
| `Review` | judges a PR or branch | the branch under review | `mattpocock-skills:code-review` |
| `Task` | anything else: docs, chores, refactoring | `docs`, `chore`, `refactor` | none |

Take the type from the user's words, else from the work; ask when two fit and
would lead to different sessions. Find the issue or PR with `gh` when only a
topic was given; ask when several fit. Having none is fine. Write the title in
the user's language and leave the kind of work to the type:
`Prototype #179 - 项目管理界面`. Without a title, the label is `<Type> #<n>`.

Where a repo already uses another branch kind for the same work, follow the
repo.

## 2. Branch

If the user asked to finish the old branch first, do exactly that and confirm
it landed before going on. A session that will commit gets a new branch from
the up-to-date default branch; `Review` and work on a PR use the existing
branch. A session that only reads and talks needs none.

One checkout holds one branch. `herdr agent list` (TUI) or `hc ls` (app) shows
whose `cwd` is this checkout: if another session is working there, put the
branch in its own worktree (see Worktrees in `~/.claude/CLAUDE.md`). TUI: make it
with `herdr worktree create ... --label "<label>"` and keep
`.result.worktree.path` and `.result.root_pane.pane_id` for step 4. App: only
`git worktree add`; step 4 opens its space. Done when the directory the tab will
open in is on the right branch.

## 3. Handoff

`handoff` and `retro` are user-only, so the Skill tool refuses them. Read and
follow the installed file instead:

```bash
p=$(jq -er '.plugins["mattpocock-skills@mattpocock"][0].installPath' ~/.claude/plugins/installed_plugins.json)
cat "$p"/skills/productivity/handoff/SKILL.md
```

Its argument is the next task. Save to the session scratchpad. Besides what it
asks for, the document covers the issue or PR URL, the branch and directory,
what is confirmed and what is not, the standing constraints, and a **First
step** section. Give each constraint its source (the user's words, a file, an
issue) and the scope that source gives it, such as "the #179 prototype stays
out of `main`"; one without a source is marked unconfirmed. The first step ends
by reporting a plan or questions to the user, not by writing code, unless the
user said to start building.

## 4. Open

Write the first prompt to a file: "Read <handoff> and follow it, beginning with
First step". For a type whose skill starts with `/`, put that command in front,
on the same line. Then:

```bash
~/.claude/skills/new-session/scripts/open.sh <agent-name> "<label>" <dir> <prompt-file> [root-pane]
```

A worktree's tab opens in its own space; anything else opens beside this
session. In app mode a worktree with no space gets a new one. TUI: pass the root pane of a
worktree just created, so its first tab is used instead of a second one. The
script leaves the user's focus where it is and returns once the new agent is
working. If it exits non-zero, read the screen it names before resending (TUI:
the `herdr` skill; app: `hc read <t>`): the prompt may have arrived, or a trust
dialog may be waiting. Report the tab label, branch and handoff path.

## 5. Retro

Ask the user (AskUserQuestion, in their language) whether to run
`mattpocock-skills:retro` on this old session. On yes, read and follow
`skills/engineering/retro/SKILL.md` under the same install path, here. Done
when the user has answered and, on yes, has the retro's candidates.
