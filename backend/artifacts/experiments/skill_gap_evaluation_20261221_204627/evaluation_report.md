# Quantitative Evaluation of the Skill-Gap Agent using `Skill_Classification.xlsx`

- Generated (UTC): `2026-12-21T13:46:59.057636+00:00`
- Output directory: `D:/IZZATI/Bismillah 2026 Sidang/career-intelligence/backend/artifacts/experiments/skill_gap_evaluation_20261221_204627`
- Experiment: `ablation-22cv-F-first-20261221-010951`
- Protocol: `ablation14-independent-inputs/1.0`
- Ground-truth workbook: `data/ground_truth/Skill_Classification.xlsx` (SHA-256 `842ca59683ce4a4c1aa04f35dcac13bced6171c405adf29ed7c87f84e4ab6190`)

## Executive summary

The workbook contains `345` per-skill records from `22` CVs and `75` canonical skill IDs. The ground truth uses three labels for required career skills; the agent emits the same three semantically equivalent categories plus `unmatched_user_claims`, which has no workbook counterpart and is therefore not evaluated. The evaluation unit is a single-label, per-required-skill classification.

Eligibility is the dominant constraint. F produced aligned predictions for `87` skill records across `6` CVs; B2 for `72` records across `5` CVs; B3 for `38` records across `3` CVs. B0 has no Skill-Gap Agent output and is not evaluable. All other workbook records were excluded because the prediction was for a different career, invalid, or absent. These are different CV cohorts, so overall scores must not be read as a like-for-like configuration ranking.

Primary metrics on each configuration's eligible cohort:

| Config | Aligned n | CVs | Accuracy | Micro F1 | Macro P | Macro R | Macro F1 | Weighted P | Weighted R | Weighted F1 |
|---|---|---|---|---|---|---|---|---|---|---|
| F | 87 | 6 | 0.5517 | 0.5517 | 0.4733 | 0.4083 | 0.3481 | 0.6469 | 0.5517 | 0.4722 |
| B0 | 0 | 0 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| B2 | 72 | 5 | 0.4722 | 0.4722 | 0.3768 | 0.3524 | 0.2463 | 0.5302 | 0.4722 | 0.3328 |
| B3 | 38 | 3 | 0.3158 | 0.3158 | 0.1912 | 0.3810 | 0.2236 | 0.1397 | 0.3158 | 0.1750 |

The most difficult category is `matched_claimed_only` (mean F1 across eligible configurations `0.0606`); `matched_evidenced` also has low recall. The agent strongly over-predicts `missing`. No accuracy claim is made for B0 or for the full 22-CV cohort.

## 1. Objective and scope

Measure how accurately the existing Skill-Gap Agent classifies required skills from CV-derived profiles, using the newly supplied ground-truth workbook. This is an evaluation-only task: no source code, prompt, taxonomy, database, experiment artifact, or workbook was modified; no LLM call or experiment rerun was performed.

Included: per-required-skill, single-label, three-class classification with deterministic alignment on CV ID, career ID, and canonical skill ID.

Excluded: `unmatched_user_claims` (no ground truth), predictions for a different career than the workbook's Career ID, invalid/incomplete predictions, configurations without skill-gap output, and historical experiments (none were compatible and none were included).

## 2. Ground-truth dataset description

- Sheet: `Skill Classification`; `346` rows including header, `9` columns.
- CV records: `22` unique CV filenames.
- Skill records: `345`; unique canonical skill IDs: `75`.
- Labels: `{'missing': 203, 'matched_evidence': 115, 'claim_only': 27}`.
- Duplicate CV-skill pairs: `0`; duplicate full rows: `0`.
- Unknown labels: `[]`.
- 203 rows have blank CV Section/Source Text/Evidence Explanation; these are exactly the rows labelled `missing` and are structurally expected, not missing labels.
- Full structural audit: `dataset_audit.md`.

## 3. Category mapping methodology

Mapping was performed from the workbook label names, evidence-column semantics, and the agent's frozen schema. No LLM-generated mapping was used. The three required-skill categories are equivalent for the defined evaluation unit; the agent-only fourth category is reported, not silently merged.

| Ground-truth category | Agent category | Mapping status | Justification |
|---|---|---|---|
| matched_evidence | matched_evidenced | EQUIVALENT_NORMALIZED | Both denote a required career skill supported by CV evidence. The workbook supplies CV Section/Source Text/Evidence Explanation; the agent uses evidence_status='linked' from the deterministic engine. Label name normalized only; no semantic merging. |
| claim_only | matched_claimed_only | EQUIVALENT_NORMALIZED | Both denote a required career skill claimed by the user without linked evidence. No evidence fields are populated for these workbook rows. |
| missing | missing | EQUIVALENT_EXACT | Identical label and meaning: required by the career, no matching canonical user skill. |
| (no workbook category) | unmatched_user_claims | OUT_OF_SCOPE_AGENT_ONLY | Agent-only category for user claims with no canonical KB skill_id. The workbook has no claim-level ground truth and no rows for this category. It is excluded, not mapped to 'missing' and not counted as an error or a correct classification. |

Machine-readable mapping: `category_mapping.csv`.

## 4. Prediction alignment methodology

1. CV identity: exact `CV Filename` from the validated crosswalks; crosswalk CV hashes were compared with the case artifact `cv_sha256`. No row-position matching was used.
2. Career identity: exact `Career ID`; the workbook is career-specific and the agent result contains one selected career only. Mismatched careers are excluded, never relabelled.
3. Skill identity: exact canonical `Skill ID`; no skill-name similarity was used. For every aligned CV/career the workbook and prediction skill-ID sets matched exactly.
4. Duplicate control: one row per `(config, cv_id, skill_id)`; duplicates would be excluded (observed duplicate aligned rows: `0`).
5. Invalid/incomplete predictions are excluded and counted by reason. Missing predictions are not treated as correct or as `missing` classifications.
6. Traceability: each aligned/excluded row records the workbook row and the original case JSON path, hash, run ID, and OKB snapshot ID (`aligned_predictions.csv`).

## 5. Evaluation configurations and coverage

| Config | Attempted CVs | Successful executions | Skill-gap CVs | Career-matched CVs | GT records | Pred records | Aligned | Excluded | Career mismatch | Invalid | No skill-gap |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F | 22 | 22 | 22 | 6 | 345 | 348 | 87 | 395 | 395 | 0 | 0 |
| B0 | 22 | 22 | 0 | 0 | 345 | 0 | 0 | 345 | 0 | 0 | 345 |
| B2 | 22 | 5 | 5 | 5 | 345 | 72 | 72 | 273 | 0 | 273 | 0 |
| B3 | 22 | 22 | 22 | 3 | 345 | 309 | 38 | 458 | 458 | 0 | 0 |

- F/B0/B3 had full execution coverage; B0 nevertheless has no `required_skill_status` in its artifact (despite `capabilities.skill_gap` being labelled `AVAILABLE`), so it cannot be evaluated here.
- B2 had incomplete coverage: only 5/22 CVs produced valid skill-gap predictions.
- `coverage_and_exclusions.csv` contains overall and per-dataset counts plus all exclusion reasons.

## 6. Metric definitions

- Implementation: scikit-learn `1.10.0` functions `accuracy_score`, `precision_score`, `recall_score`, `f1_score`, `precision_recall_fscore_support`, and `confusion_matrix`.
- Label set (fixed for every configuration and comparison): `matched_evidenced, matched_claimed_only, missing`.
- Accuracy / micro precision / micro recall / micro F1: exact-match ratio for this single-label three-class task; micro P/R/F1 equal accuracy and are reported for completeness.
- Macro P/R/F1: unweighted mean over the three class values.
- Weighted P/R/F1: mean over class values weighted by ground-truth support.
- Per-class P/R/F1: one-vs-rest class values computed over the same fixed label set.
- Confusion matrix: rows = ground truth, columns = prediction, fixed class order; matrix totals were verified to equal the evaluated sample count.
- Zero division: scikit-learn zero_division=0 for reported metrics; a separate diagnostic pass with zero_division=np.nan captured UndefinedMetricWarning messages instead of suppressing them. Undefined per-class values are reported as 0.0 and flagged in dataset_audit.md/evaluation_report.md.
- Distinct diagnostic warnings captured: `0`.
- No multi-label metrics (Hamming loss, subset accuracy) were calculated because each evaluation unit has exactly one ground-truth label.
- All overall metrics use only aligned records; excluded samples are reported separately.

## 7. Overall results

| Config | Aligned n | CVs | Accuracy | Micro F1 | Macro P | Macro R | Macro F1 | Weighted P | Weighted R | Weighted F1 |
|---|---|---|---|---|---|---|---|---|---|---|
| F | 87 | 6 | 0.5517 | 0.5517 | 0.4733 | 0.4083 | 0.3481 | 0.6469 | 0.5517 | 0.4722 |
| B0 | 0 | 0 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| B2 | 72 | 5 | 0.4722 | 0.4722 | 0.3768 | 0.3524 | 0.2463 | 0.5302 | 0.4722 | 0.3328 |
| B3 | 38 | 3 | 0.3158 | 0.3158 | 0.1912 | 0.3810 | 0.2236 | 0.1397 | 0.3158 | 0.1750 |

B0 has no evaluable rows; metrics were not computed rather than set to zero.

## 8. Per-class results

| Config | Class | Precision | Recall | F1 | Support | Actual | Predicted |
|---|---|---|---|---|---|---|---|
| F | matched_evidenced | 0.9000 | 0.2250 | 0.3600 | 40 | 40 | 10 |
| F | matched_claimed_only | 0.0000 | 0.0000 | 0.0000 | 8 | 8 | 2 |
| F | missing | 0.5200 | 1.0000 | 0.6842 | 39 | 39 | 75 |
| B0 | N/A | N/A | N/A | N/A | 0 | 0 | 0 |
| B2 | matched_evidenced | 0.6667 | 0.0571 | 0.1053 | 35 | 35 | 3 |
| B2 | matched_claimed_only | 0.0000 | 0.0000 | 0.0000 | 5 | 5 | 0 |
| B2 | missing | 0.4638 | 1.0000 | 0.6337 | 32 | 32 | 69 |
| B3 | matched_evidenced | 0.0000 | 0.0000 | 0.0000 | 20 | 20 | 0 |
| B3 | matched_claimed_only | 0.2500 | 0.1429 | 0.1818 | 7 | 7 | 4 |
| B3 | missing | 0.3235 | 1.0000 | 0.4889 | 11 | 11 | 34 |

Class supports differ by configuration because the career-matched CV cohorts differ. Machine-readable values: `per_class_metrics.csv`.

## 9. Confusion matrices

Rows = ground truth, columns = prediction; class order is `matched_evidenced | matched_claimed_only | missing`.

### F (n=87, CVs=6)

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 9 | 2 | 29 | 40 |
| matched_claimed_only | 1 | 0 | 7 | 8 |
| missing | 0 | 0 | 39 | 39 |

![Confusion matrix F](confusion_matrix_F.png)

### B2 (n=72, CVs=5)

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 2 | 0 | 33 | 35 |
| matched_claimed_only | 1 | 0 | 4 | 5 |
| missing | 0 | 0 | 32 | 32 |

![Confusion matrix B2](confusion_matrix_B2.png)

### B3 (n=38, CVs=3)

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 0 | 3 | 17 | 20 |
| matched_claimed_only | 0 | 1 | 6 | 7 |
| missing | 0 | 0 | 11 | 11 |

![Confusion matrix B3](confusion_matrix_B3.png)

Machine-readable matrices: `confusion_matrices.csv`.

## 10. Paired-cohort comparison

Pairs use exactly the same CVs and `(cv_id, skill_id)` evaluation units in both configurations. These cohorts are extremely small and are descriptive only.

| Comparison | Shared CVs | Shared units | Acc A | Acc B | ΔAcc | Macro F1 A | Macro F1 B | ΔMacro F1 | Weighted F1 A | Weighted F1 B |
|---|---|---|---|---|---|---|---|---|---|---|
| F_vs_B2 | 1 | 9 | 0.2222 | 0.1111 | 0.1111 | 0.1481 | 0.0667 | 0.0815 | 0.2222 | 0.0222 |
| F_vs_B3 | 1 | 15 | 0.1333 | 0.1333 | 0.0000 | 0.0833 | 0.0833 | 0.0000 | 0.0333 | 0.0333 |
| B2_vs_B3 | 1 | 9 | 0.4444 | 0.3333 | 0.1111 | 0.3333 | 0.3148 | 0.0185 | 0.3889 | 0.2099 |
| F_vs_B0 | 0 | 0 |  |  |  |  |  |  |  |  |

- F vs B2 shares only `Profile (31).pdf` (9 units).
- F vs B3 shares only `Profile (48).pdf` (15 units).
- B2 vs B3 shares only `Profile (29).pdf` (9 units).
- F vs B0 shares no eligible units because B0 has no skill-gap predictions.
- No significance test is reported: the cohorts are tiny, units are clustered within CVs, and the overlapping CVs were not sampled for this comparison. Differences must not be interpreted as statistically meaningful.

Machine-readable paired results: `paired_cohort_metrics.csv`.

## 11. Data-quality findings

- Workbook `Career ID` differs from the experiment crosswalk's `annotator_1_canonical_name` for `7/22` CVs (see `dataset_audit.md`).
- Agent predictions were produced for the artifact's selected career, which differed from the workbook Career ID for 16 F CVs, 19 B3 CVs, and 17 B2 CVs; these CVs provide no row-wise skill-gap ground truth for this workbook.
- B2 has 17 invalid CV predictions (7 validation failures in dataset A, 10 model API failures in dataset B); B0 has no skill-gap output.
- No duplicate CV-skill pairs, unknown labels, inconsistent skill IDs/names, or duplicate aligned rows were found.
- All 22 case CV hashes matched the crosswalk hashes, confirming that the excluded CVs are not identity errors but career-target mismatches.

## 12. Limitations and threats to validity

1. **Career-target mismatch** is the dominant limitation. The workbook labels skills for a specific career, while many predictions are for a different career; this removes most CVs from quantitative evaluation.
2. **Small, non-random eligible cohorts**: 6 CVs (F), 5 CVs (B2), and 3 CVs (B3); paired cohorts contain only one CV each. These subsets are not representative of 22 CVs.
3. **Class imbalance**: `missing` dominates; a degenerate all-`missing` predictor would have high recall but near-zero precision for the positive classes.
4. **No claim-level ground truth**: `unmatched_user_claims` cannot be evaluated, so the agent's four-category output is only partially assessed.
5. **No statistical inference**: differences between configurations are descriptive and clustered by CV; no p-values or confidence intervals are claimed.
6. **Single workbook snapshot**: the evaluation depends on the supplied workbook hash; different career assignments or labels would change eligibility and metrics.
7. **Historical artifacts were not rerun or repaired**; only final persisted predictions were read.

## 13. Interpretation for the thesis

On the limited career-matched subset, F achieved the highest macro F1 (`0.3481`), followed by B2 (`0.2463`) and B3 (`0.2236`), but these configurations were evaluated on different CVs and must not be presented as a controlled ranking. The consistent failure mode is failure to recover evidenced and claim-only skills: the agent predicts `missing` for most such records. This is a useful qualitative finding, but the quantitative results are preliminary pending a ground truth whose career assignments match the prediction targets.

## 14. Reproducibility

See `reproducibility.json` for commit, dirty-tree status, workbook hash, package versions, experiment IDs, OKB snapshot IDs, prediction artifact hashes, and hashes of all generated  files. The evaluation script is saved as `run_evaluation.py` in this directory.
