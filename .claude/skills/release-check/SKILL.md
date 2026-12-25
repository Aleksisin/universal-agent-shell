---
name: release-check
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
disallowed-tools: Write, Edit, NotebookEdit
description: "Release acceptance: the mandatory run set, the clean-clone and history-less archive procedure, the regression list, and the RELEASE ACCEPTANCE format. Load before fixing a result, when preparing a normative-core commit, and whenever reproducibility is in question."
---

# Skill: release-check

A result is accepted only from a state another session can reproduce. The
rulebook (`AGENTS.md`, "Reporting", "Parallel work") and
`docs/handoff/rules.md` are normative; this skill is the run order.

## 1. The run set

Run from the tree that will be committed, with a named interpreter:

1. `python3 tests/check_consistency.py` — the fifteen checks.
2. `python3 tests/test_secrets_guard.py` and the other guard tests.
3. `python3 tests/acceptance_gate.py` — the staged gate, one verdict.
4. The project's own tests (the gate runs them when pytest is present).
5. For a control-plane change: `python3 -m risk_engine.governance_check
   <head> <base>` — the merge decision. It is not part of the commit ritual;
   it decides whether the finished change may be accepted.

A red stage is not fixed by rerunning: name the cause, fix it, run again.
Three failed attempts at the same defect stop the work until the cause is
analysed.

## 2. The clean-clone drill

A run in the working tree proves nothing about the clone: the tree holds
ignored files, tool derivatives and uncommitted work that a clone will not
receive.

    git clone --no-local <repo> <scratch>/release-clone
    cd <scratch>/release-clone && python3 tests/acceptance_gate.py

For a history-less check, export the tracked files without `.git`
(`git archive HEAD | tar -x -C <scratch>/release-export`) and run the
consistency check there. A check that needs git prints a note and degrades;
the note is a limit, not a pass.

## 3. Diff classification before acceptance

`git status --short` and `git diff --name-only` before indexing; every
changed file is one of: this task / another window / unexpected. Foreign and
unexpected files are named in the report and stay out of this task's commit.

## 4. Review artifacts

- MEDIUM and HIGH_RISK need one valid review artifact; CRITICAL needs two
  with distinct `review_id`, `review_session_id` and `review_scope`.
- An artifact is bound to the exact commit SHA and to the governance version
  (the hash of `policy/invariants.json`). Any new commit invalidates it.
- Draft the skeleton with `python3 -m risk_engine.artifact_draft <head>
  <base>`; fill only the reviewer fields; never retype the machine fields.
- Only `verdict: PASS` accepts a change. A `BLOCK` verdict is a lawful result
  of a round, not a failed run.

## 5. RELEASE ACCEPTANCE format

    RELEASE ACCEPTANCE
    commit: <sha>   base: <sha>   tree: <git status --short state>
    interpreter: <path> (<version>)
    checks:
      consistency      PASS/FAIL  <one line of evidence>
      guard tests      PASS/FAIL  <counts>
      acceptance gate  PASS/FAIL  VERDICT: GREEN/RED
      project tests    PASS/FAIL/SKIP <reason>
      clean clone      PASS/FAIL  <what was cloned>
      governance       ALLOWED/BLOCKED  RISK <class>, <n> valid artifacts
    regressions: <named list or none>
    not run: <named list with why>
    verdict: ACCEPTED / BLOCKED

Every line is a command's output, not a recollection. A result that cannot be
reproduced from the named state is reported as not accepted, with the reason.

## 6. Published check (after a push or a release)

A local green run does not prove what was published. After pushing or
releasing, verify the published state itself:

1. Resolve the remote ref (for example with `git ls-remote <remote>
   refs/heads/<branch>`) and confirm it equals the local release commit.
2. For a published artifact (release asset, archive, catalog file), fetch it
   and compare its digest or bytes with the release commit; a green local tag
   is not the evidence. A published commit is immutable: if main moved on,
   the released commit and its bytes are still what is verified.
3. Report local host or environment updates (hooks, agent installs, MCP
   host configs, session reloads) separately from the release verdict.
