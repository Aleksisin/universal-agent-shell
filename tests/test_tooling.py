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
            self.assertEqual("holds", module.state_of(row, root, today=module._dt.date(2026, 2, 1)))
            (root / "code.py").write_text("x = 2\n", encoding="utf-8")
            self.assertEqual("stale", module.state_of(row, root, today=module._dt.date(2026, 2, 1)))
            row["red_file"] = "verify/missing.txt"
            self.assertEqual("unproven", module.state_of(row, root, today=module._dt.date(2026, 2, 1)))

    def test_aged_row_is_not_holds_and_missing_date_keeps_holds(self) -> None:
        module = _load("verification_ledger")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "verify").mkdir()
            (root / "code.py").write_text("x = 1\n", encoding="utf-8")
            (root / "verify" / "red.txt").write_text("FAIL: planted defect caught\n", encoding="utf-8")
            row = {"id": "c1", "property": "x", "covers": "code.py",
                   "covers_hash": module.hash_covers(root, ["code.py"]),
                   "command": "true", "level": "unit", "red_file": "verify/red.txt",
                   "synced_at": "2020-01-01", "note": ""}
            self.assertEqual("aged", module.state_of(row, root))
            self.assertEqual(module.MAX_AGE_DAYS + 1,
                             module.age_days(row, today=module._dt.date(2020, 1, 1) + module._dt.timedelta(days=module.MAX_AGE_DAYS + 1)))
            row["synced_at"] = ""
            self.assertEqual("holds", module.state_of(row, root))
            row["synced_at"] = "not-a-date"
            self.assertEqual("holds", module.state_of(row, root))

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


class CensusTest(unittest.TestCase):
    def test_classify_roles_and_precedence(self) -> None:
        module = _load("corpus_census")
        self.assertEqual("fixture", module.classify("pkg/__fixtures__/data.json", "{}"))
        self.assertEqual("generated", module.classify("src/bundle.min.js", "x"))
        self.assertEqual("generated", module.classify("src/out.py", "# Code generated by tool. DO NOT EDIT."))
        self.assertEqual("test", module.classify("tests/test_x.py", "def test(): pass"))
        self.assertEqual("test", module.classify("src/x.test.ts", ""))
        self.assertEqual("code", module.classify("src/main.py", "print(1)"))

    def test_prose_mentions_are_not_a_generated_banner(self) -> None:
        module = _load("corpus_census")
        prose = '"""Docstring: files whose header says "generated" or "do not edit".\n"""\nx = 1\n'
        self.assertEqual("code", module.classify("scripts/own.py", prose))
        self.assertEqual("code", module.classify("docs/note.md", "Do not edit any file except your own record\n"))
        self.assertEqual("generated", module.classify("gen/out.py", "# Code generated by tool. DO NOT EDIT.\nx = 1\n"))
        self.assertEqual("generated", module.classify("gen/b.go", "// @generated by x\npackage b\n"))
        self.assertEqual("generated", module.classify("req.txt", "# This file is autogenerated by pip-compile\nrequests==1\n"))

    def test_census_counts_and_recommended_excludes(self) -> None:
        module = _load("corpus_census")
        report = module.census([("src/main.py", "x"), ("pkg/__fixtures__/a.json", "{}"),
                                ("tests/test_a.py", ""), ("node_modules/a.js", "")])
        self.assertEqual(4, report["total"])
        self.assertEqual({"code": 1, "test": 1, "fixture": 1, "generated": 1}, report["counts"])
        self.assertIn("**/__fixtures__/", report["recommended_excludes"])


class LedgerStaleFilesTest(unittest.TestCase):
    def test_stale_files_names_changed_file_and_none_when_holds(self) -> None:
        module = _load("verification_ledger")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("x = 1\n", encoding="utf-8")
            (root / "b.py").write_text("y = 1\n", encoding="utf-8")
            digest = module.hash_covers(root, ["a.py", "b.py"])
            row = {"covers": "a.py, b.py", "covers_hash": digest}
            self.assertEqual([], module.stale_files(row, root))
            snapshot = {"a.py": module.hashlib.sha256((root / "a.py").read_bytes()).hexdigest(),
                        "b.py": module.hashlib.sha256((root / "b.py").read_bytes()).hexdigest()}
            (root / "b.py").write_bytes(b"y = 2\n")
            self.assertEqual(["a.py", "b.py"], module.stale_files(row, root))
            self.assertEqual(["b.py"], module.stale_files(row, root, snapshot))


class TestIntegrityEarlyReturnTest(unittest.TestCase):
    def test_ti05_flags_early_return_in_test_only(self) -> None:
        module = _load("check_test_integrity")
        diff = (
            "+++ b/tests/test_omni.py\n@@ -1,2 +1,4 @@\n"
            "+    if (!up) return\n"
            "+    return\n"
            "+++ b/src/app.py\n@@ -1,2 +1,3 @@\n"
            "+    return\n"
        )
        findings = module.scan_diff(diff)
        self.assertEqual(["TI05", "TI05"], [f.rule for f in findings])
        self.assertTrue(all(f.path == "tests/test_omni.py" for f in findings))


class OptionLikeRevisionTest(unittest.TestCase):
    """A revision that starts with '-' is refused before git runs (measured:
    --base=--output=<path> made git write <path>..HEAD)."""

    def test_git_diff_refuses_dash_base_and_head(self):
        module = _load("check_test_integrity")
        with self.assertRaises(ValueError):
            module._git_diff("--output=C:/tmp/x", "HEAD")
        with self.assertRaises(ValueError):
            module._git_diff("HEAD~1", "--output=C:/tmp/x")
        with self.assertRaises(ValueError):
            module._git_diff("", "HEAD")

    def test_journal_claims_refuses_dash_rev(self):
        module = _load("journal_claims")
        with self.assertRaises(ValueError):
            module.refuse_option_like("--output=C:/tmp/x", "--rev")
        module.refuse_option_like("HEAD", "--rev")


class HelpExamplesTest(unittest.TestCase):
    """The shell CLIs edited by the window print an Examples block on --help."""

    CLIS = ("tests/check_consistency.py", "scripts/verification_ledger.py",
            "scripts/check_test_integrity.py", "scripts/journal_claims.py")

    def test_each_cli_help_carries_examples(self):
        import subprocess
        import sys
        for rel in self.CLIS:
            with self.subTest(cli=rel):
                proc = subprocess.run([sys.executable, rel, "--help"], capture_output=True,
                                      text=True, encoding="utf-8", timeout=120,
                                      cwd=str(Path(__file__).resolve().parents[1]))
                self.assertEqual(0, proc.returncode, proc.stderr[-300:])
                self.assertIn("Examples:", proc.stdout)
                self.assertEqual(1, proc.stdout.count("Examples:"))
                # The block must stay line-broken: all four CLIs set
                # RawDescriptionHelpFormatter (the review pass caught
                # tests/cc/main.py printing Examples on one line).
                self.assertIn("Examples:\n  python ", proc.stdout, rel)
                self.assertIn("\n  python ", proc.stdout.rsplit("Examples:", 1)[1], rel)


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


class FindingsValidatorTest(unittest.TestCase):
    def _validate(self, report, root=None):
        module = _load("validate_findings")
        return module.validate(report, root or ROOT)

    def _finding(self, **overrides):
        base = {
            "verdict": "confirmed",
            "fingerprint": "sha256:abc123",
            "title": "a finding",
            "trace": ["README.md:1"],
            "check": "replica check, ran by the auditor",
        }
        base.update(overrides)
        return base

    def test_valid_report_has_no_problems(self) -> None:
        report = {
            "findings": [self._finding()],
            "coverage": [{"unit": "settings x secret x read", "status": "covered",
                          "paths": ["README.md"], "check": {"method": "replica", "result": "denied"}}],
        }
        self.assertEqual([], self._validate(report))

    def test_unknown_verdict_and_missing_field_fail(self) -> None:
        problems = self._validate({"findings": [self._finding(verdict="probably")]})
        self.assertTrue(any("not one of" in item for item in problems), problems)
        problems = self._validate({"findings": [self._finding(check="")]})
        self.assertTrue(any("missing check" in item for item in problems), problems)

    def test_needs_validation_requires_plan_and_refuses_severity(self) -> None:
        finding = {"verdict": "needs_validation", "fingerprint": "f-1", "title": "t",
                   "trace": ["README.md:1"], "blocker": "live env", "validation_plan": "probe",
                   "severity": "high"}
        problems = self._validate({"findings": [finding]})
        self.assertTrue(any("severity is not assigned" in item for item in problems), problems)
        finding.pop("validation_plan")
        problems = self._validate({"findings": [finding]})
        self.assertTrue(any("missing validation_plan" in item for item in problems), problems)

    def test_trace_line_must_exist_in_the_tree(self) -> None:
        problems = self._validate({"findings": [self._finding(trace=["README.md:999999"])]})
        self.assertTrue(any("out of range" in item for item in problems), problems)
        problems = self._validate({"findings": [self._finding(trace=["no/such/file.md:1"])]})
        self.assertTrue(any("does not resolve" in item for item in problems), problems)

    def test_repeated_fingerprint_makes_the_earlier_verdict_stale(self) -> None:
        problems = self._validate({"findings": [self._finding(), self._finding(verdict="rejected", reason="x")]})
        self.assertTrue(any("stale" in item for item in problems), problems)

    def test_coverage_status_is_closed_and_covered_needs_check(self) -> None:
        problems = self._validate({"coverage": [{"unit": "u", "status": "maybe"}]})
        self.assertTrue(any("not one of" in item for item in problems), problems)
        problems = self._validate({"coverage": [{"unit": "u", "status": "covered", "paths": ["README.md"]}]})
        self.assertTrue(any("check needs method and result" in item for item in problems), problems)


class JournalClaimsTest(unittest.TestCase):
    def test_cited_shas_are_extracted_once_in_order(self) -> None:
        module = _load("journal_claims")
        text = "passed on abc1234 and fixed in def5678; abc1234 again"
        self.assertEqual(["abc1234", "def5678"], module.cited_shas(text))

    def test_three_states_in_a_temporary_repository(self) -> None:
        import subprocess
        module = _load("journal_claims")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            def git(*args: str) -> str:
                proc = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, timeout=30, check=True)
                return proc.stdout.decode("utf-8", "replace").strip()
            git("init", "-q")
            git("config", "user.email", "test@example.test")
            git("config", "user.name", "test")
            (repo / "a.txt").write_text("a\n", encoding="utf-8")
            git("add", "a.txt")
            git("commit", "-q", "-m", "one")
            first = git("rev-parse", "HEAD")
            base_branch = git("branch", "--show-current")
            git("checkout", "-q", "-b", "side")
            (repo / "b.txt").write_text("b\n", encoding="utf-8")
            git("add", "b.txt")
            git("commit", "-q", "-m", "two")
            side = git("rev-parse", "HEAD")
            git("checkout", "-q", base_branch)
            result = module.audit(f"on {first[:7]} and {side[:7]} and 0123456789abcdef", "HEAD", root=repo)
            self.assertEqual([first[:7]], result["ancestor"])
            self.assertEqual([side[:7]], result["not-ancestor"])
            self.assertEqual(["0123456789abcdef"], result["unknown"])


class RouteEvalTest(unittest.TestCase):
    def _module(self):
        return _load("route_eval")

    def test_corpus_is_valid_and_every_expected_id_exists(self) -> None:
        module = self._module()
        skills = module.load_skills()
        data = module.read_corpus(module.CORPUS, module.SETS, skills)
        self.assertGreaterEqual(len(data["direct"]), 8)
        self.assertGreaterEqual(len(data["paraphrased"]), 8)
        holdout = module.read_corpus(module.HOLDOUT, ("paraphrased",), skills)
        self.assertGreaterEqual(len(holdout["paraphrased"]), 5)

    def test_score_gates_on_direct_and_on_wrong_loads(self) -> None:
        module = self._module()
        rows = [
            {"set": "direct", "query": "q1", "expected": ["a"], "candidateIds": ["a"], "selectedIds": ["a"]},
            {"set": "direct", "query": "q2", "expected": ["b"], "candidateIds": ["c"], "selectedIds": ["c"]},
            {"set": "paraphrased", "query": "q3", "expected": ["a"], "candidateIds": ["a"], "selectedIds": []},
        ]
        result = module.score(rows)
        self.assertEqual("fail", result["status"])
        metrics = {breach["metric"] for breach in result["breaches"]}
        self.assertIn("direct.wrongLoads", metrics)
        self.assertIn("direct.top1Rate", metrics)
        good = [
            {"set": "direct", "query": "q1", "expected": ["a"], "candidateIds": ["a"], "selectedIds": ["a"]},
            {"set": "paraphrased", "query": "q2", "expected": ["b"], "candidateIds": ["b"], "selectedIds": []},
        ]
        self.assertEqual("pass", module.score(good)["status"])

    def test_direct_set_of_the_shipped_baseline_passes(self) -> None:
        module = self._module()
        result = module.evaluate(module.CORPUS, None, module.load_skills())
        self.assertEqual(16, result["sets"]["direct"]["prompts"])
        self.assertEqual(16, result["sets"]["direct"]["top1"])
        self.assertNotIn("direct.top1Rate", {breach["metric"] for breach in result["breaches"]})

    def test_admission_requires_a_clear_winner(self) -> None:
        module = self._module()
        skills = {
            "alpha": {"tree", "working", "edits", "sessions", "other"},
            "beta": {"tree"},
            "gamma": {"other"},
        }
        candidates, selected = module.resolve("working tree edits sessions other", skills)
        self.assertEqual("alpha", candidates[0])
        self.assertEqual(["alpha"], selected)
        skills["delta"] = {"tree", "working"}
        _, selected = module.resolve("working tree edits sessions other", skills)
        self.assertEqual([], selected, "5 against 2 is not a clear winner (needs 3 times the runner-up)")
        _, selected = module.resolve("tree", skills)
        self.assertEqual([], selected, "a tie is not a clear winner")

    def test_shipped_baseline_passes_the_gate_with_holdout(self) -> None:
        module = self._module()
        result = module.evaluate(module.CORPUS, module.HOLDOUT, module.load_skills())
        self.assertEqual("pass", result["status"])
        self.assertEqual(0, sum(block["wrongLoads"] for block in result["sets"].values()))
        self.assertIn("holdout", result["sets"])


if __name__ == "__main__":
    unittest.main()
