---
name: diagnosing-bugs
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: Diagnosing complex errors and regressions - a reproducible red signal, minimization, ranked hypotheses, single-variable probes, a fix with a red regression test, and instrumentation cleanup. Load for a specific reproducible defect, crash, flake, or performance regression.
---
# Skill: diagnosing-bugs

The diagnostic cycle for a specific engineering defect. The rulebook is
normative, especially the code-change procedure; this skill changes no
subsystem boundaries, stop-invariants, or untrusted-input rules. Before
exploring an implementation, read the affected subsystem's own rules and its
spec or architecture guide, then the records those carriers name.

## The boundary

- The input is an observable symptom: a wrong result, an exception, a
  flake, or a measurable performance regression. Searching for potential
  problems without a specific symptom belongs to sanitation, review, or
  audit - not here.
- Secrets are not read and are not carried into commands, output, or
  fixtures. Everything shown in a report is redacted first: replace
  credentials with `<REDACTED>`, pass them through environment variables,
  and quote only signal-bearing lines from traces that may contain
  authorization headers. If redaction removes evidence needed for the
  diagnosis, stop and ask for a safe artifact or approved temporary
  instrumentation. Runtime data and files larger than 100 KB are not loaded
  in full: take the minimal anonymized fragment sufficient for the signal.
- Diagnostic instrumentation is temporary. It does not become a second
  source of logic, a public interface, or a new dependency.

The phases below are gates. Skipping is allowed only with a named reason and
risk.

## 1. Build the red signal

Before any theory about the cause, name one command, already run on the
current tree state, that passes through the defect's real path and
distinguishes the exact symptom. Treat this loop as a diagnostic product:
spend disproportionate effort making it faster, sharper, deterministic, and
agent-runnable. Use the cheapest correct rung that reaches the real path:
an existing narrow test → an HTTP/CLI probe on a fixture → a headless UI
probe → a replay of a minimal redacted trace → a temporary harness → a
property/fuzz loop → `git bisect run` → a differential run of known-good and
suspect states. A human-driven script is the last resort, not a substitute
for automation.

The signal must be:

- able to turn red on the declared defect specifically, not just fail;
- deterministic and fast enough for repeated runs;
- executable without manual clicks and without secret data.

For a flake, raise the reproduction frequency with repetition, a fixed
seed, time control, or narrow stress, and record the frequency. For
performance, first fix a measurable baseline with the same command. If there
is no signal, stop: list the attempts and the missing artifact or
environment; do not move on to guesses.

A flake's frequency is measured over a series, and only among VALID runs:
separate failure classes first, or the defect of the measurement adds to
the product's failure and gives a frequency that does not exist. One red in
twenty is a true defect, not "sometimes green"; a first estimate on a small
sample can be several times the true rate.

A bisect that names a green commit as the culprit is not a result: verify
the commit it named and the one before it by running the signal on both.

## 2. Reproduce and minimize

Repeat the red signal and confirm the match with the human's symptom.
Remove inputs, configuration, steps, and dependencies one at a time,
repeating the command after each removal. Minimization is finished when
every remaining element affects the red verdict. The resulting scenario is a
candidate for a regression test, but not a replacement for the original
full reproduction.

## 3. Rank the hypotheses

Before the probes, formulate 3–5 causes in descending plausibility. Each has
the form: "if cause X is true, the change or observation Y will give the
result Z". A hypothesis without a distinguishing prediction is discarded.
The cheapest probe able to separate several hypotheses is checked first, but
the order and the reason for the choice are fixed before the result, so the
explanation is not rewritten retroactively.

## 4. Test one variable at a time

Every probe addresses one prediction and changes one variable. Priority: a
debugger or state inspection → a spot log at the boundary → narrow temporary
instrumentation. Temporary messages get a unique marker of the form
`[DEBUG-<id>]` so they can be removed with a single search. For a
performance regression, identical measurements are compared; measurement
and localization come before the fix.

Three failed attempts to fix one cause stop the cycle: record the
observations, reassemble the hypotheses, and analyze why the attempts
failed. A fourth blind edit is forbidden.

**Attack the premise before the fourth attempt.** When two or more fixes
built on the same premise have failed the same gate, the premise is the
suspect, not the fix. Write the premise down as one sentence ("X holds
because Y"), then test THAT sentence with the cheapest probe available.
Reordering the steps of a fix whose premise is false only produces another
red. The write-up of the failed attempts names the shared premise explicitly.



Probe pitfalls worth knowing:

- a probe compares the OUTPUT with a literal - a probe that swallows the
  output (`cmd | tail -5; echo $?` prints `tail`'s code, not `cmd`'s) proves
  nothing about the command it claims to test;
- a function returning a set cannot say WHICH element it removed: assert the
  element, not the set's size;
- a seam is named by a CALL COUNT, not by reading one place;
- a red seen in someone else's window blinks: the tree version is the FIRST
  check;
- a symptom taken from another run needs that run's conditions, or it is
  about a different environment;
- one test may cover several classes: separate them before declaring a
  cause.

## 5. Fix the defect with a test

If a correct seam exists, turn the minimal scenario into a regression test on
the real call pattern and show it RED before the edit. A test on too narrow a
seam, unable to reproduce the error class, creates false confidence and is
not added; the absence of a correct seam is named as an architectural risk,
not masked with a weak test.

After the red test: the minimal edit, the test green, and the phase-1
command repeated on the non-minimized scenario. Do not change the test for
the sake of a green result, and do not widen the public interface without
checking its consumers.

## 6. Clean up and report

Before finishing:

- the original symptom no longer reproduces with the same command;
- the regression test is green, or the absence of a correct seam is
  declared;
- all messages with the unique marker and all temporary harnesses are
  removed;
- the related tests and `python tests/check_consistency.py` have been run
  on the NAMED tree state;
- the confirmed cause, the refuted hypotheses, the changed files, the
  checks, and the residual risk are named.
