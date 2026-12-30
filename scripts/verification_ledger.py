#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verification ledger: which checks are proven by a failing run and still current.

Usage:
  python scripts/verification_ledger.py status
  python scripts/verification_ledger.py sync <id> --note "ran green on <date>"
  python scripts/verification_ledger.py waive <path> --reason "..."
  python scripts/verification_ledger.py gaps

The ledger is verify/ledger.tsv (tab separated, tracked by git). Columns:
id, property, covers, covers_hash, command, level, red_file, synced_at, note.
- covers: comma-separated files or directories the property is about.
- covers_hash: sha256 over those paths (path, NUL, bytes), set by `sync`.
- red_file: a recorded failing run on a planted defect. A row counts only
  when that file exists and holds a line starting with FAIL, STALE, ERROR or
  RED. A hand-written file is accepted and named as such; prefer the output of
  scripts/mutation_run.py --keep.
- level: exhaustive | bounded | sampled | unit.
States: holds (hash current, red recorded, synced within MAX_AGE_DAYS),
stale (covered code changed), aged (synced longer ago than MAX_AGE_DAYS),
unproven (no usable red file). `status` runs no command. Only `sync` moves the
hash forward and it requires a note; waivers live in verify/waivers.tsv.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "verify" / "ledger.tsv"
WAIVERS = ROOT / "verify" / "waivers.tsv"
COLUMNS = ("id", "property", "covers", "covers_hash", "command", "level", "red_file", "synced_at", "note")
LEVELS = ("exhaustive", "bounded", "sampled", "unit")
RED_MARKERS = ("FAIL", "STALE", "ERROR", "RED")
#: A synced row older than this is "aged": the proof was taken on an old tree.
MAX_AGE_DAYS = 90


def hash_covers(root: Path, covers: list[str]) -> str:
    digest = hashlib.sha256()
    for cover in sorted(covers):
        base = root / cover
        files: list[Path] = []
        if base.is_file():
            files = [base]
        elif base.is_dir():
            files = sorted(p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        for path in files:
            digest.update(path.relative_to(root).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


def read_rows(path: Path = LEDGER) -> list[dict]:
    if not path.exists():
        return []
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    if not lines:
        return []
    header = lines[0].split("\t")
    rows = []
    for line in lines[1:]:
        parts = line.split("\t")
        row = {key: (parts[i] if i < len(parts) else "") for i, key in enumerate(header)}
        rows.append(row)
    return rows


def write_rows(rows: list[dict], path: Path = LEDGER) -> None:
    lines = ["\t".join(COLUMNS)]
    for row in rows:
        lines.append("\t".join(str(row.get(key, "")).replace("\t", " ") for key in COLUMNS))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


RED_LINE_RE = re.compile(r"^\s*(?:\[\d+\]\s+)?(?:FAIL|STALE|ERROR|RED)\b")


def red_ok(root: Path, red_file: str) -> bool:
    if not red_file:
        return False
    path = root / red_file
    if not path.is_file():
        return False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if RED_LINE_RE.match(line):
            return True
    return False


def covers_files(root: Path, covers: list[str]) -> list[Path]:
    files: list[Path] = []
    for cover in covers:
        base = root / cover
        if base.is_file():
            files.append(base)
        elif base.is_dir():
            files = sorted(p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
            files = [p for p in files]
    return files


def stale_files(row: dict, root: Path = ROOT, snapshot: dict[str, str] | None = None) -> list[str]:
    """Files of a row whose bytes differ from the recorded covers_hash.

    With a stored per-file snapshot (path -> sha256) the changed files are
    named; without one the row can only be called stale as a whole and every
    covered file is returned, so the caller knows what to re-read.
    """
    covers = [c.strip() for c in row.get("covers", "").split(",") if c.strip()]
    if not covers:
        return []
    if snapshot is not None:
        changed = []
        for path in covers_files(root, covers):
            relative = path.relative_to(root).as_posix()
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if snapshot.get(relative) != digest:
                changed.append(relative)
        return changed
    if hash_covers(root, covers) == row.get("covers_hash", ""):
        return []
    return [p.relative_to(root).as_posix() for p in covers_files(root, covers)]


def state_of(row: dict, root: Path = ROOT, today: _dt.date | None = None,
              max_age_days: int = MAX_AGE_DAYS) -> str:
    if not red_ok(root, row.get("red_file", "")):
        return "unproven"
    covers = [c.strip() for c in row.get("covers", "").split(",") if c.strip()]
    if not covers:
        return "unproven"
    if hash_covers(root, covers) != row.get("covers_hash", ""):
        return "stale"
    age = age_days(row, today)
    if age is not None and age > max_age_days:
        return "aged"
    return "holds"


def age_days(row: dict, today: _dt.date | None = None) -> int | None:
    """Days since synced_at, or None when the date is missing or unreadable."""
    raw = (row.get("synced_at") or "").strip()
    if not raw:
        return None
    try:
        synced = _dt.date.fromisoformat(raw)
    except ValueError:
        return None
    return ((today or _dt.datetime.now(_dt.timezone.utc).date()) - synced).days


def sync(root: Path, ledger: Path, target_id: str, note: str) -> int:
    rows = read_rows(ledger)
    for row in rows:
        if row.get("id") == target_id:
            if not note.strip():
                print("ERROR: sync requires a non-empty --note", file=sys.stderr)
                return 1
            if not red_ok(root, row.get("red_file", "")):
                print(f"ERROR: {target_id} has no usable red file; record the failing run first", file=sys.stderr)
                return 1
            covers = [c.strip() for c in row.get("covers", "").split(",") if c.strip()]
            row["covers_hash"] = hash_covers(root, covers)
            row["synced_at"] = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d")
            row["note"] = note.strip()
            write_rows(rows, ledger)
            print(f"synced {target_id}: {row['covers_hash'][:12]} {row['synced_at']}")
            return 0
    print(f"ERROR: no ledger row {target_id!r}", file=sys.stderr)
    return 1


def waive(root: Path, waivers: Path, path: str, reason: str) -> int:
    if not reason.strip():
        print("ERROR: waive requires --reason", file=sys.stderr)
        return 1
    if not (root / path).exists():
        print(f"ERROR: path not found: {path}", file=sys.stderr)
        return 1
    waivers.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    if waivers.exists():
        existing = [line for line in waivers.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not existing:
        existing = ["path\treason"]
    for line in existing[1:]:
        if line.split("\t")[0] == path:
            print(f"waiver already recorded for {path}")
            return 0
    existing.append(f"{path}\t{reason.strip()}")
    waivers.write_bytes(("\n".join(existing) + "\n").encode("utf-8"))
    print(f"waived {path}")
    return 0


def gaps(root: Path, ledger: Path, waivers: Path) -> list[str]:
    rows = read_rows(ledger)
    covered: set[Path] = set()
    for row in rows:
        for cover in [c.strip() for c in row.get("covers", "").split(",") if c.strip()]:
            base = root / cover
            if base.is_file():
                covered.add(base.resolve())
            elif base.is_dir():
                covered.update(p.resolve() for p in base.rglob("*") if p.is_file())
    waived: set[Path] = set()
    if waivers.exists():
        for line in waivers.read_text(encoding="utf-8").splitlines()[1:]:
            if line.strip():
                waived.add((root / line.split("\t")[0]).resolve())
    missing = []
    for folder in ("scripts", "tests"):
        base = root / folder
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            resolved = path.resolve()
            if resolved not in covered and resolved not in waived:
                missing.append(path.relative_to(root).as_posix())
    return missing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verification ledger status and maintenance",
        epilog=(
            "Examples:\n"
            "  python scripts/verification_ledger.py status\n"
            "  python scripts/verification_ledger.py sync <row-id> --note \"re-ran green\"\n"
            "  python scripts/verification_ledger.py waive <path> --reason \"why\"\n"
            "  python scripts/verification_ledger.py gaps"
        ),
        # RawDescriptionHelpFormatter keeps the Examples block line-broken.
        formatter_class=__import__("argparse").RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_status = sub.add_parser("status")
    p_status.add_argument("--max-age-days", type=int, default=MAX_AGE_DAYS)
    p_sync = sub.add_parser("sync")
    p_sync.add_argument("id")
    p_sync.add_argument("--note", required=True)
    p_waive = sub.add_parser("waive")
    p_waive.add_argument("path")
    p_waive.add_argument("--reason", required=True)
    sub.add_parser("gaps")
    args = parser.parse_args(argv)
    if args.command == "status":
        rows = read_rows(LEDGER)
        if not rows:
            print("ledger is empty")
            return 1
        bad = 0
        for row in rows:
            state = state_of(row, ROOT, max_age_days=args.max_age_days)
            if state != "holds":
                bad += 1
            print(f"{row.get('id')}: {state} ({row.get('level')})")
        print(f"RESULT: {len(rows) - bad} of {len(rows)} rows hold")
        return 1 if bad else 0
    if args.command == "sync":
        return sync(ROOT, LEDGER, args.id, args.note)
    if args.command == "waive":
        return waive(ROOT, WAIVERS, args.path, args.reason)
    missing = gaps(ROOT, LEDGER, WAIVERS)
    for path in missing:
        print(path)
    print(f"RESULT: {len(missing)} code file(s) with no ledger row and no waiver")
    return 0


if __name__ == "__main__":
    sys.exit(main())
