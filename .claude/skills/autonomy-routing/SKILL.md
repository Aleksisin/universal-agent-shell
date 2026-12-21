---
name: autonomy-routing
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Use when choosing Loop, Goal, Cron, delegation, Kanban, profiles, Bot Mode, or MoA for a task. Route by lifetime, ownership, and model diversity; compose only when each layer has a verified purpose."
---

# Autonomy routing

Classify the work before choosing a Hermes autonomy mechanism. The mechanisms are composable, not interchangeable.

## Routing table

| Work shape | Use | Do not substitute |
|---|---|---|
| One bounded result in the current turn | Normal agent loop | Do not open durable work unnecessarily. |
| Temporary polling tied to the current session | `/loop` | Not Cron; stop with `LOOP_COMPLETE` when the external condition is met. |
| One objective requiring iterative work and a definition of done | `/goal` | Not Kanban when no durable handoff is needed. |
| Short, independent, read-only perspectives consumed in the same reply | `delegate_task` | Not for writes, tests, review artifacts, retries, or work that must survive the session. |
| Scheduled short trigger or bounded monitor | Cron | Do not put a long test/review/build directly in Cron; create an idempotent Kanban card instead. |
| Work with writes, retries, dependencies, artifacts, review, human input, or cross-session lifetime | Kanban | Not background delegation. Use a preserved `worktree:` or absolute `dir:` workspace. |
| Stable specialist identity with separate config, memory, skills, and routines | Profile / Bot Mode | A profile is not a filesystem sandbox. |
| One difficult decision benefits from diverse model perspectives | MoA | Not independent acceptance or dual review; the aggregator remains the acting model. |

## Three routing questions

1. **Lifetime:** must the work survive this turn, session, process, or restart?
2. **Ownership:** is it one actor, temporary parallel probes, or a durable role/handoff chain?
3. **Model diversity:** is another model needed for advice on one decision, or is independent review required?

Choose the minimum mechanism that satisfies all three. Every additional layer adds latency, cost, and a failure boundary.

## Goal completion contract

For `/goal` or a Kanban card created with `--goal`, state all five fields explicitly:

```text
outcome: the single end state that must be true
verification: exact commands, tests, reads, or artifact checks proving it
constraints: invariants that must not regress
boundaries: files, directories, systems, and actions in scope
stop_when: conditions requiring human input or a clean blocked state
```

A diff or commit is not completion. Run the named verification and record real output. Foreign red results are reported to the human and are not repaired silently.

## Safe compositions

- **Cron → idempotent Kanban card:** preferred for scheduled long work. Cron only detects time/signal and enqueues the durable task.
- **Kanban `--goal`:** preferred when one durable worker may need several turns to satisfy acceptance criteria.
- **Kanban worker → delegation:** only for bounded read-only probes whose result is consumed during that worker run.
- **MoA + Goal:** use sparingly for a costly architecture decision followed by iterative execution.

Do not adopt a universal `Cron → Kanban → Delegation → MoA → Goal` stack. Require a named need for every layer.

## Parallel specialist teams (delegation)

- One mandate per child: a role, the exact question, and the deliverable (a report file plus a short verdict). Children know nothing of this conversation; repeat the shared context in every mandate.
- `delegate_task`'s `tasks` argument is strict JSON: a raw newline inside a mandate string refuses the WHOLE dispatch (`Invalid control character at`); escape newlines (`\n`) when building the array programmatically and keep each mandate compact so one bad character does not cost the batch.
- Make every child read-only on the project tree: its own scratch directory for copies and probes, no edits, no commits, no secret files.
- Give each shared heavy resource to exactly ONE child (the full test suite, a fixed port, the GPU): parallel full runs flake, and their reds are then indistinguishable from real ones.
- A child's summary is a self-report. Re-verify the load-bearing claim (a count, a failing test, a mutation) in the parent before acting; a child's PASS is a lead, not a verdict.
- Cap the round: when a round only yields LOW findings, record them and converge instead of hiring another round; fix all findings before the next round, since each new commit invalidates the prior verdicts.

## Parallel builder teams (delegation with writes)

- When one large deliverable has independent components (extract a shell, port a layer, build several modules), delegate the WRITES: spawn one builder per component in ONE `delegate_task` call, each with a disjoint file zone named in the mandate. The parent is the single integrator and the only one that runs `git commit`; children write files directly and never commit.
- Put the shared contract in a file on disk (e.g. `reports/BUILD-BRIEF.md` in the target tree) and tell every child to read it FIRST. Children do not see the conversation, and a brief pasted into N mandates drifts; one file keeps the fixed conventions (markers, check numbering, names, paths) identical across roles.
- Forbid edits outside the assigned zone: a child that needs a file elsewhere writes a note for the integrator instead. State the exclusion explicitly in the mandate, with the zone list from the brief.
- Require each builder to finish with a runnable check (`python3 -m compileall`, its own tests) and a grep proving no source-domain leftovers in its files; a child's "written and tested" is a self-report until the parent runs the checks.
- Keep one closed list with one owner: when two roles both depend on a constant (the skills inventory), let one role own it and have the integrator sync it after both finish; do not ask both to invent it.
- After integration run the whole contour yourself and smoke-test the artifact in a disposable copy before accepting; then dispatch a read-only peer reviewer against the built tree, never against the plan.

## MoA pilot policy

Use MoA only for high-cost decisions such as frozen methodology, security boundaries, migrations, or contested architecture. Start with two reference models, `fanout: user_turn`, and concise advisor output (for example `reference_max_tokens: 600`). Keep independent review outside MoA because reference models advise the same acting aggregator.

## Verification

- Cron trigger: run it twice; the second run must return the same task through an idempotency key rather than create a duplicate.
- Kanban Goal: `kanban show` must display goal mode and a finite turn budget.
- Profile isolation claim: verify state separation, but never claim filesystem isolation without an actual sandbox.
- MoA: record preset, reference models, aggregator, cadence, latency, and cost before deciding whether to retain it.
