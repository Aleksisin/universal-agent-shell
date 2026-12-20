"""governance_check.py - the local MERGE_DECISION gate.

    python3 -m risk_engine.governance_check [head] [base] [--json]

head defaults to HEAD, base to HEAD~1 (base is the OLD side). Prints
RISK:, TRIGGERED_INVARIANTS:, REVIEWS_REQUIRED:, ARTIFACTS: X valid / Y
loaded, rejection reasons and MERGE_DECISION:. Exit 0 ALLOWED, 1 BLOCKED,
2 error (cannot check is not a verdict).
"""

from __future__ import annotations

import argparse
import json
import sys

from . import git_io, policy_loader, review_artifacts, risk_common


def _text(classification: risk_common.Classification, report: review_artifacts.Report) -> None:
    print(f"RISK: {classification.risk_class}")
    print(f"CHANGED: {len(classification.changed_files)} file(s), "
          f"{classification.lines_changed} line(s)")
    print("TRIGGERED_INVARIANTS: "
          + (", ".join(classification.triggered_invariants) or "-"))
    print(f"REVIEWS_REQUIRED: {report.required}")
    print(f"ARTIFACTS: {len(report.valid)} valid / {report.loaded} loaded")
    for name, reason in report.rejected:
        print(f"ARTIFACT_REJECTED: {name}: {reason}")
    for reason in classification.reasons + report.reasons:
        print(f"REASON: {reason}")
    print(f"MERGE_DECISION: {report.decision}")


def _json(classification: risk_common.Classification, report: review_artifacts.Report) -> None:
    payload = {
        "risk": classification.risk_class,
        "base_sha": classification.base_sha,
        "head_sha": classification.head_sha,
        "changed_files": classification.changed_files,
        "lines_changed": classification.lines_changed,
        "triggered_invariants": classification.triggered_invariants,
        "markers": classification.markers,
        "control_plane_touched": classification.control_plane_touched,
        "governance_version": classification.governance_version,
        "reviews_required": report.required,
        "artifacts_valid": len(report.valid),
        "artifacts_loaded": report.loaded,
        "artifact_rejections": [{"file": name, "reason": reason}
                                for name, reason in report.rejected],
        "reasons": classification.reasons + report.reasons,
        "merge_decision": report.decision,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="risk_engine.governance_check",
        description="Classify a commit range and decide MERGE_DECISION.",
    )
    parser.add_argument("head", nargs="?", default="HEAD", help="new side (default HEAD)")
    parser.add_argument("base", nargs="?", default="HEAD~1", help="old side (default HEAD~1)")
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    args = parser.parse_args(argv)
    try:
        classification = risk_common.classify(args.base, args.head)
        artifacts, load_errors = review_artifacts.load()
        report = review_artifacts.evaluate(
            artifacts, load_errors, classification.head_sha,
            classification.governance_version, classification.required_reviews,
        )
    except (risk_common.GovernanceError, git_io.GitError, policy_loader.PolicyError) as exc:
        print(f"GOVERNANCE_ERROR: {exc}", file=sys.stderr)
        return 2
    (_json if args.json else _text)(classification, report)
    return 0 if report.decision == "ALLOWED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
