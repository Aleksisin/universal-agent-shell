#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Secrets guard: PreToolUse hook for Bash|Grep|Glob.

Reads the hook payload from stdin (JSON: ``{tool_name, tool_input}``), collects
the text arguments of the call and blocks the call when an argument names a
protected file: exit code 2, reason on stderr.

Protected names come from ``.claude/guard-config.json`` relative to the
repository root. If that file is missing the built-in fallback list is used;
if it exists but is unreadable or malformed the guard refuses the call
(exit 2) instead of silently narrowing the list.

Matching is case-insensitive substring matching on the argument text. That is
deliberate and has a declared limit: indirect access (a variable, a joined
name, an encoded copy) is not caught, and a protected name embedded in a
longer word is caught too (``os.environ`` contains ``.env``). The guard is a
protection against accidents; the rules in AGENTS.md are the real boundary.

A second axis matches VALUES, not names: an environment variable whose name
carries a credential word (TOKEN, SECRET, SECRETS, KEY, KEYS, PASSWORD,
PASSWD, PWD, CRED, CREDS, CREDENTIAL, CREDENTIALS, AUTH, PAT - after splitting
the name on any non-alphanumeric character) and whose value looks like a
secret (8+ characters, at least one digit and one letter, no path separator,
no ``${`` placeholder, not a ``host:port`` form) is refused when an argument of
a Bash, Grep or Glob call contains that value as a WHOLE token. The refusal
names the VARIABLE, never the value. Values shorter than 8 characters,
word-like values without a digit, path-like values, placeholders and
``host:port`` values are out of scope on purpose; a value that is merely a
prefix or suffix of a longer token does not match. A hex-looking value that
carries digits still refuses (it has both a digit and a letter).

Mode lever: ``SHELL_GUARD_MODE=audit`` (also ``simulate``) writes what would
have been refused to ``.governance/guard-audit.log`` (gitignored) and lets the
call pass; an unset, empty or unknown value enforces. Fail-closed direction is
enforcement, so a typo cannot weaken the guard.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

FALLBACK_PROTECTED = (
    ".env",
    ".claude/settings.local.json",
    ".session",
    "secrets/",
    "credentials",
)

CONFIG_RELATIVE = Path(".claude") / "guard-config.json"

REASON = (
    "Secrets guard: the call names protected file \"{name}\". Reading, copying "
    "or searching files with secrets is forbidden (AGENTS.md, permissions section)."
)

REASON_VALUE = (
    "Secrets guard: the call text contains the value of environment variable "
    "\"{name}\" (value redacted as ***). A credential value must not appear in "
    "an argument (AGENTS.md, permissions section)."
)

CREDENTIAL_SEGMENTS = frozenset({
    "TOKEN", "SECRET", "SECRETS", "KEY", "KEYS", "PASSWORD", "PASSWD",
    "PWD", "CRED", "CREDS", "CREDENTIAL", "CREDENTIALS", "AUTH", "PAT",
})

MODE_ENV = "SHELL_GUARD_MODE"
MODE_DEFAULT = "enforce"
AUDIT_LOG = Path(".governance") / "guard-audit.log"


def repo_root() -> Path:
    """Repository root from this file's location: .claude/hooks/<file>."""
    return Path(__file__).resolve().parents[2]


class GuardConfigError(RuntimeError):
    """The guard config exists but cannot be used: fail closed."""


def load_protected(root: Path | None = None) -> list[str]:
    """Protected names from the guard config, or the fallback list.

    A missing config means "the project did not override the list": the
    built-in fallback applies. An existing but unreadable or malformed config
    raises GuardConfigError and the caller refuses the call.
    """
    base = repo_root() if root is None else Path(root)
    path = base / CONFIG_RELATIVE
    if not path.exists():
        return list(FALLBACK_PROTECTED)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise GuardConfigError(f"guard config {CONFIG_RELATIVE} is unreadable or invalid: {error}")
    names = data.get("protected") if isinstance(data, dict) else None
    if not isinstance(names, list):
        raise GuardConfigError(f"guard config {CONFIG_RELATIVE}: 'protected' must be a list")
    cleaned = [name for name in names if isinstance(name, str) and name.strip()]
    if not cleaned:
        raise GuardConfigError(f"guard config {CONFIG_RELATIVE}: 'protected' must be non-empty")
    return cleaned


def arguments_for(tool_name: str, tool_input: dict) -> list[str]:
    """Text arguments of the call in which protected names are searched."""
    if tool_name == "Bash":
        return [str(tool_input.get("command", ""))]
    if tool_name in ("Grep", "Glob"):
        values = [
            str(tool_input.get("path", "")),
            str(tool_input.get("pattern", "")),
            str(tool_input.get("glob", "")),
            str(tool_input.get("include", "")),
        ]
        # A secret name can be split across "directory + pattern/glob" fields;
        # neither field alone contains it. Synthesize the joined address with
        # the separators a file system accepts.
        raw_path = str(tool_input.get("path", "")).replace("\\", "/").rstrip("/")
        if raw_path:
            for key in ("pattern", "glob", "include"):
                part = str(tool_input.get(key, "")).lstrip("/").lstrip("\\")
                if part:
                    values.append(f"{raw_path}/{part}")
        return values
    return []


def decide(values: list[str], protected: list[str] | None = None) -> str | None:
    """Return the refusal reason, or None when the call may pass.

    Both sides are folded to lower case and to forward slashes: Windows
    accepts either separator for the same file, so ``secrets\\x`` and
    ``secrets/x`` must be the same address.
    """
    if protected is None:
        try:
            names = load_protected()
        except GuardConfigError as error:
            return f"Secrets guard: {error}. Refusing the call until the config is fixed."
    else:
        names = list(protected)
    folded = [value.replace("\\", "/").casefold() for value in values]
    for name in names:
        token = name.replace("\\", "/").casefold()
        bare = token.rstrip("/")
        for value in folded:
            if token in value:
                return REASON.format(name=name)
            # A directory name ("secrets/") is also addressed without the
            # trailing separator ("rm -rf secrets"), but only as a whole
            # path segment: "secretsx" is a different name.
            if bare != token and re.search(
                r"(?<![\w.-])" + re.escape(bare) + r"(?![\w.-])", value
            ):
                return REASON.format(name=name)
    return None


def credential_segments(name: str) -> list[str]:
    """Upper-case words of an environment variable name, split on _ and -."""
    return [part for part in re.split(r"[^A-Za-z0-9]+", name.upper()) if part]


def is_credential_name(name: str) -> bool:
    """True when a word segment of the variable name is a credential word."""
    return any(segment in CREDENTIAL_SEGMENTS for segment in credential_segments(name))


_HOST_PORT_RE = re.compile(r"^[\w.-]+:\d+$")


def looks_like_secret(value: str) -> bool:
    """A value worth matching: 8+ chars, a digit and a letter, not a path,
    not a placeholder, not a host:port form.

    A word-like value (``production``) is out of scope: measured false refusal
    on ``git log --author=production``. A hex-looking value that carries
    digits (a letter AND a digit) still refuses.
    """
    if len(value) < 8:
        return False
    if value.strip() != value:
        return False
    if "${" in value or value.startswith("$"):
        return False
    if "/" in value or "\\" in value:
        return False
    if _HOST_PORT_RE.match(value):
        return False
    has_digit = any(ch.isdigit() for ch in value)
    has_letter = any(ch.isalpha() for ch in value)
    return has_digit and has_letter


def _whole_token(value: str, text: str) -> bool:
    """True when ``value`` occurs in ``text`` not embedded in a longer token."""
    pattern = r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])"
    return re.search(pattern, text) is not None


def credential_values(environ: dict | None = None) -> dict[str, str]:
    """Credential-carrying environment variables whose values look like secrets.

    Returns ``{variable_name: value}``. The value is used for matching only and
    never printed.
    """
    source = os.environ if environ is None else environ
    values: dict[str, str] = {}
    for name, value in source.items():
        if not isinstance(value, str) or not is_credential_name(name):
            continue
        if looks_like_secret(value):
            values[name] = value
    return values


def decide_values(values: list[str], secrets: dict[str, str] | None = None) -> str | None:
    """Refusal reason when an argument contains a credential VALUE verbatim."""
    secrets = credential_values() if secrets is None else secrets
    if not secrets:
        return None
    for name, value in sorted(secrets.items()):
        for text in values:
            if value and _whole_token(value, text):
                return REASON_VALUE.format(name=name)
    return None


def guard_mode(environ: dict | None = None) -> str:
    """'enforce' unless the environment says 'audit' (a.k.a. 'simulate')."""
    source = os.environ if environ is None else environ
    raw = str(source.get(MODE_ENV, "")).strip().lower()
    if raw in ("audit", "simulate"):
        return "audit"
    return MODE_DEFAULT


def record_audit(reason: str, root: Path | None = None) -> None:
    """Append one audit line; a failure to write must not block the call."""
    base = repo_root() if root is None else Path(root)
    path = base / AUDIT_LOG
    entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "hook": "secrets_guard", "reason": reason}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def evaluate(payload: dict) -> str | None:
    """The single decision path for a hook payload: a reason, or None."""
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    values = arguments_for(str(payload.get("tool_name", "")), tool_input)
    reason = decide(values)
    if reason is not None:
        return reason
    return decide_values(values)


def main() -> int:
    # Only stderr carries the refusal reason. Both streams are forced to
    # UTF-8: the process locale on this host may be cp1251, and a reader that
    # expects UTF-8 would then fail to decode the decision instead of seeing
    # it. The payload itself is always UTF-8.
    for stream in (sys.stdin, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(payload, dict):
        return 0
    reason = evaluate(payload)
    if reason is None:
        return 0
    if guard_mode() == "audit":
        record_audit(reason)
        return 0
    print(reason, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
