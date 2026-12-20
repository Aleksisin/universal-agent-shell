# Contributing

Thanks for considering a change. This repository carries its own working
rules; the short version is below, the normative one is `AGENTS.md`.

## Before you change anything

1. Read `AGENTS.md` (the rulebook) and, for the area you touch, the matching
   guide under `docs/guides/`.
2. Run the contour from the repository root with a named interpreter:

   ```sh
   python3 tests/check_consistency.py
   python3 tests/acceptance_gate.py
   ```

3. A writing task is done in its own worktree (skill `worktree-control`); the
   reservation goes into `docs/handoff/state.md` before the worktree exists.

## What a change must carry

- **A red test before the fix** for a defect (skill `test-design`); a check
  that has never failed proves nothing.
- **The commit subject** follows the standard in `docs/handoff/rules.md`:
  `feat|fix|docs|test|refactor|perf|chore|build|ci|style|merge|revert|handoff|skill(scope): ...`.
- **A decision record** (`docs/decisions/ADR-NNNN-*.md`, template
  `docs/decisions/ADR-0000-template.md`) for a change to a rule, a closed
  list, a guard or an environment adapter. ADRs are added, never edited.
- **A handoff** for a window that changes behaviour: `docs/handoff/state.md`
  rewritten whole and an entry on top of `docs/handoff/changelog.md`.
- **Review artifacts** where the governance gate requires them
  (`python3 -m risk_engine.governance_check <head> <base>`): MEDIUM and
  HIGH_RISK need one valid `PASS` artifact bound to the exact commit SHA;
  CRITICAL needs two distinct ones (see `docs/guides/artifact-registry.md`).

## Guard rails you will meet

- The pre-commit ritual runs automatically (`core.hooksPath=.githooks`); it is
  fail-closed. A declared bypass is
  `SHELL_SKIP_RITUAL_HOOK=1 SHELL_RITUAL_SKIP_REASON="<why>" git commit ...`
  and is logged in `.governance/ritual-skip-log.json` (gitignored).
- Never read or copy a file named in `.claude/guard-config.json`; the secrets
  guard is accident protection, the rule is in `AGENTS.md`.
- Control-plane paths (`risk_engine/**`, `policy/**`, `.claude/hooks/**`,
  `.claude/settings.json`, `.claude/guard-config.json`, `.githooks/**`,
  `tests/cc/**`, `tests/check_consistency.py`, `tests/precommit.py`,
  `tests/acceptance_gate.py`) are always CRITICAL.
- Do not fix someone else's change in your commit; name it in the report.

## Reporting a problem

- Security issue: **do not open a public issue** — use GitHub Security
  Advisories as described in `SECURITY.md`.
- A defect in a check, a guard or the rulebook: open an issue with the command
  you ran, the tree state (`git status --short`), and the exact output.
- Conduct concern: see `CODE_OF_CONDUCT.md`.

## License

By contributing you agree that your contribution is licensed under
AGPL-3.0-only (see `LICENSE`).
