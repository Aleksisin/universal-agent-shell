#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit cells for tests/precommit.py: bypass rules, hybrid scan, subject lint.

Runnable as ``python tests/test_precommit.py`` and via ``python -m unittest``.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import precommit  # noqa: E402


class BypassTest(unittest.TestCase):
    def test_bypass_requested(self):
        self.assertFalse(precommit.bypass_requested({}))
        self.assertTrue(precommit.bypass_requested({precommit.SKIP_FLAG: "1"}))
        self.assertFalse(precommit.bypass_requested({precommit.SKIP_FLAG: "0"}))

    def test_bypass_requires_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / ".governance" / "ritual-skip-log.json"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = precommit.handle_bypass({precommit.SKIP_FLAG: "1"}, [], log)
            self.assertEqual(code, 1)
            self.assertFalse(log.exists(), "a refused bypass must leave no trail")

    def test_bypass_with_reason_writes_log(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / ".governance" / "ritual-skip-log.json"
            env = {precommit.SKIP_FLAG: "1", precommit.SKIP_REASON: "editing the carrier"}
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = precommit.handle_bypass(env, ["commit"], log)
            self.assertEqual(code, 0)
            self.assertIn("bypass declared: editing the carrier", out.getvalue())
            entries = json.loads(log.read_text(encoding="utf-8"))
            self.assertEqual(entries[-1]["reason"], "editing the carrier")


class HybridScanTest(unittest.TestCase):
    def test_replacement_char_detected(self):
        findings = precommit.scan_text_for_hybrids("x = '\ufffd'\n")
        self.assertTrue(findings)
        self.assertIn("U+FFFD", findings[0][1])

    def test_mojibake_marker_detected(self):
        findings = precommit.scan_text_for_hybrids("\u00d0\u009f\u00d1\u0080\u00d0\u00b8\u00d0\u00b2\u00d0\u00b5\u00d1\u0082\n")
        self.assertTrue(findings)

    def test_clean_text_passes(self):
        self.assertEqual(precommit.scan_text_for_hybrids("hello world\n"), [])


class SubjectLintTest(unittest.TestCase):
    def test_good_subject(self):
        self.assertIsNone(precommit.lint_subject("feat(hooks): add secrets guard"))
        self.assertIsNone(precommit.lint_subject("fix: resolve interpreter"))

    def test_bad_subject(self):
        self.assertIsNotNone(precommit.lint_subject("updated some things"))
        self.assertIsNotNone(precommit.lint_subject(""))

    def test_documented_prefixes_accepted(self):
        for prefix in ("handoff", "perf", "build", "ci", "style", "skill(foo)"):
            self.assertIsNone(
                precommit.lint_subject(f"{prefix}: some change"),
                prefix,
            )

    def test_merge_and_revert_exempt(self):
        self.assertIsNone(precommit.lint_subject("Merge branch 'main'"))
        self.assertIsNone(precommit.lint_subject("anything at all", merging=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
