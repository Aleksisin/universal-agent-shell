---
paths:
  - "docs/handoff/state.md"
  - "docs/handoff/changelog.md"
---
# Rules: parallel work and shared carriers

Loaded when editing the handoff layer or working beside other sessions.
The procedures and form contracts behind these rules are
`docs/guides/parallel-work.md`.

1. **Re-read before writing.** If analysis, a run, a subagent's work, or
   waiting for a human reply passed between reading the file and editing it
   — the file is read again. A targeted replacement fails loudly when the
   text has moved on; the dangerous case is the opposite — the edit lands
   cleanly while the decision was made from a stale snapshot.
2. **Shared counters do not belong to the task.** The ADR number, declared
   document counts, check numbering, the composition of closed lists are
   taken by the work that got there first. An occupied number is not
   renumbered: the divergence is declared in the header of one's own
   document.
3. **Someone else's change is not fixed.** An edit the task did not make
   belongs to other work, even when it looks like a mistake: it is named in
   the report and left as is; fixing it is a human decision. An additive
   edit of a shared file (a new constant, a new function, one call) is
   allowed; touching the lists and branches of someone else's work is not.
4. **A run's verdict belongs to the tree state.** A red or green result is
   valid for the `git status` the run was made on. The report names that
   state and separates its own findings from others'.
5. **The tree, the index, and the commit are three states, not one.** An
   edit lives in the working tree, `git add` moves it to the index, a commit
   fixes the index, a clean clone receives only the commit. A run in the
   working tree proves nothing about the clone: before committing, the state
   is named explicitly — `git status --short`, `git diff --cached --name-only`
   — and the run is repeated on what will go into the commit.
6. **The area of ownership is declared before the first edit:** which files
   the task changes, which it does not touch, which shared counters it
   takes. Extending the area is not continuing the work but a stop: the
   state is re-read from scratch, the plan is revised.
7. **The index, not session memory, separates one's own changes from
   others'.** After a foreign commit, a changed `git status`, a new ADR, or a
   rewritten snapshot, previous conclusions are invalid and are re-verified.
8. **The normative core is a list of conflict-prone files.** `AGENTS.md`,
   `tests/check_consistency.py`, `docs/handoff/state.md`,
   `docs/handoff/mirrors.json`, `.claude/CLAUDE.md`, `.claude/settings.json`.
   Before editing any of them: check `git status --short`; re-read the
   composition of the closed lists and the counters.
9. **Before committing, the diff is classified.** Every changed file is
   assigned to one of three classes: one's own task, someone else's work,
   unexpected. Someone else's and unexpected files are not fixed, not
   reformatted, not deleted, and do not enter this task's index.
10. **A normative-core edit is confirmed by a clean clone.** The consistency
    run and the relevant tests are executed in an isolated clone or a
    scratchpad copy, not only in the working tree.
11. **Shared files are committed immediately after their edit and a
    consistency run.** The window between the edit and the commit is a
    capture window: a foreign commit carries one's hunks away. The handoff
    files are written in the target tree, where `git add` takes the whole
    file; the atomic form and the forbidden variants are
    `docs/handoff/rules.md`.
12. **A reservation is made by the snapshot, not by the branch's
    existence:** a compact bold block in the snapshot header with its start
    date and up to four continuation lines, committed to the target tree
    before the worktree is created. Windows are kept short.
13. **The main tree is a platform for merges and reading, not development.**
    A writing task starts in a worktree; uncommitted edits in the main tree
    whose ownership is not declared are sorted out by the human. Andon — the
    file `docs/handoff/andon.md`: while it exists, new merges and new
    reservations stop.
14. **During batch delivery only the designated coordinator publishes to the
    target branch.** Each window certifies its own fixed tip against its own
    ancestor; the coordinator publishes only the exact certified SHA.
    Conflicts stop for the owners; the coordinator never chooses a side
    silently.

The snapshot `docs/handoff/state.md` is rewritten entirely and therefore
remains the only document of the layer where a parallel edit is lost without
a conflict. A task rewrites its own blocks, not the file over what was read
half an hour ago.

A separate worktree is the standard for an engineering task that writes to
the repository: git does not know hunk authorship, and handoff files are
written by every finishing task, so in one tree capturing someone else's
uncommitted edits at commit time is inevitable. The procedure is carried by
the `worktree-control` skill. Two green branches can turn red after
merging — the run is repeated after the merge.
