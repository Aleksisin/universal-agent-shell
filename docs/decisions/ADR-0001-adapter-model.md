# ADR-0001: The adapter model — one original, one read-only adapter, no byte mirror

- Status: accepted
- Date: 2026-12-20
- Deciders: the shell's maintainers

## Context

The shell has to work under several agent environments on one machine:
Claude Code, OpenAI Codex CLI, and Hermes Agent (a desktop/CLI agent with its
own profile and skills directory). Each environment reads its own files in
its own format: `.claude/` carries agents as markdown with YAML frontmatter,
`.codex/` carries agents as TOML, Hermes reads skills from a profile
directory outside the repository.

Two temptations exist and both were rejected by observation. The first is to
mirror every file byte-for-byte into every environment: the formats differ
(markdown vs TOML, JSON hooks vs a `hooks.json` wrapper), so a byte mirror is
impossible and a "close enough" copy is a second source of truth that goes
stale silently. The second is to let every environment edit: then a change made
under Codex lands in a derivative that the next Claude Code session overwrites.

The permissions differ too: Codex CLI is configured here with a read-only
sandbox and an approval policy, so it can analyse but not edit; Claude Code is
where edits happen; Hermes works through its profile and its skills junction.

## Decision

1. **Claude Code is the original.** `.claude/` is the canonical carrier of
   agents, commands, hooks, settings and skills. Edits of the adapter layer
   happen there.
2. **Codex is a read-only adapter.** `.codex/` carries a `config.toml`, a
   `hooks.json` wrapper around the same guard scripts, agent definitions in
   TOML, and Starlark rules. Its agents are read-only (no write tools), and
   its committed default is `sandbox_mode = "read-only"` with
   `approval_policy = "on-request"`.
3. **Hermes is a profile, not an adapter directory.** It reads the skills
   through a junction into its profile
   (`%LOCALAPPDATA%/hermes/skills/productivity/<name>`), with
   `.claude/skills/` remaining the canonical source.
4. **No byte mirror between environments.** A mechanism that is shared
   (the secrets guard, the rulebook) is *delegated*: the Codex hook calls the
   canonical script, and `AGENTS.md` is discovered natively by both. Anything
   that cannot be delegated is written for its environment, in its format, and
   declared as such.
5. **The rulebook is one file.** `AGENTS.md` at the repository root is the
   single normative source; `.claude/CLAUDE.md` imports it instead of
   restating it.

## Consequences

- A change to a shared mechanism is made once, in `.claude/`, and both
  environments see it through delegation.
- `.codex/` can drift in shape without being a copy defect, because it is not
  a copy. What must stay in sync is the *contract* (which roles exist, which
  guard protects which names), and that is checked by the consistency run,
  not by a byte comparison.
- Codex cannot be used for edits by default; a writing task under Codex needs a
  worktree and explicit sandbox flags, not an edit of the committed config.
- A new environment is added by writing its adapter and declaring it in
  `docs/handoff/mirrors.json` if it mirrors anything; deleting an adapter is a
  declared change, not a silent directory removal.

## Alternatives considered

- **Byte mirror with a generator.** Rejected: the formats differ; a generator
  would be a second implementation of each file, and its output would be the
  thing reviewed instead of the source.
- **One writable environment per machine, chosen by config.** Rejected: the
  read-only default is a safety property, not a preference, and the agent that
  can write also has the guard disabled by the same act.
