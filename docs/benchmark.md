# Benchmark: BidCheck vs keyword-alert baseline

## Question

A tender alert tells you a notice exists. Does qualification
against a company profile actually remove noise, or does it just
relabel it? This benchmark measures that on the eval set, with a
baseline that behaves like an alert subscription.

## Method

- **Data:** the 26 fictional eval tenders in [`evals/`](../evals/),
  each scored against a segment profile pack. Expected verdicts
  are the bid-board judgement a human would make given that
  profile, written before running the scorer. `today` is pinned
  to 2026-12-21.
- **Keyword-alert baseline:** if any product keyword or profile
  CPV code appears in the tender, the notice is surfaced as a
  match (predicted QUALIFY); otherwise it is not surfaced
  (predicted DECLINE). No exclusions, no deadline, no country, no
  eligibility burden, no HOLD. This is what keyword/CPV alert
  subscriptions deliver.
- **BidCheck:** the full six-dimension assessment with hard caps
  (exclusion, past deadline, no product fit, short deadline).
- **Metrics:** verdict accuracy against the human verdict,
  QUALIFY precision and recall, and noise surfaced (notices
  predicted QUALIFY that the human would HOLD or DECLINE).
- **Reproduce:** `bidcheck benchmark` (or
  `PYTHONPATH=src python3 -m bidcheck.benchmark`). Code:
  [`src/bidcheck/benchmark.py`](../src/bidcheck/benchmark.py).
  The numbers below are the measured output of that command, not
  hand-computed.

## Results (measured)

| System | Verdict accuracy | Surfaced as QUALIFY | QUALIFY precision | QUALIFY recall | Noise surfaced |
|---|---:|---:|---:|---:|---:|
| BidCheck | 26/26 (100%) | 14 | 100% | 100% | 0 |
| Keyword alert baseline | 16/26 (62%) | 24 | 58% | 100% | 10 |

Reading: the keyword baseline finds everything worth qualifying
(100% recall, alerts are good at that), but it surfaces 24 of 26
notices as matches, 10 of which a bid board would hold or decline:
exclusion scope, a passed deadline, wrong country, incumbent
lock-in, heavy eligibility burden, a five-day deadline. That
noise is the senior reading time BidCheck exists to remove.
BidCheck surfaces the 14 true QUALIFY cases and puts the rest in
HOLD/DECLINE with reasons the board can overrule.

## Honest limits

- The eval set is **fictional and author-written**. Expected
  verdicts encode the same decision shapes the scorer was built
  for, so 100% is a regression result, not field accuracy on real
  tenders. Treat it as proof the rules fire as intended, nothing
  more.
- The baseline is deliberately the weakest credible comparator
  (pure keyword/CPV alerting). Commercial alert tools with human
  curation would score better; they also cost senior time or
  subscription fees, which is the trade this tool is about.
- 26 cases is small. The set grows by adding cases where the
  scorer and a human disagree; a failing case is a finding, and
  expected verdicts are not edited to inflate accuracy.
- No live-TED benchmark is claimed here: real shortlists include
  adjacent notices from broad CPV divisions, scored HOLD/DECLINE
  with reasons, and trimming CPV/keywords is the tuning step.
