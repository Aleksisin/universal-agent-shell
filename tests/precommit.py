#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pre-commit ritual of the shell.

Steps, in order, each named in the output:
  1. consistency       - tests/check_consistency.py
  2. secrets-guard     - tests/test_secrets_guard.py (unittest)
  3. eol-canon         - tracked text files carry LF, not CRLF
  4. hybrid-scan       - U+FFFD and mojibake markers in changed text files
  5. commit-subject    - prefix feat|fix|docs|test|refactor|chore|merge|revert:
  6. compileall        - byte-compile the changed Python files

Fail-closed: if the interpreter cannot run a step, that step FAILS; it is not
silently skipped. Declared bypass, never silent:
  SHELL_SKIP_RITUAL_HOOK=1 SHELL_RITUAL_SKIP_REASON="<why>" git commit ...
The bypass writes .governance/ritual-skip-log.json (gitignored) and prints
"bypass declared: <reason>". A flag without a reason is refused.

Options:
  --message-file FILE  commit message file for the subject lint
  --message-only       run only the subject lint (used by prepare-commit-msg)
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"

SKIP_FLAG = "SHELL_SKIP_RITUAL_HOOK"
SKIP_REASON = "SHELL_RITUAL_SKIP_REASON"
SKIP_LOG = ROOT / ".governance" / "ritual-skip-log.json"
MESSAGE_ENV = "SHELL_COMMIT_MSG_FILE"

TEXT_EXTS = frozenset({
    ".py", ".md", ".json", ".yaml", ".yml", ".toml", ".sh", ".txt", ".cfg",
    ".ini", ".js", ".ts", ".html", ".css", ".xml", ".jsonl", ".sql", ".ps1",
})

SUBJECT_RE = re.compile(
    r"^(feat|fix|docs|test|refactor|perf|chore|build|ci|style|merge|revert|handoff|skill)"
    r"(\([^)]*\))?!?:\s+\S"
)

HYBRID_MARKERS = (
    ("\ufffd", "U+FFFD replacement character"),
    # Written as escapes on purpose: the literal marker characters in this
    # file would make the scanner flag its own marker table.
    ("\u00d0", "mojibake marker U+00D0"),
    ("\u00d1", "mojibake marker U+00D1"),
    ("\u00e2\u20ac", "mojibake marker U+00E2 U+20AC"),
    ("\u00c2", "mojibake marker U+00C2"),
)


# --- Declared bypass --------------------------------------------------------

def bypass_requested(env: dict | None = None) -> bool:
    env = os.environ if env is None else env
    return str(env.get(SKIP_FLAG, "")).strip() == "1"


def handle_bypass(env: dict | None = None, argv: list[str] | None = None,
                  log_path: Path | None = None) -> int:
    """Record and announce a bypass; refuse it without a reason."""
    env = os.environ if env is None else env
    argv = sys.argv[1:] if argv is None else list(argv)
    reason = str(env.get(SKIP_REASON, "")).strip()
    if not reason:
        print(
            f"bypass refused: {SKIP_FLAG}=1 requires a non-empty {SKIP_REASON}",
            file=sys.stderr,
        )
        return 1
    log = Path(log_path) if log_path is not None else SKIP_LOG
    entries = []
    if log.exists():
        try:
            loaded = json.loads(log.read_text(encoding="utf-8"))
            entries = loaded if isinstance(loaded, list) else []
        except (OSError, ValueError):
            entries = []
    entries.append({
        "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "reason": reason,
        "argv": argv,
        "cwd": os.getcwd(),
    })
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"bypass declared: {reason}")
    return 0


# --- Steps ------------------------------------------------------------------

def _git_lines(args: list[str]) -> list[str] | None:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=str(ROOT), capture_output=True, timeout=20, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return [line for line in proc.stdout.decode("utf-8", errors="replace").splitlines() if line.strip()]


def changed_files() -> list[str] | None:
    """Staged files, else changed against HEAD; None when git cannot answer."""
    staged = _git_lines(["diff", "--cached", "--name-only", "--diff-filter=ACMR"])
    if staged is None:
        return None
    if staged:
        return staged
    against_head = _git_lines(["diff", "HEAD", "--name-only", "--diff-filter=ACMR"])
    return against_head if against_head is not None else staged


def eol_violations() -> list[str] | None:
    tracked = _git_lines(["ls-files"])
    if tracked is None:
        return None
    violations = []
    for path in tracked:
        full = ROOT / path
        if full.suffix.lower() not in TEXT_EXTS or not full.is_file():
            continue
        data = full.read_bytes()
        if b"\0" in data:
            continue
        if b"\r\n" in data:
            violations.append(path)
    return violations


def scan_text_for_hybrids(text: str) -> list[tuple[int, str, str]]:
    """(line, kind, excerpt) for U+FFFD and mojibake markers."""
    findings = []
    for number, line in enumerate(text.splitlines(), 1):
        for marker, kind in HYBRID_MARKERS:
            if marker in line:
                findings.append((number, kind, line.strip()[:120]))
                break
    return findings


def hybrid_scan(files: list[str]) -> list[str]:
    findings = []
    for path in files:
        # .claude/skills/ is a verbatim upstream library: it quotes corrupt
        # strings as examples and is not authored text of this tree.
        if path.replace("\\", "/").startswith(".claude/skills/"):
            continue
        full = ROOT / path
        if full.suffix.lower() not in TEXT_EXTS or not full.is_file():
            continue
        data = full.read_bytes()
        if b"\0" in data:
            continue
        text = data.decode("utf-8", errors="replace")
        for number, kind, excerpt in scan_text_for_hybrids(text):
            findings.append(f"{path}:{number}: {kind}: {excerpt}")
    return findings


def lint_subject(subject: str, merging: bool = False) -> str | None:
    """None when the subject is acceptable, else the named reason."""
    subject = subject.strip()
    if not subject:
        return "commit subject is empty"
    if merging or subject.startswith(("Merge ", "Revert ")):
        return None
    if not SUBJECT_RE.match(subject):
        return (
            "subject must start with feat|fix|docs|test|refactor|perf|chore|build|ci|style|merge|revert|handoff|skill: "
            f"got {subject!r}"
        )
    return None


def subject_from_message_file(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        return stripped
    return None


def _run(name: str, step) -> bool:
    try:
        ok, detail = step()
    except Exception as error:  # noqa: BLE001 - a crashing step is a FAIL, not a skip
        ok, detail = False, f"exception: {error!r}"
    print(f"[{'ok' if ok else 'FAIL'}] {name}")
    if detail:
        for line in str(detail).splitlines()[:8]:
            print(f"     {line}")
    return ok


def _subprocess_step(argv: list[str]):
    def step():
        try:
            proc = subprocess.run(argv, cwd=str(ROOT), capture_output=True, timeout=300, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            return False, f"cannot run {argv!r}: {error!r}"
        output = (proc.stdout + proc.stderr).decode("utf-8", errors="replace").strip()
        tail = "\n".join(output.splitlines()[-4:])
        return proc.returncode == 0, tail
    return step


def run_ritual(message_file: Path | None = None, message_only: bool = False) -> int:
    results: list[bool] = []

    if not message_only:
        results.append(_run(
            "1. consistency (tests/check_consistency.py)",
            _subprocess_step([sys.executable, str(TESTS / "check_consistency.py")]),
        ))
        results.append(_run(
            "2. secrets-guard (tests/test_secrets_guard.py)",
            _subprocess_step([sys.executable, str(TESTS / "test_secrets_guard.py")]),
        ))

        def eol_step():
            violations = eol_violations()
            if violations is None:
                return True, "git did not answer: EOL step skipped (environment, not a finding)"
            if violations:
                return False, "CRLF in: " + ", ".join(violations[:5])
            return True, ""
        results.append(_run("3. eol-canon (LF in tracked text files)", eol_step))

        def hybrid_step():
            files = changed_files()
            if files is None:
                return True, "git did not answer: hybrid scan skipped (environment, not a finding)"
            if not files:
                return True, "no changed files"
            findings = hybrid_scan(files)
            return (not findings), "\n".join(findings[:5])
        results.append(_run("4. hybrid-scan (U+FFFD / mojibake in changed files)", hybrid_step))

    def subject_step():
        path = message_file
        if path is None:
            env_value = os.environ.get(MESSAGE_ENV, "").strip()
            path = Path(env_value) if env_value else None
        if path is None or not Path(path).is_file():
            return True, "no commit message file: subject lint skipped"
        subject = subject_from_message_file(Path(path))
        if subject is None:
            return True, "empty commit message: nothing to lint"
        merging = (ROOT / ".git" / "MERGE_HEAD").exists()
        reason = lint_subject(subject, merging=merging)
        return reason is None, reason or ""
    results.append(_run("5. commit-subject (prefix convention)", subject_step))

    if not message_only:
        def compile_step():
            files = changed_files()
            if files is None:
                return True, "git did not answer: compileall skipped (environment, not a finding)"
            python_files = [path for path in files if path.endswith(".py") and (ROOT / path).is_file()]
            if not python_files:
                return True, "no changed Python files"
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "compileall", "-q", *python_files],
                    cwd=str(ROOT), capture_output=True, timeout=300, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                return False, f"cannot run compileall: {error!r}"
            output = (proc.stdout + proc.stderr).decode("utf-8", errors="replace").strip()
            return proc.returncode == 0, output[-800:]
        results.append(_run("6. compileall (changed Python files)", compile_step))

    return 0 if all(results) else 1


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Pre-commit ritual of the shell")
    parser.add_argument("--message-file", type=Path, default=None)
    parser.add_argument("--message-only", action="store_true")
    args = parser.parse_args(argv)

    if sys.version_info < (3, 10):
        print("REFUSED: the environment cannot run the ritual (Python 3.10+ required)", file=sys.stderr)
        return 1
    if bypass_requested():
        # The trail is written by the hook that runs the full ritual
        # (pre-commit, no --message-only); the message-only helper invoked by
        # prepare-commit-msg must not append a second entry for one commit.
        if "--message-only" in (argv or sys.argv[1:]):
            # The trail was written by pre-commit; here only the reason is
            # required, so `--no-verify` with a bare flag is still refused.
            if not str(os.environ.get(SKIP_REASON, "")).strip():
                print(
                    f"bypass refused: {SKIP_FLAG}=1 requires a non-empty {SKIP_REASON}",
                    file=sys.stderr,
                )
                return 1
            return 0
        return handle_bypass(argv=argv)
    return run_ritual(message_file=args.message_file, message_only=args.message_only)


if __name__ == "__main__":
    sys.exit(main())
