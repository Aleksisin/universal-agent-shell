#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SubagentStop hook: review roles must end with a VERDICT line.

Reads the hook payload from stdin (JSON: ``agent_type``,
``last_assistant_message``, ``stop_hook_active``). If ``agent_type`` is listed
in ``.claude/guard-config.json`` under ``verdict_roles`` and the last message
does not contain a line ``VERDICT: PASS`` or ``VERDICT: BLOCK``, the stop is
blocked with a reason (top-level ``decision: block``). A repeated stop is not
blocked twice (``stop_hook_active``). The verdict must be the last non-empty
line of the message. A malformed guard config is a refusal (exit 2), not a
silent fallback; a malformed hook payload is a declared advisory skip (a
warning on stderr, exit 0) because the payload comes from the environment.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

VERDICT_RE = re.compile(r"^\s*VERDICT:\s*(PASS|BLOCK)\b", re.MULTILINE)


def repo_root() -> Path:
    override = os.environ.get("SHELL_HOOK_ROOT")
    return Path(override) if override else Path(__file__).resolve().parents[2]


def load_verdict_roles(root: Path) -> list[str]:
    path = root / ".claude" / "guard-config.json"
    if not path.exists():
        return []
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise RuntimeError(f"guard-config.json is unreadable or malformed: {error}") from error
    if not isinstance(config, dict):
        raise RuntimeError("guard-config.json must be a JSON object")
    roles = config.get("verdict_roles", [])
    if not isinstance(roles, list) or not all(isinstance(item, str) for item in roles):
        raise RuntimeError("guard-config.json: 'verdict_roles' must be a list of strings")
    return [item.strip() for item in roles if item.strip()]


def main() -> int:
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    payload: object = {}
    if raw.strip():
        try:
            payload = json.loads(raw)
        except ValueError:
            print("SubagentStop hook: malformed payload — check skipped (advisory)", file=sys.stderr)
            return 0
        if not isinstance(payload, dict):
            print("SubagentStop hook: payload is not an object — check skipped (advisory)", file=sys.stderr)
            return 0
    if isinstance(payload, dict) and payload.get("stop_hook_active"):
        return 0
    try:
        roles = load_verdict_roles(repo_root())
    except RuntimeError as error:
        print(f"SubagentStop hook: {error}", file=sys.stderr)
        return 2
    agent_type = str(payload.get("agent_type", "")) if isinstance(payload, dict) else ""
    if agent_type not in roles:
        return 0
    message = str(payload.get("last_assistant_message", ""))
    lines = [line for line in message.splitlines() if line.strip()]
    if lines and VERDICT_RE.match(lines[-1]):
        return 0
    reason = (
        f"SubagentStop: role {agent_type!r} must end with a line 'VERDICT: PASS' "
        f"or 'VERDICT: BLOCK' (see .claude/agents/{agent_type}.md)."
    )
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
