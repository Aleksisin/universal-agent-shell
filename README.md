# universal-agent-shell

## What it is

A portable working envelope for AI coding agents in any repository. It carries
the process, not the product: a rulebook, per-environment adapters, role
definitions, guards, a consistency contour, a governance gate and a reporting
layer. Nothing in it knows a domain.

## Why

Every project reinvents the same service layer around its agent sessions, and
the copies drift from each other. This shell is that layer, assembled once and
meant to be copied into a project: one rulebook, one set of checks, one gate,
independent of which model or environment runs today.

## Folder map

| Path | What lives there |
|---|---|
| `AGENTS.md` | the rulebook: project slots, layers, roles and rights, parallel work, stop-invariants, reporting, untrusted input, context rules. Ends with the marker `SHELL-RULEBOOK-LOADED-1` |
| `.claude/` | the original adapter: `CLAUDE.md` (imports the rulebook), `settings.json`, commands, hooks (guards + lifecycle), 9 agent roles, the canonical skills, `rules/` (path-scoped rules loaded on matching paths), `agent-memory/` (project-scope role memory) |
| `.codex/` | the read-only Codex adapter: `config.toml`, `hooks.json`, agents in TOML, Starlark rules |
| `.githooks/` | `pre-commit`, `pre-merge-commit`, `prepare-commit-msg` → `tests/precommit.py`; fail-closed |
| `tests/` | the contour: `check_consistency.py` + `cc/` (fifteen checks), `precommit.py`, `acceptance_gate.py`, the guard tests |
| `risk_engine/`, `policy/` | governance: risk classification, review artifacts, `governance_check`, `artifact_draft`, the invariant registry and the artifact schema |
| `docs/` | `handoff/` (state, changelog, rules, mirrors), `decisions/` (ADR template + ADR-0001..0005), `guides/` (index in `docs/guides/README.md`) |
| `scripts/` | `adopt_shell.py` (install into a project), `new_project.py` (a new project with the shell), `new_feature.py` (create a feature folder) |
| `templates/` | `project-min/`: a minimal project skeleton; `feature/`: feature folder templates (REQUEST, research, plan, implement) |
| `reports/` | shell-build history only (not copied on adoption): the report and the ratified task |

## Quick start

Three commands from the shell's root:

```sh
python scripts/adopt_shell.py --target /path/to/project --hooks
cd /path/to/project && python tests/check_consistency.py
python tests/acceptance_gate.py
```

For a brand-new project: `python scripts/new_project.py /path/to/project --name my-project`.

## Adoption

Full procedure, including the skills fan-out and the first-commit ritual:
`docs/guides/adoption.md`. In short: copy or `adopt_shell.py`, enable the hooks
with `git config core.hooksPath .githooks`, run the consistency check, write the
first state and journal entry, commit.

## Why the harness matters

A prompt alone cannot isolate context, enforce a tool restriction, load a rule
by path, or run a hook before a call. The shell puts a rule where it holds even
when the model is wrong — a deny rule, a hook, a red-first cell — and keeps the
rulebook sentence for the honest case. The full table is
`docs/guides/harness.md`.

## Principles

- **One fact, one primary carrier.** A second copy is a place that will be stale.
- **Fail closed.** A hook that cannot run refuses; a check that cannot finish is not a pass.
- **Measure, don't recall.** A rule enters with its measured reason; a number enters with the command that produced it.
- **A guard that never failed guards nothing.** Every check has a negative cell.
- **The boundary is rules and the human, not the hook.** The secrets guard catches accidents (ADR-0003).
- **Declared, not excepted.** A mirror is in `docs/handoff/mirrors.json` or it is a divergence (ADR-0002).
- **The verdict belongs to the tree state it was made on.** Name that state.

## Status

Version 0.2.0, 2026-12-20 (`VERSION`). The shell is assembled and verified.
Repository: public, [github.com/Aleksisin/universal-agent-shell](https://github.com/Aleksisin/universal-agent-shell)
(published 2026-12-20).

- Build report and ratified task: `reports/` in the shell repository (not copied into adopted projects).
- CI: GitHub Actions is disabled on this repository (account billing); the
  local contour is the verdict — `python3 tests/acceptance_gate.py`.
- Provenance: [`PROVENANCE.md`](PROVENANCE.md)
- Contributing: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Security policy: [`SECURITY.md`](SECURITY.md)
- Code of conduct: [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)

## License

AGPL-3.0-only — see [`LICENSE`](LICENSE) and [`PROVENANCE.md`](PROVENANCE.md) for origin.
