# Controlled Configuration F Skill-Gap Evaluation (GT Career Targets)

- Experiment directory: `backend/artifacts/experiments/controlled_skill_gap_f_ground_truth_20261221`
- Created: `2026-12-21T16:10:56.900146Z`
- Protocol: `controlled-skill-gap/ground-truth-career/1.0`
- Configuration: `F` (`Full hybrid verified multi-agent system`)
- Model: `gemini-3.5-flash-lite` (explicit override of any ambient `CAREER_LLM_MODEL`)
- OKB snapshot: `okb-394ceb4c48467937` / `394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5`

## A. Historical End-to-End Configuration F Evaluation

The historical experiment `backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951/` covered 22 CVs end-to-end, but only 4 CVs had a Career Recommendation Agent target matching the ground-truth career. Its rigorous skill-gap re-evaluation therefore used 54 aligned skill units and reported accuracy `0.462963`, macro F1 `0.291787`, and weighted F1 `0.360172`. That result describes the full pipeline with upstream career selection; its limited career-aligned cohort is an important limitation and is preserved here.

## B. New Controlled Skill-Gap Evaluation

This new run is a separate, controlled experiment. For each of the 22 CVs the target career was fixed from the approved ground truth, and the Career Recommendation Agent was never invoked. The required canonical skills came from the frozen OKB snapshot. The existing ProfileAgent and SkillGapAgent implementations, prompts, deterministic classification logic, category mapping, normalization, declared F configuration, and frozen two-revision budget were left unchanged.

### Metrics

- Primary metric (macro F1): `0.290043`
- Accuracy: `0.770115`
- Macro precision / recall / F1: `0.256705` / `0.333333` / `0.290043`
- Weighted precision / recall / F1: `0.593077` / `0.770115` / `0.670100`
- Aligned skill units: `87`

### Per-class metrics

| Class | Precision | Recall | F1 | Support | Status |
|---|---|---|---|---|---|
| matched_evidenced | 0.000000 | 0.000000 | 0.000000 | 13 | DEFINED |
| matched_claimed_only | 0.000000 | 0.000000 | 0.000000 | 7 | DEFINED |
| missing | 0.770115 | 1.000000 | 0.870130 | 67 | DEFINED |

### Confusion matrix (actual rows, predicted columns)

| Actual \ Predicted | matched_evidenced | matched_claimed_only | missing | Row total |
|---|---|---|---|---|
| matched_evidenced | 0 | 0 | 13 | 13 |
| matched_claimed_only | 0 | 0 | 7 | 7 |
| missing | 0 | 0 | 67 | 67 |

### Coverage and alignment

- CVs planned: `22`; successful: `5`; failed: `17`
- Ground-truth units: `348`; predicted units: `87`; aligned units: `87`
- Excluded units: `261`; unit coverage rate: `0.250000`
- `unmatched_user_claims` recorded separately and excluded from three-class metrics: `16`

### Error analysis

See `error_analysis.csv` for every off-diagonal confusion, false-positive/false-negative list, and the claim-only diagnosis. The mapping preserved `matched_evidence → matched_evidenced`, `claim_only → matched_claimed_only`, and `missing → missing`; `claim_only` was never merged with `missing`.

### Verification and integrity

- Configuration F and `max_revisions=2` were validated from the frozen configuration module.
- The full Verification Agent was not run because this controlled skill-gap-only path does not produce the recommendation and roadmap inputs that its checks require. Verification is therefore recorded as `NOT_APPLICABLE_CONTROLLED_SKILL_GAP_ONLY`, not as a PASS. No source output was silently rewritten and no revision loop was executed.
- Source hashes: GT workbook `1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122`; candidate profiles `3c7e557ef1f561327706a1bad4f9c3231624952bf6e91587ce9ec1d7e4a7b3ca`; historical F manifest `633f1d447f0cede6812c01610c809ef690ce28ad0f91807e4517372fc3cde902`.
- Isolated database identity: `{"host": "localhost", "name": "career_intelligence_e2e_test", "port": 5433, "server_current_database": "career_intelligence_e2e_test"}`.
- No API key, credential, or secret value is recorded in any artifact.

### Scope interpretation

A and B must not be treated as equivalent experiments. A measures the historical end-to-end pipeline under real upstream career selection and covers only the four career-aligned CVs. B measures conditional skill classification with the target career held fixed across all 22 CVs. B therefore gives stronger evidence about the Skill-Gap Agent's conditional classification behavior, but it does not measure end-to-end career selection, roadmap generation, or the full verification/revision loop.

### Artifacts

- `aligned_predictions.csv`, `per_class_metrics.csv`, `confusion_matrix.csv`, `metrics_summary.csv`, `coverage.csv`, `per_cv_metrics.csv`, `error_analysis.csv`
- `raw_outputs/`: unmodified structured agent outputs, kept separate from normalized labels
- `llm_call_log.jsonl`, `execution.log`, `inference_summary.json`, `reproducibility.json`

### Failed CVs

| CV | Candidate | Status | Error type |
|---|---|---|---|
| Profile (27).pdf | Profile (27) | failed | ServerError |
| Profile (28).pdf | Profile (28) | failed | ServerError |
| Profile (29).pdf | Profile (29) | failed | ServerError |
| Profile (31).pdf | Profile (31) | failed | RuntimeError |
| Profile (32).pdf | Profile (32) | failed | ServerError |
| Profile (33).pdf | Profile (33) | failed | RuntimeError |
| Profile (35).pdf | Profile (35) | failed | ServerError |
| Profile (36).pdf | Profile (36) | failed | ServerError |
| Profile (37).pdf | Profile (37) | failed | ServerError |
| Profile (38).pdf | Profile (38) | failed | ServerError |
| Profile (39).pdf | Profile (39) | failed | ServerError |
| Profile (40).pdf | Profile (40) | failed | ServerError |
| Profile (41).pdf | Profile (41) | failed | ServerError |
| Profile (43).pdf | Profile (43) | failed | RuntimeError |
| Profile (44).pdf | Profile (44) | failed | ServerError |
| Profile (46).pdf | Profile (46) | failed | ServerError |
| Profile (48).pdf | Profile (48) | failed | RuntimeError |
