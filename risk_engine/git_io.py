"""git_io.py - the git plumbing shared by the risk engine.

Every call runs from the repository root with a sanitised environment:
session-level git levers (GIT_DIR, GIT_INDEX_FILE, GIT_EXTERNAL_DIFF,
GIT_CONFIG_PARAMETERS, ...) must not decide the output the gate reads.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

#: Repository-root override for scenario runs on throwaway repositories.
ENV_REPO_ROOT = "SHELL_GOVERNANCE_REPO"

#: Ambient levers removed from every git call made here.
_AMBIENT = frozenset({
    "GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_EXTERNAL_DIFF", "GIT_DIFF_OPTS",
    "GIT_CONFIG", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM",
    "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_PAGER", "GIT_EDITOR",
})
_AMBIENT_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


class GitError(Exception):
    """A git call failed in a form the caller cannot tolerate."""


def sanitized_env() -> dict[str, str]:
    """os.environ minus the ambient git levers (a copy, never a mutation)."""
    return {
        key: value for key, value in os.environ.items()
        if key not in _AMBIENT and not key.startswith(_AMBIENT_PREFIXES)
    }


def _invoke(args: tuple[str, ...], root: Path | None, text: bool) -> subprocess.CompletedProcess:
    command = ["git", "-c", "core.quotepath=off", *args]
    kwargs: dict = {
        "cwd": root or repo_root(),
        "capture_output": True,
        "check": False,
        "env": sanitized_env(),
    }
    if text:
        kwargs.update(encoding="utf-8", errors="replace")
    try:
        return subprocess.run(command, **kwargs)
    except OSError as exc:
        raise GitError(f"git {args[0]} did not start: {exc!r}") from exc


def repo_root() -> Path:
    """The repository under check: env override, then the cwd's work tree,
    then the shell repository this module lives in."""
    override = os.environ.get(ENV_REPO_ROOT)
    if override:
        return Path(override).resolve()
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=Path.cwd(), capture_output=True, encoding="utf-8",
            errors="replace", check=False, env=sanitized_env(),
        )
    except OSError:
        result = None
    if result is not None and result.returncode == 0 and result.stdout.strip():
        return Path(result.stdout.strip())
    return Path(__file__).resolve().parents[1]


def run_git(*args: str, check: bool = True, root: Path | None = None) -> str:
    """Run one git command; return stdout without the trailing newline.

    check=True turns a nonzero return code into GitError: "git could not"
    must never read as an empty diff.
    """
    result = _invoke(args, root, text=True)
    if check and result.returncode != 0:
        detail = result.stderr.strip()
        raise GitError(
            f"git {' '.join(args[:3])} exited {result.returncode}"
            + (f": {detail}" if detail else "")
        )
    return result.stdout.rstrip("\r\n")


def run_git_bytes(*args: str, check: bool = True, root: Path | None = None) -> bytes:
    result = _invoke(args, root, text=False)
    if check and result.returncode != 0:
        raise GitError(f"git {' '.join(args[:3])} exited {result.returncode}")
    return result.stdout


def rev_parse(ref: str, root: Path | None = None) -> str:
    """The full commit SHA of ref; GitError if it does not resolve."""
    out = run_git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False, root=root)
    if not out.strip():
        raise GitError(f"unknown revision: {ref}")
    return out.strip()


def is_ancestor(older: str, newer: str, root: Path | None = None) -> bool:
    return _invoke(("merge-base", "--is-ancestor", older, newer), root, text=True).returncode == 0


def diff_name_only(base: str, head: str, root: Path | None = None) -> list[str]:
    out = run_git(
        "diff", "--name-only", "--no-renames", "--no-ext-diff", base, head, root=root
    )
    return [line for line in out.splitlines() if line.strip()]


def diff_numstat(base: str, head: str, root: Path | None = None) -> list[tuple[int, int, str]]:
    """(added, deleted, path) per file; binary entries count as 0/0."""
    out = run_git(
        "diff", "--numstat", "--no-renames", "--no-ext-diff", base, head, root=root
    )
    entries = []
    for line in out.splitlines():
        if not line.strip():
            continue
        added, deleted, path = line.split("\t", 2)
        entries.append((int(added) if added.isdigit() else 0,
                        int(deleted) if deleted.isdigit() else 0, path))
    return entries


def diff_added_lines(base: str, head: str, paths: list[str] | None = None,
                     root: Path | None = None) -> str:
    """Only the added lines of the patch: the text the symbol search reads."""
    args = ["diff", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", base, head]
    if paths:
        args += ["--", *paths]
    added = []
    for line in run_git(*args, root=root).splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added.append(line[1:])
    return "\n".join(added)


def cat_file(rev: str, path: str, root: Path | None = None) -> bytes:
    """Raw bytes of path at rev: the policy file's exact content."""
    return run_git_bytes("cat-file", "blob", f"{rev}:{path}", root=root)
