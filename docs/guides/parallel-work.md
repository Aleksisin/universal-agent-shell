# Parallel work: working beside other work

The tree does not belong to one executor. While a task runs, other work changes
it too, and git catches text conflicts but not the divergence that actually
bites: **the state a decision was made on**. The isolation mechanism is the
worktree, not the agent — agents analyse, the environment isolates.

The normative rules live in `AGENTS.md`, section "Parallel work". This guide is
the condensed procedure.

## The fourteen rules

1. **One window, one worktree.** Work in a linked worktree (`git worktree add`),
   never directly in the main tree. The main tree is a platform for merges and
   reading.
2. **Take the census before the first edit.** `git status --short` and
   `git worktree list`; foreign uncommitted edits and live worktrees are named
   before you start, not after. Where `git worktree list` and a machine listing
   disagree, read in favour of the registry.
3. **Reserve before the worktree exists.** A window or task number is reserved
   by a block in `docs/handoff/state.md` committed to the target tree, not by
   the branch's existence: a branch and a worktree are invisible to the shared
   layer.
4. **The branch base is the current HEAD, read from the tree**
   (`git branch --show-current`), not a remembered SHA and not a branch name
   from another machine.
5. **Declare your ownership area and the shared counters you take.** A taken
   number is not renumbered; an occupied ADR number is declared as a divergence.
6. **Pin absolute paths in scripted edits while worktrees are live.** With two
   trees open, a relative `docs/handoff/state.md` resolves against whichever
   directory the script's last `cd` left it in. A `cd` inside a command chain
   is a checked step, not a side effect.
7. **A shared carrier is edited as a region, never rewritten.** Name the lines
   above and below your region; splice the remainder back verbatim; after
   committing, read `git show HEAD -- <file>` and check the minus lines.
8. **Commit a shared file immediately after editing and checking.** The window
   between the edit and the commit is a capture window: a neighbour committing
   the same file takes your hunks into their commit, and separating them later
   is a history rewrite.
9. **Recover from the index before HEAD.** A neighbour who staged but did not
   commit is reachable through `git show :<path>` and nowhere else. Never
   reconstruct their words from memory and sign them with their name.
10. **Merge by exact SHA and read the result back.** `git merge --ff-only` in a
    detached worktree merges a stale tip and reports success; an empty
    `git branch --show-current` is the tell. After a merge, verify with
    `git merge-base --is-ancestor <tip> HEAD` and `git rev-parse HEAD:<carrier>`
    — "Merge made by the 'ort' strategy" proves only that ort found no textual
    conflict.
11. **`git config` in a worktree writes the shared config.** Use `--worktree`
    for anything local to the worktree; a lever set without it moves the main
    tree's settings and the result looks like another window's fault.
12. **Repeat the run on what will enter the commit, in a clean clone.** The
    working tree holds tool derivatives, local settings and uncommitted foreign
    work that the clone will not receive. A green run in the working tree is
    not a green clone.
13. **A red naming a foreign file is not yours, and a red naming no file is not
    a pass.** Name the tree state (`git status --short`) your verdict was made
    on and separate your findings from others'. A tool that answers success
    without doing the work is the mirror image: assert on the artifact, not on
    the exit code.
14. **Rebase only under the stop-invariants exception, and never `amend` or
    revert a foreign commit.** A rebase of your own unpublished branch onto a
    moved target is allowed only with clean worktree and index, a pinned target
    SHA, an atomic backup ref, and a full repeat of every guard afterwards: the
    previous verdict belongs to the old tip and does not carry over.

## The worktree procedure

**Create.**

```sh
git worktree list                          # census: what is already open
git worktree prune --dry-run --verbose      # ghost dirs make a branch "already checked out"
git branch --show-current                  # the base, read from the tree
git worktree add ../proj-task-<name> -b task/<name> HEAD
cd ../proj-task-<name>
```

**Reserve** in `docs/handoff/state.md` of the *target* tree, before you rely on
the worktree:

    **window <NAME> taken** — branch `task/<name>`, since <YYYY-MM-DD>.
    **Window objective:** <one line: what must be true when the window closes>

Commit the reservation as a short `handoff(reservation): ...` commit. The
block is at most five lines and is separated from its neighbour by a blank
line; a reservation that names a file which does not exist yet fails check 2.

**Work** in the worktree, committing your own area often. Shared carriers are
committed immediately after their check (rule 8).

**Merge order.** The target is merged into your branch first (`git merge
<target>` or a rebase under rule 14), conflicts resolved by intent of both
sides, and the full guard set repeated. Only then is your branch merged into
the target, by exact SHA, and the result read back. The coordinator merges;
a window does not merge itself into the target while another window is
publishing.

**Clean clone check** before you call it green:

```sh
git clone --no-hardlinks . "$TMPDIR/probe"
cd "$TMPDIR/probe"
python tests/check_consistency.py
```

The clone carries the commit, not your working tree: this is the only run whose
result the next session can reproduce.

**Close.** `git worktree remove <path>` after the merge, and remove the
reservation line from the snapshot in the same pass that closes the window
(check it as a predicate: zero matches of your marker in the snapshot's head).
A worktree that stays behind keeps its branch checked out and the next window
cannot take it.

## Why the worktree, and not discipline

Git does not know hunk authorship, and the handoff files are written by every
finishing task. In one tree, capturing someone else's uncommitted edits at
commit time is inevitable. A separate worktree makes foreign content surface as
a merge — loudly, which is the point.
