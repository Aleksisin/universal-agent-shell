#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SessionStart hook: print the snapshot header and the rulebook marker status.

Advisory: exits 0 even when a carrier is missing (the failure is printed).
The output goes into the session context. The root can be overridden with
SHELL_HOOK_ROOT for tests.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

MARKER = "SHELL-RULEBOOK-LOADED-1"
HEADER_LINES = 12


def repo_root() -> Path:
    override = os.environ.get("SHELL_HOOK_ROOT")
    return Path(override) if override else Path(__file__).resolve().parents[2]


def main() -> int:
    root = repo_root()
    lines = ["SHELL SESSION START"]

    rulebook = root / "AGENTS.md"
    if rulebook.exists():
        try:
            text = rulebook.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            lines.append(f"rulebook marker: unreadable ({error})")
        else:
            tail = [line for line in text.splitlines() if line.strip()]
            ok = bool(tail) and tail[-1].strip() == MARKER
            lines.append(
                "rulebook marker: OK" if ok
                else f"rulebook marker: MISSING (read AGENTS.md as a file; expected {MARKER})"
            )
    else:
        lines.append("rulebook marker: AGENTS.md is missing")

    state = root / "docs" / "handoff" / "state.md"
    if state.exists():
        try:
            text = state.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            lines.append(f"snapshot header: unreadable ({error})")
        else:
            body = [line for line in text.splitlines() if line.strip()]
            lines.append("snapshot header:")
            lines.extend("  " + line for line in body[:HEADER_LINES])
    else:
        lines.append("snapshot header: docs/handoff/state.md is missing")

    try:
        branch = subprocess.run(
            ["git", "-c", "core.quotePath=false", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=root, capture_output=True, timeout=10, check=False,
        ).stdout.decode("utf-8", errors="replace").strip()
        dirty = subprocess.run(
            ["git", "-c", "core.quotePath=false", "status", "--porcelain"],
            cwd=root, capture_output=True, timeout=10, check=False,
        ).stdout.decode("utf-8", errors="replace").splitlines()
        lines.append(f"git: branch {branch or 'unknown'}, dirty paths {len([item for item in dirty if item.strip()])}")
    except (OSError, subprocess.TimeoutExpired):
        lines.append("git: unavailable")

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
