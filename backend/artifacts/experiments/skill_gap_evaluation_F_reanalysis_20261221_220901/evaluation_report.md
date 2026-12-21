# Rigorous Re-Evaluation of Skill-Gap Agent Classification Performance - Configuration F

- Generated (UTC): `2026-12-21T15:13:01.936377+00:00`
- Output directory: `D:/IZZATI/Bismillah 2026 Sidang/career-intelligence/backend/artifacts/experiments/skill_gap_evaluation_F_reanalysis_20261221_220901`
- Experiment: `ablation-22cv-F-first-20261221-010951`
- Protocol: `ablation14-independent-inputs/1.0`
- Configuration: `F` only
- Ground-truth workbook: `data/ground_truth/Skill_Classification.xlsx`
- Workbook SHA-256 at evaluation: `1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122`
- SHA-256 recorded in the task/previous evaluation: `842ca59683ce4a4c1aa04f35dcac13bced6171c405adf29ed7c87f84e4ab6190`

## 1. Executive answer

This is a Configuration-F-only classification audit, not a comparison with B0, B2, or B3. The only scientifically defensible score from the persisted F artifacts is a **conditional** score over records whose CV identity, candidate identity, career ID, and canonical Skill ID all align exactly.

The conditional cohort contains **4 CVs** and **54 CV-candidate-career-skill units**. Configuration F achieved accuracy `0.4630`, macro precision `0.4125`, macro recall `0.3867`, and **macro F1 `0.2918`**. Weighted F1 was `0.3602`. This is not a score for all 22 CVs.

The hardest category is `matched_claimed_only`: F1 is `0.0000` because none of the 8 true claim-only records was predicted as claim-only. The previous F1 = 0 result was caused by actual classification behavior, not by normalization or by aligning different skills as if they were the same task. Career alignment did reduce the eligible cohort, but all true claim-only records retained in both cohorts were career-aligned and none was correct.

Across all 22 CVs, F produced valid skill-gap output for 22/22 CVs, but only 4/22 used the workbook career target. The other 18 CVs are reported as output coverage, not scored as workbook-career classifications.

## 2. Workbook hash verification and snapshot status

The workbook hash observed before evaluation was `1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122`, which does **not** match the previously recorded hash `842ca59683ce4a4c1aa04f35dcac13bced6171c405adf29ed7c87f84e4ab6190`. The current workbook is therefore treated as the controlling ground truth for this reanalysis; the older hash is retained only to diagnose the previous evaluation. No workbook was modified.

The previous evaluation artifact records workbook hash `842ca59683ce4a4c1aa04f35dcac13bced6171c405adf29ed7c87f84e4ab6190` and macro F1 `0.3481` for F on a different eligible cohort. Its numbers are not mixed with the current metrics.

## 3. Ground-truth structure, keys, and semantic mapping

- Workbook rows: `348`; CVs: `22`; canonical skill IDs: `82`
- Raw labels: `{'missing': 230, 'matched_evidence': 92, 'claim_only': 26}`
- Composite evaluation key used: `CV Filename + Candidate ID + Career ID + Skill ID`
- Duplicate composite keys: `0`; duplicate CV-skill pairs: `0`; duplicate full rows: `0`
- Unstable CV identity groups: `0`; skill ID/name conflicts: `0`/`0`
- Unknown labels: `[]`
- Blank evidence rows: `230`; blank-evidence rows not labelled `missing`: `0`
- No row-position matching and no skill-name similarity matching were used.
- Excel row numbers are traceability references only, never matching keys.

| Workbook label | Agent category | Status | Validation | In metrics |
|---|---|---|---|---|
| matched_evidence | matched_evidenced | EQUIVALENT_NORMALIZED | VALIDATED | YES |
| claim_only | matched_claimed_only | EQUIVALENT_NORMALIZED | VALIDATED | YES |
| missing | missing | EQUIVALENT_EXACT | VALIDATED | YES |
| (no workbook category) | unmatched_user_claims | OUT_OF_SCOPE_AGENT_ONLY | VALIDATED_EXCLUSION | NO |

The mapping was validated from the workbook evidence fields and the frozen agent schema without an LLM. `claim_only` was kept separate from `missing`. Blank CV Section/Source Text/Evidence Explanation fields occur in `230` rows and all are `missing`; they were treated as structurally valid annotations.

## 4. Exact alignment methodology

1. CV identity: exact `CV Filename`, with case CV SHA-256 checked against the crosswalk hash.
2. Candidate identity: workbook Candidate ID is stable per CV; crosswalk `candidate_id` must equal case `candidate_id`.
3. Career identity: workbook `Career ID` must equal the persisted F skill-gap `career_id`. Different careers are never relabelled or treated as equivalent tasks.
4. Skill identity: exact canonical `Skill ID`. No name-based fallback was used.
5. Eligibility: exact CV + candidate + career + skill alignment, valid three-class labels, and no duplicate key.
6. Raw-versus-normalized F statuses mismatches: `0`; invalid predicted categories: `0`.
7. Workbook/crosswalk Career ID mismatches: `0`; case CV hash mismatches: `0`; candidate identity mismatches: `0`.
8. Annotator agreement: `{'AGREE': 22}`.

For every CV, the record-level dataset includes both ground-truth-only and prediction-only skill IDs. A career-mismatched CV was not discarded before skill overlap was measured; its overlap, GT-only, and prediction-only counts are reported in `per_cv_audit.csv`.

## 5. Exact evaluation population

- Included CVs: `Profile (31).pdf, Profile (43).pdf, Profile (44).pdf, Profile (48).pdf`
- CV count: `4`
- Evaluation units: `54`
- Duplicate final evaluation keys: `0`
- Confusion-matrix total check: `OK` (`54` vs `54`)

## 6. Classification performance - Configuration F only

| Metric | Value |
|---|---|
| Accuracy | 0.4630 |
| Macro Precision | 0.4125 |
| Macro Recall | 0.3867 |
| Macro F1 | 0.2918 |
| Weighted Precision | 0.5405 |
| Weighted Recall | 0.4630 |
| Weighted F1 | 0.3602 |
| CV count | 4 |
| CV-candidate-career-skill units | 54 |

Implementation: scikit-learn `1.10.0`. Accuracy is the exact-match ratio. Macro values are unweighted means over the three fixed classes; weighted values are weighted by ground-truth support.

| Class | Precision | Recall | F1 | Support | TP | FP | FN | Metric status |
|---|---|---|---|---|---|---|---|---|
| matched_evidenced | 0.8000 | 0.1600 | 0.2667 | 25 | 4 | 1 | 21 | DEFINED |
| matched_claimed_only | 0.0000 | 0.0000 | 0.0000 | 8 | 0 | 1 | 8 | DEFINED_ZERO |
| missing | 0.4375 | 1.0000 | 0.6087 | 21 | 21 | 27 | 0 | DEFINED |

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 4 | 1 | 20 | 25 |
| matched_claimed_only | 1 | 0 | 7 | 8 |
| missing | 0 | 0 | 21 | 21 |

![Configuration F confusion matrix](confusion_matrix_F.png)

Ground-truth distribution: `{'matched_evidenced': 25, 'missing': 21, 'matched_claimed_only': 8}`

Predicted distribution: `{'missing': 48, 'matched_evidenced': 5, 'matched_claimed_only': 1}`

| Rank | Actual | Predicted | Count | Example records |
|---|---|---|---|---|
| 1 | matched_evidenced | missing | 20 | Profile (31).pdf:S003; Profile (31).pdf:S014; Profile (31).pdf:S018; Profile (31).pdf:S021; Profile (31).pdf:S026; Profile (31).pdf:S032; Profile (31).pdf:S035; Profile (43).pdf:S037; Profile (43).pdf:S078; Profile (43).pdf:S079; Profile (43).pdf:S082; Profile (43).pdf:S083; Profile (48).pdf:S010; Profile (48).pdf:S012; Profile (48).pdf:S038; Profile (48).pdf:S042; Profile (48).pdf:S044; Profile (48).pdf:S065; Profile (48).pdf:S077; Profile (48).pdf:S079 |
| 2 | matched_claimed_only | missing | 7 | Profile (43).pdf:S084; Profile (44).pdf:S037; Profile (44).pdf:S079; Profile (48).pdf:S004; Profile (48).pdf:S013; Profile (48).pdf:S041; Profile (48).pdf:S043 |
| 3 | matched_evidenced | matched_claimed_only | 1 | Profile (48).pdf:S009 |
| 4 | matched_claimed_only | matched_evidenced | 1 | Profile (44).pdf:S049 |

The dominant error is over-prediction of `missing`. `missing` recall is high because nearly every true missing skill is found, but many evidenced and claim-only skills are also labelled missing.

## 7. Diagnosis of the previous `matched_claimed_only` F1 = 0

| Evaluation | Workbook SHA-256 | Eligible CVs | Eligible records | GT claim support | Predicted claim | Correct claim | claim->evidenced | claim->missing | False-positive claim predictions |
|---|---|---|---|---|---|---|---|---|---|
| Previous (204627) | 842ca59683ce4a4c1aa04f35dcac13bced6171c405adf29ed7c87f84e4ab6190 | 6 | 87 | 8 | 2 | 0 | 1 | 7 | 2 |
| Current reanalysis | 1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122 | 4 | 54 | 8 | 1 | 0 | 1 | 7 | 1 |

| Actual category | Predicted matched_claimed_only | Predicted matched_evidenced | Predicted missing | Total |
|---|---|---|---|---|
| claim_only / matched_claimed_only (previous) | 0 | 1 | 7 | 8 |
| claim_only / matched_claimed_only (current) | 0 | 1 | 7 | 8 |

In the previous eligible cohort, there were 8 ground-truth claim-only records, 2 predicted claim-only records, 0 correct claim-only predictions, 1 incorrectly predicted as matched-evidenced, and 7 incorrectly predicted as missing. The category was predicted 2 times, so it was not never predicted; it was never predicted correctly.

Of all 27 F rows with a claim-only ground-truth label in the previous artifact, 19 were excluded because their career target differed from the workbook. This changed the cohort size, but it did not create the zero: the 8 eligible claim-only records had exact career and skill alignment and were still misclassified.

The current workbook gives the same core diagnosis: 8 eligible claim-only records, 1 claim-only prediction, 0 correct, 1 promoted to evidenced, and 7 collapsed to missing. Of 26 claim-only workbook records in the current union, 18 are excluded because of career mismatch.

Category normalization is not the cause: raw F status buckets equaled normalized status maps for all cases, and the mapping table validates `claim_only` as equivalent to `matched_claimed_only` without merging it into `missing`. Alignment is also not the cause of the zero within the eligible claim-only records; it is a coverage limitation for the rest of the workbook.

## 8. Classification performance versus output coverage

| Coverage item | Count |
|---|---:|
| Total CVs processed | 22 |
| CVs with valid F skill-gap output | 22 |
| CVs with matching career targets | 4 |
| CVs with different career targets | 18 |
| Required skills in workbook | 348 |
| Required skills in F output | 348 |
| Aligned skill records used for metrics | 54 |
| Ground-truth records without prediction | 205 |
| Prediction records without ground truth | 205 |
| Career-mismatched records with shared Skill IDs | 89 |
| All excluded records | 499 |

Coverage counts are not classification metrics. No score was computed for career-mismatched CVs.

| CV | GT career | F career | Career | Skills GT/F | Shared | Exact aligned | GT only | Pred only | Overlap |
|---|---|---|---|---|---|---|---|---|---|
| Profile (27).pdf | C05 Data Engineer | C01 Backend Software Engineer | MISMATCH | 15/15 | 3 | 0 | 12 | 12 | OVERLAP |
| Profile (28).pdf | C07 Machine Learning Engineer | C01 Backend Software Engineer | MISMATCH | 21/15 | 2 | 0 | 19 | 13 | OVERLAP |
| Profile (29).pdf | C04 Data Analyst | C06 Data Scientist | MISMATCH | 9/21 | 7 | 0 | 2 | 14 | OVERLAP |
| Profile (30).pdf | C07 Machine Learning Engineer | C03 Full-Stack Software Engineer | MISMATCH | 21/18 | 2 | 0 | 19 | 16 | OVERLAP |
| Profile (31).pdf | C04 Data Analyst | C04 Data Analyst | MATCH | 9/9 | 9 | 9 | 0 | 0 | OVERLAP |
| Profile (32).pdf | C05 Data Engineer | C01 Backend Software Engineer | MISMATCH | 15/15 | 3 | 0 | 12 | 12 | OVERLAP |
| Profile (33).pdf | C07 Machine Learning Engineer | C06 Data Scientist | MISMATCH | 21/21 | 12 | 0 | 9 | 9 | OVERLAP |
| Profile (34).pdf | C07 Machine Learning Engineer | C01 Backend Software Engineer | MISMATCH | 21/15 | 2 | 0 | 19 | 13 | OVERLAP |
| Profile (35).pdf | C07 Machine Learning Engineer | C01 Backend Software Engineer | MISMATCH | 21/15 | 2 | 0 | 19 | 13 | OVERLAP |
| Profile (36).pdf | C07 Machine Learning Engineer | C06 Data Scientist | MISMATCH | 21/21 | 12 | 0 | 9 | 9 | OVERLAP |
| Profile (37).pdf | C07 Machine Learning Engineer | C06 Data Scientist | MISMATCH | 21/21 | 12 | 0 | 9 | 9 | OVERLAP |
| Profile (38).pdf | C04 Data Analyst | C01 Backend Software Engineer | MISMATCH | 9/15 | 1 | 0 | 8 | 14 | OVERLAP |
| Profile (39).pdf | C02 Frontend Software Engineer | C09 Cybersecurity Engineer/Analyst | MISMATCH | 14/12 | 2 | 0 | 12 | 10 | OVERLAP |
| Profile (40).pdf | C02 Frontend Software Engineer | C01 Backend Software Engineer | MISMATCH | 14/15 | 11 | 0 | 3 | 4 | OVERLAP |
| Profile (41).pdf | C02 Frontend Software Engineer | C01 Backend Software Engineer | MISMATCH | 14/15 | 11 | 0 | 3 | 4 | OVERLAP |
| Profile (42).pdf | C10 QA / Software Test Engineer | C06 Data Scientist | MISMATCH | 15/21 | 0 | 0 | 15 | 21 | NO_OVERLAP |
| Profile (43).pdf | C10 QA / Software Test Engineer | C10 QA / Software Test Engineer | MATCH | 15/15 | 15 | 15 | 0 | 0 | OVERLAP |
| Profile (44).pdf | C10 QA / Software Test Engineer | C10 QA / Software Test Engineer | MATCH | 15/15 | 15 | 15 | 0 | 0 | OVERLAP |
| Profile (45).pdf | C10 QA / Software Test Engineer | C04 Data Analyst | MISMATCH | 15/9 | 0 | 0 | 15 | 9 | NO_OVERLAP |
| Profile (46).pdf | C09 Cybersecurity Engineer/Analyst | C01 Backend Software Engineer | MISMATCH | 12/15 | 2 | 0 | 10 | 13 | OVERLAP |
| Profile (47).pdf | C08 DevOps Engineer | C01 Backend Software Engineer | MISMATCH | 15/15 | 5 | 0 | 10 | 10 | OVERLAP |
| Profile (48).pdf | C08 DevOps Engineer | C08 DevOps Engineer | MATCH | 15/15 | 15 | 15 | 0 | 0 | OVERLAP |

## 9. Ground-truth sufficiency and additional annotation requirement

The workbook is sufficient for the conditional cohort only. It labels required skills for each workbook Career ID; it does not label the required skills of the different career targets selected by F for the other 18 CVs.

To score those existing F outputs, annotations would be required for 294 F-target skill records using this exact key:

`CV Filename + Candidate ID + Career ID (F-selected) + Skill ID + Classification`

Supporting fields should be `CV Section`, `Source Text`, and `Evidence Explanation`. Alternatively, additional inference with the workbook/crosswalk career target would be necessary to obtain F predictions for the workbook task. Neither was performed. No labels were generated automatically, no agent prediction was used as ground truth, and no LLM was used to create labels.

## 10. Limitations

1. The conditional cohort is small and non-random; it is not representative of all 22 CVs.
2. Career-target mismatch removes 18 CVs from intrinsic classification scoring.
3. Class imbalance favors `missing`; high missing recall does not imply strong classification.
4. `unmatched_user_claims` has no workbook counterpart and is outside the evaluated three-class task.
5. Units are clustered within CVs; no statistical significance claim is made.
6. The workbook snapshot changed from the previously recorded hash, so previous and current cohorts are not interchangeable.

## 11. Zero-division handling

scikit-learn zero_division=0 for reported metrics. A separate diagnostic pass used zero_division=np.nan and captured UndefinedMetricWarning messages. Per-class rows carry metric_status so an undefined metric is never silently reported as genuine zero performance.

Undefined-metric warning messages captured: `0`. All three per-class metrics in the current cohort are defined; the zero claim-only F1 is genuine zero performance, not an undefined metric.

## 12. Reproducibility and artifacts

See `reproducibility.json` for hashes, versions, git state, source references, metric metadata, and hashes of generated files.

- `evaluation_report.md`
- `per_cv_audit.csv`
- `aligned_predictions.csv`
- `metrics_summary.csv`
- `per_class_metrics.csv`
- `confusion_matrix.csv`
- `category_mapping.csv`
- `coverage_and_exclusions.csv`
- `error_analysis.csv`
- `reproducibility.json`
- `confusion_matrix_F.png`
- `run_reanalysis.py`
