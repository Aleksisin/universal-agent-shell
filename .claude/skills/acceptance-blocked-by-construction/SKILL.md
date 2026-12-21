---
name: acceptance-blocked-by-construction
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "A BLOCKED acceptance result can be the honest outcome when a gate accepts a change only on two PASS verdicts. Use when a gate returns MERGE_DECISION: BLOCKED with valid artifacts, when artifacts are rejected on verdict rather than content, or when PASS_WITH_LOW is read as acceptance."
---

# Acceptance blocked by construction

A pattern for any review contour that requires N-eyes approval and a **closed list of
verdicts**: where a change is accepted ONLY on `PASS`, one honest `BLOCK` from an
independent pass makes `BLOCKED` the correct result of the round.

The danger is not `BLOCKED` itself. It is the two moves around it: softening a verdict
to get a green, or reading `BLOCKED` as a breakdown and fixing the wrong thing.

## Core rules

1. **Read the verdict from the gate tool, not from the green stages.** "All stages
   green" is evidence about the CODE; `MERGE_DECISION` is the acceptance decision
   itself. Divergence between them is not a detail — merging on a green stage line while
   the decision says `BLOCKED` needs an erratum later.

2. **`PASS_WITH_LOW` is not `PASS`.** Low risk is qualified in `verdict_reasoning`, not
   in the verdict field. Otherwise acceptance has been granted by something that is not
   acceptance.

3. **A pair of honest `BLOCK` verdicts yields `BLOCKED` BY CONSTRUCTION.** The artifacts
   are valid evidence and do not count as acceptance. An honest closing statement:
   "acceptance not achieved by construction of the contour: the change is accepted only
   on two `PASS`, and an independent pass returned `BLOCK` on substance."

4. **Closing findings requires a NEW pair of passes on a NEW subject.** Editing a
   previous verdict is forbidden; a fix commit invalidates the earlier `PASS` (artifacts
   are bound to a SHA). The subject is the **merged** state, not a branch commit:
   findings closed by other commits AFTER the merge belong to acceptance of the merged
   tree, and the round is re-targeted.

5. **An incomplete pair is declared, not masked.** A pass that never produced an
   artifact (e.g. a delegated run died) is named explicitly. A self-run of the checklist
   by the author is not an independent pass — the role that formed the decision does not
   review it. A `PASS` placeholder for a missing pass is exactly the defect the red team
   looks for.

6. **A pass's own verdict and the overall `MERGE_DECISION` are different quantities.** A
   pass whose delta was clean must record `PASS` in its `verdict` field even if the
   overall decision is `BLOCKED` for lack of quorum; the quorum issue belongs in
   `verdict_reasoning` ("my verdict is not a merge authorization"). A `BLOCK` must rest
   on a finding, not on the absence of a neighboring document. Acceptance is a property
   of the code, not of a file existing next to it.

7. **Counters in a snapshot layer fail on their own schedule.** When a handoff/state
   document declares "N decisions" and adding one record turns the document-layer check
   red before merge, that is the price of the decision, not a defect of the candidate.
   Such failures belong to the snapshot/journal layer written to the TARGET tree after
   merge. Verify by measuring on a clean clone so you do not confuse it with someone
   else's drift; state this in the pass mandate in advance.

### 7a. A ritual failure can be someone else's, even when it names your file

A failure on the reporting layer is attributed by an **isolated repeat**, not by reading
your own rejection. Look at ALL check codes and ALL addresses in the output, not just
the line naming your file; an untracked file belonging to a neighbor yields divergences
that do not exist in a clean clone.

Order of analysis:
1. Read every check code and every address printed in the ritual output.
2. For each address, check `git status` (untracked?) and whether it is in the index.
3. Repeat in isolation on a clone: your change + clean base = green means the blocker is
   not yours; file it as a finding to the owner.

Class marker: the failure names your file while codes appear beside it that your file
cannot explain.

## Pitfalls

- **Gate argument orientation.** The contract is `<tip> <against>` where `against` is an
  ANCESTOR. Inverting it gives an empty diff (`merge-base(new, old)..old`), on which a
  real CRITICAL reads as `TRIVIAL · ALLOWED`. An artifact built in the wrong orientation
  may be discarded later as invalid review for a reason not in the closed list, so a
  substantively correct pass can be thrown out without being judged.
- **Read WHY each artifact was rejected.** Under `BLOCKED`, the reason list is the only
  place showing how many artifacts are valid (`ARTIFACTS: 1 valid / N loaded`) and
  whether the rejection is by verdict, by schema, or by pair independence.
- **Contour stages may themselves be red on the subject of acceptance.** Cells
  introduced by the commit itself, or a stale projection, are data about the subject,
  not grounds to rewrite a verdict.
- **Expected red shapes.** A ritual red on a handoff commit is declared in the report
  with the record name; close honestly ("cleanup green, stage X red on the named
  record") rather than rebuilding inside a post-acceptance window.
- **Two decision axes are never mixed.** "Code passed" and "change accepted" are
  different statements: the first comes from the contour, the second from the gate. The
  report names both, and on divergence the second goes first.

## Per-commit debt, invisible in git

- **The gate's subject is a commit, not a working window.** Every commit touching the
  governed path must be closed in the same window by a targeted review artifact bound to
  the full SHA and to that commit's `governance_version`. A green range-level acceptance
  does not close individual points.
- **A `governance_version` change devalues ALL artifacts at once.** When the version is
  computed from engine blobs, any edit to the control-plane engine changes it and
  previously accepted artifacts stop being valid. Diagnostic marker: **if the gate is
  red on OLD tips, it is the state of the instrument, not a neighbor's debt.**
- **Debt is invisible from routine window work.** A merge queue need not gate on
  `MERGE_DECISION`; artifacts may live in an ignored directory, so `git log` and `git
  status` say nothing. Checking must be an explicit step: run the gate on EACH of your
  commits (`<sha> <sha>~1`), not on the range tip.
- **Draft tooling can overstate risk class** relative to a moving counter of unreviewed
  touches; a gate rejects an artifact whose class is overstated. Read the required class
  from the gate's own rejection text.
- **Two doors, different strictness.** A local gate and CI may validate different things
  (registry of known invariant ids, JSON schema, provenance). A local `ALLOWED` does not
  imply CI acceptance, and vice versa. Always grep your artifact's ids against the
  registry yourself; it costs a second.

## Verdict hygiene

- **Never adjust a verdict to fit.** An artifact with `verdict: BLOCK` is rejected
  correctly; a BLOCK pass cannot be re-dressed as PASS. An honest `BLOCKED` on a
  critical change with one valid artifact is a correct outcome — a second `PASS` cannot
  come from anywhere inside a closed verdict list.
- **A red stage on a green result is often a timeout, not a defect.** Failure exactly at
  the configured timeout with all cells green points to the stage BUDGET, and budgets
  are changed only by a measured upper bound under realistic load, not "raise until
  green".
- **Two red stages may be one failure.** Check whether stage module lists overlap before
  counting independent failure classes, or one failure gets fixed twice.
- **A single timing measurement decides nothing.** Alternate runs and take a median (at
  least two consecutive measurements on the same commit); otherwise a budget change is
  fitting to one number.

## Verification

- Gate: `<tool> <tip> <against> [flags]` — take the verdict from `MERGE_DECISION`; check
  orientation by confirming the diff is non-empty.
- Per commit: run the gate on each of your own commits, not on the range tip.
- Read the rejection with its reason: `ARTIFACTS: N valid / M loaded` plus the required
  class distinguishes "no artifact" from "artifact rejected by class / verdict /
  independence".
- Report findings by name with an addressee (own / foreign / sanctioned); declare any
  incomplete pair; name `BLOCKED` as a construction outcome when the cause is the closed
  verdict list.
