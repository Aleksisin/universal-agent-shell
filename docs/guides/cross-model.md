# Cross-model workflow

A second model family reviews the plan before the work and the result after
it. The point is not a second opinion for its own sake: a plan read by a
different family surfaces assumptions the author shares with their own model,
and a verification read from the plan finds what the implementer believes
they did.

The repository carries both adapters: `.claude/` for Claude Code and
`.codex/` for Codex CLI (`docs/guides/codex-adapter.md`). Either side can
play either role; the protocol is the same.

## The four steps

1. **Plan.** The implementing model writes a phased plan with a test gate per
   phase. Output: `plans/<feature>.md` or `features/<slug>/plan/PLAN.md`
   (`docs/guides/feature-workflow.md`).
2. **Plan review.** The other model reads the plan against the actual
   codebase, not against the author's summary. It inserts intermediate
   phases and findings as additions; it never rewrites the original phases.
   Output: the same plan with `Finding:` blocks, or a `VERDICT:` line.
3. **Implement.** The implementing model executes phase by phase, with the
   test gate of each phase run before the next.
4. **Verify.** The other model checks the implementation against the plan
   and the tree state; the verdict is a `VERDICT: PASS` or `VERDICT: BLOCK`
   line plus findings with `file:line`.

## Rules

- The reviewer is read-only: it reads the diff, the plan, and the tree state;
  it does not edit the tree.
- The reviewer gets the plan and the diff, never the author's report in
  advance; the reviewer forms remarks from the material first.
- A verdict is bound to the exact tree state: a new commit after the review
  needs a new pass.
- Secrets and protected files are never copied into a prompt; a plan names
  files, not their secret contents.
- State the model family in the review record; the same family on both sides
  is a declared limit, not an independence.
- A finding without `file:line` is not a finding.
- The gate is the same as for a single-model review: a `BLOCK` stops the
  merge, a `PASS` is recorded in the review artifact
  (`docs/guides/artifact-registry.md`).

## Running it

With Claude Code and Codex installed, one convenient arrangement is two
sessions on the same repository: the implementer in a worktree, the reviewer
in a read-only session pointed at that worktree. The `.codex/` adapter gives
Codex the same rulebook and the same secrets guard; its agents are read-only
by construction.

The command shape for the review pass is the review role of the reviewer's
adapter (`.claude/agents/reviewer.md` or `.codex/agents/`), with the plan,
the diff, and the base SHA in the assignment.

## When not to use it

- A trivial change: one review pass by the same environment is enough.
- A change with a stop-invariant: the human confirmation is required first;
  a second model does not replace it.
