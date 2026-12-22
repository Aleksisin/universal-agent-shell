"""Hermes plugin: register the shell's skills and inject the session bootstrap.

The bootstrap is injected on the first turn of a non-subagent session
(platform != "subagent"); a leaf subagent receives an empty history and must
not inherit the controller's bootstrap.
"""

import json
import os
import re
from pathlib import Path

BOOTSTRAP_MARKER = "universal-agent-shell bootstrap for hermes"
SURFACE_ENV = "SHELL_HERMES_SKILLS"
DEFAULT_SURFACE = ("using-universal",)
SUBAGENT_POINTER = (
    "<EXTREMELY_IMPORTANT>\n"
    f"{BOOTSTRAP_MARKER} (subagent pointer)\n\n"
    "This subagent runs under the universal agent shell. Read the rulebook "
    "AGENTS.md at the project root (it ends with the SHELL-RULEBOOK-LOADED-1 "
    "marker) and the using-universal skill (skill_view, or the file "
    ".claude/skills/using-universal/SKILL.md) before acting; its references/ "
    "directory maps actions to this harness's tools. The controller's full "
    "bootstrap is not sent to a subagent by design.\n"
    "</EXTREMELY_IMPORTANT>"
)
STOP_REPEAT_LIMIT = 3
CIRCUIT_REMINDER = (
    "Circuit breaker reminder: the same tool call with the same arguments ran "
    "three times in a row. Do not repeat it again: name what failed, write one "
    "hypothesis, and change the approach."
)
_tool_state = {}


def _skills_dir() -> str:
    here = os.path.dirname(os.path.realpath(__file__))
    candidates = (
        os.path.realpath(os.path.join(here, "..", ".claude", "skills")),
        os.path.realpath(os.path.join(here, ".claude", "skills")),
    )
    for cand in candidates:
        if os.path.isfile(os.path.join(cand, "using-universal", "SKILL.md")):
            return cand
    raise RuntimeError(
        "universal shell plugin: cannot find the skills tree "
        f"(looked at {candidates}). Reinstall or fix the plugin path."
    )


def _strip_frontmatter(content: str) -> str:
    match = re.match(r"^---\r?\n[\s\S]*?\r?\n---\r?\n([\s\S]*)$", content)
    return (match.group(1) if match else content).strip()


def _frontmatter_value(content: str, key: str) -> str:
    match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n", content)
    if not match:
        return ""
    for line in match.group(1).splitlines():
        name, sep, value = line.partition(":")
        if sep and name.strip() == key:
            return value.strip().strip("\"'")
    return ""


def _build_bootstrap(skills_dir: str) -> str:
    with open(os.path.join(skills_dir, "using-universal", "SKILL.md"), encoding="utf-8") as handle:
        body = _strip_frontmatter(handle.read())
    tools_path = os.path.join(skills_dir, "using-universal", "references", "hermes-tools.md")
    with open(tools_path, encoding="utf-8") as handle:
        tool_mapping = handle.read().strip()
    return (
        "<EXTREMELY_IMPORTANT>\n"
        f"{BOOTSTRAP_MARKER}\n\n"
        "This session runs under the universal agent shell. Follow the "
        "using-universal skill below before acting or asking questions.\n\n"
        f"{body}\n\n## Loading shell skills on Hermes\n\n"
        "Shell skills are registered with the Hermes skill loader; invoke one "
        "with skill_view. If a lookup fails, read the skill file directly:\n"
        f"`read_file(\"{skills_dir}/skill-name/SKILL.md\")`\n\n"
        "The shell skills directory is: "
        f"`{skills_dir}`\n\n{tool_mapping}\n</EXTREMELY_IMPORTANT>"
    )


def allowed_skills(available: list[str], env: dict | None = None) -> list[str]:
    """Minimal surface by default: only the entry skill is listed unless
    SHELL_HERMES_SKILLS names more (comma separated; empty/blank = unset).
    An unknown name is ignored, never an error."""
    raw = (env if env is not None else os.environ).get(SURFACE_ENV, "")
    names = [part.strip() for part in raw.split(",") if part.strip()]
    selected = [name for name in available if name in set(names)]
    if not selected:
        selected = [name for name in available if name in set(DEFAULT_SURFACE)]
    return selected


def register(ctx):
    skills_dir = _skills_dir()
    bootstrap = _build_bootstrap(skills_dir)
    available = sorted(
        name for name in os.listdir(skills_dir)
        if os.path.isfile(os.path.join(skills_dir, name, "SKILL.md"))
    )
    for name in allowed_skills(available):
        skill_md = os.path.join(skills_dir, name, "SKILL.md")
        with open(skill_md, encoding="utf-8") as handle:
            description = _frontmatter_value(handle.read(), "description")
        ctx.register_skill(name, Path(skill_md), description=description)

    def post_tool_call(tool_name=None, args=None, session_id=None, **kwargs):
        key = session_id or "default"
        signature = f"{tool_name}:" + json.dumps(args or {}, sort_keys=True, default=str)
        entry = _tool_state.setdefault(key, {"signature": None, "count": 0, "pending": False})
        if entry["signature"] == signature:
            entry["count"] += 1
        else:
            entry["signature"] = signature
            entry["count"] = 1
            entry["pending"] = False
        if entry["count"] >= STOP_REPEAT_LIMIT:
            entry["pending"] = True
        return None

    def pre_llm_call(session_id=None, user_message=None, conversation_history=None,
                    is_first_turn=None, model=None, platform=None, **kwargs):
        parts = []
        if is_first_turn and platform != "subagent":
            parts.append(bootstrap)
        elif is_first_turn and platform == "subagent":
            parts.append(SUBAGENT_POINTER)
        key = session_id or "default"
        entry = _tool_state.get(key)
        if entry and entry.get("pending"):
            entry["pending"] = False
            parts.append(CIRCUIT_REMINDER)
        if parts:
            return {"context": "\n\n".join(parts)}
        return None

    ctx.register_hook("pre_llm_call", pre_llm_call)
    ctx.register_hook("post_tool_call", post_tool_call)
