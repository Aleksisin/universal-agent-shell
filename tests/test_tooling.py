#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cells for the tooling: mutation runner, verification ledger, usage report,
tier evidence and the risk pattern registry."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"tooling_{name}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class MutationOpsTest(unittest.TestCase):
    def test_operators_produce_single_line_edits(self) -> None:
        module = _load("mutation_run")
        text = "def f(a, b):\n    if a < b and b != 0:\n        return a + 1\n    return True\n"
        mutants = module.collect_mutants(text, 1, 4)
        kinds = {(m["line"], m["new"].strip()) for m in mutants}
        self.assertIn((2, "if a >= b and b != 0:"), kinds)
        self.assertIn((2, "if a < b or b != 0:"), kinds)
        self.assertIn((2, "if a < b and b == 0:"), kinds)
        self.assertIn((2, "if a < b and b == 0:"), kinds)
        self.assertIn((3, "return None"), kinds)
        self.assertIn((4, "return False"), kinds)
        self.assertTrue(all(m["old"] != m["new"] for m in mutants))

    def test_line_scope_limits_mutants(self) -> None:
        module = _load("mutation_run")
        text = "a == 1\nb == 2\n"
        self.assertEqual({2}, {m["line"] for m in module.collect_mutants(text, 2, 2)})

    def test_comments_and_docstrings_are_not_mutated(self) -> None:
        module = _load("mutation_run")
        text = '"""docstring with a == b and 1"""\n# comment a == 2\nx = a == 1\n'
        code_lines = module.python_code_lines(text)
        mutants = module.collect_mutants(text, 1, 3, code_lines=code_lines)
        self.assertEqual({3}, {m["line"] for m in mutants})

    def test_defensive_bad_lines_yield_no_mutants(self) -> None:
        module = _load("mutation_run")
        self.assertEqual([], module.collect_mutants("import os\n", 1, 1))


class LedgerTest(unittest.TestCase):
    def test_state_holds_stale_unproven(self) -> None:
        module = _load("verification_ledger")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "verify").mkdir()
            (root / "code.py").write_text("x = 1\n", encoding="utf-8")
            (root / "verify" / "red.txt").write_text("FAIL: planted defect caught\n", encoding="utf-8")
            digest = module.hash_covers(root, ["code.py"])
            row = {"id": "c1", "property": "x", "covers": "code.py", "covers_hash": digest,
                   "command": "true", "level": "unit", "red_file": "verify/red.txt",
                   "synced_at": "2026-01-01", "note": ""}
            self.assertEqual("holds", module.state_of(row, root))
            (root / "code.py").write_text("x = 2\n", encoding="utf-8")
            self.assertEqual("stale", module.state_of(row, root))
            row["red_file"] = "verify/missing.txt"
            self.assertEqual("unproven", module.state_of(row, root))

    def test_hand_written_red_without_marker_is_unproven(self) -> None:
        module = _load("verification_ledger")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "verify").mkdir()
            (root / "code.py").write_text("x = 1\n", encoding="utf-8")
            (root / "verify" / "red.txt").write_text("all good\n", encoding="utf-8")
            row = {"id": "c1", "covers": "code.py", "covers_hash": module.hash_covers(root, ["code.py"]),
                   "red_file": "verify/red.txt"}
            self.assertEqual("unproven", module.state_of(row, root))

    def test_sync_requires_note_and_updates_hash(self) -> None:
        module = _load("verification_ledger")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "verify").mkdir()
            (root / "code.py").write_text("x = 1\n", encoding="utf-8")
            (root / "verify" / "red.txt").write_text("FAIL: planted\n", encoding="utf-8")
            ledger = root / "verify" / "ledger.tsv"
            module.write_rows([{"id": "c1", "property": "x", "covers": "code.py", "covers_hash": "",
                                "command": "true", "level": "unit", "red_file": "verify/red.txt",
                                "synced_at": "", "note": ""}], ledger)
            self.assertEqual(1, module.sync(root, ledger, "c1", " "))
            self.assertEqual(0, module.sync(root, ledger, "c1", "ran green"))
            rows = module.read_rows(ledger)
            self.assertEqual(module.hash_covers(root, ["code.py"]), rows[0]["covers_hash"])


class UsageReportTest(unittest.TestCase):
    def test_extracts_only_skill_view_names(self) -> None:
        module = _load("skill_usage_report")
        calls = json.dumps([
            {"name": "skill_view", "arguments": {"name": "code-review"}},
            {"function": {"name": "skill_view", "arguments": "{\"name\": \"idea-injection\"}"}},
            {"name": "terminal", "arguments": {"command": "echo skill_view"}},
            {"name": "skill_view", "arguments": {"name": "Bad Name!"}},
        ])
        self.assertEqual(["code-review", "idea-injection"], sorted(module.extract_skill_calls(calls)))
        self.assertEqual([], module.extract_skill_calls("[]"))

    def test_report_separates_unknown_and_zero_use(self) -> None:
        module = _load("skill_usage_report")
        payload = module.report({"alpha": 2, "ghost": 1}, ["alpha", "beta"])
        self.assertEqual([("alpha", 2)], payload["with_calls"])
        self.assertEqual([("ghost", 1)], payload["unknown_called"])
        self.assertEqual(["beta"], payload["zero_use"])


class RiskFixturesTest(unittest.TestCase):
    def test_registry_is_classed_and_fixtures_hold(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks
        patterns = checks.load_risk_patterns()
        classes = {item["class"] for item in patterns}
        self.assertTrue(classes <= set(checks.RISK_CLASSES))
        self.assertEqual([], checks.risk_fixture_problems(patterns))


class TierSchemaTest(unittest.TestCase):
    def test_tier_problem_detects_invalid_and_allows_valid_or_absent(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks
        self.assertIsNone(checks.tier_problem("x", {}))
        self.assertIsNone(checks.tier_problem("x", {"tier": "recommended"}))
        self.assertIn("not one of", checks.tier_problem("x", {"tier": "gold"}) or "")

    def test_manifest_carries_experimental_tier_by_default(self) -> None:
        entries = json.loads((ROOT / "skills_index.json").read_text(encoding="utf-8"))
        self.assertTrue(all(entry["tier"] == "experimental" for entry in entries))
        builder = _load("build_skills_index")
        self.assertTrue(all(entry["tier"] in builder.TIERS for entry in builder.build_entries(ROOT)))


if __name__ == "__main__":
    unittest.main()
