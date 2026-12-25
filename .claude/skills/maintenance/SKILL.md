---
name: maintenance
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: Sanitation inventory of a codebase - dead code, unused imports and dependencies, obsolete APIs, duplicates, configuration without a reader, orphaned tables and abstractions. Proves every candidate, classifies it, and writes a Maintenance Report. Detects only; deletes nothing. Use when asked for a cleanup inventory of a tree, or before a large refactor.
---
# Skill: maintenance

A repeatable sanitation inventory procedure: find the accumulated garbage,
prove every candidate, classify, and produce the report. The role that
carries this skill makes no edits to the tree.

## When to use

- a periodic maintenance pass, by the model's own decision;
- preparing a candidate queue for maintenance tasks.

## When NOT to use

- reviewing a specific diff — that is the code-review skill;
- looking for the cause of a failure or a flake — that is diagnosing-bugs;
- designing tests and checks;
- deleting anything in the course of the pass: detection is not permission
  to delete. Removing functionality "that looks unused" is a stop-invariant
  of the rulebook and needs the human's decision.

## Inputs

The rulebook (`AGENTS.md`), the snapshot `docs/handoff/state.md` (open
deviations and the candidate queue), the journal, the dependency list, and
the sources of the declared finding.

## Procedure

1. Candidate search: modules and functions without callers; unused
   imports; dependencies without a consumer; obsolete APIs; duplicates —
   two implementations of one contract; comments and docstrings that
   contradict the code; configuration without a reader; orphaned schema
   tables; abstractions without an implementation; dead tests — checks that
   cannot prove anything.
2. Proof for every finding: zero calls or consumers over the whole corpus,
   with a `file:line` address. "Seems unused" is not a proof.
3. Classification — exactly one of three:
   - **delete** — the candidate goes through the full role route: the
     architect outlines the zones, the skeptic attacks, the test engineer
     designs the red test before the edit, the main session implements, the
     reviewer and release accept;
   - **wire up as a guard** — a live list without a reader is given a guard
     equality instead of being deleted;
   - **keep with a reason** — a consumer outside the code is named: the
     spec, a template, an external party.
4. The report, in the form below.

## Typical failures

- a contract duplicate is declared a finding although one copy was already
  removed by an earlier decision — verify against the journal first;
- a test seam is taken for dead code: the reader is the test;
- a dynamic call (`getattr`, a string registry, a template) is missed in the
  call count — zero calls is declared without zero references.

## Output format

```
MAINTENANCE REPORT

Candidate:
Location:
Evidence:
Classification: delete / wire up as a guard / keep with a reason
Affected documents:
```

Every finding is a separate block with a `file:line` address. No edits.
