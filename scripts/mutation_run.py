#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mutation runner: plant single-line defects and count how many a check catches.

Usage:
  python scripts/mutation_run.py --check "python3 -m unittest tests.test_x" --file scripts/tool.py
  python scripts/mutation_run.py --check "..." --file scripts/tool.py --lines 20-60 --jobs 2 --json
  python scripts/mutation_run.py ... --keep

A copy of the project is made from the files git lists (tracked plus untracked
that are not ignored); each mutant is one hand-made edit on a single line
(inverted comparison, and/or swapped, True/False flipped, a literal moved by
one, a raise turned into pass, a return value turned into None). Files the copy
lacks because git ignores them are reported. The project itself is never
modified: mutants are applied in the copy, the command is run there, the file
is restored. A mutant whose edit does not compile (for .py files) counts as
invalid and is not run.

Before any mutant the check runs once on an unmutated copy: a failing baseline
stops the run (exit 2) instead of counting every mutant as killed. Comments and
docstring lines are skipped for Python targets. A timed-out mutant kills the
whole process tree (taskkill on Windows, process group elsewhere) and counts
as killed with rc 124.

Report: planted, killed (the check failed), survived (the check passed),
invalid; the percentage caught; the survivor list with line and edit; and the
sha256 of the target file and the line scope, so a count can be reproduced.
Exit code: 0 when the run completed (survivors are findings, not an error),
1 on a setup error.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COMPARISONS = {"==": "!=", "!=": "==", "<=": ">", ">=": "<", "<": ">=", ">": "<="}


def _comparisons(line: str) -> list[tuple[int, str, str]]:
    found = []
    for match in re.finditer(r"(?<![=!<>-])(==|!=|<=|>=|<|>)(?![=>])", line):
        op = match.group(1)
        found.append((match.start(), op, COMPARISONS[op]))
    return found


def _mutations_for_line(line: str) -> list[str]:
    out: list[str] = []
    for pos, op, replacement in _comparisons(line):
        out.append(line[:pos] + replacement + line[pos + len(op):])
    if " and " in line:
        out.append(line.replace(" and ", " or ", 1))
    if " or " in line:
        out.append(line.replace(" or ", " and ", 1))
    if " && " in line:
        out.append(line.replace(" && ", " || ", 1))
    if " || " in line:
        out.append(line.replace(" || ", " && ", 1))
    for word, other in (("True", "False"), ("False", "True")):
        if word in line:
            out.append(line.replace(word, other, 1))
            break
    num = re.search(r"(?<![\w.])(\d+)(?![\w.])", line)
    if num and "def " not in line and not line.lstrip().startswith(("#", "\"", "'")):
        value = int(num.group(1))
        out.append(line[:num.start()] + str(value + 1) + line[num.end():])
    stripped = line.lstrip()
    indent = line[: len(line) - len(stripped)]
    if stripped.startswith("raise "):
        out.append(indent + "pass" + "\n")
    m = re.match(r"^(\s*)return\s+([^\n]+)$", line)
    if m and m.group(2).strip() != "None":
        out.append(f"{m.group(1)}return None")
    return [text for text in out if text != line]


def python_code_lines(text: str) -> set[int] | None:
    """Line numbers carrying code tokens: comments, blank lines and pure string
    literal lines (docstrings) are left out of the mutation scope."""
    lines: set[int] = set()
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return None
    for token in tokens:
        if token.type in (tokenize.NAME, tokenize.NUMBER, tokenize.OP):
            lines.add(token.start[0])
    return lines


def collect_mutants(text: str, start: int, end: int, code_lines: set[int] | None = None) -> list[dict]:
    lines = text.splitlines(keepends=True)
    mutants = []
    for number in range(max(1, start), min(end, len(lines)) + 1):
        if code_lines is not None and number not in code_lines:
            continue
        for new_line in _mutations_for_line(lines[number - 1]):
            mutants.append({"line": number, "old": lines[number - 1].rstrip("\n"), "new": new_line.rstrip("\n")})
    return mutants


def _git_ls() -> list[str]:
    proc = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                          cwd=str(ROOT), capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError("git ls-files failed; the mutation runner needs a git checkout")
    return [name for name in proc.stdout.decode("utf-8", "replace").split("\0") if name]


def _ignored_targets() -> list[str]:
    proc = subprocess.run(["git", "ls-files", "-z", "--others", "--ignored", "--exclude-standard"],
                          cwd=str(ROOT), capture_output=True, check=False)
    return [name for name in proc.stdout.decode("utf-8", "replace").split("\0") if name]


def make_copy(files: list[str], target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    for name in files:
        src = ROOT / name
        if not src.is_file():
            continue
        dst = target_dir / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return target_dir


def _kill_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, check=False)
    else:
        try:
            os.killpg(os.getpgid(pid), 9)
        except (ProcessLookupError, PermissionError):
            pass


def run(command: str, cwd: Path, timeout: int) -> int:
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    proc = subprocess.Popen(command, shell=True, cwd=str(cwd), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=env)
    try:
        proc.communicate(timeout=timeout)
        return proc.returncode
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)
        try:
            proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        return 124


def apply_mutant(copy: Path, relative: str, mutant: dict) -> str:
    path = copy / relative
    original = path.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    lines[mutant["line"] - 1] = mutant["new"] + "\n"
    path.write_text("".join(lines), encoding="utf-8", newline="\n")
    return original


def run_mutants(files: list[str], relative: str, mutants: list[dict], command: str,
                jobs: int, timeout: int, keep: bool, root: Path) -> dict:
    original_bytes = (root / relative).read_bytes()
    head = "\n".join(original_bytes.decode("utf-8").splitlines()[:3])
    sha = hashlib.sha256(original_bytes).hexdigest()
    if not mutants:
        return {"target": relative, "target_sha256": sha, "planted": 0, "killed": 0, "survived": 0,
                "invalid": 0, "score": "0 of 0", "survivors": [], "copies": []}
    base = Path(tempfile.mkdtemp(prefix="mutation-run-"))
    worker_copies = [make_copy(files, base / f"w{i}") for i in range(max(1, jobs))]
    survivors: list[dict] = []
    killed = 0
    invalid = 0
    baseline = run(command, worker_copies[0], timeout)
    if baseline != 0:
        if not keep:
            shutil.rmtree(base, ignore_errors=True)
        return {"target": relative, "target_sha256": sha, "planted": len(mutants), "killed": 0,
                "survived": 0, "invalid": 0, "score": "baseline failed",
                "error": f"baseline check failed on an unmutated copy (rc={baseline}); "
                         "a broken check would count every mutant as killed",
                "survivors": [], "copies": [str(base)] if keep else []}
    try:
        lock = __import__("threading").Lock()
        counter = {"next": 0}

        def work(_index: int) -> list[dict]:
            nonlocal killed, invalid
            local_survivors: list[dict] = []
            while True:
                with lock:
                    i = counter["next"]
                    counter["next"] += 1
                if i >= len(mutants):
                    return local_survivors
                mutant = mutants[i]
                copy = worker_copies[_index]
                original = apply_mutant(copy, relative, mutant)
                try:
                    compile_error = False
                    if relative.endswith(".py"):
                        try:
                            compile((copy / relative).read_text(encoding="utf-8"), relative, "exec")
                        except SyntaxError:
                            compile_error = True
                    if compile_error:
                        with lock:
                            invalid += 1
                        continue
                    code = run(command, copy, timeout)
                    if code == 0:
                        local_survivors.append(mutant)
                    else:
                        with lock:
                            killed += 1
                finally:
                    (copy / relative).write_text(original, encoding="utf-8", newline="\n")

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            for local in pool.map(work, range(len(worker_copies))):
                survivors.extend(local)
    finally:
        if not keep:
            shutil.rmtree(base, ignore_errors=True)
    survived = len(survivors)
    ran = len(mutants) - invalid
    score = f"{killed} of {ran} caught" + (f", {round(100.0 * killed / ran)}%" if ran else "")
    return {"target": relative, "target_sha256": sha, "planted": len(mutants), "killed": killed,
            "survived": survived, "invalid": invalid, "score": score, "survivors": survivors,
            "copies": [str(base)] if keep else []}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plant single-line defects and measure a check")
    parser.add_argument("--check", required=True, help="command that should fail on a planted defect")
    parser.add_argument("--file", required=True, help="target file relative to the project root")
    parser.add_argument("--lines", default=None, help="line scope like 20-60 (default: whole file)")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=120, help="seconds per mutant run")
    parser.add_argument("--keep", action="store_true", help="keep the working copies and print paths")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    relative = Path(args.file).as_posix()
    if not (ROOT / relative).is_file():
        print(f"ERROR: target file not found: {relative}", file=sys.stderr)
        return 1
    start, end = 1, len((ROOT / relative).read_text(encoding="utf-8").splitlines())
    if args.lines:
        try:
            left, right = args.lines.split("-", 1)
            start, end = int(left), int(right)
        except ValueError:
            print("ERROR: --lines expects <from>-<to>", file=sys.stderr)
            return 1
    text = (ROOT / relative).read_text(encoding="utf-8")
    code_lines = python_code_lines(text) if relative.endswith(".py") else None
    mutants = collect_mutants(text, start, end, code_lines=code_lines)
    files = _git_ls()
    ignored = _ignored_targets()
    result = run_mutants(files, relative, mutants, args.check, args.jobs, args.timeout, args.keep, ROOT)
    result["scope"] = f"{start}-{end}"
    result["ignored_files_not_copied"] = len(ignored)
    if result.get("error"):
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {result['error']}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f"mutate {relative} lines {start}-{end}")
    print(f"target sha256 {result['target_sha256']}")
    print(f"planted  {result['planted']}")
    print(f"killed   {result['killed']}")
    print(f"survived {result['survived']}")
    print(f"invalid  {result['invalid']}")
    print(f"score    {result['score']}")
    if result["ignored_files_not_copied"]:
        print(f"note     {result['ignored_files_not_copied']} git-ignored file(s) not copied; a check that needs them fails here")
    for survivor in result["survivors"]:
        print(f"SURVIVED line {survivor['line']}: {survivor['old'].strip()!r} -> {survivor['new'].strip()!r}")
    if result["copies"]:
        print("copies: " + ", ".join(result["copies"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
