---
name: architecture
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: Architecture review - subsystem boundaries, ADR discipline, sources of truth, stop-invariants, drift inspection. Load for an architecture review of a change, a dispute about boundaries, or "is an ADR needed"; for a ready diff use code-review.
---
# Skill: architecture

The architecture review checklist. The rulebook (`AGENTS.md`) is normative;
this skill is a working digest for the role that carries it, not a second
source of truth.

## ADR rules

- ADRs are added, not edited; never rewritten retroactively.
- An ADR number is not reused: a taken number is not renumbered, the
  divergence is declared in the new document's header.
- An irreversible decision is drawn up as a separate ADR, not dissolved into
  a journal entry.
- Two descriptions of one rule diverge silently: retelling a rulebook or a
  spec rule in a new place is forbidden.

## Subsystem boundaries

- An autonomous subsystem is a producer; the boundary with its consumer is
  an explicit, small artifact contract, not a shared database or a shared
  import.
- Python imports across a subsystem boundary are forbidden in both
  directions and are guarded by a boundary test.
- A subsystem's control layer is its own; the root rulebook does not
  duplicate it.

## Sources of truth

- Code is the truth about what *is*; the spec (`SPEC.md`) is the truth about
  what *should be*; a divergence is recorded in the journal and the
  snapshot, not silently smoothed over, and not resolved without a human
  decision.
- A second source of truth is not created: a second registry, a second copy
  of a closed list, a second configuration file next to the existing one.
- Spec sections are never renumbered: `§NN` is an external address
  referenced by code, tests, and reports.

## Invariants and debts

- The rulebook's stop-invariants require human confirmation before a change;
  the architect names the affected ones and does not step over them.
- The boundaries of the layers (mechanics / interpretation / human) do not
  move without a recorded decision.
- Architectural debt is named directly: where it is observed, what it is
  paid with, who owes the decision. "There is tech debt in general" is not a
  finding.

## Architecture drift (a periodic inspection, not a diff review)

- Hidden state: tool derivatives, local settings outside git, a normative
  file in the tree but outside the index.
- Machine dependence of a run: PATH order, encodings, interpreter
  availability. "Green on my machine" is not an argument without the
  machine's named state.
- Documentation drift outside the machine check: a guide's text against the
  code is looked for by reading; on divergence, the code is correct.
- Ownership duplication: one file two works consider their own, or two
  carriers of one contract.

## Response format

```
ARCHITECTURE REVIEW
Decision: PASS / WARNING / BLOCK
- ID / Severity / Location / Reason / Required action
```

Location is `file:line` or the document name and section.
