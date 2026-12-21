---
name: probe-or-verdict
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Use when deciding whether a probe or guard should block work: measure the price of the verdict, give the probe two hands (pre-commit predicate plus state tool), keep parity with the rule by import, and name the boundary of applicability."
---

# Probe or Verdict: a decision bought by measurement

This skill answers one question: **should this finding stop work?** The answer is
not derived from how important the defect class sounds; it is measured.

## When to use

- You are introducing a guard or probe, or converting an advisory check into a hard
  failure.
- You are writing a pre-commit check or CI gate.
- A defect class keeps coming up red in other runs and someone wants it blocked.
- You are reviewing an audit/review recommendation that proposes a fix or a gate.

## Core rules

1. **Two hands, not one.** A predicate answers the question BEFORE commit ("will my
   change leave the class behind"); a tool answers the question about STATE ("is the
   class already in the tree or the commit"). A one-handed probe closes half the
   class: the tool misses uncommitted edits, the predicate misses debt already
   committed.
2. **Scope belongs to the tool.** A probe does not keep its own object list; it asks
   the same instrument that judges it (manifest, registry, config). Path prefixes lie
   silently: a prefix filter can skip edits the manifest actually covers. Take the
   instrument's verdict from ITS OWN live invocation (gate stage, CLI with its flags
   and cwd), not a sibling command from the repo root: a manual linter run from root
   measures a different boundary than the gate stage, and the mismatch shows red
   where the live instrument passes. Legalizing such a number as a norm is
   fabrication, not debt closure. Same class: a wrapper that substitutes its OWN
   directory for the passed argument prints green about another object — check WHOSE
   object is printed (names, paths in the output) and call the canonical tool
   directly on mismatch.
3. **The price of a verdict is measured by the FORM of the sequence.** Count how
   many sequences would look like a defect at window K, and name K: a narrow window
   turns normal multi-step work into a defect. Scenario: dozens of findings under a
   window of 8 collapse to zero defects, while the verdict would have stopped a
   large share of honest commits.
4. **Advice must match tool semantics.** First measure WHAT the tool reads (commit or
   working copy), and only then write in the finding what to do. Advice that
   contradicts the tool's semantics is worse than silence.
5. **Parity with the rule comes from import, not copy.** If a probe repeats the
   contour's predicate, import the object from the rule module: two written forms of
   one rule drift silently and the probe stays green on what the contour reddens.
   Same for the probe's OWN report: the guard and the human-facing report must call
   one function (e.g. a guard that normalizes line endings while the report compares
   bytes turns a real mismatch into constant noise).
6. **An advisory probe is a working state, not an unfinished job.** It names the
   class and the recipe; escalation to a hard failure is a human decision with the
   measured price in hand. A recorded price in the carrier protects against a
   repeat "let's just forbid it".
7. **Parity also holds by CALLING the single implementation.** If the tool is a
   CLI with no exports, a probe that RUNS it (subprocess) and separately asks the
   contour (e.g. `git check-ignore`) still keeps parity: one implementation remains.
   When porting, check that the probe did not grow its own written form of the
   predicate (e.g. a copy of a pattern list inside a test).
8. **A guard without an exit code is not a guard.** Refusal is what reaches the
   CALLER, not what is printed. A hook whose last executed command is an assignment
   (`STATUS=1` at the tail) returns 0: the refusal text prints and the action passes.
   Verify by RETURN CODE on a deliberately red input plus a second run on a clean
   input (otherwise red is indistinguishable from blindness). Any check whose
   refusal lives only in stdout has this defect.
9. **Verdict scope includes the normative carrier, not only code.** Before accepting
   "remove X", check who pins X: specs and ADRs are inside the probe's scope. A
   verdict can be right about code and wrong about the product. A subagent verdict
   is a self-report: verify the ONE claim the plan rests on, not the whole report.
10. **Verify someone else's recommendation with a probe before commit.** An audit or
    review recommendation is a hypothesis about a mechanism, not an input: run its
    cell on UNFIXED code first (must be red), then after the fix (green). Without a
    cell, a recommendation cannot distinguish a fix from cosmetics (e.g. a
    "future timestamp" class needs `parsed <= now`, not a clamp that yields age 0 and
    keeps suppressing the action).
11. **One rule, one answer per input in ALL its realizations.** Rule text, probe and
    second tool drift silently: the probe merges categories the text separates,
    confirms a branch by a flag the document removes on source check, reads a share
    where a count is printed. Run ONE synthetic input through every realization and
    compare answers: disagreement is a defect in the probe or text, not in the data.
    A probe must ASSERT the outcome (pair, threshold, verdict, status), not check
    that a string appeared in the output: printing without assertion is always green.
12. **Order of checks and singleness of definition are part of the norm.** Source
    and field consistency are checked BEFORE assigning a branch by flag: otherwise a
    narrowing flag masks a missing primary document or bypasses independent
    confirmation. An empty input object is UNKNOWN, not confirmed absence: absence is
    stated explicitly, or it is indistinguishable from missing data. Do not repeat a
    definition at a second address: the second wording drifts from the first and
    gives two answers per input — reference the single definition.
13. **Acceptance is proven by REFUSAL, not by rc 0.** A verifier that stays green on
    a corrupted build checks nothing: point the artifact path at a nonexistent file,
    replace the probe with an untested stub, demand rc != 0 with the NAMED reason.
    Refusal counts only when the reason is the expected one (a copy outside its
    expected environment fails on "inputs not found" and proves nothing) — compare
    the refusal text, not only the code. A bare code 0 or "21/21" is not enough:
    check unique markers of the mandatory cases, including a negative run. Measure
    patch sensitivity on the SAME prior input before and after ONE corruption
    (0 and 1); re-applying to already-fixed text gives 1 with no corruption and
    proves nothing. Final verification runs on a RELOCATED copy: the root is derived
    from the launching file, no absolute paths to a past output dir. A manifest of
    TEXT files does not pin bytes of programs, logs or patches: keep an external
    delivery manifest and rebuild it after any role edit, then rerun acceptance.
14. **One input, one denominator per SCENARIO.** The tolerance between rounds is set
    by the maximum strict N, but the price of one pattern inside a scenario is set by
    its own N: pass N_S and N_I explicitly and never reconstruct N from a reduced
    fraction. The set of COMPARABLE candidates (measured by at least two sheets in
    both the previous and current round) is fixed BEFORE the stability calculation;
    an unrankable candidate does not affect stability but is NOT excluded from
    methodological dominance — those are different steps. Score and UNKNOWN are
    aggregated differently per sheet (with two sheets: score takes the lower,
    UNKNOWN takes the higher).

## Procedure

1. Class: what exactly is lost, and to whom (another run, another edit, another
   second).
2. Hands: which two questions the class requires; if one suffices, say why.
3. Scope: which tool owns it, and what it reads (commit / tree / state).
4. Advice in the finding: command or order that matches the tool's semantics.
5. Cells: RED-first; verify the second hand with a SUBSTITUTE tool (its exit code is
   the probe's input); verify parity by importing the predicate.
6. Price: run the probe over history with windows K; report the number of findings
   AND the number of sequences.
7. Verdict: advisory by default; escalation to a hard failure is a human decision
   with the number recorded in the carrier.

## Verification checklist

- The probe runs on a live tree and prints COVERAGE (how many objects it judged),
  not only findings: silence without coverage is indistinguishable from blindness.
- Parity cell: red if the contour's predicate changed and the probe did not. A
  separate parity cell for GUARD and REPORT: both forms of one predicate must agree
  on a clean tree and on a tree with a real edit. The cell must FAIL if its subject
  disappears — it must not pass vacuously.
- The measurement repeats without a human (tool + schedule): a one-off measurement
  ages with the line.
- Numbers are published only from complete output: piping into `head`/`tail`
  truncates and presents truncation as a count. Count without a pipe or save output
  to a file and count from it. Exit status through a pipe is not readable either:
  `cmd | tail; echo $?` returns tail's status; measure without a pipe or use
  `${PIPESTATUS[0]}`.
- A boundary is checked with an EXACT value, not with a sleep: set file mtime exactly
  at the marker (`os.utime(path, (ts, ts))`) and hold both arms — equality and one
  step earlier. Sleeps give a flaky cell that reddens at random on a loaded machine
  and teaches re-running instead of analysis.
- Parity of copies is checked on the LIVE tree: running from a clone compares the
  clone's canon with a live consumer and reports a false mismatch (the clone's canon
  is older than the base). A clone is fine for running tests, not for a parity
  verdict.
- A guard that enumerates tracked files (`git ls-files`) does not see untracked
  ones: a "stale hole" on a new file may mean "the file is not in the index", not
  "the hole is unnecessary". Before concluding, check whether the guard sees the
  object (temporary index or explicit path).

## Limits

- This skill does not decide that a class matters; it decides whether blocking is
  proportional, and makes the price explicit.
- The probe is a measuring instrument, not a policy owner. Policy (what is forbidden)
  belongs to the normative carrier; measurements belong in the decision record.
- A green probe with no coverage report is not evidence; a red probe with the wrong
  reason is not evidence either.
