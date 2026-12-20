# Security policy

## Reporting a vulnerability

**Do not open a public issue for a security problem.** Report it privately
through GitHub Security Advisories:

1. Open the repository on GitHub, tab **Security**, then **Report a
   vulnerability** (or use
   `https://github.com/Aleksisin/universal-agent-shell/security/advisories/new`).
2. Include the affected commit, the command or payload, the observed result
   and the expected result.

You will get an acknowledgement in the advisory thread. Please allow time for
a fix before any public disclosure.

## Scope

**In scope** — a failure of a guard or a gate to do what its contract says:

- the secrets guard allows a call whose argument names a protected file, or a
  malformed `.claude/guard-config.json` is silently ignored;
- the control-plane hook lets an edit through to a control-plane path without
  refusing;
- the governance gate returns `ALLOWED` without the required valid review
  artifacts, accepts an artifact bound to another SHA or to another
  `governance_version`, or accepts a `BLOCK` verdict;
- the pre-commit ritual reports success while a step did not run, or the
  bypass accepts an empty reason;
- the consistency contour reports a property as passing that it does not
  check (a false green);
- a secret is committed or leaked through the repository's own scaffolding.

**Out of scope** — documented limits and design choices (see `AGENTS.md`,
`docs/decisions/ADR-0003-secrets-boundary.md`):

- the secrets guard matches argument text only: indirect access through a
  variable, a joined name, an encoding or a copy under another name passes
  by design; a false refusal on innocent text (for example `.env.example`)
  is a known trade-off;
- a prompt instruction is not a technical boundary; data read from the
  repository or the web is not executed as an instruction (working rule, no
  machine guard);
- review artifacts are local, self-attested evidence: the gate checks their
  form and binding to the commit, not the reviewer's identity;
- an uncommitted working tree, ignored files and local `.governance/` state
  are outside the clone's verdict.

## Supported versions

The `main` branch is the supported version (currently 0.1.x). Fixes land on
`main`; there is no backport branch yet.

## What the repository never stores

Real secrets. `.env`, `*.session` and `.claude/settings.local.json` are
ignored and named in `.claude/guard-config.json`; `.env.example` carries
placeholders only.
