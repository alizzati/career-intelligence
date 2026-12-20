# Candidate Batch Evaluation Summary

- Run: `ablation-new-12cv-20261218-03`
- Candidates: 12
- Configurations: B0, B2, B3, F
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.
- Prediction metrics use valid predictions only. Failed or incomplete runs are reported separately and are never assigned a prediction score.

## Execution and prediction coverage

| Configuration | Planned runs | Completed runs | Failed runs | Valid predictions | Invalid or incomplete | Prediction coverage | Execution success rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | 12 | 7 | 5 | 7 | 0 | 0.5833 | 0.5833 |
| B2 | 12 | 5 | 7 | 5 | 0 | 0.4167 | 0.4167 |
| B3 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |
| F | 12 | 8 | 4 | 8 | 0 | 0.6667 | 0.6667 |

## Recommendation metrics over valid predictions

Metric `n` is the number of profiles contributing a value; `skipped` counts profiles where the metric applied but could not be computed.

| Configuration | Annotator | Metric n | Skipped | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 7 | 5 | 0.5714 | 0.5714 | 0.5714 | 0.6361 | 0.5714 |
| B0 | annotator_2 | 7 | 5 | 0.5714 | 0.5714 | 0.5714 | 0.6361 | 0.5714 |
| B2 | annotator_1 | 5 | 7 | 0.4000 | 0.4000 | 0.6000 | 0.5667 | 0.5262 |
| B2 | annotator_2 | 5 | 7 | 0.4000 | 0.4000 | 0.6000 | 0.5667 | 0.5262 |
| B3 | annotator_1 | 12 | 0 | 0.0833 | 0.0833 | 0.3333 | 0.2933 | 0.2192 |
| B3 | annotator_2 | 12 | 0 | 0.0833 | 0.0833 | 0.3333 | 0.2933 | 0.2192 |
| F | annotator_1 | 8 | 4 | 0.1250 | 0.1250 | 0.2500 | 0.2939 | 0.1875 |
| F | annotator_2 | 8 | 4 | 0.1250 | 0.1250 | 0.2500 | 0.2939 | 0.1875 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
The machine-readable `summary.json` carries the same counts and metric values, plus the per-run detail needed to audit coverage.
