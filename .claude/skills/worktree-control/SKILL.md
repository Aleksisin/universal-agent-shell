---
name: worktree-control
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Task isolation in a shared tree: a worktree per writing task, the tree and index state before the task and before fixation, the merge order with a repeated consistency check, and the closing of a merged worktree. Load at the start of an engineering task, when preparing a merge, or on signs of foreign edits in the tree."
---

# Skill: worktree-control

A writing task runs in its own worktree. The reason is one line: git does not
know hunk authorship, so in one shared tree a commit can capture a
neighbour's uncommitted edit; a separate worktree makes foreign content
surface as a merge, loudly. The rulebook (`AGENTS.md`, "Parallel work") is
normative; this skill is the step order.

## 1. Before the worktree

1. Read `docs/handoff/state.md` in the target tree: the current state, live
   reservations, open items, the andon file if present. A raised andon stops
   the task.
2. `git status --short` and `git worktree list` in the target tree. Foreign
   uncommitted edits and live worktrees are named before the first edit.
3. Reserve the window in `docs/handoff/state.md` (one compact block: window
   name, branch, start date, one-line objective) and commit that line to the
   target tree BEFORE the worktree exists. A branch and a worktree are
   invisible to the shared layer; the snapshot is the registry.
4. `git worktree prune --dry-run --verbose` — ghost directories leave a
   branch "already checked out".
5. The base is the current HEAD of the target tree, read now, not remembered.

## 2. Create

    git worktree add ../<repo>-<window> -b <window-branch> <base-sha>

A new worktree has no `.venv`, no local settings, no ignored artifacts: a
green run there proves the commit, not the working tree. Take interpreter
addresses from the target or pass them explicitly.

## 3. While working

- Declare the ownership area before the first edit: which files this task
  changes, which shared counters it takes (ADR number, check number, closed
  list entry).
- Re-read a file before editing it if anything passed between reading and
  editing (a run, a subagent, a human reply).
- A foreign change is not fixed: name it in the report and leave it.
- Commit in the worktree; do not rewrite history of published commits.
- Before committing: `git status --short`, classify every changed file as
  own / foreign / unexpected; run the pre-commit ritual and the consistency
  check on the state that will be committed.

## 4. Merge

1. Re-read the target: `git log --oneline -5`, `git status --short`,
   `git worktree list`. The target moves while you work.
2. Merge (or rebase your own unpublished branch) into the target; resolve
   conflicts with the owners, never by silently picking a side.
3. Repeat the consistency check and the relevant tests AFTER the merge. Two
   green branches can turn red after merging; the pre-merge runs do not
   replace the post-merge one.
4. Write the handoff (`docs/handoff/state.md` rewritten whole, an entry on
   top of `docs/handoff/changelog.md`) in the target tree as a separate
   short commit after the merge.

## 5. Close the worktree

    git worktree remove ../<repo>-<window>

- A junction inside the worktree (a `.venv` linked from the main tree, a
  skills junction) must be unlinked first: `git worktree remove --force`
  follows a junction and empties the shared target.
- A removed worktree's empty directory may stay held by a running process's
  working directory; it disappears when that process exits. An empty
  directory that is not in `git worktree list` is residue, not a live tree.
- Delete the branch only after the merge is published; an unmerged branch is
  a live reservation.

## Signs that you are in the wrong place

- `git status` shows edits you did not write.
- `git log` shows a commit whose message is about another window.
- Your edits vanished from `git status` but you never committed: another
  session committed the same file from the same tree. Stop, keep a copy,
  and ask the human; do not "fix it along the way".

## Limits

- Worktrees isolate files, not intent: two windows can still pick the same
  shared counter. The reservation in the snapshot and the re-read rule are
  the coordination; there is no filesystem lock.
