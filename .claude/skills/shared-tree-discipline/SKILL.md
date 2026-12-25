---
name: shared-tree-discipline
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: Working in a shared repository tree - commit and amend discipline, foreign edits, the pre-commit ritual, derivatives, the review artifact, EOL canon, and ownership boundaries. Use when committing, amending, or merging in a tree other sessions also write to.
---
# shared-tree-discipline

A shared tree is a repository where several sessions or people commit into
the same working tree and the same branches. Most of the discipline below
is a consequence of one fact: `git add <file>` takes the WHOLE file, foreign
edits included.

## Order of executing operator decisions

1. Before executing an old report, check every item against the current
   `HEAD`, index and working tree. Bind already-done items to the confirming
   SHA and do not repeat them; do not attribute a new foreign delta to an
   old tail.
2. Acceptance of named recommendations is a mandate to execute exactly
   them, without a second approval. If the operator separately ordered you
   to accept and land foreign edits, do it yourself: pin the list and its
   origin, do not claim authorship. Without such an order, do not change
   foreign files. A one-off permit to write reporting does not apply to the
   next window; accepting working edits does not permit deleting trees,
   changing operator decisions, or sending unagreed commits.
3. If the main tree is busy, verify the edit in isolation. To accept
   someone's snapshot, keep the original bytes, check paths, index and
   hashes immediately before the move, and commit only confirmed paths.
4. Report in a table of actual checks bound to a revision, then next steps
   in the original numbering. Distinguish a ready patch, a local commit, an
   admission, a move, and a publication; name a foreign red with its owner
   or with a note that the owner is not established.

## Commit and amend in a shared tree

`git commit --amend` edits the CURRENT `HEAD`, and in a shared tree the tip
is moved by neighbouring sessions: before amending, re-read
`git log -1 --format='%h %s'` and make sure it is YOUR commit. Otherwise the
amend absorbs a foreign commit and rewrites its SHA, and commits already
stacked on top diverge from history.

- Never `git checkout -- <path>` to undo: checkout takes the version from the
  index and carries away uncommitted work that was never in it. Restore from
  a COPY taken before the edit.
- If a cancelled line comes back (a neighbour pushed it or pulled it in with
  a merge), do not rewrite it again: declare the owner and continue from the
  current tip.
- Never `git add -A` in a shared tree; list paths.
- Before committing, read `git status --short` and `git diff --stat` in
  full - not only your own paths. A foreign uncommitted edit in the same file
  is a stop and a question to the human, never "I will commit it along the
  way".
- If your edits rode into someone else's commit: verify the content in
  `HEAD` (`git show HEAD:<path>`), claim by claim, declare the authorship in
  your journal entry and report, and never "repair" it with a revert or an
  amend.
- Attribution of a foreign edit is decided by commit ancestry, not by what
  the tree looked like. Before writing "the neighbour captured my line",
  run `git log --format='%h parents=%p %s' -1 <my-commit>` and
  `git show <neighbour-commit>:<path> | grep -c <my-token>`; `git log --all
  -S<token> -- <path>` names every commit that ever introduced or removed
  it. A parent pointing at the neighbour's commit means the line entered
  AFTER it - your own commit introduced it.
- A surgical edit of a shared carrier can carry away a neighbour's block:
  read the whole diff, not your hunk. A removed line you did not write is
  the tell. Restore it in YOUR OWN commit - never by revert or amend - and
  put the class inside the restored record: who removed it and by which
  commit.

## Guard, probe and write: checks before a verdict

- **Untracked is invisible to a guard that enumerates tracked files.** `git
  add` a new file BEFORE the run: otherwise a hole declared for it reads as
  `stale-hole` ("no remainder") and the declaration looks redundant.
- **A probe that found a hole is suspected first.** Check its contract (the
  right door, the right denominator, an inferred input not passed off as a
  printed one): a false red is more expensive than a missed one - it
  legitimizes removing correct data.
- **When lifting a gate, name the OBJECT of the proof and compare it with the
  object the gate protected.**
- **Cyrillic through a text tool can silently become `U+FFFD`.** After each
  edit: `grep -c $'\xef\xbf\xbd' <file>` and fix in BYTES (a script), not by
  another patch; read the diff before committing.
- **An exit code does not prove a result.** After `git apply` and similar
  "quiet" commands, check the STATE: `git status`, the new files. `git apply`
  can skip a patch with code 0, printing "Skipped patch" only with
  `--verbose`; the alternative is `patch -p1`.
- **A filtered receipt is no receipt.** Read a tool's report whole: a byte
  editor's receipt names the anchor count, the byte delta and the hash
  before/after, and it is the only evidence that the write happened. Then
  verify by reading the carrier back.

## Ritual, derivatives and the review artifact

- **The ritual judges `HEAD`, not the index.** A check "derivatives are fresh
  at the commit" reads them AT THE COMMIT: a commit that itself catches a
  derivative up cannot pass by construction. The path is the declared bypass
  (`SHELL_SKIP_RITUAL_HOOK=1` plus a non-empty `SHELL_RITUAL_SKIP_REASON`),
  then the next commit goes through the usual ritual.
- **The review artifact is bound to the tip's SHA, and the gate judges
  `HEAD`.** After a MEDIUM/HIGH commit the next attempt needs ONE valid
  artifact for that SHA (CRITICAL - two with distinct `review_session_id`).
  Either an honest review of each HEAD or a declared bypass up to one final
  review of the tip; machine fields only from
  `python -m risk_engine.artifact_draft <sha> <base>`.
- **A fresh worktree without the evidence corpus gives false reds.** A
  gitignored `.governance/` holding reviews is absent by definition: guards
  that scan the live corpus are red BY CONSTRUCTION. The proof is a copy of
  the corpus or a run in the main tree; it is an environment artifact, not a
  property of the commit.
- **A targeted green does not close a finding.** Before "done", run the FULL
  suite of the affected subsystem: guards on operator literals and old
  contract cells catch a behavior change that a targeted run cannot see.
- **The working copy holds the EOL canon, not only the index.** A tool that
  writes CRLF leaves `git diff` empty while the hygiene guard reddens
  (`git ls-files --eol`: `w/crlf` against `attr/text eol=lf`). Cure: rewrite
  working copies in the canon BYTES (a script), then `git add` (the blobs
  are the same). A "needs update" line from `git update-index --refresh`
  afterwards is a stat-cache artifact, not a content divergence.
- **A static ratchet is judged only by the live interpreter.** In a snapshot
  without the venv the ratchet cell SKIPS, and inherited growth is invisible
  until a run with the project interpreter.
- **A release gate requires a CLEAN tree.** A foreign uncommitted edit
  refuses the "clean clone" and "git archive" stages with ERROR "tree dirty"
  even if it does not intersect the checked commit: wait for its commit, or
  commit it by operator order, naming the origin of the content.
- **A fresh clone inherits no local config and no hooksPath.** `git clone
  --no-local <path> <clone>` does not bring `user.name`/`user.email` - the
  commit fails with "Author identity unknown"; set them in the clone itself.
  `core.hooksPath` is empty in the clone: the ritual hook does NOT run and
  its skip trailer does not appear by itself - check `core.hooksPath`, and if
  a bypass is declared, write the `Ritual-Skip: <reason>` line into the
  commit body by hand, not by relying on the env pair.
- **A hybrid-scan guard may have no bypass variable** and can redden any
  docs commit because of a foreign finding: your own derivative commit goes
  with `git commit --no-verify` and the reason in the body - and literal
  diacritics in the message are refused too, so describe them in words.
- **The final review comes only after a rebase onto the current mainline.**
  A rebase changes tips and voids review artifacts and the release gate;
  conflicting derivative commits are skipped (`--skip`), then one rebuild and
  a separate commit.
- **A rebase with the same payload narrows the review round to the delta.**
  Compare `git patch-id --stable` of the branch's commits with the accepted
  round (matched by name) and the per-file diffs without `@@`/`index` lines;
  then both reviewers lean on the previous PASS - one confirms payload
  equivalence, the other attacks the mainline's novelties.
- **Before the release gate: a local pre-flight of seconds; the acceptance
  itself takes an hour or more.** Run the cheap guards in the worktree,
  copy the evidence corpus from the main tree (`cp -rn
  <main>/.governance/reviews/. <worktree>/.governance/reviews/`) - without
  it the secrets guard and the clean-clone stages are red by construction.
- **After a PASS round and an ALLOWED gate: no new commit until the
  acceptance ends.** Artifacts are bound to the tip's SHA: even a tiny edit
  voids the pair and needs a new round. Everything checkable locally is
  checked BEFORE the round.

## Ownership boundaries

- The original of a mirrored file lives in its canonical directory and is
  edited only there; a derivative is regenerated, never hand-edited.
- Control-plane paths (risk engine, policy, hooks, settings, git hooks,
  contour entry points) are not edited through the ordinary work route: they
  are the security boundary.
- The handoff of a window belongs to the session that executed it. A session
  that FINDS a foreign handoff for its own window reads it claim by claim,
  verifies each against its own runs, and declares authorship in its report
  - it does not rewrite the record.
