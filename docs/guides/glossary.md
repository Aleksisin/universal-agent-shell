# Shared language: the glossary and ADR rules

One word for one concept keeps the rulebook, the skills, the code, and the
human's talk aligned. The glossary is a working document, not a spec.

## GLOSSARY (this repository)

**Rulebook**: the `AGENTS.md` file every session reads first.
_Avoid_: instructions file, prompt.

**Carrier**: a file that holds a rule or a fact of record (rulebook, guide,
ADR, snapshot, journal).
_Avoid_: document, doc.

**Contour**: the set of checks that hold the repository's rules (consistency
check, pre-commit ritual, acceptance gate, governance gate).
_Avoid_: pipeline, harness (for this meaning).

**Consistency check**: `tests/check_consistency.py`, the fifteen text checks over
the document layer.
_Avoid_: linter.

**Ritual**: the pre-commit hook run (`tests/precommit.py`); fail-closed, and
a bypass is declared with a reason.
_Avoid_: hook check.

**Gate**: the acceptance gate (`tests/acceptance_gate.py`) with one verdict,
`VERDICT: GREEN` or `VERDICT: RED`.
_Avoid_: CI (this repository's verdict is local).

**Window**: one working session of the agent on one task.
_Avoid_: iteration, run.

**Pointer**: a line in an always-loaded document that names out-of-context
material and the branch that reaches it.
_Avoid_: link (a link is a path; a pointer carries a trigger).

**Leading word**: a compact concept the agent thinks with while running a
document.
_Avoid_: keyword.

**Stop-invariant**: a rule whose change needs the human's confirmation before
the change, not after.
_Avoid_: red line.

**Working contract**: the sixteen working rules adopted by human decision
2026-12-23; the rulebook's section of that name carries the condensed
always-loaded core, and the coding-standards guide, same section name, carries
the full text and reasons. The task contract is a task's own never-happen /
must-achieve statement, fixed before non-trivial work (rule R4), not this
section.
_Avoid_: prompt, spec.

## Rules

- **Be opinionated**: when several words name one concept, pick one and list
  the rest under `_Avoid_`.
- **Keep definitions tight**: one or two sentences; define what it IS, not
  what it does.
- **Bold other glossary terms** inside a definition; let the sentence say how
  they relate.
- **Only project-specific terms**: general programming concepts do not belong
  even if used heavily.
- **Update inline**: when a term is resolved during a session (in a grilling
  round or a review), edit this file there, not at the end of the task.
- **Challenge fuzzy language**: when a term conflicts with the glossary or is
  overloaded, say so and propose the precise term before continuing.
- **Check the code agrees**: when the human states how something works, read
  the code; surface a contradiction instead of choosing silently.

## ADRs

An ADR records a decision and why. Offer one only when all three hold:

1. **hard to reverse** - changing the mind later costs meaningfully;
2. **surprising without context** - a future reader will ask why it was done
   this way;
3. **a real trade-off** - genuine alternatives existed and one was chosen for
   specific reasons.

If any is missing, skip the ADR: the decision belongs in the code, the spec,
or the journal. In this repository ADRs are added, not edited (see
`.claude/rules/docs-layer.md`): a superseding decision is a new ADR that names
the old one. Keep an ADR short: one to three sentences plus only the sections
that add value (considered options, consequences).
