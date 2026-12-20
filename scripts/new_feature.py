#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create a feature folder from templates/feature/.

Usage:
    python3 scripts/new_feature.py <slug> [--root DIR] [--map]

Copies REQUEST.md, RESEARCH.md, PLAN.md, IMPLEMENT.md into
<root>/features/<slug>/ with the layout the feature-workflow guide
describes, and refuses an existing folder. With --map it also copies the
wayfinder map (MAP.md) and a first decision ticket under tickets/. <slug> is
lowercase letters, digits, and hyphens.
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
    parser.add_argument("--map", action="store_true", help="also create the wayfinder MAP.md and tickets/01-first-decision.md")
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
    layout = list(LAYOUT)
    if args.map:
        layout += [("MAP.md", "MAP.md"), ("TICKET.md", "tickets/01-first-decision.md")]
    missing = [src for src, _ in layout if not (templates / src).exists()]
    if missing:
        print(f"REFUSED: templates missing: {', '.join(missing)}", file=sys.stderr)
        return 2
    for src, dst in layout:
        destination = target / dst
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(templates / src, destination)
    print(f"created {target}")
    if args.map:
        print("next: fill MAP.md, then open tickets under tickets/ and work the frontier")
    else:
        print("next: fill REQUEST.md, then write research/RESEARCH.md and its GO/NO-GO verdict")
    return 0


if __name__ == "__main__":
    sys.exit(main())
