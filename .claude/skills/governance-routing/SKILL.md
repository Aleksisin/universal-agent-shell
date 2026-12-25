---
name: governance-routing
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: Route a change by its risk class - classify with risk_engine.governance_check, pick the review depth the artifact requires, and never let routing replace the deterministic gate. Use when a change is about to be committed, reviewed or merged and the review depth is not yet known.
---
# Governance routing

Advisory routing for a session working in a repository with the governance
contour installed. It never weakens, bypasses, or replaces the
deterministic gate.

1. Treat `risk_engine/risk_common.py` as the only risk classifier. Do not
   duplicate its thresholds or invariant matching here.
2. Classify the range before starting the review: `python -m
   risk_engine.governance_check <head> <base>`. The arguments decide
   everything: ask about your own commit against its first parent
   (`<sha> <sha>~1`) while the window is open, and after a handoff commit ask
   about the handoff commit against its parent (`HEAD HEAD~1`). Asking about a merge commit measures
   the whole mainline it was based on and reads as
   `large diff, unclassified surface` = CRITICAL · BLOCKED — an artifact of
   the question, not a finding. Verify a surprising number with
   `git diff --name-only <a> <b>`.
3. For `TRIVIAL` and `ROUTINE`, continue the normal implementation route.
4. For `MEDIUM` and `HIGH_RISK`, finish the implementation and prepare the
   required review evidence before merge: one artifact per
   `policy/review-artifact.schema.json`, stored under
   `.governance/reviews/<review_id>.json`, never committed inside the
   checked range. Machine fields come only from `python -m
   risk_engine.artifact_draft <sha> <base>`.
5. `CRITICAL` requires two independent review passes: distinct
   `review_id`, distinct `review_session_id`, distinct `review_scope`, and
   no artifact referencing the other as its evidence basis.
6. Never wait for governance review to finish the implementation or
   withhold the result from the operator. The authoritative merge decision
   is made by `python -m risk_engine.governance_check`, not by this
   instruction and not by any reviewer prose.
7. Never edit governance control-plane paths through the ordinary work
   route (`risk_engine/**`, `policy/**`, `.claude/hooks/**`,
   `.claude/settings.json`, `.githooks/**`, the contour's entry points).
   The hook, the permissions deny list, and the local gate remain the
   security boundary.

Artifacts with `verdict: PASS` are evidence, never a merge decision.
