---
paths:
  - ".claude/settings.json"
  - ".claude/guard-config.json"
  - ".claude/hooks/**"
  - ".codex/**"
  - ".gitattributes"
  - ".gitignore"
  - "docs/handoff/mirrors.json"
---
# Rules: permissions, guard, hooks, mirrors

Loaded when editing environment configurations.

## Permissions

What is correct on every machine lives in `.claude/settings.json`
(committed). What depends on the installation and widens rights lives in
`.claude/settings.local.json` (gitignored). Promoting a local permission
into the team file widens everyone's rights; it does not narrow one's own.
Destructive shell commands are in the `ask` list; the git operations that
rewrite the tree or the history are in `ask` as well. The optional hardening
profile (workspace write confinement, sandbox) is in
`docs/guides/permissions.md`.

## Secrets guard

A ban on reading the files named in the "Secret files" slot plus a hook
before shell commands run and before file searches (`Bash|Grep|Glob`);
matching is case-insensitive. A second axis matches credential VALUES: an
environment variable whose name carries a credential word (TOKEN, KEY, SECRET,
AUTH, ...) and whose value looks like a secret (8+ characters, a digit and a
letter, no path separator, no `${...}` placeholder, not a `host:port` form) is
refused when an argument of a Bash, Grep or Glob call carries that value as a
whole token; the refusal names the VARIABLE, never the value. Limit: only the
text of a call's arguments is matched, so indirect reading — through `workdir`,
a variable, name concatenation, encoding, a copy under another name — passes
by; Write and Edit arguments are not matched. Secrets are protected by working
rules; the guard protects against accidents. The sanctioned workaround for
false refusals is the file tools instead of the shell and `Grep` for
non-secret files. The protected list is `.claude/guard-config.json`, guarded by
check 7.

Both hooks (`secrets_guard.py`, `governance_pretooluse.py`) carry a mode lever:
`SHELL_GUARD_MODE=audit` (also `simulate`) appends what would have been
refused to `.governance/guard-audit.log` (gitignored) and lets the call pass;
an unset, empty or unknown value enforces (fail-closed).

## Hooks

Hooks are fail-closed: the settings entries resolve an interpreter through a
`sh` launcher and exit 2 when none is found. Registered lifecycle hooks:

| Event | Script | Purpose |
|---|---|---|
| `PreToolUse` | `.claude/hooks/secrets_guard.py` | deny calls naming a protected file |
| `PreToolUse` | `.claude/hooks/governance_pretooluse.py` | protect the control plane and the closed lists |
| `Stop` | `.claude/hooks/governance_stop.py` | remind about the ritual before a commit stops the turn |
| `SessionStart` | `.claude/hooks/session_start.py` | print the state header and the marker status |
| `SubagentStop` | `.claude/hooks/subagent_stop.py` | require a `VERDICT:` line from review roles |
| `PreCompact` | `.claude/hooks/pre_compact.py` | save a state snapshot before compaction |

The hook decision schema is `hookSpecificOutput.permissionDecision` for
`PreToolUse` and top-level `decision: block` for `Stop`/`SubagentStop`.
A malformed guard config is a refusal, not a fallback.

## Mirrors and adapters

The original lives strictly in `.claude/` and is edited only there. The
pairs "mirror — original — comparison mode" are declared in
`docs/handoff/mirrors.json`; a mirror not declared there is a divergence.
Texts are compared after newline normalization; a BOM is caught separately.
The Codex adapter carries its own hooks and rules; the mechanisms are
`docs/guides/environments-map.md` and `docs/guides/codex-adapter.md`.
