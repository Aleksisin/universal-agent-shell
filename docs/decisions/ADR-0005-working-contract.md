# ADR-0005: The Working contract — sixteen rules adopted as the always-loaded core

- Status: accepted
- Date: 2026-12-23
- Deciders: the shell's maintainers

## Context

A sixteen-rule working prompt ("The Soul of an AI Agent", a community prompt shared on
2026-12-22) was reviewed against the shell's carriers. The rulebook's
"Frequent mistakes" bullets and the coding-standards guide carried parts of
rules 1, 4, 8, 11, 12 and 13; the rest — conflict order, the asking rule,
the task contract, the decomposition rule, scope, the simplest result, the
result as a candidate, testing the checks, claim levels, report shape, code
style, reply length and no filler — had no single carrier. A session working
in the shell had to rediscover them.

The alternative — leave the prompt as a personal file outside the repository —
loses the rules at the next machine, and the prompt itself is a list without
the reason each clause exists.

## Decision

1. **Adopt the sixteen rules as the "Working contract".** `AGENTS.md` carries
   the condensed always-loaded core (section "Working contract"); the full text
   R1..R16 with the reason each clause exists is
   `docs/guides/coding-standards.md`, section "Working contract"; the term is
   in `docs/guides/glossary.md`.
2. **Existing primary carriers stay primary.** Study-before-acting and scope
   stay in "Code change procedure", the never-weaken clause in
   "Stop-invariants", the report in "Reporting"; the new section names them
   and does not retell them.
3. **Style clauses are advisory.** The R14 style clauses (concise code, inline
   conditional, never nested) and API verification are declared advisory: no
   local lint reads them, and the reviewer role explicitly does not report
   style. A repository without a build or lint names that as missing.

## Consequences

- Every session reads the core from `AGENTS.md`; the reasons live in one guide.
- The condensed core and the full list are one set (R1..R16); a change to a
  rule is made in both places, with the guide's numbering as the interface.
- A rule whose carrier is a review convention (style) is marked advisory, so a
  reviewer does not contradict the guide by not reporting it.
