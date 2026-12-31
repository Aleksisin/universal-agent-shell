# universal-agent-shell

**A portable working envelope for AI coding agents in any repository.** One
rulebook, fixed adapters for Claude Code, Codex CLI and Hermes Agent, lifecycle
hooks, role definitions, fifteen consistency checks, a governance gate pinned to
an exact commit SHA, and a reporting layer — whichever model or CLI runs the
session today.

![universal-agent-shell — the whole structure](docs/guides/diagrams/shell-architecture.svg)

*The structure map, shown above as a static SVG. The interactive version is
[`shell-architecture.html`](docs/guides/diagrams/shell-architecture.html):
nineteen clickable zones that open ten detail tables, one per layer (zones of
the same layer share a table). Every number the page prints is checked by
`tests/test_agent_surface.py`: counters are re-derived from the tree, fixed
identifiers (exit codes, check numbers, the marker, the license) are pinned
literals, and the static SVG must be the page's own SVG with the click
handlers removed plus an XML header with width and height, a font style block, a dark background
and a replaced footer hint (the transform the test applies). Counters that would differ in an
adopted copy are not printed: `reports/` and the minimal project skeleton are named, not
counted, so the same cell holds in the shell repository and in any adopted project.*

## At a glance

| | |
|---|---|
| **What** | a process layer for AI coding agents: rulebook, adapters, guards, checks, gate, reporting |
| **For** | any repository worked on by Claude Code, Codex CLI or Hermes Agent — and by humans beside them |
| **Not** | a product, a framework, a cloud service, or a prompt collection |
| **Runtime** | Python 3.10+; the contour is standard library only (one optional skill validator needs PyYAML); no network |
| **Install** | `python scripts/adopt_shell.py --target /path/to/project --hooks` (preview), then the same with `--approve <digest>` |
| **Version** | 0.2.0 (`VERSION`) |
| **License** | AGPL-3.0-only |

## What it is

A portable working envelope for AI coding agents in any repository. It carries
the process, not the product: a rulebook, per-environment adapters, role
definitions, guards, a consistency contour, a governance gate and a reporting
layer. Nothing in it knows a domain.

The shell answers four questions every repository with an agent keeps
re-inventing:

1. **What are the rules?** One rulebook, `AGENTS.md`, loaded by every session
   first, ending with the load marker `SHELL-RULEBOOK-LOADED-1`.
2. **Who may do what?** Nine role carriers with fixed tool rights; read-only
   roles have write tools closed by the toolset, the five with a shell carry
   the ban as a working rule.
3. **How is a change checked?** Fifteen consistency checks, a six-step
   pre-commit ritual, a nine-stage acceptance gate — all local, all runnable
   with plain `python`.
4. **Who signs off?** A deterministic governance gate: every change gets a
   risk class, review artifacts are bound to the exact commit SHA, and
   `MERGE_DECISION` is `ALLOWED` only when the required evidence exists.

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
| `.hermes-plugin/` | the Hermes Agent plugin: `plugin.yaml` plus `__init__.py` that registers the `using-universal` entry skill, injects the session bootstrap, and adds a repeated-call reminder after three identical tool calls |
| `.githooks/` | `pre-commit`, `pre-merge-commit`, `prepare-commit-msg` → `tests/precommit.py`; fail-closed |
| `tests/` | the contour: `check_consistency.py` + `cc/` (fifteen checks), `precommit.py`, `acceptance_gate.py`, the guard tests |
| `risk_engine/`, `policy/` | governance: risk classification, review artifacts, `governance_check`, `artifact_draft`, the invariant registry and the artifact schema |
| `docs/` | `handoff/` (state, changelog, rules, mirrors), `decisions/` (ADR template + ADR-0001..0005), `guides/` (index in `docs/guides/README.md`), `guides/diagrams/` (the structure map), `out-of-scope/` |
| `scripts/` | `adopt_shell.py` (install into a project), `new_project.py` (a new project with the shell), `new_feature.py` (create a feature folder), plus the verification and audit tools |
| `templates/` | `project-min/`: a minimal project skeleton; `feature/`: six feature folder templates (REQUEST, RESEARCH, MAP, TICKET, PLAN, IMPLEMENT) |
| `reports/` | shell-build history only (not copied on adoption): the ratified task, the report, the verification record and the review rounds |

## Quick start

Four commands from the shell's root; adoption is two-phase — the first prints
the approval digest, the second applies it:

```sh
python scripts/adopt_shell.py --target /path/to/project --hooks
python scripts/adopt_shell.py --target /path/to/project --hooks --approve <digest>
cd /path/to/project && python tests/check_consistency.py
python tests/acceptance_gate.py
```

For a brand-new project: `python scripts/new_project.py /path/to/project --name my-project`.

## Adoption

Full procedure, including the skills fan-out and the first-commit ritual:
`docs/guides/adoption.md`. In short: copy or `adopt_shell.py`, enable the hooks
with `git config core.hooksPath .githooks`, run the consistency check, write the
first state and journal entry, commit.

## How the parts hold

- **Rulebook** — `AGENTS.md` is the single carrier of the working rules; every
  adapter imports it rather than copying it.
- **Path-scoped rules** — `.claude/rules/` loads a rule only when its path
  pattern matches the file in hand.
- **Hooks** — six lifecycle hooks: two `PreToolUse` guards (secrets, control
  plane), a `Stop` guard against silent weakening, `SessionStart`,
  `SubagentStop` and `PreCompact`.
- **Consistency checks** — fifteen checks over the tracked text: rulebook
  marker, file-name references, ADR number uniqueness, configuration
  mirrors, skills inventory, role rights, guard registration, EOL canon,
  snapshot hygiene, guide reachability, skills manifest, documented commands
  and check count, frontmatter spec conformance, personal absolute paths,
  bundle imports.
- **Governance gate** — `risk_engine/governance_check.py` classifies a diff by
  `policy/invariants.json`, requires review artifacts bound to the exact
  commit SHA, and prints `MERGE_DECISION: ALLOWED` or `BLOCKED`.
- **Reporting layer** — `docs/handoff/state.md` (snapshot) and
  `docs/handoff/changelog.md` (append-only journal) carry what the next session
  needs without re-deriving it.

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
