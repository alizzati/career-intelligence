# Candidate Batch Evaluation Summary

- Run: `ablation12-b0b2b3f-20261129T192753Z`
- Candidates: 12
- Configurations: B0, B2, B3, F
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.

| Configuration | Annotator | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 | Failed cases |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 0.8889 | 0.8889 | 1.0000 | 0.9444 | 0.9590 | 3 |
| B0 | annotator_2 | 0.8889 | 0.8889 | 1.0000 | 0.9444 | 0.9590 | 3 |
| B2 | annotator_1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 9 |
| B2 | annotator_2 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 9 |
| B3 | annotator_1 | 0.0000 | 0.0000 | 0.3000 | 0.2346 | 0.1631 | 2 |
| B3 | annotator_2 | 0.0000 | 0.0000 | 0.3000 | 0.2346 | 0.1631 | 2 |
| F | annotator_1 | 0.0000 | 0.0000 | 0.3000 | 0.2346 | 0.1631 | 2 |
| F | annotator_2 | 0.0000 | 0.0000 | 0.3000 | 0.2346 | 0.1631 | 2 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
