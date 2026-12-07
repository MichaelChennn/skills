---
name: new-name
description: 'Rename the current Claude Code or Codex session to `<ID>: <Type> - <Subject>`, the naming new-session uses, from what this conversation is doing. Use when the user asks to rename or name this session, e.g. "rename this session", "起个名字", "给这个会话改名".'
argument-hint: "[type] [#issue|PR#n] [subject]"
---

Name the session you are in, then give the user a `/rename` command to run.
Both Claude Code and Codex have `/rename`. It is a client command, so you can't run it yourself.
Don't edit any session file or database instead.

## The name

`<ID>: <Type> - <Subject>`, the same as new-session.

**Type.** A conventional commits type (`feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `style`, `revert`) for work that commits, or one of these:

| Type | The session |
| --- | --- |
| `wayfinder` | splits a goal too big for one session into decisions |
| `grill` | settles a plan by questioning the user |
| `retro` | reviews a session and proposes improvements |
| `research` | answers a question from sources |
| `prototype` | builds something throwaway to settle a design; never merged |
| `review` | judges a PR or an implementation |

Capitalize only the first letter in the name: `Feat`, `Review`.
Take the type from the user's words, else from the work; ask only when two fit equally well.

**ID.** An issue number as `#42`, a PR number as `PR#57`, or `Self` when there is neither.
Look for it in the user's words, then the branch name (`feat/42-login-page` → `#42`), then the conversation.
When the work is about a PR, use the PR, not the issue it closes.
Given only a topic in a personal repo, you may search with `gh issue list --search` / `gh pr list --search`; use `Self` if nothing clearly matches.

**Subject.** A short title in the language the user writes in, without the type.
Take it from what this session is doing now: the goal, the feature or file in play, or the PR under review.

Examples: `#42: Feat - 登录页`, `PR#57: Review - Login page`, `Self: Docs - 整理 README`.

## Output

One line on where the ID and subject came from, then the command on its own line, ready to copy:

    /rename <ID>: <Type> - <Subject>

Then stop.
