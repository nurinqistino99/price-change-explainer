# Cost estimate

**Models:** `gpt-6-luna` (main) and `gemini-3.5-flash-lite` (comparison). **Run log:** `logs/run_log.jsonl`.
**Checked with:** `python src/cost_report.py 200` (reads the log and applies the prices below).

> `<UPDATE after re-running the evaluation with prompt v3: date of the run, number of questions in the log, and
> the new averages from cost_report.py. The figures below are from the runs logged on 2026-12-07 with the
> earlier payload, which also sent prices and file paths; prompt v3 sends less, so the cost per question should fall.>`

## Prices (USD per 1 million tokens)

| Model | Input | Output (includes reasoning tokens) | Pricing page | Read on |
| --- | ---: | ---: | --- | --- |
| gpt-6-luna | 0.10 | 0.50 | https://developers.openai.com/api/docs/pricing | 2026-12-07 `<confirm on the page>` |
| gemini-3.5-flash-lite | 0.30 | 2.50 | https://ai.google.dev/pricing | 2026-12-07 `<confirm on the page>` |

## Tokens per question (from the run log)

One question = one AI call (the comparison itself is done in code and costs nothing).

| Model | Calls in log | Avg tokens in | Avg tokens out | USD per question |
| --- | ---: | ---: | ---: | ---: |
| gpt-6-luna | 3 | 3,367 | 662 | 3,367 × 0.10/1M + 662 × 0.50/1M = **0.00067** |
| gemini-3.5-flash-lite | 1 | 4,384 | 191 | 4,384 × 0.30/1M + 191 × 2.50/1M = **0.00179** |

Cross-check with the evaluation tables: gpt-6-luna used about 3,270 tokens per call on average over 11 products,
in line with the log (difference under 20 %).

## Per month

Volume: 12 finished products; price questions come mostly at the year-end price round and after a mid-year
change. Assume up to 5 sales/distributor questions per product per week in the busy months plus re-runs:
about **200 questions a month** (a generous upper bound).

| Model | Per question | 200 questions / month | 12 months |
| --- | ---: | ---: | ---: |
| gpt-6-luna | USD 0.00067 | USD 0.13 | USD 1.61 |
| gemini-3.5-flash-lite | USD 0.00179 | USD 0.36 | USD 4.30 |

Even at 10 times the volume the cost stays under USD 5 a month with gpt-6-luna. The evaluation run itself costs
two calls per product (normal + injection test), 22 calls per model.

**Not included:** the time of the user, and retries after a failed call (a failed call that never returned is not billed).
