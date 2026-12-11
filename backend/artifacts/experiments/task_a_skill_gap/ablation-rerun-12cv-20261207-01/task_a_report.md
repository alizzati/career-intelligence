# TASK A — Skill-Gap Evaluation

- Gold: `D:\IZZATI\Bismillah 2026 Sidang\career-intelligence\data\gold\skill_gap_gold.csv`
- Gold SHA-256: `b603b8f9b738dd24e65fe8070410ffc04f73220b206fcd1d11b01824830d3f54`
- Prediction batch: `D:\IZZATI\Bismillah 2026 Sidang\career-intelligence\backend\artifacts\experiments\candidate_batches\ablation-rerun-12cv-20261207-01`
- Gold file mtime (UTC): `2026-12-06T23:04:51.325205+00:00`
- Prediction batch checkpoint mtime (UTC): `2026-12-06T20:53:34.002711+00:00`
- Evaluator: existing `app.evaluation.evaluator.evaluate_report()` and `app.evaluation.metrics`; no metric definition was changed.

## Evaluation unit and metric definitions

- **Evaluation unit:** one `(candidate_id, required_skill_id)` pair from the gold file (194 gold rows across 12 candidates).
- **Status accuracy:** correct statuses / gold required skills. Denominator is the gold required-skill count; a predicted status outside the three canonical statuses counts as incorrect.
- **Per-status precision / recall / F1:** one-vs-rest over the three canonical statuses. A status with no predicted member has precision `0.0` when it has gold support, so F1 remains defined.
- **Macro-F1:** unweighted mean of per-status F1 over statuses with gold support. **Weighted-F1:** support-weighted mean over statuses with a defined F1.
- **Missing-set / claimed-only-set P/R/F1:** set comparison of each gap category against the corresponding gold set. An empty reference set yields `n/a`, never a perfect score.
- **Over-credit rate:** fraction of gold-`missing` skills that the prediction credited as either `matched_evidenced` or `matched_claimed_only`. This is the existing metric definition; it is not a fourth status and does not merge classes.
- **Unmatched-claim recall:** `n/a` because the gold standard contains no `unmatched_user_claim_keys`; the metric is not fabricated.
- **Protocol aggregate:** unweighted mean of per-candidate metric values (`evaluator._aggregate()`). `n` counts candidates with a computed value; `skipped` counts career-gated cases. This is **not** a pooled micro average.
- **Pooled diagnostic:** descriptive only. It concatenates career-matched candidate/skill rows and applies `classification_metrics()` once. It is not the protocol aggregate.

## Category treatment

- `matched_evidenced`: a required gold skill mapped from at least one workbook `Evidence` label. Scored as its own class; required for full credit.
- `matched_claimed_only`: a required gold skill mapped only from workbook `Skills` labels. Scored as its own class; it is a gap (evidence is missing).
- `missing`: a required gold skill with no mapped workbook label. Scored as its own class and used as the denominator of over-credit.
- No category is silently combined or dropped. `over_credit_rate` deliberately treats both matched classes as "credited", per its existing definition, but the three-class classification is kept separate.

## Per-candidate — evaluable

| Config | Candidate | Gold career | Pred career | n | Gold E/C/M | Pred E/C/M | Accuracy | Macro-F1 | Weighted-F1 | Over-credit (k/m) |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|
| B2 | A-Machine_Learning-1 | C07 | C07 | 21 | 6/13/2 | 21/0/0 | 0.2857 | 0.1481 | 0.1270 | 1.0000 (2/2) |
| B2 | SoftwareIzz | C03 | C03 | 18 | 2/1/15 | 0/0/18 | 0.8333 | 0.3030 | 0.7576 | 0.0000 (0/15) |
| B3 | A-Backend_Software_Engineer-1 | C01 | C01 | 15 | 2/13/0 | 0/15/0 | 0.8667 | 0.4643 | 0.8048 | n/a (no gold missing) |
| B3 | A-Data_Analyst-1 | C04 | C04 | 9 | 4/2/3 | 0/9/0 | 0.2222 | 0.1212 | 0.0808 | 1.0000 (3/3) |
| B3 | A-Data_Engineer-1 | C05 | C05 | 15 | 7/5/3 | 0/11/4 | 0.4667 | 0.4524 | 0.3381 | 0.0000 (0/3) |
| B3 | A-Data_Scientist-1 | C06 | C06 | 21 | 8/13/0 | 0/20/1 | 0.5714 | 0.3636 | 0.4502 | n/a (no gold missing) |
| B3 | A-Frontend-Software-Engineer-1 | C02 | C02 | 14 | 6/6/2 | 0/7/7 | 0.4286 | 0.3533 | 0.3272 | 0.0000 (0/2) |
| B3 | A-Fullstack_Software_Engineer-1 | C03 | C03 | 18 | 7/6/5 | 0/10/8 | 0.4444 | 0.3718 | 0.3376 | 0.2000 (1/5) |
| B3 | A-Machine_Learning-1 | C07 | C07 | 21 | 6/13/2 | 0/19/2 | 0.7143 | 0.6042 | 0.5982 | 0.0000 (0/2) |
| B3 | A-Machine_Learning-2 | C07 | C07 | 21 | 5/9/7 | 0/14/7 | 0.7619 | 0.5942 | 0.6687 | 0.0000 (0/7) |
| B3 | H-CybersecurityAnalyst-1 | C09 | C09 | 12 | 2/4/6 | 0/3/9 | 0.4167 | 0.2730 | 0.3619 | 0.3333 (2/6) |
| F | A-Backend_Software_Engineer-1 | C01 | C01 | 15 | 2/13/0 | 4/11/0 | 0.7333 | 0.5833 | 0.7667 | n/a (no gold missing) |
| F | A-Data_Analyst-1 | C04 | C04 | 9 | 4/2/3 | 2/7/0 | 0.4444 | 0.3704 | 0.3951 | 1.0000 (3/3) |
| F | A-Data_Engineer-1 | C05 | C05 | 15 | 7/5/3 | 0/11/4 | 0.4667 | 0.4524 | 0.3381 | 0.0000 (0/3) |
| F | A-Data_Scientist-1 | C06 | C06 | 21 | 8/13/0 | 14/6/1 | 0.4762 | 0.4833 | 0.4684 | n/a (no gold missing) |
| F | A-DevOps_Engineer-1 | C08 | C08 | 15 | 6/5/4 | 3/3/9 | 0.5333 | 0.5199 | 0.5085 | 0.0000 (0/4) |
| F | A-Frontend-Software-Engineer-1 | C02 | C02 | 14 | 6/6/2 | 3/4/7 | 0.5000 | 0.4963 | 0.5111 | 0.0000 (0/2) |
| F | A-Fullstack_Software_Engineer-1 | C03 | C03 | 18 | 7/6/5 | 0/11/7 | 0.4444 | 0.3791 | 0.3420 | 0.2000 (1/5) |
| F | A-Machine_Learning-1 | C07 | C07 | 21 | 6/13/2 | 6/13/2 | 0.7143 | 0.7564 | 0.7143 | 0.0000 (0/2) |
| F | A-Machine_Learning-2 | C07 | C07 | 21 | 5/9/7 | 4/10/7 | 0.8571 | 0.8363 | 0.8530 | 0.0000 (0/7) |
| F | A-QA_Engineer-1 | C10 | C10 | 15 | 4/5/6 | 0/5/10 | 0.5333 | 0.3833 | 0.4333 | 0.0000 (0/6) |
| F | H-CybersecurityAnalyst-1 | C09 | C09 | 12 | 2/4/6 | 0/3/9 | 0.4167 | 0.2730 | 0.3619 | 0.3333 (2/6) |

## Per-candidate — non-evaluable

These rows are excluded from all prediction metrics above; they are reported here with the exact reason so no failure is hidden.

| Config | Candidate | Gold career | Pred career | Reason |
|---|---|---|---|---|
| B0 | A-Backend_Software_Engineer-1 | C01 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-Data_Analyst-1 | C04 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-Data_Engineer-1 | C05 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-Data_Scientist-1 | C06 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-DevOps_Engineer-1 | C08 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-Frontend-Software-Engineer-1 | C02 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-Fullstack_Software_Engineer-1 | C03 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-Machine_Learning-1 | C07 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-Machine_Learning-2 | C07 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | A-QA_Engineer-1 | C10 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | SoftwareIzz | C03 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B0 | H-CybersecurityAnalyst-1 | C09 | - | B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable |
| B2 | A-Backend_Software_Engineer-1 | C01 | - | no canonical skill-gap prediction |
| B2 | A-Data_Analyst-1 | C04 | - | no canonical skill-gap prediction |
| B2 | A-Data_Engineer-1 | C05 | - | no canonical skill-gap prediction |
| B2 | A-Data_Scientist-1 | C06 | - | no canonical skill-gap prediction |
| B2 | A-DevOps_Engineer-1 | C08 | - | no canonical skill-gap prediction |
| B2 | A-Frontend-Software-Engineer-1 | C02 | - | no canonical skill-gap prediction |
| B2 | A-Fullstack_Software_Engineer-1 | C03 | - | no canonical skill-gap prediction |
| B2 | A-Machine_Learning-2 | C07 | - | no canonical skill-gap prediction |
| B2 | A-QA_Engineer-1 | C10 | - | no canonical skill-gap prediction |
| B2 | H-CybersecurityAnalyst-1 | C09 | - | no canonical skill-gap prediction |
| B3 | A-DevOps_Engineer-1 | C08 | C02 | predicted career 'C02' does not match gold career 'C08' |
| B3 | A-QA_Engineer-1 | C10 | C02 | predicted career 'C02' does not match gold career 'C10' |
| B3 | SoftwareIzz | C03 | C09 | predicted career 'C09' does not match gold career 'C03' |
| F | SoftwareIzz | C03 | C04 | predicted career 'C04' does not match gold career 'C03' |

## Protocol aggregates

| Config | Evaluable candidates | Macro-F1 | Weighted-F1 | Accuracy | Over-credit | Missing-set F1 | Claimed-only-set F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | 0/12 | n/a | n/a | n/a | n/a | n/a | n/a |
| B2 | 2/12 | 0.2256 | 0.4423 | 0.5595 | 0.5000 | 0.9091 | n/a |
| B3 | 9/12 | 0.3998 | 0.4408 | 0.5437 | 0.2190 | 0.7417 | 0.6129 |
| F | 11/12 | 0.5031 | 0.5175 | 0.5563 | 0.1704 | 0.7334 | 0.5515 |

## Per-status metrics (protocol aggregate)

| Config | Status | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| B0 | matched_evidenced | n/a | n/a | n/a |
| B0 | matched_claimed_only | n/a | n/a | n/a |
| B0 | missing | n/a | n/a | n/a |
| B2 | matched_evidenced | 0.1429 | 0.5000 | 0.2222 |
| B2 | matched_claimed_only | 0.0000 | 0.0000 | 0.0000 |
| B2 | missing | 0.4167 | 0.5000 | 0.4545 |
| B3 | matched_evidenced | 0.0000 | 0.0000 | 0.0000 |
| B3 | matched_claimed_only | 0.5205 | 0.8118 | 0.6129 |
| B3 | missing | 0.4975 | 0.7810 | 0.6358 |
| F | matched_evidenced | 0.3874 | 0.3197 | 0.3274 |
| F | matched_claimed_only | 0.5735 | 0.6138 | 0.5515 |
| F | missing | 0.5096 | 0.8296 | 0.6519 |

## Over-credit denominators

`k/m` is credited gold-missing skills over gold-missing skills across evaluable candidates that have at least one gold-missing skill. This rate is a **pooled diagnostic**; the protocol over-credit in the aggregate table is the unweighted mean of per-candidate rates and can differ (e.g. B2: protocol `0.5000` vs pooled `0.1176`).

| Config | Candidates with denominator | Credited k | Gold-missing m | Rate | Excluded evaluable candidates (no gold missing) |
|---|---:|---:|---:|---:|---|
| B0 | 0 | 0 | 0 | n/a | - |
| B2 | 2 | 2 | 17 | 0.1176 | - |
| B3 | 7 | 6 | 28 | 0.2143 | A-Backend_Software_Engineer-1, A-Data_Scientist-1 |
| F | 9 | 6 | 38 | 0.1579 | A-Backend_Software_Engineer-1, A-Data_Scientist-1 |

## Pooled diagnostic (career-matched only; not the protocol aggregate)

| Config | Candidates | Skills | Accuracy | Macro-F1 | Over-credit |
|---|---:|---:|---:|---:|---:|
| B0 | 0 | 0 | n/a | n/a | n/a |
| B2 | 2 | 39 | 0.5385 | 0.4236 | 0.1176 |
| B3 | 9 | 146 | 0.5753 | 0.4531 | 0.2143 |
| F | 11 | 176 | 0.5739 | 0.5652 | 0.1579 |

## Partial=false sensitivity

- `partial=false` candidates: A-Backend_Software_Engineer-1, A-Data_Analyst-1.
- `partial=true` candidates: 10 (A-Data_Engineer-1, A-Data_Scientist-1, A-DevOps_Engineer-1, A-Frontend-Software-Engineer-1, A-Fullstack_Software_Engineer-1, A-Machine_Learning-1, A-Machine_Learning-2, A-QA_Engineer-1, H-CybersecurityAnalyst-1, SoftwareIzz).
- Restricting to `partial=false` is a conservative check, not the primary result; it removes candidates that have at least one unmapped source label.

| Config | Candidates | Evaluable | Macro-F1 | Weighted-F1 | Accuracy | Over-credit (k/m) |
|---|---|---:|---:|---:|---:|---:|
| B2 | A-Backend_Software_Engineer-1, A-Data_Analyst-1 | 0/2 | n/a | n/a | n/a | n/a |
| B3 | A-Backend_Software_Engineer-1, A-Data_Analyst-1 | 2/2 | 0.2927 | 0.4428 | 0.5444 | 1.0000 (3/3) |
| F | A-Backend_Software_Engineer-1, A-Data_Analyst-1 | 2/2 | 0.4769 | 0.5809 | 0.5889 | 1.0000 (3/3) |

## Partial rows and unresolved source labels

- Reviewed mapping status counts: `mapped`=326, `uncertain`=13.
- `partial=true` means at least one source label on that workbook row has no approved OKB mapping. It does **not** mean a required-skill row is missing: every gold candidate still covers the full `CAREER_SKILL` set for its career.
- Unmapped labels are never credited. They can only reduce gold credit, so the gold remains a conservative reference; they do not create phantom requirements.
- The `partial=false` sensitivity row above is the direct check for whether the unresolved labels change the ranking of configurations.

## Leakage control

- The gold file is derived only from the review workbook, the reviewed label mapping, the OKB, and the frozen candidate-to-career subset; `derive_skill_gap_gold.py` never reads prediction artifacts.
- Predictions were produced by the existing batch before the gold file was created (timestamps above). The batch's normalized evaluation outputs have `references = null`, and case `references` contain only career labels.
- This script reads prediction artifacts and gold labels only to score them; it does not call any agent or regenerate predictions.

## Limitations

- B0 is not scored with canonical skill-gap metrics: it emits non-canonical LLM-inferred labels, and the existing configuration contract excludes it.
- B2 has only two valid predictions in this batch; its aggregate is reported for completeness but is not a stable estimate.
- Career-gated cases (predicted career differs from reference) are not scored; their rate is itself a system failure reported in the non-evaluable table.
- Gold is a three-category reference derived from workbook labels, not from independent human skill-gap annotation; construct validity is limited accordingly.

## Reproduction

```
# From the repository root:
python backend/scripts/evaluate_task_a_skill_gap.py

# Evaluation and gold-derivation tests:
cd backend
python -m pytest tests/test_evaluation_metrics.py tests/test_evaluation_framework.py tests/test_derive_skill_gap_gold.py -q
```
