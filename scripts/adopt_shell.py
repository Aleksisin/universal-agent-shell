#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install the universal agent shell into a project directory.

Usage:
  python scripts/adopt_shell.py --target <dir> [--force] [--junction-skills] [--hooks]
  python scripts/adopt_shell.py --target <dir> [...] --approve <digest>

Two-phase apply: a run without --approve only prints the plan and its approval
digest and writes nothing (exit 2). Re-run with --approve <digest> to apply;
a digest that does not match the plan is refused (exit 1). Before overwriting
existing files the script copies them into .adopt-backup/<timestamp>/.

What it does:
  - copies the shell (the directory containing this script's parent) into the
    target, excluding .git, reports/, templates/project-min/, .governance/, caches,
    .agents/ and project.json;
  - writes project.json: {"name", "adopted_at", "shell_version"} (version from
    VERSION);
  - with --junction-skills: creates .agents/skills as a junction (Windows
    mklink /J, then symlink, then a plain copy) to .claude/skills;
  - with --hooks: sets core.hooksPath=.githooks when the target is a git repo;
  - with --section: does NOT copy the shell tree; writes only a marker-fenced
    section (<!-- SHELL_SECTION_START --> ... <!-- SHELL_SECTION_END -->) into
    the target's AGENTS.md (creating it if missing). Existing content outside
    the markers is preserved verbatim; a second run with the same body is
    unchanged; --section-remove strips the section (and keeps the file when
    other content remains). A non-empty target is allowed in section mode: the
    project already owns its files.

Refuses a non-empty target unless --force (full mode). Stdlib only; Windows-safe.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
SECTION_START = "<!-- SHELL_SECTION_START -->"
SECTION_END = "<!-- SHELL_SECTION_END -->"
SECTION_FILE = "AGENTS.md"

EXCLUDED_NAMES = frozenset({
    ".git", "reports", "project-min", ".governance", ".agents", "project.json",
    "settings.local.json", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".hermes", "scratch", ".worktrees", "node_modules",
})
EXCLUDED_SUFFIXES = (".pyc", ".pyo")


def _ignore(directory: str, names: list[str]) -> set[str]:
    ignored = set()
    parent = Path(directory).name
    for name in names:
        if name in EXCLUDED_NAMES or name.endswith(EXCLUDED_SUFFIXES):
            ignored.add(name)
        elif parent == ".claude" and name == "worktrees":
            ignored.add(name)
    return ignored


def shell_version() -> str:
    try:
        return (SOURCE / "VERSION").read_text(encoding="utf-8-sig").strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def _remove_link(link: Path) -> None:
    if os.name == "nt":
        # os.rmdir removes a junction without touching its target
        subprocess.run(["cmd", "/c", "rmdir", str(link)], capture_output=True, check=False)
    else:
        try:
            link.unlink()
        except OSError:
            pass
    if link.exists() and not link.is_symlink():
        # a real directory copy (not a link) is safe to delete recursively
        shutil.rmtree(link, ignore_errors=True)


def _make_junction(source: Path, link: Path) -> str | None:
    """Create the link; return a mode name or None on failure."""
    if os.name == "nt":
        # Native backslash paths: cmd does not understand MSYS-style paths.
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(source)],
            capture_output=True, text=True, errors="replace", check=False,
        )
        if proc.returncode == 0:
            return "junction"
    try:
        os.symlink(source, link, target_is_directory=True)
        return "symlink"
    except (OSError, NotImplementedError):
        pass
    try:
        shutil.copytree(source, link)
        return "copy"
    except OSError as error:
        print(f"skills link failed: {error}", file=sys.stderr)
        return None


def link_skills(target: Path, force: bool = False) -> str | None:
    source = target / ".claude" / "skills"
    link = target / ".agents" / "skills"
    if not source.is_dir():
        print("skills link skipped: .claude/skills is missing in the target")
        return None
    if link.exists() or link.is_symlink():
        if not force:
            print(f"skills link skipped: {link} already exists (use --force to replace)")
            return None
        _remove_link(link)
    link.parent.mkdir(parents=True, exist_ok=True)
    mode = _make_junction(source, link)
    if mode:
        print(f"skills link: {link} -> {source} ({mode})")
    return mode


def enable_hooks(target: Path) -> bool:
    if not (target / ".git").exists():
        print("hooks skipped: the target is not a git repository")
        return False
    try:
        proc = subprocess.run(
            ["git", "-C", str(target), "config", "core.hooksPath", ".githooks"],
            capture_output=True, text=True, errors="replace", check=False,
        )
    except OSError as error:
        print(f"hooks failed: {error}", file=sys.stderr)
        return False
    if proc.returncode != 0:
        print(f"hooks failed: {proc.stderr.strip()}", file=sys.stderr)
        return False
    print("hooks enabled: core.hooksPath=.githooks")
    return True


def _source_manifest() -> list[dict]:
    files: list[dict] = []
    for dirpath, dirnames, filenames in os.walk(SOURCE):
        dirnames[:] = sorted(name for name in dirnames if name not in EXCLUDED_NAMES)
        if Path(dirpath).name == ".claude" and "worktrees" in dirnames:
            dirnames.remove("worktrees")
        for name in sorted(filenames):
            if name in EXCLUDED_NAMES or name.endswith(EXCLUDED_SUFFIXES):
                continue
            path = Path(dirpath) / name
            files.append({
                "path": path.relative_to(SOURCE).as_posix(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            })
    files.sort(key=lambda item: item["path"])
    return files


def build_plan(target: Path, force: bool, junction_skills: bool, hooks: bool,
               name: str | None) -> dict:
    return {
        "target": str(Path(target).resolve()),
        "shell_version": shell_version(),
        "force": bool(force),
        "junction_skills": bool(junction_skills),
        "hooks": bool(hooks),
        "name": name,
        "files": _source_manifest(),
    }


def plan_digest(plan: dict) -> str:
    payload = json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _backup_overwritten(target: Path, plan: dict) -> Path | None:
    if not target.exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = target / ".adopt-backup" / stamp
    copied = 0
    candidates = [item["path"] for item in plan["files"]] + ["project.json"]
    for relative in candidates:
        existing = target / relative
        if existing.is_file():
            destination = backup / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(existing, destination)
            copied += 1
    if not copied:
        return None
    return backup



PAGE_REL = Path("docs/guides/diagrams/shell-architecture.html")

ADOPTED_COUNTERS = (
    (
        "(4 files: task, report, verification, reviews)",
        "(build history of the shell repository; not copied here)",
    ),
    (
        "4 files: task, report, verification record and review rounds - non-normative history; not under docs/.",
        "build history of the shell repository; adopt_shell does not copy reports/.",
    ),
    (
        "templates/ — 10 tracked files: 6 feature templates + minimal project skeleton",
        "templates/ — feature folder templates (the minimal project skeleton is not copied)",
    ),
    (
        "10 tracked files: 6 feature templates and the minimal project skeleton.",
        "feature folder templates; the minimal project skeleton is not copied.",
    ),
)
ADOPTED_README_ROWS = (
    (
        "| `templates/` | `project-min/`: a minimal project skeleton; `feature/`: six feature folder templates (REQUEST, RESEARCH, MAP, TICKET, PLAN, IMPLEMENT) |",
        "| `templates/` | `feature/`: six feature folder templates (REQUEST, RESEARCH, MAP, TICKET, PLAN, IMPLEMENT); `project-min/` is not copied |",
    ),
    (
        "| `reports/` | shell-build history only (not copied on adoption): the ratified task, the report, the verification record and the review rounds |",
        "| `reports/` | shell-build history only — not copied into adopted projects |",
    ),
)

ADOPTED_TREE = "adopted-copy"
ADOPTED_TREE_LINE = (
    "projection of the tree this project adopted at VERSION {version}"
    " · click any zone for its detail table"
    " · on divergence the tree is correct, this map is a projection"
)


def _mark_adopted_map(target: Path) -> None:
    """The structure map counts the shell repository's own tree.

    adopt_shell drops reports/ and templates/project-min, so the counters on
    the copied page no longer describe the target. Rewrite the page's tree
    claim (subtitle and provenance) and the two shell-only counters, and the
    README rows that name the dropped paths, so the copy does not assert what
    it no longer has.
    """
    page = target / PAGE_REL
    version = (target / "VERSION").read_text(encoding="utf-8").strip() if (target / "VERSION").is_file() else ""
    if page.is_file():
        text = page.read_text(encoding="utf-8")
        text = re.sub(
            r'<p class="subtitle">projection of the tracked tree at VERSION [^<]*</p>',
            '<p class="subtitle">' + ADOPTED_TREE_LINE.format(version=version) + "</p>",
            text,
            count=1,
        )
        text = text.replace('"tree": "shell-repository"', '"tree": "' + ADOPTED_TREE + '"', 1)
        for old, new in ADOPTED_COUNTERS:
            text = text.replace(old, new)
        page.write_bytes(text.encode("utf-8"))
    readme = target / "README.md"
    if readme.is_file():
        text = readme.read_text(encoding="utf-8")
        for old, new in ADOPTED_README_ROWS:
            text = text.replace(old, new)
        readme.write_bytes(text.encode("utf-8"))

def adopt(target: Path, force: bool = False, junction_skills: bool = False,
          hooks: bool = False, name: str | None = None) -> dict:
    target = Path(target).resolve()
    if target.exists() and any(p.name != ".git" for p in target.iterdir()) and not force:
        raise SystemExit(f"refused: {target} is not empty (use --force to overwrite)")
    target.mkdir(parents=True, exist_ok=True)

    shutil.copytree(SOURCE, target, ignore=_ignore, dirs_exist_ok=True)

    if os.name != "nt":
        for hook in (target / ".githooks").glob("*"):
            if hook.is_file():
                hook.chmod(hook.stat().st_mode | 0o111)

    manifest = {
        "name": name or target.name,
        "adopted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "shell_version": shell_version(),
    }
    (target / "project.json").write_bytes(
        (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )
    _mark_adopted_map(target)
    print(f"adopted shell into {target} (shell_version {manifest['shell_version']})")

    if junction_skills:
        link_skills(target, force=force)
    if hooks:
        enable_hooks(target)
    return manifest


def section_body() -> str:
    """The short, conditional block written into a host project's AGENTS.md.

    It is conditional on purpose: the same block may sit in a project that
    did not copy the shell tree (the subagent pointer and the marker), so it
    never claims the shell is installed - it says how to find out and where
    the entry points are.
    """
    return (
        f"{SECTION_START}\n"
        "## Universal agent shell\n\n"
        "This project uses the universal agent shell (a rulebook plus skills). "
        "Check for `AGENTS.md` with the `SHELL-RULEBOOK-LOADED-1` marker at the "
        "root before assuming it is installed; when it is absent, read the "
        "project's own `AGENTS.md` only.\n\n"
        "- **Entry point for every session and for subagents:** the "
        "`using-universal` skill (`.claude/skills/using-universal/SKILL.md`) - "
        "invoke a relevant shell skill before acting or asking questions; the "
        "per-harness tool map is in its `references/` directory.\n"
        "- **Subagents:** the controller's session bootstrap is not sent to a "
        "subagent; this block is the subagent's pointer to the same entry "
        "point. Read `AGENTS.md` (the rulebook) and `using-universal` first.\n"
        f"{SECTION_END}"
    )


def replace_or_append_marked_section(path: Path, body: str, start: str, end: str) -> str:
    """created | updated | appended | unchanged. Content outside markers is kept."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((body + "\n").encode("utf-8"))
        return "created"
    content = path.read_text(encoding="utf-8")
    start_idx = content.find(start)
    end_idx = content.find(end)
    if start_idx != -1 and end_idx > start_idx:
        existing = content[start_idx:end_idx + len(end)]
        if existing == body:
            return "unchanged"
        path.write_bytes((content[:start_idx] + body + content[end_idx + len(end):]).encode("utf-8"))
        return "updated"
    trimmed = content.rstrip()
    sep = "\n\n" if trimmed else ""
    path.write_bytes((trimmed + sep + body + "\n").encode("utf-8"))
    return "appended"


def remove_marked_section(path: Path, start: str, end: str) -> str:
    """removed | not-found | kept (kept = no file). Deletes the file when empty."""
    if not path.exists():
        return "kept"
    content = path.read_text(encoding="utf-8")
    start_idx = content.find(start)
    end_idx = content.find(end)
    if start_idx == -1 or end_idx <= start_idx:
        return "not-found"
    before = content[:start_idx].rstrip()
    after = content[end_idx + len(end):].lstrip("\n")
    remainder = (before + ("\n\n" if before and after else "") + after).strip()
    if not remainder:
        path.unlink()
        return "removed"
    path.write_bytes((remainder + "\n").encode("utf-8"))
    return "removed"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install the universal agent shell into a project")
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--force", action="store_true", help="overwrite a non-empty target")
    parser.add_argument("--junction-skills", action="store_true", help="link .agents/skills to .claude/skills")
    parser.add_argument("--hooks", action="store_true", help="set core.hooksPath=.githooks in the target")
    parser.add_argument("--name", default=None, help="project name for project.json")
    parser.add_argument("--approve", default=None, help="apply only with the approval digest printed by the preview run")
    parser.add_argument("--section", action="store_true",
                        help="write only the marker-fenced section into the target's AGENTS.md (no tree copy)")
    parser.add_argument("--section-remove", action="store_true",
                        help="strip the marker-fenced section from the target's AGENTS.md")
    args = parser.parse_args(argv)

    target = Path(args.target).resolve()
    if args.section and args.section_remove:
        parser.error("choose either --section or --section-remove")
    if args.section or args.section_remove:
        if not target.exists():
            print(f"refused: target does not exist: {target}", file=sys.stderr)
            return 1
        agents = target / SECTION_FILE
        body = section_body()
        if args.section:
            plan = {"mode": "section", "target": str(target), "file": SECTION_FILE,
                    "shell_version": shell_version(), "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()}
            digest = plan_digest(plan)
            if args.approve is None:
                print(f"section preview: target {plan['target']} file {SECTION_FILE}")
                print(f"  shell_version: {plan['shell_version']}")
                print(f"  section body sha256: {plan['body_sha256']}")
                print(f"approval digest: {digest}")
                print("nothing was written; re-run with --approve <digest> to apply")
                return 2
            if args.approve.strip().lower() != digest:
                print("refused: --approve does not match the approval digest of this section plan; nothing was written",
                      file=sys.stderr)
                return 1
            action = replace_or_append_marked_section(agents, body, SECTION_START, SECTION_END)
            print(f"section {action}: {agents}")
            print(f"approval digest: {digest}")
            return 0
        action = remove_marked_section(agents, SECTION_START, SECTION_END)
        print(f"section {action}: {agents}")
        return 0 if action in ("removed", "not-found") else 1

    if target.exists() and any(p.name != ".git" for p in target.iterdir()) and not args.force:
        print(f"refused: {target} is not empty (use --force to overwrite)", file=sys.stderr)
        return 1
    plan = build_plan(target, args.force, args.junction_skills, args.hooks, args.name)
    digest = plan_digest(plan)
    if args.approve is None:
        print(f"adopt preview: target {plan['target']}")
        print(f"  shell_version: {plan['shell_version']}")
        print(f"  files to write: {len(plan['files'])}")
        print(f"  force: {plan['force']}; junction-skills: {plan['junction_skills']}; hooks: {plan['hooks']}")
        print(f"approval digest: {digest}")
        print("nothing was written; re-run with --approve <digest> to apply")
        return 2
    if args.approve.strip().lower() != digest:
        print("refused: --approve does not match the approval digest of this plan; nothing was written",
              file=sys.stderr)
        return 1
    backup = _backup_overwritten(target, plan)
    adopt(target, force=args.force, junction_skills=args.junction_skills,
          hooks=args.hooks, name=args.name)
    print(f"approval digest: {digest}")
    if backup is not None:
        print(f"backup of overwritten files: {backup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
