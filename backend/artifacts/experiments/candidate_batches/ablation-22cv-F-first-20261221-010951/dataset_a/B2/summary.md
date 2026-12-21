# Candidate Batch Evaluation Summary

- Run: `ablation22-a-B2-20261221-010951`
- Candidates: 12
- Configurations: B2
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.
- Prediction metrics use valid predictions only. Failed or incomplete runs are reported separately and are never assigned a prediction score.

## Execution and prediction coverage

| Configuration | Planned runs | Completed runs | Failed runs | Valid predictions | Invalid or incomplete | Prediction coverage | Execution success rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| B2 | 12 | 5 | 7 | 5 | 0 | 0.4167 | 0.4167 |

## Recommendation metrics over valid predictions

Metric `n` is the number of profiles contributing a value; `skipped` counts profiles where the metric applied but could not be computed.

| Configuration | Annotator | Metric n | Skipped | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B2 | annotator_1 | 5 | 7 | 0.6000 | 0.6000 | 0.6000 | 0.6619 | 0.6000 |
| B2 | annotator_2 | 5 | 7 | 0.6000 | 0.6000 | 0.6000 | 0.6619 | 0.6000 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
The machine-readable `summary.json` carries the same counts and metric values, plus the per-run detail needed to audit coverage.
