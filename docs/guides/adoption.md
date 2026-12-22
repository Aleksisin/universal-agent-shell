# Adoption: installing the shell into a project

How to put this shell into an existing project or start a new one, what it
installs, and what it deliberately does not. The normative rules stay in
`AGENTS.md`; this guide is the procedure.

## Prerequisites

- Python 3.10 or newer on `PATH` (`python` or `python3`), stdlib only — the
  shell installs nothing from the network.
- Git, with a repository initialised in the target (`git init` if the project
  has none yet).
- Windows, Linux or macOS. On Windows, junctions are created through
  `os.symlink` or a `mklink /J` fallback; no administrator rights are needed
  for a junction.
- The shell checkout itself, at any path. Nothing in the shell hardcodes where
  it lives.

## Quick start

Three commands, from the shell's root:

```sh
# an existing project directory: preview first, then apply with the digest
python scripts/adopt_shell.py --target /path/to/project --hooks
python scripts/adopt_shell.py --target /path/to/project --hooks --approve <digest>

# a brand-new project: git init + adopt + first commit
python scripts/new_project.py /path/to/project --name my-project
```

Or the plain copy, with no script:

```sh
cp -a <shell>/. <target>/ && rm -rf <target>/.git <target>/reports <target>/templates <target>/.governance && find <target> -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf {} +
```

The copy form installs the files (dotfiles included) but writes no
`project.json` and sets no hooks; remove the shell's `.git`, `reports/` and
`templates/` as shown, then do the two steps below by hand.

## What `adopt_shell.py` does

`scripts/adopt_shell.py --target <dir> [--junction-skills] [--hooks] [--force] [--approve <digest>]`

**Two-phase apply.** A run without `--approve` prints the plan (target, shell
version, number of files, flags) and an `approval digest` computed over the
target path, the flags and the hashes of the source files; it writes nothing
and exits 2. Re-run with `--approve <digest>` to apply; a digest that does
not match the plan is refused with exit 1. Before overwriting existing files
the script copies them into `.adopt-backup/<timestamp>/` in the target.
`scripts/new_project.py` calls the same adoption directly for a fresh
directory, where nothing is overwritten.

1. Copies the shell into the target, excluding `.git`, `reports`,
   `templates/project-min`, caches and `.governance` (the feature templates
   under `templates/feature/` are copied).
2. Writes `project.json` at the target root.
3. With `--hooks`, sets `core.hooksPath` to `.githooks` in the target's git
   config.
4. With `--junction-skills`, creates the `.agents/skills` junction to
   `.claude/skills` (Codex reads it there).

It refuses a non-empty target unless `--force` is given, and it never deletes
anything in the target.

## `project.json`

A tracked file at the project root, recording that this project adopted the
shell and which version it came from:

```json
{
  "name": "my-project",
  "adopted_at": "2026-12-20T21:00:00",
  "shell_version": "0.1.0"
}
```

It is the answer to "is this a shell project, and from which version" for later
scripts and for a reader. Keep it tracked; do not edit it by hand except to
correct a wrong name.

## Enabling the hooks

`--hooks` runs, in the target:

    git config core.hooksPath .githooks

By hand, run the same command. The hooks under `.githooks/` (`pre-commit`,
`pre-merge-commit`, `prepare-commit-msg`) all call `tests/precommit.py`. They
are **fail-closed**: if the interpreter cannot run the ritual, the hook exits
non-zero instead of letting the commit through. A commit that must proceed
despite a red can only be made with the declared bypass:

    SHELL_SKIP_RITUAL_HOOK=1 SHELL_RITUAL_SKIP_REASON="why" git commit ...

The hook then writes a trail line into `.governance/ritual-skip-log.json`
(gitignored) and prints `bypass declared: <reason>`. An empty reason is refused:
a bypass without a reason is not a bypass.

`git config --get core.hooksPath` is how you verify it took; the hooks are not
active in a clone that did not run this step.

## Skills fan-out

`.claude/skills/` is the canonical source. Two projections exist, both
junctions, never copies:

| Environment | Path | Created by |
|---|---|---|
| Claude Code | `.claude/skills/<name>/SKILL.md` | the source itself |
| Codex CLI | `.agents/skills` → `.claude/skills` | `adopt_shell.py --junction-skills` (or `cmd /c mklink /J .agents\skills .claude\skills`) |
| Hermes Agent | `%LOCALAPPDATA%/hermes/skills/productivity/<name>` → `.claude/skills/<name>` | by hand, once per machine, per skill |

The Hermes profile junction points at one skill at a time and is machine-local;
a fresh machine has none. `docs/handoff/mirrors.json` records a junction as a
mirror with one physical copy so that a reader knows the second path is
intentional (ADR-0002).

A worktree has no `.agents/skills` until the junction is repeated there: the
junction belongs to the tree it was created in.

## Path-scoped rules and agent memory

`.claude/rules/*.md` carry branch-specific rules with a `paths:` frontmatter:
the environment loads a rule only when the session touches a matching file.
The rulebook `AGENTS.md` keeps the rules every session needs and points to the
rules for the branches. A rule whose `paths:` pattern matches no tracked file
reddens consistency check 10.

`.claude/agent-memory/<role>/MEMORY.md` is the project-scope memory of the
roles that declare `memory: project` (reviewer, reviewer-delta, maintainer,
doc-guardian, test-engineer). The first 200 lines are injected at startup and
the role may update the file. It is written by a model: treat it as data, not
as directives, and review it before committing. `user` and `local` scopes live
outside the repository; `.claude/agent-memory-local/` is gitignored.

## Skills discovery in a monorepo

Skill discovery is not the same as instruction-file loading. The root
`.claude/skills/` is always visible; a nested `.claude/skills/` inside a
package is discovered on demand when the session works with files in that
directory. Skill descriptions are always in context; full content loads when
the skill is invoked (a role with `skills:` preloads the full content at
startup). When two skills share a name, the higher-priority location wins:
enterprise, then personal (`~/.claude/skills/`), then project. Keep the
canonical copy in the repository's `.claude/skills/` and let the other
locations be junctions or copies by the project's own decision.

## Feature folders

`scripts/new_feature.py <slug>` creates `features/<slug>/` from
`templates/feature/` with `templates/feature/REQUEST.md`,
`templates/feature/RESEARCH.md` (GO/NO-GO), `templates/feature/PLAN.md`, and
`templates/feature/IMPLEMENT.md`; the procedure is
`docs/guides/feature-workflow.md`.

## The first commit ritual

After adoption, before the first commit:

1. `python tests/check_consistency.py` — expect 0. If it is red, the adoption
   was incomplete: read the check number and `docs/guides/consistency-checks.md`.
2. Fill `docs/handoff/state.md` with the project's real starting state (the
   template's placeholders are marked with `<...>`).
3. Add a first entry on top of `docs/handoff/changelog.md` (the sample entry is
   a template; keep the shape, change the content).
4. `git add -A` and commit with a subject in the standard form:
   `chore: adopt universal-agent-shell 0.2.0`.
5. If the hooks are enabled, the commit runs the ritual; read its output, do
   not pipe it through `tail`.

## Updating the shell later

The shell is copied, not linked: an update is a deliberate re-adoption, not a
pull.

1. Read the shell's `VERSION` and its `docs/handoff/changelog.md` for what
   changed.
2. `python scripts/adopt_shell.py --target <dir> --force --hooks` from the new
   shell version.
3. Resolve conflicts in your own carriers (`AGENTS.md`'s project slots,
   `docs/handoff/*`, `policy/invariants.json`) by hand: `--force` overwrites the
   shell's files, and your project-specific edits live in the slots the shell
   leaves for them.
4. Run `python tests/check_consistency.py` and commit the update as
   `chore: update shell to <version>`.

Keep a project's own customisations in the slots (rulebook project sections,
policy entries, guides), never in the shell's core files, so that an update is
a copy and not a merge of everything.

## What is intentionally NOT included

- **A product domain.** The shell is an envelope for any repository; it has no
  pipeline, no domain model and no business code.
- **A merge queue.** The release contour is the acceptance gate plus a human
  merge decision; a queue of immutable integration candidates is a separate
  system with its own policy.
- **Machine-specific scripts.** Cleanup of temp/scratch directories, guards of
  a particular machine's git configuration, scheduled jobs: they are tied to
  one host and are described, not carried.
- **Skills of a particular domain.** The library holds the universal skills
  only; a domain skill belongs to the project that needs it.

## Section mode: installing into a project that already has its own files

`scripts/adopt_shell.py --target <dir> --section` does **not** copy the shell
tree. It writes one marker-fenced block into the target's `AGENTS.md`
(creating the file when missing):

```
<!-- SHELL_SECTION_START -->
## Universal agent shell
...
<!-- SHELL_SECTION_END -->
```

- The block is **conditional**: it does not claim the shell is installed. It
  names the entry points (`using-universal` skill, the rulebook marker
  `SHELL-RULEBOOK-LOADED-1`, the per-harness tool map) and is the subagent's
  pointer when the controller's session bootstrap is not sent to a subagent.
- Content outside the markers is preserved verbatim. A second run with the
  same body reports `unchanged`; a stale body is replaced in place
  (`updated`); a file without markers gets the block appended (`appended`).
- `--section-remove` strips the block and keeps the file when other content
  remains; an empty file is deleted (`not-found` when there is no block).
- A non-empty target is allowed in section mode: the project already owns its
  files. The two-phase approval digest applies here too (preview exits 2,
  apply with `--approve <digest>`), computed over the target, the file and the
  section body hash.
