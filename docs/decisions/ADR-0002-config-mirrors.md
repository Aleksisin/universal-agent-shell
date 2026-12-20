# ADR-0002: Configuration mirrors are declared, and an undeclared one is a divergence

- Status: accepted
- Date: 2026-12-20
- Deciders: the shell's maintainers

## Context

Some configuration exists in more than one place by necessity: a list of roles
appears in `.claude/agents/` and again, in TOML, in `.codex/agents/`; a
protected-name list appears in `.claude/guard-config.json` and is read by two
hooks; a skills directory is projected into `.agents/skills` and into a Hermes
profile. When two carriers hold the same fact, they drift, and the drift is
invisible until a guard stops protecting something or a role quietly disappears
from one environment.

The alternative to drift is not "no duplicates" — the duplicates are forced by
the formats. The alternative is to make each duplicate *declared*.

## Decision

1. `docs/handoff/mirrors.json` is the manifest of mirror relations. It holds
   `mirror_roots` (directories whose contents must match a declared mirror)
   and `pairs` (the relations themselves, each with its two sides and the
   reason it exists). A file of the manifest starts as
   `{"_": "<how to read this>", "mirror_roots": [], "pairs": []}`.
2. **A mirror that is declared must match. A mirror that is not declared is a
   divergence, not an exception.** Consistency check 4 reads the manifest and
   reports both directions: a declared pair whose sides differ, and a
   duplicate-looking relation nobody declared.
3. When a mechanism stops being mirrored (because delegation replaced the
   copy), the pair leaves the manifest *by decision* — an ADR or a journal
   entry names the removal. It does not acquire an exception.
4. A junction is a mirror with one physical copy: the two sides are the same
   bytes, and the manifest records the relation so that a later reader knows
   the second path is intentional.

## Consequences

- Adding a mirrored fact costs one manifest edit, and the check then enforces
  it. Removing one costs a declared decision.
- `mirrors.json` is a hand-edited JSON file; the check treats a malformed file
  as a red, not as "no mirrors".
- The manifest describes relations, not content: it says *these two must
  agree*, and the check does the comparing.

## Alternatives considered

- **Generate every derivative from one source.** Rejected for the formats that
  cannot be generated faithfully (TOML agents, hook wrappers), where a
  generator would itself be the second implementation.
- **Ignore the duplicates, review them by eye.** Rejected: review does not
  run on every commit, and the drift class was observed to survive reviews.
