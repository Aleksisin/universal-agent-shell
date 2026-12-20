#!/usr/bin/env python3
"""End-to-end cells of the governance gate on throwaway git repositories.

Every cell builds a temp repository (cleaned up afterwards), commits a
controlled range, optionally writes review artifacts under
.governance/reviews/, runs the CLI as a subprocess and asserts the exit code
and the printed decision. Stdlib only.

Run: python3 tests/test_governance_gate.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SHELL_ROOT = Path(__file__).resolve().parents[1]
POLICY_FILE = SHELL_ROOT / "policy" / "invariants.json"
REVIEWER_FIELDS = {
    "review_id": "R-1",
    "review_session_id": "S-1",
    "review_scope": "full diff review",
    "reviewer": "test-reviewer",
    "verdict": "PASS",
    "reasoning": "fixture artifact",
    "timestamp": "2026-12-20T00:00:00+00:00",
}


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True,
        encoding="utf-8", errors="replace", check=True,
    )
    return result.stdout.strip()


class GateCase(unittest.TestCase):
    """One temp repository per cell; base is the fixture root commit."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="governance-gate-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "gate@example.invalid")
        git(self.root, "config", "user.name", "Gate Test")
        git(self.root, "config", "commit.gpgsign", "false")
        self.write("policy/invariants.json", POLICY_FILE.read_text(encoding="utf-8"))
        self.write("README.md", "# fixture\n")
        self.commit("chore: fixture root")
        self.base = self.head()

    # -- fixture helpers -----------------------------------------------------
    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, message: str = "change") -> str:
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", message)
        return self.head()

    def head(self) -> str:
        return git(self.root, "rev-parse", "HEAD")

    def env(self) -> dict:
        return dict(os.environ, PYTHONPATH=str(SHELL_ROOT),
                    PYTHONDONTWRITEBYTECODE="1")

    def run_module(self, module: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", module, *args], cwd=self.root,
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=self.env(),
        )

    def check(self, head: str | None = None,
              base: str | None = None) -> subprocess.CompletedProcess:
        return self.run_module("risk_engine.governance_check",
                               head or self.head(), base or self.base)

    def draft(self, head: str | None = None, base: str | None = None) -> dict:
        result = self.run_module("risk_engine.artifact_draft",
                                 head or self.head(), base or self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def artifact(self, draft: dict, name: str | None = None, **overrides) -> Path:
        data = dict(draft)
        data.pop("_instructions", None)
        data.update(REVIEWER_FIELDS)
        data.update(overrides)
        path = self.root / ".governance" / "reviews" / (name or f"{data['review_id']}.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8", newline="\n")
        return path

    def medium_change(self) -> None:
        for index in range(5):
            self.write(f"src/module_{index}.py", f"VALUE = {index}\n")
        self.commit("feat: five small modules")

    def critical_change(self) -> None:
        self.write("risk_engine/probe.py", "PROBE = 1\n")
        self.commit("feat: control-plane probe")


class ClassificationCells(GateCase):
    def test_tiny_change_is_trivial_and_allowed(self):
        self.write("src/tiny.py", "VALUE = 1\n")
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("RISK: TRIVIAL", result.stdout)
        self.assertIn("REVIEWS_REQUIRED: 0", result.stdout)
        self.assertIn("MERGE_DECISION: ALLOWED", result.stdout)

    def test_routine_allowed_without_artifact(self):
        self.write("src/app.py", "def main():\n    return 0\n")
        self.write("src/util.py", "def helper():\n    return 1\n")
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("RISK: ROUTINE", result.stdout)
        self.assertIn("ARTIFACTS: 0 valid / 0 loaded", result.stdout)
        self.assertIn("MERGE_DECISION: ALLOWED", result.stdout)

    def test_inverted_range_is_refused(self):
        self.write("src/app.py", "X = 1\n")
        new_head = self.commit()
        result = self.check(head=self.base, base=new_head)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("GOVERNANCE_ERROR", result.stderr)

    def test_same_ref_is_refused(self):
        result = self.check(head=self.base, base=self.base)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("GOVERNANCE_ERROR", result.stderr)


class MediumCells(GateCase):
    def test_medium_blocked_without_artifact(self):
        self.medium_change()
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("RISK: MEDIUM", result.stdout)
        self.assertIn("REVIEWS_REQUIRED: 1", result.stdout)
        self.assertIn("MERGE_DECISION: BLOCKED", result.stdout)

    def test_medium_allowed_with_pass_artifact(self):
        self.medium_change()
        self.artifact(self.draft())
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ARTIFACTS: 1 valid / 1 loaded", result.stdout)
        self.assertIn("MERGE_DECISION: ALLOWED", result.stdout)

    def test_artifact_for_wrong_sha_is_rejected(self):
        self.medium_change()
        self.artifact(self.draft(), commit_sha=self.base)
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("ARTIFACTS: 0 valid / 1 loaded", result.stdout)
        self.assertIn("ARTIFACT_REJECTED", result.stdout)
        self.assertIn("commit_sha", result.stdout)

    def test_governance_version_mismatch_is_rejected(self):
        self.medium_change()
        self.artifact(self.draft(), governance_version="0" * 64)
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("ARTIFACT_REJECTED", result.stdout)
        self.assertIn("governance_version", result.stdout)

    def test_block_verdict_is_not_accepted(self):
        self.medium_change()
        self.artifact(self.draft(), verdict="BLOCK")
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("verdict BLOCK", result.stdout)
        self.assertIn("MERGE_DECISION: BLOCKED", result.stdout)

    def test_artifact_draft_skeleton_fields(self):
        self.medium_change()
        draft = self.draft()
        self.assertEqual(draft["commit_sha"], self.head())
        self.assertEqual(draft["base_sha"], self.base)
        self.assertEqual(draft["risk_class"], "MEDIUM")
        self.assertRegex(draft["governance_version"], r"^[0-9a-f]{64}$")
        self.assertEqual(draft["review_id"], "REVIEWER_FILL")
        self.assertEqual(draft["verdict"], "REVIEWER_FILL")
        self.assertIsInstance(draft["reviewed_invariants"], list)
        self.assertIsInstance(draft["reviewed_markers"], list)
        self.assertIsInstance(draft["timestamp"], str)


class CriticalCells(GateCase):
    def test_critical_with_one_artifact_is_blocked(self):
        self.critical_change()
        self.artifact(self.draft(), name="one.json", review_id="R-1",
                      review_session_id="S-1", review_scope="scope one")
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("RISK: CRITICAL", result.stdout)
        self.assertIn("REVIEWS_REQUIRED: 2", result.stdout)
        self.assertIn("MERGE_DECISION: BLOCKED", result.stdout)

    def test_critical_two_distinct_artifacts_allowed(self):
        self.critical_change()
        draft = self.draft()
        self.artifact(draft, name="one.json", review_id="R-1",
                      review_session_id="S-1", review_scope="scope one")
        self.artifact(draft, name="two.json", review_id="R-2",
                      review_session_id="S-2", review_scope="scope two")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ARTIFACTS: 2 valid / 2 loaded", result.stdout)
        self.assertIn("MERGE_DECISION: ALLOWED", result.stdout)

    def test_critical_duplicate_session_is_rejected(self):
        self.critical_change()
        draft = self.draft()
        self.artifact(draft, name="one.json", review_id="R-1",
                      review_session_id="SAME", review_scope="scope one")
        self.artifact(draft, name="two.json", review_id="R-2",
                      review_session_id="SAME", review_scope="scope two")
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("review_session_id", result.stdout)
        self.assertIn("MERGE_DECISION: BLOCKED", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
