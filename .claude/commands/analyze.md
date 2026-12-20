---
description: Structured analysis of given material
argument-hint: <material>
---
# /analyze <material> — Structured analysis

Read the material and the carriers it names, then answer in order:
identification (what is this) → mechanism (how it works) → verification
(what proves it, `file:line` and a run) → consequences (what changes, what
stays open).

Mandatory:
- every claim carries a reference or is marked as a hypothesis;
- a false-match check for every alternative explanation that was discarded;
- the open items go to `docs/handoff/state.md`, not only into the reply.
