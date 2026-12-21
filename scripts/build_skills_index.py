#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build skills_index.json (manifest v1) and its data/ mirror.

Usage:
  python scripts/build_skills_index.py           # write both files
  python scripts/build_skills_index.py --check   # verify they are fresh
  python scripts/build_skills_index.py --json    # print the payload

The manifest is generated from .claude/skills/*/SKILL.md frontmatter: one entry
per skill, sorted by id. Never hand-edit the generated files; edit the skill
and re-run this script. The schema is schemas/skills-index.v1.schema.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude" / "skills"
CANONICAL = ROOT / "skills_index.json"
MIRROR = ROOT / "data" / "skills_index.json"
RISK_LEVELS = ("none", "safe", "critical", "offensive", "unknown")
TIERS = ("recommended", "experimental", "reference")
DEFAULT_TIER = "experimental"


def _frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    fields: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        fields[key.strip()] = value
    return fields


def build_entries(root: Path = ROOT) -> list[dict]:
    skills = root / ".claude" / "skills"
    entries: list[dict] = []
    for directory in sorted(p for p in skills.iterdir() if p.is_dir() and not p.name.startswith(".")):
        skill_md = directory / "SKILL.md"
        if not skill_md.exists():
            continue
        fields = _frontmatter(skill_md.read_text(encoding="utf-8"))
        risk = fields.get("risk") or "unknown"
        if risk not in RISK_LEVELS:
            risk = "unknown"
        tier = (fields.get("tier") or DEFAULT_TIER).strip().lower()
        if tier not in TIERS:
            tier = DEFAULT_TIER
        entries.append({
            "id": directory.name,
            "path": f".claude/skills/{directory.name}",
            "name": fields.get("name") or directory.name,
            "description": fields.get("description", ""),
            "license": fields.get("license", ""),
            "license_source": fields.get("license_source", ""),
            "compatibility": fields.get("compatibility", ""),
            "risk": risk,
            "tier": tier,
            "source": fields.get("source") or "self",
            "date_added": fields.get("date_added") or None,
        })
    return entries


def render(entries: list[dict]) -> bytes:
    return (json.dumps(entries, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _fresh(root: Path = ROOT, entries: list[dict] | None = None) -> list[str]:
    entries = build_entries(root) if entries is None else entries
    expected = render(entries)
    problems: list[str] = []
    canonical = root / "skills_index.json"
    mirror = root / "data" / "skills_index.json"
    for path, label in ((canonical, "skills_index.json"), (mirror, "data/skills_index.json")):
        if not path.exists():
            problems.append(f"{label} is missing (run scripts/build_skills_index.py)")
        elif path.read_bytes() != expected:
            problems.append(f"{label} is stale (run scripts/build_skills_index.py)")
    if canonical.exists() and mirror.exists() and canonical.read_bytes() != mirror.read_bytes():
        problems.append("data/skills_index.json is not a byte-for-byte mirror of skills_index.json")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the skills manifest v1 and its mirror")
    parser.add_argument("--check", action="store_true", help="verify the files are fresh; write nothing")
    parser.add_argument("--json", action="store_true", help="print the payload to stdout")
    args = parser.parse_args(argv)
    entries = build_entries()
    if args.json:
        sys.stdout.buffer.write(render(entries))
        return 0
    if args.check:
        problems = _fresh(entries=entries)
        for problem in problems:
            print(f"STALE: {problem}")
        if problems:
            return 1
        print(f"skills manifest fresh: {len(entries)} skills, mirror matches")
        return 0
    payload = render(entries)
    for path in (CANONICAL, MIRROR):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    print(f"wrote {CANONICAL.relative_to(ROOT)} and {MIRROR.relative_to(ROOT)} ({len(entries)} skills)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
