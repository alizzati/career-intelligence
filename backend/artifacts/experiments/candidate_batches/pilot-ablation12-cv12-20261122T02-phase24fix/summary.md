# Candidate Batch Evaluation Summary

- Run: `pilot-ablation12-cv12-20261122T02-phase24fix`
- Candidates: 1
- Configurations: B0, B2, B3, F
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.

| Configuration | Annotator | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 | Failed cases |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 0.0000 | 0.0000 | 1.0000 | 0.5000 | 0.6309 | 0 |
| B0 | annotator_2 | 0.0000 | 0.0000 | 1.0000 | 0.5000 | 0.6309 | 0 |
| B2 | annotator_1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 |
| B2 | annotator_2 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 |
| B3 | annotator_1 | 0.0000 | 0.0000 | 1.0000 | 0.3333 | 0.5000 | 0 |
| B3 | annotator_2 | 0.0000 | 0.0000 | 1.0000 | 0.3333 | 0.5000 | 0 |
| F | annotator_1 | 0.0000 | 0.0000 | 1.0000 | 0.3333 | 0.5000 | 0 |
| F | annotator_2 | 0.0000 | 0.0000 | 1.0000 | 0.3333 | 0.5000 | 0 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
