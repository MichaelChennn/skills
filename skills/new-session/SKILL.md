---
name: new-session
description: 'Start the next task in a new agent session, briefed by a handoff, with a retro offered for this one. Use when the user clearly says to start the next task, e.g. "start the next task", "open a new tab for #N", "开始下一个任务", "开新 tab 做 #N".'
argument-hint: "[type] [#issue|PR#n|JIRA-ID] [subject]"
---

Start the next task in a new session that begins with only the context it needs.
Asking for this skill authorises the new session and its first prompt: don't ask the user to confirm names or placement.
Pushing, merging and deleting branches still need the user's own words.
Needs `git` and `python3`; `gh` for GitHub issues and PRs; herdr-app with `hc` to open the session itself.

You decide five things: type, ID, subject, slug, and whether the task changes the repo.
`scripts/open.py` turns them into names, creates the worktree and opens the session.

## 1. Understand the task

Take the task from the user's words and this session.

- Personal repo (`origin` is on github.com under `michaelchennn`): given an issue or PR number, read it with `gh issue view` / `gh pr view`. Given only a topic, search with `gh`; ask when several match, go without an ID when none does.
- Any other repo is work: the user gives the context in their words. Take a Jira ID (`ABC-12345`) only from them.

Done when you can state the task in one sentence.

## 2. Decide

**Type.** A conventional commits type (`feat`, `fix`, `docs`, ...) for work that commits, or one of these:

| Type | The session | Branch type | Skill |
| --- | --- | --- | --- |
| `wayfinder` | splits a goal too big for one session into decisions | none | `wayfinder`* |
| `grill` | settles a plan by questioning the user | none | `grilling` |
| `retro` | reviews a session and proposes improvements | none | `retro`* |
| `research` | answers a question from sources | `docs` | `research` |
| `prototype` | builds something throwaway to settle a design; never merged | `feat` | `prototype` |
| `review` | judges a PR or an implementation | the PR's branch | `code-review` |

Skills are from `mattpocock-skills:`. `*` marks user-only skills: pass them as `--skill`.
Take the type from the user's words, else from the work; ask only when two fit and would lead to different sessions.

Other names to be decided:
- **ID**: An issue number, `PR57`, a Jira ID, or nothing (the session gets `Self`).
- **Subject**: A short title in the language the user writes in, without the type.
- **Branch**: Which branch the task belongs to, e.g. the issue's or the PR's.
  If it has one, pass `--branch`, whether or not the session commits: it opens in that branch's worktree, made if missing.
  Never let "it does not commit" send it to this folder: this folder may be on another branch, or on main.
- **Changes**: Whether the session will commit to this repo.
  A task that commits and has no branch yet gets a new one from the up-to-date default branch.
  A task with neither opens in a new tab beside this session, in this folder.
  If the user asked to finish the current branch first, do that and confirm it landed before step 4.
- **Slug**: For a new branch: English, kebab-case, 2–5 words.

The script builds the names from these:

| | Example |
| --- | --- |
| Session | `#42: Feat - 登录页`, `PR#57: Review - Login page`, `ABC-12345: Grill - Permission model`, `Self: Docs - 整理 README` |
| Branch | `feat/42-login-page`, `feat/ABC-12345-login-page`, `docs/readme` (no ID for `Self`) |
| Worktree | `~/.herdr/worktrees/<repo>/<branch, / as ->` |

## 3. Handoff

Write the handoff to `$TMPDIR` (else `/tmp`) as `handoff-<slug or ID>.md`, never into the repo.
It is the new session's only context, so keep it short: what the next task needs, not the story of this session.
Reference issues, PRs, files, commits and docs by URL or path instead of copying them.
Redact secrets and personal data.

Sections, in this order; leave one out when it has nothing:

- **Task**: one or two sentences, and the issue / PR / Jira ID.
- **Decided**: each item with its source (the user's words, a file, an issue) and the scope that source gives it, e.g. "the #179 prototype stays out of `main`".
- **Proposed, not confirmed**: what this session proposed that the user never answered.
- **Relevant files**: paths, each with why it matters.
- **Suggested skills**: which skills the new session should load.
- **First step**: what to do first. It ends by reporting a plan or questions to the user, unless the user said to start building.

It usually fits in 40 lines; when it runs longer, look for content you could reference instead of copying.

## 4. Open

Run from the repo, with the decisions from step 2:

```bash
python3 <skill-dir>/scripts/open.py --type feat --id 42 --subject "登录页" \
  --slug login-page --changes --handoff "$TMPDIR/handoff-login-page.md"
```

- `--changes --slug <s>` for a new branch; `--branch <b>` for the branch the task belongs to, with or without `--changes`.
- `--agent codex` only when the user asks for codex.
- `--skill mattpocock-skills:<skill>` for a `*` skill.

The script returns once the new session is working, and prints its card: session, agent, branch, folder, handoff, terminal.
The branch line is the branch the folder is on, with how it was got: new, reused, or the current folder.
If it says `main (current folder)` but the task belongs to a branch, the `--branch` was missed: tell the user.
A new worktree gets symlinks to what the repo's `.worktreeinclude` lists: gitignored files it needs, such as `.env` or data folders.
If the new session will need such files and the repo has no `.worktreeinclude`, tell the user.

Outside Herdr it prints a command instead; give it to the user.
If it fails, read what it names (`hc read <terminal>`) before retrying: the prompt may have arrived, or a trust dialog may be waiting.

Done when the new session is working, or the user has the command. Show the user the card.

## 5. Retro

Ask the user whether to run a retro on this session.
On yes, follow the `mattpocock-skills:retro` skill here; it is user-only, so read its SKILL.md rather than loading it.

Done when the user has declined, or has the retro's candidates.
