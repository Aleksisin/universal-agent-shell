#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single classification of generated, mixed and runtime-managed files.

Usage:
  python scripts/workflow_contract.py [--json] [--shell] [--include-mixed]

Classes:
  generated  - written by a script from tracked inputs; never hand-edited;
               regenerate with the named command and commit the output;
  mixed      - a hand-written file carrying a generated section (none today);
  runtime    - created by a tool or a session, never tracked in the repo.

Ordinary changes edit the inputs or the source skill and regenerate; a pull
request that hand-edits a generated file is rejected by review.
"""

from __future__ import annotations

import argparse
import json
import sys

GENERATED: dict[str, str] = {
    "skills_index.json": "python3 scripts/build_skills_index.py",
    "data/skills_index.json": "python3 scripts/build_skills_index.py",
    "docs/guides/diagrams/shell-architecture.html": "python3 scripts/render_architecture_map.py",
    "docs/guides/diagrams/shell-architecture.svg": "python3 scripts/render_architecture_map.py",
    "README.md": "python3 scripts/render_architecture_map.py",
}
MIXED: dict[str, str] = {}
RUNTIME: tuple[str, ...] = (
    "project.json",
    ".claude/settings.local.json",
    ".governance/",
    ".agents/skills",
    "docs/handoff/andon.md",
)


def managed(include_mixed: bool = False) -> list[str]:
    files = sorted(GENERATED)
    if include_mixed:
        files += sorted(MIXED)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Classify generated and managed files of the shell")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--shell", action="store_true")
    parser.add_argument("--include-mixed", action="store_true")
    args = parser.parse_args(argv)
    files = managed(args.include_mixed)
    if args.json:
        print(json.dumps({
            "generated": GENERATED, "mixed": MIXED, "runtime": list(RUNTIME),
            "managed": files,
        }, ensure_ascii=False, indent=2))
        return 0
    if args.shell:
        print(" ".join(files))
        return 0
    for path in files:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
