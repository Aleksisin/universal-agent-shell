# Codex CLI adapter

How to run OpenAI Codex CLI against this repository. The adapter's contract and
the decision live in ADR-0001; this guide carries the machine-local steps that
cannot live in tracked files.

## What is already wired

- **Instructions.** Codex discovers `AGENTS.md` at the repository root
  natively — no carrier file is needed. The cap `project_doc_max_bytes` in
  `.codex/config.toml` is raised so the whole rulebook fits; if the rulebook
  outgrows the cap, the rules are silently truncated, so raise the value when
  you grow the rulebook.
- **Agents.** Custom agents under `.codex/agents/*.toml` mirror the project's
  roles. They are read-only and inherit the session model.
- **Guard.** A PreToolUse hook denies a tool call whose arguments name a
  protected file (the secret-files slot of the rulebook). Starlark rules under
  `.codex/rules/*.rules` raise a human-approval prompt for the stop-invariant git
  operations (`git push`, `git reset`, `git checkout`, `git clean`, `git stash`,
  `git commit --amend`).
- **Default mode.** `sandbox_mode = "read-only"` and
  `approval_policy = "on-request"`: no tree edits without explicit permission.

## First run on a machine

1. Install Codex CLI and authenticate.
2. Verify the interpreter the hook needs: `python --version` from the
   repository root. The hook command is registered as
   `python .codex/hooks/secrets_guard.py`; on a machine where Python is only
   reachable through a launcher alias, either put Python on `PATH` or record
   your own variant in the local (untrusted-project) layer — the committed
   registration keeps the plain `python` form.
3. Start Codex **at the repository root**. Two mechanisms assume it: the hook
   command is registered root-relative, and the `AGENTS.md` discovery chain
   starts from the root. Starting in a subdirectory degrades both.
4. **Trust the project layer.** Codex asks on first run whether to trust this
   project's `.codex/` directory. Confirm: without trust, the config, the rules
   and the project agents do not load.
5. Review the hooks: run `/hooks` inside Codex, review the PreToolUse entry,
   and trust it. The hook is hash-pinned after your review; a later edit of the
   file asks for re-confirmation.

## The config keys

`.codex/config.toml`:

| Key | Value here | Why |
|---|---|---|
| `sandbox_mode` | `read-only` | the ANALYZE default: no edits without permission |
| `approval_policy` | `on-request` | a prompt instead of a silent refusal |
| `project_doc_max_bytes` | raised | the rulebook must fit whole |
| model and reasoning keys | as the machine provides | a session setting, not a contract |

Do not edit the committed defaults for one task: switch the sandbox per task
with CLI flags or a profile (`--sandbox workspace-write` plus an approval
policy), or use a worktree.

## The hooks wrapper

`.codex/hooks.json` registers the hook commands. The secrets guard there is a
wrapper, `.codex/hooks/secrets_guard.py`, that delegates to the canonical
`.claude/hooks/secrets_guard.py`: one implementation, two registrations. The
wrapper adds nothing to the matching; if it ever diverges from the canonical
script, that is a defect, not a feature.

## The agents

`.codex/agents/<role>.toml` carries the same role set as `.claude/agents/`,
one file per role, with `name`, `description` and a read-only tool set. The
contract between the two sets is checked as a mirror (ADR-0002): a role added
on one side and not the other is red.

## The rules

`.codex/rules/*.rules` are Starlark: they match a shell command and answer
`prompt` (ask the human) or `forbidden`. They cover the stop-invariant git
operations and the protected-file access the hook cannot see (a command built
from variables). They are a second line, not a replacement for the hook.

## The skills junction

Codex reads repository skills from `.agents/skills`. That directory is a
**junction** to `.claude/skills` (the canonical source):

```powershell
cmd /c mklink /J .agents\skills .claude\skills
```

Codex follows junctions, so the bytes are read through and no second source
exists. On a fresh clone the directory does not exist; create the junction the
same way. `.agents/` is gitignored. A worktree has no skills until the junction
is repeated there. If you must keep a local-only skills directory, create one
junction per canonical skill instead.

## What the guard does not cover

The same limits as every adapter's guard: it matches the text of a call's
arguments, so access through a variable, a spliced name, a copy under a
different name, or a different working directory passes by. Secrets are
protected by the rulebook's working rules and the human barrier; the guard is
protection against accidents (ADR-0003).

## Verification

After any edit of the adapter layer, from the repository root:

```sh
python tests/check_consistency.py
```

Check 4 (Configuration mirrors) and check 6 (Agent role frontmatter and rights)
are the ones that see the adapter; the acceptance gate runs the whole contour.
