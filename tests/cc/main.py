# -*- coding: utf-8 -*-
"""Runner of the consistency contour: fifteen checks in order, report codes, exit code."""

from __future__ import annotations

import json
import sys

from .base import Report
from .checks import CHECKS


def run(report: Report | None = None) -> Report:
    report = report or Report()
    for _number, _title, check in CHECKS:
        check(report)
    return report


def main(argv: list[str] | None = None) -> int:
    """``--json`` prints the machine verdict; the default prints human lines."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Consistency contour of the shell",
        epilog=(
            "Examples:\n"
            "  python tests/check_consistency.py\n"
            "  python tests/check_consistency.py --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--json", action="store_true", help="print the verdict as JSON")
    args = parser.parse_args([] if argv is None else argv)

    report = run()
    if args.json:
        payload = {
            "checks": [
                {
                    "number": number,
                    "title": title,
                    "status": "FAIL" if report.failed(number) else "OK",
                    "failures": report.failures.get(number, []),
                    "notes": report.notes.get(number, []),
                }
                for number, title, _check in CHECKS
            ],
            "failures": report.total(),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if report.total() else 0

    for number, title, _check in CHECKS:
        if report.failed(number):
            print(f"[{number}] FAIL {title}")
            for message in report.failures[number]:
                print(f"    - {message}")
        else:
            print(f"[{number}] OK   {title}")
        for note in report.notes.get(number, []):
            print(f"    note: {note}")
    print(f"RESULT: {len(CHECKS)} checks, failures: {report.total()}")
    return 1 if report.total() else 0
