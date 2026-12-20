"""risk_common.py - risk classification of one commit range.

Governance version: GOVERNANCE_VERSION is the full SHA-256 hex digest of the
bytes of policy/invariants.json at the checked head commit. Any edit of the
policy changes it, so a review artifact created under another policy cannot
validate. The value is derived, never supplied by the executor.

Path matching is case-insensitive and treats '**' roughly: fnmatch's '*'
already crosses '/', so 'risk_engine/**' covers the whole subtree, and a
leading '**/' is also tried without its prefix.
"""

from __future__ import annotations

import fnmatch
import hashlib
from dataclasses import dataclass

from . import git_io, policy_loader

RISK_ORDER = ["TRIVIAL", "ROUTINE", "MEDIUM", "HIGH_RISK", "CRITICAL"]
REQUIRED_REVIEWS = {"TRIVIAL": 0, "ROUTINE": 0, "MEDIUM": 1, "HIGH_RISK": 1, "CRITICAL": 2}

#: Paths that are at least HIGH_RISK even without a matching invariant.
SENSITIVE_PATTERNS = ("tests/**", ".claude/agents/**")
LARGE_DIFF_LINES = 300
MEDIUM_MAX_FILES = 3
MEDIUM_MAX_LINES = 30
TINY_MAX_FILES = 1
TINY_MAX_LINES = 3


class GovernanceError(Exception):
    """The range cannot be classified: a refusal (exit 2), never a verdict."""


@dataclass
class Classification:
    risk_class: str
    base_sha: str
    head_sha: str
    changed_files: list[str]
    lines_changed: int
    triggered_invariants: list[str]
    markers: list[str]
    control_plane_touched: bool
    reasons: list[str]
    governance_version: str
    required_reviews: int

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def path_matches(path: str, patterns) -> bool:
    """Case-insensitive fnmatch; '**' is covered by '*' crossing '/'."""
    normalized = path.replace("\\", "/").lower()
    for pattern in patterns:
        candidate = pattern.replace("\\", "/").lower()
        if fnmatch.fnmatchcase(normalized, candidate):
            return True
        if candidate.startswith("**/") and fnmatch.fnmatchcase(normalized, candidate[3:]):
            return True
    return False


def _bump(current: str, candidate: str) -> str:
    if RISK_ORDER.index(candidate) > RISK_ORDER.index(current):
        return candidate
    return current


def classify(base: str = "HEAD~1", head: str = "HEAD") -> Classification:
    """Classify the diff base..head: base is the OLD side, head the NEW side.

    Raises GovernanceError when the range is impossible to check: the same
    commit on both sides, base not an ancestor of head (inverted range or
    divergent branches), or an empty diff between distinct commits. An
    empty diff between distinct commits would let a real change hide behind
    "nothing to see"; cannot check is not clean.
    """
    base_sha = git_io.rev_parse(base)
    head_sha = git_io.rev_parse(head)
    if base_sha == head_sha:
        raise GovernanceError(
            f"base and head are the same commit ({head_sha[:12]}): nothing to classify"
        )
    if not git_io.is_ancestor(base_sha, head_sha):
        raise GovernanceError(
            f"base {base_sha[:12]} is not an ancestor of head {head_sha[:12]} - "
            "inverted range or divergent branches; cannot check is not clean"
        )
    files = git_io.diff_name_only(base_sha, head_sha)
    if not files:
        raise GovernanceError(
            f"empty diff {base_sha[:12]}..{head_sha[:12]} between distinct commits - "
            "cannot check is not clean"
        )

    numstat = git_io.diff_numstat(base_sha, head_sha)
    lines = sum(added + deleted for added, deleted, _path in numstat)

    policy_bytes = git_io.cat_file(head_sha, policy_loader.INVARIANTS_REL_PATH)
    governance_version = hashlib.sha256(policy_bytes).hexdigest()
    policy = policy_loader.load_invariants(text=policy_bytes.decode("utf-8"))

    control_plane_touched = any(
        path_matches(path, policy["control_plane"]) for path in files
    )
    added_text = git_io.diff_added_lines(base_sha, head_sha, files)

    risk = "ROUTINE"
    reasons: list[str] = []
    if len(files) <= TINY_MAX_FILES and lines <= TINY_MAX_LINES:
        risk = "TRIVIAL"
        reasons.append(f"tiny diff ({len(files)} file(s), {lines} line(s))")

    triggered: list[str] = []
    for invariant in policy["invariants"]:
        by_path = any(path_matches(path, invariant["paths"]) for path in files)
        by_symbol = any(symbol in added_text for symbol in invariant["symbols"])
        if by_path or by_symbol:
            triggered.append(invariant["id"])
            risk = _bump(risk, invariant["severity"])
            reasons.append(
                f"invariant {invariant['id']} triggered "
                f"({'path' if by_path else 'symbol'})"
            )

    if (len(files) > MEDIUM_MAX_FILES or lines > MEDIUM_MAX_LINES
            or sum(1 for path in files if path_matches(path, ["docs/**"])) > 1):
        risk = _bump(risk, "MEDIUM")
    if any(path_matches(path, SENSITIVE_PATTERNS) for path in files):
        risk = _bump(risk, "HIGH_RISK")
        reasons.append("sensitive path (tests/ or agent roles) touched - at least HIGH_RISK")
    if lines > LARGE_DIFF_LINES:
        risk = _bump(risk, "HIGH_RISK")
        reasons.append(f"large diff ({lines} lines > {LARGE_DIFF_LINES}) - at least HIGH_RISK")
    if control_plane_touched:
        risk = "CRITICAL"
        reasons.append("control-plane path touched - automatic CRITICAL")

    markers = set(triggered)
    if control_plane_touched:
        markers.add("control_plane")
    if any(path_matches(path, ["tests/**"]) for path in files):
        markers.add("tests")
    if lines > LARGE_DIFF_LINES:
        markers.add("large_diff")
    if not reasons:
        reasons.append(f"small change ({len(files)} file(s), {lines} line(s))")

    return Classification(
        risk_class=risk,
        base_sha=base_sha,
        head_sha=head_sha,
        changed_files=files,
        lines_changed=lines,
        triggered_invariants=triggered,
        markers=sorted(markers),
        control_plane_touched=control_plane_touched,
        reasons=reasons,
        governance_version=governance_version,
        required_reviews=REQUIRED_REVIEWS[risk],
    )
