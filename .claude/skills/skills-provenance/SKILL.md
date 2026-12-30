---
name: skills-provenance
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Provenance, freshness and hygiene for third-party skills in team libraries (Hermes, Claude Code). Use when installing or updating an external skill (skills.sh, GitHub, npx skills), checking freshness, licence or scan verdict, deciding on a whole package, or auditing a library."
---

# Skills Provenance — third-party skills: provenance, freshness, decisions

Knowledge distilled from someone else's repository goes stale without warning.
The only defences are an install-time provenance record (upstream SHA), a loop
that compares the record with current upstream, and a decision log so the same
"install / do not install" question is not relitigated every session.

## Scope

- This skill covers **third-party** skills in the agent libraries you run
  (Hermes and Claude Code skill directories).
- It does **not** cover project-owned skills. Those follow their own project
  rules and their provenance is the project repository's git history.
- Keep team-wide lessons in the general team-learnings skill; this skill
  records decisions about third-party skills only. If a lesson generalises,
  write it in team-learnings and leave a link in the registry.
- Sharing one canonical copy between runtimes uses directory junctions, not
  copies: copies drift apart silently. Edit the canonical file, never a copy,
  and check the link after the edit. A tool that rewrites a file by replace
  breaks a hard link without a warning.

## Catalogues and aggregators are reference, not an install channel

- An aggregator does not replace the install protocol. Install only through a
  hub that runs a security scan (`hermes skills install`). "Clone the repo and
  copy the folder" bypasses the control.
- No catalogue publishes a security verdict for you. A footer that disclaims
  ranking, certification and security review means exactly that.
- Catalogue counts count files, not knowledge. Localised copies of one skill
  and test fixtures are included in the number.
- Popularity shown next to a skill belongs to the repository, not to the skill,
  and lags behind the live repository.
- Programmatic access: REST on demand; an MCP server for a catalogue costs
  context in every session for data that one `curl` returns. Do not connect it
  by default.
- Take methods, not files. A skill from another domain is a source of a method
  you distil into your own skill. A copied `SKILL.md` drags its contracts with
  it and conflicts with your own rules.
- Date every measurement. Catalogues change daily; each number is a stamped
  observation, not a constant.
- Worth a closer look only when: an owner is named, a live upstream exists, and
  signals (last commit on the skill's own path, contributor count) are read
  from the source, not from the catalogue page.

## Revoked sources (`references/revoked-sources.txt`)

- **A revoked source refuses; it does not warn.** Install, update and load of a
  skill from a revoked source REFUSE. The ban is on `owner/repo` as a whole,
  not on a skill name: the name changes, the source stays.
- **One canonical list.** `references/revoked-sources.txt` of this skill is
  the single carrier. A consumer links to it; a second copy drifts silently.
- **Line form:** `<ecosystem>:<owner>/<repo>` plus a mandatory `#` comment
  with the reason and the date. Lifting a revocation adds a
  `# lifted <date>: <reason>` line next to the entry instead of deleting it.
- **Who revokes.** Revocation and its lifting are operator decisions; the
  agent records reason and date on the operator's word. Stars and popularity
  do not replace that role.
- **An empty list is not "everything is safe".** It is "nothing revoked yet".
  Scanning before install and before use holds while the list is empty.
- **Check before installing** every part of the source that was named (an
  aggregator -> its upstream, a plugin -> its repository): a match with a
  revoked `owner/repo` stops the install even when the hub scan says `pass`.

## Installing a third-party skill

1. Search and identify: `hermes skills search <name>` returns an id such as
   `skills-sh/<owner>/<repo>/<skill>`.
2. Before installing, check name collisions in `hermes skills list`. On a
   collision one of the skills silently fails to resolve.
   Also compare the source with `references/revoked-sources.txt`: a revoked
   `owner/repo` stops before any scan or install.
3. Install only through the hub with the security scan:
   `hermes skills install <id> --category <dir> --yes`.
   Never copy a foreign `SKILL.md` into the library by hand.
4. Read the scan verdict in the install output:
   - `pass` → step 5.
   - `BLOCKED (dangerous)` → stop. This is an operator decision; `--force` does
     not bypass a dangerous verdict, and copying the file by hand is bypassing
     the user's security control.
   - False positives exist: the scanner catches defensive quotations (a skill
     that quotes a prompt-injection line to teach the agent to reject
     it). Present that argument to the operator; do not install on your own.
5. Verify: `hermes skills list | grep <name>` shows `enabled`.
   Count what actually landed. One install command can report one skill while
   writing a package: companions may land in the library root instead of the
   category directory. After the install run
   `hermes skills list | grep -c <name>` and sum the `description` lengths of
   every matching `SKILL.md`. A count or size that differs from the install
   output means a package arrived; the operator decides about the companions.
6. Write a registry row (the provenance registry, a markdown file kept with
   the library record, not inside a skill): skill name, consumer (Hermes /
   Claude Code), source, upstream repo, upstream HEAD SHA at install time, date,
   licence, scan verdict, purpose. Get the SHA from
   `https://api.github.com/repos/<owner>/<repo>/commits/main`.
   Claude Code has its own install route (plugin marketplace, `npx skills`)
   and its own trust mechanism; the registry row is the same.
7. Confirm the row exists. Writing the row is a promise and nothing in the
   install checks it: the library and the registry are not linked by machine.
   After every install, compare the library against the registry and close the
   gap immediately. Where a script exists, run the coverage probe and treat
   its verdict as binding: a missing row is always yours to fix.

   For a coverage probe, limit the scope by two machine-checkable signals
   together:
   - the entry is a package (`package.json`, `assets/`, `examples/`,
     `migrations/`, `bin/`) rather than a lone `SKILL.md`, and
   - the skill directory is not older than the registry itself.

   Match registry rows by skill NAME, not by path: rows may name the skill as
   `category/name` or in prose by its upstream name, and a strict path match
   produces false positives.

## Freshness check before relying on a third-party skill

A skill distilled from a foreign repo diverges from upstream with no warning.

1. Compare the registry SHA with current upstream HEAD (GitHub API, command
   above). If it moved → step 2.
2. Read the upstream release notes or commits since the install date:
   - hub skill: `hermes skills check` then `hermes skills update`;
   - after an update, write the new SHA and date into the registry.
3. If the skill's semantics changed materially, re-decide whether you still
   need it. Do not apply stale knowledge silently: mark it in the registry and
   tell the user.

## Licences

The repository licence is not the skill licence: a skill can carry its own
`license` field in frontmatter. Before copying, modifying or porting a foreign
skill, read its own licence field.

## Decision log (anti-relitigation)

Record "do not install" decisions with the reason and the condition that would
reopen them. Revisit only when circumstances change (new stack, new task, major
release), not because the link surfaced again in a post or digest.

## Scale discipline

- Every skill description pays a context tax in every session. A library in the
  thousands without a router is useless, and routing accuracy drops as the
  trigger list grows.
- One skill = one real need. "Select all" from a package is an anti-pattern.
- Install as-is only when the skill's core is a principle, not an artifact.
  Anything that ships its own contract files conflicts with project rules.
- Editing a foreign skill loses auto-update (a user-modified skill is excluded
  from `hermes skills update`). Install unmodified first; trim the description
  only on a real trigger conflict.

## Activation evals (does the skill actually fire)

A behaviourally triggered skill is almost never tested for activation: the
description is written by taste and the model may ignore it or route the phrase
to a sibling.

- When: new skill with trigger semantics; a debate about "why did the skill not
  fire"; library audit. Before blaming the model, test the phrase.
- How: 3–5 honest trigger phrases (as a user would write them without seeing
  the description) × 3 runs of
  `hermes chat -q "<phrase>" --oneshot --max-turns 1` from a neutral cwd, plus
  2–3 negative phrases × 3 runs (the skill must stay silent). Score from
  `state.db` (`messages.tool_calls` → `skill_view.arguments.name`) with a
  script; no AI judge.
- Run hygiene: serial or at most 4 parallel (contention produces false timeouts
  at the tail), timeout ≥ 360 s, re-run timeouts instead of counting them,
  about 10k input tokens per session.
- Reading the result: `no-skill` and `wrong-skill` are different defects. A
  weak trigger is fixed by strengthening the description (imperative command
  instead of a description). A sibling collision is fixed by removing the
  trigger from the SIBLING (negation inside a description is ignored), or by
  naming the addressee in the user phrase.
- Threshold: 100 % on positives is not required (N=3 is a smoke test, not a
  benchmark). A systematic (3/3) miss on one phrase, or a false fire on a
  negative, is a routing defect to fix.

Check loadability before activation. An archived `SKILL.md`, a link to a canon
copy and a green parity check do not prove the loader sees the skill. Verify
`skill_view` for the body and for at least one reference file, and compare the
path actually selected with the verified source. Compare bytes of the active
path, not the first same-named archived copy.

## Periodic library audit

`hermes skills list` → for each third-party skill: freshness (SHA against the
registry), actual usage, collisions. Uninstall unused ones
(`hermes skills uninstall` for hub skills) and record it in the registry.
Combine with a session-friction review: an intrusive, unreadable skill shows up
as a source of friction.

## Pitfalls

- `npx skills`: the symlink method on Windows fails without Developer Mode
  (WinError 1314). Hermes does not read a global `~/.hermes/skills`; the real
  library is under the Hermes home directory (`%LOCALAPPDATA%\hermes\skills`).
- `hermes update` updates Hermes, not skills. Use `hermes skills update`.
- A third-party CLI with its own `/login` and provider keys bypasses the key
  pool architecture: all traffic goes through the local proxy.
- Pilot tools belong in a permanent location. A "try it" install in a temp
  directory dies at the first cleanup, and a decision cannot rest on a
  disappearing directory. Two traps: npm can block a `postinstall` that
  downloads the platform binary (rerun with `--allow-scripts=<pkg>`, compare
  `<tool> --version` between the two states), and the PACKAGE provenance is
  checked before the install (`npm view <pkg> maintainers repository.url
  license`), not after.
- A good third-party skill shows: an environment gate before acting,
  read-only probe scripts, honest caveats, validation against a baseline, and
  a provenance file with an upstream update discipline.
