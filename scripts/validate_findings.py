#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate an audit findings report and its coverage ledger.

Usage:
  python scripts/validate_findings.py <report.json> [--root DIR] [--json]

A report is one JSON document:

  {
    "findings": [ {"verdict": ..., "fingerprint": ..., "trace": [...]}, ... ],
    "coverage": [ {"unit": ..., "status": ...}, ... ]
  }

Rules (the skill `security-audit` carries the prose):

* the verdict is one of three closed forms: `confirmed`, `needs_validation`,
  `rejected`;
* a `confirmed` finding names a trace and a check, a `needs_validation`
  finding names a blocker and a validation plan and carries no severity, a
  `rejected` finding names the reason;
* every trace entry is `file:line` and the line exists in the tree (the file
  resolves relative to the root and `1 <= line <= line count`);
* a fingerprint is stable: it matches the id pattern, it is unique, and a
  record repeating a fingerprint of an earlier record makes the earlier
  verdict stale (the report is refused);
* the coverage ledger status is one of `covered`, `candidate`, `out_of_scope`;
  a `covered` unit carries its checked paths and its local check (method and
  result).

Exit: 0 when the report is valid, 1 when any rule is broken, 2 when the file
cannot be read or parsed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERDICTS = ("confirmed", "needs_validation", "rejected")
COVERAGE_STATUSES = ("covered", "candidate", "out_of_scope")
FINGERPRINT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$")
TRACE_LINE_RE = re.compile(r"^(?P<file>[^:\s]+):(?P<line>\d+)$")


def _required_fields(verdict: str) -> tuple[str, ...]:
    if verdict == "confirmed":
        return ("fingerprint", "title", "trace", "check")
    if verdict == "needs_validation":
        return ("fingerprint", "title", "trace", "blocker", "validation_plan")
    return ("fingerprint", "title", "trace", "reason")


def _trace_problems(entry: object, root: Path) -> list[str]:
    """Problems of one trace entry (a `file:line` string or a {file, line} map)."""
    if isinstance(entry, str):
        match = TRACE_LINE_RE.match(entry.strip())
        if not match:
            return [f"trace entry is not file:line: {entry!r}"]
        file_part, line = match.group("file"), int(match.group("line"))
    elif (
        isinstance(entry, dict)
        and isinstance(entry.get("file"), str)
        and type(entry.get("line")) is int
    ):
        file_part, line = entry["file"], entry["line"]
    else:
        return [f"trace entry is neither file:line nor {{file, line}}: {entry!r}"]
    target = root / file_part
    if not target.is_file():
        return [f"trace file does not resolve: {file_part}"]
    total = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
    if line < 1 or line > total:
        return [f"trace line out of range ({total} lines in {file_part}): {file_part}:{line}"]
    return []


def validate(report: object, root: Path) -> list[str]:
    """Every rule violation of a report, as human lines; empty when valid."""
    problems: list[str] = []
    if not isinstance(report, dict):
        return ["report must be a JSON object with 'findings' and 'coverage'"]
    findings = report.get("findings", [])
    if not isinstance(findings, list):
        return ["'findings' must be a list"]
    seen: dict[str, str] = {}
    for index, finding in enumerate(findings):
        where = f"findings[{index}]"
        if not isinstance(finding, dict):
            problems.append(f"{where}: not an object")
            continue
        verdict = finding.get("verdict")
        if verdict not in VERDICTS:
            problems.append(f"{where}: verdict {verdict!r} is not one of {', '.join(VERDICTS)}")
            continue
        for field in _required_fields(verdict):
            value = finding.get(field)
            if value in (None, "", [], {}):
                problems.append(f"{where} ({verdict}): missing {field}")
        fingerprint = finding.get("fingerprint")
        if fingerprint is not None and not isinstance(fingerprint, str):
            problems.append(f"{where}: fingerprint must be a string")
        elif isinstance(fingerprint, str):
            if not FINGERPRINT_RE.match(fingerprint):
                problems.append(f"{where}: fingerprint {fingerprint!r} does not match the id pattern")
            elif fingerprint in seen:
                problems.append(
                    f"{where}: fingerprint {fingerprint!r} repeats an earlier record; "
                    "the refined candidate makes the earlier verdict stale"
                )
            else:
                seen[fingerprint] = str(verdict)
        if verdict == "needs_validation" and finding.get("severity") not in (None, ""):
            problems.append(f"{where} (needs_validation): severity is not assigned before validation")
        trace = finding.get("trace")
        if isinstance(trace, list):
            for entry in trace:
                problems.extend(f"{where}: {line}" for line in _trace_problems(entry, root))
        elif trace not in (None, ""):
            problems.append(f"{where}: trace must be a list")
    coverage = report.get("coverage", [])
    if not isinstance(coverage, list):
        problems.append("'coverage' must be a list")
        coverage = []
    for index, unit in enumerate(coverage):
        where = f"coverage[{index}]"
        if not isinstance(unit, dict):
            problems.append(f"{where}: not an object")
            continue
        status = unit.get("status")
        if status not in COVERAGE_STATUSES:
            problems.append(f"{where}: status {status!r} is not one of {', '.join(COVERAGE_STATUSES)}")
            continue
        if not unit.get("unit"):
            problems.append(f"{where}: missing unit")
        if status == "covered":
            if not unit.get("paths"):
                problems.append(f"{where} (covered): missing paths")
            check = unit.get("check")
            if not isinstance(check, dict) or not check.get("method") or not check.get("result"):
                problems.append(f"{where} (covered): check needs method and result")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an audit findings report and coverage ledger")
    parser.add_argument("report", help="path to the findings report JSON")
    parser.add_argument("--root", default=".", help="tree the trace paths resolve against")
    parser.add_argument("--json", action="store_true", help="print the verdict as JSON")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(Path(args.report).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"cannot read report: {error}")
        return 2
    problems = validate(payload, Path(args.root).resolve())
    if args.json:
        print(json.dumps({"valid": not problems, "problems": problems}, ensure_ascii=False, indent=2))
    else:
        for line in problems:
            print(line)
        print("VALID" if not problems else f"INVALID: {len(problems)} problem(s)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
