#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render the structure map (html + static svg) and the README from the tree.

Usage:
  python scripts/render_architecture_map.py           # write the three outputs
  python scripts/render_architecture_map.py --check   # verify they are fresh
  python scripts/render_architecture_map.py --json    # print the measured data

Outputs:
  docs/guides/diagrams/shell-architecture.html   the interactive map
  docs/guides/diagrams/shell-architecture.svg    the static preview shown in README.md
  README.md                                      the repository front page

The three outputs are a generated projection: every counter of a tree carrier
(roles, hooks, checks, guides, ADRs, skills...) is measured at run time, so the
same script is true in the shell repository and in an adopted project whose
guides, decisions, skills or roles differ. Edit this script (the prose) or the
tree (the carriers), then re-run; a hand-edited output turns --check red.
Checks 2, 10 and 12 read *.md only; checks 8 (EOL canon) and 14 (personal
paths) also read the tracked html (TEXT_EXTS has .html, not .svg), so the
freshness cell in tests/test_agent_surface.py is the contour for the three
outputs.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "guides" / "diagrams" / "shell-architecture.html"
STATIC = ROOT / "docs" / "guides" / "diagrams" / "shell-architecture.svg"
README = ROOT / "README.md"

WORDS = {
    0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
    7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve",
    13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen",
    17: "seventeen", 18: "eighteen", 19: "nineteen", 20: "twenty",
}


def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def _json(root: Path, rel: str) -> dict:
    return json.loads(_read(root, rel))


def _files(path: Path, pattern: str) -> list[Path]:
    return sorted(p for p in path.glob(pattern) if p.is_file()) if path.is_dir() else []


def _word(n: int) -> str:
    return WORDS.get(n, str(n))


def _grab(pattern: str, text: str, what: str) -> str:
    """First capture group of `pattern` in `text`; a missing pattern names its carrier."""
    match = re.search(pattern, text)
    if not match:
        raise ValueError("cannot measure %s: pattern not found: %s" % (what, pattern))
    return match.group(1)


def _python_floor(root: Path) -> str:
    """The Python floor the skills declare (compatibility: Python X.Y+)."""
    floors = set()
    for skill in _files(root / ".claude/skills", "*/SKILL.md"):
        match = re.search(r"^compatibility:.*Python (\d+\.\d+)\+", _read(root, skill.relative_to(root).as_posix()), re.M)
        if match:
            floors.add(match.group(1))
    if not floors:
        raise ValueError("cannot measure the Python floor: no skill declares 'compatibility: ... Python X.Y+'")
    return max(floors, key=lambda value: tuple(int(part) for part in value.split(".")))


def measure(root: Path = ROOT) -> dict:
    settings = _json(root, ".claude/settings.json")
    invariants = _json(root, "policy/invariants.json")
    schema = _json(root, "policy/review-artifact.schema.json")
    budget = _json(root, "tests/validation-budget.json")
    patterns = _json(root, "tests/skill_risk_patterns.json")
    guard = _json(root, ".claude/guard-config.json")
    mirrors = _json(root, "docs/handoff/mirrors.json")
    rulebook = _read(root, "AGENTS.md").splitlines()
    severities = [item["severity"] for item in invariants["invariants"]]
    invariant_names = [item["id"] for item in invariants["invariants"]]
    agents = _files(root / ".claude/agents", "*.md")
    read_only, with_bash = [], []
    for path in agents:
        text = path.read_text(encoding="utf-8")
        head = text.split("tools:", 1)[1].splitlines()[0] if "tools:" in text else ""
        (with_bash if "Bash" in head else read_only).append(path.stem)
    hooks = []
    for event, arr in settings.get("hooks", {}).items():
        for item in arr:
            for hook in item.get("hooks", []):
                match = re.search(r"hooks/([\w.]+)\.py", hook.get("command", ""))
                hooks.append((event, item.get("matcher") or "", hook.get("timeout"),
                              match.group(1) + ".py" if match else ""))
    rule_numbers = [int(n) for n in re.findall(r"^\*\*R(\d+) —", _read(root, "docs/guides/coding-standards.md"), re.M)]
    adr_numbers = sorted(
        int(m.group(1)) for m in (re.match(r"ADR-(\d+)", p.name) for p in _files(root / "docs/decisions", "ADR-*.md"))
        if m and int(m.group(1)) > 0
    )
    skill_root = root / ".claude/skills"
    skill_dirs = [d for d in skill_root.iterdir() if d.is_dir() and not d.name.startswith(".")] if skill_root.is_dir() else []
    skill_files = [p for p in skill_root.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"] if skill_root.is_dir() else []
    plugin_yaml = _read(root, ".hermes-plugin/plugin.yaml")
    provides = re.findall(r"(?m)^\s+-\s+(\S+)\s*$", plugin_yaml.split("provides_hooks:", 1)[1])
    tracks = _read(root, "tests/cc/checks.py")
    check_titles = _check_titles(tracks)
    checks = len(check_titles)
    gate_src = _read(root, "tests/acceptance_gate.py")
    gate_stage_names = [name.replace("_", " ") for name in _stage_names(gate_src)]
    scripts = sorted(p.stem for p in _files(root / "scripts", "*.py"))
    precommit = _read(root, "tests/precommit.py")
    step_names = re.findall(r'_run\(\s*"(\d+)\. ([a-z-]+)', precommit)
    memory_roles = sorted(p.parent.name for p in _files(root / ".claude/agent-memory", "*/MEMORY.md"))
    commands = sorted(p.stem for p in _files(root / ".claude/commands", "*.md"))
    rules = sorted(p.stem for p in _files(root / ".claude/rules", "*.md"))
    reviews_required = _reviews_required(root)
    data = {
        "version": _read(root, "VERSION").strip(),
        "license": _license(root),
        "rulebook_lines": len(rulebook),
        "rulebook_sections": sum(1 for line in rulebook if line.startswith("## ")),
        "codex_doc_max": int(_grab(r"project_doc_max_bytes\s*=\s*(\d+)", _read(root, ".codex/config.toml"), ".codex/config.toml")),
        "rules_count": len(rule_numbers),
        "rules_max": max(rule_numbers) if rule_numbers else 0,
        "perm_deny": len(settings["permissions"]["deny"]),
        "perm_ask": len(settings["permissions"]["ask"]),
        "perm_allow": len(settings["permissions"]["allow"]),
        "hooks": len(hooks),
        "hooks_rows": hooks,
        "roles": len(agents),
        "bash_roles": len(with_bash),
        "read_only_roles": len(read_only),
        "bash_role_names": with_bash,
        "read_only_role_names": read_only,
        "codex_agents": len(_files(root / ".codex/agents", "*.toml")),
        "commands": len(commands),
        "command_names": commands,
        "rules": len(rules),
        "rule_names": rules,
        "hook_files": len(_files(root / ".claude/hooks", "*.py")),
        "skills": len(skill_dirs),
        "skill_files": len(skill_files),
        "agent_memory": len(memory_roles),
        "memory_roles": memory_roles,
        "scripts": len(scripts),
        "script_names": scripts,
        "checks": checks,
        "ritual_steps": len(re.findall(r"results\.append\(_run\(", precommit)),
        "step_names": step_names,
        "githooks": len([p for p in (root / ".githooks").iterdir() if p.is_file()]) if (root / ".githooks").is_dir() else 0,
        "gate_stages": len(gate_stage_names),
        "gate_stage_names": gate_stage_names,
        "check_titles": check_titles,
        "hook_events": list(dict.fromkeys(event for event, *_ in hooks)),
        "invariants": len(invariants["invariants"]),
        "critical": severities.count("CRITICAL"),
        "high_risk": severities.count("HIGH_RISK"),
        "medium": severities.count("MEDIUM"),
        "critical_names": [n for n, i in zip(invariant_names, invariants["invariants"]) if i["severity"] == "CRITICAL"],
        "high_risk_names": [n for n, i in zip(invariant_names, invariants["invariants"]) if i["severity"] == "HIGH_RISK"],
        "medium_names": [n for n, i in zip(invariant_names, invariants["invariants"]) if i["severity"] == "MEDIUM"],
        "control_plane": len(invariants["control_plane"]),
        "control_plane_paths": invariants["control_plane"],
        "risk_modules": len(_files(root / "risk_engine", "*.py")),
        "risk_module_names": sorted(p.stem for p in _files(root / "risk_engine", "*.py")),
        "artifact_fields": len(schema["required"]),
        "adrs": len(_files(root / "docs/decisions", "*.md")),
        "adr_lo": min(adr_numbers) if adr_numbers else 0,
        "adr_hi": max(adr_numbers) if adr_numbers else 0,
        "guides": len(_files(root / "docs/guides", "*.md")),
        "guides_minus_one": len(_files(root / "docs/guides", "*.md")) - 1,
        "feature_templates": len(_files(root / "templates/feature", "*.md")),
        "feature_template_names": [p.stem for p in _files(root / "templates/feature", "*.md")],
        "plugin_files": sorted(p.name for p in _files(root / ".hermes-plugin", "*") if p.is_file()),
        "python_floor": _python_floor(root),
        "reports_present": (root / "reports").is_dir(),
        "project_min_present": (root / "templates/project-min").is_dir(),
        "red_files": len(_files(root / "verify/red", "*")),
        "ledger_rows": max(0, len([l for l in _read(root, "verify/ledger.tsv").splitlines() if l.strip()]) - 1),
        "risk_patterns": len(patterns["patterns"]),
        "risk_classes": len({item["class"] for item in patterns["patterns"]}),
        "budget_max_warnings": budget["maxWarnings"],
        "protected": len(guard["protected"]),
        "protected_names": guard["protected"],
        "githook_names": sorted(p.name for p in (root / ".githooks").iterdir() if p.is_file()) if (root / ".githooks").is_dir() else [],
        "verdict_roles": len(guard["verdict_roles"]),
        "verdict_role_names": guard["verdict_roles"],
        "mirror_pairs": len(mirrors.get("pairs", [])),
        "repeat_limit": int(_grab(r"STOP_REPEAT_LIMIT = (\d+)", _read(root, ".hermes-plugin/__init__.py"), ".hermes-plugin/__init__.py")),
        "state_limit": int(_grab(r"len\(lines\) > (\d+)", tracks, "tests/cc/checks.py")),
        "provides_hooks": ", ".join(provides) or "none",
        "provides_hook_list": provides,
        "provides_count": len(provides),
        "reviews_required": reviews_required,
        "policy_loader": _policy_loader_classes(root),
        "large_diff": int(_grab(r"LARGE_DIFF_LINES = (\d+)", _read(root, "risk_engine/risk_common.py"), "risk_engine/risk_common.py")),
    }
    data["adr_lo_4"] = "%04d" % data["adr_lo"]
    data["adr_hi_4"] = "%04d" % data["adr_hi"]
    data["reviews_required"] = reviews_required["reviews"]
    data["risk_order"] = reviews_required["order"]
    data["reviews_slash"] = "/".join(str(reviews_required["reviews"][name]) for name in reviews_required["order"])
    data["zones"] = _svg(data).count('class="zone"')
    data["tables"] = len(_details(data))
    return data


def _module_assigns(text: str, what: str) -> dict:
    """Top-level assignments of a Python source, by name, as AST nodes."""
    try:
        tree = ast.parse(text)
    except SyntaxError as error:
        raise ValueError("cannot measure %s: not valid Python (%s)" % (what, error)) from error
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    found[target.id] = node.value
    return found


def _str_seq(node, what: str, name: str) -> list[str]:
    """Literal strings of a tuple/list/set node."""
    if not isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        raise ValueError("cannot measure %s: %s is not a literal sequence" % (what, name))
    out = []
    for element in node.elts:
        if not isinstance(element, ast.Constant) or not isinstance(element.value, str):
            raise ValueError("cannot measure %s: %s has a non-string element" % (what, name))
        out.append(element.value)
    if not out:
        raise ValueError("cannot measure %s: %s is empty" % (what, name))
    return out


def _check_titles(tracks: str) -> list[str]:
    """Titles of the CHECKS tuple in tests/cc/checks.py, read with ast (no import)."""
    assigns = _module_assigns(tracks, "tests/cc/checks.py")
    if "CHECKS" not in assigns:
        raise ValueError("cannot measure tests/cc/checks.py: CHECKS not found")
    node = assigns["CHECKS"]
    if not isinstance(node, ast.Tuple):
        raise ValueError("cannot measure tests/cc/checks.py: CHECKS is not a literal tuple")
    titles = []
    for element in node.elts:
        if not isinstance(element, ast.Tuple) or len(element.elts) < 2:
            raise ValueError("cannot measure tests/cc/checks.py: CHECKS entry is not a (number, title, fn) tuple")
        title = element.elts[1]
        if not isinstance(title, ast.Constant) or not isinstance(title.value, str):
            raise ValueError("cannot measure tests/cc/checks.py: CHECKS entry has a non-string title")
        titles.append(title.value)
    if not titles:
        raise ValueError("cannot measure tests/cc/checks.py: CHECKS is empty")
    return titles


def _stage_names(gate_src: str) -> list[str]:
    """Names of the STAGES tuple in tests/acceptance_gate.py, read with ast."""
    assigns = _module_assigns(gate_src, "tests/acceptance_gate.py")
    if "STAGES" not in assigns:
        raise ValueError("cannot measure tests/acceptance_gate.py: STAGES not found")
    node = assigns["STAGES"]
    if not isinstance(node, ast.Tuple):
        raise ValueError("cannot measure tests/acceptance_gate.py: STAGES is not a literal tuple")
    names = []
    for element in node.elts:
        if not isinstance(element, ast.Tuple) or len(element.elts) < 2:
            raise ValueError("cannot measure tests/acceptance_gate.py: STAGES entry is not a (name, fn) tuple")
        name = element.elts[0]
        if not isinstance(name, ast.Constant) or not isinstance(name.value, str):
            raise ValueError("cannot measure tests/acceptance_gate.py: STAGES entry has a non-string name")
        names.append(name.value)
    if not names:
        raise ValueError("cannot measure tests/acceptance_gate.py: STAGES is empty")
    return names


def _reviews_required(root: Path) -> dict[str, int]:
    """REQUIRED_REVIEWS and RISK_ORDER from risk_engine/risk_common.py, read with ast."""
    assigns = _module_assigns(_read(root, "risk_engine/risk_common.py"), "risk_engine/risk_common.py")
    if "REQUIRED_REVIEWS" not in assigns:
        raise ValueError("cannot measure risk_engine/risk_common.py: REQUIRED_REVIEWS not found")
    if "RISK_ORDER" not in assigns:
        raise ValueError("cannot measure risk_engine/risk_common.py: RISK_ORDER not found")
    order = _str_seq(assigns["RISK_ORDER"], "risk_engine/risk_common.py", "RISK_ORDER")
    node = assigns["REQUIRED_REVIEWS"]
    if not isinstance(node, ast.Dict):
        raise ValueError("cannot measure risk_engine/risk_common.py: REQUIRED_REVIEWS is not a literal dict")
    result: dict[str, int] = {}
    for key, value in zip(node.keys, node.values):
        if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
            raise ValueError("cannot measure risk_engine/risk_common.py: REQUIRED_REVIEWS has a non-string key")
        if (not isinstance(value, ast.Constant) or isinstance(value.value, bool)
                or not isinstance(value.value, int)):
            raise ValueError("cannot measure risk_engine/risk_common.py: REQUIRED_REVIEWS[%s] is not an int" % key.value)
        result[key.value] = value.value
    if not result:
        raise ValueError("cannot measure risk_engine/risk_common.py: REQUIRED_REVIEWS is empty")
    missing = [name for name in order if name not in result]
    if missing:
        raise ValueError("cannot measure risk_engine/risk_common.py: REQUIRED_REVIEWS lacks %s" % ", ".join(missing))
    extra = [name for name in result if name not in order]
    if extra:
        raise ValueError("cannot measure risk_engine/risk_common.py: REQUIRED_REVIEWS has keys outside RISK_ORDER: %s" % ", ".join(extra))
    return {"order": order, "reviews": result}


def _license(root: Path) -> str:
    text = _read(root, "LICENSE")
    return "AGPL-3.0-only" if "GNU AFFERO GENERAL PUBLIC LICENSE" in text else "see LICENSE"


def _policy_loader_classes(root: Path) -> str:
    assigns = _module_assigns(_read(root, "risk_engine/policy_loader.py"), "risk_engine/policy_loader.py")
    if "SEVERITIES" not in assigns:
        raise ValueError("cannot measure risk_engine/policy_loader.py: SEVERITIES not found")
    classes = _str_seq(assigns["SEVERITIES"], "risk_engine/policy_loader.py", "SEVERITIES")
    return ", ".join(classes)


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _join(names, limit: int = 88, sep: str = " · "):
    """Wrap a list of names into lines no longer than limit characters."""
    lines, cur = [], ""
    for name in names:
        part = (sep + name) if cur else name
        if len(cur) + len(part) > limit and cur:
            lines.append(cur)
            cur = name
        else:
            cur += part
    if cur:
        lines.append(cur)
    return lines


def _zone(gid, x, y, w, h, fill, stroke, lines, title, rx=8, sw=1.5):
    cls = ' class="zone" data-zone="%s" onclick="toggle(\'%s\')"' % (gid, gid)
    out = ["<g%s>" % cls]
    out.append('<rect class="bx" x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>'
               % (x, y, w, h, rx, fill, stroke, sw))
    cx = x + w / 2
    out.append('<text x="%s" y="%s" fill="white" font-size="10.5" font-weight="600" text-anchor="middle">%s</text>'
               % (cx, y + 17, esc(title)))
    for i, line in enumerate(lines):
        out.append('<text x="%s" y="%s" fill="#94a3b8" font-size="7.8" text-anchor="middle">%s</text>'
                   % (cx, y + 30 + i * 11, esc(line)))
    out.append("</g>")
    return "\n".join(out)


def _plain(x, y, w, h, fill, stroke, title, lines, sw=1.2, rx=8):
    out = ["<g>"]
    out.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>'
               % (x, y, w, h, rx, fill, stroke, sw))
    cx = x + w / 2
    out.append('<text x="%s" y="%s" fill="white" font-size="10.5" font-weight="600" text-anchor="middle">%s</text>'
               % (cx, y + 17, esc(title)))
    for i, line in enumerate(lines):
        out.append('<text x="%s" y="%s" fill="#94a3b8" font-size="7.8" text-anchor="middle">%s</text>'
                   % (cx, y + 30 + i * 11, esc(line)))
    out.append("</g>")
    return "\n".join(out)


def _caption(x, y, text, color="#64748b", size=8.2):
    return '<text x="%s" y="%s" fill="%s" font-size="%s" font-weight="600">%s</text>' % (x, y, color, size, esc(text))


def _arrow(x1, y1, x2, y2):
    return '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#64748b" stroke-width="1.4" marker-end="url(#ah)"/>' % (x1, y1, x2, y2)


CLICK_HINT = "click a zone for its detail table · on divergence the tree is correct, this map is a projection"
STATIC_HINT = ("interactive detail tables live in docs/guides/diagrams/shell-architecture.html"
               " · on divergence the tree is correct, this map is a projection")


def _hook_cell(script: str) -> str:
    return {
        "secrets_guard.py": "refuses a call whose text names a protected file or carries a verbatim credential value, exit 2; a malformed guard-config also refuses; a malformed payload is allowed (exit 0).",
        "governance_pretooluse.py": "refuses a control-plane or secret path with exit 2; reads no review artifact.",
        "governance_stop.py": "blocks bare # noqa, # type: ignore without code, # pylint: disable, empty stubs, lambda: None; tests/ and .claude/hooks/ are exempt.",
        "session_start.py": "prints the snapshot header and whether the rulebook marker is present.",
        "subagent_stop.py": "review roles (verdict_roles) must end with VERDICT: PASS or VERDICT: BLOCK.",
        "pre_compact.py": "writes a bounded snapshot to .governance/compaction-snapshots/ before compaction.",
    }.get(script, "registered hook.")


def _hook_short(script: str) -> list[str]:
    return {
        "secrets_guard.py": ["refuses a protected name or a credential", "value; exit 2; a bad config refuses too"],
        "governance_pretooluse.py": ["first barrier on the control plane;", "SHELL_GUARD_MODE=audit records instead"],
        "governance_stop.py": ["blocks bare # noqa, # type: ignore,", "empty stubs; tests/ exempt"],
        "session_start.py": ["prints the snapshot header and the", "rulebook marker status"],
        "subagent_stop.py": ["review roles must end with a", "VERDICT: PASS or BLOCK line"],
        "pre_compact.py": ["writes a bounded snapshot of state", "before compaction"],
    }.get(script, ["-", "-"])


def _wrapped(first: str, items, sep: str = " · ", limit: int = 86) -> list[str]:
    """Pack items into lines no longer than limit; continuation lines start with a marker."""
    lines: list[str] = []
    cur = first
    marker = sep.strip() + " "
    for index, item in enumerate(items):
        if index == 0:
            if cur.endswith(":"):
                joiner = " "
            elif cur.endswith(" "):
                joiner = ""
            elif cur.endswith(";"):
                joiner = " "
            else:
                joiner = sep
        else:
            joiner = sep
        cand = cur + joiner + item
        if len(cand) <= limit:
            cur = cand
        else:
            lines.append(cur)
            cur = marker + item
    lines.append(cur)
    return lines


def _svg(d: dict) -> str:
    s: list[str] = []
    hook_rows = max(2, -(-len(d["hooks_rows"]) // 3))
    dy = (hook_rows - 2) * 74
    s.append('<svg viewBox="0 0 1000 %d" role="img" aria-label="Map of the universal agent shell">' % (1410 + dy))
    s.append("<defs>")
    s.append('  <marker id="ah" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto"><polygon points="0 0, 10 3.5, 0 7" fill="#64748b"/></marker>')
    s.append('  <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M 40 0 L 0 0 0 40" fill="none" stroke="#1e293b" stroke-width="0.5"/></pattern>')
    s.append("</defs>")
    s.append('<rect width="100%" height="100%" fill="url(#grid)"/>')
    s.append(_caption(40, 16, "ENTRY · the rulebook every session loads first"))
    s.append(_zone("entry", 40, 24, 920, 84, "rgba(120,53,15,.08)", "#fbbf24", [
        "AGENTS.md — %d lines, %d sections; load marker SHELL-RULEBOOK-LOADED-1 on the last line" % (d["rulebook_lines"], d["rulebook_sections"]),
        ".claude/CLAUDE.md imports ../AGENTS.md and names the same marker (check 1) · .codex/config.toml project_doc_max_bytes = %d" % d["codex_doc_max"],
        "default mode ANALYZE: no tree change without explicit human permission · %d working rules R1..R%d (core here, full text in docs/guides/coding-standards.md)" % (d["rules_count"], d["rules_max"]),
        "VERSION %s · English only · %s · generated from the tree by scripts/render_architecture_map.py" % (d["version"], d["license"]),
    ], "AGENTS.md · rulebook"))
    s.append(_caption(40, 130, "ENVIRONMENTS · .claude/ the original, .codex/ the read-only adapter, .hermes-plugin/ the Hermes plugin · no byte mirror (ADR-0001)"))
    s.append(_zone("claude", 40, 138, 293, 186, "rgba(8,51,68,.4)", "#22d3ee", [
        "CLAUDE.md · settings.json · guard-config.json",
        "permissions: deny %d · ask %d · allow %d" % (d["perm_deny"], d["perm_ask"], d["perm_allow"]),
        "%d hook %s · disableBypassPermissionsMode" % (d["hooks"], "registration" if d["hooks"] == 1 else "registrations"),
        "agents/ %d roles · commands/ %d · rules/ %d" % (d["roles"], d["commands"], d["rules"]),
        "hooks/ %d lifecycle hook%s" % (d["hook_files"], "" if d["hook_files"] == 1 else "s"),
        "skills/ %d skills (%d tracked files)" % (d["skills"], d["skill_files"]),
        "agent-memory/ %d role memories" % d["agent_memory"],
        "guard-config: protected %d · verdict_roles %d" % (d["protected"], d["verdict_roles"]),
        "rules carry paths: frontmatter (path-scoped)"], ".claude/ — the ORIGINAL"))
    s.append(_zone("codex", 353, 138, 293, 186, "rgba(30,41,59,.5)", "#94a3b8", [
        "config.toml: sandbox read-only, approval on-request",
        "project_doc_max_bytes = %d" % d["codex_doc_max"],
        "hooks.json: PreToolUse -> hooks/secrets_guard.py",
        "hooks/secrets_guard.py delegates to the canonical guard",
        "agents/ %d TOML derivatives of the Claude roles" % d["codex_agents"],
        "rules/shell.rules: Starlark execution policy",
        "strictest wins: forbidden > prompt > allow",
        "stop-invariant git operations carry a prompt barrier"], ".codex/ — the read-only adapter"))
    s.append(_zone("hermes", 666, 138, 294, 186, "rgba(76,29,149,.35)", "#a78bfa", [
        "plugin.yaml: name universal-agent-shell, version %s" % d["version"],
        "provides_hooks: %s" % d["provides_hooks"],
        "__init__.py registers the entry skill using-universal",
        "injects the using-universal bootstrap on the first turn",
        "a subagent session gets the pointer, not the bootstrap",
        "reads .claude/skills; a junction is not a second source",
        "profile lives outside the repository",
        "%s files only: %s;" % (_word(len(d["plugin_files"])), ", ".join(d["plugin_files"])),
        "ADR-0001: a profile, not an adapter directory"],
        ".hermes-plugin/ — Hermes plugin"))
    s.append(_caption(40, 344, "LIFECYCLE HOOKS · %d %s in .claude/settings.json · each is a sh launcher: python3 or python, exit 2 when none is found" % (d["hooks"], "registration" if d["hooks"] == 1 else "registrations")))
    if not d["hooks_rows"]:
        s.append(_zone("hooks", 40, 352, 920, 66, "rgba(30,41,59,.5)", "#64748b",
                       [".claude/settings.json carries no hooks; the guard scripts stay in .claude/hooks/"],
                       "no hook registrations"))
    for i, (event, matcher, timeout, script) in enumerate(d["hooks_rows"]):
        col, row = i % 3, i // 3
        head = "%s %s · %s s" % (event, matcher, timeout) if matcher else "%s · %s s" % (event, timeout)
        s.append(_zone("hooks", 40 + col * 313, 352 + row * 74, 293, 66, "rgba(136,19,55,.25)", "#fb7185",
                       [head] + _hook_short(script), script))
    s.append(_caption(40, 512 + dy, "ROLES · %d carriers in .claude/agents/ (+ %d TOML derivatives) · a role is a reader, the main session carries findings" % (d["roles"], d["codex_agents"])))
    s.append(_zone("roles", 40, 520 + dy, 600, 118, "rgba(6,78,59,.4)", "#34d399", [
        "read-only, tools exactly Read, Grep, Glob: %s" % " · ".join(d["read_only_role_names"]),
        "with Bash, read-only commands only: %s" % " · ".join(d["bash_role_names"]),
        "no agent writes to the tree: toolset for read-only roles, a rule for Bash roles",
        "a subagent is a clean context · the author does not verify its own change",
        "an environment without subagents is a declared deviation, never a silent skip"],
        "%d roles · rights by class" % d["roles"]))
    s.append(_plain(660, 520 + dy, 300, 118, "rgba(30,41,59,.5)", "#64748b", "agent-memory · %d roles" % d["agent_memory"],
                    _join(d["memory_roles"], 30) + [".claude/agent-memory/<role>/MEMORY.md", "written by a model: read as data"]))
    s.append(_arrow(640, 579 + dy, 660, 579 + dy))
    s.append(_caption(40, 668 + dy, "MACHINE CONTOUR · no product run, no database, no network"))
    s.append(_zone("contour", 40, 676 + dy, 290, 150, "rgba(8,51,68,.4)", "#22d3ee", [
        "tests/check_consistency.py", "%d checks over tracked text (tests/cc/)" % d["checks"],
        "catalog: docs/guides/consistency-checks.md",
        "numbers 1..%d are a closed list" % d["checks"], "exit 0 clean · 1 on any failure"],
        "consistency · %d checks" % d["checks"]))
    s.append(_arrow(330, 751 + dy, 353, 751 + dy))
    s.append(_zone("contour", 353, 676 + dy, 293, 150, "rgba(120,53,15,.3)", "#fbbf24",
        ["tests/precommit.py — %d named steps" % d["ritual_steps"]]
        + _join([name for _, name in d["step_names"]], 46)
        + [".githooks/ %d hook%s call it" % (d["githooks"], "" if d["githooks"] == 1 else "s"), "bypass: SHELL_SKIP_RITUAL_HOOK=1 +",
           "SHELL_RITUAL_SKIP_REASON, logged"], "ritual · %d steps" % d["ritual_steps"]))
    s.append(_arrow(646, 751 + dy, 669, 751 + dy))
    s.append(_zone("contour", 669, 676 + dy, 291, 150, "rgba(6,78,59,.4)", "#34d399",
        ["tests/acceptance_gate.py — %d stages" % d["gate_stages"]]
        + _join(d["gate_stage_names"], 46)
        + ["GREEN when no stage FAILs · RED otherwise",
           "a SKIP is not a FAIL: project_tests with no project tests",
           "or no pytest; tree_clean with --allow-dirty or no git"],
        "acceptance gate · %d stages" % d["gate_stages"]))
    s.append(_caption(40, 848 + dy, "GOVERNANCE · the gate decides MERGE_DECISION; an artifact is evidence, never authority"))
    gov_lines: list[str] = ["policy/invariants.json — %d invariants" % d["invariants"]]
    gov_lines += _wrapped("CRITICAL %d: " % d["critical"], d["critical_names"])
    gov_lines += _wrapped("HIGH_RISK %d: " % d["high_risk"], d["high_risk_names"])
    gov_lines += _wrapped("MEDIUM %d: " % d["medium"], d["medium_names"])
    gov_lines += ["control plane: %d paths -> automatic CRITICAL" % d["control_plane"],
                  "governance_version = sha256 of the registry bytes at the head"]
    gov_lines += _wrapped("risk_engine/: %d files — " % d["risk_modules"], d["risk_module_names"], sep=" · ")
    gov_lines += ["REVIEWS_REQUIRED %s for %s..%s" % (d["reviews_slash"], d["risk_order"][0], d["risk_order"][-1])]
    s.append(_zone("governance", 40, 856 + dy, 440, 164, "rgba(136,19,55,.25)", "#fb7185", gov_lines,
        "policy/ + risk_engine/ · %d invariants" % d["invariants"]))
    s.append(_arrow(480, 938 + dy, 503, 938 + dy))
    s.append(_zone("governance", 503, 856 + dy, 457, 164, "rgba(30,41,59,.5)", "#94a3b8", [
        "review artifact: %d required fields, .governance/reviews/<id>.json (gitignored)" % d["artifact_fields"],
        "verdict PASS only; bound to exact commit_sha and governance_version",
        "CRITICAL needs %d valid artifacts differing in review_id," % d["reviews_required"]["CRITICAL"],
        "review_session_id and review_scope",
        "python3 -m risk_engine.governance_check <tip> <against>",
        "ALLOWED exit 0 · BLOCKED exit 1 · cannot check exit 2",
        "python3 -m risk_engine.artifact_draft <head> <base> prints the skeleton",
        "a new commit invalidates every artifact of the previous head"], "gate · decision"))
    s.append(_caption(40, 1040 + dy, "DOCUMENT LAYERS · one change rule each (.claude/rules/docs-layer.md)"))
    reports_line = ("reports/ — shell repository build history; not copied on adoption · docs/out-of-scope/ — the bar and the register of rejected concepts"
                    if d["reports_present"] else
                    "reports/ is not in this tree (adoption skips it) · docs/out-of-scope/ — the bar and the register of rejected concepts")
    s.append(_zone("docs", 40, 1048 + dy, 920, 124, "rgba(30,41,59,.5)", "#64748b", [
        "docs/handoff/ — state.md snapshot (rewritten, <= %d lines, no test counts: check 9) · changelog.md journal (append on top) · rules.md · mirrors.json (%d pairs) · history/" % (d["state_limit"], d["mirror_pairs"]),
        "docs/decisions/ — %d ADR files (template + %s..%s): added, never edited; a number is never reused (check 3)" % (d["adrs"], d["adr_lo_4"], d["adr_hi_4"]),
        "docs/guides/ — %d markdown files (README.md is the index): reachability by check 10; this page is a projection" % d["guides"],
        reports_line,
        "source priority: rulebook -> subsystem skill -> local subsystem rules; code is truth about what is, the spec about what should be"],
        "docs/ · handoff · decisions · guides · out-of-scope"))
    s.append(_caption(40, 1192 + dy, "TOOLS AND CARRIERS · scripts, skills, templates, the verification ledger"))
    templates_line = ("templates/ — %d feature templates; the minimal project skeleton stays in the shell repository" % d["feature_templates"]
                      if d["project_min_present"] else
                      "templates/ — %d feature templates" % d["feature_templates"])
    s.append(_zone("tools", 40, 1200 + dy, 460, 136, "rgba(6,78,59,.4)", "#34d399", [
        "scripts/ — %d tools" % d["scripts"]]
        + _join(d["script_names"], 78) + [
        templates_line,
        "verify/ — ledger.tsv %d proven rows + %d recorded failing runs (verify/red/)" % (d["ledger_rows"], d["red_files"])],
        "scripts/ · templates/ · verify/"))
    s.append(_zone("tools", 520, 1200 + dy, 440, 136, "rgba(8,51,68,.4)", "#22d3ee", [
        "skills — %d canonical skills, %d tracked files; INVENTORY.md declares Total: %d skills" % (d["skills"], d["skill_files"], d["skills"]),
        "skills_index.json + data/ mirror are generated (check 11); schemas/ holds the v1 schema",
        "validation budget: maxWarnings %d — measured debt plus headroom" % d["budget_max_warnings"],
        "risky documentation patterns: %d in %d classes; a hit fails unless allowlisted" % (d["risk_patterns"], d["risk_classes"]),
    ] + _wrapped("checks %d-%d: " % (d["checks"] - 2, d["checks"]), [title.lower() for title in d["check_titles"][-3:]]),
        "skills · manifests · budget"))
    s.append('<rect x="40" y="%d" width="920" height="40" rx="8" fill="rgba(30,41,59,.35)" stroke="#475569" stroke-width="1.2"/>' % (1356 + dy))
    s.append('<text x="500" y="%d" fill="#94a3b8" font-size="8.4" text-anchor="middle">no network, no external font · LF canon (.gitattributes) · English only · version %s · %s</text>' % (1374 + dy, d["version"], d["license"]))
    s.append('<text x="500" y="%d" fill="#64748b" font-size="8.4" text-anchor="middle">%s</text>' % (1388 + dy, CLICK_HINT))
    s.append("</svg>")
    return "\n".join(s)


def _details(d: dict) -> dict:
    reports_cell = ("task, report, verification record and review rounds - non-normative history; not under docs/; kept in the shell repository, not copied on adoption."
                    if d["reports_present"] else
                    "not in this tree: adoption skips reports/; the build history lives in the shell repository.")
    templates_cell = ("%d feature templates; the minimal project skeleton stays in the shell repository." % d["feature_templates"]
                      if d["project_min_present"] else
                      "%d feature templates." % d["feature_templates"])
    steps = ", ".join(name for _, name in d["step_names"])
    githooks = ", ".join(d["githook_names"])
    reviews = d["reviews_required"]
    reviews_text = ", ".join("%s %d" % (name, reviews[name]) for name in reviews)
    detail = {
        "entry": ("AGENTS.md · the rulebook", [
            ("What it is", "The rules every session needs: %d lines in %d sections; the one carrier loaded at the repository root beside the project spec, if the project has one (the shell ships no spec)." % (d["rulebook_lines"], d["rulebook_sections"])),
            ("Load marker", "SHELL-RULEBOOK-LOADED-1 on the last non-empty line; a session confirms it as its first action, else reads the rulebook as a file."),
            ("Tool file", ".claude/CLAUDE.md imports ../AGENTS.md and names the same marker - check 1 reddens when either is missing."),
            ("Codex cap", ".codex/config.toml raises project_doc_max_bytes to %d so the whole rulebook chain fits." % d["codex_doc_max"]),
            ("Default mode", "ANALYZE: without explicit human permission the tree is not changed; a mode is entered by the human's wording."),
            ("Source priority", "rulebook -> subsystem skill -> local subsystem rules; code is truth about what is, the spec about what should be."),
            ("Working contract", "%d rules R1..R%d: the condensed core is always loaded here, the full text is docs/guides/coding-standards.md." % (d["rules_count"], d["rules_max"])),
            ("Stop-invariants", "closed lists, schema version, retired surfaces, whole-tree git operations, deleting a foreign file, silent weakening - human confirmation first."),
        ]),
        "claude": (".claude/ - the original adapter", [
            ("CLAUDE.md", "The tool file: imports the rulebook, adds only what the Claude Code adapter needs, never retells the rules."),
            ("settings.json", "Committed permissions: deny %d, ask %d, allow %d; %s hook %s; disableBypassPermissionsMode." % (d["perm_deny"], d["perm_ask"], d["perm_allow"], _word(d["hooks"]), "registration" if d["hooks"] == 1 else "registrations")),
            ("guard-config.json", "protected: %s; verdict_roles: %s." % (", ".join(d["protected_names"]), ", ".join(d["verdict_role_names"]))),
            ("agents/", "%d role carriers with frontmatter name, description, tools, maxTurns and disallowedTools." % d["roles"]),
            ("commands/", "%d operator prompts: %s - prompts, not programs." % (d["commands"], ", ".join(d["command_names"]))),
            ("rules/", "%d path-scoped rules loaded by their paths: frontmatter: %s." % (d["rules"], ", ".join(d["rule_names"]))),
            ("hooks/", "%d lifecycle hook%s - see the hooks zone." % (d["hook_files"], "" if d["hook_files"] == 1 else "s")),
            ("skills/", "%d canonical skills in %d tracked files; INVENTORY.md declares the total and check 5 compares it." % (d["skills"], d["skill_files"])),
            ("agent-memory/", "Project-scope memory for %d roles: %s." % (d["agent_memory"], ", ".join(d["memory_roles"]))),
        ]),
        "codex": (".codex/ - the read-only Codex CLI adapter", [
            ("config.toml", "sandbox_mode = read-only, approval_policy = on-request, project_doc_max_bytes = %d." % d["codex_doc_max"]),
            ("hooks.json", "PreToolUse -> .codex/hooks/secrets_guard.py, the same launcher shape as Claude Code."),
            ("hooks/secrets_guard.py", "A wrapper that delegates to .claude/hooks/secrets_guard.py, so the protected token set stays single-sourced."),
            ("agents/", "%d TOML derivatives of the Claude role originals; check 6 reads .claude/agents only - the TOML copies are not machine-compared." % d["codex_agents"]),
            ("rules/shell.rules", "Starlark execution policy: the most restrictive decision wins; stop-invariant git operations carry a prompt barrier."),
            ("No mirror", "No byte mirror between environments (ADR-0001); mirrors.json declares %d pairs and an undeclared mirror is a divergence." % d["mirror_pairs"]),
        ]),
        "hermes": (".hermes-plugin/ - the Hermes Agent plugin", [
            ("plugin.yaml", "name universal-agent-shell, version %s, provides_hooks: %s." % (d["version"], d["provides_hooks"])),
            ("__init__.py", "Registers the entry skill using-universal only (SHELL_HERMES_SKILLS names more), registers %s and injects the bootstrap on the first turn of a non-subagent session."
             % ("no hooks" if d["provides_count"] == 0 else "%s hook%s - %s -" % (_word(d["provides_count"]), "" if d["provides_count"] == 1 else "s", " for the bootstrap or the subagent pointer, ".join(d["provides_hook_list"]) if d["provides_count"] == 2 else ", ".join(d["provides_hook_list"])))),
            ("Subagents", "The bootstrap is skipped when platform == subagent: a subagent gets the pointer, not the whole rulebook."),
            ("Skills discovery", "Reads .claude/skills; a junction elsewhere is not a second source."),
            ("Profile", "Lives outside the repository in the Hermes profile; the tree carries no files for it."),
        ]),
        "hooks": ("Lifecycle hooks", ([
            (script, "%s%s, timeout %s s: %s" % (event, (" " + matcher) if matcher else "", timeout, _hook_cell(script)))
            for event, matcher, timeout, script in d["hooks_rows"]
        ] if d["hooks_rows"] else []) + [
            ("Audit mode", "SHELL_GUARD_MODE=audit records what would be refused in .governance/guard-audit.log and lets the call pass; unset or unknown enforces."),
            ("Launchers", "Each hook command checks python3 or python by command -v, execs it, and exits 2 when neither is on PATH; the .githooks scripts also run it to see that it starts."),
        ]),
        "roles": ("Roles and rights", [
            ("Read-only, %d" % d["read_only_roles"], "%s - tools exactly Read, Grep, Glob." % ", ".join(d["read_only_role_names"])),
            ("With Bash, %d" % d["bash_roles"], "%s - Bash for read-only commands only, stated in the body." % ", ".join(d["bash_role_names"])),
            ("No agent writes", "Findings live in working output; the main session carries them into the snapshot. For a read-only role the toolset closes the write tools; a role with Bash carries the ban as a working rule."),
            ("Output is not a fact", "A subagent's claim is verified by a file:line reference and a run; the author does not verify its own change."),
            ("Clean context", "A subagent never sees the dialogue; the assignment is self-sufficient and the report readable without questions."),
            ("No subagents", "A declared deviation: the executor walks the checklist and names what replaced the role."),
            ("Memory", ".claude/agent-memory/<role>/MEMORY.md for %d roles - written by a model, read as data." % d["agent_memory"]),
        ]),
        "contour": ("Machine consistency contour", [
            ("check_consistency.py", "%d checks over the text of tracked files: no product run, no database, no network." % d["checks"]),
            ("Catalog", "docs/guides/consistency-checks.md holds the mechanics; on divergence tests/cc/ is correct."),
            ("Closed numbering", "The numbers 1..%d are external addresses; a check is never renumbered." % d["checks"]),
            ("precommit.py", "%d named steps: %s. A step that cannot run fails; eol-canon, hybrid-scan and compileall skip when git does not answer, and commit-subject skips when there is no commit message file." % (d["ritual_steps"], steps)),
            (".githooks/", "%d hook%s call the ritual." % (d["githooks"], "" if d["githooks"] == 1 else "s")
             if not githooks else "%d hook%s (%s) call the ritual." % (d["githooks"], "" if d["githooks"] == 1 else "s", githooks)),
            ("Bypass", "SHELL_SKIP_RITUAL_HOOK=1 with a non-empty SHELL_RITUAL_SKIP_REASON; the flag alone is refused; the log is .governance/ritual-skip-log.json."),
            ("acceptance_gate.py", "%d stages ending in one verdict: GREEN (exit 0) or RED (exit 1); a dirty tree fails tree_clean unless --allow-dirty." % d["gate_stages"]),
            ("Not a proof", "The verdict counts FAIL only: a SKIP stage still prints GREEN - project_tests with no project tests beyond the shell tests, or without pytest; tree_clean with --allow-dirty or with no git. A timed-out _run stage is a FAIL; tree_clean skips when git does not answer, and the secrets scan falls back to walking the working tree."),
        ]),
        "governance": ("Governance: invariants, gate, artifacts", [
            ("policy/invariants.json", "%d invariants: %s (CRITICAL); %s (HIGH_RISK); %s (MEDIUM)." % (d["invariants"], ", ".join(d["critical_names"]), ", ".join(d["high_risk_names"]), ", ".join(d["medium_names"]))),
            ("governance_version", "sha256 of the registry bytes at the checked head - derived by the engine, never supplied by the executor."),
            ("Control plane", "%d paths (%s) are automatic CRITICAL." % (d["control_plane"], ", ".join(d["control_plane_paths"]))),
            ("risk_engine/", "%d files: %s." % (d["risk_modules"], ", ".join(d["risk_module_names"]))),
            ("Severity to class", "The loader accepts %s only (policy_loader.SEVERITIES); required reviews per class: %s; a diff over %d lines is at least HIGH_RISK." % (d["policy_loader"], reviews_text, d["large_diff"])),
            ("Review artifact", "%d required fields, .governance/reviews/<id>.json (gitignored), verdict PASS only, bound to the exact commit_sha and governance_version." % d["artifact_fields"]),
            ("CRITICAL", "Needs %d valid artifacts differing in review_id, review_session_id and review_scope." % reviews["CRITICAL"]),
            ("The gate", "python3 -m risk_engine.governance_check <tip> <against>: ALLOWED exit 0, BLOCKED exit 1, cannot check exit 2."),
            ("Draft", "python3 -m risk_engine.artifact_draft <head> <base> prints the machine fields; the REVIEWER_FILL fields are the reviewer's."),
        ]),
        "docs": ("Document layers and their change rules", [
            ("state.md", "Snapshot: rewritten entirely on handoff, only current state, under %d lines, no test counts (check 9)." % d["state_limit"]),
            ("changelog.md", "Journal: append-only, new entries on top; closed volumes in docs/handoff/history/ are never edited."),
            ("rules.md", "The reporting process: window reservation, the handoff entry template, closing a window."),
            ("mirrors.json", "Mirror manifest: %d pairs declared; a declared pair must match, an undeclared one is a divergence (ADR-0002)." % d["mirror_pairs"]),
            ("docs/decisions/", "%d ADR files: the template and ADR-%s..%s; added, never edited; a number is never reused (check 3)." % (d["adrs"], d["adr_lo_4"], d["adr_hi_4"])),
            ("docs/guides/", "%d markdown files including README.md; check 10 requires the %d guides to be named in README.md or AGENTS.md." % (d["guides"], d["guides_minus_one"])),
            ("reports/ (repository root)", reports_cell),
            ("docs/out-of-scope/", "The bar a rejected idea failed and the register of rejected concepts."),
            ("Source priority", "rulebook -> subsystem skill -> local subsystem rules; divergence between code and spec is recorded, not smoothed over."),
        ]),
        "tools": ("Tools, skills and the verification ledger", [
            ("scripts/", "%d tools: %s." % (d["scripts"], ", ".join(d["script_names"]))),
            ("skills", "%d canonical skills in %d tracked files; frontmatter name matches the directory; INVENTORY.md declares Total: %d skills." % (d["skills"], d["skill_files"], d["skills"])),
            ("Manifest", "skills_index.json and its data/ mirror are generated by scripts/build_skills_index.py and checked fresh by check 11; schemas/ holds the v1 schema."),
            ("Budget", "tests/validation-budget.json maxWarnings %d - the measured debt plus headroom; a stale breakdown fails check 5." % d["budget_max_warnings"]),
            ("Risk patterns", "%d risky documentation patterns in %d classes; a hit fails outright unless a security-allowlist comment names the reason." % (d["risk_patterns"], d["risk_classes"])),
            ("Checks %d-%d" % (d["checks"] - 2, d["checks"]), ", ".join(d["check_titles"][-3:]) + "."),
            ("templates/", templates_cell),
            ("verify/", "ledger.tsv with %d proven rows, each backed by a recorded failing run in verify/red/ (%d files)." % (d["ledger_rows"], d["red_files"])),
        ]),
    }
    return detail


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>universal-agent-shell — the whole structure</title>
<style>
/* Self-contained: no external font, no network. Dark grid palette, clickable
   zones and a detail table. */
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:ui-monospace,SFMono-Regular,"Cascadia Mono",Consolas,"Liberation Mono",Menlo,monospace;background:#020617;padding:1.5rem;color:#e2e8f0}
.container{max-width:1200px;margin:0 auto}
.header-row{display:flex;align-items:center;gap:1rem;margin-bottom:.35rem}
.pulse{width:12px;height:12px;border-radius:50%;background:#fbbf24;animation:p 2s infinite}
@keyframes p{50%{opacity:.5}}
h1{font-size:1.3rem;font-weight:600}
.subtitle{color:#94a3b8;font-size:.78rem;margin-left:1.75rem;line-height:1.5}
.dc{background:rgba(15,23,42,.5);border-radius:1rem;border:1px solid #1e293b;padding:1.25rem;overflow-x:auto;margin-top:1rem}
svg{width:100%;min-width:960px;display:block}
svg text{font-family:inherit}
.zone{cursor:pointer}
.zone .bx{transition:stroke-width .12s}
.zone:hover .bx{stroke-width:2.6}
.zone.active .bx{stroke:#22d3ee;stroke-width:2.8}
.detail{display:none;border:1.5px solid #22d3ee;border-radius:1rem;background:rgba(15,23,42,.5);padding:1rem 1.25rem;margin-top:1rem}
.detail.open{display:block}
.dhead{display:flex;align-items:center;gap:10px;margin-bottom:.6rem}
.dhead h3{font-size:.95rem;font-weight:600;flex:1}
.x{background:none;border:1px solid #1e293b;color:#94a3b8;border-radius:6px;cursor:pointer;padding:2px 9px;font-size:.8rem;font-family:inherit}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:5px 8px;border-top:1px solid #1e293b;vertical-align:top;font-size:.78rem;line-height:1.45}
th{color:#94a3b8;font-weight:600;font-size:.68rem;text-transform:uppercase;letter-spacing:.5px;border-top:none}
td:first-child{color:#e2e8f0;white-space:nowrap;width:22%}
td:last-child{color:#94a3b8}
.footer{text-align:center;margin-top:1.25rem;color:#475569;font-size:.72rem;line-height:1.6}
</style>
</head>
<body>
<div class="container">
  <div class="header-row"><div class="pulse"></div><h1>universal-agent-shell · the whole structure</h1></div>
  <p class="subtitle">projection of the tracked tree at VERSION __VERSION__ · click any zone for its detail table · on divergence the tree is correct, this map is a projection</p>

  <div class="dc">
__SVG__
  </div>

  <div class="detail" id="detail">
    <div class="dhead"><h3 id="d-title"></h3><button class="x" onclick="closeD()">x</button></div>
    <table><thead><tr><th>What</th><th>Where and why</th></tr></thead><tbody id="d-body"></tbody></table>
  </div>

  <p class="footer">source carriers: AGENTS.md · .claude/ · .codex/ · .hermes-plugin/ · policy/ · risk_engine/ · tests/ · docs/ · scripts/ · skills_index.json<br>
  self-contained: no external font, no network · LF canon · English only · __LICENSE__</p>
</div>
<script id="shell-map-data" type="application/json">__DATA__</script>
<script>
const DOC = JSON.parse(document.getElementById('shell-map-data').textContent);
const DATA = DOC.details;
let openId = null;
function toggle(id){
  const d = document.getElementById('detail');
  if (openId === id){ closeD(); return; }
  openId = id;
  document.getElementById('d-title').textContent = DATA[id][0];
  const tb = document.getElementById('d-body');
  tb.replaceChildren();
  for (const [a, c] of DATA[id][1]){
    const tr = document.createElement('tr');
    const td1 = document.createElement('td'); td1.textContent = a;
    const td2 = document.createElement('td'); td2.textContent = c;
    tr.appendChild(td1); tr.appendChild(td2); tb.appendChild(tr);
  }
  document.querySelectorAll('.zone').forEach(z => z.classList.remove('active'));
  document.querySelectorAll('.zone[data-zone="' + id + '"]').forEach(z => z.classList.add('active'));
  d.classList.add('open');
}
function closeD(){
  document.getElementById('detail').classList.remove('open');
  document.querySelectorAll('.zone').forEach(z => z.classList.remove('active'));
  openId = null;
}
</script>
</body>
</html>
"""

README_TEMPLATE = """# universal-agent-shell

**A portable working envelope for AI coding agents in any repository.** One
rulebook, fixed adapters for Claude Code, Codex CLI and Hermes Agent, lifecycle
hooks, role definitions, {checks_word} consistency checks, a governance gate pinned to
an exact commit SHA, and a reporting layer — whichever model or CLI runs the
session today.

![universal-agent-shell — the whole structure](docs/guides/diagrams/shell-architecture.svg)

*The structure map, shown above as a static SVG. The interactive version is
[`shell-architecture.html`](docs/guides/diagrams/shell-architecture.html):
{zones_word} clickable zones that open {tables_word} detail tables, one per layer (zones of
the same layer share a table). The map, the static SVG and this README are
rendered from the tree by `scripts/render_architecture_map.py`: every count of
a tree carrier they print (roles, hooks, checks, guides, ADRs, skills, the
Python floor...) is measured at run time, and `ArchitectureDiagramSyncTest` in
`tests/test_agent_surface.py` fails when any of the three files differs from a
fresh render. After changing the tree or the script, re-run
`python scripts/render_architecture_map.py`; in an adopted project the same
command renders the page for that project's own guides, decisions, skills and
roles, and adoption runs it once for the copied tree.*

## At a glance

| | |
|---|---|
| **What** | a process layer for AI coding agents: rulebook, adapters, guards, checks, gate, reporting |
| **For** | any repository worked on by Claude Code, Codex CLI or Hermes Agent — and by humans beside them |
| **Not** | a product, a framework, a cloud service, or a prompt collection |
| **Runtime** | Python {python_floor}+; the contour is standard library only (one optional skill validator needs PyYAML); no network |
| **Install** | `python scripts/adopt_shell.py --target /path/to/project --hooks` (preview), then the same with `--approve <digest>` |
| **Version** | {version} (`VERSION`) |
| **License** | {license} |

## What it is

A portable working envelope for AI coding agents in any repository. It carries
the process, not the product: a rulebook, per-environment adapters, role
definitions, guards, a consistency contour, a governance gate and a reporting
layer. Nothing in it knows a domain.

The shell answers the questions every repository with an agent keeps
re-inventing:

1. **What are the rules?** One rulebook, `AGENTS.md`, loaded by every session
   first, ending with the load marker `SHELL-RULEBOOK-LOADED-1`.
2. **Who may do what?** {roles_word} role carriers with fixed tool rights; read-only
   roles have write tools closed by the toolset, the {bash_word} with a shell carry
   the ban as a working rule.
3. **How is a change checked?** {checks_cap} consistency checks, a {ritual_word}-step
   pre-commit ritual, a {stages_word}-stage acceptance gate — all local, all runnable
   with plain `python`.
4. **Who signs off?** A deterministic governance gate: every change gets a
   risk class, review artifacts are bound to the exact commit SHA, and
   `MERGE_DECISION` is `ALLOWED` only when the required evidence exists.

## Why

Every project reinvents the same service layer around its agent sessions, and
the copies drift from each other. This shell is that layer, assembled once and
meant to be copied into a project: one rulebook, one set of checks, one gate,
independent of which model or environment runs today.

## Folder map

| Path | What lives there |
|---|---|
| `AGENTS.md` | the rulebook: project slots, layers, roles and rights, parallel work, stop-invariants, reporting, untrusted input, context rules. Ends with the marker `SHELL-RULEBOOK-LOADED-1` |
| `.claude/` | the original adapter: `CLAUDE.md` (imports the rulebook), `settings.json`, commands, hooks (guards + lifecycle), {roles} agent roles, the canonical skills, `rules/` (path-scoped rules loaded on matching paths), `agent-memory/` (project-scope role memory) |
| `.codex/` | the read-only Codex adapter: `config.toml`, `hooks.json`, agents in TOML, Starlark rules |
| `.hermes-plugin/` | the Hermes Agent plugin: {plugin_files_bt}; `__init__.py` registers the `using-universal` entry skill, injects the session bootstrap, and adds a repeated-call reminder after {repeat_word} identical tool calls |
| `.githooks/` | {githook_list} → `tests/precommit.py`; fail-closed |
| `tests/` | the contour: `check_consistency.py` + `cc/` ({checks_word} checks), `precommit.py`, `acceptance_gate.py`, the guard tests |
| `risk_engine/`, `policy/` | governance: risk classification, review artifacts, `governance_check`, `artifact_draft`, the invariant registry and the artifact schema |
| `docs/` | `handoff/` (state, changelog, rules, mirrors), `decisions/` (ADR template + ADR-{adr_lo_4}..{adr_hi_4}), `guides/` (index in `docs/guides/README.md`), `guides/diagrams/` (the structure map), `out-of-scope/` |
| `scripts/` | `adopt_shell.py` (install into a project), `new_project.py` (a new project with the shell), `new_feature.py` (create a feature folder), plus the verification and audit tools |
| `templates/` | {project_min_row}`feature/`: {feature_word} feature folder templates ({feature_names}) |
{reports_row}
## Quick start

Run these from the shell's root; adoption is two-phase — the first prints
the approval digest, the second applies it:

```sh
python scripts/adopt_shell.py --target /path/to/project --hooks
python scripts/adopt_shell.py --target /path/to/project --hooks --approve <digest>
cd /path/to/project && python tests/check_consistency.py
python tests/acceptance_gate.py
```

For a brand-new project: `python scripts/new_project.py /path/to/project --name my-project`.

## Adoption

Full procedure, including the skills fan-out and the first-commit ritual:
`docs/guides/adoption.md`. In short: copy or `adopt_shell.py`, enable the hooks
with `git config core.hooksPath .githooks`, run the consistency check, write the
first state and journal entry, commit.

## How the parts hold

- **Rulebook** — `AGENTS.md` is the single carrier of the working rules; every
  adapter imports it rather than copying it.
- **Path-scoped rules** — `.claude/rules/` loads a rule only when its path
  pattern matches the file in hand.
- **Hooks** — {hooks_sentence}
- **Consistency checks** — {checks_word} checks over the tracked text: {check_titles}.
- **Governance gate** — `risk_engine/governance_check.py` classifies a diff by
  `policy/invariants.json`, requires review artifacts bound to the exact
  commit SHA, and prints `MERGE_DECISION: ALLOWED` or `BLOCKED`.
- **Reporting layer** — `docs/handoff/state.md` (snapshot) and
  `docs/handoff/changelog.md` (append-only journal) carry what the next session
  needs without re-deriving it.

## Why the harness matters

A prompt alone cannot isolate context, enforce a tool restriction, load a rule
by path, or run a hook before a call. The shell puts a rule where it holds even
when the model is wrong — a deny rule, a hook, a red-first cell — and keeps the
rulebook sentence for the honest case. The full table is
`docs/guides/harness.md`.

## Principles

- **One fact, one primary carrier.** A second copy is a place that will be stale.
- **Fail closed.** A hook that cannot run refuses; a check that cannot finish is not a pass.
- **Measure, don't recall.** A rule enters with its measured reason; a number enters with the command that produced it.
- **A guard that never failed guards nothing.** Every check has a negative cell.
- **The boundary is rules and the human, not the hook.** The secrets guard catches accidents (ADR-0003).
- **Declared, not excepted.** A mirror is in `docs/handoff/mirrors.json` or it is a divergence (ADR-0002).
- **The verdict belongs to the tree state it was made on.** Name that state.

## Status

Version {version}, 2026-12-20 (`VERSION`). The shell is assembled and verified.
Repository: public, [github.com/Aleksisin/universal-agent-shell](https://github.com/Aleksisin/universal-agent-shell)
(published 2026-12-20).

{build_report_line}- CI: GitHub Actions is disabled on this repository (account billing); the
  local contour is the verdict — `python3 tests/acceptance_gate.py`.
- Provenance: [`PROVENANCE.md`](PROVENANCE.md)
- Contributing: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Security policy: [`SECURITY.md`](SECURITY.md)
- Code of conduct: [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)

## License

{license} — see [`LICENSE`](LICENSE) and [`PROVENANCE.md`](PROVENANCE.md) for origin.
"""


def _hooks_sentence(d: dict) -> str:
    """The README Hooks line, grammatical for zero, one and many events."""
    count = d["hooks"]
    events = d["hook_events"]
    if count == 0:
        return "no lifecycle hook registrations in .claude/settings.json."
    noun = "registration" if count == 1 else "registrations"
    if len(events) == 1:
        return "%s lifecycle hook %s on one event: `%s`." % (_word(count), noun, events[0])
    return "%s lifecycle hook %s across %s events: %s." % (
        _word(count), noun, _word(len(events)), ", ".join("`%s`" % name for name in events))


def _readme(d: dict) -> str:
    values = {
        "version": d["version"],
        "license": d["license"],
        "checks": d["checks"],
        "checks_word": _word(d["checks"]),
        "checks_cap": _word(d["checks"]).capitalize(),
        "zones_word": _word(d["zones"]),
        "tables_word": _word(d["tables"]),
        "roles": d["roles"],
        "roles_word": _word(d["roles"]).capitalize(),
        "bash_word": _word(d["bash_roles"]),
        "ritual_word": _word(d["ritual_steps"]),
        "stages_word": _word(d["gate_stages"]),
        "adr_lo_4": d["adr_lo_4"],
        "adr_hi_4": d["adr_hi_4"],
        "feature_word": _word(d["feature_templates"]),
        "feature_names": ", ".join(d["feature_template_names"]),
        "repeat_word": _word(d["repeat_limit"]),
        "python_floor": d["python_floor"],
        "plugin_files_bt": ", ".join("`%s`" % name for name in d["plugin_files"]),
        "githook_list": ", ".join("`%s`" % name for name in d["githook_names"]) or "none",
        "hooks_sentence": _hooks_sentence(d),
        "check_titles": ", ".join(d["check_titles"]),
        "hooks_word": _word(d["hooks"]),
    }
    values["project_min_row"] = (
        "`project-min/`: a minimal project skeleton; " if d["project_min_present"] else "")
    values["reports_row"] = (
        "| `reports/` | shell-build history only (not copied on adoption): the ratified task, the report, the verification record and the review rounds |\n"
        if d["reports_present"] else "")
    values["build_report_line"] = (
        "- Build report and ratified task: `reports/` in the shell repository (not copied into adopted projects).\n"
        if d["reports_present"] else "")
    return README_TEMPLATE.format(**values)


def render(d: dict) -> tuple[bytes, bytes, bytes]:
    """(html, static svg, readme) bytes for the measured data."""
    svg = _svg(d)
    detail = _details(d)
    payload = {
        "details": {k: [v[0], [list(pair) for pair in v[1]]] for k, v in detail.items()},
        "provenance": {
            "note": (
                "every count of a tree carrier on this page is measured at render time by "
                "scripts/render_architecture_map.py; the static SVG and README.md come from the "
                "same script; on divergence the tree and this script are authoritative"
            )
        },
    }
    data_json = "\n" + json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
    html = (PAGE_TEMPLATE.replace("__SVG__", svg)
            .replace("__DATA__", data_json.replace("</", "<\\/"))
            .replace("__VERSION__", d["version"])
            .replace("__LICENSE__", d["license"]))
    static = _static_svg(svg)
    readme = _readme(d)
    return html.replace("\r\n", "\n").encode("utf-8"), (static + "\n").encode("utf-8"), readme.encode("utf-8")


def _static_svg(svg: str) -> str:
    nl = chr(10)
    head = re.match(r'<svg viewBox="0 0 (\d+) (\d+)" role="img" aria-label="([^"]*)">', svg)
    if not head:
        raise ValueError("the page svg does not open with the expected tag")
    width, height, label = head.group(1), head.group(2), head.group(3)
    out = svg.replace(
        head.group(0),
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" width="%s" height="%s" '
        'role="img" aria-label="%s">' % (width, height, width, height, label) + nl
        + '<style>text{font-family:ui-monospace,SFMono-Regular,"Cascadia Mono",Consolas,"Liberation Mono",Menlo,monospace}</style>',
        1)
    out = re.sub(r""" onclick="toggle\('[^']+'\)" """.strip(), "", out)
    out = out.replace(
        '<rect width="100%" height="100%" fill="url(#grid)"/>',
        '<rect width="100%" height="100%" fill="#020617"/>' + nl + '<rect width="100%" height="100%" fill="url(#grid)"/>',
        1)
    out = out.replace(CLICK_HINT, STATIC_HINT, 1)
    ET.fromstring(out)
    return out


def _fresh(root: Path = ROOT, d: dict | None = None) -> list[str]:
    if d is None:
        d = measure(root)
    html, static, readme = render(d)
    problems: list[str] = []
    page = root / PAGE.relative_to(ROOT)
    static_path = root / STATIC.relative_to(ROOT)
    readme_path = root / README.relative_to(ROOT)
    for path, payload, label in ((page, html, "the map html"),
                                 (static_path, static, "the static svg"),
                                 (readme_path, readme, "README.md")):
        if not path.exists():
            problems.append(f"{label} is missing (run scripts/render_architecture_map.py)")
        elif path.read_bytes() != payload:
            problems.append(f"{label} is stale (run scripts/render_architecture_map.py)")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the structure map and the README from the tree",
        epilog=(
            "Examples:\n"
            "  python scripts/render_architecture_map.py\n"
            "  python scripts/render_architecture_map.py --check\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--check", action="store_true", help="verify the outputs are fresh; write nothing")
    parser.add_argument("--json", action="store_true", help="print the measured data")
    args = parser.parse_args(argv)
    try:
        d = measure()
    except (OSError, KeyError, ValueError, AttributeError, IndexError) as error:
        print(f"cannot measure the tree: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({k: v for k, v in d.items() if k != "hooks_rows"}, ensure_ascii=False, indent=2))
        return 0
    if args.check:
        try:
            problems = _fresh(ROOT, d)
        except (OSError, KeyError, ValueError, AttributeError, IndexError) as error:
            print(f"cannot measure the tree: {error}", file=sys.stderr)
            return 2
        for problem in problems:
            print(f"STALE: {problem}")
        if problems:
            return 1
        print("structure map fresh: html, static svg and README match the tree")
        return 0
    html, static, readme = render(d)
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_bytes(html)
    STATIC.write_bytes(static)
    README.write_bytes(readme)
    print(f"wrote {PAGE.relative_to(ROOT).as_posix()}, {STATIC.relative_to(ROOT).as_posix()}, README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
