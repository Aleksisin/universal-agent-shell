# demo-project

A minimal project skeleton wired to the universal agent shell.

## Quick start

```bash
python3 scripts/adopt_shell.py --target . --hooks
python3 tests/check_consistency.py
python3 tests/acceptance_gate.py
```

## Layout

- `SPEC.md` — what the product must do (the spec slot of `AGENTS.md`).
- `src/` — product code.
- `tests/` — product tests (the shell guards live next to them).
- `docs/` — handoff, decisions, guides (installed by the shell).

This template exists only to smoke-test adoption; it is not installed into
target projects as a whole.
