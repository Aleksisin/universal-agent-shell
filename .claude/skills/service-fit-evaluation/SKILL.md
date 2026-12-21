---
name: service-fit-evaluation
description: "Use when evaluating a service, plan, tool, model, harness or method for fit with a concrete project — SaaS quotas, APIs, proxies, vendor clients, open-source tools, model announcements."
version: 1.0.0
author: Hermes Agent
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Evaluation, VendorAssessment, Quotas, Proxies, SaaS]
    related_skills: [grounded-citations]
---

# Service-Fit Evaluation

Decide whether an external service, provider, plan, trial, tool, model, harness or method fits a concrete project. The deliverable is a **decision, not a survey**: verdict up front, a limits-vs-actuals table, the arithmetic behind it, and — if the answer is no — the paid tier or alternative that WOULD fit, with its price.

## Procedure

1. **Pin the intended use first.** Write down what the project will send: protocol, endpoints, monthly volume, concurrency, geography, language. Fit means something only relative to this profile — never evaluate in the abstract.
2. **Pull constraints from the vendor's own help docs**, not the landing page or reviews. Deciding limits live in Limitations / Restricted-targets / Fair-use / ToS pages, including error behavior on quota exhaustion (hard-stop 407 vs throttling 429). Cite them.
3. **Measure the project's actual load from local telemetry** (stats files, logs, token counters) and convert it into the quota's units. A quota is judged only against a measured burn rate.
4. **Build the limits-vs-actuals table** and let the arithmetic produce the verdict. One hard mismatch (a quota an order of magnitude under measured usage) ends the evaluation — no feature list recovers it.
5. **Check the ToS / restricted list for the intended traffic class.** Free tiers commonly exclude exactly the use case at hand; multi-accounting a free tier breaches the ToS — never propose it as a scaling path.
6. **Check what the repo already implements**: concurrency gates, backoff, cooldowns and pacing often solve the problem cheaper than an external service.
7. **Name what would fit instead** — a specific paid tier or alternative with its price. A rejection without an alternative is half an answer.

## Recipes

- **Pool bandwidth from token counters** (`stats.json` → GB/month): `bytes ≈ (input + output tokens) × 4`; add `0.15 × bytes + 4 × output tokens` for HTTP/JSON framing and SSE; `monthly ≈ total ÷ active_days × 30`. Order-of-magnitude accuracy only.
- **Credit-metered tariffs.** Multipliers differ per model and burn is invisible until measured. If a local gateway exposes a cost book, read THAT (billed `cost_per_1k` per model plus per-model sample counts; an account-merged book quotes a cheaper model's price). Cheapest real measure: lifetime spend ÷ request count. Otherwise take multipliers from service metadata and measure cost at TWO context volumes for linearity (non-linear = the meter counts cache, reasoning and output separately). Convert `credits per 1k tokens` into one day of measured volume and state a ROLE ("covers ~10% of one working day" = auxiliary tier), never a bare number. Read the balance before and after; report the delta — probes consume the meter.
- **Micro-model cost per turn from a catalog index**: a per-input-token routing call costs `index bytes ÷ 4` tokens; convert to $/call, $/turn, $/1000 turns, then state a ROLE (cheap enough to sit on every turn), not a saving — accuracy on YOUR language and corpus is the open question arithmetic cannot settle.
- **Benchmarks are comparable only WITH a corpus fingerprint.** A live corpus moves under the window: record item count plus a hash over sorted (name, body-hash) pairs; re-run the reference after any corpus change; state conclusions by the INVARIANT, not by measured size.

## Evidence rules by candidate type

### Service / plan / provider
- Judge quotas against measured burn rate, not marketing: a free gigabyte looks generous until GB/day is computed. Deciding constraints (quota reset day, non-replaceable IPs, US-only, user:pass-only auth) are never on the landing page — read the limitations doc.
- Verify the UNIT before converting: a `cost_per_1k` of unknown dimension (credits, not tokens) is not a money figure — measure in tokens and label the money side "not verified".
- An account's TIER, not the account, decides which integration path exists: automated entry (CLI, API, token on disk) is a plan-level property, so a live token plus an empty `subscriptionType` means inference is closed on that tier, not that the token expired. Read the tier BEFORE designing around the token.
- A channel reachable only by replaying a browser session cookie is not a candidate: say so and price the vendor's API key or paying tier. Separate a dead route from an auth-walled one (`405` on GET vs `401` on POST); read the client's auth from its shipped bundle, not marketing pages.
- A vendor's EXPLICIT PROHIBITION ends the integration question — never build the bypass. Deliver the documented refusal plus the LEGAL door, verified (check the binary's flag strings, not the docs).
- A credential or brand name in a process environment is NOT evidence of a link; confirm coupling from the app's own bundle. Probes occupying a single-slot session or metered balance owe cleanup: release the slot, confirm idle, report the delta. Worked example: `references/vendor-client-integration-boundaries.md`.

### Tool / repo (claimed in an announcement or review)
- An announcement is a claim set, not evidence. Verify each claim against the repo (`gh api repos/<o>/<r>`: stars, license, pushed_at, cadence, open-vs-closed issues) and by RUNNING the artifact here (`--version`, `--help`, one real end-to-end call). Separate confirmed / outdated / omitted — the silences decide adoption more than the claims (pre-1.0 pace, beta gaps, telemetry, hard prerequisites).
- Ask what the existing stack already covers, searching by the MECHANISM's terms, not the product name: the same idea usually lives elsewhere under another name (an EXTENDS). If overlap is high, adopt the narrow genuinely-new slice, not the whole workbench.
- Read the COMPOSITION before proposing integration: a project may be largely a modified copy of other repos (subtree, shell around another harness, vendored library). Measure the modified-from-elsewhere share and each upstream's licence — often only MECHANISMS are transferable ("idea-transfer, not code-transfer"). Quote a donor's own documented limitation in its words, never as your discovery.
- Installability on this host: a Python tool that installs can still die at IMPORT — probe per SUBCOMMAND and per SUBPACKAGE, never trust `--help`. Grep for POSIX-only modules (`fcntl`, `termios`, `resource`, `pwd`, `os.killpg`, `os.setsid`), read the `Operating System ::` classifiers and CI `runs-on:`, then in a scratch venv (`uv venv` + `uv pip install ./repo`) run `python -m <pkg>.cli <sub> --help` and `import <subpackage>`. Verdict: "installs, one subcommand blocked by fcntl", never "works" or "broken"; name the shim or WSL2, do not patch the vendor tree.
- Cleanup / dead-code finders: COUNSELOR (advisory scan) vs APPLIER (autopilot cut). Install in scratch, run `scan --json` on a COPY (mutating commands write state dirs into the scanned root), tally per tier, price each cut under the project's change process. The `safe` tier is a NAME-count claim (a framework-loaded entry point looks dead but breaks startup; hash-pinned lock files are closures, not manifests; cross-subsystem duplicates are often deliberate). A narrow test proves nothing about a cut — demand the full contour.
- Check the hub/index before pricing: absence means a manual install path that belongs in the candidate's COST.
- Measure against the project's OWN gap list, and let "no ready tool fits" be a verdict. Write the finding as the DECOMPOSITION: per step, name its class — already mechanised here / mechanisable by our own tool / needs an agent. Name an existing repo tool or guard before importing one.

### Surveying a catalog / trend ("find us tools for X")
- The listing must not set the frame. A high-star entry may be a CATALOG of other people's material while the real tool sits pages down. Query by the MECHANISM's terms, not the listing's topic word; a real candidate names its own mechanism in its one-line description ("auto-generated", "index of", "collection of" are not candidates). API numbers answer "is it alive", never "is it good here".
- Sweep the whole collection from its machine index (`repos.json`) in parallel, never the rendered table. Traps: (a) renames answer HTTP 200 with the NEW repo's metadata — compare listed name with `full_name`, call dead only on 404; (b) `NOASSERTION` means the parser failed — open the LICENSE and classify embeddable / readable-not-embeddable / unknown, watching for split or modified licences (code Apache + docs CC-BY is per-component); (c) star-sorted lists keep dormant projects on top — compute last-push age and read `archived`; (d) case-normalize the join key both sides or rows drop as "unresolved".
- Close with a negative cut: count mechanism terms across descriptions; a large category with zero hits is a finding about the LISTING. A description match does not prove implementation — confirm in the repo TREE.

### Model (weights + inference code)
- Before the pilot: (1) the WEIGHTS licence is separate from the code licence — read it in the weights repo and check it covers derivatives (fine-tune/LoRA/distill/embeddings); watch `region:` tags and territory clauses; (2) trace advertised capability through the PUBLIC entry point, not the paper (a flag set false in every shipped config means the paper describes what the code does not expose); (3) check the LEVEL at which the capability exists (group vs cell). After: compare against the DOMAIN baseline (a dumb per-source mean), not only a generic ML baseline; price inference per CONTEXT size, not per row.
- Announcement-only (no artifact): the artifact IS the benchmark table — read its PROVENANCE first ("as reported on the official release website" means the vendor did not rerun comparators: recount leadership yourself; a missing limitations section is a finding; a demo the paper calls "selected" is not evidence). Check "open": list the org's repos — README + LICENSE + images + PDF is an announcement repo, not code.
- Read the release FILE LIST for whether the decisive component ships (a `Base` checkpoint with no chat template has no consumer). Check role (Base / Instruct / RLHF) and entry protocol (`auto_map`, `trust_remote_code`, special tokens). Verify "nobody ships this architecture" against the source's own baseline table, not memory.
- Probe the RUNTIME by name with a control: grep the shipped binary for the architecture string AND architectures you know it carries. A community GGUF needs the converter's fork unless upstream; a converter whose patches "were not committed" is a prerequisite. Name the artifact run — numbers belong to the quant, not the release.
- Residency is decided by FILES, not parameter count: a quant tier is set by VRAM minus context; a sparse MoE's active parameters are per-token maths, every byte of the unique parameters must be resident. Check what is already on the card, and check harness pins (vLLM/transformers, FlashAttention, target OS) against this platform before a pilot plan. Endpoint readiness costs two probes: a request without a key (a structural 401 proves the route is alive) and open issues about error frequency.
- Card fields are machine-readable constraints: a missing `model-index` means self-reported numbers; a ~0.05 "SOTA" margin over a specialist is top-of-dense-group, not leadership; a Citation to another model's paper plus "report coming soon" means no report and no eval code. A number in an announcement is a METRIC, not the artifact's ROLE; a reasoning-class comparator with a small `max_tokens` returns empty content (give >= 1500). Routing-layer harness: `references/decision-layer-measurement.md`.

### Harness / method announcement
- Deciding check FIRST: announced numbers come from a component (search loop, selection rule, eval dataset) often absent from the repo even when a runtime extension ships. Read the tree before any pilot and say plainly that only mechanisms are transferable. Probe installability with one command — a different stack ends "install and try" cheaper than a pilot.
- Replace vendor percentages with a measurement of OUR contour (cache-read share, size and repeat rate of large tool results, context per call, action->validation pairs) and report the measured CEILING of the affected class with bounds (conservative count = lower, extrapolation = upper).
- Deliver idea-transfer as a TABLE: donor rule, our measurement it addresses (number + where reported), rule adopted, carrier, check cell. Mark mechanisms our stack already covers as covered, with the covering file.
- Before adopting an instrument that removes a FAILURE CLASS, measure that class's frequency in the live store from its own columns: a remedy for a zero-base class costs a rewrite for nothing. Check the contract's REQUIRED fields first — a contract demanding prose cannot be met by a typed model. If the mechanism needs a metric this stack lacks, the finding is an INSTRUMENT-FIRST precondition, not a pilot.

### Router / decision layer / document parsing / account bridges
- Score a routing layer by DAMAGE CLASS, not one hit rate: (a) coarse stage dropped the right candidate, (b) a wrong candidate was named, (c) a wrong candidate was named with high confidence. Only (c) is dangerous unattended; report the cells separately.
- A "nothing fits" verdict is its own measurement, and trivial negatives prove nothing: build the negative set from items that ALMOST fit the catalog before claiming an abstention gate. State small-n hit rates as INTERVALS; let the verdict rest on measured properties, never a one-item gap.
- Free analogue before a paid pilot: look for a PROTOCOL-COMPATIBLE open-weights drop-in and measure the local free path on YOUR catalog and language before quoting vendor benchmarks. Run both on the SAME shortlist per item; let the fancier path earn its cost (a vector ranker can beat a logprob-reading model at a fraction of the latency with fewer confident errors).
- OCR / document parsing for a contour that already has an engine: agreement between two engines is NOT accuracy and decides nothing; only an exact reference decides. Score against the project's own text layer where one exists, else against the incumbent engine (set-F1 over word sets); classify the two DIRECTIONAL difference lists (only candidate / only incumbent) and split markup, orthography, script choice and lost digits before quoting errors. Build a fixture with EXACT ground truth in the project's own language and run the incumbent on the SAME fixture; a synthetic fixture measures a REGIME, not the product — report both halves; test both sizes if offered.
- MCP bridge to a personal account: count tools from the live registration and again after `read-only` filtering, not from the README — read-only may still leave contacts, global search or external transcription. On Windows check the ACL instead of trusting `chmod 0600`. A run with fake credentials and a substituted client is LOCAL: it proves no handshake or account access.

## Pitfalls (measurement discipline)

- **A before/after delta on corrected DATA is an OUTCOME, not evidence of mechanism.** "The model exploited the defect" names a mechanism the measurement does not give — measure the ranking of defective units separately; write "benefited from the defect". Same misreading: AP ties read as model differences; a contour mismatch read as noise when it was a contour shift.
- **A post-hoc filter on a finished column is not a robustness check** — a different counterfactual (removes rows and changes the denominator instead of re-ranking corrected rows into the numerator). Check verdict stability by RE-RUNNING on corrected data or comparing two versions of the affected window; compare output composition (wins, counters, order), not means.
- **A tool's failure is a claim about YOUR anchor, not the file.** On a failed match, dump the bytes and compare character by character before blaming the tool; hash and size before/after must be unchanged; hold `count(ANCHOR) != 1` in scripted anchors.
- **Data-defect signals live in the DATA, not in model columns.** Equal unique-value counts across models is a property of the SCALE, not proof the defect hit all equally; any window with a data defect is a recomputation candidate.
- Infrastructure checks: verify the package path and argument before a mutation battery (a script inside a package needs the PACKAGE root); in a Go MCP handler a refusal arrives as a result with `IsError`, not a transport error; a door not carrying `policy.Allowed` leaks by SUBTRACTION, and two doors with one purpose are not independent under single mutations — build an observable holder or the battery reports false kills.
- Gate base choice: risk class depends on the BASE, and merges with neighbouring branches shift it — measure 2-3 bases and never pick the one giving a low class (a merge commit collapses the range). Attribute a gate signal to the right files (`git diff <base>..HEAD --name-only`); do not call fixture fixes in a foreign clone a product fix.

## Limits

- Arithmetic settles quotas, costs and residency; it cannot settle accuracy, quality or fit on YOUR language and corpus — name that as the open question.
- "Not established" is a valid and required verdict: never write an unverified model, price or capability into a config on the strength of a listing you could not read.
- Vendor benchmarks are claims; only a fixture, a reference or a measurement of our own contour is evidence.
