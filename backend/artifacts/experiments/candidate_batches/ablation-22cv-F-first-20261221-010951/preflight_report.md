# Preflight Report — ablation-22cv-F-first-20261221-010951

## Status
PREFLIGHT PASSED (with documented notes). Live execution authorized to proceed by instruction.

## 1. Repository / Branch
- Branch: `master` (tracking `origin/master`)
- HEAD: `87a8c3c sec new ablation`
- Working tree: NOT CLEAN (pre-existing/unrelated changes present; no experimental code changes made except one documented runner compatibility fix described below). Dirty files observed: `data/ground_truth/Candidate_Profiles_Data.xlsx` (modified, expected per instruction), `instruction.md` (modified), untracked `.vscode/`, `data/ablation_inputs/`, `docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261218.*` (untracked), plus this experiment's new audit manifests.

## 2. Python Environment
- Python: 3.13.0 (`backend/.venv/Scripts/python.exe`)
- Dependencies: existing venv used; no packages installed/changed.

## 3. Model / API
- Provider: Google AI Studio / Gemini Developer API (configured in `app.agents.llm_client.GeminiClient`)
- Model: `gemini-3.5-flash-lite` (confirmed from GeminiClient default)
- API key: present in environment (`GEMINI_API_KEY` set, length 53). Key NOT printed/logged.
- Quota inspection: Programmatic quota/usage limits (RPM/TPM/RPD remaining) are not exposed by the Gemini API client used by this codebase and cannot be inspected without AI Studio UI access. This limitation is recorded. Conservative scheduling will be used: serial execution (concurrency=1), `--minimum-request-interval 3.0` seconds, bounded retries (max 4), exponential backoff base 2.0s, max backoff handled by runner.

## 4. Datasets
- Dataset A: `data/ablation_inputs/ablation_new_12_cv/` — 12 PDFs (Profile 27-38). All hashes computed and recorded.
- Dataset B: `data/ablation_inputs/ablation_another_10_cv/` — 10 PDFs (Profile 39-48). All hashes computed and recorded.
- No overlap between A and B. No duplicate candidate IDs.

## 5. Ground Truth Workbook (AUTHORITATIVE, current)
- Path: `data/ground_truth/Candidate_Profiles_Data.xlsx`
- SHA256: `3c7e557ef1f561327706a1bad4f9c3231624952bf6e91587ce9ec1d7e4a7b3ca`
- Size: 95457 bytes
- mtime (local): 2026-12-21T00:29:23.8056407+07:00
- Sheets: Candidates Overview, Work Experience, Skills, Education, Projects, Certifications, Evidence, Sheet1
- Candidates Overview rows: 74 (header at row 3)
- Previous workbook hash (superseded, preserved in old manifest): `67c60fcabdccf0a32fe7d83d1b4f64698a04734374163fe50a3d5595eec65dd7`
- Supersession documented. Old manifest NOT overwritten.

## 6. Ground Truth Mapping / Integrity
- All 22 CVs mapped to workbook rows by exact `user_id` and `file`.
- No missing labels (annotator_1/annotator_2 present for all 22).
- No duplicate CVs, no duplicate candidate IDs, no cross-dataset overlap.
- Label distributions:
  - Dataset A (n=12): C04 Data Analyst=3, C05 Data Engineer=2, C07 Machine Learning Engineer=7
  - Dataset B (n=10): C02 Frontend Software Engineer=3, C08 DevOps Engineer=2, C09 Cybersecurity Analyst/Cybersecurity Engineer/Analyst(alias)=1, C10 QA/Software Test Engineer=4
  - Combined (n=22): C02=3, C04=3, C05=2, C07=7, C08=2, C09=1, C10=4
- Crosswalks/manifests created (versioned, new): 
  - `docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261221.csv/.manifest.json` (supersedes 20261218 for workbook hash only; mappings unchanged)
  - `docs/experiments/ABLATION_CV_SUBSET_ANOTHER_10CV_20261221.csv/.manifest.json`

## 7. Database Isolation
- Runner gate requires: `CAREER_DB_NAME=career_intelligence_e2e_test`, `CAREER_DB_HOST=localhost`, `CAREER_DB_PORT=5433`, `CAREER_DB_URL` unset, `CAREER_E2E_ISOLATED_DB_OK=career_intelligence_e2e_test`.
- Server-confirmed (via runner's `resolve_isolated_engine()`): name=`career_intelligence_e2e_test`, host=`localhost` (server addr ::1/128), port=`5433`, server_current_database=`career_intelligence_e2e_test`.
- `career_intelligence_main` will NOT be connected/modified.

## 8. OKB Snapshot
- Verified via `app.evaluation.runner.compute_okb_snapshot()` against isolated test DB.
- snapshot_id: `okb-394ceb4c48467937`
- fingerprint: `394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5`
- schema_version: `okb_snapshot/3.0` (15 components)
- Matches expected snapshot exactly. Not rebuilt/mutated.

## 9. Runner / Checkpoint
- Runner: `app.evaluation.batch_runner` (supports `--subset-manifest`, `--configuration` single-select, `--cache-redacted-bundles`, checkpoint/resume via existing checkpoint.json in output dir).
- Dry-run validated for Dataset A (12 candidates, 48 planned config-runs, status OK) and Dataset B (10 candidates, 40 planned config-runs, status OK) with current workbook hash.
- Single-config selection confirmed by CLI (`--configuration` action=append, choices B0/B2/B3/F).
- Resume behavior: runner reads existing checkpoint and skips completed candidates (verified by code inspection of checkpoint load/write path; previous runs show checkpoint.json/cases.csv/run_records produced).

## 10. Windows Power
- Active scheme: Balanced (`381b4222-f694-41f0-9685-ff5bb260df2e`)
- Sleep after (AC): 0 seconds (Never) — already compliant.
- Sleep after (DC): 1200 seconds (20 min) — original setting recorded.
- Battery status: 2 (On AC power), 81% at inspection.
- No power setting changed (AC already Never). 
- Restore command (no-op for AC, restores DC original): `powercfg /setdcvalueindex SCHEME_CURRENT SUB_SLEEP STANDBYIDLE 1200; powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP STANDBYIDLE 0; powercfg /setactive SCHEME_CURRENT`

## 11. Non-methodological Code Change (documented)
- File: `backend/app/evaluation/batch_runner.py`
- Change: Added `manifest_subset_size()` and used it to read `subset_size` from the subset manifest when `--subset-manifest` is used (fallback to existing `SUBSET_SIZE=12` default). 
- Reason: runner hardcoded `expected_count=SUBSET_SIZE` (12), which refused the valid 10-CV Dataset B manifest. This blocked preflight for Dataset B. No scoring, prompt, label, schema, or methodology behavior changed.
- Tests: `backend/tests/test_batch_evaluation_runner.py` — 35 passed, 1 skipped, 1 warning.

## 12. Execution Plan
- Parent: `backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951/`
- Stage 1: dataset_a/F then dataset_b/F (gate: all 22 F must be COMPLETED_VALID)
- Stage 2: dataset_a/B0, dataset_a/B2, dataset_a/B3, dataset_b/B0, dataset_b/B2, dataset_b/B3
- Per-group command template (PowerShell, run from `backend/`):
  - set env: `$env:CAREER_DB_NAME='career_intelligence_e2e_test'; $env:CAREER_DB_HOST='localhost'; $env:CAREER_DB_PORT='5433'; $env:CAREER_DB_URL=''; $env:CAREER_E2E_ISOLATED_DB_OK='career_intelligence_e2e_test'; $env:PYTHONIOENCODING='utf-8'`
  - run: `& ".venv\Scripts\python.exe" -m app.evaluation.batch_runner --subset-manifest --subset-crosswalk "../docs/experiments/<CROSSWALK>.csv" --subset-manifest-file "../docs/experiments/<MANIFEST>.manifest.json" --cv-root ".." --configuration <CFG> --run-id <RUN_ID> --output-dir "../backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951/<DATASET>/<CFG>" --execute --approve-live-llm --cache-redacted-bundles --minimum-request-interval 3.0 --max-retries 4 --backoff-base-seconds 2.0 --concurrency 1 --max-revisions 2 --timeout-seconds 300`

## 13. Blockers
- None blocking preflight. Quota visibility is limited (documented); conservative pacing applied.
