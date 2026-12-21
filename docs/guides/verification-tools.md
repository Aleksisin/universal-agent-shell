# Verification tools

The mechanics of the tools the rulebook names: commands, exit codes, when to run
each by hand. The rulebook carries the rules; this guide carries the flags.
On divergence, the rulebook (rules) and the tools' own code are correct.

**A verification command counts as successful only by its real return code.**
The exit status of the original command is the evidence — not the last lines of
its stdout. Reading a truncated output (`| tail`, `| head`, a log excerpt) is
not proof of PASS: the pipe hides the status, and the tail of a red run can look
exactly like the tail of a green one. Keep the status (`cmd; echo "rc=$?"`, or
`${PIPESTATUS[0]}` under bash), and quote it in the report together with the
tree state it was produced on.

## The table

| Tool | Command | When to run |
|---|---|---|
| Consistency check | `python tests/check_consistency.py` | before every commit; after any edit of docs, adapters, skills, policy or the rulebook |
| Pre-commit ritual | `python tests/precommit.py` | automatically by the git hook on commit; by hand before a commit you cannot retry |
| Acceptance gate | `python tests/acceptance_gate.py` | before a merge or a release; it runs the whole contour and prints a verdict |
| Governance check | `python -m risk_engine.governance_check [head] [base]` | before merging: does this range have the review artifacts its risk class requires? |
| Artifact draft | `python -m risk_engine.artifact_draft <head> <base>` | when the governance check says a review artifact is required: prints a skeleton to fill |
| Adopt shell | `python scripts/adopt_shell.py --target <dir> [--hooks] [--junction-skills] [--force]` | installing the shell into a project |
| New project | `python scripts/new_project.py <dir> [--name N]` | starting a project that has the shell from its first commit |

Run everything from the repository root. `<head>` and `<base>` are full commit
SHAs or revisions git resolves; the default is the working tree against
`HEAD`.

## The consistency check

`python tests/check_consistency.py` runs the eleven checks (catalog:
`docs/guides/consistency-checks.md`). Exit 0 = all passed, 1 = at least one
check failed (each named with its number and class), 2 = the run could not be
completed and produced no verdict.

It reads text only; it does not run the product, the hooks or the tests. A
green check is a statement about the carriers, not about behaviour.

## The pre-commit ritual

`python tests/precommit.py` is what the git hooks under `.githooks/` call. Its
steps:

1. the consistency check;
2. the secrets guard tests (`tests/test_secrets_guard.py`);
3. the agent surface tests (`tests/test_agent_surface.py`): rules, roles,
   skills, lifecycle hooks, feature script;
3. the EOL check;
4. a hybrid/mojibake scan of the changed files (U+FFFD);
5. the commit subject lint (prefix `feat|fix|docs|test|refactor|chore|merge|revert:`);
6. `compileall` of the changed `.py` files.

It is **fail-closed**: if the interpreter cannot run the ritual, the hook exits
1 and the commit does not happen. The only bypass is the declared pair:

    SHELL_SKIP_RITUAL_HOOK=1 SHELL_RITUAL_SKIP_REASON="why" git commit ...

The hook then writes a trail line into `.governance/ritual-skip-log.json`
(gitignored) and prints `bypass declared: <reason>`. An empty reason is refused.
A bypass is for an environment that cannot run the ritual, not for a red the
ritual reported.

## The acceptance gate

`python tests/acceptance_gate.py` assembles the acceptance runs into one
verdict and prints a final line `VERDICT: GREEN` (exit 0) or `VERDICT: RED`
(exit 1). Its stages are: the consistency run, the guard tests, the agent surface tests, compilation,
the secrets scan, `tree_clean` (tracked files must match `HEAD`; a dirty tree
or a repository without a commit is a FAIL unless `--allow-dirty` is passed),
and the project's own tests when pytest is installed. A skipped stage prints
its reason by name: a gate that answers without doing the work is the
false-green class the gate exists to prevent.

Read the gate's verdict as valid for the tree state named in the run, not for
"the project". A clean-clone run is a separate drill (`docs/guides/adoption.md`,
skill `release-check`): clone the commit into a scratch directory and run the
gate there.

## The governance check

`python -m risk_engine.governance_check [head] [base]` classifies the changed
range into a risk class (`TRIVIAL`, `ROUTINE`, `MEDIUM`, `HIGH_RISK`,
`CRITICAL`), counts the valid review artifacts bound to the head, and prints:

    RISK: MEDIUM
    REVIEWS_REQUIRED: 1
    ARTIFACTS: 1 valid / 1 loaded
    MERGE_DECISION: ALLOWED

Exit 0 = ALLOWED, 1 = BLOCKED, 2 = error. `MERGE_DECISION` is about the
artifact requirement, not about tests: it never substitutes for the acceptance
gate's verdict, and a gate that answers BLOCKED is BLOCKED whatever else is
green.

The gate has no separate post-acceptance mode in v0.1.0: a handoff commit is
checked with the same command on its own range (`HEAD` against `HEAD~1`).

## The artifact draft

`python -m risk_engine.artifact_draft <head> <base>` prints a JSON skeleton of
a review artifact with the machine fields filled (`review_id`, `commit_sha`,
`risk_class`, `governance_version`, the diff summary) and the reviewer fields
as `REVIEWER_FILL`. It writes nothing; you save the output under
`.governance/reviews/` and fill the reviewer fields. See
`docs/guides/artifact-registry.md`.

The order that converges: write the artifact, then re-draft it with the class
the gate computes for the SAME tip, and verify with `ARTIFACTS: N valid` —
never with the draft's own claim.

## Skill evaluation tools

Two local tools serve the skill-creator eval loop; both are deterministic,
stdlib-only, and print JSON to stdout.

- **Metric packs** — external evaluators declared by a manifest
  (`scripts/metric_packs.py`). Run:
  `python3 scripts/metric_packs.py run --manifest <manifest.json> --target <skill-dir>`.
  The pack command runs from the manifest directory with the target path and
  kind appended and `METRIC_PACK_TARGET` / `METRIC_PACK_TARGET_KIND` /
  `METRIC_PACK_MANIFEST` in the environment; it prints `checks`, `metrics`,
  `artifacts`. Findings land under `extensions[]` only: a pack never changes
  the core report. A malformed manifest is refused (exit 2); a pack that fails
  at runtime is recorded as an extension with an `error` field.
- **Compare and improvement brief** — compare two evaluation results
  (`.claude/skills/skill-creator/scripts/compare_results.py`):
  `python3 .claude/skills/skill-creator/scripts/compare_results.py before.json after.json [--brief-out brief.json]`.
  Output carries `scoreDelta`, grade/risk before and after, `resolvedFailures`,
  `newFailures` (by check id), warning deltas, `nextAction`, and an
  `improvementBrief` with required and recommended fixes (at most five each)
  and a `suggestedPrompt`. Missing summary fields are reported as null, never
  invented.

Cells: `tests/test_eval_tools.py` (stage `eval_tools_tests` of the gate).

## Adoption tools

`python scripts/adopt_shell.py` and `python scripts/new_project.py` are
described in `docs/guides/adoption.md`. Their verification is that
`python tests/check_consistency.py` passes in the target after adoption.

## Tool → automatic consumer

| Tool | Who else consumes it |
|---|---|
| `tests/check_consistency.py` | the pre-commit ritual (step 1), the acceptance gate |
| `tests/precommit.py` | the git hooks (`.githooks/pre-commit`, `pre-merge-commit`, `prepare-commit-msg`) |
| `tests/acceptance_gate.py` | a human before a merge; CI if the project adds one |
| `risk_engine.governance_check` | a human before a merge; the purity check after a handoff |
| `risk_engine.artifact_draft` | a human, together with the governance check |
| `scripts/adopt_shell.py` | `scripts/new_project.py` |

## Diff-scoped test integrity guard

`python3 scripts/check_test_integrity.py --base <ref> [--head <ref>]` scans
the ADDED lines of a diff for faked green tests: an unconditional skip or
ignore added to tests (TI01), a tautological assertion (TI02), mocking the
module under test inside its own tests (TI03), and a production branch on a
test-environment marker (TI04). An added `test-allow: <reason>` line disables
the rules for that file; unknown options are errors; `--json` prints machine
output and `--soft` only reports. The script is advisory at review time and
is not part of the commit ritual.
