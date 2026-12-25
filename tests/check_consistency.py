#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Consistency contour entry point: fifteen checks over the document layer.

Run:  python tests/check_consistency.py [--json]
Exit: 0 when every check passes, 1 on any failure.

The checks read text files only; they never import the project under test.
Their catalog is docs/guides/consistency-checks.md, and the numbering of this
code is the same interface as the catalog's headings.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cc.main import main  # noqa: E402

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
