# Candidate Batch Evaluation Summary

- Run: `ablation-rerun-12cv-20261207-01`
- Candidates: 12
- Configurations: B0, B2, B3, F
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.
- Prediction metrics use valid predictions only. Failed or incomplete runs are reported separately and are never assigned a prediction score.

## Execution and prediction coverage

| Configuration | Planned runs | Completed runs | Failed runs | Valid predictions | Invalid or incomplete | Prediction coverage | Execution success rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | 12 | 11 | 1 | 11 | 0 | 0.9167 | 0.9167 |
| B2 | 12 | 2 | 10 | 2 | 0 | 0.1667 | 0.1667 |
| B3 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |
| F | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |

## Recommendation metrics over valid predictions

Metric `n` is the number of profiles contributing a value; `skipped` counts profiles where the metric applied but could not be computed.

| Configuration | Annotator | Metric n | Skipped | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 11 | 1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| B0 | annotator_2 | 11 | 1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| B2 | annotator_1 | 2 | 10 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| B2 | annotator_2 | 2 | 10 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| B3 | annotator_1 | 12 | 0 | 0.7500 | 0.7500 | 0.9167 | 0.8403 | 0.8442 |
| B3 | annotator_2 | 12 | 0 | 0.7500 | 0.7500 | 0.9167 | 0.8403 | 0.8442 |
| F | annotator_1 | 12 | 0 | 0.9167 | 0.9167 | 0.9167 | 0.9286 | 0.9167 |
| F | annotator_2 | 12 | 0 | 0.9167 | 0.9167 | 0.9167 | 0.9286 | 0.9167 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
The machine-readable `summary.json` carries the same counts and metric values, plus the per-run detail needed to audit coverage.
