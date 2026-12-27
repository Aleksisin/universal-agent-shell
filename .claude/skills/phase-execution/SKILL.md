---
name: phase-execution
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: A task from opening to merge - read the snapshot and open items, take the reservation, isolate in a worktree, analyze the spec before the edit, implement, test, fixate, merge, and write the handoff. Load when starting a phase or any task that edits the normative core.
---
# Skill: phase-execution

The task route. The rulebook (`AGENTS.md`) and `docs/handoff/rules.md` (the
report template) are normative; this skill is the step order and the place
of the maintenance roles in it. It creates no new rules.

## The route

1. **Opening.** Read the header of `docs/handoff/state.md`: the current
   state, open deviations, "Next steps". Name the task number and the
   ownership area. A number is taken by the work that got there first; being
   taken is declared by a reservation line in the snapshot's header with the
   start date, committed to the target tree BEFORE the worktree is created.
   A window started by a direct human directive in the same turn still takes
   the reservation line first: one short commit, one line - urgency removes
   the wait, not the declaration. Read other works' reservation lines and
   the andon file at this same step: the route - your own branch, handing
   over to the window's holder, waiting, or joining - is fixed in the
   assignment before the implementation plan is built. A raised andon stops
   the task until it is lifted. The knowledge layer's entry point
   (`docs/wiki/index.md`) is opened before the plan, and the mark is placed
   in the form `docs/wiki/SCHEMA.md` prescribes. The entry condition is set
   by the rulebook's topic list, not by the self-assessment "do I need the
   context": a session that assembled the same answer directly from the
   primary carriers has still fulfilled the condition.
2. **Assignment.** Before isolation, formulate a working text: the goal;
   the boundaries and ownership area (which files change, which shared
   counters are taken); the affected invariants and stop-invariants; the
   forbidden actions; the test plan; the acceptance criterion. It lives in
   the working text and is archived on completion - the task creates no
   permanent document. A design-heavy assignment runs the zero-context
   comprehension pass over the working text before isolation (code-review,
   "The zero-context pass over a design text").
3. **Isolation.** A separate worktree and branch `phaseNN-name` - the
   `worktree-control` skill. A second session in the SAME tree is a class,
   not an accident: `git add <file>` takes the whole file, foreign edits
   included. Visible before the loss: `git diff` shows added blocks you
   never wrote; your edits sit in `HEAD` although you committed nothing; `git
   log` carries a commit about someone else's window. Prevention: the
   document layer and the handoff are edited in YOUR worktree or in an
   agreed window, and the commit lists its paths - `git add -A` in a shared
   tree is a forbidden move.
4. **Analysis.** Read the `SPEC.md` section relating to the affected
   subsystem and the implementation before the first edit. The maintenance
   roles - `architect`, `skeptic`, `reviewer`, `test-engineer`, `security` -
   are launched by the model's decision according to the task's subject,
   without a separate human request. Their findings do not enter the tree;
   the main session carries them. The role that shaped a decision does not
   verify it: the reviewer sees a ready diff, the skeptic attacks someone
   else's work - the "designed → implemented → self-checked" conflict of
   interest is excluded by the separation of roles. When the human has
   ordered a review of a ready diff, the fixes for the findings run in a
   cycle by code-review's stopping criterion: a fix by the main session → a
   delta run by `reviewer-delta`, at most three iterations, then escalation
   to the human. Two rules for the long tail: a fix round expected to
   survive a session interruption is a KANBAN CARD, not an in-session
   stretch - the card spec (context → directive → named acceptance runs)
   preserves red-first across respawns; and when a SECOND consecutive fix
   round regresses lines the previous round touched, the round loop stops -
   the form changes to a stabilization window over the whole subsystem, not
   another patch of the patch.
   Async review delegations are dispatched and left alone: the runtime
   delivers the final message; sleep-polling the transcript wastes the
   window, and a live log truncates long lines so it can never carry a
   verdict or a finding count. While delegations run, the main session does
   only preparation that touches no shared file (measurements, reading,
   package installs). The hard tail order of a review window: dispatch A/B
   → stop until both final messages arrive → delta rounds on the findings →
   separate delta artifacts (new `review_id`, PASS verdict, the original
   verdict verbatim in `verdict_reasoning` - never an in-place overwrite;
   reviewed rounds are never amended) → gate → merge.
5. **Implementation.** A minimal change; a new test is shown RED before the
   fix. Before the first edit, quote every affected stop-invariant together
   with the permission words from the assignment; if the assignment has no
   words, or the permission's scope is unclear - the task stops until the
   human confirms explicitly. Retelling the permission in your own words
   ("given by the assignment itself") does not pass the gate: the
   self-certification of an executor without a quote falls out of the
   acceptance format.
6. **Check.** `python tests/check_consistency.py`, both guard tests, the
   related product tests; a normative-core edit is confirmed by a clean
   clone; the acceptance order and the acceptance format - the
   `release-check` skill, not repeated here. Live-acceptance artifacts
   (machine-generated evidence of a live run) are stored under
   `docs/research/live-acceptance/`, dated by file name.
7. **Fixation.** Diff classification (own / foreign / unexpected), a commit
   of your own area, the merge, and a repeated consistency run in the target
   tree. The branch carries no snapshot and no journal. Count the window's
   range from the merge's ACTUAL parent, not from the worktree base:
   between the base and the merge, parallel windows may have landed, and
   the gate reads the range from the parent (`git log -1 --format=%P
   <merge>`, first parent); `git diff --stat <parent>..<merge>` must show
   only the window's own area - a foreign file there means the range is
   counted wrong, not that the review must cover more.
   Merge mechanics when the branch is held by the worker's own worktree (a
   card's branch is checked out there, so `git merge <branch>` in the main
   tree fails with "already used by worktree"): merge by the tip SHA
   (`git merge --no-ff <sha>`), and remove the worktree before the branch
   (`git worktree remove`, then `git branch -D`).
   History rewrites follow the rulebook's stop-invariants. `git commit
   --amend` is additionally never applied to a commit the task did not
   create, to a commit that is no longer the tip, or to a commit whose hash
   a merge, an artifact, or a journal entry already names; amending another
   session's merge rewrites its work, invalidates the hashes its artifacts
   name, and pulls foreign hunks in. Foreign uncommitted edits in the target
   tree stop the merge for the human; they are never absorbed by an amend.
8. **Report.** After the merge, in the target tree, as a separate short
   commit: the snapshot header rewrite and a journal entry by the
   `docs/handoff/rules.md` template.

Steps 1–3 and 6–8 are never skipped; the composition of step 4 is determined
by the model according to the task's subject, and the human may assign or
trim it. The carriers named by the route itself are in the default
composition: `worktree-control` at step 3, `release-check` at step 6 -
skipping them is a declared deviation in the report.

## Pre-commit checks, review parallelism, and the run receipt

- **The package of checks runs on the DRAFT, before indexing.** From the
  repository root: `python tests/check_consistency.py` plus the docs-layer
  probes of docs-consistency (root-relative paths, version-number pairs,
  reservation-marker twins, mixed EOL, vanished lines). A red found after
  the commit costs a fix cycle.
- **The window's first report names foreign uncommitted edits** with their
  owner (`git status --short` at opening): they block foreign merges, redden
  subsystem runs, and are captured by later commits. Sorted at the START of
  a window, not at its end.
- **A branch based on the reservation commit carries that reservation into
  the merge.** A parallel window reserving on top yields a snapshot
  conflict although the branch never edited the snapshot: resolve on the
  merge parent's side (`git checkout --ours docs/handoff/state.md`) and
  verify both facts by grep - your own reservation gone, the neighbour's
  intact.
- **Review delegations are dispatched as soon as the product commit lands**,
  in parallel with the long runs (subsystem suite, acceptance, clean clone).
  Waiting for the runs first costs the review round's wall clock for
  nothing.
- **Every run count in a report is a receipt: command, interpreter, count,
  and the ownership of each red.** A count without a command cannot be
  reproduced by the next session or by a delegated review, and the
  discrepancy itself becomes a finding.

## Design It Twice (design-heavy windows)

When the shape of a new interface is THE key decision of the window, step 4
includes comparing radically different interface sketches BEFORE the edit:
three briefs, each under a different constraint - minimize the interface
(1–3 entry points, maximum leverage per entry point); maximize flexibility;
optimize the most common caller (the default case is trivial). Each brief
names the entry points with their invariants and error modes, what the
implementation hides, and the second adapter. Compare on depth (behavior per
unit of interface learned), locality (where change concentrates), and where
the interface sits in the architecture - then give one opinionated
recommendation, not a menu.

## Delegation granularity

A unit that carries TWO independent passes as one task is a single point of
failure: such a unit dies on a pool wave and returns nothing, while the SAME
two passes split into two small units return quickly on the same wave. One
unit - one pass, or one narrow question; split a large mandate BEFORE
dispatch, not after a failure. When a unit dies, re-dispatch it split.

**Research fan-out.** A search across sources splits into 3-5
non-overlapping sub-questions (2-3 on slow models); each unit gets a distinct
angle, scope and an 8-12-step budget, and returns partial verified findings
plus the remaining gaps when the budget ends. Cancel a stalled unit when the
rest are done; run one follow-up pass only for a real gap, and a fresh
verifier only for a high-stakes claim.

## Subagent team roles (the org chart)

A role is a subagent with one mandate and one output file; the main session
remains the only writer of shared carriers - the role's findings live in its
file, the coordinator carries them into the tree.

| Role | What it does | Output |
|---|---|---|
| Coordinator | divides the work, ranks the leads | ranked list, one line per lead |
| Captain | leads one line of work to a concrete text edit | the draft of that line + its basis |
| Tool builder | builds the shared data tables; no number retyped by hand | registry/matrix files |
| Librarian | checks whether a lead is already known (history, ids, prior dispositions) | known / partially known / unknown with ids |
| Peer reviewer | independent review of every edit; never the author | pass/block per edit |
| Red team | attacks the drafted text with counterexamples and edge cases | red-team report |
| Auditor | process: seals, blindness, hashes, role separation, no leak | audit report |
| Mock grader | runs the drafted text over the records: does it close the class, does a verdict change | mock-grade report |
| Re-measurer | recomputes the numbers from the tables - tool output only | remeasure report |
| Grave digger | revisits dropped leads: not repeated, not fixed, deferred; revive or close with a reason | graveyard |
| Safety reader | reads the subject as a blind reader would: no predictions, no round numbers, no case names | safety-read report |

Order of work: the Coordinator fixes the lead list → each lead gets a Captain
and, in parallel, its Librarian check → the Red team and Mock grader attack
what was drafted → the Peer reviewer reviews every edit → the Auditor checks
the process → the Re-measurer recomputes the numbers → the Grave digger
closes what was dropped → the Safety reader reads the result blind. A
subagent's report is not a fact, and role verdicts are not averaged.

## Closing review findings

Close a finding as a CLASS, not only at the site the reviewer named: when a
pass showed a fail-closed guard depending on a tool's exit code, the same
dependence existed for the SECOND tool in the same block and was fixed with
it. After closing, say which part was fixed, which part is informational and
deliberately not "fixed", and pin the closure with a mutation that reddens -
the mutation is the proof the cell is load-bearing, not the green run.

## A foreign handoff for your own window

Your own snapshot edits can be carried away before your handoff commit.
The tell is cheap and must be read every handoff: `git status --short`
stays silent about the file, although the working diff still shows your
hunk - a tracked file whose content differs from `HEAD` but which no commit
names. Then read HEAD (`git show HEAD:docs/handoff/state.md`) and verify the
content there, claim by claim: no revert, no amend (a stop-invariant), the
contribution declared in your own journal entry and report.

The same class hits the journal: a handoff file left uncommitted for minutes
is captured by the next session's `git add`, silently for both sides. After
every handoff commit, check `git log -1 --oneline -- docs/handoff/state.md
docs/handoff/changelog.md`; if the commit is someone else's, verify your
content in HEAD and declare the authorship, never "repair" it.

Rule: the handoff of a window belongs to the session that executed it. A
session that FINDS a foreign handoff for its own window reads it claim by
claim, verifies each against its own runs (the recorded numbers, the
artifact ids, the sha), and declares authorship in its report: which record
it found, who wrote it, what was verified, what was inaccurate. Rewriting a
foreign record destroys the evidence of what the other session knew.
Check BEFORE writing: `git log --oneline HEAD..<branch>` (empty means all
merged) plus the head of `docs/handoff/changelog.md`.

## A tool's report is read in full

Two defects of one write, both paid for in the same window.

1. **A filtered receipt is no receipt.** A byte-editor call piped through
   `grep` hides a refusal: the edit did NOT apply, while the change was
   believed done. The receipt names the anchor count, the byte delta, and
   the hash before/after, and it is the ONLY evidence that the write
   happened: read it whole, then verify by reading the carrier back.
2. **A whole-file EOL rewrite is an undeclared edit of the whole volume.**
   633 insertions against 615 deletions for TEN really added lines: CRLF
   working copies met a tool that emits LF. The audit is cheap: compare
   CRLF/LF counts and the number of section headings in `HEAD~1:<file>` and
   the working file, and state the result in the entry. Write carriers with
   `encoding="utf-8", newline=""` and explicit `"\r\n"`/`"\n"` in the canon,
   and after any scripted edit check the byte counts before committing.

## Two habits that cost four occurrences in one session

**1. The snapshot never carries a run count.** The snapshot hygiene check
reddens on a number adjacent to a suite name anywhere in `state.md` -
including a count you just measured and are proud of. It also fires on text
that merely LOOKS like a suite count (an ADR number next to a suite name in
the same window), because the guard matches name-then-digit, not meaning.
The snapshot carries state, not test protocols; the number belongs in the
journal entry.

**2. Verification and the commit go in ONE `&&` chain, never `;`.** `check ;
git add … && git commit` commits a red state, because the check's exit code
is discarded. Never pipe a gate or a test through `| tail` when the verdict
must hold: the pipeline's exit code is `tail`'s.

**3. A commit message with backticks never goes through `-m` in a shell.**
Bash substitutes `$(...)`/backticks inside the quoted argument, and the
record, not the change, lands mangled. Write the message with the file tool
and commit with `git commit -F <file>`. Never amend to repair it: declare
the mangling in the journal entry.

**4. A new ADR reddens the consistency run twice over.** Adding an ADR
without two things in the SAME commit leaves the tree red for everyone: the
reachability check flags the file while it is untracked, and the snapshot
check flags the declared count as soon as it lands. `git add` the new ADR
and bump the count in the snapshot, in the ADR's commit.

## A governance verdict is read from the right range

`risk_engine.governance_check <base> <against>` classifies the diff BETWEEN
the two arguments: ask it about a merge commit and it measures the entire
mainline the branch was based on - a small window reads as `large diff,
unclassified surface` = CRITICAL · BLOCKED, an artifact of the question.
Ask about the window's own commit against its first parent (`<sha>
<sha>~1`) while the window is open, and after a handoff commit ask about the
handoff commit against its parent (`HEAD HEAD~1`). `X~1` is not "the commit before mine on the mainline": with
side branches ahead it is whatever sits directly before X. Verify a
surprising number with `git diff --name-only <a> <b>`, never by
re-explaining it.

## A window that deepens its own task

When the human asks what an experienced specialist would do here, or asks to
raise the bar before execution, the `be-ambitious` skill answers in four
questions - the top professional of the field, the rawest source material,
the specific methods and tools, and what (other than the human or the model)
shows the result is right - and the answers belong in the working text
BEFORE the first edit. A window that skips it declares the skip instead of
taking it as silent economy.

## Subagent-driven execution: per-task review, rulings, four stops

When executing an approved plan task by task, dispatch a **fresh subagent per
task** (the context is constructed, never inherited) and run a **task review
after each**: first that the work matches the spec, then the quality of the
code. Finish with one broad review of the whole branch. Right-size a task as
the smallest unit that carries its own test cycle and is worth a fresh
reviewer's gate.

**Rulings, not stalls.** A running plan does not park on a question. Decide,
and record the decision in the ledger as
`Ruling: <what was decided> - <why> - <what it costs if wrong>`, then continue.
Only four things stop execution and ask the human:

1. an irreversible or destructive operation;
2. a security-sensitive action;
3. a side effect outside this worktree - a merge, a push to a shared branch,
   a publish (these are stop-invariants);
4. a plan so broken that every path forward is a guess.

Do not interleave "should I continue?" check-ins between tasks: the human
approved the plan; execute it until it completes or one of the four stops hits.
