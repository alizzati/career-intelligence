# Focused Skill-Gap Agent Evaluation Audit — Configuration F

- Generated (UTC): `2026-12-21T14:57:10.391352+00:00`
- Output directory: `D:/IZZATI/Bismillah 2026 Sidang/career-intelligence/backend/artifacts/experiments/configuration_f_skill_gap_audit_20261221_215357`
- Experiment: `ablation-22cv-F-first-20261221-010951`
- Protocol: `ablation14-independent-inputs/1.0`
- Configuration: `F` only
- Ground-truth workbook: `data/ground_truth/Skill_Classification.xlsx` (SHA-256 `1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122`)

## Executive summary

This report evaluates the intrinsic classification capability of the Skill-Gap Agent in Configuration F. It is not a comparative evaluation: no other configuration is included. The primary evaluation is **conditional skill-gap classification**, meaning a record is evaluated only when the career target used by the F Skill-Gap Agent output is identical to the career target represented by the workbook.

With the current workbook, 4/22 CVs satisfy that condition, giving 54 CV-skill evaluation units across 4 CVs. The remaining 18 CVs produced valid F skill-gap output but for a different career target, so they are reported only under end-to-end output coverage and are **not** scored as if they were equivalent ground-truth tasks.

On the conditional cohort, F obtained accuracy `0.4630`, macro F1 `0.2918`, and weighted F1 `0.3602`. The agent strongly over-predicts `missing`, and `matched_claimed_only` is the weakest category.

Note: the task brief refers to 16 excluded CVs from an earlier workbook snapshot. The current workbook hash `1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122` yields 18 mismatched CVs and 4 aligned CVs; this report uses the current workbook.

## A. Conditional Skill-Gap Classification

### A.1 Evaluation population

- Included CVs: `Profile (31).pdf, Profile (43).pdf, Profile (44).pdf, Profile (48).pdf`
- CV count: `4`
- CV-skill evaluation units: `54`
- Label set: `matched_evidenced`, `matched_claimed_only`, `missing`
- Alignment: exact `CV Filename`, exact `Career ID`, exact canonical `Skill ID`
- No row-position matching and no skill-name similarity matching were used.
- Duplicate aligned keys: `0`

### A.2 Primary metrics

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
| CV-skill evaluation units | 54 |
| Excluded records in this cohort | 499 |

Implementation: scikit-learn `1.10.0`. For this single-label multiclass task, accuracy is the exact-match ratio; macro values are unweighted means over the three classes; weighted values are means weighted by ground-truth support.

### A.3 Per-class metrics

| Class | Precision | Recall | F1 | Support | Actual | Predicted |
|---|---|---|---|---|---|---|
| matched_evidenced | 0.8000 | 0.1600 | 0.2667 | 25 | 25 | 5 |
| matched_claimed_only | 0.0000 | 0.0000 | 0.0000 | 8 | 8 | 1 |
| missing | 0.4375 | 1.0000 | 0.6087 | 21 | 21 | 48 |

### A.4 Confusion matrix

Rows are ground truth; columns are predictions.

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 4 | 1 | 20 | 25 |
| matched_claimed_only | 1 | 0 | 7 | 8 |
| missing | 0 | 0 | 21 | 21 |

Confusion-matrix total check: `OK` (`54` vs `54` evaluated units).

### A.5 Interpretation

`missing` has recall 1.0000 in this cohort but low precision, meaning nearly every true `missing` skill is found while many evidenced/claim-only skills are also labelled `missing`. `matched_claimed_only` is the hardest category. These results describe only the four career-aligned CVs and must not be generalized to all 22 CVs.

## B. End-to-End Skill-Gap Output Coverage

### B.1 Coverage summary

| Item | Count |
|---|---:|
| Total CVs processed | 22 |
| CVs with valid skill-gap output | 22 |
| CVs with career alignment | 4 |
| CVs with career mismatch | 18 |
| Workbook required-skill records | 348 |
| Predicted required-skill status records | 348 |
| CVs with identical GT/predicted required-skill ID sets | 4 |

No classification metrics were computed for mismatched-career CVs. Their skill-gap outputs answer a different career-specific classification question.

### B.2 Per-CV career target and required-skill investigation

| CV | Pred career | GT career | Crosswalk career | Required skills GT/pred | Shared IDs | Status | Aligned units | Exclusion reason |
|---|---|---|---|---|---|---|---|---|
| Profile (27).pdf | C01 (Backend Software Engineer) | C05 (Data Engineer) | C05 | 15/15 | 3 | CAREER_MISMATCH | 0 | Workbook Career ID 'C05' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (28).pdf | C01 (Backend Software Engineer) | C07 (Machine Learning Engineer) | C07 | 21/15 | 2 | CAREER_MISMATCH | 0 | Workbook Career ID 'C07' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (29).pdf | C06 (Data Scientist) | C04 (Data Analyst) | C04 | 9/21 | 7 | CAREER_MISMATCH | 0 | Workbook Career ID 'C04' != predicted career 'C06'; skill-gap output is career-specific |
| Profile (30).pdf | C03 (Full-Stack Software Engineer) | C07 (Machine Learning Engineer) | C07 | 21/18 | 2 | CAREER_MISMATCH | 0 | Workbook Career ID 'C07' != predicted career 'C03'; skill-gap output is career-specific |
| Profile (31).pdf | C04 (Data Analyst) | C04 (Data Analyst) | C04 | 9/9 | 9 | CAREER_ALIGNED | 9 | - |
| Profile (32).pdf | C01 (Backend Software Engineer) | C05 (Data Engineer) | C05 | 15/15 | 3 | CAREER_MISMATCH | 0 | Workbook Career ID 'C05' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (33).pdf | C06 (Data Scientist) | C07 (Machine Learning Engineer) | C07 | 21/21 | 12 | CAREER_MISMATCH | 0 | Workbook Career ID 'C07' != predicted career 'C06'; skill-gap output is career-specific |
| Profile (34).pdf | C01 (Backend Software Engineer) | C07 (Machine Learning Engineer) | C07 | 21/15 | 2 | CAREER_MISMATCH | 0 | Workbook Career ID 'C07' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (35).pdf | C01 (Backend Software Engineer) | C07 (Machine Learning Engineer) | C07 | 21/15 | 2 | CAREER_MISMATCH | 0 | Workbook Career ID 'C07' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (36).pdf | C06 (Data Scientist) | C07 (Machine Learning Engineer) | C07 | 21/21 | 12 | CAREER_MISMATCH | 0 | Workbook Career ID 'C07' != predicted career 'C06'; skill-gap output is career-specific |
| Profile (37).pdf | C06 (Data Scientist) | C07 (Machine Learning Engineer) | C07 | 21/21 | 12 | CAREER_MISMATCH | 0 | Workbook Career ID 'C07' != predicted career 'C06'; skill-gap output is career-specific |
| Profile (38).pdf | C01 (Backend Software Engineer) | C04 (Data Analyst) | C04 | 9/15 | 1 | CAREER_MISMATCH | 0 | Workbook Career ID 'C04' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (39).pdf | C09 (Cybersecurity Engineer/Analyst) | C02 (Frontend Software Engineer) | C02 | 14/12 | 2 | CAREER_MISMATCH | 0 | Workbook Career ID 'C02' != predicted career 'C09'; skill-gap output is career-specific |
| Profile (40).pdf | C01 (Backend Software Engineer) | C02 (Frontend Software Engineer) | C02 | 14/15 | 11 | CAREER_MISMATCH | 0 | Workbook Career ID 'C02' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (41).pdf | C01 (Backend Software Engineer) | C02 (Frontend Software Engineer) | C02 | 14/15 | 11 | CAREER_MISMATCH | 0 | Workbook Career ID 'C02' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (42).pdf | C06 (Data Scientist) | C10 (QA / Software Test Engineer) | C10 | 15/21 | 0 | CAREER_MISMATCH | 0 | Workbook Career ID 'C10' != predicted career 'C06'; skill-gap output is career-specific |
| Profile (43).pdf | C10 (QA / Software Test Engineer) | C10 (QA / Software Test Engineer) | C10 | 15/15 | 15 | CAREER_ALIGNED | 15 | - |
| Profile (44).pdf | C10 (QA / Software Test Engineer) | C10 (QA / Software Test Engineer) | C10 | 15/15 | 15 | CAREER_ALIGNED | 15 | - |
| Profile (45).pdf | C04 (Data Analyst) | C10 (QA / Software Test Engineer) | C10 | 15/9 | 0 | CAREER_MISMATCH | 0 | Workbook Career ID 'C10' != predicted career 'C04'; skill-gap output is career-specific |
| Profile (46).pdf | C01 (Backend Software Engineer) | C09 (Cybersecurity Engineer/Analyst) | C09 | 12/15 | 2 | CAREER_MISMATCH | 0 | Workbook Career ID 'C09' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (47).pdf | C01 (Backend Software Engineer) | C08 (DevOps Engineer) | C08 | 15/15 | 5 | CAREER_MISMATCH | 0 | Workbook Career ID 'C08' != predicted career 'C01'; skill-gap output is career-specific |
| Profile (48).pdf | C08 (DevOps Engineer) | C08 (DevOps Engineer) | C08 | 15/15 | 15 | CAREER_ALIGNED | 15 | - |

Distinct career-target pairs among mismatched CVs:

- `C01 (Backend Software Engineer) -> workbook C02 (Frontend Software Engineer)`
- `C01 (Backend Software Engineer) -> workbook C04 (Data Analyst)`
- `C01 (Backend Software Engineer) -> workbook C05 (Data Engineer)`
- `C01 (Backend Software Engineer) -> workbook C07 (Machine Learning Engineer)`
- `C01 (Backend Software Engineer) -> workbook C08 (DevOps Engineer)`
- `C01 (Backend Software Engineer) -> workbook C09 (Cybersecurity Engineer/Analyst)`
- `C03 (Full-Stack Software Engineer) -> workbook C07 (Machine Learning Engineer)`
- `C04 (Data Analyst) -> workbook C10 (QA / Software Test Engineer)`
- `C06 (Data Scientist) -> workbook C04 (Data Analyst)`
- `C06 (Data Scientist) -> workbook C07 (Machine Learning Engineer)`
- `C06 (Data Scientist) -> workbook C10 (QA / Software Test Engineer)`
- `C09 (Cybersecurity Engineer/Analyst) -> workbook C02 (Frontend Software Engineer)`

### B.3 Excluded CVs and exact reasons

All 18 mismatched CVs are excluded from Section A because the F output's career target differs from the workbook career target. Exact per-record reason: `Workbook Career ID '<id>' != predicted career '<id>'; skill-gap output is career-specific`. The per-CV `exclusion_reasons` column in `configuration_f_coverage.csv` gives the exact career-ID pair for every excluded CV, and `configuration_f_aligned_predictions.csv` gives the reason for every excluded CV-skill record.

## Methodological findings

1. **Career target used by F output**: read from the persisted normalized skill-gap `career_id` and raw `canonical_name` in each case artifact. All 22 F CVs have valid skill-gap output.
2. **Ground-truth career target**: read from workbook `Career ID`/`Career Name`. The workbook Career ID matches the crosswalk annotator-1 career ID for 22/22 CVs; annotator agreement counts are `{'AGREE': 22}`.
3. **Required skill sets**: identical for 4/22 CVs. Where the careers differ, the required skill ID sets also differ; these are not interchangeable classification targets.
4. **Cause of discrepancy**: the evidence points to different career assignments by the agent versus the independently established workbook/crosswalk target, not a taxonomy mapping failure. CV hashes match the crosswalk, the workbook agrees with both annotators, the OKB snapshot is consistent, and canonical skill IDs are reused exactly. No evidence of incorrect CV identity or corrupted data was found.
5. **Can the original F output be evaluated against the workbook without changing its input assumptions?** Only for the career-aligned CVs in Section A. For the mismatched CVs, evaluating against the workbook would require replacing the agent's predicted career target with the workbook career target, which would change the task. That was not done.

## Data integrity and traceability

- Workbook SHA-256: `1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122`
- Workbook rows: `348`; CVs: `22`; skill IDs: `82`
- Workbook labels: `{'missing': 230, 'matched_evidence': 92, 'claim_only': 26}`
- Blank evidence rows (all `missing`): `230`
- Duplicate CV-skill pairs: `0`; duplicate full rows: `0`
- Unknown labels: `[]`
- Skill ID/name conflicts: `0`/`0`
- Workbook-only CVs: `[]`; crosswalk-only CVs: `[]`
- Workbook/crosswalk career-ID mismatches: `0`
- Case CV hash mismatches: `0`
- Persisted F case artifacts: `22`
- Undefined-metric warnings captured: `0`

## Limitations

1. The conditional evaluation covers only 4 CVs and 54 skill units; it is not representative of all 22 CVs.
2. Career-target mismatch removes most CVs from the intrinsic classification cohort.
3. The workbook has no claim-level ground truth for `unmatched_user_claims`, so that agent category is outside the evaluated label set.
4. Class imbalance favors `missing`; high recall for `missing` is not evidence of strong overall classification.
5. No statistical inference is made; the cohort is small and clustered within CVs.
6. Historical artifacts were read only; no live inference or experiment rerun was performed.

## What additional data would be required

To score the 18 mismatched CVs without changing the agent's input assumptions, one of the following would be required: (a) persisted F predictions generated with the workbook/crosswalk career target for those CVs, or (b) ground-truth labels for the career target actually used by the F output. Neither exists in the current artifacts, and generating them would require a prohibited rerun or fabricated labels. Therefore those CVs are reported only as end-to-end output coverage.

## Reproducibility

See `configuration_f_reproducibility.json` for timestamps, repository state, hashes, package versions, input artifact references, metric implementation, and hashes of all generated files.
