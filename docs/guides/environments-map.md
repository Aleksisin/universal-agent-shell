# Environments map: agents, commands, permissions, profiles

How the agent environments work on this tree: the role carriers, the commands,
the permission configs, the profiles. Not normative — on conflict with
`AGENTS.md` ("Roles and rights"), `docs/handoff/mirrors.json` or the adapter
files, they are correct, not this file.

## The three environments

| Environment | Project layer | Rule |
|---|---|---|
| Claude Code | `.claude/` — the ORIGINAL | edits happen only here |
| Codex CLI | `.codex/` | `config.toml`, mirrored agents, the secrets-guard hook wrapper, Starlark rules; read-only by default |
| Hermes Agent | none in the tree — its profile and skills junction | works through its own profile; skills are junctions of `.claude/skills/` |

There is no mirror pair between the environments: the mechanisms differ, so
they are not copies of each other (ADR-0001). The mirror discipline stays as a
class: a mirror declared in `docs/handoff/mirrors.json` must match, and a
mirror *not* declared is a divergence, not an exception (ADR-0002). The
manifest starts empty (`mirror_roots` and `pairs` are `[]`).

Hermes is the fourth kind of participant: no adapter files of its own. Its
profile lives outside the repository (`%LOCALAPPDATA%/hermes/profiles/<name>/`)
and reads skills through junctions into `%LOCALAPPDATA%/hermes/skills/`. The
Hermes kanban (`HERMES_KANBAN_TASK` in the environment) is how a window is
named in the claim channel; it does not give the tree any files.

## The role carriers

Nine roles in `.claude/agents/<name>.md`: `architect`, `reviewer`,
`reviewer-delta`, `skeptic`, `maintainer`, `release`, `doc-guardian`,
`security`, `test-engineer`.

| Role | One line |
|---|---|
| `architect` | boundaries, sources of truth, "is an ADR needed" |
| `reviewer` | senior diff review before merge |
| `reviewer-delta` | delta review after fixes — named findings only |
| `skeptic` | the red team: proves the solution wrong (clean clone, power loss, races) |
| `maintainer` | sanitation: dead code, unused imports |
| `release` | release acceptance: the runs, the clean clone |
| `doc-guardian` | the knowledge layer: documentation corpus, ADR discipline |
| `security` | the secrets guard surfaces, role rights |
| `test-engineer` | a red test before the edit, a named failure reason |

A role is a reader: findings live in working output, the main session carries
them, and the role that shaped a decision does not verify it.

## The commands

`.claude/commands/*.md` are the operator's shortcuts. They are prompts, not
programs: each names a role and the shape of the work it launches.

## The hooks

| Hook | Environment | What it does |
|---|---|---|
| `.claude/hooks/secrets_guard.py` | Claude Code (PreToolUse) | refuses a call whose argument text names a protected file or carries a credential value of a credential-carrying environment variable (variable named, value not printed); list from `.claude/guard-config.json`, exit 2 on match; `SHELL_GUARD_MODE=audit` records instead |
| `.claude/hooks/governance_pretooluse.py` | Claude Code (PreToolUse) | the control-plane guard: warns/refuses on a call that would edit a governed path without a review artifact |
| `.claude/hooks/governance_stop.py` | Claude Code (Stop) | the anti-cheat: suppressed checks, weakened tests, empty stubs block completion |
| `.codex/hooks/secrets_guard.py` | Codex | delegates to the canonical guard |

Hooks are advisory-shaped but load-bearing: their verdicts feed the gate's
evidence. They fail closed: an unreadable config or an internal error is a
refusal, not an allow. In `.claude/settings.json` each hook command is a
POSIX `sh` launcher that resolves `python3` or `python` by running it and
exits 2 (the blocking code) when no interpreter is found; the git hooks in
`.githooks/` do the same and exit 1. A malformed `.claude/guard-config.json`
is a refusal, not a silent fallback to the built-in list.

## The permission surface

- `.claude/settings.json` — the committed permissions and hook registrations.
- `.claude/settings.local.json` (gitignored) — the local permissions.
- `.claude/guard-config.json` — the protected-name list the guard reads.
- `.codex/config.toml` — `sandbox_mode = "read-only"`, `approval_policy =
  "on-request"` by default.

## Role rights mechanisms

Rights are carried in three places, and each has one job:

1. **The frontmatter `tools` line** of a role carrier (`Read, Grep, Glob` for a
   read-only role) is the declaration.
2. **The environment's own permission config** (`settings.json` for Claude
   Code, the sandbox and approval policy for Codex) is the enforcement.
3. **Consistency check 6** compares the two: a role that declares a tool it is
   not allowed, or a read-only role that gained `Bash`, is red.

A role with `Bash` states that the shell is for read-only commands only. The
declaration is not the enforcement: a model can run a write through a shell, and
that is what review and the governance hooks are for.

## Rebuild rule

On any structural change (a new role, a new environment, a mirrors change) this
guide is edited first; the adapter files are its projections.
