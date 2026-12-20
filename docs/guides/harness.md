# Why the harness matters

A common reduction says that skills, commands, subagents, and hooks all
become tokens in the prompt, so a strong prompt is equivalent. At the last
inference call this is true: the model sees tokens. At every other layer it
is false — the harness is a prompt construction system, a deterministic
execution system, and a context architecture, and none of those is wording.

| Capability | What it does | Why a prompt cannot replace it |
|---|---|---|
| Context isolation | subagents run in separate context windows | a prompt fills one window; N subagents give N effective contexts |
| Enforced tool restrictions | `allowed-tools` / `disallowedTools` / deny rules block tools before the model can use them | a prompt instruction is advisory; a deny rule is not |
| Lazy-loaded rules and memory | `paths:` rules and descendant instruction files load when matching files are touched | a static prompt cannot conditionally load on the files being read |
| Hooks | code runs at lifecycle events and can block a call | a prompt cannot intercept its own tool calls |
| Model routing | `model:` routes a call to another endpoint | no token in the prompt changes which model answers |
| Parallelism | several subagents execute at once | a prompt is sequential; the harness schedules and collects |
| Persistence | settings, handoff, and agent memory survive a session | a prompt dies when the session ends |
| Skill preloading | `skills:` injects a skill into an agent's starting context | the user cannot pre-stuff another agent's context |
| Permission classification | deny and ask rules decide before execution | a prompt cannot add a pre-execution layer to itself |

Two consequences the shell is built on:

1. **Where a rule must hold even when the model is wrong, it is carried by a
   mechanism, not by a sentence.** A deny rule, a hook, a fail-closed
   launcher, or a red-first test cell; the rulebook sentence stays for the
   honest case.
2. **What the model sees is assembled, not typed.** The rulebook, the
   path-scoped rules, the skills' descriptions, the snapshot header, and the
   hook context are all part of the effective context. That is why the shell
   keeps the rulebook small, moves branch-specific detail behind `paths:`
   rules, and loads runtime data by bounded sampling
   (`AGENTS.md`, "Context loading rules").
