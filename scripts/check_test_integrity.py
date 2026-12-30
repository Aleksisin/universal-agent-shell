#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diff-scoped guard against faked green tests (idea after mocktrap, MIT).

Usage:
  python scripts/check_test_integrity.py --base <ref> [--head <ref>] [--json] [--soft]
  python scripts/check_test_integrity.py --diff-file <path> [--json] [--soft]

Rules (added lines only):
  TI01 unconditional-skip  - an unconditional skip/ignore added to a test
  TI02 tautological-assert - an assertion that cannot fail
  TI03 self-mock           - the module under test is mocked in its own tests
  TI04 test-env-branch     - a production branch on a test environment marker
  TI05 early-return        - a test body that returns before any assertion
                             (a vacuous pass: the test exists but checks nothing)

An added line carrying `test-allow: <reason>` disables the rules for that file.
An unknown option is an error: a typo must not select a weaker mode.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ALLOW_RE = re.compile(r"test-allow:\s*\S+")
TEST_PATH_RE = re.compile(r"(^|/)(test_[^/]+\.py$|tests?/.*\.(py|js|ts|tsx|go|rs)$|\.(test|spec)\.(js|ts|tsx)$)")
SKIP_PATTERNS = (
    re.compile(r"^\s*@(?:unittest\.)?skip\s*\(") ,
    re.compile(r"^\s*@(?:unittest\.)?skip\s*$"),
    re.compile(r"^\s*@pytest\.mark\.skip(?:\(|\s|$)"),
    re.compile(r"^\s*self\.skipTest\("),
    re.compile(r"^\s*#\[ignore\]"),
    re.compile(r"\b(?:test|it|describe)\.skip\s*\("),
    re.compile(r"\{\s*skip\s*:"),
)
TAUTOLOGY_PATTERNS = (
    re.compile(r"^\s*assert\s+(?:True|1)\s*$"),
    re.compile(r"^\s*assert\s+(True|1)\s*,"),
    re.compile(r"^\s*self\.assert(?:True|Equal)\(\s*(True)\s*(?:,\s*True\s*)?\)"),
    re.compile(r"^\s*self\.assertEqual\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*,\s*\1\s*\)"),
    re.compile(r"\bexpect\(\s*true\s*\)\.toBe\(\s*true\s*\)"),
    re.compile(r"\bassert\(\s*true\s*\)"),
)
TEST_ENV_PATTERNS = (
    re.compile(r"NODE_ENV\s*===?\s*['\"]test['\"]"),
    re.compile(r"process\.env\.NODE_ENV\s*===?\s*['\"]test['\"]"),
    re.compile(r"PYTEST_CURRENT_TEST"),
    re.compile(r"os\.environ(?:\.get\()?\s*\[?\s*['\"]TESTING['\"]"),
)
PRODUCTION_EXTS = (".py", ".js", ".ts", ".tsx", ".go", ".rs")
#: A return at the top level of a test body is a vacuous pass: the test exists
#: but reaches no assertion (the omni-test `if (!up) return` class).
EARLY_RETURN_RE = re.compile(r"^\s*(?:if\s+\(.*\)\s*)?return\s*;?\s*$")


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    line: int | None
    text: str


@dataclass(frozen=True)
class AddedLine:
    path: str
    line: int | None
    text: str


def parse_diff(diff_text: str) -> list[AddedLine]:
    """Extract added lines (no +++ header) with their new-file line numbers."""
    added: list[AddedLine] = []
    path = ""
    new_line = None
    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            target = raw[4:].strip()
            path = target[2:] if target.startswith("b/") else target
            continue
        if raw.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,(\d+))?", raw)
            new_line = int(match.group(1)) if match else None
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            if new_line is not None:
                added.append(AddedLine(path, new_line, raw[1:]))
                new_line += 1
            continue
        if new_line is not None and not raw.startswith("-"):
            new_line += 1
    return added


def _is_test(path: str) -> bool:
    return bool(TEST_PATH_RE.search(path.replace("\\", "/")))


def _module_under_test(path: str) -> str | None:
    name = Path(path).name
    stem = name.rsplit(".", 1)[0]
    if stem.startswith("test_"):
        return stem[5:]
    if stem.endswith((".test", ".spec")):
        return stem.rsplit(".", 1)[0]
    if stem.startswith("test-"):
        return stem[5:]
    return None


def scan_diff(diff_text: str) -> list[Finding]:
    added = parse_diff(diff_text)
    allowed_paths = {item.path for item in added if ALLOW_RE.search(item.text)}
    findings: list[Finding] = []
    for item in added:
        if item.path in allowed_paths:
            continue
        path = item.path.replace("\\", "/")
        is_test = _is_test(path)
        if is_test:
            if EARLY_RETURN_RE.search(item.text):
                findings.append(Finding("TI05", path, item.line, item.text.strip()))
                continue
            if any(pattern.search(item.text) for pattern in SKIP_PATTERNS):
                findings.append(Finding("TI01", path, item.line, item.text.strip()))
                continue
            if any(pattern.search(item.text) for pattern in TAUTOLOGY_PATTERNS):
                findings.append(Finding("TI02", path, item.line, item.text.strip()))
                continue
            module = _module_under_test(path)
            if module:
                mock_pat = re.compile(r"(?:patch|setattr)\(\s*['\"]" + re.escape(module) + r"(?:\.|['\"])")
                sysmod_pat = re.compile(r"sys\.modules\[\s*['\"]" + re.escape(module) + r"['\"]\s*\]\s*=\s*\w*Mock")
                if mock_pat.search(item.text) or sysmod_pat.search(item.text):
                    findings.append(Finding("TI03", path, item.line, item.text.strip()))
        elif Path(path).suffix in PRODUCTION_EXTS:
            if any(pattern.search(item.text) for pattern in TEST_ENV_PATTERNS):
                findings.append(Finding("TI04", path, item.line, item.text.strip()))
    return findings


def _refuse_option_like(ref: str, flag: str) -> None:
    """A revision that starts with '-' is read by git as an OPTION, not a ref.

    Measured: `--base=--output=<path>` made git create the file `<path>..HEAD`
    (out-of-tree write, exit 0). The refusal stands BEFORE any git call.
    """
    if not isinstance(ref, str) or not ref.strip():
        raise ValueError(f"{flag} is empty: a revision is required")
    if ref.lstrip().startswith("-"):
        raise ValueError(
            f"{flag} {ref!r} starts with '-': it would be read as a git option, not a revision. "
            "Use a revision name, e.g. --base HEAD~1 --head HEAD"
        )


def _git_diff(base: str, head: str) -> str:
    _refuse_option_like(base, "--base")
    _refuse_option_like(head, "--head")
    proc = subprocess.run(
        ["git", "diff", "--unified=0", f"{base}..{head}"],
        cwd=str(ROOT), capture_output=True, text=True, errors="replace", check=False,
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1"),
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "git diff failed")
    return proc.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Diff-scoped guard against faked green tests", add_help=True,
        epilog=(
            "Examples:\n"
            "  python scripts/check_test_integrity.py --base HEAD~1 --head HEAD\n"
            "  python scripts/check_test_integrity.py --diff-file changes.diff --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--diff-file", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--soft", action="store_true")
    args = parser.parse_args(argv)
    if not args.base and not args.diff_file:
        parser.error("either --base or --diff-file is required")
    try:
        diff = args.diff_file.read_text(encoding="utf-8") if args.diff_file else _git_diff(args.base, args.head)
    except ValueError as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    findings = scan_diff(diff)
    if args.json:
        print(json.dumps({"findings": [asdict(item) for item in findings]}, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item.rule} {item.path}:{item.line or 0} - {item.text}")
        print(f"RESULT: {len(findings)} finding(s)")
    if args.soft:
        return 0
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
