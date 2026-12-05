# Pre-Ablation Alignment Audit — Ground Truth, Subset Provenance, and Independent Extraction

**Date:** 2026-12-06
**Scope:** Offline alignment and validation only. No formal ablation, live LLM call,
or production database operation was performed.
**Prepared run ID:** `ablation-final-12cv-002` (planned, not executed)
**Protocol:** `ablation14-independent-inputs/1.0`

## 1. Authoritative decisions applied

- `data/ground_truth/Candidate_Profiles_Data.xlsx` is the researcher-approved
  ground-truth workbook. Its SHA-256 differs from the previously committed
  workbook because the researcher intentionally updated it.
- The 12-CV subset is researcher-defined. It is not selected from, or justified
  by, the 43-candidate crosswalk.
- Independent extraction is mandatory: B0, B2, B3, and F each process the same
  original CV with their own extraction path. No shared extracted profile,
  frozen profile bundle, or LLM-derived intermediate is allowed.

The workbook was not modified, moved, or committed. The 43-row crosswalk was
not modified.

## 2. Ground-truth provenance

| Item | Value |
|---|---|
| Workbook | `data/ground_truth/Candidate_Profiles_Data.xlsx` |
| Current SHA-256 | `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386` |
| Candidate rows in workbook | 52 |
| Label source | `Candidates Overview` sheet, `annotator_1` and `annotator_2` |
| Subset labels validated | 12 / 12 |

All 12 subset candidate IDs exist in the current workbook. The loader validated
each workbook filename, both annotator labels, the career mapping, the CV path,
and the CV SHA-256. No label mismatch was found, so no researcher confirmation
of an individual label is outstanding.

| Candidate ID | Raw workbook label | Career ID | Canonical name |
|---|---|---|---|
| `A-Backend_Software_Engineer-1` | Backend Software Engineer | C01 | Backend Software Engineer |
| `A-Data_Analyst-1` | Data Analyst | C04 | Data Analyst |
| `A-Data_Engineer-1` | Data Engineer | C05 | Data Engineer |
| `A-Data_Scientist-1` | Data Scientist | C06 | Data Scientist |
| `A-DevOps_Engineer-1` | DevOps Engineer | C08 | DevOps Engineer |
| `A-Frontend-Software-Engineer-1` | Frontend Software Engineer | C02 | Frontend Software Engineer |
| `A-Fullstack_Software_Engineer-1` | Full-Stack Software Engineer | C03 | Full-Stack Software Engineer |
| `A-Machine_Learning-1` | Machine Learning Engineer | C07 | Machine Learning Engineer |
| `A-Machine_Learning-2` | Machine Learning Engineer | C07 | Machine Learning Engineer |
| `A-QA_Engineer-1` | QA / Software Test Engineer | C10 | QA / Software Test Engineer |
| `SoftwareIzz` | Full-Stack Software Engineer | C03 | Full-Stack Software Engineer |
| `H-CybersecurityAnalyst-1` | Cybersecurity Analyst | C09 | Cybersecurity Engineer/Analyst |

`H-CybersecurityAnalyst-1` is the only alias row. The manifest now preserves
the raw workbook label in `category_label` and records the canonical C09 name
and `ALIAS` mapping status separately. The prior manifest had replaced the raw
label with the canonical name, which obscured this distinction.

The manifest records the current workbook hash, candidate count, label source,
and `labels_validated_against_workbook: true`. Because the workbook is
user-owned, it remains uncommitted in Git.

## 3. Researcher-defined subset provenance

The manifest (`ablation-cv-subset-12-v3-20261206`) now records:

- `subset_origin: researcher_defined`
- a selection procedure stating that the researcher selected the 12 CVs
  directly, with no algorithmic selection, seed, or derivation from the
  43-candidate crosswalk;
- `selection_role: researcher_selected` on every candidate; and
- a historical/supporting artifact entry that distinguishes the separate
  43-candidate crosswalk from the subset source.

The following misleading fields were removed from the manifest:

- `source_crosswalk`
- `source_crosswalk_sha256`
- `source_candidate_count`
- `source_category_counts`
- `one_representative_per_category`
- `additional_candidates`
- `seed`

`backend/scripts/freeze_ablation_subset.py` was corrected. It no longer calls
`select_subset_rows()` or validates the 43-row crosswalk; it validates the
researcher-provided 12-row CSV against the current workbook and writes the
provenance manifest. `backend/app/evaluation/subset_selection.py` is retained
only as the earlier seed-selected procedure and is not used by the freeze
script. The 43-row crosswalk remains a separate historical artifact.

## 4. Shared-bundle metadata correction

The manifest previously claimed `shared_frozen_bundle_per_candidate: true`.
It now records:

```json
"shared_frozen_bundle_per_candidate": false,
"independent_original_cv_per_configuration": true,
"independent_extraction": {
  "required": true,
  "shared_extracted_profile": false,
  "configurations": {
    "B0": "B0-specific LLM extraction from the original CV",
    "B2": "B2-specific LLM extraction from the original CV",
    "B3": "B3-specific deterministic extraction from the original CV (no LLM)",
    "F": "F-specific Profile Agent processing of the original CV"
  }
}
```

The dry-run plan independently reports
`shared_frozen_bundle_per_candidate: false`,
`shared_original_cv_input_per_candidate: true`, and
`independent_original_cv_per_configuration: true`. Tests assert that the
manifest cannot claim a shared bundle and that the corrected freeze script
emits the same independent-extraction metadata.

## 5. Independent extraction verification

The existing offline test
`backend/tests/test_experiment_runner.py::test_each_configuration_performs_independent_extraction_from_same_original_cv`
was executed and passed. It verifies that:

- B0, B2, B3, and F each run their own extraction exactly once;
- no `profile_bundle` or `input_profile_bundle` is forwarded to a configuration;
- every configuration receives the same redacted original-CV text;
- extraction provenance is configuration-owned and distinct across all four;
- record extraction methods match the frozen configuration definitions; and
- B3 remains deterministic-only with no LLM metadata inheritance.

The batch layer caches only a PII-redacted original-CV envelope. It strips
skills, experience, education, projects, and certifications before persistence
and downstream use. This is raw shared input, not shared extraction.

## 6. Execution-time workbook validation

Formal execution through `backend/app/evaluation/batch_runner.py` now:

1. reads the approved workbook SHA-256 from the subset manifest;
2. recomputes the current workbook SHA-256;
3. refuses execution with a clear error if they differ, before any live model
   call is made; and
4. records the approved workbook hash in `summary.json`, `checkpoint.json`, and
   per-case experiment metadata (`evaluation_workbook_sha256`,
   `evaluation_workbook_candidate_count`, `evaluation_label_source`).

The comparison is against the manifest-recorded hash, not the old committed
workbook. An intentional workbook update is therefore supported by regenerating
and re-approving the manifest. Dry-run mode records the actual and manifest
hashes and warns on mismatch without modifying anything.

## 7. Files changed

- `docs/experiments/ABLATION_CV_SUBSET_12.manifest.json`
- `docs/experiments/ABLATION_CV_SUBSET_12.md`
- `docs/experiments/STAGE_4_EXPERIMENT_READINESS.md`
- `backend/scripts/freeze_ablation_subset.py`
- `backend/app/evaluation/batch_runner.py`
- `backend/tests/test_ablation_subset_manifest.py`
- `docs/PROJECT_STATE.md`
- this audit report

No historical artifact under `backend/artifacts/experiments/` was modified.

## 8. Tests executed and actual results

All commands were run from `backend/` with
`.\.venv\Scripts\python.exe -m pytest`.

| Command | Result |
|---|---|
| `pytest tests/test_ablation_subset_manifest.py -q -rs -p no:cacheprovider --no-header` | **17 passed**, 1 warning |
| `pytest tests/test_batch_evaluation_runner.py tests/test_experiment_runner.py -q -rs -p no:cacheprovider --no-header` | **63 passed, 1 skipped**, 1 warning |
| `pytest tests/test_experiment_runner.py::test_each_configuration_performs_independent_extraction_from_same_original_cv tests/test_baseline_inference.py tests/test_phase2_runtime_remediation.py tests/test_phase36_driver_offline.py tests/test_pilot_b3f_failure_classification.py tests/test_artifact_contract.py -q -rs -p no:cacheprovider --no-header` | **150 passed**, 1 warning |
| `pytest -q -p no:cacheprovider --no-header` | **769 passed, 47 skipped**, 1 warning |

The warning is the existing LangGraph deprecation notice. Skips are the
documented runtime-database opt-ins, database-unavailable/protected cases, and
the conditional `H-Software_Engineer-2` CV-hash drift.

Safe dry-run command:

```powershell
.\.venv\Scripts\python.exe -m app.evaluation.batch_runner --subset-manifest --dry-run
```

Result: 12 candidates, configurations B0/B2/B3/F, 48 planned runs,
`manifest_sha256: 065a628cae9960eff5d33fa5366fb8d007528d3e4c059ed737be663418e7091e`,
workbook hash match `true`, `llm_calls: 0`, `database_operations: 0`,
`shared_frozen_bundle_per_candidate: false`, and
`inference_label_leakage: false`.

## 9. Remaining researcher decisions and unresolved issues

- **Formal execution authorization:** the 48-run ablation remains unexecuted.
  It still requires the isolated database, approved OKB target, paced LLM
  access, and explicit researcher approval.
- **Final ground-truth sign-off:** all 12 labels match the current workbook;
  the researcher should still confirm that this exact workbook hash is the
  intended reference version before the formal run.
- **Legacy artifacts:** `backend/app/evaluation/subset_selection.py` and
  `backend/scripts/phase36_live_driver.py` retain the earlier subset
  assumptions. They are not part of this ablation path; the live driver also
  still looks for a historical candidate ID `12`. They should not be used for
  the formal 48-run schedule without review.
- **Historical artifacts:** `backend/artifacts/experiments/ablations/ablation-final-12cv-003`
  was read only. Its 24 non-success case rows and 8 F verification-FAIL rows
  were not re-run and remain historical findings.

**Verdict: READY WITH CONDITIONS.** The repository provenance and
independent-extraction metadata now match the researcher's revised decisions.
Formal execution is withheld pending explicit authorization.
