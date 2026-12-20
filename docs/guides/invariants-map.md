# Invariant map: what protects what

A verified description of the governance invariant registry
(`policy/invariants.json` — the single machine-readable source the gate and the
hooks read). Not normative: the registry itself is normative for the gate; on
conflict, the registry and `risk_engine/*` are correct, not this file.

## How the registry works

`policy/invariants.json` is the single source: the local gate
(`risk_engine/governance_check.py`) and the hooks read the same file. Its version
is the deterministic git blob hash of the file (reported as
`governance_version`) — a string the executor could hand-edit is not trusted.

The shape is plain JSON, stdlib only:

```json
{
  "version": 1,
  "invariants": [
    {
      "id": "handoff_service_layer",
      "description": "The handoff commit carries only the reporting service layer.",
      "severity": "medium",
      "paths": ["docs/handoff/**"],
      "symbols": []
    }
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | stable identifier, unique; a review artifact names it in `reviewed_invariants` |
| `description` | yes | one sentence: what must stay true, and why a violation is unsafe |
| `severity` | yes | `low`, `medium`, `high`, `critical` — maps to a risk class (below) |
| `paths` | yes | the surfaces the invariant lives on: glob masks matched against the changed paths |
| `symbols` | no | textual anchors searched in the diff |

The honest limitation is declared in the file: symbol search is textual, so
generic substrings are not used as symbols; such areas are protected by path
alone. A symbol named in changed documentation text also triggers (the
conservative direction).

A malformed registry is a red, not "no invariants": the gate reports the parse
error and exits 2.

## The control-plane list

These paths are always `CRITICAL`, whatever else the diff contains:

    risk_engine/**            policy/**
    .claude/hooks/**          .claude/settings.json
    .claude/guard-config.json tests/cc/**
    .githooks/**              tests/check_consistency.py
    tests/precommit.py        tests/acceptance_gate.py

They are the machinery that guards everything else: a change there can weaken
every other guard, so it takes the highest class and two independent reviews.
The list is a closed list in `risk_engine/` (the code is the source; this is a
projection), and it is protected from self-weakening: a commit cannot lower the
class of the file that assigns its own class.

`tests/**` and `.claude/agents/**` are at least `HIGH_RISK`. A large diff (more
than 300 changed lines) is at least `HIGH_RISK`. `MEDIUM` is more than 3 files or
more than 30 lines, or documentation touching more than one file. `ROUTINE` is a
small non-control change (at most 3 files and 30 lines).

## How to add an invariant

An invariant is added when a decision lands that something must not regress,
and it is added in the same change that creates the risk:

1. Choose an `id` that names the protected thing, not the incident.
2. Write `description` as the condition that must stay true, plus the reason.
3. List `paths` as the narrowest masks that cover the surface; add `symbols`
   only when a path alone is too coarse and the token is distinctive.
4. Choose `severity` by the mapping below.
5. Run `python -m risk_engine.governance_check` on a change that violates it
   and confirm it reddens (a negative cell), and on a change that respects it
   and confirm it stays green.
6. Note the addition in the journal entry; the registry's version changes, so
   every artifact made before it is no longer valid.

An invariant is never silently removed: a removal is a governance-visible diff
(the registry is control-plane-protected), and the `description` carries the
rationale or an ADR does.

## Severity mapping to risk class

| `severity` | Risk class the touched range is lifted to | Artifacts required |
|---|---|---|
| `critical` | `CRITICAL` | 2 |
| `high` | `HIGH_RISK` | 1 |
| `medium` | `MEDIUM` | 1 |
| `low` | `ROUTINE` | 0 |

The lift is a floor: the range keeps the higher of (its own computed class, the
class of every invariant it touches). A path in the control-plane list is
`CRITICAL` regardless of its invariant's severity.

## The invariants of this shell

The registry starts with the control-plane invariants that keep the shell
honest, each declared by path:

- the governance core (`risk_engine/**`, `policy/**`) cannot be weakened by a
  change that does not pass two reviews;
- the hooks (`.claude/hooks/**`, `.claude/settings.json`) cannot be changed
  without the same;
- the contour (`tests/check_consistency.py`, `tests/precommit.py`,
  `tests/acceptance_gate.py`, `.githooks/**`) cannot be changed without the
  same;
- the handoff service layer (`docs/handoff/**`) is touched only by the
  reporting process.

A project adopting the shell adds its own invariants in the same file: the
shell's entries are the floor, not the list.
