# Permissions and hardening

The committed `.claude/settings.json` carries what is correct on every
machine; `.claude/settings.local.json` (gitignored) carries what widens
rights for one installation. This guide lists the optional hardening
settings and the limits of each mechanism.

## What the shell sets

- `permissions.deny`: the secret files and the control plane (settings,
  hooks, git hooks, governance engine, policy, the consistency entry points,
  the guard config) are closed for `Edit` and the secret files for `Read`.
- `permissions.ask`: the git operations that rewrite the tree or the history
  (`push`, `reset`, `checkout`, `clean`, `stash`, `rebase`, `merge`,
  `commit --amend`) and destructive shell commands (`rm`, `rmdir`, `shred`,
  `unlink`, `dd`, `mkfs`, `fdisk`, `chmod`, `chown`, `kill`, `killall`,
  `pkill`, `pip`, `pip3`).
- `permissions.disableBypassPermissionsMode: "disable"` prevents the bypass
  mode from being activated in this repository.
- `plansDirectory: "./.claude/plans"` keeps plan files inside the gitignored
  local directory; `respectGitignore: true` keeps gitignored files out of
  search and completion.
- Hook entries are fail-closed: a `sh` launcher resolves an interpreter and
  exits 2 when none is found.

## Optional: confine writes to the working directories

    "permissions": {
      "blockReadsOutsideWorkingDirectories": true,
      "blockWritesOutsideWorkingDirectories": true
    }

`blockWritesOutsideWorkingDirectories` refuses `Write`, `Edit`, and
`NotebookEdit` outside the working directory and the listed
`additionalDirectories`, in every permission mode. It is a hard boundary:
an adoption script that writes into a sibling scratch project would be
refused unless that directory is listed in `additionalDirectories`. Enable
it when the session works inside one repository and does not need to write
elsewhere; list the extra directories explicitly.

## Optional: sandbox

    "sandbox": {
      "enabled": true,
      "failIfUnavailable": true,
      "excludedCommands": ["git"],
      "network": { "allowedDomains": ["github.com", "pypi.org"] }
    }

The bash sandbox isolates filesystem writes and network egress. It is
available on macOS, Linux, and WSL2; on native Windows it does not start,
and `failIfUnavailable: true` would then refuse every command. Enable it on
the platforms that support it, with the domain list the project needs.

## Limits

- A permission rule of one environment is not a boundary of the next; the
  Codex adapter carries its own mechanisms (`.codex/rules/`).
- A prompt instruction is advisory; a deny rule is enforced by the harness.
  Where a rule must hold even when the model is wrong, it is carried by a
  deny rule or a hook, not by a sentence.
- The secrets guard matches argument text only; indirect access passes by
  (`.claude/rules/adapters.md`). Its second axis refuses a verbatim credential
  value of a credential-carrying environment variable in a Bash, Grep or Glob
  argument (the variable is named, the value is not printed). Secrets are
  protected by working rules. Both hooks take `SHELL_GUARD_MODE=audit|simulate`
  to record instead of refusing; an unknown value enforces.
- Attribution of commits and pull requests is controlled by `attribution`
  in the settings (`"commit": ""` hides the co-author trailer); the shell
  leaves the default and lets the adopting project choose.
