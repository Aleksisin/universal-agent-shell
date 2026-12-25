# State

Current state of the project. Rewritten entirely on every handoff: only what
is true now, never completed tasks or test protocols (those live in
`changelog.md`). Keep it under 500 lines; no test counts here.

## Right now

- Shell version: 0.2.0 (`VERSION`).
- No window is reserved.
- The shell repository is committed on `main` and its tree is clean; the
  working tree matches `HEAD`.
- `docs/handoff/mirrors.json` declares no mirror pair.
- Review rounds of the build and their verdicts are recorded under `reports/`
  (not copied on adoption).
- Repository: public GitHub repository Aleksisin/universal-agent-shell
  (published 2026-12-20).
- Language: English only; no local paths or source-project traces.
- Agent surface (v0.2.0): path-scoped rules in `.claude/rules/` (6 files, `paths:`
  frontmatter); project memory for 5 roles under `.claude/agent-memory/`;
  lifecycle hooks SessionStart, SubagentStop, PreCompact; frontmatter fields
  on skills, roles, commands; `docs/guides/` gained cross-model,
  feature-workflow, permissions, harness; `templates/feature/` and
  `scripts/new_feature.py`.

## Reservations

<!-- One compact block per live window, committed before its worktree exists:
**window <NAME> taken** — branch `<branch>`, since `<date>`. **Window objective:** <one line>.
Remove the block in the same pass that closes the window. -->

_none_

## Open items

<!-- A candidate enters only with a fresh measurement; name the command and its output. -->

- Working contract adopted 2026-12-23 (ADR-0005): the rulebook's "Working
  contract" section is the always-loaded condensed core; the full R1..R16 text
  and reasons are in `docs/guides/coding-standards.md`; the term is in
  `docs/guides/glossary.md`. Closed when the next window finds nothing to fix.
- Consistency check 12 (documented commands and check count) and the ledger
  `aged` state are in place (2026-12-25); the check catalog
  `docs/guides/consistency-checks.md` section 12 is the authority for its
  mechanics and limits. Open library items from the round-7 reviews, all
  non-blocking: short `-kFoo` is a false positive (write `-k Foo`); a long
  store_true flag with `=1` is accepted by the check while argparse exits 2;
  the partitive quantifier list is closed (a partitive with an unlisted word such as "half of" still fires);
  unittest.main detection is name-based.

## Next steps

1. Port the same agent surface into the source project's scaffolding under
   its own governance route.
2. Optional: enable workspace write confinement (`docs/guides/permissions.md`)
   when the session works inside one repository only.
3. Verify the Working contract against the user-level prompt files outside the
   repository (Hermes SOUL.md and the Claude Code, Codex, Gemini, OpenCode and
   Pi user-level instruction files) — they carry the same sixteen rules by
   human decision; the repository is the primary carrier.

## Notes

- <a fact the next session cannot re-derive cheaply>
