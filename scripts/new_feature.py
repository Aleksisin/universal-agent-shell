#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create a feature folder from templates/feature/.

Usage:
    python3 scripts/new_feature.py <slug> [--root DIR]

Copies REQUEST.md, RESEARCH.md, PLAN.md, IMPLEMENT.md into
<root>/features/<slug>/ with the layout the feature-workflow guide
describes, and refuses an existing folder. <slug> is lowercase letters,
digits, and hyphens.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
LAYOUT = (
    ("REQUEST.md", "REQUEST.md"),
    ("RESEARCH.md", "research/RESEARCH.md"),
    ("PLAN.md", "plan/PLAN.md"),
    ("IMPLEMENT.md", "implement/IMPLEMENT.md"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a feature folder from templates/feature/.")
    parser.add_argument("slug", help="feature slug: lowercase letters, digits, hyphens")
    parser.add_argument("--root", default=str(ROOT), help="project root (default: the repository root)")
    args = parser.parse_args(argv)
    if not SLUG_RE.match(args.slug):
        print(f"REFUSED: slug must match {SLUG_RE.pattern}: {args.slug!r}", file=sys.stderr)
        return 2
    root = Path(args.root).resolve()
    templates = root / "templates" / "feature"
    target = root / "features" / args.slug
    if target.exists():
        print(f"REFUSED: {target} already exists", file=sys.stderr)
        return 2
    missing = [src for src, _ in LAYOUT if not (templates / src).exists()]
    if missing:
        print(f"REFUSED: templates missing: {', '.join(missing)}", file=sys.stderr)
        return 2
    for src, dst in LAYOUT:
        destination = target / dst
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(templates / src, destination)
    print(f"created {target}")
    print("next: fill REQUEST.md, then write research/RESEARCH.md and its GO/NO-GO verdict")
    return 0


if __name__ == "__main__":
    sys.exit(main())
