# Plan: `<feature>`

**Goal:** <one sentence: what this builds>.
**Architecture:** <two or three sentences: how it is shaped>.
**Spec:** `features/<slug>/REQUEST.md` and `features/<slug>/RESEARCH.md` - the
plan argues from them; an executor reads both.
**Global constraints:** <rules an executor cannot break>.

## File map (before tasks)

| File | Responsibility |
|---|---|
| `<path>` | <one responsibility> |

## Tasks

A task is the smallest unit that carries its own test cycle and is worth a
fresh reviewer's gate. Fold setup and documentation into the task whose
deliverable needs them. Every step is one action with a checkable result.

### Task 1 - <name>

- [ ] write the failing test in `<path>` - it fails because <reason>
- [ ] run it and confirm the failure (exact command, exit code)
- [ ] implement the minimal change in `<path>`
- [ ] run the test and the suite: all green
- [ ] commit: `<type(scope): subject>`

### Task 2 - <name>

- [ ] ...

## Invariants affected

- <invariant>: <how it stays true, or the stop-invariant that needs the
  human's words before implementation>

## Cross-model review

Plan read by: `<model family>` - verdict `<PASS / BLOCK>` with findings.
