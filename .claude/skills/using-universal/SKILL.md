---
name: using-universal
description: "Use when starting any session - load the rulebook orientation and invoke the relevant shell skill before acting or asking clarifying questions"
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
risk: none
---

# Using the universal shell

<SUBAGENT-STOP>
If you were dispatched as a subagent to execute a specific task, ignore this
skill: the controller's bootstrap does not apply to a leaf.
</SUBAGENT-STOP>

## The rule

Invoke a relevant or requested skill BEFORE any response or action, including
clarifying questions, reading files, or exploring the codebase. If the skill
turns out wrong for the situation, you do not have to use it - but you had to
look. Then announce "Using [skill] to [purpose]" and follow the skill.

When several skills apply, process skills come first: they set the approach.
- A change that touches rules, guards or closed lists: `governance-routing`.
- A defect or a red run: `diagnosing-bugs`.
- A new idea or a request to improve: `idea-injection`.
- Work in a shared tree: `shared-tree-discipline` and `worktree-control`.
- A skill or rulebook edit: `skill-creator` and `skills.md` rules.

## Actions, not tool names

Skills speak in actions ("read a file", "run a command", "dispatch a
subagent", "invoke a skill"). The harness that runs the skill maps the action
to its real tool: see `references/hermes-tools.md` or
`references/claude-code-tools.md`.

## Red Flags

These thoughts mean STOP - you are rationalizing:

| Thought | Reality |
|---|---|
| "This is just a simple question" | Questions are tasks. Check for skills. |
| "I need more context first" | The skill check comes BEFORE clarifying questions. |
| "Let me explore the codebase first" | Skills tell you HOW to explore. Check first. |
| "The skill is overkill" | Simple things become complex. Use it. |
| "I remember this skill" | Skills evolve. Read the current version. |
| "I'll just do this one thing first" | Check BEFORE doing anything. |

## Precedence

The human's direct instructions and `AGENTS.md` take precedence over a skill;
a skill takes precedence over default behavior. Stop-invariants are never
overridden by a skill.

## When to Use

- At the start of any session in a repository that carries this shell.
- Before acting on a request when you have not yet checked the skill list.

## Limitations

- The bootstrap is advisory text: a harness that never injects it (or a plain
  file copy without an adapter) loses the auto-trigger, not the rulebook.
- It does not load skill bodies; it only points at them.

## Safety and side effects

- No tool calls, no network, no writes: pure orientation text.
