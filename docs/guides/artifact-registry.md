# Review artifacts

What a review artifact is, where it lives, what it must carry, and how it is
produced. Not normative: on conflict with `risk_engine/` or
`policy/review-artifact.schema.json`, they are correct.

## What it is

A review artifact is the machine-readable record of a review that was actually
made: who reviewed which commit, at which risk class, with which verdict. The
governance check does not ask "did someone look at it" in prose; it asks for an
artifact that is bound to the exact commit and carries a PASS.

The requirement comes from the risk class of the changed range:

| Risk class | Valid artifacts required |
|---|---|
| `TRIVIAL` | 0 |
| `ROUTINE` | 0 |
| `MEDIUM` | 1 |
| `HIGH_RISK` | 1 |
| `CRITICAL` | 2, mutually independent |

Only `verdict: PASS` accepts. A FAIL artifact counts as loaded, not as valid, and
the check prints both numbers (`ARTIFACTS: X valid / Y loaded`).

## Where they live

`.governance/reviews/*.json`, one file per artifact. The directory is
gitignored: an artifact is local evidence of a review, bound to a commit by
SHA, not a document that travels with the repository. It is created after the
commit it covers exists.

A consequence worth stating: a fresh clone has no artifacts, and the governance
check on a fresh clone blocks a MEDIUM+ range until the reviews are redone or
the artifacts are copied in from the machine that made them.

## The schema

`policy/review-artifact.schema.json` is the contract. The core fields:

| Field | Meaning |
|---|---|
| `review_id` | unique id of this review; two artifacts with the same id are one artifact |
| `review_session_id` | the session that made the review; independence is judged on this |
| `review_scope` | what was reviewed (the range, the files); two CRITICAL artifacts need distinct scopes |
| `commit_sha` | the full SHA of the head commit the verdict is about |
| `risk_class` | the class the gate computes for that head |
| `governance_version` | the git blob hash of `policy/invariants.json` at review time |
| `reviewed_invariants` | the invariant ids the review covered |
| `verdict` | `PASS` or `FAIL` |
| `review_mode` | e.g. `local-session` when a window covers its own commit |
| `notes` | free text: findings, limits, what was not checked |

A malformed artifact is reported as invalid with the reason; it is never silently
skipped.

## Binding to the exact SHA

`commit_sha` must equal the checked head SHA exactly, not a prefix and not the
base. A review of the previous commit does not cover the next one: any new
commit (a fix, a rebase, an amend) invalidates the binding, and the artifact
must be redone for the new head. That is deliberate: the verdict belongs to the
state it was made on.

`governance_version` must equal the git blob hash of `policy/invariants.json`:
a review made against a different registry is not a review of the current
contract.

## Why CRITICAL needs two

Two artifacts for a CRITICAL change, mutually independent: distinct
`review_id`, distinct `review_session_id`, distinct `review_scope`. One reviewer
looking twice is not two independent passes, and a copied artifact with a new id
is a forgery the fields exist to make visible. Independence means a second
judgement made from a separate context; it does not claim a different model.

## Producing one

1. Land the commit you want reviewed.
2. `python -m risk_engine.artifact_draft <head> <base>` prints a JSON skeleton
   with the machine fields filled and the reviewer fields as `REVIEWER_FILL`.
3. Save it as `.governance/reviews/<review_id>.json` and fill the reviewer
   fields: verdict, reviewed invariants, scope, notes.
4. `python -m risk_engine.governance_check <head> <base>` and read
   `ARTIFACTS: N valid`.

Order that converges: the first draft carries the class of the state *before*
the artifact existed, and the artifact's own appearance can lower that class.
So write the artifact, re-draft it with the class the gate computes for the same
tip, and verify with `ARTIFACTS: N valid` — never with the draft's own claim.

## The handoff coverage step

Every commit of a window that touches `docs/handoff/**` is closed, in the same
window, with a point review artifact bound to the full commit SHA, verdict PASS,
covering the handoff service layer invariant. It is bookkeeping that keeps the
rolling counter honest; it does not replace the risk-class review of the
window's substantive diff.
