# CHECK 1 — Candidate Row Integrity (12-CV ablation subset)

**Date:** 2026-12-07
**Status:** read-only check; the workbook was not modified.
**Scope:** the 12 candidates in `docs/experiments/ABLATION_CV_SUBSET_12.csv`.

## Method

For each subset candidate, take that candidate's `Skills` labels from
`data/ground_truth/Candidate_Profiles_Data.xlsx`, normalize each label with
case-fold + whitespace collapse only, and test whether it occurs verbatim as a
substring of each of the 12 frozen, PII-redacted CV texts
(`backend/artifacts/experiments/candidate_batches/ablation-final-12cv-20261206-03/frozen_inputs/<candidate_id>.json`,
field `bundle.extracted_cv_text`, normalized the same way).

No system normalizer, no fuzzy matching, no `system_output`, no skill-ID mapping.
The fraction reported is `matched labels / candidate's Skills labels`.

## Own-CV fraction

| candidate | labels | own fraction | best-matching CV | best fraction | own is best? |
|---|---|---|---|---|---|
| A-Backend_Software_Engineer-1 | 8 | **0.000** | H-CybersecurityAnalyst-1 | **0.750** | **NO** |
| A-Data_Analyst-1 | 8 | 1.000 | own | 1.000 | yes |
| A-Data_Engineer-1 | 26 | 1.000 | own | 1.000 | yes |
| A-Data_Scientist-1 | 36 | 1.000 | own | 1.000 | yes |
| A-DevOps_Engineer-1 | 26 | 1.000 | own | 1.000 | yes |
| A-Frontend-Software-Engineer-1 | 25 | 0.920 | own | 0.920 | yes |
| A-Fullstack_Software_Engineer-1 | 27 | 1.000 | own | 1.000 | yes |
| A-Machine_Learning-1 | 34 | 1.000 | own | 1.000 | yes |
| A-Machine_Learning-2 | 23 | 1.000 | own | 1.000 | yes |
| A-QA_Engineer-1 | 24 | 1.000 | own | 1.000 | yes |
| SoftwareIzz | 12 | 1.000 | own | 1.000 | yes |
| H-CybersecurityAnalyst-1 | 15 | **0.000** | A-Backend_Software_Engineer-1 | **1.000** | **NO** |

## 12 x 12 matrix

Rows = candidate whose `Skills` labels are tested.
Columns = CV text, numbered below.

```text
col:   1      2      3      4      5      6      7      8      9     10     11     12
 1  0.000  0.000  0.000  0.000  0.000  0.000  0.000  0.000  0.000  0.000  0.000  0.750
 2  0.250  1.000  0.375  0.375  0.000  0.000  0.125  0.250  0.250  0.125  0.000  0.000
 3  0.192  0.115  1.000  0.269  0.154  0.077  0.269  0.269  0.231  0.115  0.077  0.000
 4  0.083  0.222  0.222  1.000  0.111  0.056  0.167  0.417  0.444  0.111  0.083  0.028
 5  0.231  0.000  0.154  0.115  1.000  0.115  0.154  0.192  0.115  0.154  0.077  0.000
 6  0.240  0.000  0.040  0.040  0.120  0.920  0.560  0.040  0.040  0.200  0.080  0.000
 7  0.296  0.000  0.185  0.148  0.148  0.444  1.000  0.148  0.148  0.259  0.074  0.000
 8  0.088  0.059  0.206  0.412  0.147  0.029  0.118  1.000  0.471  0.059  0.088  0.000
 9  0.087  0.087  0.261  0.696  0.174  0.043  0.174  0.739  1.000  0.087  0.087  0.000
10  0.125  0.042  0.125  0.125  0.125  0.125  0.292  0.083  0.083  1.000  0.083  0.000
11  0.167  0.000  0.167  0.167  0.167  0.250  0.250  0.167  0.167  0.333  1.000  0.000
12  1.000  0.067  0.133  0.000  0.200  0.467  0.467  0.067  0.067  0.067  0.067  0.000
```

Column order:

```text
 1 = A-Backend_Software_Engineer-1
 2 = A-Data_Analyst-1
 3 = A-Data_Engineer-1
 4 = A-Data_Scientist-1
 5 = A-DevOps_Engineer-1
 6 = A-Frontend-Software-Engineer-1
 7 = A-Fullstack_Software_Engineer-1
 8 = A-Machine_Learning-1
 9 = A-Machine_Learning-2
10 = A-QA_Engineer-1
11 = SoftwareIzz
12 = H-CybersecurityAnalyst-1
```

## Flags

Exactly two candidates fail the integrity check, as a mutual swap:

- **A-Backend_Software_Engineer-1** — 0/8 own labels found; 6/8 found in the
  H-CybersecurityAnalyst-1 CV (`risk assessment`, `penetration testing`,
  `network security`, `siem`, `incident response`, `cloud security`).
- **H-CybersecurityAnalyst-1** — 0/15 own labels found; 15/15 found in the
  A-Backend_Software_Engineer-1 CV (`programming (go/java)`, `data structures`,
  `algorithms`, `oop`, `debugging`, `database management`, ...).

All other candidates match their own CV uniquely. `A-Frontend-Software-Engineer-1`
scores 0.920 on its own CV, not a flag: only `Unit Testing` and
`Integration Testing` are not present verbatim.

## Confirming evidence rows (read-only)

| workbook candidate | Evidence rows | content |
|---|---|---|
| A-Backend_Software_Engineer-1 | 2 | `Penetration Testing & Risk Assessment` (work_experience); `Cybersecurity Certifications` (CISSP, Security+, PenTest+) |
| H-CybersecurityAnalyst-1 | 3 | `Software Architecture & Microservices` (Go/Java Spring Boot at PT Bank Mega Teknologi); `Database Design & Optimization` (PostgreSQL); `AWS Cloud Architecture` |

Neither candidate's Evidence references its own CV. The Evidence layer is swapped
in the same direction as `Skills`.

## Resolution

`Skills` and `Evidence` rows are remapped through
`data/gold/candidate_id_remap.csv`:

| workbook rows labelled | attach to CV |
|---|---|
| A-Backend_Software_Engineer-1 | H-CybersecurityAnalyst-1 |
| H-CybersecurityAnalyst-1 | A-Backend_Software_Engineer-1 |

No other sheet is remapped by this file. `Candidates Overview` / `Work Experience`
identify each candidate's own CV and reference career correctly.
