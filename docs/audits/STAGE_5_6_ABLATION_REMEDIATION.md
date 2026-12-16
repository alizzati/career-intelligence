# Stage 5–6 — Ablation Regression, Documentation, and Final Review Record (2026-12-05)

**Scope:** offline regression/integration verification and documentation review of the
B0/B2/B3/F ablation remediation. No new ablation was run, no live LLM call was made,
no production database was accessed, and the historical artifact directory
`backend/artifacts/experiments/ablations/ablation-final-12cv-003` was read only.

**Authoritative references:** `backend/artifacts/experiments/ABLATION_DESIGN_SPEC.md`
(protocol `ablation14-independent-inputs/1.0`), `AGENTS.md`, and the Stage 3 commits
`81acdaf` and `e81927b`.

---

## 1. Authoritative protocol

Every configuration starts from the **same PII-redacted original CV text** and owns
its own extraction. The only shared per-candidate input is the redacted original-CV
text envelope. No extracted `FrozenProfileBundle`, skill mentions, evidence spans,
profile facts, or historical LLM extraction output is shared between configurations.

| Configuration | Extraction owner | Ranking owner | OKB | Skill gap | Roadmap | Verification / revision |
|---|---|---|---|---|---|---|
| B0 — LLM-only | LLM (`llm_cv_profile_extraction_b0/1.0`) | LLM | No | LLM-inferred, non-canonical | No | No |
| B2 — LLM + OKB | LLM (`llm_cv_profile_extraction_b2/1.0`) | LLM | Yes | LLM-decided, OKB-grounded | No | No |
| B3 — Deterministic-only | Deterministic catalog-grounded (`deterministic_cv_profile/1.0`) | Deterministic career-fit engine | Yes | Deterministic four-status engine | Yes (deterministic) | No |
| F — Full hybrid | Profile Agent (`profile_agent_run/1.0`) | Deterministic career-fit engine | Yes | Deterministic four-status engine | Yes | Yes; bounded to 2 verification revisions |

This matches `backend/app/evaluation/configurations.py`, including the frozen
`FROZEN_MAX_VERIFICATION_REVISIONS = 2` and the validator rule that B3 must not run
verification, must generate a roadmap, and must use deterministic extraction.

---

## 2. Historical artifact failure classification (read-only)

Artifact: `backend/artifacts/experiments/ablations/ablation-final-12cv-003`.
The artifact was parsed, not modified.

* 12 candidates × 4 configurations × 2 annotators = **96 case rows**.
* 12 candidates × 4 configurations = **48 planned configuration runs**.
* **36 completed configuration runs** (valid predictions); **12 failed configuration
  runs**.
* **24 non-success case rows** across the two independent annotators:
  * **B0 — 3 failed configuration runs (6 rows):** 1 `model_api_failure`
    (`LLMInvalidResponseError`, `profile_bundle_extraction`); 2 `validation_failure`
    (1 `ValidationError` at `profile_bundle_extraction`, 1 `ValueError` at
    `baseline_inference`).
  * **B2 — 9 failed configuration runs (18 rows):** 9 `validation_failure` at
    `baseline_inference` (3 `ValidationError`, 6 `ValueError`).
  * **B3 — 0 failed runs.**
  * **F — 0 failed runs**, but **4 configuration runs (8 rows)** have
    `verification_outcome=FAIL` (4 first-pass verification failures); these are
    preserved as FAIL, not rewritten.
* **16 distinct problematic candidate × configuration pairs** = 12 execution-failure
  pairs + 4 F verification-FAIL pairs.

**Reconciliation of the earlier "27" figure:** an earlier working note referenced
"27 historical failures". That count cannot be re-derived from `summary.json` or
`cases.csv`; the artifact-derived counts are the ones above (12 failed configuration
runs / 24 failure rows / 4 F verification-FAIL runs / 8 rows / 16 distinct pairs).
The "27" figure is therefore superseded and is not used in this record.

These are historical outcomes from an earlier artifact. They were not re-executed in
this stage, so the record does not claim that the current code reproduces or resolves
them.

---

## 3. Genuine defects corrected

1. `backend/app/workflows/career_workflow.py` — `_deterministic_snapshot()` assumed
   attribute-shaped `skill_gap`/`roadmap` objects. It now handles dict-shaped state
   (`skill_gap.skill_gap` fallback and `roadmap["items"]`) as produced by the
   workflow, so the verification revision guard remains correct for both shapes.
2. `backend/app/evaluation/runner.py` — resuming a B3 record inherited B0/B2/F LLM
   metadata (`llm_provider`, `llm_model`, `inference_settings`). B3 now resolves
   resume identity with `resume_client = None`, so deterministic-only runs never
   claim LLM metadata they did not use.

## 4. Reporting correction

`backend/app/evaluation/batch_runner.py` — the dry-run plan previously declared
`shared_frozen_bundle_per_candidate: True`. It now reports the authoritative protocol:

```text
shared_original_cv_input_per_candidate: True
shared_frozen_bundle_per_candidate: False
independent_original_cv_per_configuration: True
```

---

## 5. Tests updated to match the authoritative protocol

The following tests encoded the retired shared-bundle/shared-input assumptions and
were updated, not weakened:

| File | Change |
|---|---|
| `backend/tests/test_experiment_runner.py` | Independent-input metadata expectations; added a dedicated cross-configuration independence test. |
| `backend/tests/test_batch_evaluation_runner.py` | Shared original-CV envelope expectations; conditional skip for local CV-hash drift. |
| `backend/tests/test_phase369_integration.py` | B3 receives no LLM client and uses a deterministic profile stub, preserving `evidence_revise=0` and `llm_used: False`. |
| `backend/tests/test_phase32_verification_remediation.py` | B3 workflow fixture supplies the original-CV text path. |
| `backend/tests/test_pilot_b3f_failure_classification.py` | Rejects a shared extracted bundle. |
| `backend/tests/test_inspection_integration.py` | Offline evidence acceptance/persistence through the real workflow. |
| `backend/tests/test_api_users.py` | User response fields. |
| `backend/tests/test_career_fit_independent_verification.py` | Independent verification fixture (`effective_skills=[]`). |
| `backend/tests/test_phase2_runtime_remediation.py` | Runtime/pairing helpers aligned to original-CV fingerprinting. |
| `backend/tests/test_profile_agent_smoke.py` | Real-DB smoke test skips on `DatabaseConfigurationError`; the protected-DB guard is unchanged. |

An obsolete invalid-parameter case asserting that B0 cannot set
`llm_decides_skill_gap=True` was removed; B0's frozen definition legitimately owns an
LLM-decided skill gap.

---

## 6. Cross-configuration independence test

`backend/tests/test_experiment_runner.py::test_each_configuration_performs_independent_extraction_from_same_original_cv`
instruments one extraction call per configuration and asserts:

* the extraction calls occur once each, in order `B0`, `B2`, `B3`, `F`;
* all four configurations receive the same redacted original-CV text;
* no `profile_bundle` or `input_profile_bundle` is forwarded;
* each record carries its own `configuration_extraction_method` and a distinct
  `input_extraction_provenance`;
* no configuration reuses another configuration's extraction provenance.

---

## 7. Offline test evidence (actual results)

From `backend/` on Python 3.13.0, pytest 8.4.2:

```text
.\.venv\Scripts\python.exe -m pytest -q --tb=short
```

Result: **760 passed, 47 skipped, 1 warning in 121.07 s**. Zero failures.

Focused ablation-remediation regression set (11 files):

```text
.\.venv\Scripts\python.exe -m pytest tests/test_experiment_runner.py tests/test_batch_evaluation_runner.py tests/test_phase2_runtime_remediation.py tests/test_phase32_verification_remediation.py tests/test_phase369_integration.py tests/test_pilot_b3f_failure_classification.py tests/test_api_users.py tests/test_career_fit_independent_verification.py tests/test_inspection_integration.py tests/test_profile_agent_smoke.py tests/test_b0_b2_ablation_validation.py -q --tb=short
```

Result: **175 passed, 2 skipped, 1 warning in 41.69 s**.

The single warning is the pre-existing LangGraph `allowed_objects` deprecation notice.

---

## 8. Limitations

* No formal ablation, live LLM call, or production-database access was performed.
  End-to-end runtime readiness still requires the isolated database, the OKB target,
  paced provider access, and researcher approval.
* Historical B0/B2 execution failures and F verification failures in
  `ablation-final-12cv-003` are recorded as historical outcomes and were not re-run.
* The protected `career_intelligence_main` database remains unreachable by design;
  real-DB smoke tests skip when no safe database is configured.
* Local CV hash drift for `H-Software_Engineer-2` is handled by a conditional skip;
  the user-owned workbook and CV files were not modified.
* Genuine semantic verification detection still requires a controlled live test, as
  recorded in the Phase 3.2 record.

---

## 9. Readiness decision

**READY FOR FORMAL ABLATION EXECUTION** — offline validation is complete and the
repository is consistent with `ablation14-independent-inputs/1.0`. Execution remains
subject to the documented pre-run conditions above.
