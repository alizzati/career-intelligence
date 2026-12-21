# Candidate Batch Evaluation Summary

- Run: `ablation22-a-B0-20261221-010951`
- Candidates: 12
- Configurations: B0
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.
- Prediction metrics use valid predictions only. Failed or incomplete runs are reported separately and are never assigned a prediction score.

## Execution and prediction coverage

| Configuration | Planned runs | Completed runs | Failed runs | Valid predictions | Invalid or incomplete | Prediction coverage | Execution success rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |

## Recommendation metrics over valid predictions

Metric `n` is the number of profiles contributing a value; `skipped` counts profiles where the metric applied but could not be computed.

| Configuration | Annotator | Metric n | Skipped | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 12 | 0 | 0.3333 | 0.3333 | 0.5000 | 0.4920 | 0.4276 |
| B0 | annotator_2 | 12 | 0 | 0.3333 | 0.3333 | 0.5000 | 0.4920 | 0.4276 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
The machine-readable `summary.json` carries the same counts and metric values, plus the per-run detail needed to audit coverage.
