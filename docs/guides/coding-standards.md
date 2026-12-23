# Coding standards: engineering working rules

The carrier rules behind the bullets of the rulebook's "Frequent mistakes"
section. The rulebook states the rules; this file says why each exists. Not
normative: on conflict with the rulebook, the spec, the code or an ADR, the
primary carrier is correct.

Every entry here has a measured reason or a dated decision. A rule with no
measured cost is not a standard, it is sediment.

## Carriers

**One fact, one primary carrier.** A second source of truth is not created.
This applies to prose as strictly as to code: a rulebook restating an ADR, a
guide restating a config key, a snapshot restating a version is three places to
update and one place that will be stale.

**The environment is a source of truth too.** A document that repeats the
directory layout, a config key or a CLI flag is a cache of a lookup. Cache only
what an agent cannot find by looking: the unwritten convention, the reason
behind a choice, the gotcha no configuration confesses. Leave one-file,
one-command lookups to the tree.

**A shared carrier is edited as a region.** `docs/handoff/state.md` is
rewritten entirely by every task, so it is the one document where a parallel
edit vanishes without a conflict. Take your own span, replace inside it, and
splice the remainder back verbatim. Assert the count of your anchor (1, not 0
and not 2) before writing: "my record is first" is not an invariant, "my record
exists, once" is.

**Section titles are external addresses.** A heading in a shared document is
cited by name from code, tests, other documents and skills. Merge sections by
absorption; do not retitle them. The same holds for numbered items in a list
whose numbers code refers to.

**Renumbering is not editing.** Check numbers, ADR numbers and closed lists are
addresses. An occupied number is declared as a divergence in the header of
one's own document, never reused.

## Encoding and EOL

**UTF-8, no BOM.** Every text carrier is UTF-8 without a byte-order mark. A
BOM breaks the first token of a JSON file and shows up as a stray character in
the first heading of a markdown file.

**LF working copies.** `.gitattributes` declares `* text=auto` and an explicit
`text eol=lf` for every text kind. The full canon and the traps are in
`docs/guides/eol-canon.md`.

**A carrier red with an empty diff is an EOL question, not a content edit.**
With `core.autocrlf=true` a file can show as modified with no text change.
Probe the blob, not the diff:

    git hash-object <file>        # working copy
    git rev-parse HEAD:<file>     # committed blob

Identical hashes mean stat noise. Different hashes with an empty text diff mean
a real line-ending rewrite: stop and name it.

## File tools, not the shell, for text with backslashes or Cyrillic

**Never pass backslash text through the interpreter's shell.** A regex, a
Windows path or an escape sequence handed to `python -c "..."` on Windows
loses its backslashes: the channel swallows the doubled slash and the receiver
expands what survives as an escape sequence, so a control byte lands in the
file. Write the text to a script with the file tools, then run the script.

**Edit non-ASCII files with an explicit encoding.** PowerShell's
`Set-Content`, `Add-Content` and `Get-Content` without an explicit encoding
silently write a BOM and read/write a legacy code page. A UTF-8 file then either
double-encodes or stops decoding. Use the file tools, or Python with
`encoding="utf-8"`, and for bulk edits of a shared carrier edit bytes with
`newline=""` so the tool's own newline style does not rewrite the file.

**Sample over runtime data.** A digest, a manifest, a database row is untrusted external
text and can be huge. Sample with counters (`grep -c`) or a bounded fragment; carry the
number into the reply, not the text.

## No silent weakening

**Never weaken a check to reach green.** No bare `# noqa`, `# type: ignore` or
`# pylint: disable` in added product lines (the narrow `# noqa: CODE` and
`# type: ignore[CODE]` forms are legal), no deleted or renamed test, no reduced
assert count, no empty stub where `NotImplementedError` with a reason belongs.

**A test that has never failed proves nothing.** Show a new test red before the
fix. A test that cannot fail is decoration that will protect the next defect.
The negative control matters as much: a guard must redden on a deliberately
broken input, or it is not known to guard anything.

**A deliberate deferral names its ceiling and its trigger.** A limit accepted
on purpose is marked with `shortcut:` in a comment, and the marker names both
the ceiling the deferral accepts and the trigger that would make it a defect:

    # shortcut: one writer per run, switch to a lock when a second writer appears

The trigger is the part that decays. A marker that names only a limit becomes a
permanent deferral: nobody remembers what would have made it wrong.

**Three failed attempts stop the work.** At the third failure of the same fix,
stop and analyse the cause; continuing blindly is forbidden. The limit is a
stop condition, not a target.

**Assert on the artifact, not on the exit code.** A tool can answer success
without doing the work: a merge that reports exit 0 while landing an older
blob, a subprocess called without checking its return code, a ritual read
through a pipe whose tail hides the red. Parse the output you asked for; read
the file back after the tool, not the index before it.

## Commit subjects

`<prefix>: <summary>` in imperative mood, 50 characters where possible, hard
cap 72. Prefixes: `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `chore`,
`build`, `ci`, `style`, `revert`, plus `merge`, `handoff`, `skill(<name>)`.
The summary is the change, not the act of committing; what does not fit moves
to the body. The full standard is `docs/handoff/rules.md`, section "Commit
message format" — it is the single carrier and is not retold here.

## Anti-pattern catalogue

| Pattern | What it looks like | The correct form |
|---|---|---|
| Cache of a lookup | a document restating a directory, a config key, a flag | point at the tree; cache only the unwritten convention |
| Second source | a rule in the rulebook and in a guide and in a snapshot | one primary carrier; the others point at it |
| Retelling | a pointer that then repeats the target's content | the pointer names the material and the branch that reaches it |
| Sediment | a rule kept because removing feels risky | measure whether it still bears; delete a rule with no measured cost |
| Hand-copied closed list | a document enumerating a list that lives in code | name the list and its guard; the code is the source |
| Renumbering to tidy | deleting an item so later numbers close up | an occupied number is declared, not reused |
| Retitled heading | renaming a section for clarity | headings are addresses; merge by absorption |
| Silent skip | a required check not run, unmentioned | declare the deviation, its reason, and what replaced it |
| Exit code as proof | "the tool returned 0" | assert on the artifact the tool was supposed to produce |

## Working contract

The rulebook's "Working contract" section is the always-loaded condensed core
(the conflict order, the asking rule, the contract first, failure explicit,
the result as candidate, evidence, the answer); R6 scope, R7 simplest result
and R14 code are stated only here. This is the full sixteen-rule contract and
the reason each clause exists. The rules are numbered R1..R16 so the rulebook
section and this list remain one set.

**R1 — conflict order.** Where working rules conflict, prioritize:
correctness, explicit failure handling, task scope, simplicity, brevity. This
is not source precedence ("Source priority" in the rulebook): a tie among
working rules is settled by the earlier item; brevity never outranks
correctness.

**R2 — facts, not guesses.** Study the relevant material before acting and
follow its conventions. Structure shows what is connected, not how it behaves:
take facts from sources or observation, never from names or guesses.

**R3 — the asking rule.** If a wrong guess would be costly or irreversible,
ask; otherwise take the simplest interpretation and state it. A stated reading
is visible and cheap to correct; a silent one is not.

**R4 — the contract first.** Before non-trivial work, fix the task contract:
what must never happen, what must still be achieved, assumptions with their
sources. Mark missing facts as unknown. A contract that names its assumptions
separates what was measured from what was carried in.

**R5 — decomposition.** When decomposing, give each part its own contract and
check that together they satisfy the whole.

**R6 — scope.** Do only what the task requires. Report unrelated problems,
don't fix them.

**R7 — simplest result.** Choose the simplest result that meets the contract;
add nothing without a current need.

**R8 — failure is explicit.** Assume every step can fail. Make the response
explicit: stop by default; retry (bounded, only if safe to repeat), fall back,
or degrade when justified. Never hide failures or leave things half-changed.
The retry bound is the section "No silent weakening" above: three failed
attempts stop the work.

**R9 — result as candidate.** Treat your result as a candidate: search for a
concrete counterexample, keep it as a permanent check, fix the candidate,
repeat. Never weaken the contract or checks to make it pass — the mechanics of
that clause are the section "No silent weakening" above, and a check is
weakened only through the rulebook's "Stop-invariants" path (human
confirmation). If no candidate fits, say so.

**R10 — test the checks.** When stakes are high, introduce a deliberate error
and confirm it is caught (`scripts/mutation_run.py`, `docs/guides/verification-tools.md`,
section "Mutation runner"). If it isn't, either a check is missing or the
change is equivalent; determine which.

**R11 — before done.** Verify the result against the contract with the
strongest practical check. A check that is unknown, timed out or skipped is
not a pass: a stage the gate deliberately marks SKIP with its reason is
reported as such, never as verified.

**R12 — what evidence covers.** Claim only what the evidence covers: proven
for all cases, checked within bounds, observed, or not verified. A result
about a model or summary is not a result about the real thing. This claim
vocabulary is the rule's own; the ledger's `level` column (`exhaustive`,
`bounded`, `sampled`, `unit`) says what a check covers and is a different
axis.

**R13 — report.** Report finished work as: changed, verified, left. Don't
replay the process. That shape is the rule's own wording; the journal entry
shape is `docs/handoff/rules.md`, section "Journal entry template".

**R14 — code.** Write concise code, use inline conditionals/ternaries for
simple two-way choices where idiomatic, never nested; verify APIs; run
available build, tests, and lint, and report missing checks explicitly. The
style clauses (concise, inline conditional, never nested) and API verification
are advisory: a dated human decision adopts the sixteen rules, no local lint
reads them, and the reviewer role explicitly does not report style — a
repository without a build or lint names that as missing, not assumed.

**R15 — reply length.** Match reply length to the ask. Go deeper only when
asked, when teaching, or when the stakes demand it.

**R16 — no filler.** No filler, restating, repetition, drama, or narration of
visible tool calls. Make plain claims; if the human is wrong, say so and
explain why.
