#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cells for the skill-evaluation tools: metric packs and result comparison.

Metric packs: an external evaluator is declared by a manifest and its output
lives under extensions[]; the core report is never modified by a pack, a
malformed manifest is refused, and a failing pack is recorded as an error
extension instead of breaking the run.

Compare and improvement brief: resolved/new failures by check id, score and
grade deltas when both sides carry numbers, and a brief that turns failing and
warning checks into required and recommended fixes.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import metric_packs  # noqa: E402

COMPARE_SCRIPT = ROOT / ".claude" / "skills" / "skill-creator" / "scripts" / "compare_results.py"


def write_json(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


class MetricPackTest(unittest.TestCase):
    def make_pack(self, root: Path, name: str, body: str) -> Path:
        pack_dir = root / name
        pack_dir.mkdir(parents=True, exist_ok=True)
        (pack_dir / "pack.py").write_text(body, encoding="utf-8")
        manifest = {
            "name": name,
            "version": "1.0.0",
            "supportedTargetKinds": ["skill", "directory"],
            "command": [sys.executable, "./pack.py"],
        }
        return write_json(pack_dir / "manifest.json", manifest)

    def test_pack_output_lands_in_extensions_and_core_stays_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.mkdir()
            (target / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
            body = (
                "import json, os, sys\n"
                "payload = {'checks': [{'id': 'team-style', 'status': 'warn', 'severity': 'warning',"
                " 'message': 'style', 'evidence': ['e1'], 'remediation': ['fix it']}],"
                " 'metrics': [{'id': 'team-score', 'value': 4, 'unit': 'points', 'band': 'good'}],"
                " 'artifacts': [{'kind': 'note'}]}\n"
                "payload['checks'][0]['evidence'].append('argv=' + ','.join(sys.argv[1:]))\n"
                "payload['checks'][0]['evidence'].append('env=' + os.environ['METRIC_PACK_TARGET_KIND'])\n"
                "payload['checks'][0]['evidence'].append('cwd=' + os.path.basename(os.getcwd()))\n"
                "print(json.dumps(payload))\n"
            )
            manifest = self.make_pack(root, "team-rubric", body)
            result = metric_packs.run_metric_packs([manifest], target)
            self.assertEqual(result["core"], {"checks": [], "metrics": [], "summary": {}})
            self.assertEqual(result["target"]["kind"], "skill")
            self.assertEqual(len(result["extensions"]), 1)
            extension = result["extensions"][0]
            self.assertNotIn("error", extension)
            self.assertEqual(extension["name"], "team-rubric")
            self.assertEqual(extension["checks"][0]["id"], "team-style")
            self.assertEqual(extension["checks"][0]["source"], "metric-pack")
            self.assertEqual(extension["metrics"][0]["value"], 4)
            evidence = extension["checks"][0]["evidence"]
            self.assertTrue(any(item.startswith("argv=") and item.endswith("skill") for item in evidence))
            self.assertIn("env=skill", evidence)
            self.assertIn("cwd=team-rubric", evidence)

    def test_malformed_manifest_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = write_json(root / "bad.json", {"name": "bad", "version": "1.0.0", "supportedTargetKinds": ["skill"]})
            with self.assertRaises(metric_packs.MetricPackError):
                metric_packs.run_pack(manifest, root)

    def test_unsupported_target_kind_is_an_error_extension(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.mkdir()
            manifest = self.make_pack(root, "skill-only", "print('{}')\n")
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["supportedTargetKinds"] = ["skill"]
            write_json(manifest, data)
            result = metric_packs.run_metric_packs([manifest], target)
            self.assertIn("not supported", result["extensions"][0]["error"])

    def test_failing_pack_is_an_error_extension_without_changing_core(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.mkdir()
            manifest = self.make_pack(root, "broken", "import sys\nsys.stderr.write('boom')\nsys.exit(3)\n")
            result = metric_packs.run_metric_packs([manifest], target)
            extension = result["extensions"][0]
            self.assertIn("exited with 3", extension["error"])
            self.assertEqual(extension["checks"], [])
            self.assertEqual(result["core"]["checks"], [])

    def test_bad_json_and_wrong_shape_are_error_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.mkdir()
            bad_json = self.make_pack(root, "bad-json", "print('not json')\n")
            wrong_shape = self.make_pack(root, "wrong-shape", "print('{\"checks\": 3}')\n")
            result = metric_packs.run_metric_packs([bad_json, wrong_shape], target)
            self.assertIn("not valid JSON", result["extensions"][0]["error"])
            self.assertIn("must be a list", result["extensions"][1]["error"])

    def test_cli_refuses_malformed_manifest_with_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = write_json(root / "bad.json", {"name": "x"})
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "metric_packs.py"), "run", "--manifest", str(bad), "--target", str(root)],
                capture_output=True, timeout=60, check=False,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("METRIC_PACK_ERROR", proc.stderr.decode("utf-8", "replace"))


class CompareResultsTest(unittest.TestCase):
    def sample(self, score: int, grade: str, risk: str, checks: list[dict]) -> dict:
        return {
            "target": {"name": "my-skill"},
            "summary": {"score": score, "grade": grade, "risk": risk},
            "checks": checks,
        }

    def test_compare_reports_resolved_new_and_deltas(self) -> None:
        before = self.sample(70, "C", "high", [
            {"id": "skill-large", "status": "fail", "severity": "error", "message": "big", "remediation": ["split"]},
            {"id": "trigger-weak", "status": "warn", "severity": "warning", "message": "weak", "remediation": ["rewrite"]},
        ])
        after = self.sample(85, "B", "medium", [
            {"id": "skill-large", "status": "warn", "severity": "warning", "message": "big", "remediation": ["split"]},
            {"id": "new-fail", "status": "fail", "severity": "error", "message": "new", "remediation": ["fix"]},
        ])
        sys.path.insert(0, str(COMPARE_SCRIPT.parent))
        import compare_results as cr  # noqa: E402
        comparison = cr.compare_results(before, after)
        self.assertEqual(comparison["scoreDelta"], 15)
        self.assertEqual((comparison["gradeBefore"], comparison["gradeAfter"]), ("C", "B"))
        self.assertEqual((comparison["riskBefore"], comparison["riskAfter"]), ("high", "medium"))
        self.assertEqual(comparison["resolvedFailures"], ["skill-large"])
        self.assertEqual(comparison["newFailures"], ["new-fail"])
        self.assertEqual(comparison["resolvedWarnings"], ["trigger-weak"])
        self.assertIn("new-fail", comparison["nextAction"])

    def test_compare_tolerates_missing_summary_and_riskLevel_alias(self) -> None:
        sys.path.insert(0, str(COMPARE_SCRIPT.parent))
        import compare_results as cr  # noqa: E402
        before = {"checks": []}
        after = {"summary": {"riskLevel": "low"}, "checks": []}
        comparison = cr.compare_results(before, after)
        self.assertIsNone(comparison["scoreDelta"])
        self.assertEqual(comparison["riskAfter"], "low")
        self.assertIsNone(comparison["gradeAfter"])

    def test_improvement_brief_splits_required_and_recommended_and_caps(self) -> None:
        sys.path.insert(0, str(COMPARE_SCRIPT.parent))
        import compare_results as cr  # noqa: E402
        checks = [
            {"id": f"fail-{index}", "status": "fail", "severity": "error", "message": "m", "remediation": ["r"]}
            for index in range(7)
        ] + [
            {"id": f"warn-{index}", "status": "warn", "severity": "warning", "message": "w", "remediation": ["r"]}
            for index in range(7)
        ]
        result = self.sample(40, "F", "high", checks)
        brief = cr.build_improvement_brief(result)
        self.assertEqual(len(brief["requiredFixes"]), 5)
        self.assertEqual(len(brief["recommendedFixes"]), 5)
        self.assertIn("Address fail-0", brief["suggestedPrompt"])
        self.assertNotIn("token", brief["suggestedPrompt"].lower())
        self.assertIn("grade F", brief["summary"])

    def test_cli_writes_brief_and_prints_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before = write_json(root / "before.json", self.sample(60, "D", "high", [
                {"id": "a", "status": "fail", "severity": "error", "message": "m", "remediation": ["r"]},
            ]))
            after = write_json(root / "after.json", self.sample(80, "B", "medium", [
                {"id": "a", "status": "warn", "severity": "warning", "message": "m", "remediation": ["r"]},
            ]))
            brief_out = root / "brief.json"
            proc = subprocess.run(
                [sys.executable, str(COMPARE_SCRIPT), str(before), str(after), "--brief-out", str(brief_out)],
                capture_output=True, timeout=60, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            payload = json.loads(proc.stdout.decode("utf-8"))
            self.assertEqual(payload["resolvedFailures"], ["a"])
            self.assertEqual(payload["scoreDelta"], 20)
            brief = json.loads(brief_out.read_text(encoding="utf-8"))
            self.assertEqual(brief["title"], "Improve my-skill")
            self.assertEqual(brief["recommendedFixes"][0]["id"], "a")


if __name__ == "__main__":
    unittest.main()
