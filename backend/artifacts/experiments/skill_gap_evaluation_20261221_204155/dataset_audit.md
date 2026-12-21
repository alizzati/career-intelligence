# Dataset Audit — Skill_Classification.xlsx

- Generated (UTC): `2026-12-21T13:45:53.759237+00:00`
- Workbook: `data/ground_truth/Skill_Classification.xlsx`
- SHA-256: `842ca59683ce4a4c1aa04f35dcac13bced6171c405adf29ed7c87f84e4ab6190`
- Size: `40174` bytes
- mtime (local): `2026-12-21T20:20:34.593535+07:00`
- Workbook was opened read-only; it was not modified.

## 1. Workbook structure

| Sheet | Rows (incl. header) | Columns |
|---|---|---|
| Skill Classification | 346 | 9 |

- Sheet names: `Skill Classification`
- Header row: 1
- Columns: `CV Filename, Career ID, Career Name, Skill ID, Skill Name, Classification, CV Section, Source Text, Evidence Explanation`

Inferred non-empty cell data types (openpyxl `data_type`; `s` = string):

| Column | Type counts |
|---|---|
| CV Filename | s:345 |
| Career ID | s:345 |
| Career Name | s:345 |
| Skill ID | s:345 |
| Skill Name | s:345 |
| Classification | s:345 |
| CV Section | s:142 |
| Source Text | s:142 |
| Evidence Explanation | s:142 |

## 2. Record and entity counts

| Item | Count |
|---|---|
| Skill records (data rows) | 345 |
| Unique CV identifiers (CV Filename) | 22 |
| Unique Skill IDs | 75 |
| Unique Skill Names | 75 |
| Unique Career IDs | 8 |
| Duplicate full rows | 0 |
| Duplicate CV-skill pairs | 0 |
| Skill IDs mapped to >1 name | 0 |
| Skill names mapped to >1 ID | 0 |

Rows per CV:

| CV Filename | Rows |
|---|---|
| Profile (27).pdf | 18 |
| Profile (28).pdf | 18 |
| Profile (29).pdf | 9 |
| Profile (30).pdf | 18 |
| Profile (31).pdf | 9 |
| Profile (32).pdf | 18 |
| Profile (33).pdf | 21 |
| Profile (34).pdf | 21 |
| Profile (35).pdf | 18 |
| Profile (36).pdf | 21 |
| Profile (37).pdf | 15 |
| Profile (38).pdf | 15 |
| Profile (39).pdf | 14 |
| Profile (40).pdf | 14 |
| Profile (41).pdf | 14 |
| Profile (42).pdf | 15 |
| Profile (43).pdf | 15 |
| Profile (44).pdf | 15 |
| Profile (45).pdf | 15 |
| Profile (46).pdf | 12 |
| Profile (47).pdf | 15 |
| Profile (48).pdf | 15 |

## 3. Category distribution

| Ground-truth label | Rows | Share |
|---|---|---|
| missing | 203 | 0.5884 |
| matched_evidence | 115 | 0.3333 |
| claim_only | 27 | 0.0783 |

Blank evidence columns by ground-truth label (blank evidence is expected for `missing`):

| Label | Rows with blank Evidence Explanation |
|---|---|
| claim_only | 0 |
| matched_evidence | 0 |
| missing | 203 |

## 4. Missing values, duplicates, and label consistency

| Column | Blank cells |
|---|---|
| CV Filename | 0 |
| Career ID | 0 |
| Career Name | 0 |
| Skill ID | 0 |
| Skill Name | 0 |
| Classification | 0 |
| CV Section | 203 |
| Source Text | 203 |
| Evidence Explanation | 203 |

- Unknown/unmappable ground-truth labels: `[]`
- Duplicate CV-skill pairs: `0` (none used twice in metrics)
- Duplicate final prediction artifacts for a CV/config: `[]`
- Duplicate aligned rows (config, CV, skill): `0`
- Case CV hash mismatches vs crosswalk: `[]`
- Workbook-only CVs vs crosswalk: `[]`
- Crosswalk-only CVs vs workbook: `[]`
- Workbook filename/CV-ID discrepancies: `[]`

## 5. Career ID distribution and experiment relationship

| Career ID | Career Name | Rows |
|---|---|---|
| C01 | Backend Software Engineer | 30 |
| C02 | Frontend Software Engineer | 42 |
| C03 | Full-Stack Software Engineer | 90 |
| C04 | Data Analyst | 18 |
| C07 | Machine Learning Engineer | 63 |
| C08 | DevOps Engineer | 30 |
| C09 | Cybersecurity Engineer/Analyst | 12 |
| C10 | QA / Software Test Engineer | 60 |

- Workbook career name differs from crosswalk `annotator_1_canonical_name` for `7/22` CVs:

| CV | Workbook career | Crosswalk career |
|---|---|---|
| Profile (27).pdf | 'Full-Stack Software Engineer' | 'Data Engineer' |
| Profile (28).pdf | 'Full-Stack Software Engineer' | 'Machine Learning Engineer' |
| Profile (30).pdf | 'Full-Stack Software Engineer' | 'Machine Learning Engineer' |
| Profile (32).pdf | 'Full-Stack Software Engineer' | 'Data Engineer' |
| Profile (35).pdf | 'Full-Stack Software Engineer' | 'Machine Learning Engineer' |
| Profile (37).pdf | 'Backend Software Engineer' | 'Machine Learning Engineer' |
| Profile (38).pdf | 'Backend Software Engineer' | 'Data Analyst' |

- The Skill-Gap Agent output is career-specific. A prediction for a different career cannot be compared row-wise with this workbook even when the CV and canonical skill ID match; those rows are excluded with reason `EXCLUDED_CAREER_MISMATCH`.

Predicted career differs from workbook Career ID for:

| Config | Count | CVs |
|---|---|---|
| F | 16 | Profile (27).pdf\|Profile (28).pdf\|Profile (29).pdf\|Profile (32).pdf\|Profile (33).pdf\|Profile (34).pdf\|Profile (35).pdf\|Profile (36).pdf\|Profile (37).pdf\|Profile (39).pdf\|Profile (40).pdf\|Profile (41).pdf\|Profile (42).pdf\|Profile (45).pdf\|Profile (46).pdf\|Profile (47).pdf |
| B0 | 22 | Profile (27).pdf\|Profile (28).pdf\|Profile (29).pdf\|Profile (30).pdf\|Profile (31).pdf\|Profile (32).pdf\|Profile (33).pdf\|Profile (34).pdf\|Profile (35).pdf\|Profile (36).pdf\|Profile (37).pdf\|Profile (38).pdf\|Profile (39).pdf\|Profile (40).pdf\|Profile (41).pdf\|Profile (42).pdf\|Profile (43).pdf\|Profile (44).pdf\|Profile (45).pdf\|Profile (46).pdf\|Profile (47).pdf\|Profile (48).pdf |
| B2 | 17 | Profile (27).pdf\|Profile (28).pdf\|Profile (30).pdf\|Profile (34).pdf\|Profile (35).pdf\|Profile (36).pdf\|Profile (38).pdf\|Profile (39).pdf\|Profile (40).pdf\|Profile (41).pdf\|Profile (42).pdf\|Profile (43).pdf\|Profile (44).pdf\|Profile (45).pdf\|Profile (46).pdf\|Profile (47).pdf\|Profile (48).pdf |
| B3 | 19 | Profile (27).pdf\|Profile (28).pdf\|Profile (30).pdf\|Profile (31).pdf\|Profile (32).pdf\|Profile (33).pdf\|Profile (34).pdf\|Profile (35).pdf\|Profile (36).pdf\|Profile (37).pdf\|Profile (38).pdf\|Profile (39).pdf\|Profile (40).pdf\|Profile (42).pdf\|Profile (43).pdf\|Profile (44).pdf\|Profile (45).pdf\|Profile (46).pdf\|Profile (47).pdf |

## 6. Mapping findings

| Ground-truth category | Agent category | Status | Justification |
|---|---|---|---|
| matched_evidence | matched_evidenced | EQUIVALENT_NORMALIZED | Both denote a required career skill supported by CV evidence. The workbook supplies CV Section/Source Text/Evidence Explanation; the agent uses evidence_status='linked' from the deterministic engine. Label name normalized only; no semantic merging. |
| claim_only | matched_claimed_only | EQUIVALENT_NORMALIZED | Both denote a required career skill claimed by the user without linked evidence. No evidence fields are populated for these workbook rows. |
| missing | missing | EQUIVALENT_EXACT | Identical label and meaning: required by the career, no matching canonical user skill. |
| (no workbook category) | unmatched_user_claims | OUT_OF_SCOPE_AGENT_ONLY | Agent-only category for user claims with no canonical KB skill_id. The workbook has no claim-level ground truth and no rows for this category. It is excluded, not mapped to 'missing' and not counted as an error or a correct classification. |

The three required-skill categories are semantically equivalent after label normalization. The agent's fourth category is a different evaluation unit (user claims outside canonical KB matching) and has no workbook ground truth; it is out of scope rather than silently merged.

## 7. Zero-division diagnostics

- Policy: scikit-learn zero_division=0 for reported metrics; a separate diagnostic pass with zero_division=np.nan captured UndefinedMetricWarning messages instead of suppressing them. Undefined per-class values are reported as 0.0 and flagged in dataset_audit.md/evaluation_report.md.
- Distinct diagnostic warnings captured: `0`
