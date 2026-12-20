# Verification record — universal-agent-shell v0.1.0 (2026-12-20)

Tree: the repository root, branch `main`.
Interpreter: `python3` 3.14.9, Windows 11, MSYS bash, git 2.56.1.

## 1. Contour and tests

| Command | Result |
|---|---|
| `python3 tests/check_consistency.py` | `RESULT: 10 checks, failures: 0` |
| `python3 tests/test_secrets_guard.py` | `Ran 15 tests … OK` |
| `python3 tests/test_precommit.py` | `Ran 10 tests … OK` |
| `python3 tests/test_governance_gate.py` | `Ran 13 tests … OK` |
| `python3 tests/acceptance_gate.py` | stages PASS, `tree_clean PASS`, `VERDICT: GREEN` |
| `python3 -m compileall -q tests scripts risk_engine .claude/hooks .codex/hooks` | rc 0 |
| Cyrillic scan of tracked files | 0 files with Cyrillic characters |
| Local-path / source-name scan | 0 hits in tracked files |

## 2. Governance loop (scratch probe)

| Step | Output |
|---|---|
| MEDIUM range without an artifact | `RISK: MEDIUM`, `REVIEWS_REQUIRED: 1`, `ARTIFACTS: 0 valid / 0 loaded`, `MERGE_DECISION: BLOCKED`, rc 1 |
| `python3 -m risk_engine.artifact_draft HEAD HEAD~1` | JSON skeleton with machine fields filled, reviewer fields `REVIEWER_FILL` |
| Same range with a PASS artifact for the exact head | `ARTIFACTS: 1 valid / 1 loaded`, `MERGE_DECISION: ALLOWED`, rc 0 |
| Control-plane range | `RISK: CRITICAL`, `REVIEWS_REQUIRED: 2`; one artifact → `BLOCKED`; two distinct → `ALLOWED` |
| Inverted range / same ref | `GOVERNANCE_ERROR`, rc 2 |

## 3. Adoption (scratch probes)

| Probe | Result |
|---|---|
| `scripts/adopt_shell.py --target <git-init empty> --hooks --junction-skills` | rc 0; `project.json`; `core.hooksPath=.githooks`; `.agents/skills` junction; `reports/` and `templates/` excluded |
| `python3 tests/check_consistency.py` in the probe | `10 checks, failures: 0` |
| `python3 tests/acceptance_gate.py` in the probe after a commit | `VERDICT: GREEN`, `tree_clean PASS` |
| `git commit` in the probe with hooks active | ritual passes (all steps ok), commit created |
| `scripts/new_project.py <dir> --name probe` | rc 0; first commit; consistency 10/10; gate GREEN (identity fallback for environments without git identity) |
| Non-empty target without `--force` | refused, rc 1 |

## 4. Independent review

| Review | Verdict |
|---|---|
| Peer reviewer, first pass | BLOCK — 14 findings (F-1…F-14) |
| Red team | PASS — 6 non-blocking findings; all 10 checks made red; guard cases passed |
| Peer delta review | BLOCK — O-1…O-4 (verification untracked, one flag still in three carriers, catalog wording, copy line/state) |
| Final delta check | O-1…O-4 closed; only finding N-1 was the uncommitted report edit at review time, closed by the reports commit |

Details: `reports/REVIEWS-2026-12-20.md`.

### Findings closure

| Finding | Closure |
|---|---|
| Verification file missing | this file |
| Local paths / source identifiers in skill scripts | neutralized; grep 0 |
| Dirty tree accepted green | `tree_clean` fails on dirty tree or missing HEAD; `--allow-dirty` explicit |
| Inventory hashes/totals | all SHA-256 recomputed from installed files; totals fixed |
| Reporting procedure named a missing script | rewritten to the manual atomic form |
| `--post-acceptance` not implemented | removed from all carriers; handoff checked by the ordinary gate |
| Subject prefixes | `SUBJECT_RE` accepts the documented prefixes; test cell added |
| Adoption guide flags/copy line | fixed; copy line includes dotfiles and exclusions |
| Catalog overstatement | sections 1–10 rewritten to the implemented behaviour |
| Snapshot/journal vs history | updated; changelog entries added |
| Dangling skill pointers | three condensed skills added; closed list 32 |
| Bare `python` in settings hooks | POSIX `sh` launcher resolves the interpreter and exits 2 when none |
| `clean_clone` stage misnamed | renamed `tree_clean`; fails on missing HEAD |
| `new_project.py` identity | project-local fallback identity |
| Control-plane hook gaps | `.claude/guard-config.json` and `tests/cc/**` added to the hook and deny list |
| Bypass without reason in `--message-only` | reason required |
| Malformed guard config | refusal (`GuardConfigError`), test cell added |
| Stop-hook stub heuristic | comments and blank lines ignored |
| CRLF count in message | fixed |

## 5. Repository state

- Branch `main`, published at `https://github.com/Aleksisin/universal-agent-shell`.
- History was rebuilt for the public release (2026-12-20): no local traces and
  no non-English text remain in the history.
- GitHub Actions is disabled on this repository (account billing); the local
  contour is the verdict.
- `reports/` is build history and is not copied by `scripts/adopt_shell.py`.
