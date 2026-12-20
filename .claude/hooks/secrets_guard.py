#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Secrets guard: PreToolUse hook for Bash|Grep|Glob.

Reads the hook payload from stdin (JSON: ``{tool_name, tool_input}``), collects
the text arguments of the call and blocks the call when an argument names a
protected file: exit code 2, reason on stderr.

Protected names come from ``.claude/guard-config.json`` relative to the
repository root. If that file is missing the built-in fallback list is used;
if it exists but is unreadable or malformed the guard refuses the call
(exit 2) instead of silently narrowing the list.

Matching is case-insensitive substring matching on the argument text. That is
deliberate and has a declared limit: indirect access (a variable, a joined
name, an encoded copy) is not caught, and a protected name embedded in a
longer word is caught too (``os.environ`` contains ``.env``). The guard is a
protection against accidents; the rules in AGENTS.md are the real boundary.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

FALLBACK_PROTECTED = (
    ".env",
    ".claude/settings.local.json",
    ".session",
    "secrets/",
    "credentials",
)

CONFIG_RELATIVE = Path(".claude") / "guard-config.json"

REASON = (
    "Secrets guard: the call names protected file \"{name}\". Reading, copying "
    "or searching files with secrets is forbidden (AGENTS.md, permissions section)."
)


def repo_root() -> Path:
    """Repository root from this file's location: .claude/hooks/<file>."""
    return Path(__file__).resolve().parents[2]


class GuardConfigError(RuntimeError):
    """The guard config exists but cannot be used: fail closed."""


def load_protected(root: Path | None = None) -> list[str]:
    """Protected names from the guard config, or the fallback list.

    A missing config means "the project did not override the list": the
    built-in fallback applies. An existing but unreadable or malformed config
    raises GuardConfigError and the caller refuses the call.
    """
    base = repo_root() if root is None else Path(root)
    path = base / CONFIG_RELATIVE
    if not path.exists():
        return list(FALLBACK_PROTECTED)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise GuardConfigError(f"guard config {CONFIG_RELATIVE} is unreadable or invalid: {error}")
    names = data.get("protected") if isinstance(data, dict) else None
    if not isinstance(names, list):
        raise GuardConfigError(f"guard config {CONFIG_RELATIVE}: 'protected' must be a list")
    cleaned = [name for name in names if isinstance(name, str) and name.strip()]
    if not cleaned:
        raise GuardConfigError(f"guard config {CONFIG_RELATIVE}: 'protected' must be non-empty")
    return cleaned


def arguments_for(tool_name: str, tool_input: dict) -> list[str]:
    """Text arguments of the call in which protected names are searched."""
    if tool_name == "Bash":
        return [str(tool_input.get("command", ""))]
    if tool_name in ("Grep", "Glob"):
        values = [
            str(tool_input.get("path", "")),
            str(tool_input.get("pattern", "")),
            str(tool_input.get("glob", "")),
            str(tool_input.get("include", "")),
        ]
        # A secret name can be split across "directory + pattern/glob" fields;
        # neither field alone contains it. Synthesize the joined address with
        # the separators a file system accepts.
        raw_path = str(tool_input.get("path", "")).replace("\\", "/").rstrip("/")
        if raw_path:
            for key in ("pattern", "glob", "include"):
                part = str(tool_input.get(key, "")).lstrip("/").lstrip("\\")
                if part:
                    values.append(f"{raw_path}/{part}")
        return values
    return []


def decide(values: list[str], protected: list[str] | None = None) -> str | None:
    """Return the refusal reason, or None when the call may pass.

    Both sides are folded to lower case and to forward slashes: Windows
    accepts either separator for the same file, so ``secrets\\x`` and
    ``secrets/x`` must be the same address.
    """
    if protected is None:
        try:
            names = load_protected()
        except GuardConfigError as error:
            return f"Secrets guard: {error}. Refusing the call until the config is fixed."
    else:
        names = list(protected)
    folded = [value.replace("\\", "/").casefold() for value in values]
    for name in names:
        token = name.replace("\\", "/").casefold()
        bare = token.rstrip("/")
        for value in folded:
            if token in value:
                return REASON.format(name=name)
            # A directory name ("secrets/") is also addressed without the
            # trailing separator ("rm -rf secrets"), but only as a whole
            # path segment: "secretsx" is a different name.
            if bare != token and re.search(
                r"(?<![\w.-])" + re.escape(bare) + r"(?![\w.-])", value
            ):
                return REASON.format(name=name)
    return None


def main() -> int:
    # Only stderr carries the refusal reason. Both streams are forced to
    # UTF-8: the process locale on this host may be cp1251, and a reader that
    # expects UTF-8 would then fail to decode the decision instead of seeing
    # it. The payload itself is always UTF-8.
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
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    reason = decide(arguments_for(str(payload.get("tool_name", "")), tool_input))
    if reason is None:
        return 0
    print(reason, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
