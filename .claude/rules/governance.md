---
paths:
  - "risk_engine/**"
  - "policy/**"
---
# Rules: governance — risk classes and review artifacts

Loaded when working with the governance engine or the invariant registry.

## Risk classes

`risk_engine/` classifies a commit range from the files it touches and the
invariant registry (`policy/invariants.json`). Classes, ascending:
`TRIVIAL`, `ROUTINE`, `MEDIUM`, `HIGH_RISK`, `CRITICAL`. The control-plane
paths (engine, policy, hooks, git hooks, the consistency entry points, the
settings) are always at least `CRITICAL`.

## Review artifacts

- An artifact is a JSON file under `.governance/reviews/` (gitignored, local
  evidence) bound to the exact `commit_sha` of the reviewed tip.
- A valid artifact carries `verdict: PASS`, the reviewed invariants and
  markers, the reviewer's identity fields, and a reason. `BLOCK` is a legal
  verdict but does not accept a change.
- `MEDIUM` and `HIGH_RISK` need one valid artifact; `CRITICAL` needs two
  artifacts with different `review_id`, `review_session_id`, and
  `review_scope`.
- The machine fields are taken only from
  `python3 -m risk_engine.artifact_draft <sha> <parent>`; the reviewer fills
  the identity fields and the verdict. Do not copy a template from another
  artifact: its reviewed invariants belong to another commit.
- A new commit after a review invalidates the artifacts for the old tip.

## Gate

    python3 -m risk_engine.governance_check <tip> <against>

`against` is the ancestor of `tip`; an inverted range is an error. The gate
prints `RISK`, `REVIEWS_REQUIRED`, `ARTIFACTS: N valid / M loaded`, and
`MERGE_DECISION: ALLOWED` or `BLOCKED`. `ALLOWED` requires the artifacts and
the consistency guard.

## Invariants registry

`policy/invariants.json` declares invariants, the paths they cover, and the
severity mapping to risk class. The format and the control-plane list are
`docs/guides/invariants-map.md`. The schema of an artifact is
`policy/review-artifact.schema.json`.
