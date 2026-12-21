---
name: shared-carrier-edit-safety
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Safe edits to a shared file edited by several agents or sessions: base edits on the HEAD blob, verify by content diff, read EOL canon first, commit only named paths. Use when editing shared state, changelog, rules, or any multi-writer file, or when a concurrent commit wiped your uncommitted edit."
---

# Safe editing of a shared carrier

A shared carrier is any file that more than one agent, role, or session edits: a state snapshot, changelog, rules file,
registry, or shared skill. It breaks not through carelessness but through method: taking the working copy as the edit
base and a line-based `git diff` as the check. Both habits silently drop other writers' lines.

Use this skill when you edit a shared carrier, when another commit wiped your uncommitted work, when a one-line edit
drags neighboring lines with it, or when you must decide whether a probe can be promoted to a blocking verdict.

## Rule 1: edit base is the `HEAD` blob, not the working copy

The working copy of a shared file is `HEAD` + other writers' live uncommitted edits + your slice. An edit built from the
working copy drops those foreign lines, and they are found neither in history nor in the tree nor in tests.

- Build the patch or new version from `git show HEAD:<path>`. Read the working copy only to see what foreign text is
  already there.
- Do not reconstruct another writer's live line from guesswork; that writes text into a shared file under someone else's
  name. Declare the gap and ask the author instead.
- Restore lost text with a NEW commit that names the class. `amend` and `revert` are forbidden on shared carriers.
- Keep the edit window short: read, change, verify, commit as one action. An uncommitted edit to a shared carrier is a
  bet against the next commit.

## Rule 2: verify by content diff, not line diff

On a file rewritten as a whole, a line-based `git diff` reports a deletion for every line whose ending shifted, so a
real loss drowns in EOL noise.

```
normalize both versions ("\r\n" -> "\n"), split into lines,
run difflib.unified_diff, read ONLY the minus side:
  every minus line you did not write is a foreign loss;
  an empty minus side proves the foreign committed block is intact.
```

A content diff answers "what did I drop"; a line diff answers "how many lines changed byte-wise". On a shared carrier
these are different questions.

## Rule 3: read the path's EOL canon before editing

`git ls-files --eol <path>` reports both sides. `i/-text` means the path is declared non-text: `autocrlf` does not
normalize it, so ending changes reach the commit as-is and the blob can carry a mixed layer for days. `core.autocrlf` is
often enabled in the system Git config on Windows, so working-copy EOL depends on who touched the file last: a tool
writes LF, `git checkout` under `autocrlf` rewrites the same path to CRLF.

- Fix the class by declaration, not discipline: `.gitattributes` with `*.md text eol=lf` overrides `autocrlf`; `git
  ls-files --eol` then answers `i/lf w/lf attr/text eol=lf`. Declare scope explicitly; extending to code and other paths
  is a separate decision, not a silent `* text=auto`.
- Order of work: read canon with `git check-attr text eol -- <path>`, keep raw working bytes, compare index with `HEAD`,
  then compare working copy with index after normalizing only declared endings. If only endings differ and the path is
  declared, rewrite working bytes in place; do not `rm` or `checkout`. Confirm the normalized hash is unchanged and the
  index is intact.
- If content differs too, preserve it separately: normalization is not license to replace someone's edit with the blob.
- Align to the MACHINE canon, not taste. A path without an `eol` attribute under `autocrlf=true` has CRLF as its working
  form; forcing LF creates a permanent phantom `M` (hash equals HEAD, text diff empty, status dirty). Align to the
  machine form or declare the path.
- A batch of files declared `eol=lf` whose working copies are CRLF is fixed in one pass without `checkout`:
  `read_bytes()` -> replace `\r\n` with `\n` -> `write_bytes()`, then `git add` by name. The filter normalizes at index
  time, so only content reaches the commit.
- Proof that foreign lines survived: compare NORMALIZED content of edited files against a saved backup; equality apart
  from targeted replacements settles it.

## Rule 4: probes over a shared carrier are advisory

A probe that compares the edited file with the `HEAD` blob by content and names lines with no exact or similar twin is
useful, but keep it advisory:

- Measured thresholds, not guesses. Similarity threshold separates rewording from loss (same-format records score up to
  ~0.81; live rewordings from ~0.86, so ~0.85). A length threshold is mandatory: markup and header lines are noise.
- Speed is part of the price. Naive O(n*m) over thousands of lines takes minutes; bucket by line edge and use `difflib`
  upper bounds (`real_quick_ratio`, `quick_ratio`) before `ratio` to get milliseconds.
- A rule you cannot run guards nothing. Leave the probe advisory and do not enable `--strict`: legitimate rewrites,
  errata, and intentional removals look identical to losses and would block honest commits. Revisit only with a
  mechanism that distinguishes intentional removal from loss.
- Naming a removal in the commit message does NOT clear the finding: the probe compares the diff, not the message. The
  owner of the removal states it in the report and does not expect silence from the probe.

## Rule 5: measure the class with the real tool and check the base

- Import the rule from the production tool; do not copy it, or you measure something else.
- Print the base first (how many pairs lost lines at all) and refuse on an empty base: "zero findings" there means
  "nothing to measure", not "no noise".
- Batch tool answers do not name your query. `git cat-file --batch` returns the resolved blob sha, not `<rev>:<path>`;
  request and response correlate only by order, and keying by query yields a silent false zero.
- Validate by reproducing a known result: the tool must give the same number as the previous calculation.
- Check the number together with its breakdown: verify commit x path pairs and line literals from structured output, not
  from a retelling. A retelling drops cells silently.

## Rule 6: check for a parallel writer before editing

Other sessions edit the same carrier, and their edits are invisible to git when the file lives outside the repository.

- Cheap pre-check: `ls -lat --time-style=+%m-%d_%H:%M:%S <dir> | head`. A fresh mtime on a file you did not touch
  signals a live writer: read the target region in full and name the neighbor in your report.
- In a repository, re-read the target region before editing (do not trust a read from the start of the session) and
  check `git status --short -- <path>` for foreign uncommitted edits.
- A patch-tool anchor miss ("could not find a match") on a shared carrier means the file moved ahead: re-read and
  re-anchor. Never rewrite the whole file from a stale read; that does not fail, it silently deletes.
- After editing, re-read your region and the neighbor region and confirm both survive (for scripts, also `py_compile`).

## Rule 7: one pass per file, verify by markers

A script that builds edits from the `HEAD` blob and re-reads that blob on a second run overwrites the first run's edit.

- Apply all edits to ONE file in ONE pass over ONE read: read, apply all anchors, write. Never one run per finding.
- Until edits are committed, the source of subsequent edits is the WORKING COPY, not the blob. The blob stays the base
  for the first edit on a clean copy and for content verification (Rule 2).
- After writing, `grep` for a marker of EACH edit, not only the last.
- Also verify the old wording is gone: `grep -c '<old phrase>'` must be 0, or two contradicting rules live side by side.
- Many edits across files: group by FILE, not by finding.
- Byte-level edits of CRLF files: `read_bytes()`, decode, replace, encode with explicit endings, `write_bytes()`. A text
  tool on a CRLF file can produce `\r\r\n` (249 occurrences observed), which reads as an `IndentationError`. Check
  `b.count(b"\r\r\n") == 0` and look for U+FFFD after editing non-ASCII. Fix corruption with bytes, not a second patch.

## Rule 8: never take foreign work with `git add -A`

A commit snapshots the INDEX, and `git add -A` stages the whole tree including what a neighbor is writing right now.

- Stage only your own path by name: `git add -- <your file>`. Before commit, `git diff --cached --name-only` must match
  your ownership scope. A check that prints but does not stop is not a check: stop and re-stage on mismatch.
- Better: `git commit --only <path>` (list all your paths). The index is a shared resource; a neighbor can stage in the
  same second.
- Write the commit message to a file and use `git commit -F <file>`. Backticks inside `-m` are executed by the shell and
  can re-run a capture; give a native path to `-F` (`C:/...`), not an MSYS `/tmp/...` path.
- After commit, check COMPOSITION: `git show --name-only --format= HEAD` must equal your paths. Foreign names mean
  capture.
- If a capture already happened: do NOT `amend` and do NOT blindly `reset --soft`. First check the tip is yours (`git
  log -1 --format=%H %P %s`, `git show --stat`), back up your work to disk, then `git reset --soft HEAD~1`, `git restore
  --staged .`, and re-stage by name. A merge tip or foreign tip is restored first (`git merge --ff-only <sha>` while
  still reachable); verify lost merges byte-wise via `git show <sha>:<path>`.
- If the capture is already committed, leave it: verify the foreign text is in `HEAD`, name the capture in your report,
  and let the owner know.
- Before any push, re-measure `git rev-list --count @{u}..HEAD` and read `git log --oneline @{u}..HEAD`: the branch
  moves between your commits and a push publishes everything ahead of the upstream. Before claiming "not merged",
  measure with `git rev-list --left-right --count <remote>/<branch>...HEAD` and `git merge-base --is-ancestor <sha>
  <remote>/<branch>`.
- `index.lock` is often held by your own running commit hook: check the process cmdline before blaming a neighbor, and
  never delete a foreign lock.

## Rule 9: `git stash` is not a clean-tree check

Stash removes ALL tracked changes, yours and live neighbors', so the probe then measures a state nobody had.

- Get a clean state without touching the tree: `git show HEAD:<path>` against the working copy, or run in a separate
  `git clone --no-local`.
- Stash without `-u` leaves untracked files in place, so "cleaned" is a mix of states; staged files go with tracked
  ones.
- If you stashed, `git stash pop` immediately and verify `git status`.

## Rule 10: do not write over a file you never read

- Before writing, check existence (`Path.exists()`, `git cat-file -e HEAD:<path>`). Overwriting an unread file is
  deleting someone's work invisibly.
- A directory listing is a hypothesis, not a fact: search by content (`grep -rln`) and never truncate the list with
  `head` when it decides a write.
- Recovery is from the blob (`git show HEAD~1:<path>`), not `git checkout`; check `sha256` and name the class in a new
  commit.

## Rule 11: sealed carriers, normative records, and numbers that go stale

- Sealed carrier: if a protocol records its sha256, `grep -rn '<sha256|name>'` for seals, re-pin every seal in the same
  pass, and prove other sealed inputs did not change. If the file cannot change, change the consumer.
- Normative record (log, registry, methodology entry) is not rewritten: correct it with a NEW erratum entry that names
  what it corrects.
- A number your own edit will change (file size, line count, total) is not published as "current". Publish dated
  historical measurements with a revision plus the command to recompute.

## Rule 12: insertion edits must return the displaced heading

Inserting a section before heading `### M` by replacing the heading anchor eats the heading name; the body sticks to the
previous section and numbering gets a hole.

- An insertion edit returns the displaced heading as the last line of `new_string`: `<new section>\n\n<old heading>`.
  Ending at a body where a heading stood is a rename into nowhere.
- Check duplicate numbers machine-wise after every pass: `grep -oE '^#+ *§?[0-9]+[.][0-9]+[a-z]?[.]' <file> | sort |
  uniq -d`.
- Renumbering drags references: `grep -n '§<old>'` across the whole document and fix every mention.
- Symptom of the class: content present, name lost. A "text is still there" check skips it. When many edits are needed,
  rewrite the whole file from a fresh read once rather than patching piecemeal.

## Rule 13: verify what the tool actually checked

- A wrapper can ignore its argument: a guard accepting `--skill-dir` but hardcoding its own directory passes "foreign"
  checks on itself. Read the printed object (skill name, paths) and call the canonical tool directly.
- A guard listing files via git does not see untracked files; `git add` first.
- Exit code through a pipe belongs to the last command: `cmd | tail; echo $?` prints 0 from `tail`. Save output to a
  file and read `$?` directly.
- Read the verdict from the tool's final line, not from a paraphrase.

## Rule 14: moving or splitting a carrier: find consumers first

1. Search code, tests, and docs for both the source path and the names of moved sections, IDs, and log markers. Run
   affected checks on a pinned base in a separate tree and keep command and output.
2. Agree the move, test address changes, new-carrier registration, and order of dependent counter updates before
   editing. Permission to move text is not permission to weaken a guard or change a protected list.
3. Move the ADDRESS of each assertion, not a blanket search: current properties against the active registry, historical
   records against the archive. Keep old predicates and compare test sets before and after.
4. Prove preservation independently of old addresses: compare `ID -> source line` with the union of new registries
   verbatim, including status.
5. Repeat original checks on the pinned candidate. Report data preservation, each check's result, and delivery
   separately. If the mandate or a required run forbids delivery, save the exact candidate SHA or a targeted patch and
   declare BLOCKED rather than "done in the main tree".

## Limits

- This skill applies where ONE file is edited by several agents or roles. A file edited by a single agent (local notes,
  one-off reports, task files) needs only ordinary git discipline.
- Restoration from a blob and content diff do not prove authorship; they prove preservation. Attribute captures by diff
  composition, and do not edit a foreign writer's CONTENT without explicit ratification.
- Probes are advisory; a green probe run does not prove no loss, and a red one does not prove loss.
