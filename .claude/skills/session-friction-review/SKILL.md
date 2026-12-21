---
name: session-friction-review
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: Review finished AI sessions for friction — failed tool calls, retries, user interruptions, course corrections — and turn recurring pain into shared learnings or skills. Use after a completed work window, for a retrospective or weekly review, when the user asks what the team learned, or when a session felt like a fight.
---

# Session Friction Review

Rank recent sessions by *friction*, not volume: a long-but-routine session
(many tool calls, zero errors, zero interventions) is NOT a learning; a
short brutal one is. Concept adapted from Tencent TeamAI's friction-based
share-learnings, reworked for this machine: Hermes (`state.db`, root +
profiles) and Claude Code (`~/.claude/projects/<dir>/*.jsonl`).

## Procedure

① **Scan.**

```
python <skill-dir>/scripts/friction_scan.py --top 10 --days 14
```

Narrow with `--project <name>` (matches Claude project
dirs and task text), `--json` for machine output. Signals per session:
**E** failed tool calls (Hermes: JSON result with `error` / non-zero
`exit_code`; Claude: `is_error: true`), **I** "Request interrupted" events
(Claude), **U** course corrections (user messages beyond the first).

② **Read the top sessions.** Claude: open the printed `.jsonl` path.
Hermes: `session_search(session_id=...)` or
`hermes sessions export --session-id <id> --format md`.

③ **Classify each friction cluster.** Bug fixed non-obviously / process
gap / tool quirk / user preference / one-off noise. Only the first four
are learning candidates; one-offs are not.

④ **Propose.** For each keeper: a `team-learnings` add (draft, cite the
session as `source`) or an update to an existing skill. For a governed project,
normative conclusions still go through the project's own flow (ADR,
document control) — the learning links to that flow, it does not replace
it.

⑤ **Report.** Table: session — friction signals — what happened —
proposal. Promote stays a human decision; propose, don't execute.

## Pitfalls

- Friction ≠ volume. Never propose from session length or token count.
- Secrets: session dumps contain tokens/keys (keypool, proxies). Redact
  before writing any learning; cite the session by id/path instead of
  pasting raw excerpts.
- Windows paths: pass `C:/...` style to the script from bash — MSYS
  `/c/...` is not translated for native Python.
- Hermes DBs are live (WAL). The script opens read-only and skips a busy
  DB with a warning; do not retry-loop a locked DB.

## Verification

Scan exits 0 and prints a totals line (DBs/files actually read); the top
list is non-empty for the requested window; every proposal cites a
session id or file path that exists on disk.
