# Reporting rules

The change and reporting process of this project. Changed only when the
process changes. The working rules live in `AGENTS.md` and are not retold
here; this document carries the process around a task. Its sections are not
numbered — refer to them by title.

## The objective of a window

A window reserves itself in `docs/handoff/state.md` before its worktree exists
(`AGENTS.md`, section "Parallel work"). The reservation's header line carries
the objective in its tail, after the branch and the start date:

    **Window objective:** <one line — what the window is for to have true>

It states the effect that must hold when the window closes, in the present
tense, not the steps that produce it. The block is one paragraph on a capped
snapshot, so the field gets no line of its own. Old reservations are not
back-filled: that would make any reader's count self-fulfilling. Nothing gates
on the field: a window whose objective is written down is not thereby a window
whose objective was met.

## Assignment discipline

**A carrier edit is verified by every machine consumer of that carrier, not
only the guard that named it.** The consumers are enumerated, never recalled:
the acceptance gate's stages, the modules it collects, the tool-to-consumer map
in `docs/guides/verification-tools.md`, and every test or script that reads the
carrier's path (a path search over the test trees and over `scripts/`,
`risk_engine/`, `.claude/skills/`). The assignment names that list; every
consumer that can run on the working tree runs before the commit, and a
consumer that reads a commit runs on the commit it reads.

**A tail enters an assignment only with a fresh measurement.** A tail is an
item of the snapshot's open-items list, a claim of its moment: the window
re-measures the premise at its opening and writes the result down. A candidate
that no longer holds is closed by that measurement, not executed: the close is
an erratum naming the claim it withdraws, or a journal entry, written even when
no work is done.

**A general directive does not confirm a stop-invariant.** "Do everything",
"take the recommended decisions" and similar phrases mandate proceeding where
the assignment already names the work; they are not permission words for a
stop-invariant, which needs permission words quoted in the assignment
(`AGENTS.md`, "Code change procedure"). Earlier edits are not rejudged. All
three rules are enforced by review; no machine cell reads them.

## What closes a task

The task branch carries the code and the decision's documentation and does not
touch `docs/handoff/state.md` or `docs/handoff/changelog.md`. A task is closed
when, in order:

- the diff is classified, one's own area is committed, and the branch is merged
  into the target tree;
- in the target tree, as a separate short commit after the merge:
  `state.md` is rewritten entirely (current state only, no completed tasks or
  test protocols) and an entry is added on top of `changelog.md`;
- the checks of `AGENTS.md`, "Code change procedure", are executed and listed
  in the entry; a green verdict is presented on the post-merge state;
- the raised roles and loaded skills are named. A role does not write to the
  tree, so its finding exists only once carried into the report or snapshot; a
  carrier named by the task but not raised is a declared deviation.

A merge is preceded by `git status --short` in the target tree: a foreign
uncommitted edit stops the merge until the human decides.

Handoff is one per task by default, one per portion when portions with separate
reservations overlap on shared or normative-core files: then each portion
writes its post-merge handoff right after its own merge, or the capture window
stays open while neighbours work.

### The handoff entry is a loud procedure

Before editing, `git status --short docs/handoff/` must be empty and
`git log -1` is recorded as the reading base. The file is re-read immediately
before the edit. After indexing, `git diff --cached -- docs/handoff/` is
compared with the declared delta: a foreign hunk means absorbing someone
else's uncommitted work, the edit is cancelled and the state re-read.

A patch that misses its anchor because a parallel handoff moved the file is
not retried from memory: re-read, re-apply the ENTIRE declared delta against
the fresh anchor, and check it item by item. A partial re-apply that silently
drops one planned edit is the observed failure mode.

After the handoff commit, read the authorship of the last commit touching
either file:

    git log -1 --oneline -- docs/handoff/state.md docs/handoff/changelog.md

A foreign commit there is a capture of the window's edits (the file is taken
whole by `git add`). The response is a claim-by-claim verification in HEAD plus
a declared contribution in the entry and the report — never a revert and never
an amend of the foreign commit.

An irreversible decision (a choice that will further count as a given) is
formalised as a separate ADR, not dissolved into a journal entry.

## Closing a window and handing it over

A window's close is a fixed order, not a paragraph in the journal: merge →
carriers → derivatives → publication. The closing commit carries the service
layer only; a document that is not a carrier (this file, a guide) is committed
BEFORE the carriers are touched, so they stay equal to `HEAD` for the atomic
tool. Derivatives are checked AFTER the closing commit: a generated
derivative is a function of the COMMIT, and a freshness verdict taken before
it describes another revision.

### The debt sweep is four measured lists

Enumerate, never recall: the window's worktrees (`git worktree list`), the
scratch trees and mirrors it left, one-shot scripts still on disk, the runs
still alive under the window's marker.

- A process query whose own command text matches the filter counts itself:
  exclude it or match the child's full command line, and confirm a non-zero
  count by a second reading.
- A read-only attribute is not a lock: query the holder, and clear the
  attribute rather than the tree.
- Foreign items are named, never removed; they belong in the record.
- Write the pair down: what was found and that it was removed. A silent sweep
  looks identical to one that never left anything.

### The reservation goes by predicate; an unpaid item goes by carrier

The reservation line leaves the snapshot in the same pass that closes the
window, checked as a predicate (zero matches of the window's marker in the
head), never as a promise. A measurement the window could not take travels as
a carrier with its precondition spelled out, never as session memory: a
finding that exists only in working output does not exist for the next session.

### An erratum names the claim it withdraws

A statement published and later found false is withdrawn by naming it: what the
entry said, what measurement refuted it, by which command. Rewriting silently
makes the carrier agree with reality while destroying the evidence that the
claim was made, so the next window re-derives the false belief from the absence
of a warning. It binds the window's own lines; a foreign claim is corrected by
its owner or by a declared contribution.

The reservation line is the only lawful removal in a closing pass; anything
else removed from a carrier is a loss and is named as one. The count comes from
the commits, not from memory.

### Invariants and objectives are two claims

The closing verdict says which of the two it speaks about. An INVARIANT is a
prohibition or condition whose violation makes the work unsafe (the prose
sense; an entry of `policy/invariants.json` is a path-scoped machine contract
with an id, and a verdict resting on one names the id). The OBJECTIVE is the
field above. A verified repair of an invariant closes the round even when the
objective was not reached, and the objective is recorded as unmet instead of
the round being reported as a failure.

One limit is absolute: the acceptance contour's verdict is not substitutable.
A gate that answers BLOCK is BLOCK whatever the repair; the repair is recorded
beside that verdict, never in place of it.

### A bounded process names the budget it exhausted

A process with a declared bound names WHICH bound ended it and whether it
converged or ran out of budget. "Red" alone does not separate a defect from an
exhausted budget, and the two call for opposite next moves. The step that owns
the bound prints its exhaustion; the reader never infers it from silence.

### The join is named: how many passes must accept

When acceptance needs several independent passes, write the join with its count
— ALL, ANY, a QUORUM of N of M, or FIRST-to-pass with the condition that made
it win (a quorum over all branches equals ALL; a quorum of one equals ANY).

**The risk class sets the floor.** A window may raise the count, never lower
it: MEDIUM and HIGH_RISK take ANY of one valid artifact; CRITICAL takes ALL of
two mutually independent artifacts. The gate enforces the floor; quorum and
first-to-pass have no executor, and writing one is not a claim that it was
checked.

### Publication is proved by reading the target

`git push`, then `git ls-remote <remote> refs/heads/<branch>` compared with the
local tip; the push's success line is not the proof. A public claim is about an
external carrier and is measured when it is written.

A receipt states a state already true when it was written, so writing follows
settling: a delivery certificate follows the contour it certifies, a tip SHA is
certified against the state that was measured. A receipt written too early does
not become true later, and the interval between the two is how a moved tip
enters a green report.

## Commit message format

The single normative carrier of the commit standard; it applies from the moment
it lands, and history is not rewritten. Subject: `<prefix>: <summary>`.

- Prefixes: `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `chore`, `build`,
  `ci`, `style`, `revert`, plus `merge` (window and task merges; the summary
  names the window), `handoff` (the reporting layer: a post-merge handoff and a
  snapshot reservation) and `skill(<name>)` (an edit of a skill).
- Summary: the change, not the act of committing; a file name only when the
  prefix does not carry it. Imperative mood.
- Length: 50 characters where possible, hard cap 72; the rest moves to the body.

Body — absent by default, added only for what the diff does not say: data
migrations and schema changes; breaking changes (`BREAKING CHANGE:` line);
provenance (dual-pass verdicts, gate verdicts, attribution of foreign commits,
merge SHAs, branch names, human directives), which moves to the body and is
never dropped to shorten the message. Wrapped at 72, bullets with `-`. Emoji and
AI-attribution trailers are not used.

## Handoff commit check

The handoff commit is post-acceptance protocol: the gate ran on the merge
window before the merge, and nothing gates the handoff commit itself. After
every handoff commit, check the range with the ordinary governance gate:

    python -m risk_engine.governance_check HEAD HEAD~1

A handoff commit touches only the reporting carriers (`state.md`,
`changelog.md`, `rules.md`), so the gate classifies it as `ROUTINE` or `MEDIUM`
and prints `ALLOWED` when no invariant is triggered. A `BLOCKED` verdict or a
`CRITICAL` class means the commit carries something outside the reporting
layer: sort it out with the human (move the change through its own branch and
acceptance, or record the decision that legitimises it). It is diagnostic: it
neither runs automatically nor gates the accepted merge.

## Journal rotation

The changelog is a corpus: the active volume `docs/handoff/changelog.md`, to
which only new entries are added, and closed volumes in `docs/handoff/history/`,
never edited, named `changelog-<oldest entry date>--<cutoff date>.md`.

Rotation runs in the post-merge handoff commit of the target tree when the
active volume exceeds 2500 lines or 256 KB. The former volume is copied
byte-for-byte into history (hash re-verified after the copy; a mismatch rolls
back), a new active volume is written with a migration entry naming every
closed volume on its own line with its SHA-256, and older entries live only in
history. A volume line must name its actual hash, so replacing one byte after
migration reddens the run; returning an old entry to the active volume is
caught by the non-intersection invariant.

Refusals leave the tree untouched: an existing target name (closed volumes are
immutable), no dated headings, half-input or non-calendar dates, a modified
closed volume, a BOM or non-UTF-8 active volume, a linked worktree, a mid-flight
change of the active volume. A crashed run is resumable (a found copy equal to
the journal bytes is completed; the journal rewrite is atomic). Before the first
rotation the history directory holds only `.gitkeep`.

## Journal entry template

```
## [date] version X.Y, task N — <in brief>

**Done**
- file:line — what was done

**Deviations**
- none / <a divergence from the requirement>

**Not done from the task**
- none / <item> — reason

**Affected invariants**
- <id> — how affected

**Data schema**
- was N → became N+1; migration; backup  (or: not affected)

**Closed lists of the project**
- new configuration keys / new external contract points — none / <list>

**Ownership and state**
- created / changed by this task — <list>
- changed before it and not by its work — none / <list>
- will reach a clean clone — <exactly what: commit, index, working material outside the product>

**What was not verified**
- <item>

**Questions for review**
- none / <question>
```

The line for every closed list of the project is mandatory: its absence means
not "nothing to say" but an unfilled report. "Ownership and state" answers what
session memory cannot: where the task's work ends and someone else's begins.
The three lines answer three questions: one's own files from `git status`;
foreign edits from comparison with the entry state; the clone's composition
from the index (`git diff --cached --name-only`), because a run in the working
tree sees things the clone will not.

## Strict rules

- A deviation is recorded, not smoothed over. Skipping a step is a deviation.
- "Done" is a `file:line` reference. Without one, the item is unverified.
- "Not done from the task" and "Deviations" are mandatory even when empty: an
  empty section says "checked, nothing to say"; a missing one "did not look".
- A divergence between code and spec is recorded in the journal and the
  snapshot, not eliminated by quietly fitting one side to the other.
- A finding left only in working output does not exist for the next session:
  open items are carried into the snapshot.
- A green result is presented with the state it was obtained on, named in
  "Ownership and state".

## Evidence before wording in decision records

In an ADR that rests on measurements the order is fixed: measurement and its
source, then the wording, then the delta check, then a coherence check of the
whole document. A numeral does not enter a normative text before a reproducible
carrier of its measurement exists.

- **A measurement is named before it is stated.** The carrier is a live probe's
  command and output, a code constant, a cell comparing a value against a live
  file, or a journal entry recording the number. "Measured in this window"
  without a carrier is working output, and working output does not exist for
  the next session.
- **The delta is checked on the changed lines**, then the whole document for
  coherence separately: a corrected paragraph can contradict its neighbour,
  and a delta-only check cannot see it.

A superseded statement is corrected by the layer that can carry the correction.
An append-only volume is never marked retroactively: the newest entry is the
current reading.

## What goes into review

Not full diffs and test output. Into review: `state.md` in full; new entries of
`changelog.md` since the last review; the rulebook, if changed; code fragments
only on request. The author's report is not given to the reviewer in advance:
they form their remarks independently and compare them afterwards.

## Endorsement of the append-only volume

Append-only means three declared things:

1. **An exception is only a rotation.** Text moves out only when rotation
   closes the volume: the migration record names every closed volume with its
   SHA-256, and that record IS the endorsement.
2. **A removal is named in the same volume.** A window that moves, merges or
   renames an entry writes it into its own entry: what left, by which commit,
   where the text now lives.
3. **The corpus is the union, and only a total absence is a loss.** An entry is
   lost when its text is in no volume. The machine reads this within named
   limits: a removal landing as the committed result of a merge is invisible to
   a diff scan. The remaining class is guarded by the rule, not the machine: an
   edit never touches a foreign block.

## Editing the reporting carriers is one atomic operation

Both carriers are rewritten whole by every closing window, so an edit sitting
in the working tree while a neighbour closes its window disappears without a
trace, and no guard sees it. The form, one action in the target tree:

1. Verify both carriers still match `HEAD`:
   `git diff --quiet HEAD -- docs/handoff/state.md docs/handoff/changelog.md`
   (a non-zero exit means a neighbour wrote since your read: re-read, do not
   merge blind).
2. Rewrite `docs/handoff/state.md` whole and prepend the entry to
   `docs/handoff/changelog.md`, each carrier keeping its own line endings
   (see `docs/guides/eol-canon.md`).
3. Stage and commit both in one commit that touches only the reporting layer:
   `git add docs/handoff/state.md docs/handoff/changelog.md` and
   `git commit -m "handoff: <window>"`.

Forbidden, because each opened the class: writing a carrier from a version read
earlier in the session; staging and committing as two commands; `amend`.

The check in step 1 is the machine part; the rest is a working rule addressed
to the window. A window writing by hand still passes the guard, and its loss is
found only in the tally afterwards.
