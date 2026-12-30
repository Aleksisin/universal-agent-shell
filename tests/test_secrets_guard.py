#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit cells for .claude/hooks/secrets_guard.py, negative controls included.

Runnable as ``python tests/test_secrets_guard.py`` and via ``python -m unittest``.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "secrets_guard.py"


def load_hook():
    spec = importlib.util.spec_from_file_location("secrets_guard_under_test", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_hook(payload: dict | None, text: str | None = None, env_extra: dict | None = None):
    data = text.encode("utf-8") if text is not None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    env = dict(os.environ)
    env.pop("PYTHONUTF8", None)
    env.pop("PYTHONIOENCODING", None)
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, str(HOOK)], input=data, capture_output=True, env=env, timeout=60
    )


class GuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guard = load_hook()

    # --- arguments_for -----------------------------------------------------

    def test_bash_collects_command(self):
        self.assertEqual(
            self.guard.arguments_for("Bash", {"command": "ls -la"}),
            ["ls -la"],
        )

    def test_grep_path_union(self):
        values = self.guard.arguments_for(
            "Grep", {"path": ".claude", "pattern": "settings.local.json"}
        )
        self.assertIn(".claude/settings.local.json", values)
        self.assertIsNotNone(self.guard.decide(values))

    def test_glob_union_catches_protected_directory(self):
        values = self.guard.arguments_for("Glob", {"path": "secrets", "pattern": "*.json"})
        self.assertTrue(any("secrets/" in value for value in values))
        self.assertIsNotNone(self.guard.decide(values))

    def test_unknown_tool_has_no_arguments(self):
        self.assertEqual(self.guard.arguments_for("Read", {"file_path": ".env"}), [])

    # --- decide ------------------------------------------------------------

    def test_clean_command_passes(self):
        self.assertIsNone(self.guard.decide(["ls -la", "git status"]))

    def test_protected_name_blocked(self):
        self.assertIsNotNone(self.guard.decide(["cat .env"]))

    def test_case_insensitive(self):
        # Windows resolves a path in another case to the same bytes.
        self.assertIsNotNone(self.guard.decide(["cat .ENV"]))
        self.assertIsNotNone(self.guard.decide(["Get-Content C:\\PROJECT\\Secrets\\x"]))

    def test_directory_name_without_separator(self):
        # "secrets/" is also addressed as a whole segment without the slash,
        # but "secretsx" is a different name and passes.
        self.assertIsNotNone(self.guard.decide(["rm -rf secrets"]))
        self.assertIsNone(self.guard.decide(["cat secretsx.txt"]))

    def test_substring_semantics_documented_false_positive(self):
        # Declared limit of substring matching: ".env" is inside "os.environ".
        self.assertIsNotNone(self.guard.decide(["python -c 'import os; print(os.environ)'"]))

    # --- guard-config ------------------------------------------------------

    def test_guard_config_override(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / ".claude" / "guard-config.json"
            config.parent.mkdir(parents=True)
            config.write_text(json.dumps({"protected": ["custom.secret"]}), encoding="utf-8")
            names = self.guard.load_protected(Path(directory))
            self.assertEqual(names, ["custom.secret"])
            self.assertIsNotNone(self.guard.decide(["cat custom.secret"], names))
            # the override replaces the fallback list
            self.assertIsNone(self.guard.decide(["cat .env"], names))

    def test_missing_config_falls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(
                self.guard.load_protected(Path(directory)),
                list(self.guard.FALLBACK_PROTECTED),
            )

    def test_malformed_config_refuses(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / ".claude" / "guard-config.json"
            config.parent.mkdir(parents=True)
            config.write_text("{not json", encoding="utf-8")
            with self.assertRaises(self.guard.GuardConfigError):
                self.guard.load_protected(Path(directory))
            config.write_text(json.dumps({"protected": []}), encoding="utf-8")
            with self.assertRaises(self.guard.GuardConfigError):
                self.guard.load_protected(Path(directory))

    # --- process-level cells ----------------------------------------------

    def test_exit_code_two_and_reason(self):
        proc = run_hook({"tool_name": "Bash", "tool_input": {"command": "cat .env"}})
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn(b".env", proc.stderr)

    def test_empty_and_broken_payload_pass(self):
        self.assertEqual(run_hook(None, text="").returncode, 0)
        self.assertEqual(run_hook(None, text="not json").returncode, 0)
        self.assertEqual(run_hook({"tool_name": "Bash"}).returncode, 0)

    def test_encoding_independence(self):
        # The payload is UTF-8 while the process locale is declared cp1251:
        # the guard must still decide the same way.
        payload = {"tool_name": "Bash", "tool_input": {"command": "cat .env # comment"}}
        proc = run_hook(payload, env_extra={"PYTHONIOENCODING": "cp1251"})
        self.assertEqual(proc.returncode, 2, proc.stderr)
        clean = {"tool_name": "Bash", "tool_input": {"command": "echo café"}}
        self.assertEqual(run_hook(clean, env_extra={"PYTHONIOENCODING": "cp1251"}).returncode, 0)


class GuardValueAxisTest(unittest.TestCase):
    """Credential VALUE axis: the variable name is named, the value is not printed."""

    SECRET = "sk-live-0123456789abcdef"

    def test_credential_value_in_argument_is_denied_and_not_printed(self):
        proc = run_hook({"tool_name": "Bash", "tool_input": {"command": f"curl -H 'Bearer {self.SECRET}' https://x"}},
                        env_extra={"DEMO_API_TOKEN": self.SECRET})
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn(b"DEMO_API_TOKEN", proc.stderr)
        self.assertNotIn(self.SECRET.encode(), proc.stderr)
        self.assertNotIn(self.SECRET.encode(), proc.stdout)

    def test_clean_command_passes_with_credential_set(self):
        proc = run_hook({"tool_name": "Bash", "tool_input": {"command": "git status"}},
                        env_extra={"DEMO_API_TOKEN": self.SECRET})
        self.assertEqual(proc.returncode, 0)

    def test_short_path_and_placeholder_values_are_out_of_scope(self):
        for name, value in (("SHORT_TOKEN", "abc"), ("PATH_KEY", "C:/some/path/x"),
                            ("REF_SECRET", "${DEMO_TOKEN}")):
            with self.subTest(name=name):
                proc = run_hook({"tool_name": "Bash", "tool_input": {"command": f"echo {value}"}},
                                env_extra={name: value})
                self.assertEqual(proc.returncode, 0, (name, proc.stderr))

    def test_non_credential_name_is_not_matched(self):
        value = "plain-text-value-0123456789"
        proc = run_hook({"tool_name": "Bash", "tool_input": {"command": f"echo {value}"}},
                        env_extra={"DEMO_VALUE": value})
        self.assertEqual(proc.returncode, 0)

    def test_audit_mode_records_and_passes(self):
        """Non-vacuous: the appended line is counted and its marker is unique.

        The earlier form compared the log size with itself (>= before) and
        searched the whole accumulated log for ".env", so a broken
        record_audit left it green (measured by both review passes).
        """
        root = HOOK.parents[2]
        log = root / ".governance" / "guard-audit.log"
        before_lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        proc = run_hook({"tool_name": "Bash", "tool_input": {"command": "cat .env"}},
                        env_extra={"SHELL_GUARD_MODE": "audit"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr.strip(), b"")
        after_lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        self.assertEqual(len(after_lines), len(before_lines) + 1)
        added = json.loads(after_lines[-1])
        self.assertEqual("secrets_guard", added.get("hook"))
        self.assertIn(".env", added.get("reason", ""))

    def test_unknown_mode_value_stays_enforcing(self):
        proc = run_hook({"tool_name": "Bash", "tool_input": {"command": "cat .env"}},
                        env_extra={"SHELL_GUARD_MODE": "auditt"})
        self.assertEqual(proc.returncode, 2)


class ValueAxisPrecisionCellTest(unittest.TestCase):
    """The digit+letter and whole-token rules have cells (review pass B2:
    reverting either kept every suite green)."""

    def test_word_like_and_host_port_values_are_excluded(self):
        cases = (("AUTH_MODE", "production", "git log --author=production"),
                 ("API_KEY", "localhost:8000", "curl http://localhost:8000/health"),
                 ("SHORT_KEY", "abc123", "echo abc123"))
        for name, value, command in cases:
            with self.subTest(name=name):
                proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}},
                                env_extra={name: value})
                self.assertEqual(0, proc.returncode, proc.stderr)

    def test_whole_token_only(self):
        secret = "sk-live-0123456789abcdef"
        embedded = run_hook({"tool_name": "Bash", "tool_input": {"command": f"echo x{secret}x"}},
                            env_extra={"DEMO_API_TOKEN": secret})
        self.assertEqual(0, embedded.returncode, embedded.stderr)
        exact = run_hook({"tool_name": "Bash", "tool_input": {"command": f"echo {secret}"}},
                         env_extra={"DEMO_API_TOKEN": secret})
        self.assertEqual(2, exact.returncode)


class GovernanceHookModeTest(unittest.TestCase):
    """governance_pretooluse.py carries the same SHELL_GUARD_MODE lever.

    Both review passes noted the hook's audit path had no cell: a mutant
    returning 0 without a record left every suite green.
    """

    HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "governance_pretooluse.py"

    def _run(self, payload: dict, extra: dict) -> subprocess.CompletedProcess:
        env = dict(os.environ, **extra)
        return subprocess.run(
            [sys.executable, str(self.HOOK)], input=json.dumps(payload).encode(),
            capture_output=True, cwd=str(self.HOOK.parents[2]), env=env, check=False,
        )

    def test_audit_mode_appends_one_line_and_passes(self):
        root = self.HOOK.parents[2]
        log = root / ".governance" / "guard-audit.log"
        before = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        payload = {"tool_name": "Write", "tool_input": {"file_path": "risk_engine/probe_control_plane.py"}}
        proc = self._run(payload, {"SHELL_GUARD_MODE": "audit"})
        self.assertEqual(0, proc.returncode, proc.stderr)
        after = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        self.assertEqual(len(after), len(before) + 1)
        entry = json.loads(after[-1])
        self.assertEqual("governance_pretooluse", entry.get("hook"))
        self.assertIn("risk_engine/probe_control_plane.py", entry.get("reason", ""))

    def test_enforcing_mode_refuses_control_plane_write(self):
        payload = {"tool_name": "Write", "tool_input": {"file_path": "risk_engine/probe_control_plane.py"}}
        proc = self._run(payload, {})
        self.assertEqual(2, proc.returncode)
        self.assertIn(b"control-plane", proc.stderr)

    def test_unknown_mode_value_stays_enforcing(self):
        payload = {"tool_name": "Write", "tool_input": {"file_path": "risk_engine/probe_control_plane.py"}}
        proc = self._run(payload, {"SHELL_GUARD_MODE": "simulat"})
        self.assertEqual(2, proc.returncode)


if __name__ == "__main__":
    unittest.main(verbosity=2)
