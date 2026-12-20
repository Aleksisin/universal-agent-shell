"""artifact_draft.py - prints a review-artifact skeleton for one range.

    python3 -m risk_engine.artifact_draft <head> <base>

Machine fields (commit_sha, base_sha, risk_class, governance_version,
reviewed_invariants, reviewed_markers, timestamp) are filled by the engine;
every REVIEWER_FILL field is the reviewer's to fill. A draft is not an
artifact: it carries no verdict and the gate never reads it.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from . import git_io, policy_loader, risk_common

INSTRUCTIONS = (
    "Fill every REVIEWER_FILL field, run and list the tests, set verdict to "
    "PASS only if the review really passed, keep the machine fields as "
    "printed, and save as .governance/reviews/<review_id>.json."
)


def draft(head: str = "HEAD", base: str = "HEAD~1") -> dict:
    classification = risk_common.classify(base, head)
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return {
        "_instructions": INSTRUCTIONS,
        "review_id": "REVIEWER_FILL",
        "review_session_id": "REVIEWER_FILL",
        "review_scope": "REVIEWER_FILL",
        "reviewer": "REVIEWER_FILL",
        "verdict": "REVIEWER_FILL",
        "commit_sha": classification.head_sha,
        "base_sha": classification.base_sha,
        "risk_class": classification.risk_class,
        "governance_version": classification.governance_version,
        "reviewed_invariants": classification.triggered_invariants,
        "reviewed_markers": classification.markers,
        "tests_executed": [],
        "reasoning": "REVIEWER_FILL",
        "timestamp": timestamp,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="risk_engine.artifact_draft",
        description="Print a review-artifact skeleton for a commit range.",
    )
    parser.add_argument("head", nargs="?", default="HEAD", help="new side (default HEAD)")
    parser.add_argument("base", nargs="?", default="HEAD~1", help="old side (default HEAD~1)")
    args = parser.parse_args(argv)
    try:
        payload = draft(args.head, args.base)
    except (risk_common.GovernanceError, git_io.GitError, policy_loader.PolicyError) as exc:
        print(f"GOVERNANCE_ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
