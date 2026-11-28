# Candidate-CV and Career Label Crosswalk

**Current status: READY for recommendation evaluation using the workbook annotator labels as single-category references.** This does not make the labels ground truth for skill extraction, skill gaps, roadmaps, or verification, nor does one labeled category imply the other nine careers are irrelevant.

## Current file match

The `Candidates Overview` sheet has 43 candidate rows. A recursive scan of `frontend/dignostic_testing/input_cvs/` found 43 files: 30 PDFs and 13 TXT files. Every workbook `file` value matches exactly one distinct basename in that folder.

| Check | Result |
|---|---:|
| Exact filename matches | 43 |
| Extension-only matches | 0 |
| Missing / ambiguous candidate matches | 0 / 0 |
| Duplicate filename assignments | 0 |
| Duplicate-content groups within `input_cvs/` | 0 |
| Matching files with SHA-256 recorded in the CSV | 43 |

No CV bodies were opened or text extracted. Hashes were calculated from file bytes. Match evidence is the exact workbook filename and unique path; each candidate ID, both original annotator labels, proposed career mappings, path, status, and hash are recorded in the machine-readable CSV.

## Frozen career-label mapping

The canonical names/IDs are retained from the frozen `CAREER` taxonomy. Nine labels are exact name matches; the requested cybersecurity alias is preserved as an alias. Both annotator fields map independently; their values are not combined or overwritten.

| Original label | Career ID | Frozen canonical career name | Mapping status |
|---|---|---|---|
| Backend Software Engineer | C01 | Backend Software Engineer | `EXACT` |
| Cybersecurity Analyst | C09 | Cybersecurity Engineer/Analyst | `ALIAS` |
| Data Analyst | C04 | Data Analyst | `EXACT` |
| Data Engineer | C05 | Data Engineer | `EXACT` |
| Data Scientist | C06 | Data Scientist | `EXACT` |
| DevOps Engineer | C08 | DevOps Engineer | `EXACT` |
| Frontend Software Engineer | C02 | Frontend Software Engineer | `EXACT` |
| Full-Stack Software Engineer | C03 | Full-Stack Software Engineer | `EXACT` |
| Machine Learning Engineer | C07 | Machine Learning Engineer | `EXACT` |
| QA / Software Test Engineer | C10 | QA / Software Test Engineer | `EXACT` |

## Annotation and scope

- `annotator_1`: 43/43 non-empty; `annotator_2`: 43/43 non-empty; disagreements: 0.
- All 10 distinct labels map unambiguously under the proposed mapping (9 `EXACT`, 1 `ALIAS`).
- The workbook's `user_claim_role` and `system_output` fields were not used as reference labels.
- The two annotator labels can be evaluated as single-category references for career recommendation. Report the single-label limitation; do not score all unlabeled careers as independently judged irrelevant.
- This crosswalk does not establish ground truth for skill extraction/normalization, skill-gap status, roadmap quality, or verifier fault detection.

The candidate/file linkage is complete for the current folder. A researcher may still confirm the alias and the intended interpretation of the annotator labels, but there are no unresolved file matches blocking a recommendation-only evaluation.

**Next action:** freeze this CSV as the input/reference manifest, then run the recommendation evaluation on these 43 matched profiles using the approved single-label policy. Preserve the existing career taxonomy and scoring decisions.

Machine-readable row-level crosswalk, including each file hash: `docs/experiments/candidate_cv_career_crosswalk_draft.csv`.