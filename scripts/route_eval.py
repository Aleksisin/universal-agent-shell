#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Routing-quality gate over the skill-trigger prompt corpus.

Usage:
  python scripts/route_eval.py [--corpus PATH] [--holdout] [--json]

The corpus (`tests/fixtures/skill-routing/routing-prompts.json`) carries two
sets of prompts, `direct` and `paraphrased`, each prompt `{query, expected}`
where `expected` is the list of skill ids that legitimately answer the query.
`--holdout` also scores the held-out paraphrases
(`tests/fixtures/skill-routing/routing-prompts-holdout.json`): reported, not
gated on ranking, but a wrong load there breaches the run like anywhere else.

A resolver ranks skills for a query; this pilot ships a lexical baseline over
the skill ids and descriptions (word overlap). A load is admitted only on a
clear winner: the best score is at least 3 shared tokens and at least 3 times
the runner-up (the margin is set from the direct set). Thresholds (borrowed
from the routing-quality practice): direct top-1 >= 0.80, direct top-3 >= 0.88,
and zero wrong loads in every set.

Exit: 0 when the gate passes, 1 when it breaches, 2 when the corpus cannot
be read.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "fixtures" / "skill-routing" / "routing-prompts.json"
HOLDOUT = ROOT / "tests" / "fixtures" / "skill-routing" / "routing-prompts-holdout.json"
SETS = ("direct", "paraphrased")
THRESHOLDS = {"direct.top1Rate": 0.80, "direct.top3Rate": 0.88}
WORD_RE = re.compile(r"[a-z][a-z0-9-]+")
STOP = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "when", "what", "have",
    "not", "are", "you", "your", "use", "using", "load", "before", "after", "about",
    "its", "their", "them", "they", "will", "can", "one", "two", "any", "all", "how",
})


def _tokens(text: str) -> set[str]:
    return {word for word in WORD_RE.findall(text.lower()) if word not in STOP and len(word) >= 3}


def load_skills(root: Path = ROOT) -> dict[str, set[str]]:
    """Skill id -> its token bag (id words plus description words)."""
    index = json.loads((root / "skills_index.json").read_text(encoding="utf-8"))
    return {entry["id"]: _tokens(entry["id"].replace("-", " ") + " " + entry["description"]) for entry in index}


def lexical_rank(query: str, skills: dict[str, set[str]]) -> list[tuple[str, int]]:
    """Skills ranked by word overlap with the query; ties broken by id."""
    tokens = _tokens(query)
    scored = [(len(tokens & bag), skill) for skill, bag in skills.items()]
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [(skill, score) for score, skill in scored]


#: A load is admitted only on a clear winner: at least this many shared tokens
#: and at least this many times the runner-up score. Set from the direct set.
ADMIT_MIN_SCORE = 3
ADMIT_MIN_RATIO = 3


def resolve(query: str, skills: dict[str, set[str]]) -> tuple[list[str], list[str]]:
    """(candidateIds top-3, selectedIds): a load is admitted only on a clear winner."""
    ranked = lexical_rank(query, skills)
    candidates = [skill for skill, score in ranked[:3] if score > 0]
    selected: list[str] = []
    if ranked:
        best = ranked[0][1]
        runner_up = ranked[1][1] if len(ranked) > 1 else 0
        if best >= ADMIT_MIN_SCORE and best >= ADMIT_MIN_RATIO * max(runner_up, 1):
            selected = [ranked[0][0]]
    return candidates, selected


def valid_prompt(prompt: object, skills: dict[str, set[str]]) -> bool:
    return (
        isinstance(prompt, dict)
        and isinstance(prompt.get("query"), str) and prompt["query"].strip() != ""
        and isinstance(prompt.get("expected"), list) and len(prompt["expected"]) > 0
        and all(isinstance(item, str) and item in skills for item in prompt["expected"])
    )


def read_corpus(path: Path, sets: tuple[str, ...], skills: dict[str, set[str]]) -> dict[str, list[dict]]:
    corpus = json.loads(path.read_text(encoding="utf-8"))
    result: dict[str, list[dict]] = {}
    for name in sets:
        prompts = corpus.get(name)
        if not isinstance(prompts, list) or not prompts or not all(valid_prompt(p, skills) for p in prompts):
            raise ValueError(f"{path.name}: {name!r} must be a non-empty array of {{query, expected}} prompts")
        result[name] = prompts
    return result


def score(rows: list[dict]) -> dict:
    """Per-set top-1 / top-3 rates and wrong loads; breaches against the thresholds."""
    sets: dict[str, dict] = {}
    wrong_loads: list[dict] = []
    for name in SETS:
        entries = [row for row in rows if row["set"] == name]
        top1 = top3 = wrong = 0
        for row in entries:
            if row["candidateIds"][:1] and row["candidateIds"][0] in row["expected"]:
                top1 += 1
            if any(item in row["expected"] for item in row["candidateIds"][:3]):
                top3 += 1
            if row["selectedIds"] and any(item not in row["expected"] for item in row["selectedIds"]):
                wrong += 1
                wrong_loads.append({"set": name, "query": row["query"], "selectedIds": row["selectedIds"]})
        total = len(entries)
        sets[name] = {
            "prompts": total, "top1": top1, "top3": top3, "wrongLoads": wrong,
            "top1Rate": round(top1 / total, 3) if total else None,
            "top3Rate": round(top3 / total, 3) if total else None,
        }
    breaches: list[dict] = []
    for name in SETS:
        if sets[name]["wrongLoads"]:
            breaches.append({"metric": f"{name}.wrongLoads", "actual": sets[name]["wrongLoads"], "required": 0})
    for metric, required in THRESHOLDS.items():
        name, key = metric.split(".")
        prompts = sets[name]["prompts"]
        ratio = sets[name][key.replace("Rate", "")] / prompts if prompts else None
        if ratio is None or ratio < required:
            breaches.append({"metric": metric, "actual": sets[name][key], "required": required})
    return {"sets": sets, "breaches": breaches, "wrongLoads": wrong_loads,
            "status": "fail" if breaches else "pass"}


def evaluate(corpus: Path, holdout: Path | None, skills: dict[str, set[str]]) -> dict:
    data = read_corpus(corpus, SETS, skills)
    rows: list[dict] = []
    for name in SETS:
        for prompt in data[name]:
            candidates, selected = resolve(prompt["query"], skills)
            rows.append({"set": name, "query": prompt["query"], "expected": prompt["expected"],
                         "candidateIds": candidates, "selectedIds": selected})
    result = score(rows)
    if holdout is not None:
        extra = read_corpus(holdout, ("paraphrased",), skills)["paraphrased"]
        hold_rows = []
        for prompt in extra:
            candidates, selected = resolve(prompt["query"], skills)
            hold_rows.append({"set": "paraphrased", "query": prompt["query"], "expected": prompt["expected"],
                              "candidateIds": candidates, "selectedIds": selected})
        held = score(hold_rows)["sets"]["paraphrased"]
        result["sets"]["holdout"] = held
        wrong = [row for row in hold_rows if row["selectedIds"] and any(i not in row["expected"] for i in row["selectedIds"])]
        result["wrongLoads"].extend({"set": "holdout", "query": row["query"], "selectedIds": row["selectedIds"]} for row in wrong)
        if wrong:
            result["breaches"].append({"metric": "holdout.wrongLoads", "actual": len(wrong), "required": 0})
            result["status"] = "fail"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Routing-quality gate over the skill-trigger prompt corpus")
    parser.add_argument("--corpus", default=str(CORPUS), help="routing prompt corpus")
    parser.add_argument("--holdout", action="store_true", help="also score the held-out paraphrases")
    parser.add_argument("--json", action="store_true", help="print the receipt as JSON")
    args = parser.parse_args(argv)
    try:
        result = evaluate(Path(args.corpus), HOLDOUT if args.holdout else None, load_skills())
    except (OSError, ValueError) as error:
        print(f"routing evaluation failed: {error}")
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for name, block in result["sets"].items():
            print(f"{name}: top-1 {block['top1']}/{block['prompts']}, top-3 {block['top3']}/{block['prompts']}, "
                  f"wrong loads {block['wrongLoads']}")
        for breach in result["breaches"]:
            print(f"breach: {breach['metric']} is {breach['actual']}, requires {breach['required']}")
        print(f"status: {result['status']}")
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
