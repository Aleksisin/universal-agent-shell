---
name: document-control
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
paths: ["docs/**", "AGENTS.md"]
description: Protection of the document layer - markdown as the source of truth, append-only ADRs and journal, snapshot and countable-claims rules, the mirrors manifest, role and skill frontmatter. Load on any edit of md documents, mirrors, the snapshot, or frontmatter, and before a consistency run.
---
# Skill: document-control

The protection checklist for the knowledge layer. The rulebook (`AGENTS.md`,
sections on documentation layers, reference discipline and the machine
consistency check) and `docs/handoff/rules.md` are normative; this skill
collects the layer's check order.

## Markdown — the source of truth

- There is no hidden base next to the markdown: moving data from documents
  into a database without a human decision is forbidden.
- Frozen texts are not rewritten; their historical file names live as
  consistency-check relaxations, not as text edits.

## ADR discipline

- Added, not edited; never rewritten retroactively. A path inside may go
  stale, but the file name must always resolve.
- The number is an external address: a taken number is not renumbered; the
  divergence is declared in the new document's header.
- Every decision names context, decision, consequences, and status.

### An `Amends` obliges the carriers it names — in the SAME window

A record's `Amends:` / `Supersedes:` line is not a note about the past, it is
a list of work. The consistency check reads references (a name resolves),
never promises (a declared change happened), so a declaration with no edit
behind it is green everywhere.

The form that holds: **before closing a window, read the header of every
record it added and walk its `Amends:` / `Supersedes:` list carrier by
carrier.** Each named carrier is either edited in this window or named in the
report as an unpaid obligation with its addressee. The same shape covers the
softer wordings ("this record amends", "the scope gains", "the guide is
updated to say") wherever a document promises a change to another carrier.

## The snapshot and the journal

- `docs/handoff/state.md` is rewritten in full and carries only the current
  state; completed tasks go to the journal. Its countable claims (the number
  of ADRs, the lengths of closed lists) are not rewritten by eye but
  recounted.
- `docs/handoff/changelog.md` is append-only, new entries on top; open items
  live in the snapshot, not in the journal.
- The entry template and its mandatory sections are in
  `docs/handoff/rules.md`: an empty section means "checked, nothing to say";
  a missing one means "was not looked at".

## A new term is checked against the occupied words first

A word already carrying a meaning in the corpus is not available for a
second one. Run, BEFORE writing the record:

    grep -rn "<term>" docs/decisions/ docs/guides/ .claude/skills/

If the term is taken, three forms are legal: (a) write the full name and
keep the short one out of the corpus; (b) qualify both uses so a reader can
tell them apart in one line; (c) declare the collision in the new record's
header, naming the older records it collides with. Silently reusing an
occupied word is the defect — an ambiguous name is a broken address.

## The mirrors manifest

- The original lives in `.claude/` and is edited only there; a mirror not
  declared in `docs/handoff/mirrors.json` is a divergence, not an exception.
- The composition of tool derivatives is declared once; a second list is a
  divergence.
- There is one skill source, `.claude/skills/`; every environment reads it
  in its own way.

## The instruction layer

- Role and skill frontmatter must still mean what the rulebook and the skill
  bodies say: the machine checks compare composition, bytes, and verbatim
  lines — not meaning. Semantic drift is a finding, named with `file:line`
  and carried to the human; it is not fixed in the tree without a decision.

## Translation windows

A portion moved from one language to another changes text that machines
also read. Before the first portion, take the machine-contract map of the
file: quoted data (labels quoted from the spec that occur in code), `§NN`
anchors, named references, countable claims, TOC slugs. After each portion,
three checks: (a) the consistency run on the portion's tree; (b) the
multiset diff of spans in the moved script before/after, every lost span
verified against code; (c) the quoted-label inventory count, unchanged.
A span lost despite the diff is a finding, not a silent re-fix. The full
test suite runs once before merge, not after every portion.

## Reference discipline

`§NN` resolves only to `SPEC.md` sections; everything else is referenced by
file name and section title. An archived document carries no normative
force: write "declared only in such-and-such archived file".

Output: the list of violations with `file:line`, or confirmation of the
layer as a whole.
