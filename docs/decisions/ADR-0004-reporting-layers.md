# ADR-0004: The reporting layers, and why the handoff comes after the merge

- Status: accepted
- Date: 2026-12-20
- Deciders: the shell's maintainers

## Context

A project that is worked on by several sessions at once needs a place where
the next session reads what is true *now* without reading a history. It also
needs a history: what changed, when, and why. Mixing the two produces the worst
of both — a snapshot that grows into a journal, and a journal that has to be
edited to stay current.

There is a second question, about timing: when a task is finished on its
branch, the handoff could be written on the branch (together with the code) or
after the merge (in the target tree). Writing it on the branch means the
handoff describes a state that may never be merged as written, and two
branches then edit the same two files and conflict on every line.

## Decision

1. **Four layers, each with one job:**
   - `docs/handoff/state.md` — the current state: what is true now, reservations,
     open items, next steps. Rewritten entirely on every handoff, never a
     history.
   - `docs/handoff/changelog.md` — the append-only journal: one entry per task,
     newest on top. Only a rotation moves text out, and the rotation record is
     the endorsement.
   - `docs/handoff/rules.md` — the process: how a task closes, how the carriers
     are edited, what a report contains.
   - `docs/decisions/` — the irreversible decisions as ADRs, one decision per
     record, added and never edited.
2. **The journal is append-only.** An entry is never silently rewritten; a
   false statement is withdrawn by an erratum that names the claim.
3. **The handoff is a separate commit after the merge, in the target tree.**
   The task branch carries code and documentation and does not touch
   `state.md` or `changelog.md`.
4. **The handoff commit is post-acceptance protocol.** The acceptance gate ran
   on the merge window before the merge; the handoff commit is checked by the
   ordinary governance gate on its own range (`governance_check HEAD HEAD~1`),
   which names every file outside the reporting service layer when the range
   triggers a control-plane invariant.

## Consequences

- The snapshot can be read in full and is short by construction; the journal
  can be read top-down from any entry.
- Two parallel branches never conflict on the handoff files, because neither
  touches them. The cost is that the handoff is written by one session at a
  time in the target tree, and a neighbour's uncommitted handoff edit postpones
  yours until the human sorts it out.
- The handoff commit is not gated by acceptance; the purity check is
  diagnostic, and an impurity is a conversation with the human, not an
  automatic refusal.
- Rotation keeps the active journal bounded (2500 lines or 256 KB), and the
  history directory is immutable once a volume lands there.

## Alternatives considered

- **Handoff on the branch.** Rejected: it describes an unmerged state and
  creates a conflict on every parallel branch.
- **One file for state and history.** Rejected: a file that must both be current
  and complete is edited by every window and read by nobody in full.
- **ADRs as journal entries.** Rejected: a decision that will count as a given
  needs a stable address and a supersession chain, which a journal entry cannot
  give.
