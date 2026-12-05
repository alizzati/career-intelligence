# Ablation CV Subset — 12 Researcher-Defined Candidates

- **Subset version:** `ablation-cv-subset-12-v3-20261206`
- **Subset origin:** researcher-defined
- **Status:** prepared and offline-validated; **48 planned runs, not executed**
- **Subset crosswalk:** `docs/experiments/ABLATION_CV_SUBSET_12.csv`
- **Subset manifest:** `docs/experiments/ABLATION_CV_SUBSET_12.manifest.json`
- **CV root:** `frontend/dignostic_testing/input_cvs`
- **Ground-truth workbook:** `data/ground_truth/Candidate_Profiles_Data.xlsx`

## Subset provenance

The researcher selected these 12 CVs directly. The subset is **not** an
algorithmic selection from the 43-candidate crosswalk, and no seed, ranking
rule, or additional selection rationale is claimed.

- **Ground truth:** `data/ground_truth/Candidate_Profiles_Data.xlsx`. This is the
  **only** authoritative ground-truth workbook for the entire ablation. Candidate
  IDs, workbook filenames, and both annotator labels were validated against its
  `Candidates Overview` sheet.
- **Workbook version:** SHA-256
  `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386`
  (recomputed from the file; 52 candidate rows in the current workbook).
- **Historical supporting artifact:**
  `docs/experiments/candidate_cv_career_crosswalk_draft.csv` is a separate
  43-candidate crosswalk retained for historical/supporting use. It is not the
  source of this subset. The earlier seed-selected selection module
  (`backend/app/evaluation/subset_selection.py`) is likewise legacy and is no
  longer used to build this manifest.

The workbook is intentionally updated by the researcher. A difference from the
previously committed workbook is therefore expected; execution is validated
against the hash recorded in this manifest, not against an older commit.

## Single authoritative workbook

`backend/app/evaluation/batch_runner.py` defines the path once as
`AUTHORITATIVE_GROUND_TRUTH_WORKBOOK` and sets `DEFAULT_WORKBOOK` to it. The
freeze script and every formal execution path resolve to this exact file.

Duplicate-source audit result: exactly one `Candidate_Profiles_Data.xlsx` exists
in the repository, and it is the authoritative file. The only other `.xlsx` file
is `data/occupational_knowledge_base_verified_v1_0.xlsx`, which is the
Occupational Knowledge Base (career output vocabulary and OKB records), not
ground-truth candidate labels. `backend/scripts/stage3_smoke.py` mentions
`Candidate_Profiles_Data.xlsx` only as a metadata string; it does not load the
workbook. The historical crosswalk and subset CSV carry mapped labels but are
not workbooks and are not alternative ground-truth workbooks.

Formal execution now refuses a workbook that is not the authoritative file,
even if its bytes hash identically (for example, a copied duplicate), and
refuses a workbook whose hash changed after manifest approval.

## Candidates

| Candidate ID | CV file | Workbook label | Career ID | Canonical career | CV SHA-256 |
|---|---|---|---|---|---|
| `A-Backend_Software_Engineer-1` | `A-Backend_Software_Engineer-1.txt` | Backend Software Engineer | C01 | Backend Software Engineer | `54bf2265aa8235798ec96d7bc8ba72e92ffaeab40970b5f06944e8101beb246a` |
| `A-Data_Analyst-1` | `A-Data_Analyst-1.txt` | Data Analyst | C04 | Data Analyst | `51a538c289fdff189894f2f93ab062f2efad105f4e720756f75da76ced554675` |
| `A-Data_Engineer-1` | `A-Data_Engineer-1.txt` | Data Engineer | C05 | Data Engineer | `5faa8abc8047b5f8b7f79137482df78680c75d935ca44608853a5c01ca6fc053` |
| `A-Data_Scientist-1` | `A-Data_Scientist-1.pdf` | Data Scientist | C06 | Data Scientist | `b87fd06a7fcc5b6648e502cf3854c54384a03076a68dbc03d5ff30ddcd97324d` |
| `A-DevOps_Engineer-1` | `A-DevOps_Engineer-1.txt` | DevOps Engineer | C08 | DevOps Engineer | `cf346ba22cbf2604b804dad6a1304eb5156cbfa57db822d52d7065997d88bf69` |
| `A-Frontend-Software-Engineer-1` | `A-Frontend-Software-Engineer-1.txt` | Frontend Software Engineer | C02 | Frontend Software Engineer | `2bde4c264ff3068947484e90df75bcc7eb637e6de3676d47748026a7e909e066` |
| `A-Fullstack_Software_Engineer-1` | `A-Fullstack_Software_Engineer-1.txt` | Full-Stack Software Engineer | C03 | Full-Stack Software Engineer | `2541b2c970647df137b831fddcc709d8d2277b52db82a2aba970292422101511` |
| `A-Machine_Learning-1` | `A-Machine_Learning-1.pdf` | Machine Learning Engineer | C07 | Machine Learning Engineer | `4e9b9a0b46876a3271c9ca28cc5d2583ff0ad4eba998bde83cc0f2988dda835e` |
| `A-Machine_Learning-2` | `A-Machine_Learning-2.pdf` | Machine Learning Engineer | C07 | Machine Learning Engineer | `ecc5df635b1ccd2974579ae1bec3bbeb76316eb431499f794724f19b0eaa8e91` |
| `A-QA_Engineer-1` | `A-QA_Engineer-1.txt` | QA / Software Test Engineer | C10 | QA / Software Test Engineer | `1ababeaaf71592e3cd5a59c70f0fca65adc149f05c571703db81d4d6115c8db2` |
| `SoftwareIzz` | `SoftwareIzz.pdf` | Full-Stack Software Engineer | C03 | Full-Stack Software Engineer | `1dff356021e65da32c3b6a3b3a56e60d66d95033abfac43a4e325557a7866bab` |
| `H-CybersecurityAnalyst-1` | `H-CybersecurityAnalyst-1.txt` | Cybersecurity Analyst | C09 | Cybersecurity Engineer/Analyst | `1edcd53fcd476c4bd5e3d10df098f6f62a4f9da8224409e101671b9f4664dc4c` |

`Cybersecurity Analyst` is the workbook annotator label and maps to the
canonical `Cybersecurity Engineer/Analyst` category through the existing `C09`
alias. The manifest preserves the raw workbook label in `category_label` and
records the canonical mapping separately.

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

## Configurations and independent extraction

| Configuration | Input processing | Independent extraction | Runs |
|---|---|---|---|
| B0 | Original CV | B0-specific LLM extraction | 12 |
| B2 | Original CV | B2-specific LLM extraction | 12 |
| B3 | Original CV | B3-specific deterministic extraction, no LLM | 12 |
| F | Original CV | F-specific Profile Agent processing | 12 |
| **Total** | | | **48** |

Every configuration starts from the same original PII-redacted CV and owns its
extraction. No configuration consumes another configuration's extracted
profile, shared `FrozenProfileBundle`, or LLM-derived intermediate profile.
The manifest therefore records
`shared_frozen_bundle_per_candidate: false` and
`independent_extraction.shared_extracted_profile: false`. Ground-truth career labels remain
evaluator-only and are never passed to profile, recommendation, skill-gap,
roadmap, or verification agents.

## Fingerprints

- Ground-truth workbook SHA-256: `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386`
- Candidate manifest fingerprint (`manifest_sha256`): `065a628cae9960eff5d33fa5366fb8d007528d3e4c059ed737be663418e7091e`
- Subset size: 12 candidates, 48 planned configuration runs

## Execution-time ground-truth guard

The batch runner records the approved workbook SHA-256 in the manifest and in
run provenance (`summary.json`, checkpoint, and per-case experiment metadata).
Formal execution enforces two conditions before constructing a live model
client:

1. the workbook must be the single authoritative file
   `data/ground_truth/Candidate_Profiles_Data.xlsx`; and
2. its current SHA-256 must equal the hash recorded in the approved manifest.

A different workbook (duplicate, legacy copy, or alternative source) is refused
even when its bytes are identical. A workbook edited after approval is refused
until the researcher explicitly regenerates and re-approves the manifest. This is
not a comparison against the old committed workbook.

Dry-run mode records the actual and manifest hashes and the
`source_workbook_is_authoritative` flag, and emits a warning on a mismatch; it
does not modify the workbook, manifest, or labels.

All four configurations (B0, B2, B3, F) receive evaluator-only reference labels
derived from the same validated `CandidateInput` list, so they use identical
ground-truth labels from this single workbook. Tests assert this per candidate
and per annotator.

## Offline validation

Dry-run command (no live experiment, no LLM, no database):

```powershell
python -m app.evaluation.batch_runner --subset-manifest --dry-run `
  --run-id ablation-final-12cv-002 `
  --output-dir "backend/artifacts/experiments/ablations/ablation-final-12cv-002"
```

Validated output: 12 unique candidates, all 10 categories, configurations
`B0`, `B2`, `B3`, `F`, 48 planned runs, `llm_calls: 0`,
`database_operations: 0`, `source_workbook_is_authoritative: true`, workbook
hash match `true`, `shared_frozen_bundle_per_candidate: false`, and
`inference_label_leakage: false`.

Focused offline tests:

```powershell
cd backend
python -m pytest tests/test_ablation_subset_manifest.py -q
```

Do not execute the 48 configured runs until live execution is explicitly
approved.
