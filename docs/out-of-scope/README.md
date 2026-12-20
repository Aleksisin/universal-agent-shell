# Rejected concepts: the register and the bar

A rejected idea is not forgotten. Each rejected concept gets one file here,
named by the concept, so a later session can find the earlier decision instead
of re-litigating it.

## The bar

An idea or a change request is worth acting on only if it clears both parts:

1. **Observed failure**: something went wrong in a real session - what was
   run, what happened, what was expected. A hypothetical improvement ("it
   would be better if...") does not clear this part.
2. **Fits the philosophy**: it does not contradict the rulebook, the
   stop-invariants, or an entry in this directory.

Size is irrelevant: a one-word fix and a rewrite face the same bar. An idea
that cannot be judged yet gets one round of questions; if the answers do not
arrive, it stays unjudged rather than being accepted by default.

## The file

One file per **concept**, not per request. Several requests for the same
thing are grouped under one file. Name the file by the concept in kebab case, for example dark-mode.md or
new-skill-proposals.md.

```markdown
# <Concept>

<One or two sentences: what is rejected.>

## Why this is out of scope

<Substantive, durable reason: project scope, a technical constraint, a
strategic choice. Not "we are busy" - that is a deferral, not a rejection.>

## Prior requests

- <session or date>: "<the ask in the asker's words>"
```

Matching is by concept, not keyword: "night theme" matches the dark-mode.md entry.
When a new request matches an existing file, show the earlier reason and ask
whether the position still holds before doing anything else.

## When to check

- before starting a new rule, skill, or feature: scan this directory first;
- during a triage or a grilling round: a request matching a file here is
  surfaced with its reason, never silently reopened;
- when recording a rejection: add the request to `Prior requests` of the
  matching concept, or create a new file.

The banlist of `idea-injection` (failed pilots recorded in learnings) and this
register are two views of the same fact: a pilot failure becomes a file here
when the concept returns.
