---
paths:
  - "docs/**/*.md"
  - "docs/**/*.json"
  - "docs/**/*.html"
  - "docs/**/*.svg"
  - "README.md"
  - "PROVENANCE.md"
---
# Rules: the document layer

Loaded when working with files under `docs/`, the README, or the provenance
note. The rulebook (`AGENTS.md`) holds the rules every session needs; this
file holds the change rule for each document layer.

| Layer | Contains | Change rule |
|---|---|---|
| Rulebook `AGENTS.md` | rules every session needs | changed when a rule changes; no architecture retelling, no spec |
| Tool file `.claude/CLAUDE.md` | only what the Claude Code adapter adds | short; imports the rulebook, never retells it |
| Spec (`<project spec>`) | required behavior and invariants, numbered sections | changed in the same task as the code; no changelog or completion reports inside |
| Snapshot `docs/handoff/state.md` | versions, current state, open deviations | rewritten entirely; only current state, no completed tasks, no test-suite counts |
| Journal `docs/handoff/changelog.md` | completed changes | active volume — append-only, new entries on top, never rewritten retroactively; historical volumes `docs/handoff/history/` are immutable |
| Reporting rules `docs/handoff/rules.md` | change and reporting process | changed only when the process changes |
| Decisions `docs/decisions/` | ADR: context, decision, consequences, status | added, not edited |
| Guides `docs/guides/` | operator and operation instructions | not a spec and not an ADR; changing system behavior requires an ADR or the spec; editing the instruction without editing the code is allowed |
| Reports `reports/` | task texts, reports, verification records | non-normative; kept as history, not rewritten |
| Product code | the project's own sources | changed only in IMPLEMENT mode, inside the declared area |

- Spec sections are never renumbered. New — new number; cancelled keeps its
  number with a cancellation note. The number is an external address
  referenced by code, tests, journal, and reports of past sessions.
- A new task does not create a permanent working document. The requirement
  lives in working text; after implementation the stable part moves to the
  spec, the result to the journal, the working text is deleted (history
  remains in git). Deleting a file the task did not create is only by
  explicit human decision, after confirming the motivation is available in
  the journal, git, or an ADR.
- Layer quality control: the spec has no changelog, completion reports, or
  closed questions; the snapshot has no completed tasks or test protocols;
  the journal has no active requirements that exist only in it. A decision
  recorded outside `docs/decisions/` is carried by a lightweight carrier
  (snapshot, `docs/handoff/rules.md`, a guide) only when the choice between
  lightweight carrier and ADR is declared in the decision itself.
- Documentation language is English; dialogue with the human may be in
  another language.
- A new guide is added to `docs/guides/README.md` in the same edit:
  consistency check 10 reddens on a guide that is not named.
- `§NN` and `§NN.x` mean a section of the project spec and nothing else;
  other documents are referenced by file name and section title.
