# Writing documents for agents

A steering document is a rulebook, a skill, a guide, or a pointer line in
`AGENTS.md`. The same levers make each one predictable: the agent runs the
same process every time, so the wording decides what it reaches for and when
it stops.

## Context pointers

A **context pointer** is a reference in the agent's context that names some
out-of-context material and encodes the condition for reaching it. A skill
description is one; a line in `AGENTS.md` naming a guide is the same object.
The pointer's wording, not its target, decides how reliably the material is
reached. A must-have target behind a weak pointer is a variance bug: sharpen
the wording first, and inline the material only if sharpening fails.

A pointer does two jobs: state what the material is, and list the branches
that should trigger reaching it (a branch is a distinct case the document
handles). Every word of an always-loaded pointer costs on every turn, so it
earns harder pruning than the body:

- front-load the leading word;
- one trigger per branch (synonyms for one branch are the same branch written
  twice);
- cut identity the body already carries.

## The two loads

- **Context load**: always-loaded material sitting in the agent's context
  every turn, whether or not it fires (rulebook lines, skill descriptions).
- **Cognitive load**: the human's cost of remembering which documents exist
  and when to reach for each. Not a cost to minimise: it is the price of
  human agency; spend it where human judgement matters.

Material reached only through a pointer escapes context load at the price of
the pointer's own line; material with no pointer rides on cognitive load.

## Information hierarchy

A document mixes two content types: **steps** (ordered actions) and
**reference** (definitions, rules, facts consulted on demand). Rank each
piece by how immediately the agent needs it:

1. **In-file step** - what the agent does, in order.
2. **In-file reference** - consulted on demand; a flat peer set (every rule
   of a review on one rung) is a fine arrangement, not a smell.
3. **Disclosed reference** - pushed into a separate file behind a context
   pointer, loaded only when the pointer fires.

Push too little down and the top bloats; push too much and you hide material
the agent needs. Progressive disclosure is the move down the ladder. The
cleanest test is branching: inline what every branch needs, disclose what
only some branches reach. When a document has steps, in-file reference that
should be disclosed buries them and turns attending to them into a coin-flip.

**Co-location** is the within-file companion: keep a concept's definition,
rules, and caveats under one heading rather than scattered. **Sprawl** is the
failure mode: a document simply too long, even when every line is live. Cure
it with the ladder, and split by branch or sequence so each path carries only
what it needs.

## Completion criteria

Every step ends on a completion criterion: the condition that tells the agent
the work is done. Two properties make it a lever:

- **Clarity**: can the agent tell done from not-done? A vague bound ("shared
  understanding reached") invites premature completion. Sharpen the bound
  first; only if it is irreducibly fuzzy and the rush is observed, hide the
  later steps by splitting the sequence. Hiding works only across a real
  context boundary (a hand-off or a subagent dispatch); an inline call leaves
  the later steps in context and clears nothing.
- **Demand**: how much the criterion requires. "Every modified model
  accounted for" forces thorough work where "produce a change list" does not.
  Demand is not step-bound: "every rule applied" binds a flat reference just
  as "every step done" binds a sequence.

The strongest criteria are both checkable and exhaustive.

## Leading words

A **leading word** is a compact concept already in the model's priors that
the agent thinks with while running the document (a *pointer*, a *branch*, a
*red* test). Repeated as a token, never as a sentence, it anchors a region of
behaviour in the fewest words. Reach for an existing word first; a coined
word pays in definition what a pretrained word gives free. When the same word
lives in prompts, docs, and code, the agent links the shared language to the
material more reliably.

**Negation is the failure mode beside this lever**: steering by prohibition
drags the forbidden behaviour into context. Prompt the positive: state the
target behaviour ("write one-line comments") so the banned one is never
spoken. A prohibition earns its place only as a hard guardrail that cannot be
phrased positively; even then pair it with the positive target.

## Pruning

- **Single source of truth**: one authoritative place per meaning. Duplication
  costs maintenance and inflates a meaning's prominence past its real rank.
- The **environment** is a source of truth too (config files, scripts, the
  directory layout, `--help`). A document that restates it is a cache: keep
  only what the agent cannot find by looking - the unwritten convention, the
  reason behind a choice, the gotcha no config confesses.
- Check every line for **relevance**; without pruning the default fate is
  **sediment**: stale layers that settle because adding feels safe and
  removing feels risky.
- Hunt **no-ops** sentence by sentence: an instruction the model already
  obeys by default says nothing. The test (does it change behaviour versus
  the default?) is model-relative; settle disagreement by running the
  document, not by debate. When a sentence fails, delete the whole sentence.

## Splitting

Split one document into two only when the cut earns it: **by sequence**, when
the later steps tempt the agent to rush the one in front (keep them out of
view across a context boundary), or **by invocation** (a separate skill with
its own trigger). Merging sequences exposes each step's later steps and
invites premature completion.

## Check it

- every pointer names the material and its trigger branches;
- every step ends on a checkable, demanding criterion;
- no sentence restates a default the model already obeys;
- one meaning lives in one place;
- a branch that only some runs need is behind a pointer.

Related: `.claude/skills/skill-md-hygiene/SKILL.md` (size and the move into
references), `docs/guides/harness.md` (why a rule is carried by a mechanism).
