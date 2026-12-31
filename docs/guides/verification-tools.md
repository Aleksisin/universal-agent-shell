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
| Structure map | `python scripts/render_architecture_map.py [--check]` | after changing the tree or the page prose: re-render the map html, its static svg and `README.md`; `--check` only reports stale outputs |
| New project | `python scripts/new_project.py <dir> [--name N]` | starting a project that has the shell from its first commit |
| Findings validator | `python scripts/validate_findings.py <report.json> [--root <dir>] [--json]` | before delivering an audit report or a coverage ledger: three verdict forms, closed coverage statuses, trace lines that exist |
| Journal claims | `python scripts/journal_claims.py [--journal <path>] [--rev <rev>] [--json]` | after a journal entry cites a commit: the cited SHA must be an ancestor of the revision |
| Routing eval | `python scripts/route_eval.py [--corpus <path>] [--holdout] [--json]` | when a skill description or a trigger phrase changes: direct top-1 and top-3 thresholds and zero wrong loads |

Run everything from the repository root. `<head>` and `<base>` are full commit
SHAs or revisions git resolves; the default is the working tree against
`HEAD`.

The three audit tools are standalone and read only: `scripts/validate_findings.py`
takes a report JSON (`findings` and `coverage` arrays) and refuses an unknown
verdict, a missing required field, a trace line outside its file, a repeated
fingerprint (the refined candidate makes the earlier verdict stale), a
`needs_validation` record with a severity, and a coverage unit whose status is
outside `covered`/`candidate`/`out_of_scope`; `scripts/journal_claims.py` classifies
every short SHA the journal cites as `ancestor`, `not-ancestor` or `unknown`
(an unreadable history is not a refutation); `scripts/route_eval.py` scores the
skill-trigger prompt corpus (`tests/fixtures/skill-routing/routing-prompts.json`,
plus the held-out paraphrases with `--holdout`) with a lexical baseline
resolver and gates direct top-1 >= 0.80, direct top-3 >= 0.88 and zero wrong
loads in every set. The baseline admits a load only on a clear winner: at
least 3 shared tokens and at least 3 times the runner-up score (the margin is
set from the direct set).

## The consistency check

`python tests/check_consistency.py` runs the fifteen checks (catalog:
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

## Mutation runner

`scripts/mutation_run.py` plants single-line defects in a copy of the project
and measures whether a check notices them:

```bash
python3 scripts/mutation_run.py --check "python3 -m unittest tests.test_tooling" --file scripts/mutation_run.py --lines 60-120
```

The copy holds the files git lists (tracked plus untracked not ignored); a
check that needs an ignored file fails there and the refused count is printed.
Defects are hand-made single-line edits: inverted comparison, `and`/`or` or
`&&`/`||` swapped, `True`/`False` flipped, a literal moved by one, a `raise`
turned into `pass`, a returned value turned into `None`. A `.py` edit that no
longer compiles counts as `invalid` and is not run. The report prints
`planted`, `killed`, `survived`, `invalid`, the caught score and every
survivor with its line and edit, together with the target's sha256 and the
line scope, so the number can be reproduced. A survivor is a finding about the
check, not about the code.

## Verification ledger

`verify/ledger.tsv` (tracked by git) records which checks are proven by a
failing run and still current. Columns: id, property, covers, covers_hash,
command, level, red_file, synced_at, note.

- `covers` is a comma-separated list of files or directories; `covers_hash`
  is the sha256 over their relative names and bytes.
- `red_file` must exist and hold a line starting with `FAIL`, `STALE`, `ERROR`
  or `RED` - the recorded failing run on a planted defect. Prefer the output
  of the mutation runner; a hand-written file is accepted but is not proof of
  who wrote it.
- States: `holds` (hash current, red recorded, synced within
  `MAX_AGE_DAYS` = 90), `stale` (covered code changed after the last sync),
  `aged` (synced longer ago than `MAX_AGE_DAYS`: the proof was taken on an old
  tree), `unproven` (no usable red file), `unchecked` (no ledger row at all).
  `status [--max-age-days N]` runs no command. Only `sync <id> --note` moves
  the hash forward, and it refuses an empty note or a missing red file.
  A missing or unreadable `synced_at` is not aged (the row's other states
  still apply): the date must be parseable to age a proof.
- `level`: `exhaustive`, `bounded`, `sampled` or `unit`, saying what the check
  really covers. `waive <path> --reason` records code with nothing to state;
  `gaps` lists code files with no row and no waiver.

Start with a small set of invariants: the ledger is useful while every row
holds; an unproven row tells the truth about a check that was never seen red.

## Skill evidence tiers and usage

- `skills_index.json` carries `tier` per skill: `experimental` (default),
  `reference` (consultation, no execution-quality claim) or `recommended`.
  A recommended skill must list at least one existing report path under
  `skills_evidence.json`; check 11 refuses otherwise. Tiers are metadata; the
  evidence is read by reviewers, and a tie on one small task is inconclusive.
- `scripts/skill_usage_report.py` opens the local session store read-only and
  counts direct skill invocations from stored tool calls: per-skill counts,
  names outside the manifest, and skills with zero recorded calls. No prompt
  text or transcript is printed or stored, and the library is never modified.

## Skill content risk classes

`tests/skill_risk_patterns.json` holds the risky documentation patterns as
classed data (prompt injection, data exfiltration, destructive command,
credential harvesting, obfuscated payload, reverse shell, secret leak); extra
`<!-- security-allowlist: <reason> -->` with a real reason exempts a file.
`tests/skill_risk_pattern_fixtures.json` pins one positive per pattern and
negatives that must stay clean; check 5 fails on a missing fixture hit or a
false positive.

## Corpus census, stale-file naming and the early-return rule

- `scripts/corpus_census.py [--root <dir>] [--json]` classifies the corpus
  into `code`, `test`, `fixture` and `generated` and prints recommended
  excludes (`**/<fixture dir>/`). Test **code** stays in the corpus (tests
  reference real symbols); fixture trees (`testData`, `fixtures`,
  `__snapshots__`, `__mocks__`, `__fixtures__`) are the recommended excludes.
  The classifier is pure (`classify(path, text, hint)`); scanning is separate.
- `verification_ledger.stale_files(row, root, snapshot)` names the covered
  files whose bytes changed (with a stored per-file snapshot) or every
  covered file when only the aggregate hash is known; `state_of` still
  returns `holds` / `stale` / `aged` / `unproven`.
- `scripts/check_test_integrity.py` adds **TI05 early-return**: a test body
  that returns before any assertion is a vacuous pass (the `if (!up) return`
  class); it is flagged on added lines of test files only.
- `ManifestSyncTest` pins `VERSION` to `.hermes-plugin/plugin.yaml` and keeps
  the injected bootstrap text under the host limit (8192 characters).
