# Skill actions and the session bootstrap

A skill in this shell describes **actions** - "read a file", "run a command",
"dispatch a subagent", "invoke a skill" - and never names a harness tool. The
harness that runs the skill maps each action to its real tool in
`.claude/skills/using-universal/references/` (`hermes-tools.md`,
`claude-code-tools.md`). This is what lets one skill body run unchanged on
Hermes, Claude Code, and any future adapter.

## The bootstrap

`using-universal` is the first skill of a session. Adapters inject it:

- **Hermes**: `.hermes-plugin/` registers every skill with its description and
  its `pre_llm_call` hook returns the bootstrap text on the first turn when
  `is_first_turn` is true and `platform` is not `"subagent"`. A subagent leaf
  receives an empty history and must not inherit the controller's bootstrap.
- **Claude Code / other**: the same body may be injected by a SessionStart hook
  or read from the skill file; the rule does not depend on the mechanism.

Registration notes measured in the wild: pass a `pathlib.Path` to
`register_skill` together with the skill's `description` (the description is
what the model selects by), and use `pre_llm_call` returning `{"context": ...}`
as the injection path where the runtime ignores return values from
`on_session_start`.

## Acceptance test for an adapter

Open a clean session (no history) and send a request that should trigger a
skill before any code: a vague build request ("Let's build a small tool") or
an explicit one ("use code-review"). A working adapter loads the bootstrap and
the named skill is announced before tool work; a manual file copy without the
bootstrap loads nothing and is not an integration.

## Rule for new and edited skills

Write actions, not tool names. Legacy skills that still name a concrete tool
are not mass-rewritten; edit them only when touched.
