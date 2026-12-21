# Final Report — Ablation 22 CV (F-first)

- Generated: 2026-12-20T19:38:33.939172Z
- Experiment: `ablation-22cv-F-first-20261221-010951`
- Protocol: `ablation14-independent-inputs/1.0`

## 1. Executive Summary

This run executed the 22-CV ablation (Dataset A = 12 CVs, Dataset B = 10 CVs) in the required order: Configuration F first for all 22 CVs, then B0/B2/B3 for Dataset A and Dataset B. Stage 1 (F on all 22) completed with valid predictions for all 22 CVs after one safe resume for a transient LLM invalid-response failure on Dataset A Profile (37). Stage 2 completed with auditable statuses for all groups, but **not all B2 predictions were valid**: Dataset A B2 ended with 5/12 valid (7 invalid baseline_inference outputs) and Dataset B B2 ended with 0/10 valid after repeated unstable LLM/validation failures during resume attempts. B0 and B3 completed with 10-12/10-12 valid predictions after safe resumes (B0 dataset B required multiple resumes due to transient timeouts/invalid responses but finished 10/10).

No main DB was touched. No secrets were logged. No historical artifacts were overwritten. The authoritative workbook (current, researcher-approved) was used; its hash differs from the prior manifest and this was documented (not rejected).

## 2. Experiment Objective
Evaluate the hybrid verified multi-agent career intelligence pipeline (Configuration F) against baselines B0/B2/B3 on 22 redacted CVs, using the established independent-input ablation protocol and the frozen OKB snapshot.

## 3. Datasets
- Dataset A: 12 CVs (`data/ablation_inputs/ablation_new_12_cv`, Profile 27-38)
- Dataset B: 10 CVs (`data/ablation_inputs/ablation_another_10_cv`, Profile 39-48)
- Total unique CVs: 22. No overlap. No duplicate IDs.
- Dataset A label dist (annotator_1): {'Data Analyst': 3, 'Data Engineer': 2, 'Machine Learning Engineer': 7}
- Dataset B label dist (annotator_1): {'Cybersecurity Analyst': 1, 'DevOps Engineer': 2, 'Frontend Software Engineer': 3, 'QA / Software Test Engineer': 4}
- Combined label dist (annotator_1): {'Cybersecurity Analyst': 1, 'Data Analyst': 3, 'Data Engineer': 2, 'DevOps Engineer': 2, 'Frontend Software Engineer': 3, 'Machine Learning Engineer': 7, 'QA / Software Test Engineer': 4}

## 4. Ground Truth Provenance (Current Authoritative Workbook)
- Path: `data/ground_truth/Candidate_Profiles_Data.xlsx`
- SHA256: `3c7e557ef1f561327706a1bad4f9c3231624952bf6e91587ce9ec1d7e4a7b3ca`
- Size: 95457 bytes
- mtime (local): 2026-12-21T00:29:23.805641+07:00
- Previous superseded hash (preserved in old manifest): `67c60fcabdccf0a32fe7d83d1b4f64698a04734374163fe50a3d5595eec65dd7`
- The current workbook was accepted as authoritative for this experiment per instruction; new versioned manifests were created with the current hash. Old manifests were not overwritten.

## 5. Dataset/Crosswalk Audit
- New versioned crosswalks/manifests:
  - `docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261221.csv/.manifest.json` (supersedes 20261218 for workbook-hash provenance only; mappings unchanged)
  - `docs/experiments/ABLATION_CV_SUBSET_ANOTHER_10CV_20261221.csv/.manifest.json`
- All 22 CV-to-ground-truth mappings validated (exact user_id/file match, both annotator labels present, canonical career mapping validated).
- CV file hashes recorded in `dataset_audit/ground_truth_audit.json` and manifests.

## 6. OKB Snapshot
- Expected/verified snapshot_id: `okb-394ceb4c48467937`
- Fingerprint: `394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5`
- Verified against isolated test DB via `app.evaluation.runner.compute_okb_snapshot()` before execution. Not mutated.

## 7. Database Isolation
- DB: `career_intelligence_e2e_test` @ `localhost:5433` (server-confirmed).
- `career_intelligence_main` was never connected/modified (enforced by runner isolation gates + explicit env).

## 8. Model / API Configuration
- Provider: Google AI Studio / Gemini Developer API
- Model: `gemini-3.5-flash-lite`
- Runner: `app.evaluation.batch_runner` (serial, concurrency=1)
- Pacing: `--minimum-request-interval 3.0`, `--max-retries 4`, `--backoff-base-seconds 2.0`, `--timeout-seconds 300`, `--max-revisions 2`
- Quota visibility: RPM/TPM/RPD remaining not programmatically exposed by the client/API used; conservative pacing applied. No quota numbers invented.

## 9. Execution Order (as run)
1. Dataset A / F (completed valid after 1 safe resume)
2. Dataset B / F (completed valid)
3. Dataset A / B0 (completed valid after 1 safe resume)
4. Dataset A / B2 (completed with failures; 1 resume attempted; 5/12 valid terminal)
5. Dataset A / B3 (completed valid)
6. Dataset B / B0 (completed valid after 3 safe resumes)
7. Dataset B / B2 (completed with failures; unstable across resumes; 0/10 valid terminal after retries)
8. Dataset B / B3 (completed valid)

## 10. Per-Group Operational Results

| Dataset | Config | Planned | Completed | Failed | Valid | Invalid/Incomplete | Exec Success | Pred Coverage | LLM Retries |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dataset_a | F | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 | None |
| dataset_b | F | 10 | 10 | 0 | 10 | 0 | 1.0000 | 1.0000 | None |
| dataset_a | B0 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 | None |
| dataset_a | B2 | 12 | 5 | 7 | 5 | 0 | 0.4167 | 0.4167 | None |
| dataset_a | B3 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 | None |
| dataset_b | B0 | 10 | 10 | 0 | 10 | 0 | 1.0000 | 1.0000 | None |
| dataset_b | B2 | 10 | 0 | 10 | 0 | 0 | 0.0000 | 0.0000 | None |
| dataset_b | B3 | 10 | 10 | 0 | 10 | 0 | 1.0000 | 1.0000 | None |

## 11. Career Recommendation Metrics (valid predictions only)

Note: Metrics computed on valid predictions only. B2 has reduced/zero valid cohort for some groups; do not compare across different cohorts as equivalent. Precision@3 is single-label proxy (1/3 if gold in top-3 else 0).

### 11.1 By Group and Annotator
| Dataset | Config | Annotator | n | Hit@1 | Hit@3 | MRR | nDCG@3 | P@3 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| dataset_a | F | annotator_1 | 12 | 0.0833 | 0.3333 | 0.3224 | 0.2411 | 0.1111 |
| dataset_a | F | annotator_2 | 12 | 0.0833 | 0.3333 | 0.3224 | 0.2411 | 0.1111 |
| dataset_b | F | annotator_1 | 10 | 0.3000 | 0.5000 | 0.4579 | 0.4262 | 0.1667 |
| dataset_b | F | annotator_2 | 10 | 0.3000 | 0.5000 | 0.4579 | 0.4262 | 0.1667 |
| dataset_a | B0 | annotator_1 | 12 | 0.3333 | 0.5000 | 0.4920 | 0.4276 | 0.1667 |
| dataset_a | B0 | annotator_2 | 12 | 0.3333 | 0.5000 | 0.4920 | 0.4276 | 0.1667 |
| dataset_a | B2 | annotator_1 | 5 | 0.6000 | 0.6000 | 0.6619 | 0.6000 | 0.2000 |
| dataset_a | B2 | annotator_2 | 5 | 0.6000 | 0.6000 | 0.6619 | 0.6000 | 0.2000 |
| dataset_a | B3 | annotator_1 | 12 | 0.0833 | 0.3333 | 0.2933 | 0.2192 | 0.1111 |
| dataset_a | B3 | annotator_2 | 12 | 0.0833 | 0.3333 | 0.2933 | 0.2192 | 0.1111 |
| dataset_b | B0 | annotator_1 | 10 | 0.7000 | 0.8000 | 0.7726 | 0.7500 | 0.2667 |
| dataset_b | B0 | annotator_2 | 10 | 0.7000 | 0.8000 | 0.7726 | 0.7500 | 0.2667 |
| dataset_b | B3 | annotator_1 | 10 | 0.2000 | 0.4000 | 0.3611 | 0.3131 | 0.1333 |
| dataset_b | B3 | annotator_2 | 10 | 0.2000 | 0.4000 | 0.3611 | 0.3131 | 0.1333 |

### 11.2 Combined (A+B) by Configuration (valid only)
| Config | Annotator | n | Hit@1 | Hit@3 | MRR | nDCG@3 | P@3 |
|---:|---|---:|---:|---:|---:|---:|---:|
| F | annotator_1 | 22 | 0.1818 | 0.4091 | 0.3840 | 0.3252 | 0.1364 |
| F | annotator_2 | 22 | 0.1818 | 0.4091 | 0.3840 | 0.3252 | 0.1364 |
| B0 | annotator_1 | 22 | 0.5000 | 0.6364 | 0.6196 | 0.5741 | 0.2121 |
| B0 | annotator_2 | 22 | 0.5000 | 0.6364 | 0.6196 | 0.5741 | 0.2121 |
| B2 | annotator_1 | 5 | 0.6000 | 0.6000 | 0.6619 | 0.6000 | 0.2000 |
| B2 | annotator_2 | 5 | 0.6000 | 0.6000 | 0.6619 | 0.6000 | 0.2000 |
| B3 | annotator_1 | 22 | 0.1364 | 0.3636 | 0.3241 | 0.2619 | 0.1212 |
| B3 | annotator_2 | 22 | 0.1364 | 0.3636 | 0.3241 | 0.2619 | 0.1212 |

### 11.3 Paired Comparisons vs F (identical valid cohort)
Only CVs valid in BOTH configurations are included per comparison.

#### F vs B0
| Annotator | n_common | F Hit@1 | B0 Hit@1 | ΔHit@1 (F-B0) | F Hit@3 | B0 Hit@3 | ΔHit@3 | F MRR | B0 MRR | ΔMRR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| annotator_1 | 22 | 0.1818 | 0.5000 | -0.3182 | 0.4091 | 0.6364 | -0.2273 | 0.3840 | 0.6196 | -0.2356 |
| annotator_2 | 22 | 0.1818 | 0.5000 | -0.3182 | 0.4091 | 0.6364 | -0.2273 | 0.3840 | 0.6196 | -0.2356 |

#### F vs B2
| Annotator | n_common | F Hit@1 | B2 Hit@1 | ΔHit@1 (F-B2) | F Hit@3 | B2 Hit@3 | ΔHit@3 | F MRR | B2 MRR | ΔMRR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| annotator_1 | 5 | 0.2000 | 0.6000 | -0.4000 | 0.6000 | 0.6000 | 0.0000 | 0.4733 | 0.6619 | -0.1886 |
| annotator_2 | 5 | 0.2000 | 0.6000 | -0.4000 | 0.6000 | 0.6000 | 0.0000 | 0.4733 | 0.6619 | -0.1886 |

#### F vs B3
| Annotator | n_common | F Hit@1 | B3 Hit@1 | ΔHit@1 (F-B3) | F Hit@3 | B3 Hit@3 | ΔHit@3 | F MRR | B3 MRR | ΔMRR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| annotator_1 | 22 | 0.1818 | 0.1364 | 0.0455 | 0.4091 | 0.3636 | 0.0455 | 0.3840 | 0.3241 | 0.0599 |
| annotator_2 | 22 | 0.1818 | 0.1364 | 0.0455 | 0.4091 | 0.3636 | 0.0455 | 0.3840 | 0.3241 | 0.0599 |

## 12. Skill-Gap Descriptive Diagnostics
- **No independent skill-gap gold-standard dataset is available.** No Precision/Recall/F1 was computed and no accuracy claim is made.
- Per-case skill-gap outputs (when valid) are preserved in run_records/case JSON artifacts for descriptive inspection (matched/missing/unmatched counts, evidence references, canonical IDs).

## 13. Verification Diagnostics (descriptive only)
No independent verification gold labels. Outcome counts per group (per unique execution; annotator_1 rows used to avoid double-counting):

- `dataset_a/F`: {'PASS': 12}
- `dataset_b/F`: {'PASS': 10}
- `dataset_a/B0`: {'NOT_APPLICABLE': 12}
- `dataset_a/B2`: {'NOT_APPLICABLE': 12}
- `dataset_a/B3`: {'NOT_APPLICABLE': 12}
- `dataset_b/B0`: {'NOT_APPLICABLE': 10}
- `dataset_b/B2`: {'NOT_APPLICABLE': 10}
- `dataset_b/B3`: {'NOT_APPLICABLE': 10}

## 14. Roadmap Diagnostics
- No independent gold-standard roadmaps. No roadmap accuracy/F1 claimed. Structural outputs preserved in case artifacts where produced.

## 15. Repeatability / Agreement (descriptive)
Agreement vs F on identical valid CV cohort (annotator_1 rows; not correctness):
- F vs B0: n_common=22, same_top1=6, same_top3_set=8
- F vs B2: n_common=5, same_top1=1, same_top3_set=2
- F vs B3: n_common=22, same_top1=8, same_top3_set=8

## 16. Failures / Invalid Predictions (auditable)
- Dataset A / F: initial `LLMInvalidResponseError` (profile_analysis) for Profile (37); recovered on safe resume to valid.
- Dataset A / B0: initial `ReadTimeout` (profile_bundle_extraction) for Profile (27); recovered on resume.
- Dataset A / B2: 7/12 invalid (ValueError/ValidationError/ReadTimeout in baseline_inference) remained after one resume attempt. Terminal invalid records preserved.
- Dataset B / B0: transient timeouts/invalid responses across resumes (Profiles 39/40/43/45/48 appeared in failures across attempts); final resume recovered to 10/10 valid.
- Dataset B / B2: severe instability. Multiple resumes produced changing failure sets; final state 0/10 valid (LLMInvalidResponseError/ValueError in baseline_inference). All attempts logged. This is an auditable negative outcome, not a hidden skip.
- Dataset B / B3: 10/10 valid.

## 17. Limitations
- B2 validity is poor on this run (especially Dataset B), limiting paired comparisons involving B2.
- No independent skill-gap / verification / roadmap gold labels; related metrics are descriptive only.
- Single-label career ground truth per annotator; Precision@3 is a proxy.
- Quota/usage limits were not programmatically observable; conservative pacing used.
- Resume attempts for failed B0/B2 cases can yield different LLM outcomes; only final persisted run_records/cases are the reported state.
- Execution success rate is not model accuracy.

## 18. Reproducibility / Artifacts
- Parent: `backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951`
- Per-group outputs: `dataset_a/<CFG>/` and `dataset_b/<CFG>/` (cases.csv, checkpoint.json, summary.json, cases/, frozen_inputs/, run_records/).
- Logs: `logs/` (per-group and resume logs).
- Audit: `dataset_audit/` (manifests, crosswalks, ground_truth_audit.json).
- Evaluation: `evaluation/` (career_metrics.json/csv, skill_gap_metrics.json, verification_metrics.json, operational_metrics.json, repeatability_metrics.json).

## 19. Power Management
- AC sleep was already `Never` (0) on Balanced plan; no change made. DC sleep was 1200s (original). Battery was on AC power at preflight.
- Restore command (restores original recorded values): `powercfg /setdcvalueindex SCHEME_CURRENT SUB_SLEEP STANDBYIDLE 1200; powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP STANDBYIDLE 0; powercfg /setactive SCHEME_CURRENT`

## 20. Exact Resume Command Template (PowerShell, run from `backend/`)
```powershell
$env:CAREER_DB_NAME='career_intelligence_e2e_test'; $env:CAREER_DB_HOST='localhost'; $env:CAREER_DB_PORT='5433'; $env:CAREER_DB_URL=''; $env:CAREER_E2E_ISOLATED_DB_OK='career_intelligence_e2e_test'; $env:PYTHONIOENCODING='utf-8'
& ".venv\Scripts\python.exe" -m app.evaluation.batch_runner --subset-manifest --subset-crosswalk "../docs/experiments/<CROSSWALK>.csv" --subset-manifest-file "../docs/experiments/<MANIFEST>.manifest.json" --cv-root ".." --configuration <CFG> --run-id <RUN_ID> --output-dir "../backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951/<dataset_x>/<CFG>" --execute --approve-live-llm --cache-redacted-bundles --minimum-request-interval 3.0 --max-retries 4 --backoff-base-seconds 2.0 --concurrency 1 --max-revisions 2 --timeout-seconds 300
```
Use the same run-id/output-dir per group to resume. The runner reuses successful run records and reruns incomplete/failed ones.

## 21. Final Completion Status
- Stage 1 (F, all 22 CVs): **COMPLETE / VALID (22/22).**
- Stage 2: **EXECUTED WITH AUDITABLE FAILURES.** B0/B3 valid for all 22. A/B2 valid 5/12. B/B2 valid 0/10 after unstable retries.
- Overall: **NOT FULLY COMPLETE by strict “all planned executions valid” criterion** because B2 has invalid predictions (7 in A, 10 in B). All executions have auditable statuses and artifacts; no silent skips.
