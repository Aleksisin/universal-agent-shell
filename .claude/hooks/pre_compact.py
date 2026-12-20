#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PreCompact hook: save a bounded snapshot of the state before compaction.

Writes ``.governance/compaction-snapshots/<timestamp>.md`` with the first 80
lines of ``docs/handoff/state.md`` and prints a reminder to re-read the
snapshot after compaction. Advisory: exits 0; a failure is printed, never
raised (blocking compaction on a snapshot error would trap the session).
The root can be overridden with SHELL_HOOK_ROOT for tests.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

MAX_LINES = 80


def repo_root() -> Path:
    override = os.environ.get("SHELL_HOOK_ROOT")
    return Path(override) if override else Path(__file__).resolve().parents[2]


def main() -> int:
    root = repo_root()
    state = root / "docs" / "handoff" / "state.md"
    if state.exists():
        try:
            lines = state.read_text(encoding="utf-8", errors="replace").splitlines()[:MAX_LINES]
        except OSError as error:
            lines = [f"docs/handoff/state.md is unreadable: {error}"]
    else:
        lines = ["docs/handoff/state.md is missing"]
    target = root / ".governance" / "compaction-snapshots" / f"{time.strftime('%Y%m%d-%H%M%S')}.md"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# Pre-compact snapshot\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
        print(
            f"PreCompact: state snapshot saved to {target.relative_to(root).as_posix()}; "
            "after compaction re-read docs/handoff/state.md"
        )
    except OSError as error:
        print(f"PreCompact: snapshot not saved: {error}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
