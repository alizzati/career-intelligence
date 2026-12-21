# Quantitative Evaluation of the Skill-Gap Agent using `Skill_Classification.xlsx`

- Generated (UTC): `2026-12-21T14:35:37.176040+00:00`
- Output directory: `D:/IZZATI/Bismillah 2026 Sidang/career-intelligence/backend/artifacts/experiments/skill_gap_evaluation_20261221_211754`
- Experiment: `ablation-22cv-F-first-20261221-010951`
- Protocol: `ablation14-independent-inputs/1.0`
- Ground-truth workbook: `data/ground_truth/Skill_Classification.xlsx` (SHA-256 `1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122`)

## Executive summary

The workbook contains `348` per-skill records from `22` CVs and `82` canonical skill IDs. The ground truth uses three labels for required career skills; the agent emits the same three semantically equivalent categories plus `unmatched_user_claims`, which has no workbook counterpart and is therefore not evaluated. The evaluation unit is a single-label, per-required-skill classification.

Eligibility is the dominant constraint. F produced aligned predictions for `54` skill records across `4` CVs; B2 for `39` records across `3` CVs; B3 for `38` records across `3` CVs. B0 has no Skill-Gap Agent output and is not evaluable. All other workbook records were excluded because the prediction was for a different career, invalid, or absent. These are different CV cohorts, so overall scores must not be read as a like-for-like configuration ranking.

Primary metrics on each configuration's eligible cohort:

| Config | Aligned n | CVs | Accuracy | Micro F1 | Macro P | Macro R | Macro F1 | Weighted P | Weighted R | Weighted F1 |
|---|---|---|---|---|---|---|---|---|---|---|
| F | 54 | 4 | 0.4630 | 0.4630 | 0.4125 | 0.3867 | 0.2918 | 0.5405 | 0.4630 | 0.3602 |
| B0 | 0 | 0 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| B2 | 39 | 3 | 0.5385 | 0.5385 | 0.3981 | 0.3750 | 0.3005 | 0.5306 | 0.5385 | 0.4230 |
| B3 | 38 | 3 | 0.3158 | 0.3158 | 0.1912 | 0.3810 | 0.2236 | 0.1397 | 0.3158 | 0.1750 |

The most difficult category is `matched_claimed_only` (mean F1 across eligible configurations `0.0606`); `matched_evidenced` also has low recall. The agent strongly over-predicts `missing`. No accuracy claim is made for B0 or for the full 22-CV cohort.

## 1. Objective and scope

Measure how accurately the existing Skill-Gap Agent classifies required skills from CV-derived profiles, using the newly supplied ground-truth workbook. This is an evaluation-only task: no source code, prompt, taxonomy, database, experiment artifact, or workbook was modified; no LLM call or experiment rerun was performed.

Included: per-required-skill, single-label, three-class classification with deterministic alignment on CV ID, career ID, and canonical skill ID.

Excluded: `unmatched_user_claims` (no ground truth), predictions for a different career than the workbook's Career ID, invalid/incomplete predictions, configurations without skill-gap output, and historical experiments (none were compatible and none were included).

## 2. Ground-truth dataset description

- Sheet: `Skill Classification`; `349` rows including header, `11` columns.
- CV records: `22` unique CV filenames.
- Skill records: `348`; unique canonical skill IDs: `82`.
- Labels: `{'missing': 230, 'matched_evidence': 92, 'claim_only': 26}`.
- Duplicate CV-skill pairs: `0`; duplicate full rows: `0`.
- Unknown labels: `[]`.
- 230 rows have blank CV Section/Source Text/Evidence Explanation; these are exactly the rows labelled `missing` and are structurally expected, not missing labels.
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
| F | 22 | 22 | 22 | 4 | 348 | 348 | 54 | 499 | 499 | 0 | 0 |
| B0 | 22 | 22 | 0 | 0 | 348 | 0 | 0 | 348 | 0 | 0 | 348 |
| B2 | 22 | 5 | 5 | 3 | 348 | 72 | 39 | 337 | 64 | 273 | 0 |
| B3 | 22 | 22 | 22 | 3 | 348 | 309 | 38 | 526 | 526 | 0 | 0 |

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
| F | 54 | 4 | 0.4630 | 0.4630 | 0.4125 | 0.3867 | 0.2918 | 0.5405 | 0.4630 | 0.3602 |
| B0 | 0 | 0 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| B2 | 39 | 3 | 0.5385 | 0.5385 | 0.3981 | 0.3750 | 0.3005 | 0.5306 | 0.5385 | 0.4230 |
| B3 | 38 | 3 | 0.3158 | 0.3158 | 0.1912 | 0.3810 | 0.2236 | 0.1397 | 0.3158 | 0.1750 |

B0 has no evaluable rows; metrics were not computed rather than set to zero.

## 8. Per-class results

| Config | Class | Precision | Recall | F1 | Support | Actual | Predicted |
|---|---|---|---|---|---|---|---|
| F | matched_evidenced | 0.8000 | 0.1600 | 0.2667 | 25 | 25 | 5 |
| F | matched_claimed_only | 0.0000 | 0.0000 | 0.0000 | 8 | 8 | 1 |
| F | missing | 0.4375 | 1.0000 | 0.6087 | 21 | 21 | 48 |
| B0 | N/A | N/A | N/A | N/A | 0 | 0 | 0 |
| B2 | matched_evidenced | 0.6667 | 0.1250 | 0.2105 | 16 | 16 | 3 |
| B2 | matched_claimed_only | 0.0000 | 0.0000 | 0.0000 | 4 | 4 | 0 |
| B2 | missing | 0.5278 | 1.0000 | 0.6909 | 19 | 19 | 36 |
| B3 | matched_evidenced | 0.0000 | 0.0000 | 0.0000 | 20 | 20 | 0 |
| B3 | matched_claimed_only | 0.2500 | 0.1429 | 0.1818 | 7 | 7 | 4 |
| B3 | missing | 0.3235 | 1.0000 | 0.4889 | 11 | 11 | 34 |

Class supports differ by configuration because the career-matched CV cohorts differ. Machine-readable values: `per_class_metrics.csv`.

## 9. Confusion matrices

Rows = ground truth, columns = prediction; class order is `matched_evidenced | matched_claimed_only | missing`.

### F (n=54, CVs=4)

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 4 | 1 | 20 | 25 |
| matched_claimed_only | 1 | 0 | 7 | 8 |
| missing | 0 | 0 | 21 | 21 |

![Confusion matrix F](confusion_matrix_F.png)

### B2 (n=39, CVs=3)

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 2 | 0 | 14 | 16 |
| matched_claimed_only | 1 | 0 | 3 | 4 |
| missing | 0 | 0 | 19 | 19 |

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

- F_vs_B2 shares `Profile (31).pdf` (9 units).
- F_vs_B3 shares `Profile (48).pdf` (15 units).
- B2_vs_B3 shares `Profile (29).pdf` (9 units).
- F vs B0 shares no eligible units because B0 has no skill-gap predictions.
- No significance test is reported: the cohorts are tiny, units are clustered within CVs, and the overlapping CVs were not sampled for this comparison. Differences must not be interpreted as statistically meaningful.

Machine-readable paired results: `paired_cohort_metrics.csv`.

## 11. Data-quality findings

- Workbook `Career ID` differs from the experiment crosswalk's `annotator_1_canonical_name` for `0/22` CVs (see `dataset_audit.md`).
- Agent predictions were produced for the artifact's selected career, which differed from the workbook Career ID for 18 F CVs, 22 B0 CVs, 19 B2 CVs, 19 B3 CVs; these CVs provide no row-wise skill-gap ground truth for this workbook.
- B2 has `17` invalid CV predictions (`LLMQuotaExceededError=10|ValidationError=1|ValueError=6`); B0 has no skill-gap output.
- Integrity checks: duplicate CV-skill pairs=`0`, unknown labels=`0`, skill-ID/name conflicts=`0`/`0`, duplicate aligned rows=`0`.
- All `88` case CV hashes matched the crosswalk hashes (`0` mismatches), confirming that the excluded CVs are not identity errors but career-target mismatches.

## 12. Limitations and threats to validity

1. **Career-target mismatch** is the dominant limitation. The workbook labels skills for a specific career, while many predictions are for a different career; this removes most CVs from quantitative evaluation.
2. **Small, non-random eligible cohorts**: 4 CVs (F), 3 CVs (B2), 3 CVs (B3); paired cohorts contain at most 1 CV(s). These subsets are not representative of 22 CVs.
3. **Class imbalance**: `missing` dominates; a degenerate all-`missing` predictor would have high recall but near-zero precision for the positive classes.
4. **No claim-level ground truth**: `unmatched_user_claims` cannot be evaluated, so the agent's four-category output is only partially assessed.
5. **No statistical inference**: differences between configurations are descriptive and clustered by CV; no p-values or confidence intervals are claimed.
6. **Single workbook snapshot**: the evaluation depends on the supplied workbook hash; different career assignments or labels would change eligibility and metrics.
7. **Historical artifacts were not rerun or repaired**; only final persisted predictions were read.

## 13. Interpretation for the thesis

On the limited career-matched subset, the macro F1 ranking was: B2 (`0.3005`), F (`0.2918`), B3 (`0.2236`), but these configurations were evaluated on different CVs and must not be presented as a controlled ranking. The consistent failure mode is failure to recover evidenced and claim-only skills: the agent predicts `missing` for most such records. This is a useful qualitative finding, but the quantitative results are preliminary pending a ground truth whose career assignments match the prediction targets.

## 14. Reproducibility

See `reproducibility.json` for commit, dirty-tree status, workbook hash, package versions, experiment IDs, OKB snapshot IDs, prediction artifact hashes, and hashes of all generated  files. The evaluation script is saved as `run_evaluation.py` in this directory.
