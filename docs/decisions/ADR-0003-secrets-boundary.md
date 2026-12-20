# ADR-0003: The secrets guard is accident protection, not a boundary

- Status: accepted
- Date: 2026-12-20
- Deciders: the shell's maintainers

## Context

The shell carries a PreToolUse hook, `.claude/hooks/secrets_guard.py`, that
refuses a tool call whose argument text names a protected file. The protected
names live in `.claude/guard-config.json`:

    {"protected": [".env", ".claude/settings.local.json", ".session",
                   "secrets/", "credentials"]}

Matching is case-insensitive on the argument text, and a match exits with code
2. `.codex/hooks/secrets_guard.py` delegates to the same script.

A guard of this shape is easy to over-claim. It reads text, so it cannot see a
secret reached through a variable, a spliced name, a copy under another name, an
encoding, or a different working directory. It also cannot decide intent: a
legitimate command that merely mentions `.env.example` looks the same as one
that reads `.env`.

The question a project must answer is what this hook *is*: a security boundary
that may be relied on, or a barrier against accidents that must be backed by
working rules.

## Decision

1. **The guard is protection against accidents.** It catches the ordinary
   mistake — a broad `grep`, a `cat` of the wrong file, a tool that walks into
   a secrets directory. It is not a boundary and nothing is protected *because
   the hook exists*.
2. **The boundary is the working rules and the human barrier.** The rulebook
   forbids reading or searching a file named in the "Secret files" slot;
   secrets stay out of the repository by `.gitignore`; the human decides what
   leaves the machine.
3. The protected list is data, not code: it is read from
   `.claude/guard-config.json` relative to the repository root, with a
   built-in fallback list when the file is missing. Widening it is a config
   edit, not a hook edit.
4. The hook **fails closed**: if it cannot read its configuration or an
   internal error occurs, it refuses rather than allowing the call.
5. The sanctioned route when the guard falsely refuses an innocent call is
   the file tools (Read/Edit/Write) instead of the shell and search: the hook
   hangs on shell/search calls, and access through the file tools to a
   non-secret file passes it by.

## Consequences

- A guard test exists and includes negative cells: a call naming a protected
  file is refused, a call naming an innocent file is allowed, a missing
  config falls back, and a malformed config refuses. `tests/test_secrets_guard.py`
  is the carrier.
- No document promises that secrets cannot leak. The honest sentence is "the
  hook catches the accident; the rules and the human are the boundary", and it
  is the sentence the rulebook uses.
- A second guard is not added for each new secret location: the config list is
  extended, and the reason is recorded.

## Alternatives considered

- **Treat the hook as a boundary and relax the rules.** Rejected: the hook
  matches text, and every bypass is a rename away. The rules would be relaxed
  for a protection that is not there.
- **No hook at all.** Rejected: the ordinary mistake is real and cheap to
  catch, and a refusal that names the file is better than a `cat` that prints a
  credential into a transcript.
