#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Acceptance gate of the shell: staged verification with one verdict.

Stages, in order:
  consistency        - tests/check_consistency.py
  secrets_guard_tests- tests/test_secrets_guard.py (unittest)
  surface_tests      - tests/test_agent_surface.py (unittest)
  eval_tools_tests   - tests/test_eval_tools.py (unittest: metric packs, compare)
  compileall         - byte-compile tests/, scripts/, hooks
  secrets_scan       - no tracked file is a protected secret file
  tree_clean         - tracked files match HEAD and HEAD exists (a dirty tree
                       is a FAIL unless --allow-dirty; untracked files do not
                       change the verdict)
  project_tests      - pytest over project tests, when they exist and pytest is
                       installed; skipped otherwise

Each stage prints PASS / FAIL / SKIP with its reason. The final line is
"VERDICT: GREEN" (exit 0) or "VERDICT: RED" (exit 1). ``--json`` prints the
machine verdict instead of the human lines.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"

SHELL_TEST_FILES = frozenset({"test_secrets_guard.py", "test_agent_surface.py", "test_eval_tools.py", "test_precommit.py", "test_governance_gate.py"})
DEFAULT_PROTECTED = (".env", ".claude/settings.local.json", ".session", "secrets/", "credentials")
EXCLUDE_DIRS = frozenset({".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                          ".governance", ".agents", "node_modules", ".venv", "venv"})


def _run(argv: list[str], timeout: int = 600) -> tuple[int, str]:
    try:
        proc = subprocess.run(argv, cwd=str(ROOT), capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 127, repr(error)
    output = (proc.stdout + proc.stderr).decode("utf-8", errors="replace").strip()
    return proc.returncode, output


def _tail(text: str, lines: int = 4) -> str:
    return "\n".join(text.splitlines()[-lines:])


def _tracked_or_walked() -> tuple[list[str], bool]:
    try:
        proc = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=20, check=False)
        if proc.returncode == 0:
            return [item for item in proc.stdout.decode("utf-8", "replace").split("\0") if item], True
    except (OSError, subprocess.TimeoutExpired):
        pass
    walked = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [name for name in dirnames if name not in EXCLUDE_DIRS]
        for name in filenames:
            walked.append((Path(dirpath) / name).relative_to(ROOT).as_posix())
    return walked, False


def _protected_names() -> list[str]:
    try:
        config = json.loads((ROOT / ".claude" / "guard-config.json").read_text(encoding="utf-8-sig"))
        names = config.get("protected")
        if isinstance(names, list):
            cleaned = [name for name in names if isinstance(name, str) and name.strip()]
            if cleaned:
                return cleaned
    except (OSError, ValueError):
        pass
    return list(DEFAULT_PROTECTED)


def stage_consistency() -> tuple[str, str]:
    code, output = _run([sys.executable, str(TESTS / "check_consistency.py")])
    return ("PASS" if code == 0 else "FAIL"), _tail(output)


def stage_secrets_guard_tests() -> tuple[str, str]:
    code, output = _run([sys.executable, str(TESTS / "test_secrets_guard.py")])
    return ("PASS" if code == 0 else "FAIL"), _tail(output)


def stage_surface_tests() -> tuple[str, str]:
    code, output = _run([sys.executable, str(TESTS / "test_agent_surface.py")])
    return ("PASS" if code == 0 else "FAIL"), _tail(output)


def stage_eval_tools_tests() -> tuple[str, str]:
    code, output = _run([sys.executable, str(TESTS / "test_eval_tools.py")])
    return ("PASS" if code == 0 else "FAIL"), _tail(output)


def stage_tooling_tests() -> tuple[str, str]:
    code, output = _run([sys.executable, str(TESTS / "test_tooling.py")])
    return ("PASS" if code == 0 else "FAIL"), _tail(output)


def stage_compileall() -> tuple[str, str]:
    targets = [str(TESTS), str(ROOT / "scripts"), str(ROOT / ".claude" / "hooks"), str(ROOT / ".codex" / "hooks")]
    existing = [target for target in targets if Path(target).exists()]
    code, output = _run([sys.executable, "-m", "compileall", "-q", *existing])
    return ("PASS" if code == 0 else "FAIL"), _tail(output)


def stage_secrets_scan() -> tuple[str, str]:
    paths, from_git = _tracked_or_walked()
    names = _protected_names()
    hits = []
    for path in paths:
        folded = path.casefold()
        if folded.endswith(".example") or ".example." in folded:
            # a template shipped with the shell, never a live secret carrier
            continue
        for name in names:
            if name.casefold() in folded:
                hits.append(f"{path} (matches {name!r})")
                break
    origin = "tracked files" if from_git else "working tree (git unavailable)"
    if hits:
        return "FAIL", f"protected names in {origin}: " + ", ".join(hits[:5])
    return "PASS", f"no protected names among {len(paths)} {origin}"


def stage_tree_clean(allow_dirty: bool = False) -> tuple[str, str]:
    try:
        head = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=str(ROOT), capture_output=True, timeout=20, check=False,
        )
        proc = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=str(ROOT), capture_output=True, timeout=20, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "SKIP", "no git repository"
    if proc.returncode != 0:
        return "SKIP", "no git repository"
    if head.returncode != 0:
        return "FAIL", "no commit yet: the tree has no HEAD to compare against"
    dirty = [line for line in proc.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    if dirty:
        detail = f"{len(dirty)} tracked paths differ from HEAD (untracked files do not change the verdict)"
        if allow_dirty:
            return "SKIP", detail + " [allowed by --allow-dirty]"
        return "FAIL", detail + "; commit or pass --allow-dirty"
    return "PASS", "working tree matches HEAD"


def stage_project_tests() -> tuple[str, str]:
    project_tests = sorted(
        path for path in TESTS.glob("test_*.py") if path.name not in SHELL_TEST_FILES
    )
    if not project_tests:
        return "SKIP", "no project tests beyond the shell tests"
    try:
        import pytest  # noqa: F401
    except ImportError:
        return "SKIP", f"pytest is not installed ({len(project_tests)} project test files)"
    code, output = _run([sys.executable, "-m", "pytest", "-q", *[str(path) for path in project_tests]])
    return ("PASS" if code == 0 else "FAIL"), _tail(output)


STAGES = (
    ("consistency", stage_consistency),
    ("secrets_guard_tests", stage_secrets_guard_tests),
    ("surface_tests", stage_surface_tests),
    ("eval_tools_tests", stage_eval_tools_tests),
    ("tooling_tests", stage_tooling_tests),
    ("compileall", stage_compileall),
    ("secrets_scan", stage_secrets_scan),
    ("tree_clean", stage_tree_clean),
    ("project_tests", stage_project_tests),
)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Acceptance gate of the shell")
    parser.add_argument("--json", action="store_true", help="print the machine verdict as JSON")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="downgrade a dirty tree from FAIL to SKIP (never for release evidence)")
    args = parser.parse_args(argv)

    results = []
    for name, stage in STAGES:
        try:
            if name == "tree_clean":
                status, detail = stage(allow_dirty=args.allow_dirty)
            else:
                status, detail = stage()
        except Exception as error:  # noqa: BLE001 - a crashing stage is a FAIL
            status, detail = "FAIL", f"exception: {error!r}"
        results.append({"stage": name, "status": status, "detail": detail})

    failed = [item for item in results if item["status"] == "FAIL"]
    verdict = "RED" if failed else "GREEN"

    if args.json:
        print(json.dumps({"stages": results, "verdict": verdict}, ensure_ascii=False, indent=2))
    else:
        for item in results:
            print(f"[{item['status']}] {item['stage']}")
            if item["detail"]:
                for line in item["detail"].splitlines():
                    print(f"     {line}")
        print("VERDICT: GREEN" if verdict == "GREEN" else "VERDICT: RED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
