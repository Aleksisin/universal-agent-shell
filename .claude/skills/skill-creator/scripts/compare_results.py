#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare two skill-evaluation results and build an improvement brief.

The comparison consumes the subset both our evaluators share:

    {"target": {"name": "my-skill"},
     "summary": {"score": 92, "grade": "A", "risk": "low"},
     "checks": [{"id": "skill-large", "severity": "warning",
                 "status": "warn", "message": "...",
                 "remediation": ["..."]}]}

``risk`` and ``riskLevel`` are both accepted; a missing summary or check list
is tolerated and reported as None/empty, never invented.

``compare_results(before, after)`` returns scoreDelta, gradeBefore/After,
riskBefore/After, resolvedFailures, newFailures, resolvedWarnings,
newWarnings and one nextAction line. ``build_improvement_brief(result)``
returns requiredFixes (failing checks, at most five), recommendedFixes
(warning checks, at most five) and a suggestedPrompt.

CLI:

    python3 scripts/compare_results.py before.json after.json
        [--brief-out brief.json] [--json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MAX_FIXES = 5


def _summary(result: dict) -> dict:
    summary = result.get("summary") if isinstance(result, dict) else None
    return summary if isinstance(summary, dict) else {}


def _checks(result: dict, status: str) -> list[dict]:
    checks = result.get("checks") if isinstance(result, dict) else None
    if not isinstance(checks, list):
        return []
    selected = []
    for item in checks:
        if isinstance(item, dict) and item.get("status") == status and isinstance(item.get("id"), str):
            selected.append(item)
    return selected


def _target(result: dict) -> dict:
    target = result.get("target") if isinstance(result, dict) else None
    return target if isinstance(target, dict) else {}


def _ids(checks: list[dict]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in checks:
        check_id = item["id"]
        if check_id not in seen:
            seen.add(check_id)
            ordered.append(check_id)
    return ordered


def _next_action(new_failures: list[str], resolved_failures: list[str]) -> str:
    if new_failures:
        return "Address new failures: " + ", ".join(new_failures)
    if resolved_failures:
        return "Failures resolved; review remaining warnings and re-run the evaluation."
    return "No failure change; review warnings and re-run the evaluation."


def compare_results(before: dict, after: dict) -> dict:
    """Compare two evaluation results; never invents missing values."""
    before_summary = _summary(before)
    after_summary = _summary(after)
    before_failures = _ids(_checks(before, "fail"))
    after_failures = _ids(_checks(after, "fail"))
    before_warnings = _ids(_checks(before, "warn"))
    after_warnings = _ids(_checks(after, "warn"))
    resolved_failures = [item for item in before_failures if item not in after_failures]
    new_failures = [item for item in after_failures if item not in before_failures]
    resolved_warnings = [item for item in before_warnings if item not in after_warnings]
    new_warnings = [item for item in after_warnings if item not in before_warnings]
    before_score = before_summary.get("score")
    after_score = after_summary.get("score")
    score_delta = None
    if isinstance(before_score, (int, float)) and isinstance(after_score, (int, float)):
        score_delta = after_score - before_score
    return {
        "kind": "comparison",
        "target": _target(after),
        "scoreDelta": score_delta,
        "gradeBefore": before_summary.get("grade"),
        "gradeAfter": after_summary.get("grade"),
        "riskBefore": before_summary.get("risk", before_summary.get("riskLevel")),
        "riskAfter": after_summary.get("risk", after_summary.get("riskLevel")),
        "resolvedFailures": resolved_failures,
        "newFailures": new_failures,
        "resolvedWarnings": resolved_warnings,
        "newWarnings": new_warnings,
        "nextAction": _next_action(new_failures, resolved_failures),
    }


def _fix_entry(item: dict) -> dict:
    remediation = item.get("remediation", [])
    return {
        "id": item["id"],
        "message": str(item.get("message", "")),
        "remediation": [str(entry) for entry in remediation] if isinstance(remediation, list) else [],
    }


def build_improvement_brief(result: dict) -> dict:
    """Turn one evaluation result into a concrete rewrite brief."""
    summary = _summary(result)
    target = _target(result)
    name = str(target.get("name") or "the target")
    failing = _checks(result, "fail")
    warnings = _checks(result, "warn")
    grade = summary.get("grade")
    score = summary.get("score")
    if grade is not None and score is not None:
        summary_line = f"Raise the evaluation from grade {grade} ({score}/100) with the highest-signal issues first."
    elif grade is not None:
        summary_line = f"Raise the evaluation from grade {grade} with the highest-signal issues first."
    else:
        summary_line = "Raise the evaluation with the highest-signal issues first."
    required = [_fix_entry(item) for item in failing[:MAX_FIXES]]
    recommended = [_fix_entry(item) for item in warnings[:MAX_FIXES]]
    prompt_parts = [
        f"Improve {name}.",
        "Keep the structure compact and move bulky details into references or scripts.",
    ]
    for item in required + recommended:
        prompt_parts.append(f"Address {item['id']}: {item['message']}.")
    goals = summary.get("topRecommendations")
    return {
        "title": f"Improve {name}",
        "target": target,
        "summary": summary_line,
        "goals": [str(goal) for goal in goals] if isinstance(goals, list) else [],
        "requiredFixes": required,
        "recommendedFixes": recommended,
        "suggestedPrompt": " ".join(prompt_parts),
    }


def _load(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: evaluation result must be a JSON object")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare two skill-evaluation results and build an improvement brief.")
    parser.add_argument("before", help="path to the earlier evaluation result JSON")
    parser.add_argument("after", help="path to the later evaluation result JSON")
    parser.add_argument("--brief-out", default=None, help="write the improvement brief of the later result here")
    parser.add_argument("--json", action="store_true", help="print the canonical JSON comparison (default)")
    args = parser.parse_args(argv)
    try:
        before = _load(Path(args.before))
        after = _load(Path(args.after))
    except (OSError, ValueError) as error:
        print(f"COMPARE_ERROR: {error}", file=sys.stderr)
        return 2
    comparison = compare_results(before, after)
    brief = build_improvement_brief(after)
    comparison["improvementBrief"] = brief
    if args.brief_out:
        Path(args.brief_out).write_text(json.dumps(brief, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(comparison, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
