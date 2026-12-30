#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit the commit SHAs the handoff journal cites.

Usage:
  python scripts/journal_claims.py [--journal PATH] [--rev REV] [--json]

The journal names commits as evidence ("review artifacts on b3357b5 PASS").
A short SHA is a claim about this repository's history: the commit must
exist and must be an ancestor of the revision being checked (default HEAD).
Three states are reported separately, never collapsed:

  ancestor      the commit exists and is reachable from the revision;
  not-ancestor  the commit exists but is not reachable from the revision
                (a claim about another line of history);
  unknown       git could not answer (not a commit, or git unavailable) —
                the claim is unverified, not refuted.

Exit: 0 when every cited SHA is an ancestor, 1 when any is not an ancestor
or unknown, 2 when the journal cannot be read.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JOURNAL = ROOT / "docs" / "handoff" / "changelog.md"
SHA_RE = re.compile(r"\b[0-9a-f]{7,40}\b")


def cited_shas(text: str) -> list[str]:
    """Short commit SHAs the journal text cites, in order of first appearance."""
    seen: list[str] = []
    for match in SHA_RE.finditer(text):
        token = match.group(0)
        if token not in seen:
            seen.append(token)
    return seen


def refuse_option_like(ref: str, flag: str) -> None:
    """A revision that starts with '-' is read by git as an OPTION, not a ref."""
    if not isinstance(ref, str) or not ref.strip():
        raise ValueError(f"{flag} is empty: a revision is required")
    if ref.lstrip().startswith("-"):
        raise ValueError(
            f"{flag} {ref!r} starts with '-': it would be read as a git option, not a revision. "
            "Use a revision name, e.g. --rev HEAD"
        )


def _git(args: list[str], root: Path = ROOT) -> tuple[int, str]:
    try:
        proc = subprocess.run(["git", *args], cwd=str(root), capture_output=True, timeout=20,
                              check=False, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    except (OSError, subprocess.TimeoutExpired) as error:
        return 127, str(error)
    return proc.returncode, proc.stderr.decode("utf-8", errors="replace").strip()


def classify(sha: str, rev: str, root: Path = ROOT) -> str:
    """'ancestor', 'not-ancestor' or 'unknown' for one cited SHA."""
    code, _ = _git(["cat-file", "-e", f"{sha}^{{commit}}"], root)
    if code != 0:
        return "unknown"
    code, _ = _git(["merge-base", "--is-ancestor", sha, rev], root)
    if code == 0:
        return "ancestor"
    if code == 1:
        return "not-ancestor"
    return "unknown"


def audit(text: str, rev: str, root: Path = ROOT) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {"ancestor": [], "not-ancestor": [], "unknown": []}
    for sha in cited_shas(text):
        result[classify(sha, rev, root)].append(sha)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit the commit SHAs cited by the handoff journal",
        epilog=(
            "Examples:\n"
            "  python scripts/journal_claims.py\n"
            "  python scripts/journal_claims.py --rev HEAD --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--journal", default=str(DEFAULT_JOURNAL), help="journal file to scan")
    parser.add_argument("--rev", default="HEAD", help="revision the cited commits must be ancestors of")
    parser.add_argument("--json", action="store_true", help="print the verdict as JSON")
    args = parser.parse_args(argv)
    try:
        text = Path(args.journal).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        print(f"cannot read journal: {error}")
        return 2
    try:
        refuse_option_like(args.rev, "--rev")
    except ValueError as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    result = audit(text, args.rev)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for state in ("ancestor", "not-ancestor", "unknown"):
            for sha in result[state]:
                print(f"{state}: {sha}")
        print(f"cited: {sum(len(v) for v in result.values())}, "
              f"ancestor: {len(result['ancestor'])}, "
              f"not-ancestor: {len(result['not-ancestor'])}, "
              f"unknown: {len(result['unknown'])}")
    return 0 if not result["not-ancestor"] and not result["unknown"] else 1


if __name__ == "__main__":
    sys.exit(main())
