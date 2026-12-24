# -*- coding: utf-8 -*-
"""Shared ground of the consistency contour: root, report, index, frontmatter."""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from pathlib import Path

#: Repository root: tests/cc/base.py -> tests/cc -> tests -> root.
ROOT = Path(__file__).resolve().parents[2]

#: Rulebook load marker (last line of AGENTS.md, named by .claude/CLAUDE.md).
MARKER = "SHELL-RULEBOOK-LOADED-1"

#: Directories never walked: VCS, caches, links into the skills library, local trail.
EXCLUDE_DIRS = frozenset({
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".governance", ".agents", "node_modules", ".venv", "venv", ".hermes",
    "scratch", ".worktrees",
})

#: Extensions treated as text by the scan helpers (EOL, hybrids).
TEXT_EXTS = frozenset({
    ".py", ".md", ".json", ".yaml", ".yml", ".toml", ".sh", ".txt", ".cfg",
    ".ini", ".js", ".ts", ".html", ".css", ".xml", ".jsonl", ".sql", ".ps1",
})

#: Paths documented as absent by design (fnmatch patterns). Extend with a
#: comment naming why the path cannot be in the tree.
EXCEPTIONS: set[str] = {
    # project.json is written into an ADOPTED project, not into the shell root.
    "project.json",
    # Local runtime trail (gitignored): exists only after a declared bypass.
    ".governance", ".governance/*",
    # Junction into the skills library, created by adopt_shell.py (gitignored).
    ".agents/skills",
    # Local secret-bearing settings: by design never in the repository.
    ".claude/settings.local.json",
    # VCS metadata directory, present in every clone; not a tracked file.
    ".git",
    # Optional stop file: exists only while an andon is raised (by design).
    "docs/handoff/andon.md",
    # Left out of the adopted tree by design (adopt_shell.py EXCLUDED_NAMES);
    # docs/guides/adoption.md names it as the directory adoption skips.
    "templates/project-min",
}

#: Closed list of skill directory names. Coordinator syncs it with the actual
#: .claude/skills/ directory after the Librarian finishes; while the library is
#: empty both sides are empty and check 5 passes.
SKILL_RESPONSIBILITY: set[str] = {
    "acceptance-blocked-by-construction",
    "architecture",
    "autonomy-routing",
    "be-ambitious",
    "code-review",
    "diagnosing-bugs",
    "docs-consistency",
    "document-control",
    "governance-routing",
    "idea-injection",
    "llm-wiki",
    "maintenance",
    "phase-execution",
    "planted-truth-controls",
    "probe-or-verdict",
    "runtime-estimate-discipline",
    "security-audit",
    "service-fit-evaluation",
    "session-friction-review",
    "shared-carrier-edit-safety",
    "shared-skill-fanout",
    "shared-tree-discipline",
    "skill-creator",
    "skill-md-hygiene",
    "skills-provenance",
    "ste-technical-clarity",
    "team-learnings",
    "tool-stewardship",
    "window-mail",
    "release-check",
    "test-design",
    "using-universal",
    "worktree-control",
}

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", re.DOTALL)


class Report:
    """Collects failures and notes per check number."""

    def __init__(self) -> None:
        self.failures: dict[str, list[str]] = {}
        self.notes: dict[str, list[str]] = {}

    def fail(self, code: str, message: str) -> None:
        self.failures.setdefault(code, []).append(message)

    def note(self, code: str, message: str) -> None:
        self.notes.setdefault(code, []).append(message)

    def failed(self, code: str) -> bool:
        return bool(self.failures.get(code))

    def total(self) -> int:
        return sum(len(messages) for messages in self.failures.values())


def read_text(path: Path) -> str:
    """UTF-8 text with BOM tolerated; undecodable bytes are replaced, not fatal."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return ""
    return data.decode("utf-8-sig", errors="replace")


def normalize_eol(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def rel(path: Path) -> str:
    return Path(path).resolve().relative_to(ROOT).as_posix()


def _git(args: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=str(ROOT), capture_output=True, timeout=20, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def tracked_files() -> list[str] | None:
    """Repository-relative POSIX paths from git, or None when git cannot answer."""
    out = _git(["ls-files", "-z"])
    if out is None:
        return None
    return [item for item in out.split("\0") if item]


def iter_repo_files():
    """Walk the working tree, skipping excluded directories."""
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(name for name in dirnames if name not in EXCLUDE_DIRS)
        for name in sorted(filenames):
            yield Path(dirpath) / name


def index_paths() -> tuple[list[str], bool]:
    """(paths, from_git) for reference resolution: tracked if possible, else walk."""
    tracked = tracked_files()
    if tracked is not None:
        return tracked, True
    return [rel(path) for path in iter_repo_files()], False


def frontmatter(text: str) -> dict[str, str] | None:
    """Minimal YAML frontmatter (key: value lines), None when absent."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        fields[key.strip().lower()] = value.strip()
    return fields


def matches_exceptions(token: str) -> bool:
    return any(fnmatch.fnmatch(token, pattern) for pattern in EXCEPTIONS)
