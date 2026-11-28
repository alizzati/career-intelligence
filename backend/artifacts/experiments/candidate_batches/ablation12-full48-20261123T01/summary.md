# Candidate Batch Evaluation Summary

- Run: `ablation12-full48-20261123T01`
- Candidates: 12
- Configurations: B0, B2, B3, F
- Labels: annotator reports remain separate; no consensus rule applied.
- Technology weight: unresolved; no `wT` applied.

| Configuration | Annotator | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 | Failed cases |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 | annotator_1 | 0.7778 | 0.7778 | 0.8889 | 0.8611 | 0.8479 | 3 |
| B0 | annotator_2 | 0.7778 | 0.7778 | 0.8889 | 0.8611 | 0.8479 | 3 |
| B2 | annotator_1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 10 |
| B2 | annotator_2 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 10 |
| B3 | annotator_1 | 0.0000 | 0.0000 | 0.2000 | 0.2179 | 0.1131 | 2 |
| B3 | annotator_2 | 0.0000 | 0.0000 | 0.2000 | 0.2179 | 0.1131 | 2 |
| F | annotator_1 | 0.0000 | 0.0000 | 0.2000 | 0.2179 | 0.1131 | 2 |
| F | annotator_2 | 0.0000 | 0.0000 | 0.2000 | 0.2179 | 0.1131 | 2 |

Failed or incomplete cases are listed in `summary.json` and `cases.csv`.
