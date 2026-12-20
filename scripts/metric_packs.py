#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Metric packs: local external evaluators declared by a manifest.

A metric pack is a local evaluator the project does not carry itself. It is
declared by a JSON manifest:

    {
      "name": "team-rubric",
      "version": "1.0.0",
      "supportedTargetKinds": ["skill", "directory"],
      "command": ["python3", "./emit_team_rubric.py"]
    }

Runtime contract (the same for every pack):

- the command runs from the manifest's own directory;
- the target path and the target kind are appended as the last two arguments;
- the environment also carries METRIC_PACK_TARGET, METRIC_PACK_TARGET_KIND
  and METRIC_PACK_MANIFEST;
- the pack prints JSON to stdout:

    {"checks": [{"id": "...", "category": "...", "severity": "warning",
                 "status": "warn", "message": "...", "evidence": [...],
                 "remediation": [...]}],
     "metrics": [{"id": "...", "category": "...", "value": 4, "unit": "points",
                  "band": "good"}],
     "artifacts": []}

Merge rule: pack findings live under ``extensions[]`` only. A pack never
edits the core report (checks, metrics, summary) - the core verdict is the
same with or without packs. A malformed manifest raises MetricPackError; a
pack that fails at runtime (non-zero exit, timeout, bad JSON, wrong shape) is
recorded as an extension with an ``error`` field and empty findings, so one
bad pack is visible without changing the core verdict.

CLI:

    python3 scripts/metric_packs.py run --manifest m.json [--manifest n.json]
        --target <path> [--kind skill|directory] [--timeout 120] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SCHEMA_VERSION = 1
DEFAULT_TIMEOUT = 120
MANIFEST_KEYS = ("name", "version", "supportedTargetKinds", "command")


class MetricPackError(RuntimeError):
    """A metric-pack manifest is missing or malformed: fail closed."""


def _is_str_list(value: object) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item.strip() for item in value)


def load_manifest(path: Path) -> dict:
    """Read and validate a metric-pack manifest; raise MetricPackError."""
    manifest_path = Path(path).resolve()
    try:
        raw = manifest_path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise MetricPackError(f"manifest unreadable: {manifest_path}: {error}") from error
    try:
        data = json.loads(raw)
    except ValueError as error:
        raise MetricPackError(f"manifest is not valid JSON: {manifest_path}: {error}") from error
    if not isinstance(data, dict):
        raise MetricPackError(f"manifest must be a JSON object: {manifest_path}")
    for key in MANIFEST_KEYS:
        if key not in data:
            raise MetricPackError(f"manifest misses required key {key!r}: {manifest_path}")
    if not isinstance(data["name"], str) or not data["name"].strip():
        raise MetricPackError(f"manifest name must be a non-empty string: {manifest_path}")
    if not isinstance(data["version"], str) or not data["version"].strip():
        raise MetricPackError(f"manifest version must be a non-empty string: {manifest_path}")
    if not _is_str_list(data["supportedTargetKinds"]):
        raise MetricPackError(f"manifest supportedTargetKinds must be a non-empty list of strings: {manifest_path}")
    if not _is_str_list(data["command"]):
        raise MetricPackError(f"manifest command must be a non-empty list of strings: {manifest_path}")
    return {
        "name": data["name"].strip(),
        "version": data["version"].strip(),
        "supportedTargetKinds": list(data["supportedTargetKinds"]),
        "command": list(data["command"]),
        "manifestPath": str(manifest_path),
    }


def detect_target_kind(target: Path) -> str:
    """Skill when the path is a SKILL.md or a directory holding one; else directory."""
    target = Path(target)
    if target.is_file() and target.name == "SKILL.md":
        return "skill"
    if target.is_dir() and (target / "SKILL.md").exists():
        return "skill"
    return "directory"


def _normalize_check(item: object) -> dict | None:
    if not isinstance(item, dict):
        return None
    check_id = item.get("id")
    if not isinstance(check_id, str) or not check_id.strip():
        return None
    evidence = item.get("evidence", [])
    remediation = item.get("remediation", [])
    return {
        "id": check_id.strip(),
        "category": str(item.get("category", "custom")),
        "severity": str(item.get("severity", "warning")),
        "status": str(item.get("status", "warn")),
        "message": str(item.get("message", "")),
        "evidence": [str(entry) for entry in evidence] if isinstance(evidence, list) else [],
        "remediation": [str(entry) for entry in remediation] if isinstance(remediation, list) else [],
        "source": "metric-pack",
    }


def _normalize_metric(item: object) -> dict | None:
    if not isinstance(item, dict):
        return None
    metric_id = item.get("id")
    if not isinstance(metric_id, str) or not metric_id.strip():
        return None
    return {
        "id": metric_id.strip(),
        "category": str(item.get("category", "custom")),
        "value": item.get("value"),
        "unit": str(item.get("unit", "")),
        "band": str(item.get("band", "")),
        "source": "metric-pack",
    }


def _error_extension(manifest: dict, message: str) -> dict:
    return {
        "name": manifest["name"],
        "version": manifest["version"],
        "manifestPath": manifest["manifestPath"],
        "checks": [],
        "metrics": [],
        "artifacts": [],
        "error": message,
    }


def run_pack(manifest_path: Path, target: Path, kind: str | None = None,
             timeout: int = DEFAULT_TIMEOUT) -> dict:
    """Run one pack; return its extension entry. Manifest errors raise."""
    manifest = load_manifest(manifest_path)
    target_path = Path(target).resolve()
    target_kind = kind or detect_target_kind(target_path)
    if target_kind not in manifest["supportedTargetKinds"]:
        return _error_extension(
            manifest,
            f"target kind {target_kind!r} is not supported by the pack "
            f"(supported: {manifest['supportedTargetKinds']})",
        )
    argv = list(manifest["command"]) + [str(target_path), target_kind]
    env = dict(os.environ)
    env["METRIC_PACK_TARGET"] = str(target_path)
    env["METRIC_PACK_TARGET_KIND"] = target_kind
    env["METRIC_PACK_MANIFEST"] = manifest["manifestPath"]
    cwd = str(Path(manifest["manifestPath"]).parent)
    try:
        proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout, check=False)
    except OSError as error:
        return _error_extension(manifest, f"pack did not start: {error}")
    except subprocess.TimeoutExpired:
        return _error_extension(manifest, f"pack timed out after {timeout}s")
    stdout = proc.stdout.decode("utf-8", errors="replace")
    stderr = proc.stderr.decode("utf-8", errors="replace").strip()
    if proc.returncode != 0:
        detail = stderr.splitlines()[-1] if stderr else ""
        return _error_extension(manifest, f"pack exited with {proc.returncode}: {detail}".strip())
    try:
        payload = json.loads(stdout)
    except ValueError as error:
        return _error_extension(manifest, f"pack output is not valid JSON: {error}")
    if not isinstance(payload, dict):
        return _error_extension(manifest, "pack output must be a JSON object")
    for key in ("checks", "metrics", "artifacts"):
        if not isinstance(payload.get(key, []), list):
            return _error_extension(manifest, f"pack output field {key!r} must be a list")
    checks = [entry for entry in (_normalize_check(item) for item in payload.get("checks", [])) if entry]
    metrics = [entry for entry in (_normalize_metric(item) for item in payload.get("metrics", [])) if entry]
    artifacts = [item for item in payload.get("artifacts", []) if isinstance(item, dict)]
    return {
        "name": manifest["name"],
        "version": manifest["version"],
        "manifestPath": manifest["manifestPath"],
        "checks": checks,
        "metrics": metrics,
        "artifacts": artifacts,
    }


def run_metric_packs(manifests: list[Path], target: Path, kind: str | None = None,
                     timeout: int = DEFAULT_TIMEOUT) -> dict:
    """Run every manifest and return the canonical result with extensions[].

    The core report is always empty here: this tool evaluates nothing itself,
    so a pack cannot change a core verdict by construction.
    """
    target_path = Path(target).resolve()
    target_kind = kind or detect_target_kind(target_path)
    extensions = [run_pack(manifest, target_path, target_kind, timeout) for manifest in manifests]
    return {
        "schemaVersion": SCHEMA_VERSION,
        "target": {"path": str(target_path), "kind": target_kind},
        "core": {"checks": [], "metrics": [], "summary": {}},
        "extensions": extensions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run local metric packs against a target.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run one or more metric-pack manifests")
    run.add_argument("--manifest", action="append", required=True, help="path to a metric-pack manifest (repeatable)")
    run.add_argument("--target", required=True, help="path to the evaluated skill or directory")
    run.add_argument("--kind", choices=("skill", "directory"), default=None)
    run.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    run.add_argument("--json", action="store_true", help="print the canonical JSON result (default)")
    args = parser.parse_args(argv)
    try:
        result = run_metric_packs([Path(item) for item in args.manifest], Path(args.target), args.kind, args.timeout)
    except MetricPackError as error:
        print(f"METRIC_PACK_ERROR: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
