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
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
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


class ArchitectureDiagramSyncTest(unittest.TestCase):
    """The structure map is hand-written text; its numbers must match the tree.

    Checks 2, 10 and 12 read *.md only, so the html page sits outside the
    consistency contour; this cell is that contour for the page's numbers.
    """

    PAGE = ROOT / "docs" / "guides" / "diagrams" / "shell-architecture.html"
    STATIC = ROOT / "docs" / "guides" / "diagrams" / "shell-architecture.svg"
    README = ROOT / "README.md"
    CLICK_HINT = "click a zone for its detail table · on divergence the tree is correct, this map is a projection"
    STATIC_HINT = (
        "interactive detail tables live in docs/guides/diagrams/shell-architecture.html"
        " · on divergence the tree is correct, this map is a projection"
    )
    WORDS = {
        1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
        7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve",
        13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen",
        17: "seventeen", 18: "eighteen", 19: "nineteen", 20: "twenty",
    }

    @staticmethod
    def _read(rel: str) -> str:
        return (ROOT / rel).read_text(encoding="utf-8")

    @classmethod
    def _payload(cls) -> dict:
        block = re.search(r'<script id="shell-map-data" type="application/json">(.*?)</script>',
                          cls.PAGE.read_text(encoding="utf-8"), re.S)
        if block is None:
            raise AssertionError("script#shell-map-data is missing from the page")
        return json.loads(block.group(1))

    @classmethod
    def _zones(cls) -> list[str]:
        return re.findall(r'<g class="zone" data-zone="([^"]+)"', cls.PAGE.read_text(encoding="utf-8"))

    @classmethod
    def _measure(cls) -> dict:
        sys.path.insert(0, str(ROOT))
        from tests.cc import checks  # noqa: E402
        from risk_engine import risk_common  # noqa: E402

        settings = json.loads(cls._read(".claude/settings.json"))
        invariants = json.loads(cls._read("policy/invariants.json"))
        schema = json.loads(cls._read("policy/review-artifact.schema.json"))
        budget = json.loads(cls._read("tests/validation-budget.json"))
        patterns = json.loads(cls._read("tests/skill_risk_patterns.json"))
        guard = json.loads(cls._read(".claude/guard-config.json"))
        mirrors = json.loads(cls._read("docs/handoff/mirrors.json"))
        rulebook = cls._read("AGENTS.md").splitlines()
        severities = [item["severity"] for item in invariants["invariants"]]
        skill_dirs = [
            d for d in (ROOT / ".claude" / "skills").iterdir()
            if d.is_dir() and not d.name.startswith(".") and d.name != "__pycache__"
        ]
        skill_files = [
            path for path in (ROOT / ".claude" / "skills").rglob("*")
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
        ]
        agents = [p.read_text(encoding="utf-8") for p in sorted((ROOT / ".claude" / "agents").glob("*.md"))]
        bash_roles = sum(
            1 for text in agents
            if "tools:" in text and "Bash" in text.split("tools:", 1)[1].splitlines()[0]
        )
        adr_numbers = sorted(
            int(match.group(1))
            for match in (re.match(r"ADR-(\d+)", p.name) for p in (ROOT / "docs" / "decisions").glob("ADR-*.md"))
            if match and int(match.group(1)) > 0
        )
        hooks = []
        for event, arr in settings.get("hooks", {}).items():
            for item in arr:
                for hook in item.get("hooks", []):
                    name = re.search(r"hooks/([\w.]+)\.py", hook.get("command", ""))
                    hooks.append((event, item.get("matcher") or "", hook.get("timeout"), name.group(1) + ".py" if name else ""))
        rule_numbers = [
            int(number) for number in re.findall(r"^\*\*R(\d+) —", cls._read("docs/guides/coding-standards.md"), re.M)
        ]
        return {
            "version": cls._read("VERSION").strip(),
            "rulebook_lines": len(rulebook),
            "rulebook_sections": sum(1 for line in rulebook if line.startswith("## ")),
            "roles": len(agents),
            "bash_roles": bash_roles,
            "read_only_roles": len(agents) - bash_roles,
            "codex_agents": len(list((ROOT / ".codex" / "agents").glob("*.toml"))),
            "commands": len(list((ROOT / ".claude" / "commands").glob("*.md"))),
            "rules": len(list((ROOT / ".claude" / "rules").glob("*.md"))),
            "hooks": len(hooks),
            "hooks_rows": hooks,
            "hook_files": len(list((ROOT / ".claude" / "hooks").glob("*.py"))),
            "skills": len(skill_dirs),
            "skill_files": len(skill_files),
            "agent_memory": len(list((ROOT / ".claude" / "agent-memory").glob("*/MEMORY.md"))),
            "scripts": len(list((ROOT / "scripts").glob("*.py"))),
            "checks": len(checks.CHECKS),
            "ritual_steps": len(re.findall(r"results\.append\(_run\(", cls._read("tests/precommit.py"))),
            "githooks": len([p for p in (ROOT / ".githooks").iterdir() if p.is_file()]),
            "gate_stages": len(re.findall(r'\("[a-z_]+", stage_[a-z_]+\)', cls._read("tests/acceptance_gate.py"))),
            "invariants": len(invariants["invariants"]),
            "critical": severities.count("CRITICAL"),
            "high_risk": severities.count("HIGH_RISK"),
            "medium": severities.count("MEDIUM"),
            "control_plane": len(invariants["control_plane"]),
            "risk_modules": len(list((ROOT / "risk_engine").glob("*.py"))),
            "artifact_fields": len(schema["required"]),
            "adrs": len(list((ROOT / "docs" / "decisions").glob("*.md"))),
            "adr_lo": min(adr_numbers),
            "adr_hi": max(adr_numbers),
            "guides": len(list((ROOT / "docs" / "guides").glob("*.md"))),
            "reports": len(list((ROOT / "reports").glob("*"))),
            "templates": len([
                p for p in (ROOT / "templates").rglob("*")
                if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
            ]),
            "feature_templates": len(list((ROOT / "templates" / "feature").glob("*.md"))),
            "red_files": len(list((ROOT / "verify" / "red").glob("*"))),
            "ledger_rows": max(0, len([line for line in cls._read("verify/ledger.tsv").splitlines() if line.strip()]) - 1),
            "risk_patterns": len(patterns["patterns"]),
            "risk_classes": len({item["class"] for item in patterns["patterns"]}),
            "budget_max_warnings": budget["maxWarnings"],
            "perm_deny": len(settings["permissions"]["deny"]),
            "perm_ask": len(settings["permissions"]["ask"]),
            "perm_allow": len(settings["permissions"]["allow"]),
            "protected": len(guard["protected"]),
            "verdict_roles": len(guard["verdict_roles"]),
            "reviews_required": "/".join(str(risk_common.REQUIRED_REVIEWS[cls_name]) for cls_name in risk_common.RISK_ORDER),
            "critical_reviews": risk_common.REQUIRED_REVIEWS["CRITICAL"],
            "medium_reviews": risk_common.REQUIRED_REVIEWS["MEDIUM"],
            "large_diff": risk_common.LARGE_DIFF_LINES,
            "state_limit": int(re.search(r"len\(lines\) > (\d+)", cls._read("tests/cc/checks.py")).group(1)),
            "mirror_pairs": len(mirrors.get("pairs", [])),
            "codex_doc_max": int(re.search(r"project_doc_max_bytes\s*=\s*(\d+)", cls._read(".codex/config.toml")).group(1)),
            "rules_count": len(rule_numbers),
            "rules_max": max(rule_numbers),
            "repeat_limit": int(re.search(r"STOP_REPEAT_LIMIT = (\d+)", cls._read(".hermes-plugin/__init__.py")).group(1)),
        }

    def test_page_numbers_match_the_tree(self) -> None:
        text = self.PAGE.read_text(encoding="utf-8")
        m = self._measure()
        w = self.WORDS
        expected = [
            ("version", f"VERSION {m['version']}"),
            ("plugin version", f"version {m['version']}"),
            ("rulebook", f"AGENTS.md — {m['rulebook_lines']} lines, {m['rulebook_sections']} sections"),
            ("rulebook detail", f"{m['rulebook_lines']} lines in {m['rulebook_sections']} sections"),
            ("codex doc cap", f"project_doc_max_bytes = {m['codex_doc_max']}"),
            ("working rules", f"{m['rules_count']} working rules R1..R{m['rules_max']}"),
            ("permissions", f"permissions: deny {m['perm_deny']} · ask {m['perm_ask']} · allow {m['perm_allow']}"),
            ("permissions detail", f"deny {m['perm_deny']}, ask {m['perm_ask']}, allow {m['perm_allow']}"),
            ("hook registrations", f"{m['hooks']} hook registrations"),
            ("hook registrations detail", f"{w[m['hooks']]} hook registrations"),
            ("claude dirs", f"agents/ {m['roles']} roles · commands/ {m['commands']} · rules/ {m['rules']}"),
            ("hooks files", f"hooks/ {m['hook_files']} lifecycle hooks"),
            ("hooks detail", f"{m['hooks']} lifecycle hooks"),
            ("skills", f"skills/ {m['skills']} skills ({m['skill_files']} tracked files)"),
            ("skills detail", f"{m['skills']} canonical skills in {m['skill_files']} tracked files"),
            ("skills tools", f"skills — {m['skills']} canonical skills, {m['skill_files']} tracked files"),
            ("skills total", f"Total: {m['skills']} skills"),
            ("agent-memory", f"agent-memory/ {m['agent_memory']} role memories"),
            ("agent-memory detail", f"memory for {m['agent_memory']} roles"),
            ("agent-memory title", f"agent-memory · {m['agent_memory']} roles"),
            ("agent-memory rule", f"MEMORY.md for {m['agent_memory']} roles"),
            ("guard-config", f"guard-config: protected {m['protected']} · verdict_roles {m['verdict_roles']}"),
            ("codex agents", f"{m['codex_agents']} TOML derivatives of the Claude roles"),
            ("roles caption", f"ROLES · {m['roles']} carriers in .claude/agents/ (+ {m['codex_agents']} TOML derivatives)"),
            ("roles title", f"{m['roles']} roles · rights by class"),
            ("role carriers", f"{m['roles']} role carriers"),
            ("read-only roles", f"Read-only, {m['read_only_roles']}"),
            ("bash roles", f"With Bash, {m['bash_roles']}"),
            ("operator prompts", f"{m['commands']} operator prompts"),
            ("path-scoped rules", f"{m['rules']} path-scoped rules"),
            ("checks", f"{m['checks']} checks over tracked text"),
            ("checks title", f"consistency · {m['checks']} checks"),
            ("checks detail", f"{m['checks']} checks over the text of tracked files"),
            ("checks numbering", f"numbers 1..{m['checks']} are a closed list"),
            ("checks tail", f"checks {m['checks'] - 2}-{m['checks']}: "),
            ("ritual", f"tests/precommit.py — {m['ritual_steps']} named steps"),
            ("ritual detail", f"{m['ritual_steps']} named steps:"),
            ("githooks", f".githooks/ {m['githooks']} hooks call it"),
            ("githooks detail", f"{m['githooks']} hooks (pre-commit, pre-merge-commit, prepare-commit-msg)"),
            ("gate", f"tests/acceptance_gate.py — {m['gate_stages']} stages"),
            ("gate title", f"acceptance gate · {m['gate_stages']} stages"),
            ("gate detail", f"{m['gate_stages']} stages ending in one verdict"),
            ("invariants", f"policy/invariants.json — {m['invariants']} invariants"),
            ("invariants title", f"policy/ + risk_engine/ · {m['invariants']} invariants"),
            ("invariants detail", f"{m['invariants']} invariants: RULEBOOK_MARKER"),
            ("critical count", f"CRITICAL {m['critical']}:"),
            ("high-risk count", f"HIGH_RISK {m['high_risk']}:"),
            ("medium count", f"MEDIUM {m['medium']}:"),
            ("control plane", f"control plane: {m['control_plane']} paths"),
            ("control plane detail", f"{m['control_plane']} paths (risk_engine/**"),
            ("risk_engine", f"risk_engine/: {m['risk_modules']} files"),
            ("risk_engine detail", f"{m['risk_modules']} files: risk_common"),
            ("artifact fields", f"review artifact: {m['artifact_fields']} required fields"),
            ("artifact fields detail", f"{m['artifact_fields']} required fields,"),
            ("reviews required", f"REVIEWS_REQUIRED {m['reviews_required']} for TRIVIAL..CRITICAL"),
            ("critical reviews", f"CRITICAL needs {m['critical_reviews']} reviews"),
            ("other two reviews", f"the other two {m['medium_reviews']}"),
            ("large diff", f"a diff over {m['large_diff']} lines"),
            ("state limit", f"&lt;= {m['state_limit']} lines"),
            ("state limit detail", f"under {m['state_limit']} lines"),
            ("mirror pairs", f"mirrors.json ({m['mirror_pairs']} pairs)"),
            ("mirror pairs detail", f"{m['mirror_pairs']} pairs declared"),
            ("adrs", f"docs/decisions/ — {m['adrs']} ADR files"),
            ("adr numbering", f"template + {m['adr_lo']:04d}..{m['adr_hi']:04d}"),
            ("adr detail", f"{m['adrs']} ADR files"),
            ("guides", f"docs/guides/ — {m['guides']} markdown files"),
            ("guides detail", f"check 10 requires the {m['guides'] - 1} guides to be named"),
            ("guides detail count", f"{m['guides']} markdown files including README.md"),
            ("reports", f"reports/ is at the repository root ({m['reports']} files"),
            ("reports detail", f"{m['reports']} files: task"),
            ("scripts", f"scripts/ — {m['scripts']} tools"),
            ("scripts detail", f"{m['scripts']} tools: adopt_shell"),
            ("templates", f"templates/ — {m['templates']} tracked files"),
            ("feature templates", f"{m['feature_templates']} feature templates"),
            ("templates detail", f"{m['templates']} tracked files: {m['feature_templates']} feature templates"),
            ("ledger", f"ledger.tsv {m['ledger_rows']} proven rows + {m['red_files']} recorded failing runs"),
            ("ledger detail", f"ledger.tsv with {m['ledger_rows']} proven rows"),
            ("red files", f"verify/red/ ({m['red_files']} files)"),
            ("budget", f"maxWarnings {m['budget_max_warnings']}"),
            ("risk patterns", f"{m['risk_patterns']} in {m['risk_classes']} classes"),
            ("risk patterns detail", f"{m['risk_patterns']} risky documentation patterns in {m['risk_classes']} classes"),
            ("repeat limit", f"after {m['repeat_limit']} identical calls"),
        ]
        details = self._payload()["details"]
        hook_cells = {name: cell for name, cell in details["hooks"][1]}
        problems = []
        for event, matcher, timeout, script in m["hooks_rows"]:
            expected.append(("hook box", f"{event} {matcher} · {timeout} s" if matcher else f"{event} · {timeout} s"))
            cell = hook_cells.get(script, "")
            if event not in cell or (matcher and matcher not in cell) or f"{timeout} s" not in cell:
                problems.append(f"hook detail {script}: {cell[:80]!r}")
        missing = [f"{label}: {needle!r}" for label, needle in expected if needle not in text]
        self.assertEqual([], missing + problems)

    def test_static_svg_text_matches_the_page(self) -> None:
        page = re.findall(r"<text[^>]*>([^<]*)</text>", self.PAGE.read_text(encoding="utf-8"))
        static = re.findall(r"<text[^>]*>([^<]*)</text>", self.STATIC.read_text(encoding="utf-8"))
        self.assertEqual(len(page), len(static))
        self.assertEqual({self.CLICK_HINT}, set(page) - set(static))
        self.assertEqual({self.STATIC_HINT}, set(static) - set(page))
        svg = self.STATIC.read_text(encoding="utf-8")
        self.assertTrue(svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"'), svg[:80])
        self.assertTrue(svg.rstrip().endswith("</svg>"))
        self.assertNotIn("onclick=", svg)

    def test_every_zone_has_a_detail_table(self) -> None:
        zones = self._zones()
        details = self._payload()["details"]
        self.assertTrue(zones)
        self.assertEqual(set(), set(zones) - set(details))
        self.assertEqual(0, len(set(details) - set(zones)))

    def test_readme_diagram_claims_match_the_page(self) -> None:
        readme = self.README.read_text(encoding="utf-8")
        self.assertIn("docs/guides/diagrams/shell-architecture.svg", readme)
        self.assertIn(f"{self.WORDS[len(self._zones())]} clickable zones", readme)
        self.assertIn(f"{self.WORDS[len(self._payload()['details'])]} detail tables", readme)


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
            (root / "verify" / "red" / "x.txt").write_text("C:" + chr(92) + "Users" + chr(92) + "shogu" + chr(92) + "tmp" + chr(92) + "x.py\n", encoding="utf-8")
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
