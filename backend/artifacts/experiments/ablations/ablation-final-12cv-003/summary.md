# Candidate Batch Evaluation Summary

- Run: `ablation-final-12cv-003`
- Candidates: 12
- Configurations: B0, B2, B3, F
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.

| Configuration | Annotator | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 | Failed cases |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 3 |
| B0 | annotator_2 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 3 |
| B2 | annotator_1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 9 |
| B2 | annotator_2 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 9 |
| B3 | annotator_1 | 0.7500 | 0.7500 | 0.9167 | 0.8403 | 0.8442 | 0 |
| B3 | annotator_2 | 0.7500 | 0.7500 | 0.9167 | 0.8403 | 0.8442 | 0 |
| F | annotator_1 | 0.9167 | 0.9167 | 0.9167 | 0.9375 | 0.9167 | 0 |
| F | annotator_2 | 0.9167 | 0.9167 | 0.9167 | 0.9375 | 0.9167 | 0 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
