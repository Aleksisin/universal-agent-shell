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
- The structure map is a generated projection: `scripts/render_architecture_map.py`
  writes `docs/guides/diagrams/shell-architecture.html`, its static preview
  `docs/guides/diagrams/shell-architecture.svg` and `README.md` from the tree,
  measuring every counter of a tree carrier at run time (`--check` reports stale
  outputs and exits 2 with a named message when a carrier is missing; the three
  files are listed as generated in `scripts/workflow_contract.py`). The Python
  carriers (CHECKS, STAGES, REQUIRED_REVIEWS, RISK_ORDER, SEVERITIES) are read
  with `ast` of top-level assignments, not with regexes.
  `ArchitectureDiagramSyncTest` (19 cells) compares all three with a fresh
  render and checks the non-vacuous cases (a new guide makes the page stale; a
  hand edit of any output is caught; an adopted copy renders its own page
  because adoption re-runs the script; a 7th hook moves the sections below it;
  a measured value follows its carrier). Checks 2, 10 and 12 read `*.md` only;
  checks 8 (EOL canon) and 14 (personal paths) also read the tracked html
  because the html extension is in TEXT_EXTS, the svg extension is not; the
  docs-layer rule matches `docs/**/*.html`.
- `.hermes-plugin/plugin.yaml` `provides_hooks` lists `pre_llm_call` and
  `post_tool_call`; `ManifestSyncTest` pins name, version and the
  `provides_hooks` list against the registered hooks.
- Agent surface (v0.2.0): path-scoped rules in `.claude/rules/` (6 files, `paths:`
  frontmatter); project memory for 5 roles under `.claude/agent-memory/`;
  lifecycle hooks SessionStart, SubagentStop, PreCompact; frontmatter fields
  on skills, roles, commands; `docs/guides/` gained cross-model,
  feature-workflow, permissions, harness; `templates/feature/` and
  `scripts/new_feature.py`.
- Check 13 refuses the frontmatter scalar forms a strict YAML loader rejects
  (plain colon before space or end, quoted scalar closing early or unclosed,
  TAB in the structural positions the rule covers, top-level line without a
  mapping, empty unquoted key, content after the document-end marker); a flow
  collection, a block scalar and a nested block are outside the rule and the
  docstring and guide say so. The classes are measured against PyYAML 6.0.3.
  Check 5 compares the declared skill total of `.claude/skills/INVENTORY.md`
  with the skill directories.
- Guards carry `SHELL_GUARD_MODE=audit|simulate` (`.governance/guard-audit.log`,
  call passes); unset or unknown enforces. `secrets_guard.py` also refuses a
  verbatim credential VALUE (a digit and a letter, whole token, variable named,
  value never printed) of a credential-carrying environment variable; word-like
  values and `host:port` are out of scope. Revisions that start with '-' are
  refused before git runs. `code-review` carries the evidence ladder;
  `diagnosing-bugs` the attack-the-premise rule; `skills-provenance` the
  revoked-sources list.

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
- Consistency checks 13-15 (skill frontmatter spec conformance, personal
  absolute paths, skill bundle imports) and the anchored/symbol references of
  check 2 are in place (2026-12-26); the catalog
  `docs/guides/consistency-checks.md` sections 13-15 carry their mechanics and
  limits. Three audit tools stand beside them: `scripts/validate_findings.py`,
  `scripts/journal_claims.py`, `scripts/route_eval.py` with the routing prompt
  corpus. The lexical baseline of `scripts/route_eval.py` admits a load only on
  a clear winner (at least 3 shared tokens and 3 times the runner-up, a margin
  set from the direct set): the gate passes (direct top-1 16/16, paraphrased
  14/16, holdout 10/13 top-1 and 12/13 top-3, zero wrong loads).
- Consistency check 12 (documented commands and check count) and the ledger
  `aged` state are in place (2026-12-25); the check catalog
  `docs/guides/consistency-checks.md` section 12 is the authority for its
  mechanics and limits. The four library notes from the round-7 reviews are
  closed: flag forms follow argparse (`-kFoo`, `-k=Foo`, clusters, `=value`
  on a no-value flag rejected, `-h=value` rejected), the partitive list is
  extended, `unittest.main` is detected through import aliases. Declared
  limits: abbreviated long flags, a lone `-`, a negative number token, a
  value-taking flag last with no value, name-based `unittest.main` detection
  (a local `def main()` shadows the import).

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
