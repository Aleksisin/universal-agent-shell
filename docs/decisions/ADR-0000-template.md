# ADR-0000: <short imperative title>

- Status: proposed | accepted | superseded by ADR-NNNN | rejected
- Date: YYYY-MM-DD
- Deciders: <role or person>

## Context

What forced a decision: the situation, the constraints that are real, and the
observations that motivate it. A measurement is named with its carrier (a
command and its output, a code constant, a live file), never recalled. State
what would happen if nothing were decided.

## Decision

The choice, in the present tense ("we do X"), with the scope it applies to and
the mechanisms that carry it (files, tools, checks). One decision per record:
an ADR is added, never edited; a changed decision is a new ADR that supersedes
this one by number.

## Consequences

- What becomes easier, and for whom.
- What becomes harder or is now forbidden.
- What must be updated in the same change (carriers, mirrors, checks).
- What is deliberately left open, with the trigger that would reopen it.

Optional sections when the record earns them: **Alternatives considered**
(with the reason each was rejected), **Compatibility and migration** (one row
per existing behaviour and what happens to it), **Implementation status**
(named modules, and what is NOT done).

Keep the record checkable after the window closes: every factual claim names
a file, a command or a SHA a later reader can re-run.
