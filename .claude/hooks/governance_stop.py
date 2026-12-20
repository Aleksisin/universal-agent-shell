#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stop hook: blocks silent quality weakening in changed lines.

Scans the added lines of ``git diff HEAD`` (or of a unified diff supplied on
stdin) for:

- bare ``# noqa`` (without a code), bare ``# type: ignore``, ``# pylint: disable``;
- empty function bodies (``def ...: pass`` / ``...`` only);
- ``lambda ...: None``.

Narrow forms ``# noqa: CODE`` and ``# type: ignore[CODE]`` are allowed: they are
addressed and visible. Only Python files are scanned; ``tests/`` and
``.claude/hooks/`` are exempt (fixtures, and the patterns themselves live
there). Exit 2 with the named lines; exit 0 otherwise.

Declared limits: this is best effort on the diff against HEAD. Untracked files
are not in the diff, a semantic weakening of a test with the same assert count
is invisible, and stubs other than ``pass``/``...``/``lambda: None`` are out of
the heuristic. A repeated stop is not blocked twice (``stop_hook_active``).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

SUPPRESSION = (
    (re.compile(r"#\s*noqa\b(?!:\s?[A-Za-z0-9])", re.IGNORECASE), "bare # noqa"),
    (re.compile(r"#\s*type:\s*ignore(?!\[)"), "# type: ignore without code"),
    (re.compile(r"#\s*pylint:\s*disable"), "# pylint: disable"),
)
DEF_HEAD = re.compile(r"^(\s*)(?:async\s+)?def\s+\w+\s*\(.*\)\s*(?:->[^:]*)?:\s*(.*)$")
LAMBDA_NONE = re.compile(r"\blambda\b[^:\n]*:\s*None\b")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
EXEMPT_PREFIXES = ("tests/", ".claude/hooks/")


def _git_diff() -> str | None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "HEAD", "--unified=0", "--", "*.py"],
            capture_output=True,
            timeout=15,
            check=False,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def _stdin_diff() -> str | None:
    """Read stdin: JSON payload (stop_hook_active) or a raw unified diff."""
    try:
        data = sys.stdin.read()
    except (OSError, ValueError):
        return None
    if not data.strip():
        return None
    stripped = data.lstrip()
    if stripped.startswith("{"):
        try:
            payload = json.loads(data)
        except ValueError:
            return None
        if isinstance(payload, dict) and payload.get("stop_hook_active"):
            return ""
        diff = payload.get("diff") if isinstance(payload, dict) else None
        return diff if isinstance(diff, str) else None
    if stripped.startswith("diff --git") or "@@ " in data:
        return data
    return None


def parse_added_lines(patch: str) -> list[tuple[str, int, str]]:
    """Added lines of a unified diff: (path, line number, text)."""
    added: list[tuple[str, int, str]] = []
    path: str | None = None
    new_line = 0
    in_hunk = False
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            path, in_hunk = None, False
            continue
        if not in_hunk:
            if line.startswith("+++ b/"):
                path = line[len("+++ b/"):]
                continue
            if line.startswith("--- "):
                continue
        hunk = HUNK.match(line)
        if hunk:
            in_hunk = True
            new_line = int(hunk.group(1))
            continue
        if path is None:
            continue
        if line.startswith("+"):
            added.append((path, new_line, line[1:]))
            new_line += 1
        elif line.startswith(" "):
            # context line of a stdin diff (git --unified=0 has none)
            new_line += 1
        elif line.startswith("-"):
            continue
    return added


def _exempt(path: str) -> bool:
    return path.startswith(EXEMPT_PREFIXES) or not path.endswith(".py")


def _stub_body(lines: list[tuple[int, str]], index: int) -> list[int] | None:
    """Line numbers of an empty body starting at def-head ``index``."""
    head = DEF_HEAD.match(lines[index][1])
    if not head:
        return None
    indent = len(head.group(1))
    rest = head.group(2).split("#", 1)[0].strip()
    if rest in ("pass", "..."):
        return [lines[index][0]]
    if rest:
        return None
    body: list[int] = []
    meaningful: list[int] = []
    for number, text in lines[index + 1:]:
        stripped = text.strip()
        if not stripped:
            continue
        if len(text) - len(text.lstrip()) <= indent:
            break
        body.append(number)
        if stripped.startswith("#"):
            # comments do not make a body non-stub
            continue
        meaningful.append(number)
    if body and meaningful and all(
        next(t for n, t in lines if n == number).split("#", 1)[0].strip() in ("pass", "...")
        for number in meaningful
    ):
        return [lines[index][0], *body]
    return None


def findings(patch: str) -> list[str]:
    added = [(path, number, text) for path, number, text in parse_added_lines(patch) if not _exempt(path)]
    result: list[str] = []
    by_file: dict[str, list[tuple[int, str]]] = {}
    for path, number, text in added:
        by_file.setdefault(path, []).append((number, text))
        for regex, kind in SUPPRESSION:
            if regex.search(text):
                result.append(f"{path}:{number}: {kind} - {text.strip()}")
                break
        if LAMBDA_NONE.search(text):
            result.append(f"{path}:{number}: lambda returning None - {text.strip()}")
    for path, lines in by_file.items():
        for index, (number, _text) in enumerate(lines):
            stub = _stub_body(lines, index)
            if stub:
                result.append(f"{path}:{number}: empty stub (pass/...) - lines {stub}")
    return result


def main() -> int:
    for stream in (sys.stdin, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    patch = _stdin_diff()
    if patch is None:
        patch = _git_diff()
    if not patch:
        return 0
    found = findings(patch)
    if not found:
        return 0
    print("governance_stop: silent quality weakening in changed lines:", file=sys.stderr)
    for item in found[:20]:
        print(f"  - {item}", file=sys.stderr)
    if len(found) > 20:
        print(f"  ... and {len(found) - 20} more", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
