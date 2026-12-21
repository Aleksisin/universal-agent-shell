---
name: idea-injection
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Find and rank improvement ideas for a project via structural lenses, novelty checks, and cheap pilots, then hand a shortlist to the operator for ratification. Use when asked what could be improved, or before planning a work window that needs candidate ideas."
---

# Idea injection — landscape → ideas → pilot → ratification

A cycle: gather the project's real landscape → generate candidates through structural lenses → deduplicate against existing records (novelty check) → kill weak candidates with a cheap pilot → hand survivors to the operator as a numbered batch. Implementation happens only after ratification.

## Input contract

- Required: project/repo name.
- Optional: a direction ("about routing", "about the UI panel"). Without a direction, cover all subsystems but keep the cap from step 4.

## 1. Landscape (never invent the base)

Collect FACTS, each with a source: README / AGENTS.md, `git log --oneline -30`, open TODOs or issues, tree structure, existing learnings or notes, and any live session history.

Anti-hallucination rule: every fact must be verifiable by reading a file or commit. A reference to a file or commit that does not exist means stop and redo the step.

## 1a. Duplicate check (before generating)

An imported technique may already be solved by an existing decision. Before generating candidates, search existing learnings, decisions/ADRs, test packages, scripts, and live artifacts. A found analog is a DUPLICATE with its carrier named, and the idea does not appear in the report.

Three traps:
- **The carrier is not necessarily a file.** An analog can be spread across decision records, test packages, and live sessions; search several carriers at once.
- **Verify a claimed saving before judging the carrier.** Decompose a quoted percentage from its primary source; a headline number may be the sum of two different measurements.
- **Keyword signals produce false positives on prose about the process itself.** Grep hits without reading context give plausible but empty findings. Do not treat a false positive as a finding.

## 1b. Grounding check (before generating)

An imported technique can be correct and still have no footing in your data. Measure the carrier first:

1. **Structure** — is there what the method walks on (tree/graph rather than a flat log)?
2. **Score** — is there a per-node value by which strategies can be compared?
3. **Variation** — is there more than one option at a decision point (otherwise there is nothing to lose by exploring)?

If any answer is "no", report the candidate as **"method sound, no footing"**: propose a cheap carrier fix, not an adoption. Ideas are never killed on paper — only a measurement kills them.

## 2. Generate through lenses

Each lens is a question to the landscape. Five lenses are the minimum; add project-specific ones as needed:
- **method-transfer** — what works in A (another project, industry, repo) and is untried in B?
- **contradiction** — which facts or metrics contradict each other?
- **untested-assumption** — what does everyone assume but nobody has measured?
- **scaling-regime** — which regime is unexamined? (e.g. behavior under load spikes, growth in worker count)
- **diagnostic** — what question has nobody asked? (what is logged but never analyzed?)

Rules: every candidate must rest on a fact from step 1 (fact → idea, not a wish). Quantity first — do NOT filter by taste here. Let pilots kill, not vibes.

## 3. Novelty check

Test each candidate against the work journal, state snapshot, learnings search, and git log. Verdicts:
- NEW — overlaps nothing;
- DUPLICATE(reference) — dropped;
- EXTENDS(reference) — already exists but the idea strengthens it; merge and record the effort as a delta.

## 4. Ranking

Table: candidate | lens | fact with source | value H/M/L | pilot cost | risk. Sort by value/cost. **Cap: at most 7 candidates in the report** — protection against "five thousand ideas".

## 5. Pilot (spike) for the top 2-3

Cheap experiment, budget about one hour per candidate. Killed by the pilot → record in learnings as a ban: "do not retry without new circumstances". Purely analytical ideas (docs, policy) are marked "no pilot".

### Piloting a third-party TOOL (linter, CLI, external repo)

Judge a tool by what it CATCHES on your code, not by its README:
- No build for your OS? Build from source in scratch and run it on 5-7 of YOUR targets; execution beats paper analysis. If it cannot be executed at all, the verdict is "footing not proven", NOT "not needed".
- Verify the tool's numbers with your own measurement before trusting them (long files vs `wc -l`, directory widths vs direct enumeration). If it matches on one class, trust the rest.
- Zero findings ≠ absence: with an unproven frontend write "0 findings, footing not proven", otherwise the zero legitimizes a rejection.
- Judge by CLASSES of findings, not by the total: break the output down by check type. A tool with a hundred findings where 90% are one class is judged by that class and by the contribution of the rest.
- Give a verdict per class ("module-cycle is useful, time-in-test is noisy"), not on the tool as a whole; report classes with H/M, not a tool ranking.
- Prove adoption by INTEGRATION and MUTATION, not by a green run: register the check in your own contour and show that with your own exclusions removed the known findings come back, and with them present the count is zero. A cell without a positive control is always green.
- An accepted gate starts with debt, not against it: an allow-list records current state (`--update-allow`), fails only on NEW or GROWN items, and a stale allow entry must fail too — otherwise an exception outlives its reason. Take the baseline from the COMMITTED state: a list built by `git ls-files` before `git add` of the newest file does not see it and fails right after commit; run `--update-allow` after `git add`, not before.
- Explain discrepancies with the tool's numbers rather than averaging them: if your own reader finds more, look for the frontend boundary (an unresolved import form) — that is the limit of trust in the third-party count, and it goes in the report.

## 6. Verdict to the operator

Table report: survivors + pilot-killed (with reason) + a numbered list of open items. Ratification is a batch directive "do 1-N". Do NOT implement before ratification.

## Limits

- Implementation without operator ratification is forbidden — including "obvious" small things: they go on the list, not into your hands.
- Do not break architecture decision boundaries; an idea requiring an ADR break is marked "requires ADR".
- Pilots live in a separate spike directory and are deleted after the verdict — never write into main or another task's worktree.

## Pitfalls

- An imported idea without a grounding check is a source of pretty but empty proposals; step 1b is mandatory for external techniques.
- An idea from your head instead of a fact from step 1 is the main source of garbage. Always fact → idea.
- Paper-killing ("probably won't work") is forbidden: only a pilot or an exact precedent (learning, ADR, commit) kills.
- Duplicates without a novelty check get re-litigated next window.
- A report without a table and numbers leaves the operator unable to answer "do 1-N".
- 40 candidates = 0 candidates: the step 4 cap is hard.

## Verification

- Every candidate in the report has: a lens, a fact with source, a novelty verdict.
- Pilot-killed candidates have a learnings record.
