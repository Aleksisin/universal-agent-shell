# -*- coding: utf-8 -*-
"""The fifteen consistency checks of the shell, one function per check.

Numbering is the interface: it matches docs/guides/consistency-checks.md and
the report codes printed by main. Every check must be able to go red; a check
that can only pass is not a check.
"""

from __future__ import annotations

import ast
import fnmatch
import importlib.util
import json
import re
import shlex
from pathlib import Path

from .base import (
    ROOT, EXCEPTIONS, MARKER, SKILL_RESPONSIBILITY, TEXT_EXTS, Report,
    frontmatter, index_paths, iter_repo_files, matches_exceptions,
    normalize_eol, read_text, rel, tracked_files,
)

AGENT_ROLES = (
    "architect", "reviewer", "reviewer-delta", "skeptic", "maintainer",
    "release", "doc-guardian", "security", "test-engineer",
)

KNOWN_EXTS = frozenset({
    "md", "py", "json", "yaml", "yml", "toml", "sh", "txt", "cfg", "ini",
    "js", "ts", "html", "css", "xml", "jsonl", "sql", "ps1",
})
GLOB_CHARS = set("*?[]{}<>|$")
TOKEN_RE = re.compile(r"`([^`\n]+)`")

#: Markdown trees left out of the reference corpus, with the reason:
#: - .claude/skills/ quotes foreign paths as instruction material (upstream
#:   repositories, user homes, API endpoints); it is not a map of this tree;
#: - reports/ are dated process documents: they quote the source tree and the
#:   plan at their date, they are history, not a map of the current tree.
REF_CORPUS_EXCLUDE = (".claude/skills/", "reports/")

CONTROL_PLANE_PREFIXES = ("risk_engine/", "policy/", ".claude/hooks/", ".githooks/")
CONTROL_PLANE_EXACT = (
    ".claude/settings.json", "tests/check_consistency.py",
    "tests/precommit.py", "tests/acceptance_gate.py",
)


# --- 1. Rulebook load marker -------------------------------------------------

def check_rulebook_marker(report: Report) -> None:
    rulebook = ROOT / "AGENTS.md"
    claude_md = ROOT / ".claude" / "CLAUDE.md"
    if not rulebook.exists():
        report.fail("1", "AGENTS.md is missing")
    else:
        text = read_text(rulebook)
        if MARKER not in text:
            report.fail("1", f"AGENTS.md does not carry the marker {MARKER!r}")
        else:
            tail = [line for line in text.splitlines() if line.strip()]
            if not tail or tail[-1].strip() != MARKER:
                report.note("1", "the marker is present but is not the last non-empty line of AGENTS.md")
    if not claude_md.exists():
        report.fail("1", ".claude/CLAUDE.md is missing")
        return
    text = read_text(claude_md).replace("\\", "/")
    if "../AGENTS.md" not in text:
        report.fail("1", ".claude/CLAUDE.md does not import ../AGENTS.md")
    if MARKER not in text:
        report.fail("1", f".claude/CLAUDE.md does not name the marker {MARKER!r}")


# --- 2. File-name references -------------------------------------------------

def is_path_token(token: str) -> bool:
    token = token.strip()
    if not token or any(ch.isspace() for ch in token):
        return False
    if "://" in token or token.lower().startswith(("http:", "https:", "mailto:")):
        return False
    if any(ch in GLOB_CHARS for ch in token):
        return False
    if ".." in token or ":" in token:
        return False
    if token.endswith(("/", "\\")):
        return False
    if token.lower().endswith((".env", ".db", ".session", ".pyc", ".log")):
        return False
    if matches_exceptions(token):
        return False
    if token.startswith("/") or re.search(r"\\[nrtvf]", token):
        # absolute POSIX paths and escape sequences (\n, \r\n) are not references
        return False
    name = token.rsplit("/", 1)[-1]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if "." in name and not name.rsplit(".", 1)[0] and ext in KNOWN_EXTS:
        # a bare extension (.py, .md) is a suffix, not a path
        return False
    return "/" in token or "\\" in token or ext in KNOWN_EXTS or token.startswith(".")


def _resolves(token: str, index: set[str]) -> bool:
    if (ROOT / token).exists():
        return True
    if token in index:
        return True
    if any(path.endswith("/" + token) for path in index):
        return True
    if "/" not in token:
        return any(path.rsplit("/", 1)[-1] == token for path in index)
    return False


ANCHOR_RE = re.compile(r"^(?P<path>[^\s:`]+):(?P<start>\d+)(?:-(?P<end>\d+))?$")


def _resolve_path(token: str, index: set[str]) -> Path | None:
    """The tree path a reference token resolves to, or None."""
    candidate = ROOT / token
    if candidate.is_file():
        return candidate
    if token in index and (ROOT / token).is_file():
        return ROOT / token
    for path in sorted(index):
        if path.endswith("/" + token) and (ROOT / path).is_file():
            return ROOT / path
    if "/" not in token:
        for path in sorted(index):
            if path.rsplit("/", 1)[-1] == token and (ROOT / path).is_file():
                return ROOT / path
    return None


def _anchor_problem(token: str, index: set[str]) -> str | None:
    """Problem text for an anchored reference (`path:NNN` / `path:NNN-MMM`), or None."""
    match = ANCHOR_RE.match(token)
    if not match:
        return None
    target = match.group("path").replace("\\", "/")
    if not is_path_token(target):
        return None
    resolved = _resolve_path(target, index)
    if resolved is None:
        return f"anchored reference does not resolve: `{token}`"
    total = len(read_text(resolved).splitlines())
    start = int(match.group("start"))
    end = int(match.group("end") or start)
    if start < 1 or end < start or end > total:
        return f"anchored line out of range ({total} lines in {rel(resolved)}): `{token}`"
    return None


def _symbol_problem(token: str, index: set[str]) -> str | None:
    """Problem text for a `module.symbol` reference into this tree, or None.

    Only tokens whose segments but the last form a `.py` module or a package
    `__init__.py` in this tree are read: `unittest.main` or `os.symlink` are
    foreign and left alone. The attribute is looked up in the module's AST
    (def, class, assignment) so the check stays textual and never imports the
    product.
    """
    parts = token.split(".")
    if len(parts) < 2 or not all(part.isidentifier() for part in parts):
        return None
    if "/".join(parts) + ".py" in index or "/".join(parts) + "/__init__.py" in index:
        return None  # the whole token is a module path, not a module.symbol reference
    module_path = "/".join(parts[:-1]) + ".py"
    if module_path not in index:
        package = "/".join(parts[:-1]) + "/__init__.py"
        if package not in index:
            return None
        module_path = package
    try:
        tree = ast.parse(read_text(ROOT / module_path))
    except SyntaxError:
        return None
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
    if parts[-1] not in names:
        return f"symbol reference does not resolve: `{token}` (no {parts[-1]!r} in {module_path})"
    return None


def check_file_references(report: Report) -> None:
    paths, from_git = index_paths()
    if not from_git:
        report.note("2", "git did not answer: index built by walking the tree (result describes the tree, not a commit)")
    index = set(paths)
    corpus = [
        path for path in paths
        if path.lower().endswith(".md") and not path.startswith(REF_CORPUS_EXCLUDE)
    ]
    seen: set[tuple[str, str]] = set()
    for path in corpus:
        text = read_text(ROOT / path)
        for number, line in enumerate(text.splitlines(), 1):
            for match in TOKEN_RE.finditer(line):
                token = match.group(1).strip()
                anchor = _anchor_problem(token, index)
                if anchor is None:
                    anchor = _symbol_problem(token, index)
                if anchor is not None:
                    if (path, token) not in seen:
                        seen.add((path, token))
                        report.fail("2", f"{path}:{number}: {anchor}")
                    continue
                if not is_path_token(token):
                    continue
                normalized = token.replace("\\", "/")
                if _resolves(normalized, index):
                    continue
                if (path, normalized) in seen:
                    continue
                seen.add((path, normalized))
                report.fail("2", f"{path}:{number}: reference does not resolve: `{token}`")


# --- 3. ADR number uniqueness ------------------------------------------------

ADR_RE = re.compile(r"^ADR-(\d+)")


def check_adr_uniqueness(report: Report) -> None:
    directory = ROOT / "docs" / "decisions"
    if not directory.is_dir():
        report.note("3", "docs/decisions/ is absent: no ADR numbers to check")
        return
    numbers: dict[str, list[str]] = {}
    for path in sorted(directory.glob("ADR-*.md")):
        if path.name == "ADR-0000-template.md":
            continue
        match = ADR_RE.match(path.name)
        if not match:
            report.fail("3", f"{path.name}: file name does not start with ADR-<number>")
            continue
        numbers.setdefault(match.group(1), []).append(path.name)
    for number, names in sorted(numbers.items()):
        if len(names) > 1:
            report.fail("3", f"ADR number {number} is used {len(names)} times: {', '.join(names)}")


# --- 4. Configuration mirrors ------------------------------------------------

MIRRORS_PATH = Path("docs") / "handoff" / "mirrors.json"


def check_mirrors(report: Report) -> None:
    manifest_path = ROOT / MIRRORS_PATH
    if not manifest_path.exists():
        report.fail("4", f"{MIRRORS_PATH.as_posix()} is missing: mirror pairs cannot be verified")
        return
    try:
        manifest = json.loads(read_text(manifest_path))
    except ValueError as error:
        report.fail("4", f"{MIRRORS_PATH.as_posix()} is not valid JSON: {error}")
        return
    pairs = manifest.get("pairs") if isinstance(manifest, dict) else None
    if not isinstance(pairs, list):
        report.fail("4", f"{MIRRORS_PATH.as_posix()} has no 'pairs' list")
        return
    for pair in pairs:
        if not isinstance(pair, dict):
            report.fail("4", f"mirror pair is not an object: {pair!r}")
            continue
        original = str(pair.get("original", ""))
        mirror = str(pair.get("mirror", ""))
        if not original or not mirror:
            report.fail("4", f"mirror pair without both sides: {pair!r}")
            continue
        left, right = ROOT / original, ROOT / mirror
        if not left.exists() or not right.exists():
            missing = original if not left.exists() else mirror
            report.fail("4", f"{missing}: declared side of {original} <-> {mirror} is missing")
            continue
        left_text, right_text = read_text(left), read_text(right)
        if normalize_eol(left_text) != normalize_eol(right_text):
            report.fail("4", f"{mirror} diverged from {original}")
            continue
        left_bytes, right_bytes = left.read_bytes(), right.read_bytes()
        if left_bytes != right_bytes:
            report.fail("4", f"{mirror} matches {original} as text but not byte-for-byte (BOM/EOL difference)")


# --- 5. Skills inventory -----------------------------------------------------

RISK_LEVELS = ("none", "safe", "critical", "offensive", "unknown")
REQUIRED_SKILL_HEADINGS = (
    ("When to Use", re.compile(r"^##\s+(?:When to Use|Use this skill when|When to Use This Skill)\s*$", re.M)),
    ("Limitations", re.compile(r"^##\s+Limitations\s*$", re.M)),
    ("Safety and side effects", re.compile(r"^##\s+Safety and side effects\s*$", re.M)),
)
RISK_PATTERNS_FILE = ROOT / "tests" / "skill_risk_patterns.json"
RISK_FIXTURES_FILE = ROOT / "tests" / "skill_risk_pattern_fixtures.json"
RISK_CLASSES = ("prompt_injection", "data_exfiltration", "destructive_command",
                "credential_harvesting", "obfuscated_payload", "reverse_shell", "secret_leak")
RISK_SEVERITIES = ("low", "medium", "high")


def load_risk_patterns(path: Path = RISK_PATTERNS_FILE) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    patterns = payload.get("patterns")
    if not isinstance(patterns, list) or not patterns:
        raise ValueError("skill_risk_patterns.json must hold a non-empty patterns list")
    seen = set()
    out = []
    for item in patterns:
        for key in ("id", "class", "severity", "regex"):
            if not isinstance(item.get(key), str) or not item.get(key):
                raise ValueError(f"risk pattern entry lacks {key!r}: {item!r}")
        if item["id"] in seen:
            raise ValueError(f"duplicate risk pattern id {item['id']!r}")
        seen.add(item["id"])
        if item["class"] not in RISK_CLASSES:
            raise ValueError(f"risk pattern {item['id']} has unknown class {item['class']!r}")
        if item["severity"] not in RISK_SEVERITIES:
            raise ValueError(f"risk pattern {item['id']} has unknown severity {item['severity']!r}")
        flags = re.I if "i" in item.get("flags", "") else 0
        if "m" in item.get("flags", ""):
            flags |= re.M
        out.append({"id": item["id"], "class": item["class"], "severity": item["severity"],
                    "pattern": re.compile(item["regex"], flags)})
    return out


def risk_fixture_problems(patterns: list[dict] | None = None, fixtures: Path = RISK_FIXTURES_FILE) -> list[str]:
    patterns = patterns if patterns is not None else load_risk_patterns()
    by_id = {item["id"]: item["pattern"] for item in patterns}
    payload = json.loads(fixtures.read_text(encoding="utf-8"))
    problems: list[str] = []
    for case in payload.get("positive", []):
        pattern = by_id.get(case.get("pattern"))
        if pattern is None:
            problems.append(f"fixture names unknown pattern {case.get('pattern')!r}")
            continue
        text = case.get("text")
        if text is None:
            text = "".join(case.get("parts", []))
        if not pattern.search(text):
            problems.append(f"pattern {case['pattern']} misses its positive fixture")
    for text in payload.get("negative", []):
        for item in patterns:
            if item["pattern"].search(text):
                problems.append(f"pattern {item['id']} fires on negative fixture: {text[:60]!r}")
    return problems


RISKY_DOC_PATTERNS = tuple((item["id"], item["pattern"]) for item in load_risk_patterns())
RISK_PATTERN_CLASSES = {item["id"]: item["class"] for item in load_risk_patterns()}
TIERS = ("recommended", "experimental", "reference")


def tier_problem(name: str, fields: dict | None) -> str | None:
    tier = (fields or {}).get("tier")
    if tier and tier not in TIERS:
        return f"skill {name!r}: tier {tier!r} is not one of {', '.join(TIERS)}"
    return None
SECURITY_ALLOWLIST_RE = re.compile(r"<!--\s*security-allowlist:(?!\s*(?:reason|<reason>)\s*-->)\s*([^>]*?\S)\s*-->")
SKILL_SCAN_EXTS = (".md", ".py", ".sh", ".json", ".txt")
BUDGET_FILE = ROOT / "tests" / "validation-budget.json"


def _skill_validation_warnings(root: Path, present: set[str]) -> tuple[list[str], int]:
    """Collect warnings for the skills and report risky documentation patterns."""
    warnings: list[str] = []
    risky: list[str] = []
    for name in sorted(present):
        skill_md = root / name / "SKILL.md"
        if not skill_md.exists():
            continue
        text = read_text(skill_md)
        fields = frontmatter(text)
        if fields is not None:
            risk = fields.get("risk")
            if not risk:
                warnings.append(f"skill {name!r}: frontmatter has no risk label")
            elif risk not in RISK_LEVELS:
                risky.append(f"skill {name!r}: risk {risk!r} is not one of {', '.join(RISK_LEVELS)}")
        if fields is not None and not fields.get("license_source"):
            warnings.append(f"skill {name!r}: frontmatter has no license_source")
        if skill_md.stat().st_size >= 20000:
            warnings.append(f"skill {name!r}: SKILL.md is {skill_md.stat().st_size} bytes (>= 20000)")
        for title, pattern in REQUIRED_SKILL_HEADINGS:
            if not pattern.search(text):
                warnings.append(f"skill {name!r}: no '## {title}' section")
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SKILL_SCAN_EXTS:
            continue
        content = read_text(path)
        if SECURITY_ALLOWLIST_RE.search(content):
            continue
        for number, line in enumerate(content.splitlines(), start=1):
            for label, pattern in RISKY_DOC_PATTERNS:
                if pattern.search(line):
                    cls = RISK_PATTERN_CLASSES.get(label, "unknown")
                    risky.append(f"{rel(path)}:{number}: risky documentation pattern {label!r} ({cls}) (add <!-- security-allowlist: reason --> if intentional)")
    return risky, len(warnings)


def skill_warning_breakdown(root: Path, present: set[str]) -> dict[str, int]:
    counts = {"risk": 0, "license_source": 0, "when_to_use": 0, "limitations": 0,
              "safety_and_side_effects": 0, "size": 0}
    keys = ("when_to_use", "limitations", "safety_and_side_effects")
    for name in sorted(present):
        skill_md = root / name / "SKILL.md"
        if not skill_md.exists():
            continue
        text = read_text(skill_md)
        fields = frontmatter(text)
        if fields is not None and not fields.get("risk"):
            counts["risk"] += 1
        if fields is not None and not fields.get("license_source"):
            counts["license_source"] += 1
        for key, (_title, pattern) in zip(keys, REQUIRED_SKILL_HEADINGS):
            if not pattern.search(text):
                counts[key] += 1
        if skill_md.stat().st_size >= 20000:
            counts["size"] += 1
    return counts


def _inventory_total_problem(text: str, present: int) -> str | None:
    """Compare the declared skill total with the number of skill directories."""
    match = re.search(r"^Total:\s+(\d+)\s+skills\.\s*$", text, re.MULTILINE)
    if match is None:
        return "INVENTORY.md declares no 'Total: N skills.' line"
    if int(match.group(1)) != present:
        return f"INVENTORY.md declares {match.group(1)} skills, the tree holds {present}"
    return None


def check_skills(report: Report) -> None:
    root = ROOT / ".claude" / "skills"
    present = set()
    if root.is_dir():
        present = {
            entry.name for entry in root.iterdir()
            if entry.is_dir() and not entry.name.startswith(".")
        }
    inventory = root / "INVENTORY.md"
    if inventory.is_file():
        problem = _inventory_total_problem(read_text(inventory), len(present))
        if problem:
            report.fail("5", problem)
    declared = set(SKILL_RESPONSIBILITY)
    for name in sorted(present - declared):
        report.fail("5", f"skill directory {name!r} is not declared in SKILL_RESPONSIBILITY (tests/cc/base.py)")
    for name in sorted(declared - present):
        report.fail("5", f"skill {name!r} is declared in SKILL_RESPONSIBILITY but its directory is missing")
    for name in sorted(present):
        skill_md = root / name / "SKILL.md"
        if not skill_md.exists():
            report.fail("5", f"skill {name!r} has no SKILL.md")
            continue
        for dev_file in sorted(root.joinpath(name).rglob("*")):
            if dev_file.is_file() and (dev_file.name == "CREATION-LOG.md" or dev_file.name.startswith("test-") and dev_file.suffix == ".md"):
                report.fail("5", f"skill {name!r} ships skill-development material: {rel(dev_file)}")
        fields = frontmatter(read_text(skill_md))
        if fields is None:
            report.fail("5", f"skill {name!r}: SKILL.md has no frontmatter")
            continue
        if fields.get("name") != name:
            report.fail("5", f"skill {name!r}: frontmatter name is {fields.get('name')!r}, must equal the directory name")
        if not fields.get("description"):
            report.fail("5", f"skill {name!r}: frontmatter has no description")
        if not fields.get("license"):
            report.fail("5", f"skill {name!r}: frontmatter has no license")
        if not fields.get("compatibility"):
            report.fail("5", f"skill {name!r}: frontmatter has no compatibility")
        risk = fields.get("risk")
        if risk and risk not in RISK_LEVELS:
            report.fail("5", f"skill {name!r}: risk {risk!r} is not one of {', '.join(RISK_LEVELS)}")
    for name in sorted(present):
        skill_md = root / name / "SKILL.md"
        if not skill_md.exists():
            continue
        fields = frontmatter(read_text(skill_md)) or {}
        problem = tier_problem(name, fields)
        if problem:
            report.fail("5", problem)
    risky, warning_count = _skill_validation_warnings(root, present)
    for problem in risky:
        report.fail("5", problem)
    try:
        for problem in risk_fixture_problems():
            report.fail("5", f"risk pattern registry: {problem}")
    except (OSError, ValueError, KeyError) as error:
        report.fail("5", f"tests/skill_risk_patterns.json is missing or invalid: {error}")
    try:
        budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
        max_warnings = budget["maxWarnings"]
        if not isinstance(max_warnings, int) or isinstance(max_warnings, bool) or max_warnings < 0:
            raise ValueError("maxWarnings must be a non-negative integer")
    except (OSError, ValueError, KeyError, TypeError) as error:
        report.fail("5", f"tests/validation-budget.json is missing or invalid: {error}")
        return
    if warning_count > max_warnings:
        report.fail("5", f"skill validation warnings {warning_count} exceed the budget {max_warnings} (tests/validation-budget.json); close warnings or raise the budget deliberately")
    else:
        report.note("5", f"skill validation warnings: {warning_count}/{max_warnings} (budget)")
    declared = budget.get("breakdown")
    if not isinstance(declared, dict):
        report.fail("5", "tests/validation-budget.json has no breakdown object (the budget number must name what it counts)")
    else:
        measured = skill_warning_breakdown(root, present)
        mismatched = {key: (declared.get(key), value) for key, value in measured.items() if declared.get(key) != value}
        if mismatched:
            report.fail("5", f"budget breakdown is stale: {mismatched} (declared, measured); update the breakdown and maxWarnings together")
        measured_total = sum(measured.values())
        if max_warnings < measured_total:
            report.fail("5", f"maxWarnings {max_warnings} is below the measured breakdown total {measured_total}")
        decisions = budget.get("decisions")
        if max_warnings > measured_total:
            if not isinstance(decisions, list) or not decisions:
                report.fail("5", "maxWarnings exceeds the measured breakdown but no decision is recorded in tests/validation-budget.json decisions")
            elif decisions[-1].get("to") != max_warnings:
                report.fail("5", f"the last recorded decision ends at {decisions[-1].get('to')!r}, maxWarnings is {max_warnings}")


# --- 6. Agent role frontmatter and rights ------------------------------------

WRITE_TOOLS = {"Edit", "Write", "NotebookEdit"}
READ_ONLY_TOOLS = ["Read", "Grep", "Glob"]


def _tool_list(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def check_agents(report: Report) -> None:
    directory = ROOT / ".claude" / "agents"
    for role in AGENT_ROLES:
        path = directory / f"{role}.md"
        if not path.exists():
            report.fail("6", f"agent role {role!r} is missing: .claude/agents/{role}.md")
            continue
        text = read_text(path)
        fields = frontmatter(text)
        if fields is None:
            report.fail("6", f"{role}: no frontmatter")
            continue
        if fields.get("name") != role:
            report.fail("6", f"{role}: frontmatter name is {fields.get('name')!r}, must equal the file stem")
        if not fields.get("description"):
            report.fail("6", f"{role}: frontmatter has no description")
        tools = _tool_list(fields.get("tools", ""))
        if not tools:
            report.fail("6", f"{role}: frontmatter has no tools")
            continue
        has_write = any(tool in WRITE_TOOLS for tool in tools)
        has_bash = "Bash" in tools
        if not has_write and not has_bash and tools != READ_ONLY_TOOLS:
            report.fail("6", f"{role}: a role without write tools or Bash must be exactly {READ_ONLY_TOOLS}, got {tools}")
        if has_bash and "read-only" not in text.lower():
            report.fail("6", f"{role}: has Bash but does not state that the shell is for read-only commands only")
        memory = fields.get("memory")
        if memory is not None:
            if memory not in ("user", "project", "local"):
                report.fail("6", f"{role}: memory must be user, project, or local, got {memory!r}")
            elif memory == "project":
                memory_file = ROOT / ".claude" / "agent-memory" / role / "MEMORY.md"
                if not memory_file.exists():
                    report.fail("6", f"{role}: memory: project requires .claude/agent-memory/{role}/MEMORY.md")
        max_turns = fields.get("maxturns")
        if max_turns is not None:
            if not str(max_turns).strip().isdigit() or int(str(max_turns).strip()) <= 0:
                report.fail("6", f"{role}: maxTurns must be a positive integer, got {max_turns!r}")
        disallowed = _tool_list(fields.get("disallowedtools", ""))
        if disallowed and not {"Write", "Edit", "NotebookEdit"}.issubset(set(disallowed)):
            report.fail("6", f"{role}: disallowedTools must close Write, Edit, and NotebookEdit, got {disallowed}")


# --- 7. Secrets guard registration -------------------------------------------

def check_guard_registration(report: Report) -> None:
    settings_path = ROOT / ".claude" / "settings.json"
    if not settings_path.exists():
        report.fail("7", ".claude/settings.json is missing")
    else:
        try:
            settings = json.loads(read_text(settings_path))
        except ValueError as error:
            report.fail("7", f".claude/settings.json is not valid JSON: {error}")
            settings = None
        if isinstance(settings, dict):
            registered = False
            hooks = settings.get("hooks", {})
            for entry in hooks.get("PreToolUse", []) if isinstance(hooks, dict) else []:
                for hook in entry.get("hooks", []) if isinstance(entry, dict) else []:
                    if isinstance(hook, dict) and "secrets_guard" in str(hook.get("command", "")):
                        registered = True
            if not registered:
                report.fail("7", "settings.json registers no PreToolUse hook that runs secrets_guard")
            for event, script in (("SessionStart", "session_start.py"),
                                  ("SubagentStop", "subagent_stop.py"),
                                  ("PreCompact", "pre_compact.py")):
                found = False
                for entry in hooks.get(event, []) if isinstance(hooks, dict) else []:
                    for hook in entry.get("hooks", []) if isinstance(entry, dict) else []:
                        if isinstance(hook, dict) and script in str(hook.get("command", "")):
                            found = True
                if not found:
                    report.fail("7", f"settings.json registers no {event} hook that runs {script}")
    config_path = ROOT / ".claude" / "guard-config.json"
    if not config_path.exists():
        report.fail("7", ".claude/guard-config.json is missing")
    else:
        try:
            config = json.loads(read_text(config_path))
        except ValueError as error:
            report.fail("7", f".claude/guard-config.json is not valid JSON: {error}")
            config = None
        protected = config.get("protected") if isinstance(config, dict) else None
        if not isinstance(protected, list) or not [item for item in protected if isinstance(item, str) and item.strip()]:
            report.fail("7", ".claude/guard-config.json: 'protected' must be a non-empty list of names")
        verdict_roles = config.get("verdict_roles") if isinstance(config, dict) else None
        if not isinstance(verdict_roles, list) or not [item for item in verdict_roles if isinstance(item, str) and item.strip()]:
            report.fail("7", ".claude/guard-config.json: 'verdict_roles' must be a non-empty list of role names")
    if not (ROOT / "tests" / "test_secrets_guard.py").exists():
        report.fail("7", "tests/test_secrets_guard.py is missing")


# --- 8. EOL canon ------------------------------------------------------------

def _declares_lf(attributes: list[str], extension: str) -> bool:
    sample = "sample." + extension
    for line in attributes:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        pattern, attrs = parts[0], " ".join(parts[1:]).lower()
        if "eol=lf" in attrs and fnmatch.fnmatch(sample, pattern):
            return True
    return False


def check_eol_canon(report: Report) -> None:
    attributes_path = ROOT / ".gitattributes"
    if not attributes_path.exists():
        report.fail("8", ".gitattributes is missing: the EOL canon is not declared")
    else:
        lines = read_text(attributes_path).splitlines()
        for extension in ("py", "md", "json", "yaml"):
            if not _declares_lf(lines, extension):
                report.fail("8", f".gitattributes does not declare eol=lf for *.{extension}")
        if not any("text=auto" in line.replace(" ", "") for line in lines):
            report.note("8", ".gitattributes does not declare '* text=auto'")
    tracked = tracked_files()
    if tracked is None:
        report.note("8", "git did not answer: working copies of tracked files are not checked (untracked files are out of scope)")
        return
    for path in tracked:
        full = ROOT / path
        if full.suffix.lower() not in TEXT_EXTS or not full.is_file():
            continue
        data = full.read_bytes()
        if b"\0" in data:
            continue
        if b"\r\n" in data:
            report.fail("8", f"{path}: working copy has CRLF ({data.count(b'\r\n')} lines); the canon is LF")


# --- 9. Snapshot hygiene -----------------------------------------------------

STATE_PATH = Path("docs") / "handoff" / "state.md"
TEST_COUNT_RE = re.compile(r"\d+\s+passed")


def check_snapshot_hygiene(report: Report) -> None:
    state = ROOT / STATE_PATH
    if not state.exists():
        report.fail("9", f"{STATE_PATH.as_posix()} is missing: the snapshot carrier is required")
        return
    text = read_text(state)
    lines = text.splitlines()
    if len(lines) > 500:
        report.fail("9", f"{STATE_PATH.as_posix()} has {len(lines)} lines (limit 500): a snapshot, not a log")
    for number, line in enumerate(lines, 1):
        if TEST_COUNT_RE.search(line):
            report.fail("9", f"{STATE_PATH.as_posix()}:{number}: test count in a snapshot goes stale: {line.strip()!r}")


# --- 10. Document reachability ----------------------------------------------

GUIDES_DIR = Path("docs") / "guides"


def check_document_reachability(report: Report) -> None:
    directory = ROOT / GUIDES_DIR
    guides = sorted(
        path.name for path in directory.glob("*.md") if path.name != "README.md"
    ) if directory.is_dir() else []
    if not guides:
        report.note("10", "docs/guides/ has no guides yet: nothing to check for reachability")
        return
    carriers = []
    readme = directory / "README.md"
    if readme.exists():
        carriers.append(read_text(readme))
    rulebook = ROOT / "AGENTS.md"
    if rulebook.exists():
        carriers.append(read_text(rulebook))
    if not carriers:
        report.fail("10", "neither docs/guides/README.md nor AGENTS.md exists to name the guides: " + ", ".join(guides))
        return
    joined = "\n".join(carriers)
    for name in guides:
        if name not in joined:
            report.fail("10", f"docs/guides/{name} is not named in docs/guides/README.md or AGENTS.md")
    rules_dir = ROOT / ".claude" / "rules"
    if rules_dir.is_dir():
        paths, _ = index_paths()
        for rule in sorted(rules_dir.glob("*.md")):
            text = read_text(rule)
            match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
            patterns: list[str] = []
            if match:
                block = match.group(1).splitlines()
                for position, line in enumerate(block):
                    stripped = line.strip()
                    if stripped.startswith("paths:"):
                        tail = stripped.split(":", 1)[1].strip()
                        if tail.startswith("["):
                            patterns = [item.strip().strip('"').strip("'") for item in tail.strip("[]").split(",") if item.strip()]
                        else:
                            for item in block[position + 1:]:
                                item = item.strip()
                                if not item.startswith("- "):
                                    break
                                patterns.append(item[2:].strip().strip('"').strip("'"))
                        break
            if not patterns:
                report.fail("10", f".claude/rules/{rule.name}: no paths frontmatter")
                continue
            for pattern in patterns:
                if not any(fnmatch.fnmatch(path, pattern) for path in paths):
                    report.fail("10", f".claude/rules/{rule.name}: paths pattern matches no tracked file: {pattern}")


# --- 11. Skills manifest -----------------------------------------------------

def _load_builder():
    path = ROOT / "scripts" / "build_skills_index.py"
    spec = importlib.util.spec_from_file_location("shell_build_skills_index", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_skills_manifest(report: Report) -> None:
    index_path = ROOT / "skills_index.json"
    mirror_path = ROOT / "data" / "skills_index.json"
    schema_path = ROOT / "schemas" / "skills-index.v1.schema.json"
    for path in (index_path, mirror_path, schema_path):
        if not path.exists():
            report.fail("11", f"{rel(path)} is missing")
    if not (index_path.exists() and mirror_path.exists() and schema_path.exists()):
        return
    if index_path.read_bytes() != mirror_path.read_bytes():
        report.fail("11", "data/skills_index.json is not a byte-for-byte mirror of skills_index.json")
    try:
        entries = json.loads(index_path.read_text(encoding="utf-8"))
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except ValueError as error:
        report.fail("11", f"skills manifest or schema is not valid JSON: {error}")
        return
    if not isinstance(entries, list):
        report.fail("11", "skills_index.json must be a JSON array")
        return
    required = schema.get("items", {}).get("required", [])
    if not isinstance(required, list) or not required:
        report.fail("11", "schemas/skills-index.v1.schema.json declares no required fields")
        return
    ids = []
    for position, entry in enumerate(entries):
        if not isinstance(entry, dict):
            report.fail("11", f"skills_index.json[{position}] is not an object")
            continue
        for key in required:
            if key not in entry:
                report.fail("11", f"skills_index.json[{position}] has no {key!r}")
        if entry.get("risk") not in RISK_LEVELS:
            report.fail("11", f"skills_index.json[{position}] risk {entry.get('risk')!r} is not one of {', '.join(RISK_LEVELS)}")
        if entry.get("tier") not in TIERS:
            report.fail("11", f"skills_index.json[{position}] tier {entry.get('tier')!r} is not one of {', '.join(TIERS)}")
        skill_id = entry.get("id")
        ids.append(skill_id)
        if skill_id and not (ROOT / ".claude" / "skills" / str(skill_id) / "SKILL.md").exists():
            report.fail("11", f"skills_index.json entry {skill_id!r} names a missing skill")
        if skill_id and entry.get("path") != f".claude/skills/{skill_id}":
            report.fail("11", f"skills_index.json entry {skill_id!r} path is {entry.get('path')!r}")
    skills_root = ROOT / ".claude" / "skills"
    disk_ids = sorted(
        p.name for p in skills_root.iterdir()
        if p.is_dir() and not p.name.startswith(".") and (p / "SKILL.md").exists()
    ) if skills_root.is_dir() else []
    if ids != disk_ids:
        report.fail("11", f"skills_index.json ids differ from .claude/skills directories (or are not sorted): {len(ids)} entries against {len(disk_ids)} skills")
    builder = _load_builder()
    expected = builder.render(builder.build_entries(ROOT))
    if index_path.read_bytes() != expected:
        report.fail("11", "skills_index.json is stale: run python3 scripts/build_skills_index.py")
    if mirror_path.read_bytes() != expected:
        report.fail("11", "data/skills_index.json is stale: run python3 scripts/build_skills_index.py")
    evidence_path = ROOT / "skills_evidence.json"
    if not evidence_path.exists():
        report.fail("11", "skills_evidence.json is missing")
        return
    try:
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
        skills_evidence = evidence.get("skills", {})
        if not isinstance(skills_evidence, dict):
            raise ValueError("skills must be an object")
    except (ValueError, AttributeError) as error:
        report.fail("11", f"skills_evidence.json is not valid: {error}")
        return
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("tier") != "recommended":
            continue
        reports = skills_evidence.get(entry.get("id"), {}).get("reports", [])
        if not isinstance(reports, list) or not reports:
            report.fail("11", f"skill {entry.get('id')!r} is recommended with no evidence report in skills_evidence.json")
            continue
        for report_path in reports:
            if not isinstance(report_path, str) or not (ROOT / report_path).is_file():
                report.fail("11", f"skill {entry.get('id')!r} evidence report does not exist: {report_path!r}")


# --- 12. Documented commands and check count --------------------------------

DOC_CMD_RE = re.compile(r"\bpython3?\s+(scripts/[\w./-]+\.py|tests/[\w./-]+\.py)(.*)$")
#: Command check corpus: the skill files quote foreign paths as instruction
#: material (upstream repositories), so a command there is not a map of this
#: tree. The count claim, in contrast, IS a statement about this contour, so
#: the skill surface is kept in the count corpus (COUNT_CLAIM_EXCLUDE only).
DOC_CORPUS_EXCLUDE = (".claude/skills/", "reports/", "docs/handoff/history/")
COUNT_CLAIM_EXCLUDE = ("reports/", "docs/handoff/history/")
COUNT_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}
COUNT_CLAIM_RE = re.compile(
    r"(?:(?<=\()|\bthe\s+)(" + "|".join(COUNT_WORDS) + r"|\d+)\s+"
    r"(?:consistency\s+|text\s+)?checks\b",
    re.IGNORECASE,
)
#: A partitive ("each of the two checks", "most of the twelve checks") is not
#: a total count: the word before "of" decides.
COUNT_QUANTIFIERS = frozenset({
    "each", "every", "one", "both", "some", "any", "all", "none", "most", "either",
    "neither", "other", "others", "several", "few", "many", "two", "three", "four",
    "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "half", "part", "rest", "remainder", "majority", "minority", "share", "proportion",
    "percentage", "third", "quarter", "pair", "couple", "dozen", "handful", "subset",
})

COUNT_RANGE_RE = re.compile(r"\bnumbers?\s+1\s*[\u2013-]\s*(\d+)\b", re.IGNORECASE)


IMPORT_DEPTH = 3
#: Flags a script that calls plain `unittest.main()` accepts: the main parser
#: of `unittest.main(module=None, argv=["x", "--help"])`. The discover-only
#: options (-s/-p/-t) are NOT here: plain unittest.main() rejects them.
UNITTEST_MAIN_OPTIONS = frozenset({
    "-v", "--verbose", "-q", "--quiet", "--locals", "--durations", "-f", "--failfast",
    "-c", "--catch", "-b", "--buffer", "-k",
})
#: The two runner flags that take a value (the rest are store_true).
UNITTEST_MAIN_VALUE_OPTIONS = frozenset({"--durations", "-k"})
#: argparse actions that accept no value: `--flag=1` on them exits 2.
NO_VALUE_ACTIONS = frozenset({
    "store_true", "store_false", "store_const", "append_const", "count", "version", "help",
})


def _module_candidates(base: Path, module: str) -> Path | None:
    target = base.joinpath(*module.split("."))
    for candidate in (target.with_suffix(".py"), target / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _imported_local_modules(path: Path, root: Path) -> list[Path]:
    """Local modules a script imports: a wrapper's parser lives in the module it imports."""
    try:
        tree = ast.parse(read_text(path))
    except (SyntaxError, ValueError):
        return []
    bases = (path.parent, root, root / "tests", root / "scripts")
    found: list[Path] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                for base in bases:
                    hit = _module_candidates(base, alias.name)
                    if hit is not None:
                        found.append(hit)
                        break
        elif isinstance(node, ast.ImportFrom):
            if node.module is None:
                continue
            if node.level:
                base = path.parent
                for _ in range(node.level - 1):
                    base = base.parent
                node_bases = (base,)
            else:
                node_bases = bases
            for base in node_bases:
                hit = _module_candidates(base, node.module)
                if hit is not None:
                    found.append(hit)
                    break
    return found


def _takes_value(node: ast.Call) -> bool:
    """True when the argparse action accepts a value (store by default)."""
    for keyword in node.keywords:
        if keyword.arg == "action" and isinstance(keyword.value, ast.Constant):
            if keyword.value.value in NO_VALUE_ACTIONS:
                return False
        if keyword.arg == "nargs" and isinstance(keyword.value, ast.Constant):
            if keyword.value.value == 0:
                return False
    return True


def _script_option_spec(path: Path, root: Path | None = None, _depth: int = 0,
                        _seen: set[Path] | None = None) -> dict[str, bool] | None:
    """Options a script accepts as {name: takes_value}, or None when unparseable.

    A thin wrapper carries no argparse call of its own: the parser lives in a
    module it imports (tests/check_consistency.py -> tests/cc/main.py), so
    imported local modules are read too. A script with no argparse anywhere
    yields an empty dict: every documented flag is then an unknown flag.
    """
    root = root or ROOT
    seen = set() if _seen is None else _seen
    resolved = path.resolve()
    if resolved in seen or _depth > IMPORT_DEPTH:
        return {}
    seen.add(resolved)
    try:
        tree = ast.parse(read_text(path))
    except (SyntaxError, ValueError):
        return None
    spec: dict[str, bool] = {}
    runs_unittest_main = False
    unittest_module_names = {"unittest"}
    unittest_main_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "unittest":
                    unittest_module_names.add(alias.asname or "unittest")
        elif isinstance(node, ast.ImportFrom) and node.module == "unittest":
            for alias in node.names:
                if alias.name == "main":
                    unittest_main_names.add(alias.asname or "main")
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("add_argument", "add_parser")):
            takes_value = _takes_value(node)
            for argument in node.args:
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    spec[argument.value] = takes_value
        if isinstance(node, ast.Call):
            func = node.func
            if (isinstance(func, ast.Attribute) and func.attr == "main"
                    and isinstance(func.value, ast.Name) and func.value.id in unittest_module_names):
                runs_unittest_main = True
            elif isinstance(func, ast.Name) and func.id in unittest_main_names:
                runs_unittest_main = True
    local_defs = {node.name for node in tree.body
                  if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    if runs_unittest_main and unittest_main_names & local_defs and not any(
            isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "main" and isinstance(node.func.value, ast.Name)
            and node.func.value.id in unittest_module_names
            for node in ast.walk(tree)):
        # `from unittest import main` next to a local `def main()`: the local
        # definition shadows the import, so the call is not unittest.main().
        runs_unittest_main = False
    if runs_unittest_main:
        for name in UNITTEST_MAIN_OPTIONS:
            spec.setdefault(name, name in UNITTEST_MAIN_VALUE_OPTIONS)
    if spec:
        return spec
    for module_path in _imported_local_modules(path, root):
        nested = _script_option_spec(module_path, root, _depth + 1, seen)
        if nested:
            for name, takes_value in nested.items():
                spec.setdefault(name, takes_value)
    return spec


def _script_options(path: Path, root: Path | None = None) -> set[str] | None:
    """Option names of a script (the set view of `_script_option_spec`)."""
    spec = _script_option_spec(path, root)
    return None if spec is None else set(spec)


NEGATIVE_NUMBER_RE = re.compile(r"^-\d+$|^-\d*\.\d+$")


def unknown_flag(token: str, spec: dict[str, bool]) -> bool:
    """True when argparse would reject this token as an unknown or misused flag.

    Reads a token the way argparse does. A negative number (`-1`, `-1.5`) is a
    value or positional, not a flag. A long flag is `--name` or `--name=value`;
    `=value` on a flag that takes no value (and `--help=value`) is rejected.
    A short token is one option or a cluster walked character by character:
    a single-dash option that takes no value splits the tail into more
    single-dash options, the first character that takes a value consumes the
    rest (`-kFoo`, `-k=Foo`), `=` or `-` right after a no-value flag is
    "ignored explicit argument", and `-h` prints help and exits (so text after
    it is not read, unless it starts with `=` or `-`). Limits: a value-taking
    flag written last with no value, and an abbreviated long flag (`--jso`).
    """
    if not token.startswith("-") or token == "-":
        return False
    if NEGATIVE_NUMBER_RE.match(token):
        return False
    if token.startswith("--"):
        name, eq, _ = token.partition("=")
        if name == "--help":
            return bool(eq)
        if name not in spec:
            return True
        return bool(eq) and not spec[name]
    if token == "-h":
        return False
    if token in spec:
        return False
    prefix, eq, _ = token.partition("=")
    if eq and prefix in spec:
        return not spec[prefix]
    option = token[:2]
    rest = token[2:]
    help_queued = False
    while True:
        if option == "-h":
            if not rest:
                return False
            if rest[0] in "-=":
                return True
            help_queued = True
            option = "-" + rest[0]
            rest = rest[1:]
            continue
        if option not in spec:
            return not help_queued
        if spec[option]:
            return False
        if not rest:
            return False
        if rest[0] in "-=":
            return True
        option = "-" + rest[0]
        rest = rest[1:]


def split_corpus(tracked: list[str]) -> tuple[list[str], list[str]]:
    """(count corpus, command corpus).

    The skill files quote foreign paths as instruction material, so a command
    there is outside the command corpus; the count claim IS a statement about
    this contour, so the skill surface stays in the count corpus.
    """
    count = [p for p in tracked
             if p.lower().endswith(".md") and not p.startswith(COUNT_CLAIM_EXCLUDE)]
    commands = [p for p in count if not p.startswith(DOC_CORPUS_EXCLUDE)]
    return count, commands


def _partitive(text: str, start: int) -> bool:
    """True for a partitive phrase ("each of the two checks"): a share, not the count."""
    prefix = text[:start].rstrip().lower()
    if not prefix.endswith(" of"):
        return False
    before = prefix[:-3].rstrip()
    word = re.split(r"[^\w]+", before)[-1] if before else ""
    return word in COUNT_QUANTIFIERS


def check_documented_commands(report: Report, root: Path | None = None,
                              files: list[str] | None = None,
                              tracked: list[str] | None = None) -> None:
    """Commands in docs parse against their script's argparse; the count claim matches CHECKS."""
    root = root or ROOT
    if files is None:
        if tracked is None:
            tracked = tracked_files()
        if tracked is None:
            tracked = [rel(path) for path in iter_repo_files()]
        corpus, command_files = split_corpus(tracked)
    else:
        corpus = list(files)
        command_files = [p for p in files if not p.startswith(DOC_CORPUS_EXCLUDE)]
    command_set = set(command_files)
    expected = len(CHECKS)
    for name in corpus:
        path = root / name
        if not path.is_file():
            continue
        text = read_text(path)
        for number, line in enumerate(text.splitlines(), 1):
            match = DOC_CMD_RE.search(line) if name in command_set else None
            if match:
                script, rest = match.group(1), match.group(2)
                # A command written inside backticks ends at the closing backtick:
                # the prose after it is not arguments (an apostrophe there would
                # otherwise break shlex, and a second command on the same line
                # would have its flags blamed on the first script).
                rest = rest.split("`", 1)[0].rstrip()
                if rest.endswith("\\"):
                    rest = rest[:-1]
                script_path = root / script
                if not script_path.is_file():
                    report.fail("12", f"{name}:{number}: documented command names a missing script: {script}")
                else:
                    spec = _script_option_spec(script_path, root)
                    if spec is not None:
                        cleaned = rest.replace("`", " ")
                        for char in "[]<>":
                            cleaned = cleaned.replace(char, " ")
                        try:
                            tokens = shlex.split(cleaned)
                        except ValueError as error:
                            report.fail("12", f"{name}:{number}: documented command does not parse: {error}")
                            tokens = []
                        for token in tokens:
                            token = token.rstrip(".,;:")
                            if token == "--":
                                break
                            if unknown_flag(token, spec):
                                report.fail("12", f"{name}:{number}: documented command passes an unknown flag {token!r} to {script}")
        # Count claims are read over the whole text: a claim may wrap between
        # lines ("The twelve\nchecks" in the rulebook is one phrase).
        window = text
        for claim in COUNT_CLAIM_RE.finditer(window):
            if _partitive(window, claim.start()):
                continue
            raw = claim.group(1).lower()
            claimed = COUNT_WORDS.get(raw) if raw in COUNT_WORDS else int(raw)
            if claimed != expected:
                line_no = window.count("\n", 0, claim.start()) + 1
                report.fail("12", f"{name}:{line_no}: count claim {' '.join(claim.group(0).split())!r} does not match the {expected} checks of CHECKS")
        for claim in COUNT_RANGE_RE.finditer(window):
            if int(claim.group(1)) != expected:
                line_no = window.count("\n", 0, claim.start()) + 1
                report.fail("12", f"{name}:{line_no}: range claim {claim.group(0)!r} does not end at the {expected} checks of CHECKS")


# --- 13. Skill frontmatter spec conformance ---------------------------------

#: Top-level keys the Agent Skills specification allows in SKILL.md.
SPEC_FRONTMATTER_KEYS = frozenset({
    "name", "description", "license", "compatibility", "metadata", "allowed-tools",
})
#: Shell extension keys, declared in .claude/rules/skills.md and the manifest:
#: fields the environment acts on, provenance fields, and the manifest's own.
SHELL_FRONTMATTER_KEYS = frozenset({
    "license_source", "risk", "tier", "source", "upstream_commit", "date_added",
    "disallowed-tools", "paths", "when_to_use", "argument-hint", "user-invocable",
    "disable-model-invocation", "context", "agent", "model", "effort", "hooks",
})
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_NAME_MAX = 64
SKILL_DESCRIPTION_MAX = 1024
SKILL_COMPATIBILITY_MAX = 500
TRIGGER_RE = re.compile(
    r"\b(use|load|apply|run)\s+(this\s+)?(when|before|after|during|for|on|at|in)\b", re.IGNORECASE
)
TRIGGER_NEGATE_RE = re.compile(
    r"\b(do not|don't|never|avoid)\s+(use|load|apply|run)\s+(this\s+)?(when|before|after|during|for|on|at|in)\b",
    re.IGNORECASE,
)


def _frontmatter_scalars(text: str) -> dict[str, str] | None:
    """Top-level frontmatter scalars; a folded (>) or literal (|) block is joined."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.DOTALL)
    if not match:
        return None
    lines = match.group(1).splitlines()
    fields: dict[str, str] = {}
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if not line.strip() or line[:1].isspace() or line.lstrip().startswith("#") or ":" not in line:
            continue
        split = _split_key_value(line)
        if split is None:
            continue
        key, _, _, raw_value = split
        key = key.strip().strip("'\"")
        value = raw_value.strip()
        if value.startswith("#") or (value and _split_comment(value)[0].strip() == ""):
            # An empty value with a trailing comment: a nested block may follow.
            value = ""
        if value == "":
            parts = []
            while index < len(lines) and (lines[index][:1].isspace() or not lines[index].strip()):
                parts.append(lines[index].strip())
                index += 1
            value = " ".join(part for part in parts if part and not part.startswith("#"))
        if _BLOCK_INDICATOR_RE.match(_split_comment(value)[0].rstrip()):
            parts = []
            while index < len(lines) and (lines[index][:1].isspace() or not lines[index].strip()):
                parts.append(lines[index].strip())
                index += 1
            value = " ".join(part for part in parts if part)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        fields[key] = value
    return fields



def _closing_quote_index(text: str, quote: str) -> int:
    """Index of the closing quote of a scalar (first char is the opening one); -1 if unclosed."""
    index = 1
    while index < len(text):
        ch = text[index]
        if quote == '"':
            if ch == "\\":
                index += 2
                continue
            if ch == '"':
                return index
        else:
            if ch == "'":
                if index + 1 < len(text) and text[index + 1] == "'":
                    index += 2
                    continue
                return index
        index += 1
    return -1


def _find_comment(text: str) -> int | None:
    """Index of the '#' opening a YAML comment (outside quotes), or None.

    A comment starts with '#' at the line start or after a space/TAB; a quote
    opens a scalar only at a token boundary (line start, space, TAB, colon,
    comma, bracket) — an apostrophe inside a plain word like "it's" is not a
    quote. A double quote is escaped by a backslash, a single quote by
    doubling.
    """
    in_single = False
    in_double = False
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if in_double:
            if char == "\\":
                index += 2
                continue
            if char == '"':
                in_double = False
            index += 1
            continue
        if in_single:
            if char == "'":
                if index + 1 < length and text[index + 1] == "'":
                    index += 2
                    continue
                in_single = False
            index += 1
            continue
        boundary = index == 0 or text[index - 1] in " \t:,[{"
        if char == '"' and boundary:
            in_double = True
        elif char == "'" and boundary:
            in_single = True
        elif char == "#" and (index == 0 or text[index - 1] in " \t"):
            return index
        index += 1
    return None


def _split_comment(text: str) -> tuple[str, str, bool]:
    """Split a line into its body and a trailing ' # ...' comment.

    Returns (body, whitespace gap before '#', whether a comment is present). A
    TAB in the gap ('tree \t # c') is refused by PyYAML — the gap is returned
    apart, and the comment text is never checked (a TAB inside it is legal). A
    '#' inside quotes is not a comment.
    """
    position = _find_comment(text)
    if position is None:
        return text, "", False
    start = position
    while start > 0 and text[start - 1] in " \t":
        start -= 1
    return text[:start], text[start:position], True


def _lead_ws(text: str) -> str:
    """Leading spaces and TABs of a line."""
    return text[: len(text) - len(text.lstrip(" \t"))]


#: A block-scalar indicator: '>' or '|' with an optional chomping sign
#: and/or indent digit in either order ('>', '|2', '>-', '>+2', '|-2').
_BLOCK_INDICATOR_RE = re.compile(r"^[>|](?:[+-][1-9]|[1-9][+-]?|[+-])?$")


def _split_key_value(line: str) -> tuple[str, bool, str, str] | None:
    """Split a top-level line into key, quoted flag, gap and tail.

    Returns (key, key_quoted, gap_before_colon, tail_after_colon) or None when
    no mapping is recognised. A quoted key may hold a colon and a TAB (PyYAML
    accepts them) and must close, followed by a colon. For an unquoted key the
    mapping colon is the one followed by a space, a TAB or the line end
    ('foo:bar: v' -> key 'foo:bar'); a TAB in the key is refused.
    """
    comment_at = _find_comment(line)
    limit = len(line) if comment_at is None else comment_at
    if line[:1] in ("'", '"'):
        quote = line[0]
        closing = _closing_quote_index(line, quote)
        if closing < 0 or closing >= limit:
            return None
        rest = line[closing + 1:]
        gap = _lead_ws(rest)
        colon = closing + 1 + len(gap)
        if colon >= limit or line[colon] != ":":
            return None
        return line[:closing + 1], True, gap, line[colon + 1:]
    for index in range(limit):
        char = line[index]
        if char == ":" and (index + 1 == len(line) or line[index + 1] in " \t"):
            return line[:index], False, "", line[index + 1:]
    return None


def _skill_frontmatter_problems(text: str) -> list[str]:
    """Problems of the top-level frontmatter scalars of one SKILL.md.

    A quoted scalar not closed on its own line is joined with the following
    lines (leading spaces/TABs of a continuation line are stripped); text with
    indentation after a closed quote (across blank or comment lines) is
    refused. A plain scalar is joined with the following indented lines
    (across blank lines); indented text after a comment line (including a
    comment on the first line) is refused; a comment on a continuation line
    ends the scalar and indented text after it is refused. A top-level line
    without a mapping (a colon outside quotes followed by a space, a TAB or the
    line end; '...' with an optional comment) is refused; an empty unquoted
    key (': value') is refused; content lines after the document-end marker
    '...' are refused (blank lines, comment lines and a repeated marker are
    legal). A TAB is refused in
    every structural position the rule covers: in an unquoted key, in the gap
    between a quoted key and the colon, before the value, inside a plain
    scalar, in the gap before a comment, after a closing quote, in the
    indentation of a comment line or of a plain-scalar continuation line, in a
    line of spaces and TABs and at the start of a line (a TAB in column 0).
    Lines of a nested block — space-indented lines that reach the common loop
    (a nested key value, a sequence item, a nested block body) — are not
    checked at all: a TAB, a plain-scalar colon and an unterminated quote
    inside a nested block are outside the rule. A flow
    collection
    ({...}, [...]) and a block scalar ('>', '|' with a chomping sign and/or
    indent digit) are OUTSIDE the rule ENTIRELY: their indent and body are
    not parsed and continuation lines are skipped (a line starting with a
    TAB and a TAB-only line are still checked; a TAB or other text after the
    indicator — other than a comment — is refused). An empty value
    ('description:' or 'description: # c') opens a nested block: its lines
    are not read as a plain-scalar continuation, and space-indented lines
    that reach the common loop are skipped without checks.
    """
    match = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.DOTALL)
    if not match:
        return []
    lines = match.group(1).splitlines()
    problems = []
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if "\t" in line:
            if line.strip() == "":
                problems.append("frontmatter: a line of spaces and TABs — a strict YAML loader refuses a TAB in indentation")
                continue
            if line[:1] == "\t":
                problems.append("frontmatter: a TAB in the indentation of a line — a strict YAML loader refuses it")
                continue
        if not line.strip():
            continue
        if line.lstrip().startswith("#"):
            if "\t" in _lead_ws(line):
                problems.append("frontmatter: a TAB in the indentation of a comment line — a strict YAML loader refuses it")
            continue
        if line[:1] == " ":
            continue
        split = _split_key_value(line)
        if split is None:
            dots_body, dots_gap, _ = _split_comment(line)
            if dots_body.strip() == "...":
                if "\t" in dots_gap or "\t" in dots_body[len("..."):]:
                    problems.append("frontmatter: a TAB before the '#' of a comment — a strict YAML loader refuses it")
                for rest in lines[index:]:
                    if not rest.strip() or rest.lstrip().startswith("#"):
                        continue
                    rest_body, _, _ = _split_comment(rest)
                    if rest[:1] not in (" ", "\t") and rest_body.strip() == "...":
                        continue
                    problems.append("frontmatter: content after the document-end marker '...' — a strict YAML loader does not read it")
                    break
                continue
            problems.append(
                f"frontmatter: a top-level line without a mapping {line.strip()!r} — "
                "a strict YAML loader does not read it as a key"
            )
            continue
        key, key_quoted, key_gap, raw = split
        label = key.strip().strip("'\"")
        if not key_quoted and not key.strip():
            problems.append("frontmatter: an empty key — a strict YAML loader does not read it")
        if not key_quoted and "\t" in key:
            problems.append(f"frontmatter {label!r}: a TAB in the key — a strict YAML loader refuses it")
        if "\t" in key_gap:
            problems.append(f"frontmatter {label!r}: a TAB before the colon — a strict YAML loader refuses it")
        if "\t" in _lead_ws(raw):
            problems.append(f"frontmatter {label!r}: a TAB before the value — a strict YAML loader refuses it")
        value = raw.lstrip(" \t")
        if value[:1] in ("'", '"'):
            quote = value[0]
            quoted = value
            while _closing_quote_index(quoted, quote) < 0 and index < len(lines):
                quoted = quoted + " " + lines[index].lstrip(" \t")
                index += 1
            closing = _closing_quote_index(quoted, quote)
            if closing < 0:
                problems.append(f"frontmatter {label!r}: an unterminated quoted scalar")
                continue
            rest = quoted[closing + 1:]
            body, gap, _ = _split_comment(rest)
            if "\t" in body:
                problems.append(f"frontmatter {label!r}: a TAB after the closing quote — a strict YAML loader refuses it")
            if body.strip():
                if quote == "'":
                    problems.append(f"frontmatter {label!r}: text after the closing single quote (an unescaped apostrophe?) — a strict YAML loader refuses it")
                else:
                    problems.append(f"frontmatter {label!r}: text after the closing double quote — a strict YAML loader refuses it")
            if "\t" in gap:
                problems.append(f"frontmatter {label!r}: a TAB before the '#' of a comment — a strict YAML loader refuses it")
            look = index
            while look < len(lines) and (not lines[look].strip() or lines[look].lstrip().startswith("#")):
                if lines[look].strip() == "" and "\t" in lines[look]:
                    problems.append(f"frontmatter {label!r}: a TAB-only line — a strict YAML loader refuses a TAB in indentation")
                elif lines[look][:1] != "\t" and "\t" in _lead_ws(lines[look]):
                    problems.append(f"frontmatter {label!r}: a TAB in the indentation of a comment line — a strict YAML loader refuses it")
                look += 1
            if look < len(lines) and lines[look][:1] == " ":
                problems.append(f"frontmatter {label!r}: indented text after the closing quote — a strict YAML loader refuses it")
            continue
        indicator_body, indicator_gap, _ = _split_comment(value)
        if indicator_body[:1] in (">", "|"):
            if not _BLOCK_INDICATOR_RE.match(indicator_body.rstrip()):
                problems.append(f"frontmatter {label!r}: text after the block-scalar indicator — a strict YAML loader does not read it")
            elif "\t" in indicator_body or "\t" in indicator_gap:
                problems.append(f"frontmatter {label!r}: a TAB after the block-scalar indicator — a strict YAML loader refuses it")
            # A block scalar is OUTSIDE the rule: its body is not parsed. Lines
            # with a space indent are skipped; a line starting with a TAB stops
            # the skip and is checked by the common loop.
            while index < len(lines) and lines[index][:1] != "\t" and (
                not lines[index].strip() or lines[index][:1] == " "
            ):
                index += 1
            continue
        if value[:1] in ("{", "["):
            flow_body, flow_gap, _ = _split_comment(value)
            if "\t" in flow_gap:
                problems.append(f"frontmatter {label!r}: a TAB before the '#' of a comment — a strict YAML loader refuses it")
            # A flow collection is OUTSIDE the rule: its body is not parsed.
            # Lines with a space indent and comment lines are skipped; a line
            # starting with a TAB stops the skip.
            while index < len(lines) and lines[index][:1] != "\t" and (
                not lines[index].strip()
                or lines[index].lstrip().startswith("#")
                or lines[index][:1] == " "
            ):
                if "\t" in _lead_ws(lines[index]):
                    problems.append(f"frontmatter {label!r}: a TAB in the indentation of a flow line — a strict YAML loader refuses it")
                    break
                index += 1
            continue
        body, gap, has_comment = _split_comment(value)
        if "\t" in gap:
            problems.append(f"frontmatter {label!r}: a TAB before the '#' of a comment — a strict YAML loader refuses it")
        if "\t" in body:
            problems.append(f"frontmatter {label!r}: a TAB inside a plain scalar — a strict YAML loader refuses it")
        if body.strip() == "":
            # An empty value: a nested block (mapping or sequence) or nothing
            # follows — its lines are not read by the plain-scalar
            # continuation logic; space-indented lines that reach the common
            # loop are skipped without checks.
            continue
        parts = [body.rstrip(" ")]
        saw_comment = has_comment
        ended_with_comment = False
        flagged = False
        while index < len(lines):
            following = lines[index]
            if following.strip() == "":
                if "\t" in following:
                    problems.append(f"frontmatter {label!r}: a TAB-only line — a strict YAML loader refuses a TAB in indentation")
                    flagged = True
                    break
                index += 1
                continue
            if following.lstrip().startswith("#"):
                if "\t" in _lead_ws(following):
                    problems.append(f"frontmatter {label!r}: a TAB in the indentation of a comment line — a strict YAML loader refuses it")
                saw_comment = True
                index += 1
                continue
            if following[:1] not in (" ", "\t"):
                break
            if saw_comment:
                problems.append(f"frontmatter {label!r}: indented text after a comment line — a strict YAML loader refuses it")
                flagged = True
                break
            if "\t" in _lead_ws(following):
                problems.append(f"frontmatter {label!r}: a TAB in the indentation of a continuation line — a strict YAML loader refuses it")
                flagged = True
                break
            line_body, line_gap, line_has_comment = _split_comment(following.lstrip(" \t"))
            if "\t" in line_gap:
                problems.append(f"frontmatter {label!r}: a TAB before the '#' of a comment — a strict YAML loader refuses it")
            if "\t" in line_body:
                problems.append(f"frontmatter {label!r}: a TAB inside a plain scalar — a strict YAML loader refuses it")
            parts.append(line_body.rstrip(" "))
            index += 1
            if line_has_comment:
                ended_with_comment = True
                break
        if ended_with_comment and not flagged:
            look = index
            while look < len(lines) and (not lines[look].strip() or lines[look].lstrip().startswith("#")):
                look += 1
            if look < len(lines) and lines[look][:1] in (" ", "\t"):
                problems.append(f"frontmatter {label!r}: indented text after a comment on a continuation line — a strict YAML loader refuses it")
                flagged = True
        if not flagged:
            joined = " ".join(parts)
            if re.search(r":(\s|$)", joined.rstrip()):
                problems.append(f"frontmatter {label!r}: a plain scalar holds a colon before a space or the end — a strict YAML loader reads a mapping")
    return list(dict.fromkeys(problems))


def check_skill_frontmatter_spec(report: Report, root: Path | None = None) -> None:
    root = (root or ROOT) / ".claude" / "skills"
    if not root.is_dir():
        return
    allowed = SPEC_FRONTMATTER_KEYS | SHELL_FRONTMATTER_KEYS
    for directory in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        skill_md = directory / "SKILL.md"
        if not skill_md.exists():
            continue  # check 5 reports the missing file
        skill_text = read_text(skill_md)
        fields = _frontmatter_scalars(skill_text)
        if fields is None:
            continue  # check 5 reports the missing frontmatter
        for problem in _skill_frontmatter_problems(skill_text):
            report.fail("13", f"skill {directory.name!r}: {problem}")
        for key in fields:
            if key not in allowed:
                report.fail("13", f"skill {directory.name!r}: frontmatter key {key!r} is neither a spec key nor a declared shell extension")
        if not SKILL_NAME_RE.match(directory.name) or len(directory.name) > SKILL_NAME_MAX:
            report.fail("13", f"skill {directory.name!r}: name is not kebab-case within {SKILL_NAME_MAX} characters")
        description = fields.get("description", "")
        if len(description) > SKILL_DESCRIPTION_MAX:
            report.fail("13", f"skill {directory.name!r}: description is {len(description)} characters (limit {SKILL_DESCRIPTION_MAX})")
        positive = TRIGGER_NEGATE_RE.sub("", description)
        if not TRIGGER_RE.search(positive):
            report.fail("13", f"skill {directory.name!r}: description carries no trigger phrase (use when / load when ...)")
        compatibility = fields.get("compatibility", "")
        if len(compatibility) > SKILL_COMPATIBILITY_MAX:
            report.fail("13", f"skill {directory.name!r}: compatibility is {len(compatibility)} characters (limit {SKILL_COMPATIBILITY_MAX})")


# --- 14. Personal absolute paths ---------------------------------------------

PERSONAL_PATH_RE = re.compile(
    r"(?:/Users/|C:[/\\]{1,2}Users[/\\]{1,2})([A-Za-z][A-Za-z0-9._-]*)", re.IGNORECASE
)
PLACEHOLDER_USERNAMES = frozenset({"example", "user", "username", "you", "yourname", "me", "name"})
#: Recorded failing runs quote a real traceback verbatim; editing that evidence
#: to hide a home path would falsify the proof. Named exclusion, not a silence.
PERSONAL_PATH_EXCLUDE = ("verify/red/",)


def check_personal_paths(report: Report, root: Path | None = None,
                         paths: list[str] | None = None) -> None:
    base = root or ROOT
    if paths is None:
        paths, from_git = index_paths()
        if not from_git:
            report.note("14", "git did not answer: index built by walking the tree")
    for path in paths:
        if Path(path).suffix.lower() not in TEXT_EXTS or path.startswith(PERSONAL_PATH_EXCLUDE):
            continue
        text = read_text(base / path)
        for number, line in enumerate(text.splitlines(), 1):
            for match in PERSONAL_PATH_RE.finditer(line):
                if match.group(1).lower() in PLACEHOLDER_USERNAMES:
                    continue
                report.fail("14", f"{path}:{number}: personal absolute path: {match.group(0)}")


# --- 15. Skill bundle imports -------------------------------------------------

def check_skill_bundle_imports(report: Report, root: Path | None = None) -> None:
    root = (root or ROOT) / ".claude" / "skills"
    if not root.is_dir():
        return
    for directory in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        local = {
            entry.stem if entry.suffix == ".py" else entry.name
            for entry in directory.iterdir()
        }
        skill_root = directory.resolve()
        for path in sorted(directory.rglob("*.py")):
            label = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
            try:
                tree = ast.parse(read_text(path))
            except SyntaxError as error:
                report.fail("15", f"{label}: does not parse: {error}")
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    names = [alias.name for alias in node.names if alias.name != "*"]
                    if node.level:
                        base = path.parent
                        for _ in range(node.level - 1):
                            base = base.parent
                        target = base.joinpath(*node.module.split(".")) if node.module else base
                        if not target.resolve().is_relative_to(skill_root):
                            report.fail("15", f"{label}: relative import {node.module or '.'!r} leaves the skill bundle")
                            continue
                        if target.with_suffix(".py").is_file() or (target / "__init__.py").is_file():
                            continue
                        if not target.is_dir():
                            report.fail("15", f"{label}: relative import {node.module or '.'!r} does not resolve inside the skill bundle")
                            continue
                        missing = [
                            name for name in names
                            if not ((target / f"{name}.py").is_file() or (target / name).is_dir())
                        ]
                        if missing:
                            report.fail("15", f"{label}: relative import {node.module or '.'!r} does not resolve inside the skill bundle ({', '.join(missing)})")
                        continue
                    parts = node.module.split(".")
                    if parts[0] not in local:
                        continue  # stdlib, third party, or a module outside the skill
                    target = directory.joinpath(*parts)
                    if target.with_suffix(".py").is_file():
                        continue  # module file: the imported names are its attributes
                    if not target.is_dir():
                        report.fail("15", f"{label}: local import {node.module!r} does not resolve inside the skill bundle")
                        continue
                    if (target / "__init__.py").is_file():
                        continue  # regular package: the names may be attributes of __init__
                    missing = [
                        name for name in names
                        if not ((target / f"{name}.py").is_file() or (target / name).is_dir())
                    ]
                    if missing:
                        report.fail("15", f"{label}: local import {node.module!r} does not resolve inside the skill bundle ({', '.join(missing)})")
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        parts = alias.name.split(".")
                        if parts[0] not in local:
                            continue
                        target = directory.joinpath(*parts)
                        if not (
                            target.with_suffix(".py").is_file()
                            or target.is_dir()
                            or (target / "__init__.py").is_file()
                        ):
                            report.fail("15", f"{label}: local import {alias.name!r} does not resolve inside the skill bundle")


#: Ordered registry: (number, title, function). Numbering is the interface.
CHECKS = (
    ("1", "Rulebook load marker", check_rulebook_marker),
    ("2", "File-name references", check_file_references),
    ("3", "ADR number uniqueness", check_adr_uniqueness),
    ("4", "Configuration mirrors", check_mirrors),
    ("5", "Skills inventory", check_skills),
    ("6", "Agent role frontmatter and rights", check_agents),
    ("7", "Secrets guard registration", check_guard_registration),
    ("8", "EOL canon", check_eol_canon),
    ("9", "Snapshot hygiene", check_snapshot_hygiene),
    ("10", "Document reachability", check_document_reachability),
    ("11", "Skills manifest", check_skills_manifest),
    ("12", "Documented commands and check count", check_documented_commands),
    ("13", "Skill frontmatter spec conformance", check_skill_frontmatter_spec),
    ("14", "Personal absolute paths", check_personal_paths),
    ("15", "Skill bundle imports", check_skill_bundle_imports),
)
