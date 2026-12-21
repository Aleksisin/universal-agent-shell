---
name: shared-skill-fanout
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Fan out promoted skills to every consumer and verify each link: canon vs copy parity, junction vs real directory, one policy table. Use when promoting a skill to a shared library, fixing missing or extra links, or auditing that every consumer actually sees a skill."
---

# Fan-out of a shared skill to consumers

Class of task: there is a CANON library of skills (one writable repository) and several consumers (runtimes, profiles,
projects) connected to it by links. The job is to turn a proven lesson into a skill and make sure it actually reaches
every consumer.

Boundaries: what to write into a lesson belongs elsewhere; provenance of third-party skills and the install registry
belong to a separate provenance skill. This skill covers promotion mechanics, fan-out, and verification.

Invariant: "the skill was created" is not "the skill is available". A promoter reading the canon in place sees a working
skill where some consumers do not see it at all.

## Take the skill's home from tool output, not from a guessed root

- Get the skill directory from the tool's own output (`skill_dir` / `_source_path` in `skill_view`), not by assembling a
  path from the canon root. Canon and consumer are physically different directories, and a skill can exist at a consumer
  WITHOUT a canonical copy: a path built by analogy fails with `FileNotFoundError`, and a similar path under another
  root describes a different file, so the edit "succeeds" and reaches nowhere.
- Before editing, compare `skill_dir` with the policy consumer list. A REAL directory at a consumer (not a link) is a
  skill the canon does not know: a discrepancy to report, not a file to edit blindly.
- When copies diverge, edit the one whose policy you just read.
- Date a foreign writer in the canon: compare `stat -c '%y'` with `git log --date=format:'%H:%M'` for your commits, and
  search the file's text for YOUR markers first. A fresh mtime on a file you did not touch is a neighbor who wrote AFTER
  you; their text is primary, and rewriting the same rule creates a second copy that the next session reads as
  independent confirmation. If `search_files` finds your lesson phrase, report it and do not append.

## Order of work

1. **Skill body comes from the full lesson text.** A promote command writes a SKELETON; move the rule in full and
   compare by diff with the lesson. A skill with a heading and a stub looks real but answers no future question. State
   any promotion deviation (what was not moved, scope of the target, `confidence`) in the lesson itself. Prepare the
   body in LF BEFORE writing to the canon: a Windows-host edit leaves CRLF, the file looks fine, and the first `git
   checkout` rewrites it. Verify after promotion: `git ls-files --eol` gives `i/lf w/lf`. Before writing, run two
   machine checks on the body: `\r\n` count is 0, and scan for characters outside the expected alphabets (generation
   inserts foreign-script fragments and truncated words mid-sentence, and reports do not show them because file size
   does not change).
2. **Registry in the same commit.** Add the row to the canon's skill table in the same commit as the body: a skill
   missing from the registry is not found next time.
3. **Promote with the canon's tool, not by hand.** The tool writes the body, creates links for the repo's consumer list,
   and checks EACH by reading `SKILL.md`, printing a count such as `consumers K, missing 0`. A link points to the skill
   directory, not to the parent category or the repo root. Manual `cmd /c mklink /J "<consumer>/<category>/<name>"
   "<canon>/skills/<name>"` (no admin rights needed on Windows) only for a consumer missing from the list. One consumer
   = one root = ONE category: a second category in the same root violates policy the same way a second copy does.
4. **Verify each link by the reparse-point attribute, not by existence.** A real directory with the same name passes
   `os.path.exists` and SHADOWS the canon, so the consumer silently reads a stale copy:

   ```python
   import os
   FLAG = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT
   def linked(path):
       return os.path.exists(path) and bool(
           getattr(os.lstat(path), "st_file_attributes", 0) & FLAG)
   ```

Once the link returns byte-identical content, REMOVE the previous real copy in the same root; a real directory left
beside the link is the shadow copy that makes the consumer read stale text. Compare bytes (`SKILL.md` of canon ==
`SKILL.md` via link), not "it opens", so removing the copy does not destroy the only body. Direction of comparison
decides the copy's fate: remove a real directory ONLY when it is byte-identical to the canon. A copy that DIFFERS (has
lines the canon lacks) must not be removed: `mklink /J` would destroy unique content rather than duplicate a link. Merge
into the canon first, replace with a link only after. Length is a quick first filter: a copy LARGER than the canon is
not a subset. Count unique lines in BOTH directions, not only in the copy. A copy that is a strict superset of the canon
means the merge is pure addition, but the canon may also have lines the copy lacks (a neighbor's live uncommitted edit),
and the merge must keep them. Classify a canon line missing from the copy as LOSS or OLDER REVISION: a byte diff does
not distinguish them (same line count). Meaning preserved and extended in the copy is an older revision and may be
dropped by merging copy -> canon; knowledge absent from the copy must be kept. Read meaning, not counts. Order: count
canon lines absent from the copy -> merge the copy's section into the canon BYTES in LF -> verify textual equality apart
from endings -> then `rmdir /s /q` the copy and `mklink /J`. Re-check the reparse bit after replacement. "Missing
junctions" in a parity summary is not proof of absence: a real directory passes an existence check and is reported as a
missing link while the consumer reads it as a stale shadow. Read the reparse attribute before creating any link.
5. **Report a number of consumers, not script success**: format `<K> skills x <M> consumers, missing fan-out: 0`. A
   script that prints WARN about a failed link and exits 0 created nothing.
6. **Fix fan-out retroactively across the whole canon.** A fan-out bug fixed today leaves every skill promoted BEFORE
   the fix under-delivered. Sweep all canon skills, not only the new one.
7. **Consumer list is repo data and there is ONE list for both fan-out and verification** (a README table or
   `consumers.json`), so a sweep is reproducible and adding a profile is a one-place edit. Two sources of truth diverge
   silently: a fan-out tool walking live directories delivers to a consumer policy does not know, while the checker
   lists candidates from the stale list, and the extra link appears in neither "extra" nor "missing". Both summaries
   stay "true" and name DIFFERENT sets; in the report state which set a number refers to. A new profile is a policy edit
   (a normal consumer or an explicit exception), not a side effect of a walk; the edit is applied retroactively per item
   6. A single source of truth need not be a handwritten list: it can be a walk of a live directory if the fan-out tool
   uses the SAME walk. The exception for an operator-only skill stays a list: it is a RULE, not a fact about the tree.
   The source of truth must also feed what the tool SAYS about itself, not only what it does: a hardcoded policy line
   ("5 consumers, three profiles") next to six live ones is silently contradictory. Compute counts and names from the
   same function as the walk, and re-read the whole policy output after the change. After changing the policy source,
   the self-test must stay green; red in cells with an injected policy is a regression of the edit, not a property of
   the harness.
8. **Some skills are a policy EXCEPTION, and that is in the list.** An operator-only skill lives with operator consumers
   and is not fanned out to decision workers; that is a rule, not a shortfall. Measuring all skills by one bar is the
   same class as two readers of one count: a false violation and extra links made by your own hand. Verify with the
   tool's own check command from the tool's home (policy table, plus self-test cells with INJECTED policy; a cell
   reading live policy for a synthetic set judges the harness, not the mechanics, and turns red legitimately). A
   promotion summary count K (skills in canon) grew by one: the skill entered both the canon and the policy table. A
   skill absent from the table is not a shortfall but unlabeled policy. Fanning out "all skills" to a new consumer by
   default is an error, caught by the check, not the eye: an exception skill appears as an extra link and does not show
   in coverage at all. Remove an extra link with `rmdir` (a junction needs no `/s`), then the check must return "fact
   matches policy".

## Verification

- The fan-out check prints `<K> skills x <M> consumers, missing fan-out: 0`; every link answers `linked(...) == True`; a
  ported tool returns `rc=0` with a non-empty base on a FOREIGN tree. "The file is there" is not proof.
- Promotion is proven when FOUR measurements agree: canon and source are byte-identical; `git ls-files --eol` gives
  `i/lf w/lf`; the link in every root serves the same bytes; a full check prints "fact matches policy" and no
  out-of-policy duplicates remain.
- These four prove the FILE arrived, not that the skill WORKS. If the value is behavioral (protocol, discipline, order
  of work), promotion is not closed until a fitness probe is run: a live executor gets OUR task with the protocol's
  decision points and is graded on named fields. Matching bytes for a protocol the executor ignores is "skill
  AVAILABLE", not "skill FOLLOWED"; report these two claims separately.

### Fitness probe for an imported method

- Take the executor LIVE at run time, not from a pinned report.
- Put OUR task in the prompt with one decision point per rule that must fire, not a retelling of the protocol.
- Require line-by-line answers, one field per line (fields read by a judge, not an eye); include NEGATIVE cells too
  (e.g. "proposed expanding hardware", "suppressed a red by explaining it"), or "follows" is indistinguishable from
  "repeated the wording".
- Force the format in the task text: if a machine schema is rejected by the validator, rerun ONCE without the schema,
  moving fields into text; that is not a loop.
- Report the verdict beside the novelty verdict.
- The probe MUST end with a recorded verdict; `status: unknown` is a THIRD state, not a pass. A unit whose owner exited
  before recording a terminal status returns `unknown` and is printed NEXT to a sibling's verdict, reading like "results
  exist". Never fill `unknown` from a neighbor, a guess, or a reread of its log: the transcript is incomplete by
  construction and the lost part is the terminal block. Close the gate per unit: report units with a recorded verdict
  and `unknown` separately; half a batch is not a closed gate.
- Rerun `unknown` narrowly with a mandatory full field set ("could not measure, say so in the field, but fill all"). A
  unit allowed to answer only on success is silent exactly where the outcome matters most. Give the pilot a hard stop
  ("hangs longer than N minutes, abort and record").

## Portability: the tool must run in a FOREIGN project

A technique promoted with its script earns the word "portable" only after a live run in a second repository with a real
result (its base, its findings), not by a key existing or `--help` working.

- **Tool home and target root are DIFFERENT roots.** A tool's own dependency (rule pack, config, helper module) resolves
  RELATIVE TO THE TOOL FILE; the tree under analysis comes from `--root`/`--target`. One root for both works at home and
  fails in every foreign project.
- **A missing dependency is a NAMED failure** (path and reason in the text), not a bare non-zero code: a one-line
  diagnostic reads as "no findings", so a silent failure enters the report as a clean result.
- **One cell per half of the fork**: dependency loads from the tool home; a foreign root without the dependency gives a
  named failure. An uncovered fork is collapsed back into one root by the next refactor.
- **Re-measure a decision made by measurement in the foreign project** before shipping it there: the same share confirms
  the verdict mode, a different one reopens it. Put both numbers in the report.
- **"Portable" names WHAT transfers**, not only that a measurement passed. A foreign project may lack a whole class of
  carriers (a state snapshot rewritten as a whole), so only part transfers (base from the `HEAD` blob, content check).
  List both what reproduces and what the target lacks.
- **`--force` at promotion is a debt paid by hits, not prose.** An entry promoted while `uses` is below the home
  requirement carries that gap in frontmatter; each later search hit rewrites `uses` and `confidence` to what the home
  now requires. Re-read the field before replacing: a hit may already have raised `confidence`, and a silent miss on the
  anchor leaves the old value. Verify the replacement, do not assume it.

## Moving a skill body into a foreign canon: links resolve from the canon root

A skill written in its own home (links resolve NEXT TO the file) breaks silently in a canon that has a link check
resolving tokens from the repo root.

1. **Measure discrepancies with the canon's own check, not your own regex.** The tool reads only tokens with a file
   suffix (`.md`, `.py`, `.json`) as links, so `tools/list`, `/agent/events`, `$LOCALAPPDATA/Temp` are not links though
   in backticks. A hand count by "backtick + slash" overcounts by a factor of seven and misdirects the decision. Take
   the number from the check's output (exit code and `[N] path:line - ...` lines).
2. **Classify by the check's own verdict, not your table.** Its text already offers recipes: "would resolve with
   subsystem prefix: `<path>`" means add the root prefix; "name not in tree at all" means the file lives OUTSIDE the
   repository. Different branches need different edits.
3. **A path valid inside a subsystem is a transfer defect, not nitpicking.** `tests/test_x.py` instead of
   `DiagnosticPipeline/tests/test_x.py` turns red in a foreign canon. A double `references/`
   (`references/references/<file>`) is the same class: a link from a reference file resolves next to the file and from
   the root, not from the `references/` directory.
4. **A link to a file of ANOTHER skill or OUTSIDE the repo is prose, not a token.** A name with an extension is read as
   a link and turns red because no such file is in the tree; a disclaimer "this is an example" does not stop it. The
   "allowed to be absent" list is not this tool: it is for a file IN the repo but not in the tree (gitignored). Name an
   external artifact by kind, without an extension. Fix by CLASS, not by name: any `name.py` / `name.md` in backticks
   becomes a token, including names in command examples (`python _patch.py`). Remove the kind: write the name in prose
   without an extension (or without backticks) and rerun the check until zero; each round exposes the next name. A
   plausible ADDRESS written into a skill body (`~/.../dir`) is not a fact about the tree: an ephemeral directory has no
   permanent address, and such a line is false from the moment it is written. Do not write an address you cannot confirm
   on a live tree. A token may ALREADY be a backtick span inside prose: the check reads inline spans and skips fenced
   blocks. Fix the substring without backticks and do not touch fences; a command shown from another root is described
   with `<script>` and the real path named in prose.

### A link to a NEIGHBOR file in the skill: carriers are committed BEFORE the link

A canon with a link check builds its resolvability index from the COMMIT composition (`tracked_files(rev="HEAD")`) while
reading the corpus from the WORKING tree. A file staged but not committed does not exist for the check, so the link
turns red (`does not resolve to a file`) even though the file is on disk and `git ls-files` shows it in the index.

Order of delivery is TWO commits, by construction:

1. commit 1: the carriers themselves (`references/<topic>.md`), no mentions;
2. commit 2: the file that LINKS to them (`SKILL.md`, map/index), with the index rebuilt.

One commit "file + link" is impossible by construction: the check always looks at HEAD composition. The same order
applies to derived documents rebuilt from a carrier: carrier first, derivative second.

Useful pre-edit pairs: `git ls-files --eol <carrier>` (EOL canon; write bytes, because `write_text()` on Windows gives
CRLF and breaks `eol=lf`), and the reference-index check (`check`) plus its rebuild (`index`) — the generator also
updates stale headings of NEIGHBOR entries; a handwritten edit leaves a stale name beside it.

## Limits

- A green ritual is not "clean in your files": a summary deciding which files are "yours" by branch merge-base can
  report your own discrepancies as foreign and stay green. Verify your carriers by name from the check's output.
- These four measurements prove delivery of bytes, not behavior.
- Parity checking compares content; a presence-only checker misses one-directional drift after the first edit. Run a
  content parity check (canon vs consumer) and read its MACHINE verdict line, not its prose. Absence of a copy is
  UNMEASURED, not "matches".
