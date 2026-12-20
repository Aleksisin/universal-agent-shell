# Feature workflow: research, plan, implement

A feature that is too large for one change gets its own folder under
`features/<slug>/`, created from `templates/feature/`:

    features/<slug>/
      REQUEST.md            the ask: problem, constraints, success criteria
      research/RESEARCH.md  feasibility and a GO / NO-GO gate
      plan/PLAN.md          phases, each with a test gate
      implement/IMPLEMENT.md  what was actually built, deviations, checks

Create the folder with:

    python3 scripts/new_feature.py <slug>

The script copies the four templates and refuses an existing folder. The
folder is a working carrier: it is not normative, it does not replace the
spec, and it is not a permanent document — after the feature is done the
stable part moves to the spec, the result to the journal, and the folder is
deleted or kept as history by the project's own rule.

## Wayfinder: a map of decision tickets

When the work is larger than one session can hold and the way to the end is
still foggy, do not plan it as a list of steps. Chart it as a **map** of
decision tickets inside the feature folder:

    features/<slug>/
      MAP.md                    the map: destination, notes, decisions so far,
                                not yet specified, out of scope
      tickets/<NN-short-name>.md  one decision ticket per file

Start from `templates/feature/MAP.md` and `templates/feature/TICKET.md`
(`python3 scripts/new_feature.py <slug> --map` creates both).

**Plan, don't do.** A ticket resolves a decision (or a fact a decision waits
on), not a slice of the build. The map is done when the way is clear: no open
tickets, nothing in "Not yet specified" left to sharpen.

- **Frontier**: open tickets whose blockers are all closed. Work the frontier
  one ticket per session (research tickets may run in parallel); claim a
  ticket by writing `Status: claimed` before any work, so concurrent sessions
  skip it.
- **Refer by name**: in anything a human reads, call a ticket by its name
  (`02-issue-tracker-choice`), never by a bare number.
- **The map is an index**, not a store: a decision lives in its ticket; the
  map's "Decisions so far" holds one line and the name.
- **Fog of war**: "Not yet specified" holds in-scope questions you cannot
  phrase precisely yet. Ticket when the question is sharp now (even if
  blocked); leave in the fog when it is not. Resolving a ticket graduates fog
  into new tickets.
- **Out of scope** is work ruled beyond the destination: it never graduates;
  it returns only if the destination is redrawn.
- **Ticket types**: `research` (find a fact; may run as a subagent with a
  fresh context), `prototype` (how it should look or behave), `grilling` (a
  conversation with the human; decisions are theirs), `task` (manual work
  that unblocks a decision).
- **Charting** is one session: name the destination, map the frontier, write
  the map and the tickets you can specify now, then stop - charting resolves
  no decision.

## The gates

1. **REQUEST** — the human or the task states the ask. No gate yet.
2. **RESEARCH** — the model reads the code and writes what exists, what
   blocks the feature, and a verdict line `GO` or `NO-GO`. A `NO-GO` stops
   the work; a `GO` names the assumptions that were checked.
3. **PLAN** — phases with a test gate per phase. A plan is read by the
   cross-model reviewer (`docs/guides/cross-model.md`) when the change is
   large or touches the normative core.
4. **IMPLEMENT** — phase by phase; the test gate of a phase is run before the
   next; deviations are written down, not hidden.

## Rules

- One feature folder per ask; do not reuse a slug for a different ask.
- The research step is read-only: it changes nothing in the tree.
- The plan names the files it will change and the invariants it may affect;
  a stop-invariant needs the human's words before implementation.
- The implement record lists the checks run and, separately, those that
  could not be run and why.
- The feature folder is not a second source of truth: requirements that
  become permanent move to the spec.
