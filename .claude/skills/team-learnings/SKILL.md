---
name: team-learnings
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Shared team learnings base across projects: record lessons, search before re-solving, promote proven ones into skills or ADRs, run maintenance. Use when asked to record a lesson, what we know about X, to turn it into a skill or ADR, or when a problem seems solved before."
---

# Team Learnings

A cross-project store of lessons learned. One markdown file per learning, YAML
frontmatter plus body, kept in a local git repository that serves as the
canonical copy. The loop is: learnings → recall → promote → maintenance. The
merge-request flow is replaced by local commits and a human promote decision.

The CLI lives with the learnings store, not inside this skill. Actions:

| Action | Command (`learnings` CLI) |
|---|---|
| Record | `add --title "..." --project <NAME> --tags a,b --source <session/path> --body-file f.md` |
| Search before solving | `search "waf short message"` (word scoring over title, tags, body) |
| Count a hit | `search "..." --hit L-0007` (bumps `uses`, records `last_used`) |
| Inspect | `show L-0007` · `list [--project X] [--status draft]` |
| Promote | `promote L-0007 --to skill --name my-skill` or `--to file --path <doc.md>` |
| Health | `maintenance` (stale drafts, orphaned promotes); `--apply` archives stale ones |

## Lifecycle

`draft` (confidence 30–50, evidence cited in `source`) → search hits bump
`uses` → promote when `uses >= 2` and `confidence >= 60`, confirmed by the
operator → skill / ADR / doc. The learning keeps `status: promoted` and
`promoted_to`. Maintenance archives drafts untouched for 14+ days.

## Promotion policy

- **`--force` is an operator decision, and the deviation is DECLARED in the
  learning itself.** The tool refuses `uses < 2` unless `--force` is given. A
  forced promotion is legitimate when the operator says so (a repeatable class
  measured three times in one window beats a hit counter), but the entry must
  carry the deviation, its ground, and the fact that hits were NOT padded.
- **Never raise `confidence` by hand-editing the frontmatter to reach the
  threshold.** A manual bump destroys the meaning of the metric: the number
  stops measuring evidence. Hits and confidence come from real use — search
  with `--hit` and let the counter grow.
- **Verify the RESULT of a text replacement, never assume it.** An edit meant to
  raise `confidence` can silently do nothing if the anchor value already moved
  (for example after a `--hit` run): the write "succeeds" without changing
  anything. Read the field back after every edit.
- **Verify the PRESENCE of a claim by MEANING, not by a guessed word form.** A
  check that greps for one spelling can report a required declaration as
  MISSING when the entry states it in another language or another word, and in
  the meantime the step was already closed. Reporting a foreign artifact as
  absent costs more than a missed finding: it sends the next reader to redo
  work that exists. Read the entry (or search the substance), never one
  spelling.
- **After a promote to a skill, check the FAN-OUT, not just the exit code.**
  The promote path creates the distribution links itself, and its fan-out step
  can link the wrong level (the skills directory instead of the skill): a
  promotion then reports success while the new skill is reachable for no
  profile. Compare the live links with the POLICY (the documented consumer
  list), not with a single fixed number of consumers.
- **A promoted target is a scaffold until it is filled.** Promote writes a
  `TODO` description; a skill left that way is loadable but empty, and the
  description is what the runtime matches against. Fill the body in the same
  session, then re-check the fan-out.

## Pitfalls

- A promote into a skill **overwrites an existing skill**: `--to skill --name X`
  creates the directory and writes a scaffold `SKILL.md` (`description: TODO`)
  unconditionally, and the existing file is lost. Therefore: write the skill
  content BEFORE promoting and keep a generator that can restore it; for an
  existing skill, mark the promotion through `--to file --path <SKILL.md>`,
  which leaves an existing file untouched; create distribution links by hand
  and verify them by fact, since the same call can link the wrong level.
- Promoting a learning into a skill does not write the skill files. Creating a
  canonical skill is a separate tool: content from file, refusal instead of
  overwrite, one category per consumer, and link checks by fact.
- Keep a skill's `references/` index complete: an index built from the files'
  own headings turns red when a new reference has no index row.
- Search FIRST: a new learning that duplicates an existing skill or ADR is
  noise. If it overlaps, update that skill and link the learning to it.
- One-off fixes do not graduate. Promote means the lesson generalizes.
- No secrets in bodies (keys, tokens, credentialed URLs). Cite sources by
  session id or path instead.
- The CLI commits to the canonical repository on add/promote/hit; use
  `--no-commit` to batch.

## Verification

`list` shows the new entry; a promoted target file exists on disk; the git log
of the canonical repository shows the commit.
