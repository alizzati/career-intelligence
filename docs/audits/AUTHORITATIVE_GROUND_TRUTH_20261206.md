# Authoritative Ground-Truth Workbook Audit

**Date:** 2026-12-06
**Scope:** Offline audit and validation only. No formal ablation, live LLM call,
or production database operation was performed.
**Protocol:** `ablation14-independent-inputs/1.0`
**Planned run ID:** `ablation-final-12cv-002` (not executed)

## 1. Authoritative ground truth

| Item | Value |
|---|---|
| Repository-relative path | `data/ground_truth/Candidate_Profiles_Data.xlsx` |
| Absolute path | `D:\IZZATI\Bismillah 2026 Sidang\career-intelligence\data\ground_truth\Candidate_Profiles_Data.xlsx` |
| SHA-256 (recomputed from the file) | `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386` |
| Candidate rows (`Candidates Overview`) | 52 |
| Label columns | `annotator_1`, `annotator_2` |
| Subset labels validated | 12 / 12 candidates |
| Code constant | `batch_runner.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK` |

The hash was recalculated directly from this exact file during manifest
regeneration; no previously reported value was assumed. The workbook was not
modified, moved, or committed. It is user-owned and remains uncommitted.

## 2. Single-source enforcement

`backend/app/evaluation/batch_runner.py` now declares the path once:

```python
AUTHORITATIVE_GROUND_TRUTH_WORKBOOK = (
    REPO_ROOT / "data/ground_truth/Candidate_Profiles_Data.xlsx"
)
DEFAULT_WORKBOOK = AUTHORITATIVE_GROUND_TRUTH_WORKBOOK
```

The freeze script (`backend/scripts/freeze_ablation_subset.py`) refuses to
generate a manifest from any other workbook. `build_ground_truth_provenance()`
records whether the resolved path is authoritative, and
`validate_ground_truth_provenance()` refuses execution when it is not, before
any model or database client is created.

The execution guard enforces two independent conditions:

1. the workbook is the single authoritative file (path identity); and
2. its current SHA-256 equals the hash recorded in the approved manifest
   (post-approval integrity).

A byte-identical copy at another path is refused by condition 1. An edited
authoritative workbook is refused by condition 2 until the manifest is
regenerated and re-approved.

## 3. Ground-truth loading-path audit

| Location | What it does | Reads authoritative workbook? |
|---|---|---|
| `batch_runner.load_candidate_manifest()` | Reads `Candidates Overview`; matches subset rows, labels, career mapping, CV hashes | Yes (`DEFAULT_WORKBOOK`) |
| `batch_runner.build_ground_truth_provenance()` | Hashes workbook, counts rows, checks authoritative path | Yes (caller-supplied, default authoritative) |
| `batch_runner.build_dry_run_plan()` | Records hash/path provenance for the plan | Yes (CLI default) |
| `batch_runner.CandidateBatchRunner.run()` | Enforces the guard before inference | Yes (subset mode) |
| `scripts/freeze_ablation_subset.py` | Validates subset and writes manifest provenance | Yes (authoritative only) |
| `scripts/stage3_smoke.py` | Records the filename/SHA in metadata only; does not open the workbook | No (metadata string only) |
| `scripts/phase36_live_driver.py` | Historical B3/F driver; uses `batch.DEFAULT_WORKBOOK` | Yes, via default |
| `batch_runner.load_career_output_labels()` | Reads the separate OKB workbook `CAREER` sheet for output vocabulary | No (OKB, not ground truth) |
| `scripts/import_kb*.py`, `check_import_schema.py` | Import the OKB workbook | No (OKB, not ground truth) |

No configuration receives ground-truth labels as inference input. Labels are
evaluator-only: `_make_evaluation_case()` builds references from the single
validated `CandidateInput` list, and metadata containing ground-truth keys is
rejected by the experiment runner.

## 4. Duplicate and conflicting workbook findings

A repository-wide search (excluding `.git`, `.venv`, `node_modules`) found
exactly two `.xlsx` files:

| Path | Role | Conflict? |
|---|---|---|
| `data/ground_truth/Candidate_Profiles_Data.xlsx` | Authoritative ground truth | No — the single source |
| `data/occupational_knowledge_base_verified_v1_0.xlsx` | Occupational Knowledge Base (`CAREER` vocabulary, OKB records) | No — different purpose, not candidate ground truth |

- Exactly one `Candidate_Profiles_Data.xlsx` exists in the repository. No
  duplicate, backup, or alternate copy was found.
- The 43-row historical crosswalk
  (`docs/experiments/candidate_cv_career_crosswalk_draft.csv`) and the 12-row
  subset CSV are label mappings, not workbooks, and are not alternative
  ground-truth workbooks.
- `stage3_smoke.py` references the filename as a metadata string only.
- Nothing was deleted, renamed, or modified to resolve these findings.

## 5. Identical labels across all four configurations

All four configurations consume the same validated `CandidateInput` list, which
is built once from the authoritative workbook. A test iterates every subset
candidate and both annotators, builds the evaluation case for B0, B2, B3, and F,
and asserts that all four resolve to the identical workbook-derived career ID.
Both annotators agree on all 12 subset candidates (C01–C10; C03 and C07 twice).
The manifest records `labels_shared_identically_by_configurations:
["B0","B2","B3","F"]` and `subset_label_counts` per annotator.

## 6. Manifest provenance updated

`docs/experiments/ABLATION_CV_SUBSET_12.manifest.json`
(`ablation-cv-subset-12-v3-20261206`) now records under
`ground_truth_provenance`:

- `workbook`: `data/ground_truth/Candidate_Profiles_Data.xlsx`
- `authoritative_workbook`: same path
- `is_authoritative_workbook`: `true`
- `workbook_sha256`: recomputed hash above
- `workbook_candidate_count`: 52
- `label_columns`: `["annotator_1", "annotator_2"]`
- `subset_label_counts`: per-annotator career-ID counts
- `labels_shared_identically_by_configurations`: `["B0", "B2", "B3", "F"]`
- `labels_validated_against_workbook`: `true`

## 7. Tests executed and actual results

Run from `backend/` with `.\.venv\Scripts\python.exe -m pytest`:

| Command | Result |
|---|---|
| `pytest tests/test_ablation_subset_manifest.py -q -rs -p no:cacheprovider --no-header` | **23 passed**, 1 warning |
| `pytest tests/test_batch_evaluation_runner.py tests/test_experiment_runner.py -q -rs -p no:cacheprovider --no-header` | **63 passed, 1 skipped**, 1 warning |
| Independent-extraction + related regression set | **150 passed**, 1 warning |
| `pytest -q -p no:cacheprovider --no-header` | **775 passed, 47 skipped**, 1 warning |

The warning is the existing LangGraph deprecation notice. Skips are the
documented runtime-database opt-ins, protected database cases, and the
conditional `H-Software_Engineer-2` CV-hash drift.

New tests cover: the authoritative constant/path, absence of duplicate
workbook files, identical labels across B0/B2/B3/F, refusal of a non-authoritative
workbook in the freeze script and at the execution/CLI guard, and recomputed
manifest provenance.

## 8. Safe dry-run result

```powershell
.\.venv\Scripts\python.exe -m app.evaluation.batch_runner --subset-manifest --dry-run --run-id ablation-final-12cv-002
```

Observed: `source_workbook` = authoritative path,
`source_workbook_is_authoritative: true`, actual and manifest SHA-256 equal
(hash match `true`), 12 candidates, configurations B0/B2/B3/F, 48 planned runs,
`llm_calls: 0`, `database_operations: 0`,
`shared_frozen_bundle_per_candidate: false`, `labels_evaluator_only: true`,
`inference_label_leakage: false`.

## 9. Remaining prerequisites

1. **Explicit researcher authorization** to execute the formal 48-run ablation.
2. **Isolated runtime database** (`career_intelligence_e2e_test`, loopback,
   explicit opt-in) for B2/B3/F.
3. **Approved OKB target/snapshot** for B2/B3/F.
4. **Paced live LLM access** for B0/B2/F.
5. Researcher confirmation that the current workbook hash is the intended
   reference version (the hash was recomputed, not assumed).

## Verdict

**READY WITH CONDITIONS.** All ground-truth loading paths resolve to the single
authoritative workbook `data/ground_truth/Candidate_Profiles_Data.xlsx`
(SHA-256 `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386`,
52 rows). No duplicate or conflicting ground-truth workbook exists. Formal
execution is withheld pending explicit authorization.
