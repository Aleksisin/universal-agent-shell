---
name: docs-consistency
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
disallowed-tools: Write, Edit, NotebookEdit
paths: ["docs/**", "AGENTS.md", "README.md"]
description: The document layer's discipline - reference integrity, EOL and encoding canon, mirrors, snapshot and journal hygiene, derivative debt. ALWAYS load when editing any md document or tool configuration, renaming or moving files, or running tests/check_consistency.py.
---
# The document layer: accumulated pitfalls

The spec says how things should be. This skill is about what has already
been stumbled over. The catalog of the shell's checks is
`docs/guides/consistency-checks.md` (headings `## N. <title>`); the code is
`tests/check_consistency.py` plus `tests/cc/`. This skill does not retell a
check's rule - it carries the working order and the classes that bit.

## Before editing

1. Read `AGENTS.md`, the sections on documentation layers and reference
   discipline.
2. Know which layer the file belongs to: every layer has its own change
   rule and they are incompatible (the snapshot is rewritten, the journal is
   append-only).
3. After the edit: `python tests/check_consistency.py`.

## The fifteen checks, as a working list

1. Rulebook load marker
2. File-name references
3. ADR number uniqueness
4. Configuration mirrors
5. Skills inventory
6. Agent role frontmatter and rights
7. Secrets guard registration
8. EOL canon
9. Snapshot hygiene
10. Document reachability
11. Skills manifest
12. Documented commands and check count
13. Skill frontmatter spec conformance
14. Personal absolute paths
15. Skill bundle imports

A check exists to be able to redden. If a change cannot make a check red,
the check proves nothing about it - say so in the report rather than
claiming its green.

## Before `git add`, not after

A red consistency run found after the commit costs a fix cycle; the same
red found before indexing costs one command. Run the contour on the draft:

    python tests/check_consistency.py

Then read the changed carriers yourself for the classes the machine check
does not see (below).

## Reference integrity

- A carrier may not name a path that does not exist in THIS tree: a
  cross-project boundary is stated in words, never as a backticked link.
  Only paths that resolve here go into backticks; a foreign artifact is
  named by what it is, and if a receipt really needs the token it belongs in
  the journal entry, not in the snapshot.
- Names living outside the repository are mentioned as words, not as path
  tokens: the bare name is read as a word, the same name with its file
  extension is read as a reference and reddens the check.
- `§NN` resolves only to `SPEC.md`; everything else by file name and section
  title.

## EOL and encoding canon

- The EOL canon is declared in `.gitattributes`; the working copy holds the
  canon, not only the index. A tool writing CRLF leaves `git diff` empty
  while the hygiene check reddens (`git ls-files --eol`: `w/crlf` against
  `attr/text eol=lf`). Cure: rewrite the working copies in the canon
  BYTES (a script), then `git add`.
- A NON-TEXT path is not normalised by `autocrlf` at all: its endings reach
  the commit as they are.
- Cyrillic through a text tool can silently become `U+FFFD`: after each
  edit `grep -c $'\xef\xbf\xbd' <file>` and fix in BYTES, not by another
  patch; read the diff before committing.
- A whole-file EOL rewrite is an undeclared edit of the whole volume: a
  commit of ten real lines reads as hundreds of insertions and deletions.
  Compare the EOL counts and the number of headings of `HEAD~1:<file>` and
  the working file, and state the counts in the entry.
- Arguments with Cyrillic, backslashes or CRLF travel as FILES, not on a
  command line - they reach the interpreter mangled otherwise.
- A text edit is a script that asserts its anchors BEFORE it writes: a
  wrong anchor must cost a failed run, never a half-written file.

## The snapshot and the journal

- The snapshot never carries a run count: it carries state, not test
  protocols; a number belongs in the journal entry, under the run's
  protocol. Marker-like text next to a suite name reddens the same way as a
  real count, because the guard matches name-then-digit, not meaning.
- Countable claims (the ADR count, the lengths of closed lists) are
  recounted, never edited by eye. Adding an ADR means, in the SAME commit:
  `git add` the new file and bump the count in the snapshot.
- Handoff files are indexed, then verified - in that order: the reachability
  check reddens while a file sits in the index but not in HEAD.
- A handoff commit carries only the reporting layer; the code or skill edit
  goes first, as its own commit.
- A journal entry is append-only; open items live in the snapshot.

## Derivatives

Derivative debt is closed in the same pass, but the order is NOT "commit
both together": the tools measure the COMMIT, so commit the carrier, then
rebuild the derivative and commit it as the next commit. A derivative
predicate over the list going into a commit is a reminder, not a verdict:
measured over history, most carrier commits are followed by their
derivative, and a verdict would stop every honest sequence.

## What the consistency check does not see

- references outside backticks;
- the semantic correctness of a resolvable reference;
- directories (tokens with a trailing `/`);
- a probe that handles only one of the carrier contract's three states
  (full file, changed-lines set, empty scope) - every probe taking a line
  scope must handle all three, with a cell per state per probe family;
- the meaning of frontmatter descriptions against what the role or skill
  body says: that drift is a human finding.

## Verification habits

- Verification and the commit go in ONE `&&` chain, never `;`: a chain
  `check ; git add … && git commit` commits a red state because the check's
  exit code is discarded.
- Never pipe a gate or a test through `| tail` when the verdict must hold:
  the pipeline's exit code is `tail`'s.
- The exit code does not prove the result: after a "quiet" command (`git
  apply` and the like) check the STATE - `git status`, the new files.
- A filtered receipt is no receipt: read a tool's report whole, then verify
  by reading the carrier back.
