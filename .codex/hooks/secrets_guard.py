#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Codex adapter: delegates to the canonical secrets guard.

Codex delivers the same payload shape (``{tool_name, tool_input}``) on stdin.
The canonical implementation lives in ``.claude/hooks/secrets_guard.py``;
this file only locates it and calls ``main()``, so the protected list and the
matching rules have a single source. If the canonical hook is missing the
adapter fails closed (exit 2) instead of silently allowing the call.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

CANONICAL = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "secrets_guard.py"


def load_canonical(path: Path = CANONICAL):
    spec = importlib.util.spec_from_file_location("_shell_secrets_guard", path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    try:
        module = load_canonical()
    except (OSError, ImportError) as error:
        print(f"Codex secrets guard: canonical hook unavailable: {error}", file=sys.stderr)
        return 2
    return module.main()


if __name__ == "__main__":
    sys.exit(main())
