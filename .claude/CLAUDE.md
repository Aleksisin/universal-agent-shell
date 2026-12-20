# CLAUDE.md · universal-agent-shell

## The rules

@../AGENTS.md

**The load check is the session's first action.** At the end of the
rulebook stands the line `SHELL-RULEBOOK-LOADED-1`. Confirm it with one line
at the start of the work: "rulebook loaded, marker SHELL-RULEBOOK-LOADED-1"
— or, if the marker is not in the context, "no marker, reading the rulebook
as a file".

No marker means the import above did not substitute the content. Then read
`AGENTS.md` in the project root **in full** before doing anything else.
Retelling the rules from memory instead of reading is itself a rejection of
the rulebook.

The import path `../AGENTS.md` resolves relative to this file's directory
and leads to the repository root. The rulebook lives inside the repository,
under git and in the coverage of `tests/check_consistency.py`. Different
tools resolve the import path differently — observing the marker is the way
to notice that.

## Claude Code specifics

Below — only what other tools do not have.

**Skills** — `.claude/skills/<name>/SKILL.md`. The inventory is the closed
list `SKILL_RESPONSIBILITY` guarded by check 5 — not retold here: every
skill's description is its own frontmatter, the single source of that
contract.

**Commands** — `.claude/commands/`: `/express`, `/analyze`, `/sync`,
`/scaffold`.

**Subagent roles** — `.claude/agents/`: `architect`, `reviewer`,
`reviewer-delta`, `skeptic`, `maintainer`, `release`, `doc-guardian`,
`security`, `test-engineer` — the composition lives in the rulebook's
"Roles and rights" section. The originals live here; the Codex roles in
`.codex/agents/` are derived from this directory.

The initiative to launch roles and skills is declared by the rulebook,
section "Roles and rights"; here — only this environment's mechanism, which
others lack. A role is raised by the Agent tool, the role's directory name
is passed in the `subagent_type` field; a role's rights are set by the
`tools` whitelist in its frontmatter. A skill is loaded by the Skill tool by
the name of its `.claude/skills/<name>/` directory. Neither requires a
separate human permission.

**Permissions** — `.claude/settings.json` (the team file, committed) and
`.claude/settings.local.json` (local, in `.gitignore`). The secrets guard is
the `PreToolUse` hook on `Bash|Grep|Glob` declared in the team file; its
protected names are `.claude/guard-config.json`.

**Hooks** — `.claude/hooks/`: the secrets guard, the governance
pre-tool-use hook, and the governance stop hook. Registered in
`.claude/settings.json`; the stop hook blocks completion on the
quality-weakening class of the rulebook's "Stop-invariants".
