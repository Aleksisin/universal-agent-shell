---
name: skill-md-hygiene
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Keep SKILL.md under its size limit: measure in characters, move reference sections verbatim into references/, keep an index, verify EOL and bundle size. Use when a SKILL.md edit is rejected for size or a skill grows past ~20k characters."
---

# Skill size hygiene (SKILL.md <-> references/)

A skill that grows every session hits the edit limit: an edit tool rejects the change WHOLE, a batch rolls back, and the
lesson is lost silently. The limit is counted in CHARACTERS. Order: measure -> move reference sections VERBATIM into
`references/` -> keep the working procedure and a map in SKILL.md -> verify.

## Procedure

1. **Measure in characters, not bytes.** `len(io.open(path, encoding='utf-8').read())`. `wc -c` overcounts on non-ASCII
   text and makes a skill look over the limit when it still has headroom, provoking an unnecessary move. If an edit was
   already rejected, the only right number is the one NAMED IN THE REJECTION: do not convert it to bytes, or the move is
   triggered by a number from another scale. First count `len(text)`.
2. **Back up the source before moving** (e.g. `SKILL.md.bak-split-<stamp>` in a temp directory). The move is verbatim:
   rewriting a section "in your own words" loses accumulated lessons along with style.
3. **What to move:** lookup tables, recipes, stack facts, long analysis inserts, incident/log breakdowns — material
   needed BY OCCASION. **What to keep:** step-by-step procedure, acceptance gates, standing operator preferences, step
   order. These must be read every run, not opened by link.
4. **Files by TOPIC, not by session:** group related sections into one file (`panel-and-observability.md`,
   `upstream-and-recon.md`); name is a topic noun. A file per incident or per date is a form failure: dozens appear and
   none is findable by meaning.
5. **Keep a pointer line in SKILL.md** for each new file, with one word about its content. `skill_view` lists files in
   `linked_files`, but the map is needed in the text or the next session will not know about them.
6. **Verify after moving:** every moved heading is found in its file; the sum of `SKILL.md + new references` is roughly
   the source plus added heading lines; `skill_view(name)` loads and lists the new files. Report only after.
7. Target SKILL.md size is **<= ~20k characters**. A section grown beyond a couple of screens is a move candidate. Check
   size on every skill edit, not only after a rejection.

## Reference index and completeness guard

An index is rebuilt from the files' OWN `# ` headings, so a new file in `references/` without a line in the index turns
the run red. `check` is the diagnosis; `index` rebuilds the index section from the files' own `# ` headings. Do not
hand-write such a line: the next rebuild overwrites it, and the discrepancy travels through other probes meanwhile.

- **The guard can attribute FOREIGN names to your skill:** a neighbor's full path
  `.claude/skills/<other-skill>/references/x.md` matches the `references/<file>.md` token, so "named but missing" starts
  listing other skills' paths instead of your losses. The class surfaces exactly when the FIRST file is added: an empty
  `references/` is skipped with "nothing to index" and the guard stays silent until enabled, so the symptom looks like
  "my file broke the index". Distinguish the source of a name: your own name comes from the verdict; check "ghosts"
  against real neighbor paths (`search_files` over `.claude/skills/`). This is a FALSE red, not a debt: a neighbor skill
  that references other skills' references by full path by design is not edited. If this guard is not part of the
  mandatory ritual (manual call only), a false red does not block commits but derails analysis if taken for a defect in
  your edit.
- **Whole-park sweep** (flat `.claude/skills`, shared library, every profile; unique skills counted by `realpath`). A
  large red batch is unreadable, so the sweep has a NAMED baseline of known gaps: known debt is not forgiven but must
  NOT GROW, while a new name or growth of old debt is red immediately. Healed and stale baseline rows are named
  separately so the baseline does not become a graveyard. A green run is proof for the measured moment only:
  completeness holds by a run, not a promise, since the guard reads disk and turns red on a new file and on a name left
  after a file was deleted.
- **A declared exception is not a debt, and a ghost is a discrepancy too.** The baseline has two sections: `skills`
  (debt: known, must not grow) and `declared` (declared outside the norm, with a reason) — vendor packs go in the second
  because a pack update overwrites their index, and they must not hang in the debt list forever. Only debt growth raises
  alarm; update keeps declarations.
- **A discrepancy has TWO sides, and the guard counts both:** a file without an index line, and a line without a file (a
  ghost — a name left after a rename). Both are fixed DIFFERENTLY: a file without a line mechanically (`index`), a line
  without a file only in prose — find the mention and point to the owner's file. Search by BARE name (`grep -n
  "<file>.md"` over the skill directory), not by backtick form: a mention may be written without backticks, and an edit
  keyed on the backtick form silently finds nothing while the guard keeps turning red. Sign you are on the wrong side:
  the local file exists and is named, yet the discrepancy remains.
- **Moving a reference: update mentions IN THE SAME edit.** Whoever moves a file is the only one who knows where it
  went; otherwise a ghost is born and the fix travels to another writer as a moving target. A mention in "path from
  skill root" form (`references/<file>.md`) reads as local; if the file moved to another skill, write the owner pointer:
  "in skill `<owner>`: `<file>`".

## EOL section: the canon norm holds by a run, not by writer habit

A canon may declare `* text=auto eol=lf` in `.gitattributes`, but that does not stop a writer from writing CRLF:
`skill_manage` writes CRLF, and the file stays CRLF in the working copy with LF in the index. A guard therefore prints a
line like `files with CRLF in working copy while LF in index: 1` and names the file.

- The `align` action fixes EOL across the whole park, including foreign files a neighbor is editing right now. For
  content it is a no-op, but the result is not yours. After `align` do not `git add -A` (you would carry foreign
  uncommitted work into your commit — commit only your paths by name), and report a red EOL norm in a FOREIGN file to
  its holder instead of fixing it: a live foreign edit restores CRLF and the fix loops.
- **EOL canon belongs to the PROJECT holding the skill directory, not to the skill library.** When the park is
  junctioned into a repository, a `skill_manage` write edits a file the PROJECT's guard measures: project hygiene turns
  red on a SKILL file, and the red reads as a branch defect, not a tool trace. After EVERY write to a skill inside a
  project, run the PROJECT's guard (hygiene / EOL canon), not only the skill-park guard, or a lesson saved at the end of
  a window reds an acceptance just closed.
- **A green run is valid only until the next WRITE.** A carrier edit made after the final run (lesson saved into a
  skill, template edit, manual doc edit) voids that run rather than extending it: it measured BEFORE the edit, and the
  verdict is issued about the edit. Symptom: review and gate return PASS, and the next run reds on a file not in the
  review range. Order: WRITE last, then run; if a write is needed after, rerun and announce a new tip rather than
  reusing the old green.

## Bundle limit is not the same as the SKILL.md limit

Besides the character limit of SKILL.md there is a second, independent limit: the skill BUNDLE sum — body plus
everything it pulls (reference files, scripts, templates) — capped by `MAX_SKILL_BUNDLE_BYTES`. Moving a large skill
into a canon can fail verification even when SKILL.md is in norm: a bundle with dozens of references grows faster than
the file. A green test suite is silent about this: the suite builds a SYNTHETIC canon with different limits, so the live
cap is checked on a clone with a real large skill.

- **Measure both values before moving.** The skill directory on disk is an overestimate (it may hold unreferenced files
  not in the bundle). The bundle is only the closed walk over links from `SKILL.md`: 73 directory files gave a bundle of
  68.
- **Raise a cap by MEASUREMENT, not convenience.** Before editing a constant, measure the LIVE maximum across the park:
  if it is far below the new cap, the raise does not remove the check, it moves it to the next large skill. A constant
  without measurement and a cell is an invisible threshold.
- **A new cap must be held by a CELL, and the cell is checked by MUTATION.** A synthetic canon sees only itself, so the
  cap does not turn red there and "the suite is green" proves nothing. A valid cell is built on a CLONE with a real
  large skill and must turn red on the old cap and green on the new one; a green cell without mutation is a declaration.

## Links inside the bundle: only forms that resolve

The bundle walk follows links and stops at an unresolvable one, so fix links BEFORE moving; the suite build does not
show this.

- **Count links with the check itself, not your regex.** The check token requires a file suffix and knows forms a hand
  template lacks: a regex over the whole skill counted ~139 "links" while the check saw 24-26. The gap sends you fixing
  non-existent discrepancies; run the tool and read its lines, and treat your count as a lower bound.
- **Inside a reference file a link resolves BOTH from the root AND next to the file.** So from `references/x.md` you
  cannot write `references/y.md` — it becomes `references/references/y.md` and is dead. Write short (`y.md`) inside a
  reference; write the full root-relative form from SKILL.md.
- **A link to a file of ANOTHER skill breaks the walk.** The walk follows its own bundle and does not find a foreign
  file; write such references in words, not as a token.
- **A file OUTSIDE the repository: form `~/AppData/Local/...`.** The check token does not match it (path does not
  resolve), so it is safe for prose but not checkable: use it where a HUMAN reads the address, and not inside a command
  that must execute.
- **A generic file name in backticks in prose is read as a link and turns red** (`fix.py`, `_patch.py`, a foreign
  `web/app.py` in a breakdown example). Write examples in words; keep backticks for names that really exist in this
  tree.

## Pitfalls

- **A limit that NEVER rejected an edit is invented, and compressing under it steals the window.** Symptom: repeated
  compressions and size recounts while the edit tool never once rejected. Order: (a) there was a rejection — take the
  number FROM THE REJECTION; (b) no rejection — compare size with the ~20k target and with neighbors, and if the file is
  in norm, drop the topic. Compressing under an imaginary threshold damages a live skill for no reason, and no size
  guard turns red on it.
- **A skill edit is rejected because of its OWNER, not its text.** Canonical skills living in `.claude/skills`
  (`skills.external_dirs`), pinned skills, and user-level skills are outside your zone: the edit tool refuses. Then put
  the lesson in the profile skill's `references/`, not in the refusal. Visible sign BEFORE trying: a canon line naming a
  shared-library junction; the refusal names the fix (an adopt command — a human decision, not autonomous).
- **A batch is indivisible not only across skills but inside ONE skill and one file.** A refusal by owner, overflow, or
  unmatched anchor rolls back ALL operations of the call, including those that would land in another file. Split calls:
  write references first (a new file needs no read), then risky edits in a separate call. For a batch of edits to one
  reference, check the anchor against a FRESH read: the refusal names the file and suggests nearby sections (leading
  indentation in a list matters).
- **An oversized SKILL.md blocks only ITSELF.** Writing to `references/` of the same skill works at any SKILL.md size:
  put the lesson into the existing topical file instead of waiting for a move. This is the workaround for step 5 —
  `references/` first, then (separately, once size is in norm) the pointer line. Before writing a lesson, check SKILL.md
  size in characters; if oversized, target `references/` directly.
- **An oversized SKILL.md is a dead end for the pointer (step 5).** The edit is rejected by size and no line can be
  added to such a file before moving: a new reference stays without a pointer line and is known only via `linked_files`
  in `skill_view`. Either put the pointer in a neighbor skill's text, or move first.
- **Direct-writing scripts bypass the edit-tool limit — the short exit.** A script that writes SKILL.md as a normal
  program can move a section to `references/` and rebuild the index where the edit tool already refuses. Order: diagnose
  -> print the PLAN (what moves, what stays) -> back up source -> write. Do not invent a manual move script: the
  existing tool already makes a backup, places the pointer, and adjusts EOL to the file's canon.
- **Rebuilding the index ADDS characters and can itself push the file over the limit** (measured: a file at 99,984 grew
  to 100,468 after `index`). Order is strict: **move first, then index**, and recount AFTER each step, not once at the
  start. `index` only heals "file without a line"; a ghost is prose.
- **Two tool runs can disagree on EOL, and that is not a defect.** One writer may leave LF where the canon wants CRLF,
  while another writes CRLF unconditionally. Two writers in one directory is a normal state; after any edit to a skill
  in a repository, run the PROJECT's EOL guard instead of guessing from one file.
- **The exit from the dead end is ONE edit that shrinks and places a pointer: replace a long section in the file with a
  short pointer line.** A new lesson goes to `references/` (a separate write, not blocked by SKILL.md size), and in the
  same call SKILL.md replaces the expanded text with a line like "<topic in detail> — `references/<file>.md`". That call
  SHRINKS the file and passes where adding a line is refused: both actions in one edit, or either the pointer will not
  land or the topic loses depth. Choose a section already fully and verbatim moved, and check by fresh read that it
  appears once.
- **Do not move always-on content.** Acceptance gate, mandatory step order, and standing operator preference stay in
  SKILL.md body: other skills reference them and work depends on them from the first run.
- **Trimming one section does not compress — it relocates text.** A file sitting at the limit looks fine section by
  section; shrinking the longest reduces a few percent and the next iteration writes a new wording, so the file stalls.
  If size is unchanged after two trims, the decision is wrong, not the number of trims: move WHOLE sections to
  `references/` and replace with a pointer line instead of rewriting them. Side sign: dozens of calls each shrinking by
  <5%.
- **In-place expansion can also shrink:** adding a line to an oversized SKILL.md is rejected whole, but REPLACING one
  section with its compressed form plus a new lesson is one edit that shrinks and passes. Count the FINAL size, not
  "added minus removed": a 20-line lesson added in place of 1.5 lines of prose leaves the file over the limit.
- **When assembling a file with a script, rebuild from a FRESH read, not from a string taken before the edit.** Section
  boundary indices computed on old text point wrong after a write: the file gets a tail glued to the head, or the body
  duplicated whole. Sign: the section counter is twice the expected count. Safer: re-read before assembling, or assemble
  in memory and write ONCE, then check that the number of `^## ` matches and all old headings survive.
- **After moving, check headings did not change level.** Replacing a section with a body of another level, or gluing,
  can turn `## X` into `# X`, breaking structure and pointers. Cheap check: exactly one `^# ` (H1 is the skill title
  only), the rest `^## `.
- **Section identifiers must also be DISTINCT.** Unique levels are not enough: a glue or misplaced insert gives two
  sections with the same number or name, each whole-looking alone; an edit then lands in the wrong one and an internal
  link points to the first. Count identifier frequencies, not only headings; a duplicate is always a sign of assembly
  from a stale read.
- **Do not spawn single-link files.** Before adding a file, search `references/` for an existing one on the topic and
  extend it: a skill with a dozen single-file topics stops being readable.
- **Target size in characters, park sweep in the units the guard reads.** Mixing scales gives two different answers to
  "who is oversized": for non-ASCII skills byte and character rankings disagree, and the "largest" by `wc -c` may be in
  norm. State the unit beside the number.
- **After adding a section to a live skill, check TWO sides: diff and item boundaries.** An anchor taken from the FIRST
  line of a long bullet breaks it: continuation lines stay without a head and read as foreign damage while file size is
  in norm and no size guard turns red. After writing: (a) `git diff -- <file>` shows additions and ZERO minus lines (a
  minus means more than your text was touched); (b) search for dangling continuations (an indented line right after a
  non-indented line that does not open a list item) is empty. Take a multi-line anchor WITH its continuations: inserting
  mid-rule is invisible to a line-count diff and found only by reading boundaries.

## Limits

- Size limits are enforced by the edit tool per skill; reference files are not subject to the SKILL.md character limit,
  but the bundle limit covers them.
- A green guard proves the measured property only; it does not prove the skill content is good or that a moved section
  kept its meaning.
- Character counts, EOL norms, and baseline debt all depend on the unit and the tool used; state both in a report.
