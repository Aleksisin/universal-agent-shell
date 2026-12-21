#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Skill usage report from the local Hermes session store.

Usage:
  python scripts/skill_usage_report.py [--db <state.db>] [--json]

Opens the database read-only and counts direct skill invocations found in the
tool_calls JSON of stored messages (a call to skill_view with a name). Prompts,
transcripts and message bodies are never printed or stored: only per-skill
counts and the list of skills with zero recorded calls. The library is never
modified. Default database: $HERMES_HOME/state.db, else
%LOCALAPPDATA%/hermes/state.db, else ~/.hermes/state.db.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def extract_skill_calls(tool_calls_text: str) -> list[str]:
    """Return skill names named in a tool_calls JSON blob (skill_view calls only)."""
    if not tool_calls_text or "skill_view" not in tool_calls_text:
        return []
    try:
        calls = json.loads(tool_calls_text)
    except (ValueError, TypeError):
        return []
    names: list[str] = []
    stack = calls if isinstance(calls, list) else [calls]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            function = item.get("function")
            name = item.get("name")
            if not name and isinstance(function, dict):
                name = function.get("name")
            if name == "skill_view":
                arguments = item.get("arguments")
                if arguments is None and isinstance(item.get("function"), dict):
                    arguments = item["function"].get("arguments")
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except ValueError:
                        arguments = {}
                if isinstance(arguments, dict):
                    skill = arguments.get("name") or arguments.get("skill")
                    if isinstance(skill, str) and SKILL_NAME_RE.match(skill):
                        names.append(skill)
                continue
            for value in item.values():
                if isinstance(value, (dict, list)):
                    stack.append(value)
        elif isinstance(item, list):
            stack.extend(item)
    return names


def default_db() -> Path:
    home = os.environ.get("HERMES_HOME")
    candidates = []
    if home:
        candidates.append(Path(home) / "state.db")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "hermes" / "state.db")
    candidates.append(Path.home() / ".hermes" / "state.db")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def count_usage(db: Path) -> dict[str, int]:
    connection = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    counts: dict[str, int] = {}
    try:
        cursor = connection.execute("SELECT tool_calls FROM messages WHERE tool_calls IS NOT NULL AND tool_calls LIKE '%skill_view%'")
        for (blob,) in cursor:
            for name in extract_skill_calls(blob if isinstance(blob, str) else blob.decode("utf-8", "replace")):
                counts[name] = counts.get(name, 0) + 1
    finally:
        connection.close()
    return counts


def manifest_ids() -> list[str]:
    path = ROOT / "skills_index.json"
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return sorted(entry["id"] for entry in entries if isinstance(entry, dict) and entry.get("id"))


def report(counts: dict[str, int], known: list[str]) -> dict:
    known_set = set(known)
    used = {k: v for k, v in counts.items() if k in known_set or not known_set}
    unknown = {k: v for k, v in counts.items() if known_set and k not in known_set}
    zero = sorted(k for k in known if k not in counts)
    return {
        "skills": len(known),
        "with_calls": sorted(used.items(), key=lambda pair: (-pair[1], pair[0])),
        "unknown_called": sorted(unknown.items()),
        "zero_use": zero,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Count direct skill invocations from the local session store")
    parser.add_argument("--db", default=None, help="path to state.db (read-only)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    db = Path(args.db) if args.db else default_db()
    if not db.exists():
        print(f"ERROR: session database not found: {db}", file=sys.stderr)
        return 1
    payload = report(count_usage(db), manifest_ids())
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"direct skill calls recorded (local counters only): {payload['skills']} skills in manifest")
        for name, count in payload["with_calls"]:
            print(f"  used {count:4d}  {name}")
        for name, count in payload["unknown_called"]:
            print(f"  used {count:4d}  {name} (not in manifest)")
        print(f"zero recorded calls: {len(payload['zero_use'])} of {payload['skills']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
