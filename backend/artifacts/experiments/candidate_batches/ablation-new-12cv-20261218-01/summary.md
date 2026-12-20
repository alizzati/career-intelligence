# Candidate Batch Evaluation Summary

- Run: `ablation-new-12cv-20261218-01`
- Candidates: 12
- Configurations: B0, B2, B3, F
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.
- Prediction metrics use valid predictions only. Failed or incomplete runs are reported separately and are never assigned a prediction score.

## Execution and prediction coverage

| Configuration | Planned runs | Completed runs | Failed runs | Valid predictions | Invalid or incomplete | Prediction coverage | Execution success rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | 12 | 6 | 6 | 6 | 0 | 0.5000 | 0.5000 |
| B2 | 12 | 3 | 9 | 3 | 0 | 0.2500 | 0.2500 |
| B3 | 12 | 0 | 12 | 0 | 0 | 0.0000 | 0.0000 |
| F | 12 | 0 | 12 | 0 | 0 | 0.0000 | 0.0000 |

## Recommendation metrics over valid predictions

Metric `n` is the number of profiles contributing a value; `skipped` counts profiles where the metric applied but could not be computed.

| Configuration | Annotator | Metric n | Skipped | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 6 | 6 | 0.3333 | 0.3333 | 0.6667 | 0.5208 | 0.5218 |
| B0 | annotator_2 | 6 | 6 | 0.3333 | 0.3333 | 0.6667 | 0.5208 | 0.5218 |
| B2 | annotator_1 | 3 | 9 | 0.3333 | 0.3333 | 0.3333 | 0.4259 | 0.3333 |
| B2 | annotator_2 | 3 | 9 | 0.3333 | 0.3333 | 0.3333 | 0.4259 | 0.3333 |
| B3 | annotator_1 | 0 | 12 | unavailable | unavailable | unavailable | unavailable | unavailable |
| B3 | annotator_2 | 0 | 12 | unavailable | unavailable | unavailable | unavailable | unavailable |
| F | annotator_1 | 0 | 12 | unavailable | unavailable | unavailable | unavailable | unavailable |
| F | annotator_2 | 0 | 12 | unavailable | unavailable | unavailable | unavailable | unavailable |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
The machine-readable `summary.json` carries the same counts and metric values, plus the per-run detail needed to audit coverage.
