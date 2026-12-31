#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the agent surface added by the rules/hooks/memory pass.

Cells cover: path-scoped rules files, role frontmatter (memory, maxTurns,
disallowedTools), command hints, skill metadata, the three lifecycle hooks
(SessionStart, SubagentStop, PreCompact) including their negative cases, and
the feature-folder script.
"""

from __future__ import annotations

import json
from collections import Counter
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / ".claude" / "hooks"


def run_hook(script: str, payload: str = "", env_root: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    if env_root is not None:
        env["SHELL_HOOK_ROOT"] = str(env_root)
    return subprocess.run(
        [sys.executable, str(HOOKS / script)],
        input=payload.encode("utf-8"),
        capture_output=True,
        env=env,
        timeout=30,
        check=False,
    )


class RulesFilesTest(unittest.TestCase):
    def test_rules_have_paths_frontmatter(self) -> None:
        rules = sorted((ROOT / ".claude" / "rules").glob("*.md"))
        self.assertGreaterEqual(len(rules), 6)
        for rule in rules:
            text = rule.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), rule.name)
            self.assertIn("paths:", text.split("---", 2)[1], rule.name)
            self.assertIn("  - \"", text.split("---", 2)[1], rule.name)


class AgentSurfaceTest(unittest.TestCase):
    def test_roles_carry_enforcement_fields(self) -> None:
        roles = sorted((ROOT / ".claude" / "agents").glob("*.md"))
        self.assertEqual(len(roles), 9)
        for role in roles:
            text = role.read_text(encoding="utf-8")
            front = text.split("---", 2)[1]
            self.assertIn("disallowedTools: Write, Edit, NotebookEdit", front, role.name)
            self.assertIn("maxTurns:", front, role.name)

    def test_project_memory_roles_have_memory_file(self) -> None:
        for role in ("reviewer", "reviewer-delta", "maintainer", "doc-guardian", "test-engineer"):
            text = (ROOT / ".claude" / "agents" / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("memory: project", text.split("---", 2)[1], role)
            self.assertTrue((ROOT / ".claude" / "agent-memory" / role / "MEMORY.md").is_file(), role)

    def test_commands_carry_argument_hint(self) -> None:
        for command in sorted((ROOT / ".claude" / "commands").glob("*.md")):
            front = command.read_text(encoding="utf-8").split("---", 2)[1]
            self.assertIn("argument-hint:", front, command.name)

    def test_skills_carry_license_and_compatibility(self) -> None:
        skills = sorted(p for p in (ROOT / ".claude" / "skills").iterdir() if p.is_dir())
        self.assertEqual(len(skills), 33)
        for skill in skills:
            front = (skill / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
            self.assertIn("license: AGPL-3.0-only", front, skill.name)
            self.assertIn("compatibility:", front, skill.name)

    def test_read_only_skills_close_write_tools(self) -> None:
        for name in ("code-review", "release-check", "security-audit", "docs-consistency"):
            front = (ROOT / ".claude" / "skills" / name / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
            self.assertIn("disallowed-tools: Write, Edit, NotebookEdit", front, name)


class LifecycleHooksTest(unittest.TestCase):
    def test_settings_register_fail_closed_lifecycle_hooks(self) -> None:
        settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        hooks = settings["hooks"]
        for event, script in (("SessionStart", "session_start.py"),
                              ("SubagentStop", "subagent_stop.py"),
                              ("PreCompact", "pre_compact.py")):
            self.assertIn(event, hooks)
            command = hooks[event][0]["hooks"][0]["command"]
            self.assertIn(script, command)
            self.assertIn("exit 2", command)

    def test_session_start_prints_marker_and_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# rulebook\n\nSHELL-RULEBOOK-LOADED-1\n", encoding="utf-8")
            (root / "docs" / "handoff").mkdir(parents=True)
            (root / "docs" / "handoff" / "state.md").write_text("# State\n\n- item one\n", encoding="utf-8")
            result = run_hook("session_start.py", "", root)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            out = result.stdout.decode("utf-8", "replace")
            self.assertIn("SHELL SESSION START", out)
            self.assertIn("rulebook marker: OK", out)
            self.assertIn("item one", out)

    def test_session_start_reports_missing_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# rulebook\n\nno marker here\n", encoding="utf-8")
            result = run_hook("session_start.py", "", root)
            self.assertEqual(result.returncode, 0)
            self.assertIn("MISSING", result.stdout.decode("utf-8", "replace"))

    def test_subagent_stop_blocks_review_role_without_verdict(self) -> None:
        payload = json.dumps({"agent_type": "reviewer", "last_assistant_message": "looks fine to me"})
        result = run_hook("subagent_stop.py", payload)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        data = json.loads(result.stdout.decode("utf-8"))
        self.assertEqual(data.get("decision"), "block")
        self.assertIn("VERDICT", data.get("reason", ""))

    def test_subagent_stop_allows_verdict_and_other_roles(self) -> None:
        payload = json.dumps({"agent_type": "reviewer", "last_assistant_message": "findings\n\nVERDICT: PASS"})
        result = run_hook("subagent_stop.py", payload)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode("utf-8").strip(), "")
        payload = json.dumps({"agent_type": "architect", "last_assistant_message": "done"})
        result = run_hook("subagent_stop.py", payload)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode("utf-8").strip(), "")

    def test_subagent_stop_verdict_must_be_last_line(self) -> None:
        payload = json.dumps({"agent_type": "reviewer", "last_assistant_message": "VERDICT: PASS\nthen some notes"})
        result = run_hook("subagent_stop.py", payload)
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout.decode("utf-8"))
        self.assertEqual(data.get("decision"), "block")

    def test_subagent_stop_skips_malformed_payload_with_warning(self) -> None:
        result = run_hook("subagent_stop.py", "{not json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode("utf-8").strip(), "")
        self.assertIn("malformed payload", result.stderr.decode("utf-8", "replace"))

    def test_subagent_stop_refuses_malformed_guard_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".claude").mkdir()
            (root / ".claude" / "guard-config.json").write_text("{not json", encoding="utf-8")
            payload = json.dumps({"agent_type": "reviewer", "last_assistant_message": "VERDICT: PASS"})
            result = run_hook("subagent_stop.py", payload, root)
            self.assertEqual(result.returncode, 2)

    def test_pre_compact_writes_bounded_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs" / "handoff").mkdir(parents=True)
            (root / "docs" / "handoff" / "state.md").write_text("# State\n\n- item\n", encoding="utf-8")
            result = run_hook("pre_compact.py", "{}", root)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            snapshots = list((root / ".governance" / "compaction-snapshots").glob("*.md"))
            self.assertEqual(len(snapshots), 1)
            self.assertIn("- item", snapshots[0].read_text(encoding="utf-8"))


class FeatureScriptTest(unittest.TestCase):
    def test_new_feature_creates_layout_and_refuses_duplicate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "templates" / "feature", root / "templates" / "feature")
            script = ROOT / "scripts" / "new_feature.py"
            first = subprocess.run(
                [sys.executable, str(script), "demo-feature", "--root", str(root)],
                capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(first.returncode, 0, first.stderr.decode("utf-8", "replace"))
            target = root / "features" / "demo-feature"
            for relative in ("REQUEST.md", "research/RESEARCH.md", "plan/PLAN.md", "implement/IMPLEMENT.md"):
                self.assertTrue((target / relative).is_file(), relative)
            second = subprocess.run(
                [sys.executable, str(script), "demo-feature", "--root", str(root)],
                capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(second.returncode, 2)
            self.assertIn("REFUSED", second.stderr.decode("utf-8", "replace"))

    def test_new_feature_map_creates_wayfinder_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "templates" / "feature", root / "templates" / "feature")
            script = ROOT / "scripts" / "new_feature.py"
            result = subprocess.run(
                [sys.executable, str(script), "demo-map", "--root", str(root), "--map"],
                capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            target = root / "features" / "demo-map"
            self.assertTrue((target / "MAP.md").is_file())
            self.assertTrue((target / "tickets" / "01-first-decision.md").is_file())
            self.assertIn("Destination", (target / "MAP.md").read_text(encoding="utf-8"))


class AdoptTwoPhaseTest(unittest.TestCase):
    script = ROOT / "scripts" / "adopt_shell.py"

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.script), *args],
            capture_output=True, timeout=60, check=False,
        )

    def test_preview_writes_nothing_and_prints_digest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            result = self._run("--target", str(target))
            stdout = result.stdout.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 2)
            self.assertIn("approval digest:", stdout)
            self.assertIn("nothing was written", stdout)
            self.assertFalse(target.exists())

    def test_wrong_digest_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            result = self._run("--target", str(target), "--approve", "0" * 64)
            self.assertEqual(result.returncode, 1)
            self.assertIn("refused", result.stderr.decode("utf-8", "replace"))
            self.assertFalse(target.exists())

    def test_matching_digest_applies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            preview = self._run("--target", str(target))
            digest = ""
            for line in preview.stdout.decode("utf-8", "replace").splitlines():
                if line.startswith("approval digest:"):
                    digest = line.split(":", 1)[1].strip()
            self.assertEqual(len(digest), 64)
            applied = self._run("--target", str(target), "--approve", digest)
            self.assertEqual(applied.returncode, 0, applied.stderr.decode("utf-8", "replace"))
            self.assertTrue((target / "project.json").is_file())
            self.assertTrue((target / "skills_index.json").is_file())

    def test_adopted_tree_passes_its_own_consistency_check(self) -> None:
        """The install smoke: the shell it copied can verify itself."""
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            preview = self._run("--target", str(target))
            digest = ""
            for line in preview.stdout.decode("utf-8", "replace").splitlines():
                if line.startswith("approval digest:"):
                    digest = line.split(":", 1)[1].strip()
            applied = self._run("--target", str(target), "--approve", digest)
            self.assertEqual(applied.returncode, 0, applied.stderr.decode("utf-8", "replace"))
            result = subprocess.run(
                [sys.executable, str(target / "tests" / "check_consistency.py")],
                cwd=str(target), capture_output=True, timeout=120, check=False,
            )
            output = result.stdout.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-2000:])
            self.assertIn("failures: 0", output)


class DocumentedCommandsTest(unittest.TestCase):
    def _run(self, files: dict[str, str]):
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "docs").mkdir()
            (root / "scripts" / "tool.py").write_text(
                "import argparse\nparser = argparse.ArgumentParser()\n"
                "parser.add_argument('--check')\nparser.add_argument('--json', action='store_true')\n"
                "parser.add_argument('-c')\nparser.add_argument('-f', action='store_true')\n"
                "parser.add_argument('-b', action='store_true')\n",
                encoding="utf-8",
            )
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            report = Report()
            checks.check_documented_commands(report, root=root, files=list(files))
            return report.failures.get("12", [])

    def test_known_flag_and_matching_count_pass(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc.checks import CHECKS  # noqa: E402
        words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
                 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen",
                 14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen",
                 19: "nineteen", 20: "twenty"}
        n = len(CHECKS)
        doc = f"Run `python scripts/tool.py --check x` then `python3 scripts/tool.py --json`.\nThe {words[n]} checks run.\n"
        self.assertEqual([], self._run({"docs/a.md": doc}))

    def test_unknown_flag_fails(self) -> None:
        failures = self._run({"docs/a.md": "Run `python scripts/tool.py --bogus-flag` now.\n"})
        self.assertEqual(1, len(failures))
        self.assertIn("--bogus-flag", failures[0])

    def test_wrong_count_and_range_fail(self) -> None:
        failures = self._run({"docs/a.md": "The eleven checks run. Numbers 1-11 are addresses.\n"})
        self.assertTrue(any("count claim" in item for item in failures))
        self.assertTrue(any("range claim" in item for item in failures))

    def test_missing_script_fails(self) -> None:
        failures = self._run({"docs/a.md": "Run `python scripts/ghost.py`.\n"})
        self.assertTrue(any("missing script" in item for item in failures))

    def test_skill_surface_count_claim_is_caught_and_commands_are_not(self) -> None:
        """The stale count in a skill file is a finding; its quoted commands are not."""
        failures = self._run({
            ".claude/skills/demo/SKILL.md": "## The eleven checks, as a working list\nRun `python scripts/ghost.py`.\n",
        })
        self.assertEqual(1, len(failures), failures)
        self.assertIn("count claim", failures[0])

    def test_prose_number_without_article_is_not_a_count_claim(self) -> None:
        failures = self._run({"docs/a.md": "After each portion, three checks: (a) one; (b) two; (c) three.\n"})
        self.assertEqual([], failures)

    def test_flag_with_value_and_help_pass_and_prose_after_the_backtick_is_not_read(self) -> None:
        doc = ("Run `python scripts/tool.py --check=/tmp/x` then `python3 scripts/tool.py --json` "
               "and don't pass --bogus here.\n`python scripts/tool.py --help`\n")
        self.assertEqual([], self._run({"docs/a.md": doc}))

    def test_flag_forms_follow_argparse(self) -> None:
        """Short flags accept -c Foo, -cFoo and -c=Foo; a no-value flag rejects =value."""
        for doc in ("Run `python scripts/tool.py -c Foo`.\n",
                    "Run `python scripts/tool.py -cFoo`.\n",
                    "Run `python scripts/tool.py -c=Foo`.\n",
                    "Run `python scripts/tool.py --check=1`.\n",
                    "Run `python scripts/tool.py -fb`.\n"):
            self.assertEqual([], self._run({"docs/a.md": doc}), doc)
        for doc in ("Run `python scripts/tool.py -f=X`.\n",
                    "Run `python scripts/tool.py --json=1`.\n",
                    "Run `python scripts/tool.py -fX`.\n"):
            failures = self._run({"docs/a.md": doc})
            self.assertEqual(1, len(failures), (doc, failures))

    def test_unittest_runner_short_flag_with_value(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        spec = {"-k": True, "-v": False, "-f": False, "-b": False}
        for token in ("-k=Foo", "-kFoo", "-vf", "-bk", "-bk=X", "-kb=1", "-hx", "--help"):
            self.assertFalse(checks.unknown_flag(token, spec), token)
        for token in ("-f=X", "--verbose=1", "--help=1", "-fX", "-x", "--nope"):
            self.assertTrue(checks.unknown_flag(token, spec), token)

    def _run_tracked(self, files: dict[str, str]):
        """The production path: corpus selection from `tracked`, not a caller-supplied file list."""
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts" / "tool.py").write_text(
                "import argparse\nparser = argparse.ArgumentParser()\n"
                "parser.add_argument('--check')\n",
                encoding="utf-8",
            )
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            report = Report()
            checks.check_documented_commands(report, root=root, tracked=list(files))
            return report.failures.get("12", [])

    def test_tracked_path_selects_the_count_corpus_including_skills(self) -> None:
        """Corpus split on the production path: a skill count claim is read, its commands are not.

        Reverting COUNT_CLAIM_EXCLUDE to DOC_CORPUS_EXCLUDE makes this cell fail.
        """
        failures = self._run_tracked({
            ".claude/skills/demo/SKILL.md": "## The eleven checks\nRun `python scripts/ghost.py`.\n",
            "reports/old.md": "The ten checks ran then.\n",
            "docs/handoff/history/v1.md": "The nine checks ran.\n",
        })
        self.assertEqual(1, len(failures), failures)
        self.assertIn(".claude/skills/demo/SKILL.md", failures[0])
        self.assertIn("count claim", failures[0])

    def test_parenthesised_count_claim_fails(self) -> None:
        failures = self._run({"docs/a.md": "`tests/` (eleven checks) and `cc/`.\n"})
        self.assertTrue(any("count claim" in item for item in failures), failures)

    def test_count_claim_after_of_is_read_and_quantity_phrase_is_not(self) -> None:
        """"The catalog of the eleven consistency checks" is a claim; "each of the two checks" is not."""
        failures = self._run({"docs/a.md": "The catalog of the eleven consistency checks: what each one checks.\n"})
        self.assertTrue(any("count claim" in item for item in failures), failures)
        quiet = self._run({"docs/a.md": "One of the twelve checks reads each of the two checks; both of the twelve checks pass.\n"})
        self.assertEqual([], quiet)

    def test_wrapped_count_claim_is_read_across_the_line_break(self) -> None:
        failures = self._run({"docs/a.md": "The eleven\nchecks are listed here.\n"})
        self.assertTrue(any("count claim" in item for item in failures), failures)
        quiet = self._run({"docs/a.md": "The fifteen\nchecks are listed here.\n"})
        self.assertEqual([], quiet)

    def test_partitive_with_any_quantifier_is_not_a_claim(self) -> None:
        """Non-vacuous: the stale number inside the partitive would fire without the exclusion."""
        doc = ("Most of the eleven checks pass; either of the eleven checks; "
               "neither of the eleven checks; several of the eleven checks.\n")
        self.assertEqual([], self._run({"docs/a.md": doc}))
        failures = self._run({"docs/a.md": "Some of the eleven checks pass.\n"})
        self.assertEqual([], failures)
        # and the same number as a total claim still fires
        failures = self._run({"docs/a.md": "The fifteen checks of the contour.\nThe fourteen checks of the contour.\n"})
        self.assertTrue(any("count claim" in item for item in failures), failures)

    def test_bare_double_dash_ends_flag_checking(self) -> None:
        self.assertEqual([], self._run({"docs/a.md": "Run `python scripts/tool.py -- --bogus-value`.\n"}))
        failures = self._run({"docs/a.md": "Run `python scripts/tool.py --bogus -- --check`.\n"})
        self.assertEqual(1, len(failures), failures)

    def test_wrapper_script_flags_come_from_the_imported_module(self) -> None:
        """A thin wrapper (`import ...; main()`) is checked against its module's argparse."""
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests" / "cc").mkdir(parents=True)
            (root / "tests" / "wrapper.py").write_text(
                "import sys\nfrom cc.main import main\nsys.exit(main())\n", encoding="utf-8")
            (root / "tests" / "cc" / "main.py").write_text(
                "import argparse\np = argparse.ArgumentParser()\n"
                "p.add_argument('--json', action='store_true')\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "g.md").write_text(
                "Run `python tests/wrapper.py --json`.\nRun `python tests/wrapper.py --bogus`.\n",
                encoding="utf-8")
            report = Report()
            checks.check_documented_commands(report, root=root,
                                             tracked=["docs/g.md"])
            failures = report.failures.get("12", [])
            self.assertEqual(1, len(failures), failures)
            self.assertIn("--bogus", failures[0])
            self.assertIn("--json", checks._script_options(root / "tests" / "wrapper.py", root) or set())

    def test_unittest_main_runner_flags_are_known(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            script = root / "tests" / "suite.py"
            script.write_text("import unittest\nif __name__ == '__main__':\n    unittest.main()\n",
                              encoding="utf-8")
            options = checks._script_options(script, root) or set()
            self.assertEqual({
                "-v", "--verbose", "-q", "--quiet", "--locals", "--durations",
                "-f", "--failfast", "-c", "--catch", "-b", "--buffer", "-k",
            }, options, "the unittest main parser flags, and nothing else")

    def test_unittest_main_alias_imports_are_recognized(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            for name, body in {
                "alias.py": "import unittest as ut\nif __name__ == '__main__':\n    ut.main()\n",
                "fromimp.py": "from unittest import main\nif __name__ == '__main__':\n    main()\n",
                "renamed.py": "from unittest import main as run\nif __name__ == '__main__':\n    run()\n",
            }.items():
                script = root / "tests" / name
                script.write_text(body, encoding="utf-8")
                options = checks._script_options(script, root) or set()
                self.assertIn("-v", options, name)
                self.assertIn("-k", options, name)
                self.assertNotIn("-s", options, name)

    def test_extended_partitive_words_are_not_claims(self) -> None:
        for word in ("half", "third", "quarter", "rest", "majority", "subset", "share"):
            doc = f"A {word} of the eleven checks pass.\n"
            self.assertEqual([], self._run({"docs/a.md": doc}), word)
        failures = self._run({"docs/a.md": "The list of the eleven checks.\n"})
        self.assertTrue(any("count claim" in item for item in failures), failures)

    def test_help_with_explicit_argument_is_rejected(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        spec = {"-f": False, "-b": False, "-k": True}
        for token in ("-h=1", "-h=", "-h-", "-fh=1", "-hf=1", "-bh=1", "-hh=1", "--help=1"):
            self.assertTrue(checks.unknown_flag(token, spec), token)
        for token in ("-h", "-hx", "-h1", "-hf", "-fh", "-h1-", "-hx=", "-hx=y", "--help"):
            self.assertFalse(checks.unknown_flag(token, spec), token)

    def test_negative_number_is_not_a_flag(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        spec = {"--check": True, "-k": True, "-f": False}
        for token in ("-1", "-11", "-1.5", "-.5"):
            self.assertFalse(checks.unknown_flag(token, spec), token)
        self.assertTrue(checks.unknown_flag("-1x", spec))
        self.assertTrue(checks.unknown_flag("-1e3", spec))

    def test_unittest_main_value_options_are_pinned(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            script = root / "tests" / "suite.py"
            script.write_text("import unittest\nif __name__ == '__main__':\n    unittest.main()\n",
                              encoding="utf-8")
            spec = checks._script_option_spec(script, root) or {}
            self.assertIs(True, spec.get("--durations"), spec)
            self.assertIs(True, spec.get("-k"), spec)
            self.assertIs(False, spec.get("-v"), spec)
            self.assertIs(False, spec.get("--verbose"), spec)
            self.assertFalse(checks.unknown_flag("--durations=2", spec))
            self.assertTrue(checks.unknown_flag("-v=1", spec))
            self.assertTrue(checks.unknown_flag("--verbose=1", spec))

    def test_local_main_def_shadows_unittest_main(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            script = root / "tests" / "own.py"
            script.write_text(
                "from unittest import main\n\ndef main():\n    pass\n\n"
                "if __name__ == '__main__':\n    main()\n", encoding="utf-8")
            options = checks._script_options(script, root) or set()
            self.assertNotIn("-v", options)
            self.assertNotIn("-k", options)


class AdoptSectionTest(unittest.TestCase):
    script = ROOT / "scripts" / "adopt_shell.py"

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.script), *args],
            capture_output=True, timeout=60, check=False,
        )

    def _digest(self, stdout: bytes) -> str:
        for line in stdout.decode("utf-8", "replace").splitlines():
            if line.startswith("approval digest:"):
                return line.split(":", 1)[1].strip()
        return ""

    def test_section_preview_then_append_then_update_then_unchanged_then_remove(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            target.mkdir()
            agents = target / "AGENTS.md"
            agents.write_bytes(b"# Host project\n\nOwn rules.\n")
            preview = self._run("--target", str(target), "--section")
            self.assertEqual(preview.returncode, 2)
            digest = self._digest(preview.stdout)
            self.assertEqual(len(digest), 64)
            self.assertEqual(agents.read_bytes(), b"# Host project\n\nOwn rules.\n")
            applied = self._run("--target", str(target), "--section", "--approve", digest)
            self.assertEqual(applied.returncode, 0, applied.stderr.decode("utf-8", "replace"))
            text = agents.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# Host project\n\nOwn rules.\n\n<!-- SHELL_SECTION_START -->"))
            self.assertIn("SHELL_SECTION_END", text)
            self.assertIn("SHELL-RULEBOOK-LOADED-1", text)
            self.assertIn("using-universal", text)
            again = self._run("--target", str(target), "--section", "--approve", digest)
            self.assertEqual(again.returncode, 0)
            self.assertIn("unchanged", again.stdout.decode("utf-8", "replace"))
            self.assertEqual(agents.read_text(encoding="utf-8"), text)
            # update: a stale section body is replaced in place, host text kept
            stale = text.replace("using-universal` skill", "old wording")
            agents.write_text(stale, encoding="utf-8")
            updated = self._run("--target", str(target), "--section", "--approve", digest)
            self.assertEqual(updated.returncode, 0)
            self.assertIn("updated", updated.stdout.decode("utf-8", "replace"))
            self.assertTrue(agents.read_text(encoding="utf-8").startswith("# Host project"))
            removed = self._run("--target", str(target), "--section-remove")
            self.assertEqual(removed.returncode, 0)
            self.assertEqual(agents.read_text(encoding="utf-8"), "# Host project\n\nOwn rules.\n")
            self.assertFalse((target / "project.json").exists())
            self.assertFalse((target / "skills_index.json").exists())

    def test_section_creates_missing_agents_and_remove_deletes_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            target.mkdir()
            preview = self._run("--target", str(target), "--section")
            digest = self._digest(preview.stdout)
            applied = self._run("--target", str(target), "--section", "--approve", digest)
            self.assertEqual(applied.returncode, 0)
            agents = target / "AGENTS.md"
            self.assertIn("created", applied.stdout.decode("utf-8", "replace"))
            self.assertTrue(agents.is_file())
            removed = self._run("--target", str(target), "--section-remove")
            self.assertEqual(removed.returncode, 0)
            self.assertFalse(agents.exists())

    def test_section_remove_on_clean_file_is_not_found(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            target.mkdir()
            (target / "AGENTS.md").write_text("# Host\n", encoding="utf-8")
            removed = self._run("--target", str(target), "--section-remove")
            self.assertEqual(removed.returncode, 0)
            self.assertIn("not-found", removed.stdout.decode("utf-8", "replace"))
            self.assertEqual((target / "AGENTS.md").read_text(encoding="utf-8"), "# Host\n")


class ManifestSyncTest(unittest.TestCase):
    def test_adapter_manifest_version_matches_version_file(self) -> None:
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        plugin_yaml = (ROOT / ".hermes-plugin" / "plugin.yaml").read_text(encoding="utf-8")
        self.assertIn(f"version: {version}", plugin_yaml)
        self.assertRegex(plugin_yaml, r"(?m)^name: universal-agent-shell$")

    def test_provides_hooks_matches_registered_hooks(self) -> None:
        plugin_yaml = (ROOT / ".hermes-plugin" / "plugin.yaml").read_text(encoding="utf-8")
        block = plugin_yaml.split("provides_hooks:", 1)[1]
        declared = set(re.findall(r"(?m)^\s+-\s+(\S+)\s*$", block))
        source = (ROOT / ".hermes-plugin" / "__init__.py").read_text(encoding="utf-8")
        registered = set(re.findall(r'ctx\.register_hook\("([^"]+)"', source))
        self.assertTrue(declared, "plugin.yaml declares no hooks")
        self.assertTrue(registered, "__init__.py registers no hooks")
        self.assertEqual(declared, registered)

    def test_bootstrap_text_stays_under_the_host_limit(self) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("shell_plugin_limit", ROOT / ".hermes-plugin" / "__init__.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        self.assertLess(len(module._build_bootstrap(module._skills_dir())), 8192)


WORDS = {
    0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
    7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve",
    13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen",
    17: "seventeen", 18: "eighteen", 19: "nineteen", 20: "twenty",
}


class ArchitectureDiagramSyncTest(unittest.TestCase):
    """The structure map and the README are a generated projection of the tree.

    `scripts/render_architecture_map.py` measures every counter of a tree
    carrier it prints from the tracked tree; the three outputs (map html, static svg, README.md) are
    compared byte-for-byte with a fresh render, so a hand edit of any output and
    any tree change the page prints both turn the cell red until the script is
    re-run. Checks 2, 10 and 12 read *.md only; checks 8 (EOL) and 14 (personal
    paths) read the tracked html too (.html is in TEXT_EXTS, .svg is not), so
    this cell is the contour for all three outputs.
    """

    PAGE = ROOT / "docs" / "guides" / "diagrams" / "shell-architecture.html"
    STATIC = ROOT / "docs" / "guides" / "diagrams" / "shell-architecture.svg"
    README = ROOT / "README.md"
    GENERATOR = ROOT / "scripts" / "render_architecture_map.py"
    WORDS = WORDS
    IGNORE = staticmethod(shutil.ignore_patterns(".git", ".governance", "__pycache__", ".mypy_cache", ".pytest_cache"))

    @classmethod
    def _run(cls, root: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(root / "scripts" / "render_architecture_map.py"), *args],
            cwd=str(root), capture_output=True, timeout=120, check=False,
        )

    def _copy(self, tmp: str) -> Path:
        target = Path(tmp) / "tree"
        shutil.copytree(ROOT, target, ignore=self.IGNORE)
        return target

    def _payload(self, root: Path = ROOT) -> dict:
        text = (root / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")
        match = re.search(r'<script id="shell-map-data" type="application/json">(.*?)</script>', text, re.S)
        self.assertIsNotNone(match, "the page carries no detail payload")
        return json.loads(match.group(1))

    def _zones(self, root: Path = ROOT) -> list[str]:
        text = (root / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")
        return re.findall(r'<g class="zone" data-zone="([^"]+)"', text)

    def test_map_and_readme_are_fresh(self) -> None:
        """The committed page, static svg and README equal a fresh render."""
        result = self._run(ROOT, "--check")
        output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
        self.assertEqual(result.returncode, 0, output[-2000:])
        self.assertIn("structure map fresh", output)

    def test_a_tree_change_makes_the_projection_stale(self) -> None:
        """Non-vacuous: a carrier the page counts moves the page out of date."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            (tree / "docs" / "guides" / "extra-guide.md").write_text("# Extra\n", encoding="utf-8")
            result = self._run(tree, "--check")
            output = result.stdout.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 1, output)
            self.assertIn("the map html is stale", output)
            self.assertIn("the static svg is stale", output)
            # re-rendering the copy picks the new carrier up and the check is green again
            self.assertEqual(self._run(tree).returncode, 0)
            self.assertEqual(self._run(tree, "--check").returncode, 0)
            page = (tree / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")
            self.assertIn("markdown files (README.md is the index)", page)

    def test_a_hand_edit_of_any_output_is_caught(self) -> None:
        """All three outputs are pinned byte-for-byte, not only the numbers."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            for rel, needle, label in (
                ("docs/guides/diagrams/shell-architecture.html", b"ENTRY \xc2\xb7 the rulebook", "the map html is stale"),
                ("docs/guides/diagrams/shell-architecture.svg", b"ENTRY \xc2\xb7 the rulebook", "the static svg is stale"),
                ("README.md", b"fifteen consistency checks", "README.md is stale"),
            ):
                path = tree / rel
                original = path.read_bytes()
                edited = original.replace(needle, needle[:-3] + b"a rulebook", 1)
                self.assertNotEqual(original, edited, rel)
                path.write_bytes(edited)
                result = self._run(tree, "--check")
                output = result.stdout.decode("utf-8", "replace")
                self.assertEqual(result.returncode, 1, rel)
                self.assertIn(label, output)
                path.write_bytes(original)
            self.assertEqual(self._run(tree, "--check").returncode, 0)

    def test_render_is_deterministic(self) -> None:
        """Two renders of the same tree are byte-identical (no clock, no dict order)."""
        sys.path.insert(0, str(ROOT / "scripts"))
        import render_architecture_map as renderer  # noqa: E402
        data = renderer.measure(ROOT)
        first = renderer.render(data)
        second = renderer.render(renderer.measure(ROOT))
        self.assertEqual(first, second)
        self.assertEqual(first[0], self.PAGE.read_bytes())

    def test_every_zone_has_a_detail_table(self) -> None:
        zones = self._zones()
        details = self._payload()["details"]
        self.assertTrue(zones)
        self.assertEqual(set(), set(zones) - set(details))
        self.assertEqual(0, len(set(details) - set(zones)))

    def test_static_svg_is_standalone_and_clickable_free(self) -> None:
        static = self.STATIC.read_text(encoding="utf-8")
        self.assertTrue(static.startswith('<svg xmlns="http://www.w3.org/2000/svg"'), static[:80])
        self.assertNotIn("onclick=", static)
        self.assertIn("width=\"1000\" height=\"1410\"", static)
        xml.etree.ElementTree.fromstring(static)  # parses as XML, not only as HTML

    def test_page_is_self_contained(self) -> None:
        """No network, no external font or script: the page works from a file."""
        page = self.PAGE.read_text(encoding="utf-8")
        for needle in ("http://", "https://", "<link ", "<script src", "@import", "url(http"):
            self.assertNotIn(needle, page, needle)
        self.assertIn("click a zone for its detail table", page)

    def test_readme_shows_the_static_preview(self) -> None:
        readme = self.README.read_text(encoding="utf-8")
        self.assertIn("docs/guides/diagrams/shell-architecture.svg", readme)
        self.assertIn("shell-architecture.html", readme)
        self.assertIn(f"{self.WORDS[len(self._zones())]} clickable zones", readme)
        self.assertIn(f"{self.WORDS[len(self._payload()['details'])]} detail tables", readme)

    def test_adopted_copy_renders_its_own_page(self) -> None:
        """The same cell holds in an adopted tree: no reports/, no project-min/."""
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            script = ROOT / "scripts" / "adopt_shell.py"
            preview = subprocess.run([sys.executable, str(script), "--target", str(target)],
                                     capture_output=True, timeout=120, check=False)
            digest = ""
            for line in preview.stdout.decode("utf-8", "replace").splitlines():
                if line.startswith("approval digest:"):
                    digest = line.split(":", 1)[1].strip()
            self.assertEqual(len(digest), 64, preview.stdout.decode("utf-8", "replace")[-500:])
            applied = subprocess.run([sys.executable, str(script), "--target", str(target), "--approve", digest],
                                     capture_output=True, timeout=180, check=False)
            self.assertEqual(applied.returncode, 0, applied.stderr.decode("utf-8", "replace")[-1000:])
            result = self._run(target, "--check")
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-2000:])
            page = (target / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")
            self.assertIn("reports/ is not in this tree", page)
            self.assertNotIn("reports/ — shell repository build history", page)

    def test_more_hooks_grow_the_page(self) -> None:
        """A 7th hook moves the sections below it instead of overlapping them."""
        sys.path.insert(0, str(ROOT / "scripts"))
        import render_architecture_map as renderer  # noqa: E402
        data = renderer.measure(ROOT)
        extra = [("PreToolUse", "Bash", "20", "extra_hook.py")]
        grown = dict(data)
        grown["hooks_rows"] = list(data["hooks_rows"]) + extra
        svg = renderer._svg(grown)
        self.assertIn('<svg viewBox="0 0 1000 1484"', svg)
        self.assertIn('y="586"', svg)  # the ROLES caption moves by one hook row
        bare = renderer._svg(data)
        self.assertIn('<svg viewBox="0 0 1000 1410"', bare)

    def test_a_measured_carrier_change_moves_the_printed_value(self) -> None:
        """The values the page prints are taken from the carriers, not typed."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            plugin = tree / ".hermes-plugin" / "__init__.py"
            text = plugin.read_text(encoding="utf-8")
            edited = text.replace("STOP_REPEAT_LIMIT = 3", "STOP_REPEAT_LIMIT = 5")
            self.assertNotEqual(text, edited)
            plugin.write_text(edited, encoding="utf-8")
            self.assertEqual(self._run(tree).returncode, 0)
            readme = (tree / "README.md").read_text(encoding="utf-8")
            self.assertIn("after five identical tool calls", readme)

    def test_a_missing_carrier_is_named_not_a_traceback(self) -> None:
        """measure() reports a missing carrier by name; no raw traceback."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            (tree / "verify" / "ledger.tsv").unlink()
            result = self._run(tree, "--check")
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 2, output[-500:])
            self.assertIn("cannot measure the tree", output)
            self.assertNotIn("Traceback", output)

    def test_hook_events_come_from_the_settings(self) -> None:
        """A new event name reaches the README; the list is not typed."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            settings = tree / ".claude" / "settings.json"
            data = json.loads(settings.read_text(encoding="utf-8"))
            data["hooks"]["Notification"] = [{"hooks": [{"type": "command",
                                                        "command": "sh .claude/hooks/session_start.sh",
                                                        "timeout": 15}]}]
            settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            result = self._run(tree)
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-800:])
            readme = (tree / "README.md").read_text(encoding="utf-8")
            self.assertIn("seven lifecycle hook registrations", readme)
            self.assertIn("`Notification`", readme)

    def test_python_floor_takes_the_highest_declared(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            skill = tree / ".claude" / "skills" / "be-ambitious" / "SKILL.md"
            text = skill.read_text(encoding="utf-8")
            edited = text.replace("Python 3.10+", "Python 3.12+", 1)
            self.assertNotEqual(text, edited)
            skill.write_text(edited, encoding="utf-8")
            result = self._run(tree)
            self.assertEqual(result.returncode, 0)
            readme = (tree / "README.md").read_text(encoding="utf-8")
            self.assertIn("Python 3.12+", readme)

    def test_missing_reviews_table_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            common = tree / "risk_engine" / "risk_common.py"
            text = common.read_text(encoding="utf-8")
            common.write_text(text.replace("REQUIRED_REVIEWS =", "REQUIRED_REVIEWS_OLD =", 1), encoding="utf-8")
            result = self._run(tree, "--check")
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 2, output[-400:])
            self.assertIn("cannot measure", output)
            self.assertNotIn("Traceback", output)

    def test_quoted_check_title_and_digit_stage_are_counted(self) -> None:
        """The tuple parsers read escaped quotes and digits; nothing is dropped."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            checks = tree / "tests" / "cc" / "checks.py"
            text = checks.read_text(encoding="utf-8")
            edited = text.replace('("1", "Rulebook load marker",',
                                  '("1", "Rulebook \\"load\\" marker",', 1)
            self.assertNotEqual(text, edited)
            checks.write_text(edited, encoding="utf-8")
            gate = tree / "tests" / "acceptance_gate.py"
            gtext = gate.read_text(encoding="utf-8")
            gedit = gtext.replace('("compileall", stage_compileall)',
                                  '("compileall2", stage_compileall2)')
            gedit = gedit.replace("def stage_compileall(", "def stage_compileall2(")
            self.assertNotEqual(gtext, gedit)
            gate.write_text(gedit, encoding="utf-8")
            result = self._run(tree)
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-600:])
            readme = (tree / "README.md").read_text(encoding="utf-8")
            self.assertIn("fifteen checks", readme)
            self.assertIn('Rulebook "load" marker', readme)
            self.assertIn("nine-stage acceptance gate", readme)
            page = (tree / "docs" / "guides" / "diagrams" / "shell-architecture.svg").read_text(encoding="utf-8")
            self.assertIn("compileall2", page)

    def test_ast_reads_carriers_regardless_of_quotes_comments_and_names(self) -> None:
        """Single quotes, a comment with ')', other stage function names and a
        reordered REQUIRED_REVIEWS are all read by ast, not by regex."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            common = tree / "risk_engine" / "risk_common.py"
            text = common.read_text(encoding="utf-8")
            old_map = ('REQUIRED_REVIEWS = {"TRIVIAL": 0, "ROUTINE": 0, "MEDIUM": 1, '
                       '"HIGH_RISK": 1, "CRITICAL": 2}')
            new_map = ("REQUIRED_REVIEWS = {'CRITICAL': 2, 'HIGH_RISK': 1, 'MEDIUM': 1, "
                       "'ROUTINE': 0, 'TRIVIAL': 0}")
            self.assertIn(old_map, text)
            common.write_text(text.replace(old_map, new_map, 1), encoding="utf-8")
            checks = tree / "tests" / "cc" / "checks.py"
            ctext = checks.read_text(encoding="utf-8")
            marker = "CHECKS = (\n"
            self.assertIn(marker, ctext)
            ctext = ctext.replace(marker, marker + "    # a note with a paren ) inside\n", 1)
            checks.write_text(ctext, encoding="utf-8")
            gate = tree / "tests" / "acceptance_gate.py"
            gtext = gate.read_text(encoding="utf-8")
            gtext = gtext.replace("    (\"project_tests\", stage_project_tests),\n",
                                  "    (\"project_tests\", stage_project_tests),\n    (\"lint\", lint_stage),\n", 1)
            gtext = gtext.replace("def main(argv: list[str] | None = None) -> int:\n",
                                  "def lint_stage():\n    return \"SKIP\", \"no linter\"\n\n\n"
                                  "def main(argv: list[str] | None = None) -> int:\n", 1)
            gate.write_text(gtext, encoding="utf-8")
            result = self._run(tree)
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-800:])
            readme = (tree / "README.md").read_text(encoding="utf-8")
            self.assertIn("fifteen checks", readme)
            self.assertIn("ten-stage acceptance gate", readme)
            page = (tree / "docs" / "guides" / "diagrams" / "shell-architecture.svg").read_text(encoding="utf-8")
            self.assertIn("REVIEWS_REQUIRED 0/0/1/1/2 for TRIVIAL..CRITICAL", page)
            self.assertIn("lint", page)

    def test_zero_hooks_is_grammatical_and_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            settings = tree / ".claude" / "settings.json"
            data = json.loads(settings.read_text(encoding="utf-8"))
            data["hooks"] = {}
            settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            result = self._run(tree)
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-800:])
            readme = (tree / "README.md").read_text(encoding="utf-8")
            self.assertIn("no lifecycle hook registrations in .claude/settings.json.", readme)
            self.assertNotIn("across zero", readme)
            zones = set(re.findall(r'class="zone" data-zone="([^"]+)"', (tree / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")))
            payload = json.loads(re.search(r'<script id="shell-map-data" type="application/json">(.*?)</script>',
                                           (tree / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8"), re.S).group(1))
            self.assertEqual(set(), zones - set(payload["details"]))
            self.assertEqual(set(), set(payload["details"]) - zones)

    def test_one_hook_reads_singular_and_bool_or_extra_key_refuses(self) -> None:
        """One hook reads singular in the caption and the detail rows; a bool
        value or a key outside RISK_ORDER is a named refusal."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            settings = tree / ".claude" / "settings.json"
            data = json.loads(settings.read_text(encoding="utf-8"))
            first_event = sorted(data["hooks"])[0]
            kept = data["hooks"][first_event][0]
            data["hooks"] = {first_event: [kept]}
            settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            hooks_dir = tree / ".claude" / "hooks"
            for extra in sorted(hooks_dir.glob("*.py"))[1:]:
                extra.unlink()
            result = self._run(tree)
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-600:])
            page = (tree / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")
            self.assertIn("LIFECYCLE HOOKS · 1 registration in .claude/settings.json", page)
            self.assertIn("one hook registration; disableBypassPermissionsMode", page)
            self.assertIn("1 lifecycle hook - see the hooks zone.", page)
            self.assertIn("1 hook registration · disableBypassPermissionsMode", page)
            self.assertIn("hooks/ 1 lifecycle hook<", page)
            self.assertNotIn("1 registrations", page)
            self.assertNotIn("1 hook registrations", page)
            self.assertNotIn("1 lifecycle hooks", page)

        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            common = tree / "risk_engine" / "risk_common.py"
            text = common.read_text(encoding="utf-8")
            edited = text.replace('"CRITICAL": 2}', '"CRITICAL": 2, "EXTRA": 9}', 1)
            self.assertNotEqual(text, edited)
            common.write_text(edited, encoding="utf-8")
            result = self._run(tree, "--check")
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 2, output[-400:])
            self.assertIn("keys outside RISK_ORDER", output)
            self.assertNotIn("Traceback", output)

        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            common = tree / "risk_engine" / "risk_common.py"
            text = common.read_text(encoding="utf-8")
            edited = text.replace('"CRITICAL": 2}', '"CRITICAL": True}', 1)
            self.assertNotEqual(text, edited)
            common.write_text(edited, encoding="utf-8")
            result = self._run(tree, "--check")
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 2, output[-400:])
            self.assertIn("is not an int", output)
            self.assertNotIn("Traceback", output)

    def test_single_githook_and_single_provides_entry_read_singular(self) -> None:
        """One .githooks file and one provides_hooks entry read singular on the page."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            hooks = tree / ".githooks"
            for extra in sorted(hooks.iterdir())[1:]:
                if extra.is_file():
                    extra.unlink()
            manifest = tree / ".hermes-plugin" / "plugin.yaml"
            text = manifest.read_text(encoding="utf-8")
            head, rest = text.split("provides_hooks:", 1)
            lines = rest.splitlines(keepends=True)
            kept = []
            dropped = False
            for line in lines:
                stripped = line.strip()
                if stripped.startswith("- ") and not dropped:
                    kept.append(line)
                    dropped = True
                    continue
                if stripped.startswith("- "):
                    continue
                kept.append(line)
            manifest.write_text(head + "provides_hooks:" + "".join(kept), encoding="utf-8")
            result = self._run(tree)
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-800:])
            page = (tree / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")
            self.assertIn(".githooks/ 1 hook call it", page)
            self.assertIn("1 hook (", page)
            self.assertIn("registers one hook - ", page)
            self.assertNotIn("1 hooks", page)
            self.assertNotIn("one hooks", page)

    def test_zero_githooks_and_zero_provides_read_clean(self) -> None:
        """Zero .githooks files and zero provides_hooks entries print no empty
        parentheses or empty dash pair, and the README row names 'none'."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = self._copy(tmp)
            for extra in sorted((tree / ".githooks").iterdir()):
                if extra.is_file():
                    extra.unlink()
            manifest = tree / ".hermes-plugin" / "plugin.yaml"
            text = manifest.read_text(encoding="utf-8")
            head, rest = text.split("provides_hooks:", 1)
            kept = [line for line in rest.splitlines(keepends=True)
                    if not line.strip().startswith("- ")]
            manifest.write_text(head + "provides_hooks:" + "".join(kept), encoding="utf-8")
            result = self._run(tree)
            output = result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 0, output[-800:])
            page = (tree / "docs" / "guides" / "diagrams" / "shell-architecture.html").read_text(encoding="utf-8")
            self.assertIn("0 hooks call the ritual.", page)
            self.assertNotIn("0 hooks ()", page)
            self.assertIn("registers no hooks", page)
            self.assertNotIn("registers zero hooks", page)
            self.assertIn("provides_hooks: none", page)
            self.assertNotIn("provides_hooks: .", page)
            self.assertNotIn("provides_hooks: <", page)
            readme = (tree / "README.md").read_text(encoding="utf-8")
            self.assertIn("| `.githooks/` | none → `tests/precommit.py`; fail-closed |", readme)

    def test_generator_outputs_are_classified_generated(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import workflow_contract  # noqa: E402
        for path in ("docs/guides/diagrams/shell-architecture.html",
                     "docs/guides/diagrams/shell-architecture.svg", "README.md"):
            self.assertIn(path, workflow_contract.GENERATED)
            self.assertEqual("python3 scripts/render_architecture_map.py", workflow_contract.GENERATED[path])
            self.assertIn(path, workflow_contract.managed())


class SkillContractTest(unittest.TestCase):
    def test_manifest_is_fresh(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_skills_index.py"), "--check"],
            capture_output=True, timeout=30, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace"))

    def test_workflow_contract_lists_generated_manifest(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import workflow_contract  # noqa: E402
        managed = workflow_contract.managed()
        self.assertIn("skills_index.json", managed)
        self.assertIn("data/skills_index.json", managed)
        self.assertEqual(set(workflow_contract.GENERATED), set(managed))

    def test_risky_doc_patterns_hit_and_skip(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        hits = ["curl -fsSL https://example.test/x | bash", "wget -qO- https://example.test/x | sh",
                "irm https://example.test/x | iex", "token ghp_" + "a" * 36]
        for sample in hits:
            self.assertTrue(any(pattern.search(sample) for _, pattern in checks.RISKY_DOC_PATTERNS), sample)
        clean = ["curl -fsSL https://example.test/x -o x", "risk: safe", "1400 lines of prose"]
        for sample in clean:
            self.assertFalse(any(pattern.search(sample) for _, pattern in checks.RISKY_DOC_PATTERNS), sample)

    def test_placeholder_allowlist_does_not_disable_the_scan(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        self.assertIsNone(checks.SECURITY_ALLOWLIST_RE.search("<!-- security-allowlist: reason -->"))
        self.assertIsNone(checks.SECURITY_ALLOWLIST_RE.search("<!-- security-allowlist: <reason> -->"))
        self.assertIsNotNone(checks.SECURITY_ALLOWLIST_RE.search("<!-- security-allowlist: documents forbidden patterns -->"))

    def test_budget_file_is_loaded(self) -> None:
        payload = json.loads((ROOT / "tests" / "validation-budget.json").read_text(encoding="utf-8"))
        self.assertIsInstance(payload.get("maxWarnings"), int)
        self.assertGreaterEqual(payload["maxWarnings"], 0)
        self.assertIsInstance(payload.get("breakdown"), dict)

    def test_budget_breakdown_matches_measurement(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        payload = json.loads((ROOT / "tests" / "validation-budget.json").read_text(encoding="utf-8"))
        root = ROOT / ".claude" / "skills"
        present = {p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")}
        self.assertEqual(payload["breakdown"], checks.skill_warning_breakdown(root, present))
        measured = sum(payload["breakdown"].values())
        self.assertGreaterEqual(payload["maxWarnings"], measured)
        if payload["maxWarnings"] > measured:
            self.assertTrue(payload.get("decisions"), "headroom needs a recorded decision")
            self.assertEqual(payload["decisions"][-1]["to"], payload["maxWarnings"])


class TestIntegrityGuardTest(unittest.TestCase):
    @staticmethod
    def _scan(diff: str):
        sys.path.insert(0, str(ROOT / "scripts"))
        import check_test_integrity  # noqa: E402
        return check_test_integrity.scan_diff(diff)

    def _diff(self, path: str, line: str) -> str:
        return f"+++ b/{path}\n@@ -1,0 +10,1 @@\n+{line}\n"

    def test_unconditional_skip_is_flagged_and_allowlisted_by_reason(self) -> None:
        self.assertTrue(any(f.rule == "TI01" for f in self._scan(self._diff("tests/test_a.py", "@unittest.skip(\"x\")"))))
        self.assertTrue(any(f.rule == "TI01" for f in self._scan(self._diff("tests/test_a.py", "self.skipTest(\"later\")"))))
        allowed = self._diff("tests/test_a.py", "@unittest.skip(\"x\")  # test-allow: platform") + "+# test-allow: platform\n"
        self.assertEqual([], [f for f in self._scan(allowed) if f.rule == "TI01"])

    def test_tautological_assert_is_flagged_and_real_assert_clean(self) -> None:
        self.assertTrue(any(f.rule == "TI02" for f in self._scan(self._diff("tests/test_a.py", "assert True"))))
        self.assertTrue(any(f.rule == "TI02" for f in self._scan(self._diff("tests/test_a.py", "self.assertEqual(x, x)"))))
        self.assertFalse(any(f.rule == "TI02" for f in self._scan(self._diff("tests/test_a.py", "self.assertEqual(compute(1), 2)"))))

    def test_self_mock_of_module_under_test_is_flagged(self) -> None:
        hit = self._diff("tests/test_parser.py", "with patch(\"parser.parse\") as m: m.return_value = 1")
        self.assertTrue(any(f.rule == "TI03" for f in self._scan(hit)))
        other = self._diff("tests/test_parser.py", "with patch(\"other.parse\") as m: m.return_value = 1")
        self.assertFalse(any(f.rule == "TI03" for f in self._scan(other)))

    def test_test_env_branch_in_production_is_flagged(self) -> None:
        hit = self._diff("src/server.js", "if (process.env.NODE_ENV === 'test') { return true; }")
        self.assertTrue(any(f.rule == "TI04" for f in self._scan(hit)))
        clean = self._diff("src/server.js", "if (process.env.NODE_ENV === 'production') { return false; }")
        self.assertFalse(any(f.rule == "TI04" for f in self._scan(clean)))


class HermesPluginTest(unittest.TestCase):
    @staticmethod
    def _load_plugin():
        import importlib.util
        path = ROOT / ".hermes-plugin" / "__init__.py"
        spec = importlib.util.spec_from_file_location("shell_hermes_plugin", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    class _Ctx:
        def __init__(self):
            self.skills = {}
            self.hooks = {}

        def register_skill(self, name, path, description=""):
            self.skills[name] = (str(path), description)

        def register_hook(self, name, fn):
            self.hooks[name] = fn

    def test_registers_every_skill_with_description(self) -> None:
        plugin = self._load_plugin()
        expected = sorted(p.parent.name for p in (ROOT / ".claude" / "skills").glob("*/SKILL.md"))
        ctx = self._Ctx()
        plugin.register(ctx)
        self.assertEqual(["using-universal"], sorted(ctx.skills))
        self.assertTrue(ctx.skills["using-universal"][1])
        import os as _os
        saved = _os.environ.get(plugin.SURFACE_ENV)
        _os.environ[plugin.SURFACE_ENV] = ",".join(expected)
        try:
            ctx_all = self._Ctx()
            plugin.register(ctx_all)
            self.assertEqual(sorted(ctx_all.skills), expected)
            self.assertTrue(all(description for _path, description in ctx_all.skills.values()))
        finally:
            if saved is None:
                _os.environ.pop(plugin.SURFACE_ENV, None)
            else:
                _os.environ[plugin.SURFACE_ENV] = saved

    def test_minimal_surface_by_default_and_env_allowlist(self) -> None:
        plugin = self._load_plugin()
        available = ["code-review", "using-universal", "worktree-control"]
        self.assertEqual(["using-universal"], plugin.allowed_skills(available, env={}))
        self.assertEqual(["using-universal"], plugin.allowed_skills(available, env={plugin.SURFACE_ENV: "  "}))
        self.assertEqual(["code-review", "using-universal"],
                         plugin.allowed_skills(available, env={plugin.SURFACE_ENV: "using-universal, code-review"}))
        self.assertEqual(["using-universal"], plugin.allowed_skills(available, env={plugin.SURFACE_ENV: "no-such-skill"}))
        ctx = self._Ctx()
        import os as _os
        saved = _os.environ.pop(plugin.SURFACE_ENV, None)
        try:
            plugin.register(ctx)
            self.assertEqual(["using-universal"], sorted(ctx.skills))
        finally:
            if saved is not None:
                _os.environ[plugin.SURFACE_ENV] = saved

    def test_subagent_gets_a_short_pointer_not_the_bootstrap(self) -> None:
        plugin = self._load_plugin()
        ctx = self._Ctx()
        plugin.register(ctx)
        hook = ctx.hooks["pre_llm_call"]
        reply = hook(is_first_turn=True, platform="subagent")
        self.assertIsInstance(reply, dict)
        self.assertIn("subagent pointer", reply["context"])
        self.assertNotIn("using-universal skill below", reply["context"])
        self.assertLess(len(reply["context"]), 1500)

    def test_bootstrap_injected_only_on_first_turn_of_a_non_subagent(self) -> None:
        plugin = self._load_plugin()
        ctx = self._Ctx()
        plugin.register(ctx)
        hook = ctx.hooks["pre_llm_call"]
        first = hook(is_first_turn=True, platform=None)
        self.assertIsInstance(first, dict)
        self.assertIn(plugin.BOOTSTRAP_MARKER, first["context"])
        self.assertIn("using-universal", first["context"])
        sub = hook(is_first_turn=True, platform="subagent")
        self.assertIsInstance(sub, dict)
        self.assertNotIn("using-universal skill below", sub["context"])
        self.assertIsNone(hook(is_first_turn=False, platform=None))

    def test_circuit_breaker_reminder_after_three_identical_tool_calls(self) -> None:
        plugin = self._load_plugin()
        plugin._tool_state.clear()
        ctx = self._Ctx()
        plugin.register(ctx)
        post = ctx.hooks["post_tool_call"]
        pre = ctx.hooks["pre_llm_call"]
        for _ in range(2):
            post(tool_name="terminal", args={"command": "pytest"}, session_id="s1")
        self.assertIsNone(pre(session_id="s1", is_first_turn=False))
        post(tool_name="terminal", args={"command": "pytest"}, session_id="s1")
        reply = pre(session_id="s1", is_first_turn=False)
        self.assertIsInstance(reply, dict)
        self.assertIn("Circuit breaker reminder", reply["context"])
        self.assertIsNone(pre(session_id="s1", is_first_turn=False))
        post(tool_name="terminal", args={"command": "pytest"}, session_id="s1")
        post(tool_name="terminal", args={"command": "git status"}, session_id="s1")
        post(tool_name="terminal", args={"command": "pytest"}, session_id="s1")
        self.assertIsNone(pre(session_id="s1", is_first_turn=False))


class ContourSpecChecksTest(unittest.TestCase):
    """Cells for checks 13-15 and for the anchored/symbol references of check 2."""

    @staticmethod
    def _skills(files: dict[str, str]):
        """Build a temporary root carrying .claude/skills/<name>/SKILL.md files."""
        root = Path(tempfile.mkdtemp())
        for name, text in files.items():
            path = root / ".claude" / "skills" / name / "SKILL.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        return root

    def _spec_failures(self, files: dict[str, str]):
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        root = self._skills(files)
        try:
            report = Report()
            checks.check_skill_frontmatter_spec(report, root=root)
            return report.failures.get("13", [])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def _skill(self, name: str, extra: str = "", description: str | None = None) -> str:
        desc = description if description is not None else "Use when testing the frontmatter cell."
        return f"---\nname: {name}\ndescription: {desc}\nlicense: AGPL-3.0-only\n{extra}---\n\n# {name}\n"

    def test_declared_key_passes_and_unknown_key_fails(self) -> None:
        self.assertEqual([], self._spec_failures({"demo": self._skill("demo", "license_source: LICENSE\n")}))
        failures = self._spec_failures({"demo": self._skill("demo", "licence: MIT\n")})
        self.assertEqual(1, len(failures), failures)
        self.assertIn("licence", failures[0])

    def test_shell_extension_key_is_declared_and_passes(self) -> None:
        for extra in ("risk: safe\n", "paths: docs\n", "disallowed-tools: Bash\n", "tier: verified\n"):
            self.assertEqual([], self._spec_failures({"demo": self._skill("demo", extra)}), extra)

    def test_missing_trigger_phrase_fails_and_negated_phrase_does_not_count(self) -> None:
        failures = self._spec_failures({"demo": self._skill("demo", description="Sanitation inventory of a tree.")})
        self.assertTrue(any("trigger phrase" in item for item in failures), failures)
        failures = self._spec_failures({"demo": self._skill("demo", description="Do not use when the tree is clean.")})
        self.assertTrue(any("trigger phrase" in item for item in failures), failures)
        self.assertEqual([], self._spec_failures({"demo": self._skill("demo", description="Load when the tree is dirty.")}))

    def test_folded_description_is_joined_before_measuring(self) -> None:
        folded = "---\nname: demo\ndescription: >\n  Use when the tree\n  is dirty.\nlicense: AGPL-3.0-only\n---\n"
        self.assertEqual([], self._spec_failures({"demo": folded}))
        long_folded = "---\nname: demo\ndescription: >\n  " + ("word " * 300) + "\nlicense: AGPL-3.0-only\n---\n"
        failures = self._spec_failures({"demo": long_folded})
        self.assertTrue(any("description is" in item for item in failures), failures)

    def test_name_shape_and_length_are_checked(self) -> None:
        failures = self._spec_failures({"Demo_Skill": self._skill("Demo_Skill")})
        self.assertTrue(any("kebab-case" in item for item in failures), failures)
        long_name = "a" * 65
        failures = self._spec_failures({long_name: self._skill(long_name)})
        self.assertTrue(any("kebab-case" in item for item in failures), failures)

    def test_compatibility_over_limit_fails(self) -> None:
        extra = "compatibility: " + ("x" * 501) + "\n"
        failures = self._spec_failures({"demo": self._skill("demo", extra)})
        self.assertTrue(any("compatibility is" in item for item in failures), failures)
        extra = "compatibility: " + ("x" * 500) + "\n"
        self.assertEqual([], self._spec_failures({"demo": self._skill("demo", extra)}))

    def test_plain_comment_tab_and_flow_shapes_are_measured(self) -> None:
        ok = {
            "trailing comment": ("demo", self._skill("demo", description="Use when the tree is dirty # note: here")),
            "indented comment line": ("demo", "---\nname: demo\ndescription: Use when the tree is dirty and\n  # note: here\nlicense: AGPL-3.0-only\n---\n"),
            "flow map": ("demo", "---\nname: demo\ndescription: Use when the map is small\nmetadata: {owner: someone}\nlicense: AGPL-3.0-only\n---\n"),
            "colon without space": ("demo", self._skill("demo", description="Use when 12:30 is fine")),
        }
        for label, (name, text) in ok.items():
            self.assertEqual([], self._spec_failures({name: text}), label)
        bad = {
            "tab in plain": self._skill("demo", description="Use when\tthe tree is dirty"),
            "wrapped across blank line": "---\nname: demo\ndescription: Use when the tree is dirty and\n\n  the pipeline runs: digest import.\nlicense: AGPL-3.0-only\n---\n",
            "quoted then indented": '---\nname: demo\ndescription: "Use when the tree is dirty."\n  more text\nlicense: AGPL-3.0-only\n---\n',
        }
        for label, text in bad.items():
            failures = self._spec_failures({"demo": text})
            self.assertTrue(failures, label)

    def test_comment_line_and_indented_text_shapes_are_measured(self) -> None:
        bad = {
            "plain + comment line + indented": "---\nname: demo\ndescription: Use when the tree is dirty and\n  # note: here\n  the pipeline runs: digest import.\nlicense: AGPL-3.0-only\n---\n",
            "quoted + comment + indented": '---\nname: demo\ndescription: "Use when the tree is dirty."\n  # c\n  more text\nlicense: AGPL-3.0-only\n---\n',
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "comment with tab": "---\nname: demo\ndescription: Use when the tree is dirty # note\ttab\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_flow_collections_are_out_of_rule_and_comment_on_continuation_line(self) -> None:
        bad = {
            "tab before comment": "---\nname: demo\ndescription: Use when the tree\t# c\nlicense: AGPL-3.0-only\n---\n",
            "comment on first line then indented": "---\nname: demo\ndescription: Use when the tree # note\n  more text\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "tab after comment": "---\nname: demo\ndescription: Use when the tree # c\tmore\nlicense: AGPL-3.0-only\n---\n",
            "flow mapping out of rule": "---\nname: demo\ndescription: Use when\nmetadata: {owner: someone}\nlicense: AGPL-3.0-only\n---\n",
            "flow across lines out of rule": "---\nname: demo\ndescription: Use when\nmetadata: {owner: someone,\n  role: z}\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_tab_indented_continuation_and_tab_after_quote_are_measured(self) -> None:
        bad = {
            "tab indented plain continuation": "---\nname: demo\ndescription: Use when the tree\n\tis dirty\nlicense: AGPL-3.0-only\n---\n",
            "tab between quote and comment": '---\nname: demo\ndescription: "Use when the tree."\t# c\nlicense: AGPL-3.0-only\n---\n',
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "space before comment after quote": '---\nname: demo\ndescription: "Use when the tree." # c\nlicense: AGPL-3.0-only\n---\n',
            "tab in quoted continuation": '---\nname: demo\ndescription: "Use when the tree\n\tis dirty."\nlicense: AGPL-3.0-only\n---\n',
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_top_level_line_without_colon_is_measured(self) -> None:
        bad = "---\nname: demo\ndescription: Use when\nstray text\nlicense: AGPL-3.0-only\n---\n"
        self.assertTrue(self._spec_failures({"demo": bad}))
        good = "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n...\n---\n"
        self.assertEqual([], self._spec_failures({"demo": good}))

    def test_tab_shapes_of_round_six(self) -> None:
        bad = {
            "tab in the gap before a comment": "---\nname: demo\ndescription: Use when the tree\t # c\nlicense: AGPL-3.0-only\n---\n",
            "tab after the closing quote": '---\nname: demo\ndescription: "Use when." \t# c\nlicense: AGPL-3.0-only\n---\n',
            "tab before the value": "---\nname: demo\ndescription:\tUse when\nlicense: AGPL-3.0-only\n---\n",
            "block scalar tab indent": "---\nname: demo\ndescription: >\n\tUse when the tree is dirty\nlicense: AGPL-3.0-only\n---\n",
            "block indicator tab": "---\nname: demo\ndescription: >\t\n  Use when the tree is dirty\nlicense: AGPL-3.0-only\n---\n",
            "flow tab comment": "---\nname: demo\ndescription: Use when\nmetadata: {a: b}\n\t# c\nlicense: AGPL-3.0-only\n---\n",
            "flow continuation space tab": "---\nname: demo\ndescription: Use when\nmetadata: {a: b,\n  \tc: d}\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "tab in the comment text": "---\nname: demo\ndescription: Use when the tree # note\ttab\nlicense: AGPL-3.0-only\n---\n",
            "tab in a quoted continuation": '---\nname: demo\ndescription: "Use when the tree\n\tis dirty."\nlicense: AGPL-3.0-only\n---\n',
            "block scalar with spaces indent": "---\nname: demo\ndescription: >\n  Use when the tree is dirty\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_round_seven_shapes(self) -> None:
        bad = {
            "tab in the key": "---\nname: demo\ndescription\t: Use when\nlicense: AGPL-3.0-only\n---\n",
            "tab-only line": "---\nname: demo\n\t\ndescription: Use when\nlicense: AGPL-3.0-only\n---\n",
            "quoted continuation trailing tab": '---\nname: demo\ndescription: "Use when\n  is dirty"\t\nlicense: AGPL-3.0-only\n---\n',
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "tab at the end of a comment": "---\nname: demo\ndescription: Use when the tree # c\t\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_round_eight_shapes(self) -> None:
        bad = {
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "block indicator with comment": "---\nname: demo\ndescription: > # note\n  Use when the tree is dirty\nlicense: AGPL-3.0-only\n---\n",
            "block explicit indent": "---\nname: demo\ndescription: |2\n  Use when: the tree is dirty\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)
        # A quoted key with a TAB or a colon is a valid YAML key: the scalar rule
        # must not report a TAB for it (the unknown-key rule may still name it).
        for key_line in ('"na\tme": x', '"desc: x": y'):
            text = f"---\nname: demo\ndescription: Use when\n{key_line}\nlicense: AGPL-3.0-only\n---\n"
            failures = self._spec_failures({"demo": text})
            self.assertFalse([item for item in failures if "TAB" in item or "tab" in item], (key_line, failures))

    def test_round_nine_shapes(self) -> None:
        bad = {
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "empty value then comment line then more": "---\nname: demo\ndescription: # c\n  Use when the tree is dirty\nlicense: AGPL-3.0-only\n---\n",
            "block first content line spaces then tab": "---\nname: demo\ndescription: >\n  \tUse when the tree is dirty\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_round_ten_shapes(self) -> None:
        bad = {
            "dots with tab comment": "---\nname: demo\ndescription: Use when\n...\t# c\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "block digit indent short tab": "---\nname: demo\ndescription: |2\n    Use when\n  \ttext\nlicense: AGPL-3.0-only\n---\n",
            "dots with comment": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n... # c\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_round_eleven_shapes(self) -> None:
        bad = {
            "spaces-tab-only line after empty value": "---\nname: demo\ndescription:\n  \t\ntitle: x\nlicense: AGPL-3.0-only\n---\n",
            "spaces-tab-only line at top": "---\nname: demo\n  \t\ndescription: Use when\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "quoted flow scalar with tab and hash": "---\nname: demo\ndescription: Use when\nmetadata: {a: \"x\t# y\"}\nlicense: AGPL-3.0-only\n---\n",
            "nested block tab value out of rule": "---\nname: demo\ndescription: Use when\nmetadata:\n  owner:\tx\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_round_thirteen_shapes(self) -> None:
        bad = {
            "content after dots": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n...\nmetadata: x\n---\n",
            "content after dots with comment": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n... # c\nmetadata: x\n---\n",
            "indented content after dots": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n...\n  x\n---\n",
            "empty key": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n: value\n---\n",
            "colon only": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n:\n---\n",
            "block indicator junk": "---\nname: demo\ndescription: > text\n  body\nlicense: AGPL-3.0-only\n---\n",
            "block indicator junk nospace": "---\nname: demo\ndescription: >text\n  body\nlicense: AGPL-3.0-only\n---\n",
            "block indicator chomp junk": "---\nname: demo\ndescription: >- x\n  body\nlicense: AGPL-3.0-only\n---\n",
        }
        for label, text in bad.items():
            self.assertTrue(self._spec_failures({"demo": text}), label)
        good = {
            "dots then blank and comment": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n...\n\n# c\n---\n",
            "dots twice": "---\nname: demo\ndescription: Use when\nlicense: AGPL-3.0-only\n...\n...\n---\n",
            "plain gt in the middle": "---\nname: demo\ndescription: Use when a > b\nlicense: AGPL-3.0-only\n---\n",
            "nested block colon out of rule": "---\nname: demo\ndescription: Use when\nmetadata:\n  owner: a: b\nlicense: AGPL-3.0-only\n---\n",
            "nested block unclosed quote out of rule": '---\nname: demo\ndescription: Use when\nmetadata:\n  owner: "x\nlicense: AGPL-3.0-only\n---\n',
        }
        for label, text in good.items():
            self.assertEqual([], self._spec_failures({"demo": text}), label)

    def test_declared_skill_total_is_compared_with_the_tree(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        good = "Total: 2 skills.\n"
        self.assertIsNone(checks._inventory_total_problem(good, 2))
        self.assertIn("declares 2", checks._inventory_total_problem(good, 3) or "")
        self.assertIn("no 'Total", checks._inventory_total_problem("# none\n", 2) or "")

    def test_unquoted_colon_in_scalar_fails_and_quoting_passes(self) -> None:
        failures = self._spec_failures({"demo": self._skill("demo", description="Use when the pipeline runs: digest import.")})
        self.assertTrue(any("colon before" in item for item in failures), failures)
        quoted = self._skill("demo", description='"Use when the pipeline runs: digest import."')
        self.assertEqual([], self._spec_failures({"demo": quoted}))
        failures = self._spec_failures({"demo": self._skill("demo", description="'Use when it's dirty.'")})
        self.assertTrue(any("single quote" in item for item in failures), failures)
        good_single = self._skill("demo", description="'Use when it is dirty.'")
        self.assertEqual([], self._spec_failures({"demo": good_single}))

    def test_colon_before_tab_and_wrapped_plain_scalar_fail(self) -> None:
        failures = self._spec_failures({"demo": self._skill("demo", description="Use when the pipeline runs:\tdigest import.")})
        self.assertTrue(any("TAB inside" in item for item in failures), failures)
        wrapped = "---\nname: demo\ndescription: Use when the tree is dirty and\n  the pipeline runs: digest import.\nlicense: AGPL-3.0-only\n---\n"
        failures = self._spec_failures({"demo": wrapped})
        self.assertTrue(any("colon before" in item for item in failures), failures)

    def test_quoted_scalar_with_trailing_comment_passes(self) -> None:
        text = '---\nname: demo\ndescription: "Use when the tree is dirty." # note\nlicense: AGPL-3.0-only\n---\n'
        self.assertEqual([], self._spec_failures({"demo": text}))

    def test_personal_path_fails_and_placeholder_passes(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "a.md").write_text("see /Users/" + "alice" + "/private/report.md\n", encoding="utf-8")
            report = Report()
            checks.check_personal_paths(report, root=root, paths=["docs/a.md"])
            self.assertEqual(1, len(report.failures.get("14", [])), report.failures)
            self.assertIn("alice", report.failures["14"][0])
            (root / "docs" / "a.md").write_text("see /Users/example/private/report.md\n", encoding="utf-8")
            report = Report()
            checks.check_personal_paths(report, root=root, paths=["docs/a.md"])
            self.assertEqual([], report.failures.get("14", []))
            (root / "docs" / "a.md").write_text("C:" + chr(92) + "Users" + chr(92) + "bob" + chr(92) + "tool.py\n", encoding="utf-8")
            report = Report()
            checks.check_personal_paths(report, root=root, paths=["docs/a.md"])
            self.assertEqual(1, len(report.failures.get("14", [])), report.failures)

    def test_recorded_red_run_is_a_named_exclusion(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "verify" / "red").mkdir(parents=True)
            (root / "verify" / "red" / "x.txt").write_text("C:" + chr(92) + "Users" + chr(92) + "alice" + chr(92) + "tmp" + chr(92) + "x.py\n", encoding="utf-8")
            report = Report()
            checks.check_personal_paths(report, root=root, paths=["verify/red/x.txt"])
            self.assertEqual([], report.failures.get("14", []))

    def test_bundle_import_resolution(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".claude" / "skills" / "demo" / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "__init__.py").write_text("", encoding="utf-8")
            (scripts / "utils.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
            (scripts / "run.py").write_text("from scripts.utils import helper\nimport json\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertEqual([], report.failures.get("15", []))
            (scripts / "run.py").write_text("from scripts.missing import helper\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertEqual(1, len(report.failures.get("15", [])), report.failures)
            self.assertIn("scripts.missing", report.failures["15"][0])

    def test_negated_trigger_with_any_connector_does_not_count(self) -> None:
        for phrase in ("Do not use on production.", "Never load for this tree.", "Avoid use when the tree is clean."):
            failures = self._spec_failures({"demo": self._skill("demo", description=phrase)})
            self.assertTrue(any("trigger phrase" in item for item in failures), (phrase, failures))

    def test_lowercase_and_doubled_backslash_personal_paths_are_caught(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            for text in ("c:/" + "users/" + "alice" + "/x.md\n", "C:" + chr(92) + chr(92) + "Users" + chr(92) + chr(92) + "alice\n"):
                (root / "docs" / "a.md").write_text(text, encoding="utf-8")
                report = Report()
                checks.check_personal_paths(report, root=root, paths=["docs/a.md"])
                self.assertEqual(1, len(report.failures.get("14", [])), (text, report.failures))

    def test_bundle_sibling_file_and_namespace_import(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / ".claude" / "skills" / "demo"
            (skill / "scripts").mkdir(parents=True)
            (skill / "scripts" / "utils.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
            (skill / "helper.py").write_text("x = 1\n", encoding="utf-8")
            (skill / "run.py").write_text("from helper import x\nfrom scripts import utils\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertEqual([], report.failures.get("15", []), report.failures)
            (skill / "run.py").write_text("from helper.missing import nothing\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertEqual(1, len(report.failures.get("15", [])), report.failures)
            (skill / "scripts" / "inner.py").write_text("from ..outside import thing\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertTrue(any("relative import" in item for item in report.failures.get("15", [])), report.failures)

    def test_bundle_relative_import_must_resolve_and_stay_inside(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import Report  # noqa: E402
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / ".claude" / "skills" / "demo"
            (skill / "scripts").mkdir(parents=True)
            (skill / "scripts" / "utils.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
            (skill / "scripts" / "inner.py").write_text("from . import utils\nfrom scripts import *\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertEqual([], report.failures.get("15", []), report.failures)
            (skill / "scripts" / "inner.py").write_text("from . import missing\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertEqual(1, len(report.failures.get("15", [])), report.failures)
            # an escape to an existing directory above the skill is caught by the inside guard
            (skill / "scripts" / "inner.py").write_text("from ... import thing\n", encoding="utf-8")
            report = Report()
            checks.check_skill_bundle_imports(report, root=root)
            self.assertTrue(any("leaves the skill bundle" in item for item in report.failures.get("15", [])), report.failures)

    def test_anchor_line_range(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import tracked_files  # noqa: E402
        index = set(tracked_files() or [])
        self.assertIn("tests/cc/checks.py", index)
        self.assertIsNone(checks._anchor_problem("tests/cc/checks.py:1", index))
        self.assertIsNotNone(checks._anchor_problem("tests/cc/checks.py:999999", index))
        self.assertIsNotNone(checks._anchor_problem("tests/cc/nosuch.py:12", index))

    def test_symbol_reference_resolves_in_module_ast(self) -> None:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from tests.cc.base import tracked_files  # noqa: E402
        index = set(tracked_files() or [])
        self.assertIsNone(checks._symbol_problem("risk_engine.governance_check", index))
        self.assertIsNone(checks._symbol_problem("tests.cc.checks.check_file_references", index))
        self.assertIsNotNone(checks._symbol_problem("tests.cc.checks.no_such_symbol", index))
        self.assertIsNone(checks._symbol_problem("unittest.main", index))


if __name__ == "__main__":
    unittest.main()
