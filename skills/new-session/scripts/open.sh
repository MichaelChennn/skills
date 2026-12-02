#!/usr/bin/env bash
# open.sh <agent-name> <label> <dir> [prompt-file] [root-pane]; see ../SKILL.md
# TUI (HERDR_ENV=1), app mode (HC_TERMINAL_ID), or neither: then it prints the
# command for the user to run. Only the TUI uses agent-name and root-pane.
set -euo pipefail
base=$1 label=$2 dir=$3 prompt=${4:-} pane=${5:-}
[ -d "$dir" ] || { echo "no such directory: $dir" >&2; exit 1; }
[ -z "$prompt" ] || [ -s "$prompt" ] || { echo "empty or missing prompt file: $prompt" >&2; exit 1; }
top=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null || true)

open_app() {
  local ls sp me machine wt target cmd args out term state i
  ls=$(herdr-app ls)
  sp=$(hc get "$HC_TERMINAL_ID" | jq -er '.labels["herdr.space"]')
  me=$(jq -ec --arg s "$sp" '[.spaces[] | select(.id == $s or (.id | endswith("/" + $s)))][0]' <<<"$ls")
  machine=$(jq -r '.machine // ""' <<<"$me")
  # Like the TUI: only a linked worktree goes to a space of its own; anything
  # else opens beside the caller. A space's folder says where it was made, not
  # what it is for, so the main checkout is never matched by folder.
  wt=$([ -n "$top" ] &&
    [ "$(git -C "$dir" rev-parse --absolute-git-dir)" != "$(cd "$dir" && realpath "$(git rev-parse --git-common-dir)")" ] &&
    echo 1 || true)
  target=$([ -z "$wt" ] || jq -r --arg p "$top" --arg m "$machine" \
    '[.spaces[] | select(.folder == $p and (.machine // "") == $m) | .id][0] // empty' <<<"$ls")
  args=$(jq -n --arg l "$label" --arg d "$dir" --rawfile t "${prompt:-/dev/null}" \
    '{folder: $d, argv: ["claude", "--name", $l], focus: false} + (if $t == "" then {} else {task: $t} end)')
  if [ -n "$wt" ] && [ -z "$target" ]; then
    # A linked worktree without a space gets its own space, named after its folder.
    cmd=space.new args=$(jq --arg m "$machine" '. + {machine: $m}' <<<"$args")
  else
    # No tab name: the app shows the Claude session name, and follows /rename.
    cmd=tab.new args=$(jq --arg s "${target:-$(jq -r .id <<<"$me")}" '. + {space: $s}' <<<"$args")
  fi
  out=$(herdr-app do "$cmd" "$args") || { echo "$cmd failed: $out" >&2; exit 1; }
  term=$(jq -er '.terminal' <<<"$out"); term=${term#*/}
  if [ -n "$prompt" ]; then
    # The app sends the task once Claude is ready; done when it starts working.
    for i in $(seq 30); do
      state=$(hc get "$term" | jq -r '.status.state // empty')
      [ "$state" = working ] && break
      [ "$state" = blocked ] && { echo "terminal $term is blocked: read it with hc read $term" >&2; exit 1; }
      sleep 1
    done
    [ "$state" = working ] || { echo "terminal $term not working after 30s (state: ${state:-none})" >&2; exit 1; }
  fi
  hc get "$term" | jq -c '{terminal: .address, where: .labels.where, status: .status.state, title, cwd: .foreground.cwd}'
}

print_cmd() {
  # Outside Herdr nothing can open a terminal; the user runs this in a new one.
  printf 'cd %q && claude --name %q' "$dir" "$label"
  [ -z "$prompt" ] || printf ' "$(cat %q)"' "$(realpath "$prompt")"
  echo
}

if [ "${HERDR_ENV:-}" != 1 ]; then
  if [ -n "${HC_TERMINAL_ID:-}" ]; then open_app; else print_cmd; fi
  exit
fi

# Herdr allows 32 characters; one for the first letter, up to three for "-NN".
[[ $base =~ ^[a-z][a-z0-9_-]{0,28}$ ]] || { echo "bad agent name (a-z0-9_-, at most 29): $base" >&2; exit 1; }

# An agent name must be unique among live agents.
live=$(herdr agent list | jq -r '.result.agents[].name // empty')
name=$base n=2
while grep -qx -- "$name" <<<"$live"; do name="$base-$n"; n=$((n + 1)); done

if [ -n "$pane" ]; then
  # The empty first tab of a new worktree workspace.
  tab=$(herdr pane get "$pane" | jq -er .result.pane.tab_id)
  herdr tab rename "$tab" "$label" >/dev/null
else
  # A worktree has its own workspace; anything else opens beside the caller.
  ws=$([ -z "$top" ] || herdr worktree list --cwd "$dir" 2>/dev/null |
    jq -r --arg p "$top" '[.result.worktrees[] | select(.path == $p) | .open_workspace_id // empty][0] // empty' || true)
  pane=$(herdr tab create --workspace "${ws:-$HERDR_WORKSPACE_ID}" --cwd "$dir" --label "$label" --no-focus |
    jq -er .result.root_pane.pane_id)
fi
trap 'echo "failed with pane $pane (agent $name)" >&2' ERR
herdr agent start "$name" --kind claude --pane "$pane" --timeout 60000 -- --name "$label" >/dev/null
if [ -n "$prompt" ]; then
  herdr agent prompt "$name" "$(cat "$prompt")" >/dev/null
  herdr agent wait "$name" --until working --timeout 20000 >/dev/null
fi
herdr agent get "$name" | jq -c '.result.agent | {name, pane_id, tab_id, agent_status, terminal_title_stripped, cwd}'
