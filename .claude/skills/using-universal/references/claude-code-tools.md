# Claude Code tool mapping

Skills speak in actions; on Claude Code they resolve to:

| Action | Claude Code tool |
|---|---|
| Read a file | `Read` |
| Create or overwrite a file | `Write` |
| Targeted edit | `Edit` |
| Run a command | `Bash` |
| Search contents / files | `Grep` / `Glob` |
| Dispatch a subagent | `Task` (or the agent role) |
| Track todos | `TodoWrite` |
| Invoke a skill | the Skill tool or the skill's `/name` command |

The instructions file is `AGENTS.md`, imported by `.claude/CLAUDE.md`.
