#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create a new project with the universal agent shell installed.

Usage:
  python scripts/new_project.py <dir> [--name N] [--junction-skills] [--force]

Steps: create the directory, git init, adopt the shell (hooks enabled), and make
the first commit. Nothing is pushed. Stdlib only; Windows-safe.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from adopt_shell import adopt  # noqa: E402


def _git(directory: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(directory), *args], capture_output=True, text=True,
        errors="replace", check=False
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="New project with the universal agent shell")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--name", default=None)
    parser.add_argument("--junction-skills", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    target = args.directory.resolve()
    try:
        adopt(target, force=args.force, junction_skills=args.junction_skills,
              hooks=False, name=args.name)
    except SystemExit as error:
        print(error, file=sys.stderr)
        return 1

    if not (target / ".git").exists():
        init = _git(target, "init")
        if init.returncode != 0:
            print(f"git init failed: {init.stderr.strip()}", file=sys.stderr)
            return 1
        # hooks must exist before the first commit
        _git(target, "config", "core.hooksPath", ".githooks")

    add = _git(target, "add", "-A")
    if add.returncode != 0:
        print(f"git add failed: {add.stderr.strip()}", file=sys.stderr)
        return 1
    # A scratch environment often has no git identity. Prefer the configured
    # one; fall back to a project-local identity so the bootstrap completes.
    name_proc = _git(target, "config", "user.name")
    mail_proc = _git(target, "config", "user.email")
    commit_args = ["commit", "-m", "chore: initial project with universal-agent-shell"]
    if not name_proc.stdout.strip():
        commit_args = ["-c", "user.name=Project", *commit_args]
    if not mail_proc.stdout.strip():
        commit_args = ["-c", "user.email=project@local", *commit_args]
    commit = _git(target, *commit_args)
    if commit.returncode != 0:
        detail = (commit.stderr or commit.stdout).strip()
        print(f"git commit failed: {detail}", file=sys.stderr)
        return 1
    print(f"project created: {target} (first commit made, nothing pushed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
