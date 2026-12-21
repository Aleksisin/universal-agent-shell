---
name: runtime-estimate-discipline
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Estimate runtimes only from a measurement of this exact run, and restructure the task rather than scaling hardware when the forecast is long. Use before launching any job whose runtime is not yet measured."
---

# Runtime estimates: measure only, restructure when long

Derived from the `timing-discipline` protocol (BootLoops skills, M. D. Schwartz /
Anthropic, PBC, 2026, https://github.com/BootLoops-ai/skills, CC BY 4.0), adapted.

**An estimate not derived from a measurement of THIS computation, in THIS configuration,
on THIS machine is a guess.** There are only three sources: (a) a rate taken from the
run's own log, (b) a measured previous run of the same configuration on the same
machine, (c) "unknown — measuring now".

Second rule — what to do with the measurement. If the forecast is long (threshold
below), the right answer is almost never "more cores", "leave it overnight", or "run it
in the background". The right answer is to **restructure the task so the run shrinks**.
An honestly measured long run usually means you are solving it the wrong way.

## Threshold and what it cancels

- Forecast **≤ 2 h** — may launch, with the precautions below.
- Forecast **> 2 h** — stop. Do not launch, do not add hardware. List restructuring
  CANDIDATES and pick: a different representation or basis; an exact reduction that
  shrinks the object BEFORE touching numbers; symmetry that collapses the number of
  cases; splitting into independent chunks; a cheap method for the bulk and an expensive
  one only for the remainder; a special case or limit that answers the question without
  the general computation.
- Fresh eyes before a long launch: a separate agent (no stake in the current plan)
  answers ONE question in bounded time — is there a structurally smarter route? Record
  the verdict either way: "the current route is right because X" is a legitimate
  outcome; **silence is not an outcome**, because no recorded verdict is
  indistinguishable from never asking.

## Order

1. **Pilot before anything that might be long.** Same code, same machine, same settings,
   same case distribution — only the size is reduced, and it logs timestamps. If the
   task CANNOT be reduced, that is itself a project defect: it means it cannot be
   checkpointed or partially salvaged either.
2. **Take the rate from a steady-state window.** Startup transients (compilation, cache
   fill, input load) do not belong in the estimate: fitting on them errs in both
   directions and always in the more expensive one. Then check the cost trend over
   index: if items get more expensive (growing expressions, accumulating state, rising
   memory), linear extrapolation is a LOWER BOUND, not a forecast; measure two pilot
   sizes and fit the growth exponent.
3. **Record the forecast with its provenance** BEFORE launch: pilot size, window used,
   measured rate, scaling assumption. A forecast whose provenance does not fit in one
   line is an estimate dressed up as a number.
4. **Name the unit of real progress before launch.** Name the output the run exists for,
   and the file or table where it accumulates. A watchdog watches that counter. Log
   volume, CPU load, and process liveness are NOT progress: they are signs of activity,
   and a hung job emits activity too.
5. **A collapse in rate cancels the forecast the same minute.** Rate drops by a factor —
   the old ETA is dead, not "still helpful". Diagnose, re-measure, re-plan.
6. **Re-measure on any change:** new machine, new input mode, new working precision, new
   parameter range. Rate is a property of the configuration, not of the algorithm.

## Measurement caveats (reproduce these)

- **A single measurement is noisy (roughly 8-9 %).** A/B comparisons must **alternate
  and use medians**; one run being "faster" proves nothing. This is why "check on a
  known answer before the real task" matters more than speed.
- **The 2 h threshold is inherited experience, not a local measurement.** If the rule
  starts firing wrongly, fix it by recording a lesson, not by dropping it.

## Pitfalls this closes

- **Overnight launch without a measurement.** The task is pushed to end of day because
  "the night is free". In the morning it is half done, dead, or hung — and the night
  cost diagnosis, cleanup, and a day of plan. The calendar made the decision, not a
  measurement.
- **Intuitive ETA.** "An hour and a half, probably." In a human that is optimism; in a
  model it is confident confabulation in the grammar of measurement. Marker: the log the
  number came from does not exist. The question that kills it: **"measured from
  where?"**
- **Linear extrapolation of nonlinear cost.** Each item is a bit more expensive than the
  last: the pilot rate is the best rate the run will ever see, and the forecast is a
  lower bound presented as a prediction. The wall arrives hours after the promised
  finish.
- **A run that outlives a rethink.** The most expensive category: a measured-long route
  is pushed through anyway, because pushing feels like progress and rethinking feels
  like starting over. A day goes to rescuing the run while the reformulation that
  removes most of the work goes unconsidered.
- **The bigger-machine reflex.** Parallelism pays at most by its width, and only if the
  task splits cleanly. Restructuring removes the work itself — no width does that.
  Hardware comes AFTER the right structure.
- **Sunk cost.** "We've already spent so much, a shame to kill it." What is spent is not
  an argument to spend the rest: it is spent either way. The only live comparison is the
  measured remainder of THIS run against the full time of the restructured route, and
  the second often wins even starting from zero.
- **A treacherous probe.** The pilot ran with different flags, lower precision, warm
  caches, or an easier input — so the forecast describes a different computation.

## Forecast comparability gate

A numeric duration forecast is printed only if there are at least THREE comparable runs:
same models, settings, worker count, limits, and round count, each having completed all
requested rounds. Comparability by load requires that the number of rows, trace length,
and step count are EACH within a factor of 1.25 of the chosen load (this is an admission
gate, not a scaling formula: a similar row count does not make a deep trace equal to a
short answer).

- Print the MEDIAN and the observed range; the range is descriptive, NOT a confidence
  interval and not a promise for the next run.
- Fewer than three runs → only a coarse planning range marked `rough`; with no recorded
  timings at all, no number.
- Excluded from calibration: interrupted and failed rounds, overlapping turns, missing
  or mismatched round boundaries, resumes with different settings.
- A completed turn does not prove a completed round.
- Minute-granularity output is not a claim of minute precision.

## Worked shape

Forecast by `N / r` (steady-state rate window), then branch: below the threshold, launch
with a named progress unit and a rate-collapse rule; above it, restructure and record
the fresh-eyes verdict before the long launch is even discussed.

## Pre-launch check

- [ ] Pilot: same code, machine, settings, case distribution; timestamped log.
- [ ] Rate taken from a steady-state window; cost trend checked; scaling assumption
  named.
- [ ] Forecast recorded with one-line provenance.
- [ ] Forecast above threshold → restructuring candidates enumerated, fresh-eyes verdict
  recorded.
- [ ] Progress unit named, accumulation location and expected rate given.
- [ ] Rule armed: a rate collapse cancels the ETA and requires a re-plan.
- [ ] Change of machine, mode, or precision → re-measure before any new forecast.

Related: planted-truth controls (control before data), long-run verification (delivery
and verdict of a long run), cost-claim verification (unit cost).
