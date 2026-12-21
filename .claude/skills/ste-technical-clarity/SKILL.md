---
name: ste-technical-clarity
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Simplify technical text in the spirit of ASD-STE100 and choose the answer form: text, diagram, HTML page or video. Use when text is overloaded (long complex sentences, nominalisations, passive, synonym drift) or when deciding which form delivers the result."
---

# Technical clarity: simplify the text and choose the answer form

The skill answers two questions decided separately. First: **how do I write
this sentence so it cannot be read two ways.** Second: **what form should the
result take** — sometimes the answer to a hard question is a diagram or a page,
and forcing prose makes the work worse.

## Why this is not "just write simpler"

ASD-STE100 is an aviation controlled language. Its goal is not elegance but
**one reading**: a technician with an English manual cannot call the author to
ask what an instruction refers to. A reader of our documentation is in the same
position: they read `AGENTS.md` or an ADR once and work from memory, with no
author at hand. The practical consequence: **text that can be read two ways costs more than
text that is longer**. You may cut words; you may not cut unambiguity.

## What we do not do

The official ASD-STE100 dictionary (~900 approved words, one meaning and one
part of speech each) **is not reproduced and not used**: Issue 9 forbids
reproduction without written permission from ASD. Therefore:

- **structural rules** (sentence length, voice, punctuation, one instruction per
  sentence) are applied with confidence — they are self-contained;
- **lexical rules** are a direction, not a check against a list;
- no approved non-English dictionary exists and we do not invent one: "one
  word, one job" works as **in-text consistency** — pick one word, keep it.

The standard is free to request at [asd-ste100.org](https://www.asd-ste100.org/STE_downloads.html).

## Mode: choose it BEFORE editing and name it

Strict compliance is unrealistic for live documents, and that is a measurement,
not an opinion: a 10,530-word English runbook carried 1.52 hard findings per 100
words, so a third of it failed the standard; a non-English corpus measured 0.15
per 100 words. Hence the modes:

| Mode | What to apply | When |
|---|---|---|
| **Exact** | all structural rules; zero hard findings | an instruction executed literally; an error message; a rule for a non-human reader |
| **80%** (default) | structural rules; lexical rules as hints; at most 0.5 hard findings per 100 words | reports, rule sections, ADRs, discussions |
| **Prose** | only: one idea per sentence, no officialese, no synonym drift | analysis, essays, explaining "why it is so" |

"80%" is a forced compromise: a strict standard fails half the sentences of a
live corpus, and an agent promising strict compliance then breaks that promise
silently on every page.

## Rules

Order is not accidental: go from construction to words. A rebuilt sentence
usually drops the officialese by itself, while officialese cleaned up before
the rebuild often breaks the meaning.

1. **One sentence, one instruction.** "Open the file and check the third line"
   is two instructions in one sentence; readers execute them differently.
2. **Length: 20 words for an instruction, 25 for a description.** A three-word
   heading is normal, not a defect; the tool catches text length, not heading
   length.
3. **Active voice.** "The check is performed" → "the window checks". Exceptions:
   reflexives and cases where the actor is unknown or irrelevant.
4. **A verb, not a verbal noun.** "Carrying out control of" → "controls".
5. **One word, one job.** Do not use "measured / checked / verified" for the
   same thing. Match by stem, not by word form: "check" and "checks" are one
   word, and that confusion is invisible to the eye.
6. **Officialese.** "In connection with this" → "so", "carry out" → "do",
   "the given" → "this", "in the case that" → "if".
7. **Hedges are content.** "Could fail" does not become "fails". The author's
   confidence belongs to the text; a linter does not catch it, so the rule is
   for us, not for a tool.

### English layer

Differences from a general list: there are dictionary checks (without the
dictionary they degrade to hints), **phrasal verbs are banned** (`spin up` →
`start`), the **semicolon is banned entirely**, and **compound tenses (present
perfect) are not approved**. Full rules and sources:
`references/ste-rules-en.md`.

## Check before delivery

The linter sits beside the rules and is separate from them:

```bash
# whole file (one or more paths), or pipe text on stdin
python scripts/ste_lint.py docs/decisions/ADR-0130-example.md
echo "text" | python scripts/ste_lint.py --json

# editing an existing document: capture a baseline first, then compare
python scripts/ste_lint.py --baseline 40 docs/handoff/rules.md

# turn off a rule for one run
python scripts/ste_lint.py --disable passive-voice,present-perfect FILE

# tool cells (any change to the linter starts here)
python scripts/ste_lint.py --selftest
```

`--baseline N` sets the allowed number of hard findings. Measure it **before**
the edit on the source text; do not raise the limit to the result of the last
run, since such a test passes any new error.

If an instruction contains a verbatim register or quotations, check the
authored part separately and require zero hard findings there for exact mode.
Then check the whole file and match each finding to the original field. The
synonym rule matches words across the whole document, so after one replacement
a finding can move to another line: compare both words, not only the counter.
Do not rewrite a quotation to please the linter. In the report, separate the
authored text from unchanged excerpts.

## Answer form: not always text

Text is not the best carrier for everything, and choosing the right form saves
more time than editing sentences.

| Task | Form | Why |
|---|---|---|
| explain a rule, find a cause, agree on a term | **text** | needs exact meaning and room to disagree |
| show structure, data flow, "who calls what" | **diagram** (SVG/ASCII) | the eye takes a graph in seconds; text is read word by word |
| give an interactive model: move parameters and watch | **HTML page** | the page answers the reader's questions, not only ours |
| show motion over time, an idea step by step | **video** (3Blue1Brown style) | "why it is so" rests on motion |

Order of choice: **the tool for the task, not the task for the tool.** The
error to avoid is delivering as text what a diagram conveys in a second. Test
question: "how long will the reader take to understand the structure?" If the
answer is "read a paragraph", a diagram is cheaper.

## Order of work

1. **Read the text once, whole, understanding it.** Rewriting an unread sentence
   loses the meaning with the words.
2. **Choose the mode** (exact / 80% / prose) and name it in one line.
3. **Go sentence by sentence**, marking violations from the rule list.
4. **Rebuild the sentence** so the meaning stays EXACTLY the same. In linked
   instructions, keep the condition in one normative source. Elsewhere, give an
   exact link and describe only the reader's action. Restating a condition can
   widen a tolerance without anyone noticing.
5. **Check hedges and edge cases before delivery.** Attach a mandatory
   condition to every branch where it applies and name the exception
   separately: a conjunction or a semicolon does not reliably show that a
   condition is shared. For signals, name the input evidence, the firing
   condition and the permitted action separately, and do not express a manual
   check request and a mode switch with one arrow.
6. **Check form and meaning separately.** Run the linter. When fixing a
   mismatch between two documents, run the same boundary example and a control
   where the action is allowed through both texts; on the old revision show the
   mismatch, on the new one the agreed decision. If a phrase probe had to be
   adjusted, run its final revision unchanged on both versions: otherwise a
   green result may come from the new pattern, not from the fix. A wording
   comparison is not a behaviour check, and a test on an already classified
   input checks only the logic after classification.
7. **If the text is empty, say so.** Simplification does not make a weak idea
   strong: clean short emptiness stays emptiness.

## Explaining in `/eli5` style

Start with an everyday example when it explains the process better than a term,
and map each example role to the system part it stands for. Table "already
proven" against "not proven yet". For a plan, keep the original numbering, say
what to do and by which sign the step is done, and end with the next step and
the finish condition. Do not present a bench test as a release or replace a
caveat with an analogy. A style request alone does not require HTML.

## Two different questions, never mixed

**Question 1: WHAT DO I DO WITH THE TEXT?** Rewrite it or leave it. The user
sets this, and the default is **simplified text only**, with no preamble: most
callers paste the result into a rule, an ADR or a message. Two additions are
allowed: `Kept as-is:` — one line, when a sentence stayed long on purpose
because simplification would drop a condition, a number or a caveat; or a table
"rule / before / after" on request.

**Question 2: IN WHAT FORM DO I DELIVER?** Text, diagram, page or video. Here
the default is NOT text but the form that is cheaper for the reader (see
"Answer form" above). The questions do not cancel each other: text rewritten
inside a diagram answer is still simplified text only, with no review notes.
The **mode (exact / 80% / prose) applies only to question 1**; "explain the
structure" does not rewrite foreign text, so no mode is named and claiming
"80%" would be a false claim that a mode was applied.

## Limits

The skill **does**: clear short sentences, active voice, one term per thing,
removal of officialese and synonym drift; help choosing the answer form; a
linter. The skill **does not**: rewrite fiction, marketing or persuasive text
(STE is deliberately flat — for those it is a loss); turn a caveat into a fact;
add facts absent from the source; guarantee ASD-STE100 certification (this is a
clarity tool inspired by the standard, not a certified editor); cut text past
the point of clarity — text becomes short when it stops being ambiguous, not
when the words run out.

## Files

- `references/ste-rules-en.md` — English-layer rules and links to primary sources.
- `scripts/ste_lint.py` — deterministic linter for the structural rules; checks
  only rules verifiable without the ASD dictionary, never hedges or modality.
