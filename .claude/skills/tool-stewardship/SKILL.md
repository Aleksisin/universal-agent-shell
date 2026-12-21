---
name: tool-stewardship
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Check the index before writing any new script or tool, prefer editing in place over copying, and document a tool the day it is built. Use before creating a tool, when an existing one overlaps, or when retiring a duplicate."
---

# Tool stewardship: index first, then code, always document

Derived from the `tool-stewardship` protocol (BootLoops skills, M. D. Schwartz /
Anthropic, PBC, 2026, https://github.com/BootLoops-ai/skills, CC BY 4.0), adapted.

The economics are one-sided. Searching an index costs minutes; rebuilding a tool costs
hours, and the rebuild is usually worse, because an existing tool carries fixes for
mistakes its author already met, while a fresh script carries none. A tool that survived
many tasks carries their corrections; new code carries only its author's foresight. The
same asymmetry decides that **editing beats forking**: a fork stops inheriting at the
moment of copying, and every later fix in the original has to be rediscovered in the
fork — usually after getting a wrong answer first.

## Before writing any code

1. **Search the index by CAPABILITY, not by name.** Search "fit a rate to a timestamped
   log", not the half-remembered name. Read past one-line descriptions: a near miss
   matters, because a near miss plus an edit is usually the right answer.
2. **Read the candidate's page in full.** The page says when the tool applies and what
   test its output must pass. "Check it by glancing at one output" is how a wrong tool
   earns trust.
3. **Run it on a trivial case with a known answer** before your own task. One minute,
   and it catches both a misread interface and your own damage to the tool.
4. **Walk the decision ladder in order:** as-is → edit or extend → wrap → write your
   own. Writing new code obliges you to state **in one written sentence** which existing
   tools were checked and why each does not fit. If you cannot write that sentence, you
   did not consult the index — return to step 1.

## When editing an existing tool

1. **Edit the UPSTREAM copy, in place.** Never a private copy in a working directory:
   the whole point is that the next user inherits the fix.
2. **Keep the interface or migrate every caller in the same change.** Find the call
   sites first. A changed output format with an unmigrated caller produces wrong numbers
   that still parse.
3. **Re-run known answers plus the case that motivated the edit.** Then add the
   motivating case to the tests — that is the input class the tests were missing.
4. **Log the change the same day:** date, what changed, why, and what a user of
   yesterday's version now sees differently. The log lives where the next person will
   look.

## When a new tool is justified

1. **Prove it on known answers first.** New code earns trust the same way a new tool
   does.
2. **Decide honestly whether it will outlive the task.** If yes: give it a name, move it
   into the canonical tree rather than leaving it next to the run that spawned it, write
   the four-question page, and add an index line — on the day it is built, because
   tomorrow you are inside the next task and the day after you no longer remember the
   premises.
3. **If it really is one-off — say so in a header comment.** Treat that verdict with
   suspicion: "one-off" usually means failure to imagine the next task.

## The four-question page

1. **What it does** — one paragraph.
2. **When to reach for it** — the symptom or task that leads here, AND the neighboring
   tool for the adjacent case, so the reader sees the boundary.
3. **What its output means** — units, conventions, and what FAILURE looks like as
   opposed to success. For a tool whose failure resembles success, say so in bold.
4. **What test the answer must pass before you believe it** — a known-answer case, a
   cross-check against an independent route, any acceptance criterion.

A tool missing any of the four is not finished, however well it works.

## Retiring duplicates

When two tools overlap, merge into the stronger one and port the cases only the weaker
could handle; the weaker one's tests are the porting checklist. Then delete the loser
and leave a one-line pointer at the old name and in the old index row ("superseded by X,
date"), because habits and references keep pointing at dead names for months. **Never
keep both "just in case"** — then every future reader re-litigates the choice, and some
choose wrong.

## Failure classes

- **Parallel half-tools.** Two sessions each write their own, each covering only its own
  failures; the output is two tools, differently incomplete, with non-overlapping bugs,
  and every next user discovers which one they crash on.
- **The vanishing script.** It solved the task and stayed nameless in a run directory. A
  month later the same task is solved again, slightly differently, with a new set of
  bugs, and the second author never learns the first version existed.
- **The drifting fork.** A copy "just to change one flag" stops inheriting; upstream
  fixes a correctness bug, the fork keeps it and silently returns a different answer,
  discovered by an accidental comparison.
- **The unregistered capability.** Built, tested, even described in its own directory —
  but with no index line. Searching agents conclude the capability does not exist and
  build it again. **The entire loss comes from one missing line.** For skills, that
  means the skill table in the canonical README and its distribution-policy table: a
  skill in neither is not found next time.
- **A page for the author.** The document explains how the tool works inside and says
  nothing about when to reach for it or what the output means. The next agent reads it
  and writes their own anyway.
- **An unlogged update.** Behavior changed, nothing recorded. The next user's results
  shift, and a fix cannot be told from a regression — trust is lost by the tool, not by
  the change.
- **Silent caller breakage.** An edit changes the output format, an unmigrated caller
  parses the old one and gets wrong numbers that parse fine. Nothing crashes. Wrong
  numbers travel.
- **The shadow fork.** A modified copy quietly becomes the one actually run, while the
  index points at the original. Every documented property is now a property of a
  different file.
- **Documentation from memory.** The page is written a week later from a recollection of
  the intent. The one premise that mattered — an input convention, a case the tool must
  never be fed — is exactly what the author no longer remembers.
- **The unburied duplicate.** A superseded tool is not retired. Someone finds it in the
  index, applies it, and gets the answer the replacement was built to eliminate.

## Platform measurements (apply literally)

- **A file-editing tool that writes by replacement can silently break links.** On a
  Windows host, edits may leave CRLF despite an announced `* text=auto eol=lf`. After
  editing, verify the consumer's link/reparse attribute and byte equality of the file
  with the canonical copy, not `os.path.exists`.
- **`write_text()` on Windows writes CRLF.** Prepare the body in LF before writing to
  the canonical tree; `git ls-files --eol` on the file must show `i/lf w/lf`.
- **"Skill created" is not "skill available".** A promotion tool can print a WARN about
  a failed link and still exit 0. Report the number of consumers reached, not the
  script's success.
- **Some skills have a policy exception and it is in the list.** Measuring everything
  with one ruler ("every skill has M consumers") produces an imaginary violation and
  extra links created by your own hand. A skill absent from the policy table is not
  "missing" — it is unlabeled policy.
- **A foreign SKILL.md transfers as a METHOD, not as a file.** A copy drags foreign
  contracts and conflicts with local rules; take the techniques, write your own skill,
  and attribute the source.

## Verification

- [ ] Index walked by capability; the nearest page read in full.
- [ ] One sentence written on why no existing tool or edit fits — or the ladder stopped
  before "write my own".
- [ ] Change logged with date and what a user of the old version sees differently.
- [ ] Four-question page written or updated; output meaning still matches.
- [ ] Index line added or updated.
- [ ] Known-answer test exists and passed; the motivating case was added.
- [ ] All callers of a changed interface were migrated.
- [ ] Overlapping tools merged; superseded names carry pointers.
- [ ] Nothing left in the working directory that can accumulate.
