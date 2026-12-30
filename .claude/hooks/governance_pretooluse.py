#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PreToolUse hook: first barrier for the control plane.

Matcher in ``.claude/settings.json``: ``Edit|Write|NotebookEdit|Bash``.
Blocking mechanism: exit code 2 plus a message on stderr.

What is blocked:
- ``Edit``/``Write``/``NotebookEdit`` whose target is a control-plane path or
  a secret path;
- ``Bash`` commands that combine a control-plane token with a write
  indicator (redirection target, ``tee``, in-place editors, copy/move/remove,
  ``touch``, git subcommands that rewrite the work tree, inline Python file
  writes).

The Bash matching is best effort by text, not a guarantee. The authoritative
merge decision belongs to the governance gate; this hook is a UX layer.
Control-plane paths are always CRITICAL: ``risk_engine/**``, ``policy/**``,
``.claude/hooks/**``, ``.claude/settings.json``, ``.claude/guard-config.json``,
``.githooks/**``, ``tests/cc/**``, ``tests/check_consistency.py``,
``tests/precommit.py``, ``tests/acceptance_gate.py``.

Mode lever (shared with ``secrets_guard.py``): ``SHELL_GUARD_MODE=audit``
(also ``simulate``) writes the would-be refusal to
``.governance/guard-audit.log`` (gitignored) and lets the call pass; anything
else - unset, empty, unknown - enforces. Enforcement is the fail-closed
direction, so a typo cannot weaken the guard.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path

CONTROL_PLANE_PREFIXES = (
    "risk_engine/",
    "policy/",
    ".claude/hooks/",
    ".githooks/",
    "tests/cc/",
)
CONTROL_PLANE_EXACT = (
    ".claude/settings.json",
    ".claude/guard-config.json",
    "tests/check_consistency.py",
    "tests/precommit.py",
    "tests/acceptance_gate.py",
)

REASON_CONTROL = (
    "Control-plane guard: {target!r} is a control-plane path (always CRITICAL). "
    "It is protected from direct edits; a change goes through review."
)
REASON_SECRET = (
    "Control-plane guard: {target!r} is a secret path. Reading or writing it is "
    "forbidden (AGENTS.md, permissions section)."
)

# Utilities that write to their arguments. "sed" only with -i.
_WRITE_UTILITY_RE = re.compile(
    r"(?:^|[;|&\n]\s*)(?:sudo\s+)?(?:\w+=\S+\s+)*"
    r"(cp|mv|rm|install|ln|touch|truncate|chmod|chown|tee)\b",
    re.IGNORECASE,
)
_SED_INPLACE_RE = re.compile(r"\bsed\b[^;|&\n]*\s(?:-i|--in-place)\b")
_GIT_WRITE_RE = re.compile(
    r"\bgit(?:\.exe)?[\"']?\s+(?:-[^\s]+\s+)*(apply|restore|checkout|merge|"
    r"cherry-pick|rebase|revert|pull|reset|clean|am|stash)\b",
    re.IGNORECASE,
)
_INLINE_WRITE_RE = re.compile(
    r"(?:open\s*\([^)]*[\"'][wa]|write_text\s*\(|write_bytes\s*\(|"
    r"os\.replace\s*\(|os\.rename\s*\(|makedirs\s*\(|mkdir\s*\()"
)
_REDIRECT_RE = re.compile(r"(?:\d|&|)>>?&\d+|\b&>\b")


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_protected() -> list[str]:
    hook = Path(__file__).resolve().parent / "secrets_guard.py"
    spec = importlib.util.spec_from_file_location("_shell_secrets_guard", hook)
    if spec is None or spec.loader is None:
        return []
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception:  # noqa: BLE001 - a broken sibling must not crash the hook
        return []
    return module.load_protected(repo_root())


def _norm(text: str) -> str:
    return str(text).replace("\\", "/").casefold()


def relativize(target: str) -> str:
    """Repository-relative POSIX path when the target is under the root."""
    resolved = Path(target).resolve()
    root = repo_root().resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return str(target).replace("\\", "/")


def control_plane_hit(text: str) -> str | None:
    norm = _norm(text)
    for prefix in CONTROL_PLANE_PREFIXES:
        needle = prefix.casefold()
        if needle in norm:
            return prefix
        # The directory is also addressed without the trailing separator
        # ("rm -rf risk_engine"), but only as a whole path segment.
        bare = needle.rstrip("/")
        if re.search(r"(?<![\w.-])" + re.escape(bare) + r"(?![\w.-])", norm):
            return prefix
    for exact in CONTROL_PLANE_EXACT:
        if exact.casefold() in norm:
            return exact
    return None


def secret_hit(text: str, protected: list[str]) -> str | None:
    norm = _norm(text)
    for name in protected:
        token = name.casefold()
        if token in norm:
            return name
        bare = token.rstrip("/")
        if bare != token and re.search(r"(?<![\w.-])" + re.escape(bare) + r"(?![\w.-])", norm):
            return name
    return None


def _words(segment: str) -> list[str]:
    return [word.strip("\"'") for word in segment.split() if word.strip("\"'")]


def bash_write_targets(command: str) -> list[str]:
    """Best-effort write targets of a shell command."""
    targets: list[str] = []
    cleaned = _REDIRECT_RE.sub("", command)
    for match in re.finditer(r">>?\s*([^\s;|&]+)", cleaned):
        targets.append(match.group(1).strip("\"'"))
    for match in _WRITE_UTILITY_RE.finditer(cleaned):
        rest = cleaned[match.end():]
        rest = re.split(r"[;|&\n]", rest, maxsplit=1)[0]
        targets.extend(_words(rest))
    sed = _SED_INPLACE_RE.search(cleaned)
    if sed:
        rest = re.split(r"[;|&\n]", cleaned[sed.end():], maxsplit=1)[0]
        words = _words(rest)
        # sed -i EXPR FILE...: the expression is not a target, files are.
        targets.extend(words[1:] if len(words) > 1 else words)
    if _GIT_WRITE_RE.search(cleaned):
        targets.append(cleaned)
    if _INLINE_WRITE_RE.search(cleaned):
        targets.append(cleaned)
    return [target for target in targets if target]


def decide_tool(tool_name: str, tool_input: dict, protected: list[str] | None = None) -> str | None:
    """Return the refusal reason, or None when the call may pass."""
    names = _load_protected() if protected is None else list(protected)
    if tool_name in ("Edit", "Write", "NotebookEdit"):
        target = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        relative = relativize(str(target))
        if control_plane_hit(relative):
            return REASON_CONTROL.format(target=relative)
        if secret_hit(relative, names):
            return REASON_SECRET.format(target=relative)
        return None
    if tool_name == "Bash":
        command = str(tool_input.get("command", ""))
        for target in bash_write_targets(command):
            relative = relativize(target) if os.path.isabs(target) or "/" in target or "\\" in target else target
            if control_plane_hit(relative):
                return REASON_CONTROL.format(target=relative)
            if secret_hit(target, names):
                return REASON_SECRET.format(target=target)
    return None


MODE_ENV = "SHELL_GUARD_MODE"
MODE_DEFAULT = "enforce"
AUDIT_LOG = Path(".governance") / "guard-audit.log"


def guard_mode(environ: dict | None = None) -> str:
    """'enforce' unless the environment asks for 'audit' (a.k.a. 'simulate')."""
    source = os.environ if environ is None else environ
    raw = str(source.get(MODE_ENV, "")).strip().lower()
    if raw in ("audit", "simulate"):
        return "audit"
    return MODE_DEFAULT


def record_audit(reason: str, hook: str = "governance_pretooluse") -> None:
    """Append one audit line; a write failure must not block the call."""
    path = repo_root() / AUDIT_LOG
    entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "hook": hook, "reason": reason}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def evaluate(payload: dict) -> str | None:
    """The single decision path for a hook payload: a reason, or None."""
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    return decide_tool(str(payload.get("tool_name", "")), tool_input)


def main() -> int:
    for stream in (sys.stdin, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(payload, dict):
        return 0
    reason = evaluate(payload)
    if reason is None:
        return 0
    if guard_mode() == "audit":
        record_audit(reason)
        return 0
    print(reason, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
