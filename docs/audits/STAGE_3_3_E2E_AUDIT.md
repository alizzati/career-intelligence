# Stage 3.3 — End-to-End Integration Audit

**Audit date:** 2026-11-13  
**Verdict:** **NOT READY**  
**Scope:** Current working tree after the stated Stage 3.2.8 OKB rebuild. Source inspection and an offline-guarded backend test run only. No source, test, configuration, database, or OKB changes were made. This report is the only file created by the audit.

## 1. Readiness summary

The CV upload route, extraction, profile processing, deterministic recommendation and skill-gap engines, roadmap, verification, workflow, and API response paths exist. Their individual unit and mocked API/workflow paths are substantially covered. That evidence is not a safe post-rebuild end-to-end demonstration: the database runtime suite is hard-coded to `career_intelligence`, not the authorized `career_intelligence_e2e_test`, and its tests create persistent users. No database-backed test or live LLM call was run.

The offline-guarded suite executed **431 passed, 21 skipped, 2 failed, 1 warning** (88.85 s). One failure is the previously documented users API response-contract mismatch. The other is `test_profile_agent_smoke.py::test_b1_evidence_matching`, a database-writing smoke test that is not opt-in/skip guarded; it failed because the offline guard deliberately removed database configuration. No database connection or write succeeded. The recorded **444 passed, 9 skipped, 1 failed** result was not reproduced in this working tree.

Two unresolved design/implementation issues prevent a readiness claim: evidence of any type currently marks a skill as linked, although the current design freeze only approves activity-derived evidence after a PASS; and the Stage 3.3 instruction's requested binary technology contribution conflicts with the design freeze and is absent from the scoring implementation. The actual CV-to-LLM evidence is also not independently checked against the CV text.

## 2. Actual workflow and agent responsibility matrix

| Stage | Actual input → output | Responsibility and handoff |
|---|---|---|
| CV API and extraction | Multipart `user_id`, optional career ID, file → extracted text and safe file metadata | `/analysis/cv` checks the existing user/career, reads the upload under byte limits, then invokes the in-memory PDF/DOCX/TXT extractor. Empty, malformed, encrypted, scanned-only, unsupported, and oversized inputs are rejected before workflow execution. |
| Profile Agent | Redacted CV text and canonical skill catalog → structured profile facts, normalized claims, persisted user records | LLM extracts claimed skills and profile fields; deterministic normalizer matches against the catalog; allowlisted fields are persisted. Evidence descriptions are attached to skill claims. The LLM prompt requests factual extraction, but there is no deterministic check that extracted facts or evidence spans occur in the CV. |
| Career Recommendation Agent / fit engine | Persisted user skills and all retrieved careers/requirements → complete deterministic ranking plus narrative | Calls `compute_career_fit()` for every career, sorts by score then canonical ID, and uses the LLM only for explanatory text. |
| Skill-Gap Engine / Agent | User profile and selected career → deterministic four-category result plus narrative | Calls the same career-fit calculator. Required skills are divided into `matched_evidenced`, `matched_claimed_only`, and `missing`; unmapped claims are reported separately as `unmatched_user_claims`. The agent explains, but does not recalculate, the result. |
| Learning Roadmap Agent | Existing skill-gap result and retrieved career context → focus items and summary | Builds items only for `matched_claimed_only` and `missing`, validates career/skill metadata and available KB basis, then generates a constrained summary or deterministic fallback. The KB does not supply courses, durations, schedules, or prerequisites; the implementation does not invent these. |
| Verification Agent | Recommendations, skill gap, roadmap, current profile and retrieved OKB context → PASS/FAIL/REVISE findings | Checks canonical IDs/metadata, deterministic scores and classifications, roadmap coverage, resolvable provenance, and LLM-generated text when present. Findings do not directly mutate objects. Failed semantic review is REVISE, not PASS. |
| Workflow and API response | Existing profile or redacted CV text → final status and sanitized response | F runs profile (only when CV text/bundle supplied), recommendation, gap, roadmap, then verification. `max_revisions` is configurable (default 2); supported failures route to an owner and rerun downstream stages. Non-passing outcomes do not become VERIFIED. API maps workflow errors to HTTP errors and verification outcomes to HTTP 200 with `verified: false`. |

### Safe workflow trace demonstrated by tests

The executed unit suite includes a mocked workflow trace: user `17` is loaded without reparsing, recommendation selects `C01`, the skill-gap agent receives `(17, C01)`, the roadmap receives that gap object, and the verifier receives the recommendation/gap/roadmap outputs; a PASS ends as VERIFIED. Separate mocked tests exercise CV upload with PDF, DOCX, and TXT, assert redaction before the profile LLM, and verify sanitized response/error handling. These tests establish the tested handoffs only; they do not establish current database/OKB behavior after the rebuild.

## 3. Integration test matrix

Status definitions: PASS means an executed check met its expectation; FAIL means executed behavior did not; BLOCKED means safety/technical constraints prevented the test; NOT IMPLEMENTED means the behavior is absent; NOT TESTED means no test was run.

| Scenario | Expected behavior | Actual result and evidence | Status |
|---|---|---|---|
| Valid PDF, DOCX, TXT upload | Extract text in memory and continue through mocked workflow | `test_api_analysis.py` exercises all three formats and asserts workflow completion; `test_cv_text_extraction_service.py` tests synthetic PDF/DOCX/TXT extraction. | PASS (mocked/API and unit fixtures) |
| Empty, blank, malformed, unsupported, encrypted, scanned-only, oversized inputs | Safe 4xx response; no workflow/LLM call | Extractor/API tests exercise these cases and assert no workflow call for rejected inputs. | PASS (fixtures/mocks) |
| Missing/incomplete profile, unknown user/career | Explicit error; no false successful result | Workflow/API unit cases cover invalid inputs and mocked missing user/career lookups. Actual DB retrieval was not exercised. | PASS (mocked); database behavior BLOCKED |
| PII in CV/profile | Redact before LLM and avoid returning/logging supported PII patterns | API/privacy tests assert synthetic names, email, phone and address examples are absent from prompts, responses and logs. Redaction is regex-based and explicitly best-effort; arbitrary or unlabeled PII is not proven absent. | PASS for tested patterns; broader guarantee NOT TESTED |
| Canonical, fuzzy, ambiguous, unsupported skill mentions | Normalize only to a valid catalog ID; preserve unmatched/ambiguous claims | Normalizer unit tests cover exact/fuzzy/unmatched/ambiguous cases and reject an invalid suggested ID. They do not prove coverage against the rebuilt live catalog. | PASS (unit); live OKB coverage BLOCKED |
| Repeated mentions / repeated CV submission | Avoid unintended duplicate records while retaining claim/evidence linkage | Idempotency/runtime tests exist but were skipped by the offline guard. `test_profile_agent_smoke.py::test_b1_evidence_matching` attempts a real user write and failed before connecting. | BLOCKED |
| Career scoring and stable ranking | Every canonical career scored by deterministic logic; same input yields same ordering | Career-fit unit tests check determinism and edge cases; recommendation code calls the shared calculator and stable tie-break. Full live-OKB ranking after rebuild was not run. | PASS (unit/source); live retrieval BLOCKED |
| Technology-match contribution | Apply the approved binary contribution rule without inventing aggregation details | `compute_career_fit()` accepts career-skill requirements and user skills; no technology-match input or contribution exists. `docs/design-freeze.md` says technology signals must not affect fit, while Stage 3.3 instruction asks for binary contribution. `PROJECT_STATE.md` also records the technology contribution decision as unresolved. | NOT IMPLEMENTED / design conflict |
| Four skill-gap categories and career identity | Deterministic categories match evidence/profile and selected career | Engine, agent, verifier and unit tests cover category preservation and career identity. However, the current evidence-status implementation can promote evidence of any type to linked (see Issue 1). Post-rebuild DB integration was not run. | PASS for deterministic category plumbing; evidence semantics FAIL by source inspection |
| Roadmap coverage and unsupported resources | Roadmap derives from gap result and KB context; no invented courses/durations | Source validates gap-to-KB correspondence and builds only missing/claimed-only focus items; unit/smoke tests cover agent behavior. No live KB execution was run. Empty/incomplete live DB cases were not tested. | PASS for tested unit paths; live/incomplete cases NOT TESTED |
| Verification findings and bounded revisions | Expose PASS/FAIL/REVISE; stop at configured limit; never turn failure into success | Mocked agent/workflow tests cover deterministic checks, semantic retry bounds, routing, revision limit and failure statuses. | PASS (mocked/unit) |
| Profile evidence grounded in CV | Extract only explicit facts and tie evidence to the originating CV text | Prompt instructs the model not to invent, but extracted fields/evidence are persisted without checking spans against source text. The verifier sees persisted profile data, not the original CV text. | NOT IMPLEMENTED |
| Agent, retrieval, LLM failures | Surface safe errors; do not present partial output as VERIFIED | Workflow/API tests inject agent and provider errors; verifier semantic failure is REVISE; API error mapping is tested. Actual DB retrieval and provider timeouts were not exercised. | PASS (mocked); live DB/provider NOT TESTED |
| API persistence and user isolation | Request/response match workflow and user data remain isolated | Mocked endpoint tests cover schemas, errors and sanitized outputs. The real runtime suite creates/deletes users but is hard-coded to the prohibited `career_intelligence` DB. No persistence test was run. API has no authentication or ownership checks. | BLOCKED for persistence; source confirms local-development boundary only |
| Browser/frontend workflow | Upload/display works through a browser | No browser test was run; this audit's safe API/unit scope did not require a live UI, DB, or LLM. | NOT TESTED |

## 4. Verification, revision, and persistence findings

Deterministic verification checks recommendations against canonical careers and recalculates scores only with `compute_career_fit()`. It compares all four gap outputs with the deterministic engine, checks roadmap item identity/coverage and the embedded gap, and reports provenance only from returned records. Semantic review is conditional on LLM-generated prose and uses a bounded transient retry. The workflow retains first-pass verification **status**, final verification result, and revision count; it does not retain a per-attempt snapshot/history of original recommendations, gaps, roadmaps, or verification checks in its state. Revisions replace those current state fields. Normal API logging records attempts and final state but not each prior output, limiting auditability of what changed.

Profile and user records persist through `user_service`/`user_repository`; retrieval is read-only through the retrieval service. The CV upload itself and extracted raw text are not persisted by the extractor/API path. Structured CV-derived fields and user-skill evidence are persisted. No database inspection or write was performed in this audit.

## 5. Failure and issue register

| # | Severity | Component | Evidence and impact | Recommended resolution (not implemented) |
|---|---|---|---|---|
| 1 | HIGH | Profile evidence / skill classification | `ProfileAgent.persist_extracted()` attaches every returned evidence entry. `user_repository.add_skill_evidence()` sets `evidence_status='linked'` without checking evidence type or acceptance. `docs/design-freeze.md` §Claim and Activity Processing says only PASS Activity–Skill relationships create accepted activity-derived evidence and flags current evidence handling as an audit risk. Self-reported or unverified LLM-produced evidence can therefore count as `matched_evidenced`, overstating fit and understating gaps. | Reconcile the current evidence policy and implement/verify an explicit accepted-evidence gate before using linked evidence in scoring. |
| 2 | HIGH | CV extraction / Profile Agent | The extraction prompt requests non-invented facts, but output is persisted without source-span validation. Verification runs against the persisted profile, not the original CV. A fabricated skill/evidence item can become linked and deterministic downstream checks will consistently accept that state. | Add a traceable source-span/acceptance check before evidence persistence, then test fault-injected unsupported extraction. |
| 3 | HIGH | Career fit / research decision | The requested technology contribution is absent from `compute_career_fit()`. It conflicts with `docs/design-freeze.md`'s explicit no-technology-effect decision and the unresolved note in `PROJECT_STATE.md`; no denominator or aggregation is specified in implementation. | Obtain a documented researcher decision resolving this conflict before Stage 4. Do not infer a formula or change the frozen calculator in this audit. |
| 4 | HIGH | Runtime integration test safety | `test_api_runtime_integration.py` explicitly requires `database_name == "career_intelligence"` and creates synthetic users. The authorized DB is `career_intelligence_e2e_test`; running the suite as written would violate the Stage 3.3 restriction. Nine such runtime tests were skipped. | Keep these tests blocked until an approved harness targets the isolated DB and explicit write authorization is given. |
| 5 | MEDIUM | Smoke-test safety | `test_profile_agent_smoke.py::test_b1_evidence_matching` directly calls `us.create_user()` and states that the test user is left in the DB; it has no opt-in skip guard. It failed under the offline guard because DB configuration was intentionally unavailable. A normal full pytest invocation with credentials could write to the configured DB. | Guard this smoke path behind the isolated DB safety checks and explicit opt-in; do not run it against the main DB. |
| 6 | MEDIUM | Revision traceability | Workflow state holds only first-pass status and the latest agent/verifier outputs. Prior attempt outputs/checks are overwritten on rerun; ordinary analysis logs record attempt counts and final result, not a complete revision history. | Preserve immutable per-attempt outputs/findings in an approved audit artifact before using revision outcomes as reproducibility evidence. |
| 7 | MEDIUM (deployment; deferrable for local prototype) | API access control | `app/main.py` explicitly documents no authentication, authorization, user ownership checks, or rate limit. Middleware is a local-development acknowledgement/loopback boundary, not identity or user isolation. | Do not expose remotely or treat as production-ready; implement approved identity and ownership controls before deployment. |
| 8 | LOW / pre-existing regression | User creation API test | `test_creates_user_and_returns_only_user_id` mocks an object with only `user_id`, while the endpoint reads `email` and `full_name`; this is the pre-existing mismatch recorded in `PROJECT_STATE.md`. | Update the fixture/contract in a separate approved task; it is unrelated to the Stage 3.3 workflow and was not changed. |

## 6. Regression tests and safety

Executed from `backend/`:

```powershell
.\.venv\Scripts\python.exe scripts\offline_guard_pytest.py
```

Result: **431 passed, 21 skipped, 2 failed, 1 warning** in 88.85 s. The guard set `CAREER_DB_URL`, `CAREER_DB_PASSWORD`, `GEMINI_API_KEY`, and `CAREER_RUN_RUNTIME_DB_TESTS` to empty values for the test process and reported `unexpected_skips=0`. The 21 skips comprise 9 runtime DB integration cases and 12 profile-idempotency DB cases.

Failures:

1. `tests/test_api_users.py::test_creates_user_and_returns_only_user_id` — `AttributeError` because its mocked `SimpleNamespace` lacks `email`; same unrelated pre-existing failure documented in the project state.
2. `tests/test_profile_agent_smoke.py::test_b1_evidence_matching` — raised `DatabaseConfigurationError` while attempting its direct DB-backed user creation; no DB connection/write occurred under the guard. This test remains BLOCKED, not evidence of a workflow defect.

No separate DB-backed/runtime command was executed. The Stage 3 smoke script and diagnostic live runner were not run because they can write user records and/or call a live LLM. The 2026-11-10 Stage 3 smoke recorded in `PROJECT_STATE.md` is historical pre-audit evidence and does not establish behavior after the stated 3.2.8 rebuild. No formal experiment or evaluation metric was run. No Stage 3.2.8 audit report was present in the current working tree; existing deleted audit/design documents were left untouched.

## 7. Files inspected

- `instruction.md`, `AGENTS.md`
- `docs/PROJECT_STATE.md`, `docs/MASTER_SPEC.md`, `docs/design-freeze.md`
- `docs/evaluation/EXPERIMENT_SPEC.md`, `EVALUATION_PROTOCOL.md`, `REPRODUCIBILITY_SPEC.md`, `DATASET_AND_ANNOTATION.md`
- `docs/audits/EXPERIMENT_READINESS_REPORT.md`, `EVALUATION_ABLATION_EXECUTION_READINESS.md`
- `backend/app/api/routes/analysis.py`, `users.py`, `api/boundary.py`, `api/responses.py`, `main.py`
- `backend/app/workflows/career_workflow.py`
- `backend/app/agents/profile_agent.py`, `skill_normalizer.py`, `career_recommendation_agent.py`, `skill_gap_agent.py`, `learning_roadmap_agent.py`, `verification_agent.py`
- `backend/app/services/cv_text_extraction_service.py`, `pii_redaction_service.py`, `career_fit_service.py`, `skill_gap_service.py`, `retrieval_service.py`, `user_service.py`, `analysis_log_service.py`
- `backend/app/repositories/user_repository.py`, `evidence_repository.py`, `occupation_repository.py`
- `backend/app/schemas/api.py`, `skill_gap.py`, `learning_roadmap.py`, `verification.py`
- `backend/scripts/offline_guard_pytest.py`, `scripts/manual_validation.py`, `scripts/stage3_smoke.py`
- `backend/tests/test_api_analysis.py`, `test_api_runtime_integration.py`, `test_api_users.py`, `test_career_workflow_unit.py`, `test_cv_text_extraction_service.py`, `test_profile_agent_smoke.py`, `test_profile_idempotency.py`, `test_profile_privacy_boundary.py`, `test_skill_normalizer_unit.py`, `test_career_fit_service_unit.py`, `test_skill_gap_agent_unit.py`, `test_learning_roadmap_agent_unit.py`, `test_verification_agent_unit.py`

## 8. Stage decision and next step

**NOT READY for Stage 4.** Do not begin formal experiments: the currently requested technology-scoring behavior conflicts with the approved design record; evidence can be promoted to linked without independent support; post-rebuild DB integration has not been safely demonstrated; and revision history is incomplete. The offline regression suite also remains non-green.

**Next recommended stage:** close the Stage 3.3 blockers: resolve the technology-scoring and evidence-acceptance decisions, make all DB-backed tests fail closed on anything except the authorized isolated target, obtain explicit authorization before any persistent test writes, and then run a controlled post-rebuild integration check with deterministic LLM mocks. Reassess Stage 4 only after recording those results. No fixes or database operations were performed here.
