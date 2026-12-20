# Feature workflow: research, plan, implement

A feature that is too large for one change gets its own folder under
`features/<slug>/`, created from `templates/feature/`:

    features/<slug>/
      REQUEST.md            the ask: problem, constraints, success criteria
      research/RESEARCH.md  feasibility and a GO / NO-GO gate
      plan/PLAN.md          phases, each with a test gate
      implement/IMPLEMENT.md  what was actually built, deviations, checks

Create the folder with:

    python3 scripts/new_feature.py <slug>

The script copies the four templates and refuses an existing folder. The
folder is a working carrier: it is not normative, it does not replace the
spec, and it is not a permanent document — after the feature is done the
stable part moves to the spec, the result to the journal, and the folder is
deleted or kept as history by the project's own rule.

## The gates

1. **REQUEST** — the human or the task states the ask. No gate yet.
2. **RESEARCH** — the model reads the code and writes what exists, what
   blocks the feature, and a verdict line `GO` or `NO-GO`. A `NO-GO` stops
   the work; a `GO` names the assumptions that were checked.
3. **PLAN** — phases with a test gate per phase. A plan is read by the
   cross-model reviewer (`docs/guides/cross-model.md`) when the change is
   large or touches the normative core.
4. **IMPLEMENT** — phase by phase; the test gate of a phase is run before the
   next; deviations are written down, not hidden.

## Rules

- One feature folder per ask; do not reuse a slug for a different ask.
- The research step is read-only: it changes nothing in the tree.
- The plan names the files it will change and the invariants it may affect;
  a stop-invariant needs the human's words before implementation.
- The implement record lists the checks run and, separately, those that
  could not be run and why.
- The feature folder is not a second source of truth: requirements that
  become permanent move to the spec.
