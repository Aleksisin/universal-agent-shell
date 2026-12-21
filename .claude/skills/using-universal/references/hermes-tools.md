# Hermes tool mapping

Skills speak in actions; on Hermes Agent they resolve to:

| Action | Hermes tool |
|---|---|
| Read a file | `read_file` |
| Create or overwrite a file | `write_file` |
| Targeted edit | `patch` |
| Run a command | `terminal` |
| Search contents / files | `search_files` |
| Search the web / read a URL | `web_search` / `web_extract` |
| Dispatch a subagent | `delegate_task` |
| Track todos | `todo` tool |
| Invoke a skill | `skill_view("<name>")` |

An instruction file on Hermes is `AGENTS.md` in the project (and the profile
soul file when present). When a namespaced skill lookup fails, read the skill
file directly from `.claude/skills/<name>/SKILL.md`.
