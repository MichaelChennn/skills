---
name: new-session
description: 'Start the next task in a new agent session, briefed by a handoff, with a retro offered for this one. Use when the user clearly says to start the next task, e.g. "开始下一个任务", "开新 tab 做 #N".'
argument-hint: "[type] [#issue|#pr] [short title]"
---

Start a new task in a new session: name it, give it a branch if it will commit, write a handoff, open it with a first prompt, then offer a retro on this session.
Asking for this skill authorises the new session and its first prompt.
Pushing, merging and deleting branches still need the user's own words.
Needs the mattpocock-skills plugin, `gh` and `jq`; Herdr (TUI or app) is optional.

## 1. Name

| Thing | With an issue or PR | Without |
| --- | --- | --- |
| Agent session name | `<Type> #<n> - <短标题>` | `<Type> - <短标题>` |
| Branch | `<kind>/<n>-<slug>` | `<kind>/<slug>` |
| Herdr agent name (for `herdr-tui`) | `<type>-<n>` | `<type>-<slug>` |

Herdr shows the session name as the tab name; nothing else needs naming.

| Type | The session | Branch kind | Skill |
| --- | --- | --- | --- |
| `Wayfinder` | splits a goal too big for one session into decisions | `docs` | `wayfinder`* |
| `Grill` | settles a plan by questioning the user | `docs` | `grilling` |
| `Research` | answers a question from sources (experiments: no skill) | `research` | `research` |
| `Prototype` | builds something throwaway to settle a design | `prototype` | `prototype` |
| `Implement` | builds what is already settled | `feat` | `implement`* |
| `Fix` | finds and repairs a defect | `fix` | `diagnosing-bugs` |
| `Review` | judges a PR or branch | the branch under review | `code-review` |
| `Task` | anything else: docs, chores, refactoring | `docs`, `chore`, `refactor` | none |

Skills are from `mattpocock-skills:`.
`*` marks user-only skills: the new session can't load them itself, so step 4 puts `/mattpocock-skills:<skill>` in the first prompt.
The handoff's suggested skills name the others.

Take the type from the user's words, else from the work.
Ask when two types fit and would lead to different sessions.
When only a topic is given, search issues and PRs with `gh`.
Ask when several match, and go without one when none does.
Write the title in the user's language without repeating the type, such as:

- `Prototype #179 - 项目管理界面`.
- Without a title, `Grill #179`.

Where the repo uses another branch kind for the same work, follow the repo.

## 2. Branch

A session that will commit gets a new branch from the up-to-date default branch.
`Review` and PR work use the existing branch.
A session that only reads and talks needs none.
If the user asked to finish the old branch first, do that and confirm it landed before branching.

Use a worktree when a session other than this one works in this checkout.
Put it where the user's instructions say, else `../<repo>-<slug>`.

- `herdr-tui`: find other sessions in `herdr agent list` by `cwd`.
  Create the worktree with `herdr worktree create --cwd <repo> --branch <branch> --base <ref> --label "<name>" --no-focus`, and keep `.result.worktree.path` and `.result.root_pane.pane_id` for step 4.
- `herdr-app`: find other sessions in `hc ls`: entries whose `agent` is not a shell, whose `cwd` is inside this checkout, and whose `address` is not `$HC_TERMINAL_ID`.
  Create the worktree with `git worktree add <path> -b <branch> <ref>`; step 4 opens its space.
- Neither: ask the user whether another session works here, and create the worktree as in `herdr-app`.

Done when the directory the session will open in is on the right branch.

## 3. Handoff

`handoff` is user-only, so the Skill tool refuses it; read its file from the plugin install and follow it here:

```bash
p=$(jq -er '.plugins["mattpocock-skills@mattpocock"][0].installPath' ~/.claude/plugins/installed_plugins.json)
cat "$p"/skills/productivity/handoff/SKILL.md
```

Its argument is the next task.
Save the handoff to this session's scratchpad if it has one, else where `handoff` says.
Besides what it asks for, it covers:

- the issue or PR URL, and the branch and directory from step 2
- what is confirmed and what is not
- the standing constraints, each with its source (the user's words, a file, an issue) and the scope that source gives it, e.g. "the #179 prototype stays out of `main`"; a constraint without a source is marked unconfirmed
- a **First step**, which ends by reporting a plan or questions to the user, unless the user said to start building

Done when the handoff is saved and you have its path for step 4.

## 4. Open

Write the first prompt to a file: `Read <handoff> and follow it, beginning with First step`.
For a `*` skill, put `/mattpocock-skills:<skill>` in front, on the same line.
Then run `scripts/open.sh` from this skill's folder:

```bash
<skill-dir>/scripts/open.sh <agent-name> "<session name>" <dir> <prompt-file> [root-pane]
```

- `herdr-tui`: pass the root pane of a worktree created in step 2, so its empty first tab is used.
- `herdr-app`: a worktree opens in its own space, anything else beside this session.
- Neither: the script prints a command; give it to the user to run in a new terminal.

In Herdr the user's focus stays put, and the script returns once the new session is working.
If it exits non-zero, read the screen it names before resending (TUI: `herdr pane read`; app: `hc read <t>`): the prompt may have arrived, or a trust dialog may be waiting.

Done when the new session is working, or the user has the command.
Report the session name, branch and handoff path.

## 5. Retro

Ask the user whether to run a retro on this session (AskUserQuestion where available).
`retro` is user-only too: on yes, read `skills/engineering/retro/SKILL.md` under the install path from step 3 and follow it here.

Done when the user has declined, or has the retro's candidates.
