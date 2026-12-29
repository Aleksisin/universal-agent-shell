---
paths:
  - "tests/**"
  - ".githooks/**"
  - "scripts/**"
  - "templates/**"
---
# Rules: the consistency contour and the change procedure

Loaded when working with the contour, hooks, scripts, or templates.

## The fifteen consistency checks

`tests/check_consistency.py` works only with the text of files: it opens no
database and runs no product. Its git dependency is optional and degrades to
a note, so the check works on an export without history. The catalog with
mechanics is `docs/guides/consistency-checks.md`; the catalog is a projection
of the code — on divergence `tests/cc/` is correct. The numbers are external
addresses; index, catalog, and failure codes are one set.

1. Rulebook load marker — the tool file references the rulebook and names the same marker token that ends it.
2. File-name references — every mentioned file resolves; a failure is named by class, each with its recipe.
3. ADR number uniqueness — no number is taken twice.
4. Configuration mirrors — copies match the original per `docs/handoff/mirrors.json`, text and bytes separately.
5. Skills inventory — every skill of the closed list exists on disk and every skill on disk is listed; the frontmatter `name` matches the directory; the declared total of `INVENTORY.md` matches the number of skill directories; a missing `risk` label or required heading and a risky documentation pattern count against `tests/validation-budget.json` (risky patterns fail outright unless allowlisted).
6. Agent role frontmatter and rights — every role declares `name`, `description`, `tools`; a read-only role holds only read tools; the Codex derivatives match the Claude originals in composition.
7. Secrets guard and hook registration — every protected name of the guard config is closed by the hook; the guard and lifecycle hooks are registered in the settings.
8. EOL canon — the working copies of declared files match `.gitattributes` (LF for text).
9. Snapshot hygiene — only current state: no completed-task headings, no test-suite counts, a snapshot is not a log.
10. Document reachability — guides in the documentation map, every ADR named outside itself.
11. Skills manifest — `skills_index.json` and its `data/` mirror are fresh against the skill frontmatter, sorted by id, valid against the schema and byte-identical to each other.
12. Documented commands and check count — a python command naming a script under scripts/ or tests/ in a tracked markdown document (skill files quote foreign paths and are outside the command corpus) parses, its flags exist in the script's argparse or in the local module a wrapper imports (argparse's own flag forms), and a "the N checks" claim matches `CHECKS`; the claim is read in the skill files too (parenthesised form included).
13. Skill frontmatter spec conformance — every key of a skill's frontmatter is either a key of the Agent Skills specification or a declared shell extension; the skill name is kebab-case within 64 characters; a plain scalar may not carry a colon before a space or tab and a quoted scalar has to close (a `#` comment may follow the quote; a plain scalar wraps onto indented lines); the description is within 1024 characters and carries a trigger phrase; compatibility is within 500 characters.
14. Personal absolute paths — no tracked file with a text extension (`TEXT_EXTS` in `tests/cc/base.py`) names a home directory of a concrete user (`/Users/<name>/`, and for the `C:` form either slash and either case); placeholder names and recorded failing runs are named exclusions, and a file outside the extension list is not read.
15. Skill bundle imports — every local import of a skill's Python scripts resolves inside that skill's directory: the module file, the package directory, or the named submodule of a namespace package; a relative import must stay inside the directory. An import naming a module outside the skill is read as third party and left alone.

What the check does not cover: it does not execute the product, it does not
prove a test green, it does not read databases.

## Pre-commit ritual

`tests/precommit.py`, invoked by `.githooks/pre-commit`, runs six named steps:
consistency, secrets-guard, eol-canon, hybrid-scan, commit-subject,
compileall. It is fail-closed: if the interpreter cannot run a step, the step
fails. A bypass is declared, never silent:

    SHELL_SKIP_RITUAL_HOOK=1 SHELL_RITUAL_SKIP_REASON="<why>" git commit ...

The flag without a reason is refused; the bypass writes
`.governance/ritual-skip-log.json` (gitignored) and prints
`bypass declared: <reason>`.

## Acceptance gate

`tests/acceptance_gate.py` runs the stages in order — consistency, shell
tests, compileall, secrets scan, tree clean, project tests — and prints one
verdict: `VERDICT: GREEN` (exit 0) or `VERDICT: RED` (exit 1). A dirty tree
fails `tree_clean` unless `--allow-dirty` is passed explicitly.

## Code change procedure

Before changing: identify the affected subsystem → read its spec section →
read the implementation → check dependencies → find the existing tests.

Rules: a minimal change; no architecture change without need; no
functionality removed without grounds; no public interface changed without
checking dependencies; no rewriting of working code for style; no test
edited to get a green result; no exception suppressed without analyzing the
cause. Three failed attempts to fix the same problem stop the work until the
cause is analyzed. A new dependency is declared in the requirements file of
the subsystem that imports it.

After changing, verify: syntax; imports; the relevant tests; the affected
dependencies; `python3 tests/check_consistency.py`. The report lists the
checks performed and, separately, those that cannot be performed, and why.

A new test is shown red before the fix. A test that has never failed proves
nothing; every check has a negative cell.
