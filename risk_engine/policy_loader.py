"""policy_loader.py - reads and validates policy/invariants.json."""

from __future__ import annotations

import json
from pathlib import Path

from . import git_io

INVARIANTS_REL_PATH = "policy/invariants.json"
SCHEMA_REL_PATH = "policy/review-artifact.schema.json"
SEVERITIES = ("MEDIUM", "HIGH_RISK", "CRITICAL")


class PolicyError(Exception):
    """The policy file is missing or does not have the expected shape."""


def invariants_path(root: Path | None = None) -> Path:
    return (root or git_io.repo_root()) / INVARIANTS_REL_PATH


def schema_path(root: Path | None = None) -> Path:
    return (root or git_io.repo_root()) / SCHEMA_REL_PATH


def _string_list(value: object, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise PolicyError(f"{where} must be a list of strings")
    return value


def validate(data: object) -> dict:
    """Check the registry shape and return a normalised copy."""
    if not isinstance(data, dict):
        raise PolicyError("policy root must be an object")
    if not isinstance(data.get("version"), str):
        raise PolicyError("version must be a string")
    control_plane = _string_list(data.get("control_plane"), "control_plane")
    raw = data.get("invariants")
    if not isinstance(raw, list):
        raise PolicyError("invariants must be a list")
    seen: set[str] = set()
    invariants = []
    for index, item in enumerate(raw):
        where = f"invariants[{index}]"
        if not isinstance(item, dict):
            raise PolicyError(f"{where} must be an object")
        ident = item.get("id")
        if not isinstance(ident, str) or not ident:
            raise PolicyError(f"{where}.id must be a non-empty string")
        if ident in seen:
            raise PolicyError(f"duplicate invariant id: {ident}")
        seen.add(ident)
        severity = item.get("severity")
        if severity not in SEVERITIES:
            raise PolicyError(f"{where}.severity must be one of {', '.join(SEVERITIES)}")
        invariants.append({
            "id": ident,
            "description": str(item.get("description", "")),
            "paths": _string_list(item.get("paths", []), f"{where}.paths"),
            "symbols": _string_list(item.get("symbols", []), f"{where}.symbols"),
            "severity": severity,
        })
    return {"version": data["version"], "control_plane": control_plane, "invariants": invariants}


def load_invariants(path: Path | None = None, text: str | None = None) -> dict:
    """Load from text when given (a git blob), else from path."""
    if text is None:
        path = path or invariants_path()
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise PolicyError(f"cannot read {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PolicyError(f"policy is not valid JSON: {exc}") from exc
    return validate(data)


def load_schema(path: Path | None = None) -> dict:
    path = path or schema_path()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PolicyError(f"cannot load {path}: {exc}") from exc
