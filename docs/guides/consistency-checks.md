# Consistency checks catalog

The catalog of the fifteen checks of `tests/check_consistency.py` (implementation:
the `tests/cc/` package). The rulebook carries only the run commands and the
one-line index; the mechanics of each check and its failure modes live here.

The catalog is a projection of the code: on divergence `tests/cc/*` is
correct, not this file. The numbers 1–15 are external addresses: the snapshot,
the journal and ADRs refer to a check by number, so the set of numbers is a
closed list, and a check is never renumbered to tidy the list.

Run it from the repository root:

    python tests/check_consistency.py

Exit code 0 means every check passed; 1 means at least one check reported a
failure, each named with its number and a class; 2 means the run itself could
not be completed (an unreadable tree, a missing interpreter) and no verdict
was produced. A run that cannot finish is never a pass.

## 1. Rulebook load marker

**What it checks.** That the rulebook exists and names its load marker:
`AGENTS.md` carries `SHELL-RULEBOOK-LOADED-1` (a marker present but not on the
last non-empty line is reported as a note, not a failure), and
`.claude/CLAUDE.md` imports `../AGENTS.md` and names the same marker.

**How it fails.** The marker is missing from `AGENTS.md`; `CLAUDE.md` does not
import the rulebook or names a different token; one of the two files is absent.

**How to fix.** Restore the marker in `AGENTS.md` and the import plus marker in
`CLAUDE.md`. A section appended after the marker produces a note: move it
before the marker.

## 2. File-name references

**What it checks.** That a path named in backticks in a tracked markdown file
resolves in the tree: by the path itself, an exact tracked path, a path suffix,
or a file name. The corpus is tracked markdown; `.claude/skills/` (an upstream
library quoting foreign paths) and `reports/` (dated build history) are
excluded. Tokens that are not paths (URLs, globs, bare extensions,
`.env`/`.db`/`.session`, paths with spaces) are skipped; `EXCEPTIONS` in
`tests/cc/base.py` names paths absent by design (for example
`docs/handoff/andon.md`, which exists only while an andon is raised). Fenced
code blocks are not excluded: a backticked path inside a fence is scanned too.

An anchored token (`path:NNN` or `path:NNN-MMM`) is a reference too: the path
must resolve as above and the line must exist in that file (`1 <= NNN <= line
count`). A dotted token whose segments but the last form a path in this tree
(`tests.cc.checks.check_file_references`) is read as a `module.symbol`
reference: the module is a `.py` file or a package `__init__.py` in this tree,
and the attribute must be defined in it (function, class, assignment or an
imported name), looked up in its AST — the check never imports the product. A token that is itself a module path
(`risk_engine.governance_check`, where the file exists) is not read as a
symbol reference.

**How it fails.** You renamed or deleted a file and a document still names it,
wrote a plausible path from memory, moved a line so an anchor points past the
end of the file, or renamed a function the guide still cites. The message
names the file, the line and the unresolved token.

**How to fix.** Correct the reference, or create the file. Do not silence it by
removing the backticks: an unbackticked path is not checked and the stale claim
survives. A path that exists only in some states goes into `EXCEPTIONS` with a
comment naming why.

## 3. ADR number uniqueness

**What it checks.** That no two records in `docs/decisions/` claim the same
number. The number is the file-name prefix `ADR-NNNN-`; the title after it is
free. `ADR-0000-template.md` is the reserved template and is skipped by the
check (it keeps number 0 by convention, not by machine guard).

**How it fails.** Two windows took the next number at the same time, or a copy
of a record kept its number.

**How to fix.** An occupied number is declared as a divergence, not reused:
renumber the *newer* record to the next free number and say so in its header
and in the journal. Never renumber an existing record to tidy the sequence.

## 4. Configuration mirrors

**What it checks.** The manifest `docs/handoff/mirrors.json`: every declared
pair (`original` / `mirror`) exists on both sides and agrees as text after
newline normalization and byte-for-byte (so a BOM or an EOL difference is
reported separately). An empty `pairs` list is valid: the shell declares no
mirror pair between environments.

**How it fails.** A declared side is missing, or one side was edited without
the other.

**How to fix.** Make the two sides agree, or remove the pair from the manifest
with the reason in the journal. Do not add an exception field.

## 5. Skills inventory

**What it checks.** That `.claude/skills/` and the closed list agree: the set
of skill directories equals `SKILL_RESPONSIBILITY` in `tests/cc/base.py`, and
every skill has a `SKILL.md` whose frontmatter `name` equals the directory name
and whose `description`, `license`, and `compatibility` are non-empty. The declared total (`Total: N skills.` in `.claude/skills/INVENTORY.md`)
must equal the number of skill directories. The
canonical directory is `.claude/skills/`; a junction elsewhere is not a second
source.

**How it fails.** A skill directory is added, removed or renamed without the
closed list; a `SKILL.md` is missing its frontmatter, has a `name` that does
not match the directory, or lacks `description`, `license`, or
`compatibility`.

**How to fix.** Update the skill and `SKILL_RESPONSIBILITY` in the same change;
a removed skill is removed from both, and the reason goes into the journal.

## 6. Agent role frontmatter and rights

**What it checks.** That the nine role carriers `.claude/agents/<role>.md`
exist and carry frontmatter `name` (equal to the file stem), `description` and
`tools`; a role without write tools and without `Bash` must be exactly
`Read, Grep, Glob`; a role with `Bash` must state in its body that the shell is
for read-only commands only. Optional fields are validated: `memory` must be
`user`, `project`, or `local`, and `project` requires
`.claude/agent-memory/<role>/MEMORY.md`; `maxTurns` must be a positive integer;
`disallowedTools`, when present, must close `Write`, `Edit`, and
`NotebookEdit`.

**How it fails.** A role file is missing or lacks frontmatter; a role name
disagrees with its file; a read-only role gained a tool; a Bash role lost the
read-only statement; `memory: project` points at a missing memory file; a
malformed `maxTurns` or a partial `disallowedTools` list.

**How to fix.** Correct the frontmatter or the mandate. Rights are a decision:
changing a role's rights is recorded in an ADR, not only in the file.

## 7. Secrets guard registration

**What it checks.** That the secrets guard and the lifecycle hooks are wired
where they run: `.claude/settings.json` registers a `PreToolUse` hook whose
command runs `secrets_guard`, plus a `SessionStart` hook running
`session_start.py`, a `SubagentStop` hook running `subagent_stop.py`, and a
`PreCompact` hook running `pre_compact.py`; `.claude/guard-config.json` exists
and parses with a non-empty `protected` list of names and a non-empty
`verdict_roles` list; `tests/test_secrets_guard.py` exists.

**How it fails.** The hook registration was removed or renamed; the config was
edited into invalid JSON or an empty list; the guard test file is missing.

**How to fix.** Restore the registration or the config. A guard that is not
registered is not a guard: a missing registration is always a failure, never
"not applicable".

## 8. EOL canon

**What it checks.** That `.gitattributes` declares `eol=lf` for `*.py`, `*.md`,
`*.json` and `*.yaml` and carries `* text=auto` (a missing `text=auto` is a
note); and that tracked text files whose extension is in `TEXT_EXTS` have LF
working copies, with no CRLF. The check reads the working copy, not the index.

**How it fails.** A Windows writer (`Path.write_text()`, a PowerShell redirect,
an editor default) wrote CRLF into a carrier; a declaration was dropped from
`.gitattributes`.

**How to fix.** Rewrite the working copy with the right bytes
(`write_bytes`, never a translating writer) and `git add` it; restore the
declaration. Untracked files are out of scope: the check prints a note when
git cannot answer.

## 9. Snapshot hygiene

**What it checks.** `docs/handoff/state.md` exists, is at most 500 lines, and
carries no test-suite counts (a line matching `<number> passed`). That is the
machine part of "the snapshot holds current state only".

**How it fails.** The snapshot grew into a journal, or a test count was copied
into it (counts go stale; they belong to a run report or the journal).

**How to fix.** Rewrite the snapshot to the current state only; move completed
work to `docs/handoff/changelog.md`.

## 10. Document reachability

**What it checks.** That every guide `docs/guides/*.md` (except `README.md`)
is named in `docs/guides/README.md` or in `AGENTS.md`, and that every path-
scoped rule `.claude/rules/*.md` declares a `paths:` frontmatter whose patterns
each match at least one tracked file. A document nobody indexes is a document
nobody reads; a rule whose pattern matches nothing never loads.

**How it fails.** A guide was added and the index was not updated; a guide was
renamed and the index kept the old name; a rule has no `paths:` list or a
pattern that matches no tracked file.

**How to fix.** Add the line to the index in the same change that adds the
file; fix the pattern or remove the rule.


## 11. Skills manifest

**What it checks.** That `skills_index.json` and its byte-for-byte mirror
`data/skills_index.json` exist, are valid JSON and agree bytes; that every
entry carries the fields required by `schemas/skills-index.v1.schema.json`,
a valid `risk` label and a `path` under `.claude/skills/`; that the ids equal
the skill directories sorted by id; and that the content equals what
`scripts/build_skills_index.py` produces from the skill frontmatter. The
generated and runtime file classes are declared in
`scripts/workflow_contract.py`; the structure map html, its static svg and
`README.md` are declared there too and are kept fresh by
`scripts/render_architecture_map.py` and the agent surface test (this check
reads only the skills manifest).

**How it fails.** A skill was added or edited and the manifest was not
regenerated; the mirror was edited alone; an entry lacks a schema field or
carries an unknown risk label.

**How to fix.** Run `python3 scripts/build_skills_index.py` and commit both
generated files together with the skill edit. Never hand-edit the generated
files.

## 12. Documented commands and check count

**What it checks.** That the commands a document tells a reader to run still
work against the script they name: every python command naming a script under
scripts/ or tests/ in tracked markdown parses with `shlex`, the named script
exists, and every `-flag` token is declared by the script's argparse in the
form argparse accepts: `--name`, `--name=value` (rejected with `=` on a flag
that takes no value, as argparse does; `--help=value` too), a short flag
`-k` / `-k Foo` / `-kFoo` / `-k=Foo` when it takes a value, a short-flag
cluster walked character by character (`-fb`; the first character that takes
a value consumes the rest, so `-bk X` and `-bk=X` pass), `-h` and `--help`
implicit (`-h` prints help and exits, so text after it is not read: `-h=1`,
`-h-`, `-hh=1` are rejected and `-hx`, `-h1-` pass, as in argparse), and a
bare `--` ends flag checking. A negative number (`-1`, `-1.5`) is a value or
positional, not a flag. The flags of a thin wrapper come from the local module
it imports (`tests/check_consistency.py` → `tests/cc/main.py`, up to three
levels); a script that calls `unittest.main()` accepts the flags of the unittest
main parser (`-v`, `--verbose`, `-q`, `--quiet`, `-k`, `-f`, `--failfast`, `-c`,
`--catch`, `-b`, `--buffer`, `--locals`, `--durations`; the discover-only `-s`,
`--start-directory`, `-p`, `--pattern`, `-t`, `--top-level-directory` are NOT
accepted by plain `unittest.main()`); a script with neither argparse nor
`unittest.main()` has no known flags, so any flag it is documented with fails. A command inside backticks ends at the closing backtick,
and a trailing `\` continuation is dropped before parsing. The command corpus
excludes the `.claude/skills/`, `reports/` and closed journal volumes: the skill
files quote foreign paths as instruction material. It also checks the prose
count claim: a phrase of the form "the N checks", "(N checks)" or "the numbers
1–N" must equal the number of entries in `CHECKS`, read over the whole text so
a claim wrapped between lines still counts; the count claim IS a statement about
this contour, so the skill surface is kept in that corpus (only `reports/` and
closed journal volumes are excluded). Limits: a `python -m <module>` invocation,
an interpreter flag before the script, a bare script path without an interpreter
word, a `./` prefix or another interpreter word than `python`/`python3`, only
the first python command of a line, a script whose argparse is unparseable
(its flags are not checked), flags of a parameter not written as a full
command, a lone `-` (a positional for argparse, not read), a value-taking flag
written last with no value, an abbreviated long flag (`--jso` for `--json` is
reported although argparse accepts an unambiguous prefix), a negative number
token (`-11`, `-1.5`: argparse reads it as a positional and then reports it
unrecognized when the parser takes no positional; the check does not flag it),
`unittest.main` detection by import name (`from unittest import main` next to
a local `def main()` is treated as the local function), and a JSON argument (a balanced quoted string passes; an unbalanced
quote makes `shlex` fail and is reported as a parse failure).
Count claims are `the N checks`, `(N checks)` and `the numbers 1–N`; prose such
as "three checks: (a) …" is not a claim, and neither is a partitive ("each of
the two checks", "most of the twelve checks"): a word of quantity before "of".

**How it fails.** A documented flag was renamed or removed; a script moved or
was renamed; a check was added or removed and a document still states the old
count.

**How to fix.** Correct the command or the count in the document. Do not
silence it by deleting the command: an undocumented tool is a tool nobody
runs. Commands that are illustrations rather than instructions still parse —
if a token is a placeholder, write it as `<name>` so the checker can see it
is a placeholder.

## 13. Skill frontmatter spec conformance

**What it checks.** That the frontmatter carries no scalar form that bit a
strict YAML loader: a plain (unquoted) scalar must not hold a colon before a
space or the end of the scalar (it would open a nested mapping); a TAB is
refused in every structural position the rule covers (named below); a quoted scalar must close on its line or carry its opening
quote across lines, and after the closing quote only a `#` comment may stand;
an unescaped apostrophe closes a single-quoted scalar early; a plain scalar
wraps onto indented continuation lines (across blank lines, with comment lines
skipped); an indented text line after a comment line (including a comment on
the first line, or on a continuation line) or after a closed quote fails; a
trailing ` # ...` comment (a space or tab before the `#`) is cut off BEFORE the
checks, so a tab or a colon inside the comment text is fine. A flow mapping or
list (`{...}`, `[...]`) is OUTSIDE the rule: the rule neither checks nor
rejects it (its syntax — commas between entries, breaks inside a mapping — is
not reproduced here); a block scalar (`>`, `|` with a chomping sign
and/or an indent digit, also with a trailing comment) is outside the rule the
same way and ENTIRELY: its indent and body are not parsed here (no
TAB check inside the body; a TAB after the indicator, and text after the
indicator other than a comment, are still refused; a TAB-first body line
still stops the skip and is refused by the common loop). An
empty value (`description:` or `description: # c`) opens a nested block: its
lines are not read as a plain-scalar continuation, and space-indented lines
that reach the common loop are skipped without checks. A quoted
key may hold a colon or a TAB (a valid YAML key); a TAB in an unquoted key or
in the gap between a quoted key and its colon is refused. A TAB is refused in
every structural position the rule covers: in an unquoted key, in the gap
before the colon of a quoted key, before the value, inside a plain scalar, in
the gap before a `#` comment (also on the line of a flow value, where the `#`
is looked up outside quotes), after a closing quote, in the indentation of a
comment line or of a plain-scalar continuation line, in a line of spaces and
TABs, and at the start of a line (a TAB in column 0). Lines of a nested
block — space-indented lines that reach the common loop (a nested key value,
a sequence item, a nested block body) — are not checked at all: a TAB, a
plain-scalar colon and an unterminated quote inside a nested block are
outside the rule. A top-level
line is split on the colon outside quotes (so `stray # a: b` and `stray:no-space`
are not mappings). A top-level frontmatter line without a colon (except
`...`, also with a trailing comment) is refused too: a strict YAML loader does
not read it as a key. An empty unquoted key (`: value`, a lone `:`) is refused
the same way; a quoted empty key is a valid YAML key and passes. Content lines
after the document-end marker `...` are refused too (blank lines, comment
lines and a repeated marker are legal). Every
class is measured against PyYAML 6.0.3; the rule covers these scalar forms,
not the whole of YAML. Then, that every top-level key of a
skill's frontmatter is
either a key of the Agent Skills specification (`name`, `description`,
`license`, `compatibility`, `metadata`, `allowed-tools`) or a declared shell
extension (`license_source`, `risk`, `tier`, `source`, `upstream_commit`,
`date_added`, `disallowed-tools`, `paths`, `when_to_use`, `argument-hint`,
`user-invocable`, `disable-model-invocation`, `context`, `agent`, `model`,
`effort`, `hooks` — the list is `SHELL_FRONTMATTER_KEYS` in
`tests/cc/checks.py`). A folded (`>`) or literal (`|`) description block is
joined before measuring. Limits from the specification: the skill name is
kebab-case within 64 characters, the description is within 1024 characters and
carries a trigger phrase (`use when`, `load when`, `use before`, …; a negated
phrase — `do not use when`, `never load for` — does not count), compatibility
is within 500 characters.

**How it fails.** You added a key nobody declared, or a description lost its
trigger phrase or grew past the limit. The message names the skill and the key.

## 14. Personal absolute paths

**What it checks.** That no tracked file with a text extension (the
`TEXT_EXTS` list in `tests/cc/base.py`: `.py`, `.md`, `.json`, `.yaml`, `.yml`,
`.toml`, `.sh`, `.txt`, `.cfg`, `.ini`, `.js`, `.ts`, `.html`, `.css`, `.xml`,
`.jsonl`, `.sql`, `.ps1`) names the home directory of a concrete user:
`/Users/<name>/` or `C:/Users/<name>/` (for the `C:` form either slash, either
case and a doubled backslash count). Names that are placeholders (`example`,
`user`, `username`,
`you`, `yourname`, `me`, `name`) pass. A file whose extension is not in that
list (a ledger file, for example) is not read. `verify/red/` is a named
exclusion: a recorded failing run quotes a real traceback verbatim, and editing
that evidence to hide a home path would falsify the proof.

**How it fails.** A document, a fixture or a test quotes a path from the
machine it was written on. The message names the file, the line and the path.

## 15. Skill bundle imports

**What it checks.** That a skill directory is self-contained for its Python
scripts: every import whose top-level name is a directory or a `.py` file of
that skill directory (a local import, `from scripts.utils import parse_skill_md`
in a skill that carries a `scripts/` directory) resolves inside the same skill
directory: the module file, the package directory, or — for `from X import name`
on a package without `__init__.py` — the named submodule. A relative import
must resolve inside the skill directory. Imports of the standard library or of
a third party are not read; names imported from a package with `__init__.py`
or from a module file are not checked beyond the module itself. The check
covers the skill's own files, not the whole dependency graph: an import that
names a module outside the skill directory (`risk_engine`, `tests`) is read as
third party and left alone.

**How it fails.** A script names a local module that is not there, or a
relative import that does not resolve inside the skill directory or leaves it.
The message names the script and the import.
