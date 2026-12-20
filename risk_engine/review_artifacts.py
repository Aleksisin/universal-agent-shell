"""review_artifacts.py - loads, validates and evaluates local review artifacts.

An artifact is evidence, not authority: verdict PASS means the review evidence
is valid, never MERGE_ALLOWED by itself. Only the gate decides. Artifacts live
in .governance/reviews/*.json (gitignored) and are bound to an exact head SHA
and governance version.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import git_io

REVIEWS_REL_DIR = ".governance/reviews"
VERDICTS = ("PASS", "BLOCK", "PASS_WITH_LOW")
RISK_CLASSES = ("TRIVIAL", "ROUTINE", "MEDIUM", "HIGH_RISK", "CRITICAL")
INDEPENDENCE_FIELDS = ("review_id", "review_session_id", "review_scope")
_SHA = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
_VERSION = re.compile(r"^[0-9a-f]{64}$")
_REQUIRED = (
    ("review_id", str),
    ("review_session_id", str),
    ("review_scope", str),
    ("reviewer", str),
    ("verdict", str),
    ("commit_sha", str),
    ("base_sha", str),
    ("risk_class", str),
    ("governance_version", str),
    ("reviewed_invariants", list),
    ("reviewed_markers", list),
    ("tests_executed", list),
    ("reasoning", str),
    ("timestamp", str),
)


@dataclass
class Report:
    loaded: int
    valid: list[tuple[str, dict]] = field(default_factory=list)
    rejected: list[tuple[str, str]] = field(default_factory=list)
    required: int = 0
    decision: str = "ALLOWED"
    reasons: list[str] = field(default_factory=list)


def reviews_dir(root: Path | None = None) -> Path:
    return (root or git_io.repo_root()) / REVIEWS_REL_DIR


def load(root: Path | None = None) -> tuple[list[tuple[str, dict]], list[tuple[str, str]]]:
    """(parsed artifacts, load errors) from .governance/reviews/*.json."""
    directory = reviews_dir(root)
    artifacts: list[tuple[str, dict]] = []
    errors: list[tuple[str, str]] = []
    if not directory.is_dir():
        return artifacts, errors
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append((path.name, f"unreadable artifact: {exc}"))
            continue
        if not isinstance(data, dict):
            errors.append((path.name, "artifact root is not a JSON object"))
            continue
        artifacts.append((path.name, data))
    return artifacts, errors


def _is_string_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def structural_errors(data: dict) -> list[str]:
    """Field presence, types, enums and hash shapes."""
    errors: list[str] = []
    for name, kind in _REQUIRED:
        if name not in data:
            errors.append(f"missing field {name}")
            continue
        value = data[name]
        if kind is list:
            if not _is_string_list(value):
                errors.append(f"{name} must be a list of strings")
        elif not isinstance(value, str) or not value.strip():
            errors.append(f"{name} must be a non-empty string")
    if errors:
        return errors
    if data["verdict"] not in VERDICTS:
        errors.append(f"verdict {data['verdict']!r} is not one of {', '.join(VERDICTS)}")
    if data["risk_class"] not in RISK_CLASSES:
        errors.append(f"risk_class {data['risk_class']!r} is not a known class")
    if not _SHA.match(data["commit_sha"]):
        errors.append("commit_sha must be 40 or 64 lowercase hex characters")
    if not _SHA.match(data["base_sha"]):
        errors.append("base_sha must be 40 or 64 lowercase hex characters")
    if not _VERSION.match(data["governance_version"]):
        errors.append("governance_version must be 64 lowercase hex characters")
    return errors


def binding_errors(data: dict, head_sha: str, governance_version: str) -> list[str]:
    """The artifact must be about exactly this head under exactly this policy."""
    errors = []
    if data["verdict"] != "PASS":
        errors.append(f"verdict {data['verdict']} does not accept (only PASS)")
    if data["commit_sha"] != head_sha:
        errors.append(f"commit_sha {data['commit_sha']} != checked head {head_sha}")
    if data["governance_version"] != governance_version:
        errors.append(
            f"governance_version {data['governance_version']} != current {governance_version}"
        )
    return errors


def find_independent_pair(valid: list[tuple[str, dict]]):
    """A pair whose review_id, review_session_id and review_scope all differ."""
    for i in range(len(valid)):
        for j in range(i + 1, len(valid)):
            if all(valid[i][1][key] != valid[j][1][key] for key in INDEPENDENCE_FIELDS):
                return valid[i], valid[j]
    return None


def independence_reasons(valid: list[tuple[str, dict]]) -> list[str]:
    reasons = []
    for i in range(len(valid)):
        for j in range(i + 1, len(valid)):
            shared = [k for k in INDEPENDENCE_FIELDS if valid[i][1][k] == valid[j][1][k]]
            if shared:
                reasons.append(
                    f"artifacts {valid[i][0]} and {valid[j][0]} share "
                    + ", ".join(f"{key}={valid[i][1][key]!r}" for key in shared)
                )
    return reasons


def evaluate(artifacts: list[tuple[str, dict]], load_errors: list[tuple[str, str]],
             head_sha: str, governance_version: str, required: int) -> Report:
    """Validate every loaded artifact and decide whether enough valid ones exist."""
    report = Report(loaded=len(artifacts) + len(load_errors),
                    rejected=list(load_errors), required=required)
    for name, data in artifacts:
        errors = structural_errors(data)
        if not errors:
            errors = binding_errors(data, head_sha, governance_version)
        if errors:
            report.rejected.append((name, "; ".join(errors)))
        else:
            report.valid.append((name, data))

    if required == 0:
        return report
    if required == 1:
        if not report.valid:
            report.decision = "BLOCKED"
            report.reasons.append(
                f"{required} valid review artifact required, {len(report.valid)} valid"
            )
        return report
    if find_independent_pair(report.valid) is None:
        report.decision = "BLOCKED"
        report.reasons.append(
            f"{required} independent review artifacts required, {len(report.valid)} valid"
        )
        report.reasons.extend(independence_reasons(report.valid))
    return report
