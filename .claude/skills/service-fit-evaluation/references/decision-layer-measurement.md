# Measuring a decision/routing layer on YOUR OWN catalogs

Use when a vendor (or an open drop-in) promises to pick the right tool, skill,
model or subagent per turn, and the question is whether it beats what the machine
already has. All of it runs on local inference: zero cost, no key, no data leaving
the host — so the free path is measured first and the paid pilot only opens if the
free path fails.

## Subjects, one per question

| Subject | What it is | What it isolates |
|---|---|---|
| S2 | vector ranking of the whole catalog by local embeddings | pure retrieval |
| S1 | local model answering a Choice by reading the PROBABILITIES of candidate labels (`logprobs` + `top_logprobs`), never generated text | the typed-decision idea itself |
| C1 | a cheap hosted model answering the same lettered question in free text — a CONTROL, not the incumbent | the vendor's own published benchmark comparator |
| S4 | the incumbent: what the machine already does (the existing free-text contract, the agent's own index) | whether any new layer beats the status quo at all |
| S3 | the paid vendor endpoint | last, and only if S1/S2 miss the bar |

Give every subject the SAME shortlist per item, produced from the catalog once.
A difference between subjects must not be able to come from the candidate set.
Report, per subject: top-1, latency p50/p95, the three damage classes, and the
per-language split. Add a negative control scored the same way.

## Agent-shaped endpoint, if the wrapper expects one

The vendor wrappers usually take a base-URL override, so a ~200-line stdlib HTTP
server is enough to make the whole wrapper run on local inference and thereby
prove protocol parity (and produce its receipts) for free. Shape the answer as the
vendor's own schema, per question type, e.g.
`{"answers": {"<name>": {"type": "choice", "choice": <id>,
"probabilities": {id: p}, "confidence": p1 - p2}}}` — the wrapper validates the
fields, so a made-up shape fails loudly instead of silently scoring zero.

Read the probability of each candidate LABEL at the answer position and fold the
token distribution onto single letters, ignoring punctuation: one lettered pass
covers ~26 candidates. Above that, pre-rank with the embedder (S2) and pass the
survivors to the lettered pass — and name the coarse stage in the receipt, because
that part is retrieval, not the model.

`confidence = p1 - p2` is a readable statistic, NOT calibrated confidence — say so
in the receipt. The confidences actually observed did not separate right from
wrong: a negative item scored 0.98.

## Metrics that decided the case here (32 items, 29 positive, 140 skills)

| | top-1 | p50 latency | confidently wrong |
|---|---|---|---|
| S2 embeddings | 27/29 | 0.34 s | n/a |
| S1 local model | 26/29 | 1.56 s | 3 |
| S4 hosted comparator | 28/29 | 2.6 s (p95 14.6 s) | n/a |

The simple stage won on accuracy, cost and latency; the elaborate one only
produces a confidence number that was not trustworthy at this sample. That is the
result to expect and to test for, not to assume away.

## Reading the numbers: intervals, names, and the gate

State every hit rate at this sample size as an INTERVAL, or the verdict will rest
on one item. The three subjects here scored 26/29, 27/29 and 28/29 — mutually
indistinguishable (Wilson 95 percent: 73.6-96.4, 78.0-98.1, 82.8-99.4), so the
decision must be carried by the measured PROPERTIES: a 4.6x latency ratio, three
confidently-wrong picks against none, a p95 of 14.6 s against 0.4 s. Never write
the verdict as "the better one was more accurate".

Keep the DESIGN's subject names in the results table, and report an unrun subject
as unrun: a control that quietly inherits the incumbent's slot reads to the next
window as a comparison that never happened.

## Abstention is a threshold, and a threshold needs both sides

Adjacent negatives — requests that almost fit a catalog entry but fall outside
its scope — are what decides an abstention gate; trivial negatives (arithmetic, a
greeting, a joke) sit far below and prove nothing. Measured over the same 29
positive items, sweep instead of choosing:

| threshold | positives kept | adjacent negatives admitted |
|---|---|---|
| 0.20 | 29/29 | 8/12 |
| 0.25 | 28/29 | 4/12 |
| 0.30 | 27/29 | 1/12 |
| 0.35 | 23/29 | 1/12 |

No threshold both keeps the useful items and refuses the adjacent ones: the score
RANKS, it does not GATE. Report the sweep, and re-run it as the adjacent set grows
— the first clean gap on a small hand-picked negative set is an artefact of that
set, not a property of the router.

## Traps that cost rounds

- **Non-ASCII request bodies**: on Windows a payload with Cyrillic passed as a
  command-line argument arrives in the console code page and the server dies with
  `'utf-8' codec can't decode byte 0xcf`. Write the payload to a UTF-8 file and
  send it as a body file; make the server FAIL LOUDLY on undecodable input rather
  than repairing it silently.
- **A dependency that restarts mid-run**: a background inference/adapter process
  can be killed by the host. Build a retry (3 attempts, short pause) into every
  call of the harness, or one restart loses the whole run.
- **Reasoning-class comparators**: see the SKILL.md pitfall — an empty `content`
  is a budget artefact, not a model failure.
- **Labels are the weakest link**: authoring the expected answers yourself biases
  the numbers. Mark ambiguous items with the SET of acceptable answers, and when
the expected answer lands low in the full ranking, check whether the skill sitting
next to the request describes the case better than your label does — one of the
"lost" items here was a labelling error, not a retrieval failure.
- **Sandbox the whole harness**: build it in a scratch directory outside the
  project tree, keep per-item results in one JSON file written after every item,
  and never write into the project until the measurement justifies an artifact.
