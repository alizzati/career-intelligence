# Ablation CV Subset — 12 Candidates

- **Subset version:** `ablation-cv-subset-12-v2-20261202`
- **Prepared run ID:** `ablation-final-12cv-002`
- **Status:** prepared and offline-validated; **48 planned runs, not executed**
- **Subset crosswalk:** `docs/experiments/ABLATION_CV_SUBSET_12.csv`
- **Subset manifest:** `docs/experiments/ABLATION_CV_SUBSET_12.manifest.json`
- **CV root:** `frontend/dignostic_testing/input_cvs`
- **Source workbook:** `data/ground_truth/Candidate_Profiles_Data.xlsx`

This is the authoritative 12-CV ablation subset. It replaces the earlier
seed-selected subset. Previous experiment artifacts under
`backend/artifacts/experiments/` are preserved and were not overwritten.

## Candidates

| Candidate ID | CV file | Career ID | Canonical career | CV SHA-256 |
|---|---|---|---|---|
| `A-Backend_Software_Engineer-1` | `A-Backend_Software_Engineer-1.txt` | C01 | Backend Software Engineer | `54bf2265aa8235798ec96d7bc8ba72e92ffaeab40970b5f06944e8101beb246a` |
| `A-Data_Analyst-1` | `A-Data_Analyst-1.txt` | C04 | Data Analyst | `51a538c289fdff189894f2f93ab062f2efad105f4e720756f75da76ced554675` |
| `A-Data_Engineer-1` | `A-Data_Engineer-1.txt` | C05 | Data Engineer | `5faa8abc8047b5f8b7f79137482df78680c75d935ca44608853a5c01ca6fc053` |
| `A-Data_Scientist-1` | `A-Data_Scientist-1.pdf` | C06 | Data Scientist | `b87fd06a7fcc5b6648e502cf3854c54384a03076a68dbc03d5ff30ddcd97324d` |
| `A-DevOps_Engineer-1` | `A-DevOps_Engineer-1.txt` | C08 | DevOps Engineer | `cf346ba22cbf2604b804dad6a1304eb5156cbfa57db822d52d7065997d88bf69` |
| `A-Frontend-Software-Engineer-1` | `A-Frontend-Software-Engineer-1.txt` | C02 | Frontend Software Engineer | `2bde4c264ff3068947484e90df75bcc7eb637e6de3676d47748026a7e909e066` |
| `A-Fullstack_Software_Engineer-1` | `A-Fullstack_Software_Engineer-1.txt` | C03 | Full-Stack Software Engineer | `2541b2c970647df137b831fddcc709d8d2277b52db82a2aba970292422101511` |
| `A-Machine_Learning-1` | `A-Machine_Learning-1.pdf` | C07 | Machine Learning Engineer | `4e9b9a0b46876a3271c9ca28cc5d2583ff0ad4eba998bde83cc0f2988dda835e` |
| `A-Machine_Learning-2` | `A-Machine_Learning-2.pdf` | C07 | Machine Learning Engineer | `ecc5df635b1ccd2974579ae1bec3bbeb76316eb431499f794724f19b0eaa8e91` |
| `A-QA_Engineer-1` | `A-QA_Engineer-1.txt` | C10 | QA / Software Test Engineer | `1ababeaaf71592e3cd5a59c70f0fca65adc149f05c571703db81d4d6115c8db2` |
| `SoftwareIzz` | `SoftwareIzz.pdf` | C03 | Full-Stack Software Engineer | `1dff356021e65da32c3b6a3b3a56e60d66d95033abfac43a4e325557a7866bab` |
| `H-CybersecurityAnalyst-1` | `H-CybersecurityAnalyst-1.txt` | C09 | Cybersecurity Engineer/Analyst | `1edcd53fcd476c4bd5e3d10df098f6f62a4f9da8224409e101671b9f4664dc4c` |

`Cybersecurity Analyst` is the annotator label and maps to the canonical
`Cybersecurity Engineer/Analyst` category through the existing `C09` alias.

## Category distribution

| Career ID | Canonical career | CVs |
|---|---|---|
| C01 | Backend Software Engineer | 1 |
| C02 | Frontend Software Engineer | 1 |
| C03 | Full-Stack Software Engineer | 2 |
| C04 | Data Analyst | 1 |
| C05 | Data Engineer | 1 |
| C06 | Data Scientist | 1 |
| C07 | Machine Learning Engineer | 2 |
| C08 | DevOps Engineer | 1 |
| C09 | Cybersecurity Engineer/Analyst | 1 |
| C10 | QA / Software Test Engineer | 1 |

All 10 canonical career categories are represented. Full-Stack Software
Engineer and Machine Learning Engineer each have two CVs.

## Configurations

| Configuration | Definition | Runs |
|---|---|---|
| B0 | LLM-only | 12 |
| B2 | Occupational Knowledge Base + LLM matching/scoring | 12 |
| B3 | Occupational Knowledge Base + deterministic matching/scoring | 12 |
| F | Full Hybrid Multi-Agent System (verification + revision) | 12 |
| **Total** | | **48** |

The same 12 candidates are used for every configuration. Ground-truth career
labels remain evaluator-only and are never passed to profile, recommendation,
skill-gap, roadmap, or verification agents.

## Fingerprints

- Source workbook SHA-256: `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386`
- Subset manifest fingerprint (`manifest_sha256`): `065a628cae9960eff5d33fa5366fb8d007528d3e4c059ed737be663418e7091e`

## Offline validation

Dry-run command (no live experiment, no LLM, no database):

```powershell
python -m app.evaluation.batch_runner --subset-manifest --dry-run `
  --run-id ablation-final-12cv-002 `
  --output-dir "backend/artifacts/experiments/ablations/ablation-final-12cv-002"
```

Validated output: 12 unique candidates, all 10 categories, configurations
`B0`, `B2`, `B3`, `F`, 48 planned runs, `llm_calls: 0`,
`database_operations: 0`, workbook hash match `true`, and
`inference_label_leakage: false`.

Focused offline tests:

```powershell
cd backend
python -m pytest tests/test_ablation_subset_manifest.py -q
```

Do not execute the 48 configured runs until live execution is explicitly
approved.
