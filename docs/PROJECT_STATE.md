# Project State

## Project

Hybrid Verified Multi-Agent Career Intelligence System for IT Graduates.

## Confirmed Completed Steps

* Steps 1–4: Knowledge Base inspection, PostgreSQL schema, data import, and semantic validation.
* Step 5: Deterministic retrieval.
* Step 6: User profile representation.
* Step 7: Profile Agent.
* Step 8: Career Recommendation Agent.
* Step 9: Deterministic Skill-Gap Engine.
* Step 10: Skill-Gap Agent.
* Step 11: Learning Roadmap Agent.
* Step 12: Verification Agent.
* Step 13: LangGraph multi-agent orchestration.
* Step 13.1: Best-effort PII redaction and Profile Agent privacy boundary.
* Step 13.2: In-memory PDF, DOCX, and TXT text extraction.
* Step 14: FastAPI integration and Step 14.1 security/configuration hardening.
* Step 14.2: Runtime integration tests against the local database and FastAPI app.
* Step 14.3: Existing-profile privacy hardening for persisted user text.
* Step 14.4: Insert-only user skill ingestion.
* Step 15: React/Vite frontend over the existing API.

Step 16: Inspection, career-fit verification, artifact contract, and guarded
isolated-database validation (see its record below).

* Step 16 (`MASTER_SPEC` §19): privacy-safe per-analysis logging for both normal
  analysis endpoints (see its record below).
* Step 17: executable evaluation metric framework, reference-label input
  contracts, Step 16 adapters, machine-readable reports, and focused tests (see
  its record below). No experiment was executed.
* Diagnostic CV testing workflow (tooling only, not a numbered development
  stage and not an experiment): real-pipeline per-CV traces, CSV manifest, run
  manifest, and privacy safeguards (see its record below). No live LLM run has
  been executed.
* Stage 2C experiment runner and isolated result recording (see its record
  below). It executes one frozen bundle under B0/B2/B3/F and writes file-based
  experiment artifacts outside `analysis_log/1.0` and the application database.
  No formal experiment or full CV-dataset run was executed.

Steps 5–11 regression tests were run locally during Step 12 implementation and passed.
Step 12 deterministic checks and mocked semantic-review tests passed; a local-KB
integration smoke run returned PASS for 41 checks without a live LLM call.
Step 13's focused tests and local workflow integration run passed.

## Current Checkpoint

As of 2026-10-30, Steps 1–16 are complete and the Step 17 metric layer is
implemented in the working tree. HEAD is `7020a9f` ("fix and add"); the Step 16
§19 per-analysis logging service and its tests are committed there. The
2026-10-29 logging hardening changes and the new Step 17 evaluation package
remain uncommitted at the time of this record. The guarded manual-validation
artifact `619d709...` (2026-10-27) remains separate evidence for the
inspection/validation work; it is not a substitute for the normal-API analysis
logs.

Verified during this reconciliation (2026-10-29):

* Step 16 §19 focused suite: `tests/test_analysis_logging.py` → **12 passed, 1
  warning**.
* Focused logging/API/workflow/artifact regression set (10 files) → **163
  passed, 1 warning**.
* Database-backed runtime integration tests against local `career_intelligence`
  (FakeLLM, synthetic users, no live model): selected profile/CV/verification
  logging tests → **3 passed**; the full file → **8 passed, 1 failed**. The
  single failure is the pre-existing user-creation contract mismatch
  (`/analysis/users` now returns `user_id`, `email`, and `full_name`), unrelated
  to Step 16 logging.
* Full offline suite (`python -m pytest -q`, runtime DB tests not enabled) →
  **284 passed, 9 skipped, 1 failed, 1 warning**. The failure is the same
  unrelated user-creation contract test.
* `python -m py_compile` on the changed logging/test files passed; `git diff
  --check` reported only LF/CRLF conversion warnings.
* The default `backend/artifacts/analysis_logs` directory was not created by the
  focused tests; `tmp_path` isolation worked.
* No live/paid LLM call was made. `model_version` and `kb_version` remain
  explicitly unavailable because the active client and Knowledge Base expose no
  separate version identifier.

Step 17 verification (2026-10-30):

* Evaluation focused suite
  (`tests/test_evaluation_metrics.py` + `tests/test_evaluation_framework.py`) →
  **66 passed**.
* `py_compile` on all six evaluation modules → **OK**.
* Full offline suite (`python -m pytest -q`) → **350 passed, 9 skipped, 1
  failed, 1 warning** in 14.65 s; the failure is the same pre-existing
  user-creation contract test, unrelated to Step 17.
* No live/paid LLM call, database mutation, or formal experiment was performed.

Earlier 2026-10-27 reconciliation evidence (not re-executed on 2026-10-29):
frontend `npm run typecheck` passed and `npm test` passed with 2 files / 10
tests; the Step 16 manual-validation artifact `619d709...` has 11/11
cross-stage PASS (including X2), H1–H9 PASS, and zero contract violations.

## Local Full-Stack Runtime Check (2026-10-18)

* Added direct backend runtime dependencies missing from
  `backend/requirements.txt`: Pydantic, SQLAlchemy, the PostgreSQL psycopg2
  driver, python-dotenv, and Google Gen AI SDK. Added `requirements-dev.txt`
  for pytest and a secret-free `.env.example` describing local DB, LLM, and
  development-only API acknowledgement settings.
* Python 3.13.0 successfully installed the declared dependencies; `app.main`
  imports, and `pip check` reports no broken requirements. No Python-version
  switch was required.
* The existing React/Vite API client already uses `/api` and the Vite proxy
  targets `127.0.0.1:8000`, matching FastAPI paths and the loopback policy.
  No API-path or port changes were needed.
* Tests run:
  * From `backend`: `$env:CAREER_RUN_RUNTIME_DB_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -q`
    — **160 passed, 1 LangChain pending-deprecation warning**. This includes
    opt-in local PostgreSQL/Knowledge Base runtime tests using synthetic users
    and fake LLM clients.
  * From `frontend`: `npm run typecheck` — passed; `npm test` — **1 file,
    7 tests passed**; `npm run build` — passed. (Historical 2026-10-18 result.
    The current frontend suite is 2 files / 10 tests; see the Step 15 record.)
* Live HTTP checks: Uvicorn started on `127.0.0.1:8000`; `GET /health`
  returned HTTP 200 with `{"status":"ok"}`. `GET /openapi.json` showed
  `/health` GET and `/analysis/users`, `/analysis/profile`, `/analysis/cv`
  POST routes. Vite served `/` with HTTP 200 and `GET
  http://localhost:5173/api/health` returned HTTP 200 through the configured
  proxy. A synthetic user was created through the running API (HTTP 201),
  confirmed persisted, then deleted by its exact returned ID and synthetic
  email.
* Analysis was exercised against the local DB/Knowledge Base using the real
  workflow and fake LLM clients in the runtime suite. No live/paid Gemini
  request was made; a live model-backed analysis therefore remains unverified.
  API routes fail closed unless `CAREER_API_ACKNOWLEDGE_NO_AUTH=true`; keep the
  service bound to loopback because this is not authentication.

## Frozen Constraints

* 10 canonical careers.
* Existing Knowledge Base and canonical IDs are authoritative.
* Deterministic career-fit and skill-gap results must not be recalculated by LLM agents.
* Preserve the four established skill-gap categories.
* No skill-gap priority scoring or proficiency-gap calculations.
* Reuse the existing LLM client.
* No paid live API tests unless explicitly approved.
* Verification reports findings only; it does not mutate agent outputs.
* Semantic review is only needed for LLM-generated text. Missing/failed semantic
  review is reported as REVISE rather than treated as a pass.
* Orchestration defaults to an already-persisted profile. Raw profile extraction
  is optional and only runs when raw profile text is supplied.
* Submitted profile text is redacted before Profile Agent/LLM use. Raw text is
  not retained in the returned workflow state. The Profile Agent only persists
  its existing whitelisted structured extraction fields, after redacting PII
  from their string values; raw CV text is never persisted by that agent.
  Only redacted free-form profile text plus the existing canonical skill
  catalog is sent to the Profile Agent LLM. Persistable CV-derived fields are
  limited to education (institution, degree, field, dates, description),
  experience (company, role, employment type, dates, description), projects
  (title, description, URL, role), certifications (name, issuer, dates,
  credential URL), claimed skills (claim, normalized ID/name, proficiency),
  and evidence (type, description, URL); every string value is redacted first.
* For existing-profile analysis, persisted user claim/proficiency strings are
  redacted in the Skill-Gap LLM prompt. Sanitized copies are supplied to
  verification and API response serialization; canonical IDs, deterministic
  categories/scores, and the original Step 9 result remain unchanged.
* PII redaction is best-effort pattern matching, not a guarantee that all
  personal information is detected. CV file extraction is implemented as a
  standalone in-memory service. Its output must pass through the existing PII
  redactor before any Profile Agent/LLM call. The implemented CV API enforces
  this order; Step 14.2 exercises it using synthetic input and a fake LLM.
* Orchestration revision limit is configurable; a workflow is only marked
  VERIFIED when the overall verification and every check pass without unresolved
  unsupported claims or required revisions.

## Pending Work

1. Step 16 is complete; no further E2E run is required. Optional only if the
   researcher rejects the recorded dirty-tree overlay: one guarded rerun from a
   literally clean HEAD (the overlay was non-code task notes, not system code).
2. Step 17 metric layer and the Stage 2C experiment runner are implemented;
   reference labels and executed formal runs remain pending. No effectiveness
   evaluation can be reported until annotated data and executed runs exist.
3. Implement and evaluate Step 18 baseline and ablation configurations (the
   Stage 2C runner is the execution tooling; formal evaluation is still pending).
4. Step 19 full test matrix and Step 20 end-to-end experiments remain pending.
5. Review live LLM-backed analysis only when explicitly approved; current
   database-backed analysis regression tests use fake LLM clients.

## Step 12 Verification Record

* Added `backend/app/agents/verification_agent.py` and
  `backend/app/schemas/verification.py`; added focused tests in
  `backend/tests/test_verification_agent_unit.py`.
* Verification checks canonical recommendation IDs/metadata/ranking, recomputes
  scores only through the shared `compute_career_fit()`, compares Step 9 output
  through the existing deterministic classifier, validates Step 10 narrative
  IDs against Step 9 categories, and validates Step 11 item identity/evidence,
  gap coverage, and embedded Step 9 output.
* Provenance is accepted only from records resolved by retrieval. Missing or
  ambiguous source mappings are reported as unavailable, not filled in.
  LLM-generated prose is checked only when present, using the existing
  `LLMClient`; the LLM cannot change structured agent outputs.
* Tests run:
  * `python -m pytest tests\test_verification_agent_unit.py -q` — 11 passed.
  * `python -m py_compile app\agents\verification_agent.py app\schemas\verification.py tests\test_verification_agent_unit.py` — passed.
  * Existing Steps 5–11 unit and smoke scripts all passed locally, including
    retrieval, user/profile services, career recommendation, skill-gap engine
    and agent, skill normalization, and roadmap tests. The optional live LLM
    portion of the Step 10 smoke test was skipped; mocked paths were exercised.
  * A deterministic local-KB integration run verified 10 recommendations and
    returned PASS across 41 checks; its temporary user was deleted.
* No live/paid API call was made. The workspace has no Git metadata, so a Git
  status/diff could not be recorded. Some existing smoke scripts intentionally
  leave their test users in the local database, as reported by those scripts.

## Step 13 Orchestration Record

* Added `backend/app/workflows/career_workflow.py` as a compiled, typed
  `StateGraph`, its package initializer, focused fake-agent tests in
  `backend/tests/test_career_workflow_unit.py`, and
  `backend/requirements.txt` declaring `langgraph>=0.6,<1`.
* The graph loads an existing profile by `user_id` without re-parsing it;
  optional raw profile text invokes the existing Profile Agent. It then runs
  career recommendations, selects the explicit canonical target or the
  top-ranked recommendation, runs the existing Skill-Gap Agent and Roadmap
  Agent, and passes those exact results to the Verification Agent.
* PASS ends as `VERIFIED`. Non-passing findings are routed to a responsible
  recommendation, skill-gap, or roadmap stage when an existing verifier check
  identifies one. Downstream stages are rerun after upstream regeneration.
  Findings without a responsible supported agent end `VERIFICATION_FAILED`.
  `max_revisions` (default 2) bounds retries; exhaustion ends as
  `REVISION_LIMIT_REACHED`. Agent/runtime errors and invalid inputs end as
  `ERROR` with structured stage/type/message details. No terminal path converts
  a non-passing or internally inconsistent verification result into success.
* Existing agent methods do not accept verifier feedback as a revision prompt;
  the graph reruns the owning stage using its current public interface instead
  of changing completed Steps 5–12. Profile extraction is skipped unless raw
  text is explicitly supplied. No DB schema, API, or provider changes were made.
* LangGraph 0.6.2 was already installed but had no dependency manifest in the
  workspace; the new backend requirements file declares only the added
  orchestration dependency. Existing application dependencies remain
  undocumented in a manifest.
* Tests run:
  * `python -m pytest tests\test_career_workflow_unit.py -q` — 23 passed;
    LangGraph emitted 20 `config_type` deprecation warnings from the installed
    0.6.2 package.
  * `python -m py_compile app\workflows\career_workflow.py app\workflows\__init__.py tests\test_career_workflow_unit.py` — passed.
  * `python -c "from langgraph.graph import StateGraph, START, END; import langgraph; print('LangGraph StateGraph import OK')"` — passed.
  * Step 8 `test_career_fit_service_unit.py` and
    `test_career_recommendation_agent_smoke.py` — passed.
  * Step 9 `test_skill_gap_service_unit.py` and
    `test_skill_gap_service_smoke.py` — passed.
  * Step 10 `test_skill_gap_agent_unit.py` and
    `test_skill_gap_agent_smoke.py` — passed; optional live LLM portion skipped.
  * Step 11 `test_learning_roadmap_agent_unit.py` and
    `test_learning_roadmap_agent_smoke.py` — passed.
  * Step 12 `python -m pytest tests\test_verification_agent_unit.py -q` — 11 passed.
  * Full local workflow with existing DB/KB and no live LLM call — `VERIFIED`,
    41 verification checks; temporary integration user deleted.
* No live Gemini call was made. The pending next stage is Step 14, API
  integration; it was not started.

## Step 13.1 PII Redaction Record

* Added `backend/app/services/pii_redaction_service.py` with reusable text and
  structured-value redaction. It replaces labeled names, email addresses,
  common phone formats, labeled addresses and street-address lines, labeled
  NIK/KTP/NPWP/passport identifiers, and standalone 16-digit identifiers with
  typed placeholders. Detection metadata contains only entity types/counts;
  matched values are not returned.
* `ProfileAgent.run()` redacts input before prompt construction and recursively
  redacts every string in the LLM extraction before exposing it or persisting
  the existing allowlisted education, experience, project, certification,
  skill, and evidence fields. Unrecognized extraction fields are not written
  through those existing persistence calls.
* `CareerWorkflow` keeps only redacted profile text transiently inside graph
  execution and removes it from the returned state. Errors from profile,
  downstream stages, or graph execution use generic messages whenever a
  profile was submitted, so exceptions cannot echo submitted profile content.
  No logging statements, LLM interface, provider configuration, database
  schema, file parser, or API endpoint was added or changed.
* Tests added: `backend/tests/test_pii_redaction_service.py` and
  `backend/tests/test_profile_privacy_boundary.py`.
* Tests run:
  * `python -m pytest tests\test_pii_redaction_service.py tests\test_profile_privacy_boundary.py tests\test_career_workflow_unit.py -q`
    — 34 passed; 23 LangGraph `config_type` deprecation warnings.
  * `python -m py_compile app\services\pii_redaction_service.py app\agents\profile_agent.py app\workflows\career_workflow.py tests\test_pii_redaction_service.py tests\test_profile_privacy_boundary.py`
    — passed.
  * `python tests\test_profile_agent_smoke.py` — passed; the existing smoke
    script created test users 70 and 71 and reports that they remain in the
    local database.
* No live/paid LLM call or dependency installation was performed. Redaction
  can miss unlabeled names/addresses, unusual phone formats, obfuscated
  identifiers, and PII embedded in unstructured text; long numeric strings
  beginning with `0` or `+` can be false positives. Existing account
  `email`/`full_name` fields are unchanged. CV parsing and Step 14 API
  integration remain pending.

## Step 13.2 CV Text Extraction Record

* Added `backend/app/services/cv_text_extraction_service.py`. Its reusable
  `CVTextExtractor.extract(file_bytes, filename)` interface validates extension
  and file signature/container, then returns extracted text and safe metadata
  (format, byte size, page count when applicable, and character count). It
  operates in memory only; no upload file or extracted text is persisted,
  logged, or sent to an LLM.
* Supports selectable-text PDF, DOCX text in body paragraphs/tables and
  headers/footers, and TXT decoded as UTF-8 (including BOM) or BOM-marked
  UTF-16. PDFs without meaningful selectable text produce an actionable
  scanned/image-only unsupported error; OCR is not implemented. Password-
  protected PDFs and macro-enabled Word files are rejected.
* Default limits are 10 MiB per input, 20 PDF pages, and 50 MiB expanded DOCX
  contents. File size, PDF page count, and DOCX expanded-content limits can be
  configured in `CVTextExtractor`. Safe errors do not include document content
  or the supplied filename.
* `backend/requirements.txt` now declares `PyMuPDF>=1.24,<2` and
  `python-docx>=1.1,<2`. PyMuPDF 1.26.7 and python-docx 1.2.0 were already
  installed in the environment, so no package installation was performed.
  TXT decoding and DOCX container checks also use the Python standard library.
* Added synthetic tests in `backend/tests/test_cv_text_extraction_service.py`.
  Tests run:
  * `python -m pytest tests\test_cv_text_extraction_service.py tests\test_pii_redaction_service.py tests\test_profile_privacy_boundary.py tests\test_career_workflow_unit.py -q`
    — 54 passed; 23 LangGraph `config_type` deprecation warnings.
  * `python -m py_compile app\services\cv_text_extraction_service.py tests\test_cv_text_extraction_service.py`
    — passed.
  * `python tests\test_profile_agent_smoke.py` — passed; the existing smoke
    script created test users 73 and 74 and reports that they remain in the
    local database.
* Extraction returns raw document text as required, but keeps it only in its
  return value. The future caller must invoke the existing `redact_pii()` on
  that text before passing it to `ProfileAgent` or `CareerWorkflow`. That
  upload-to-workflow connection is intentionally not implemented in this
  step. Redaction remains best-effort; text embedded in images, unusual
  encodings, PDF structures unsupported by PyMuPDF, and malicious resource-
  intensive documents remain limitations. OCR and Step 14 API integration
  are pending.

## Step 14 FastAPI Integration Record
* Added `app/main.py`, `app/api/{errors,uploads,responses,dependencies}.py`, `app/api/routes/{health,analysis}.py`, `app/core/config.py`, `app/schemas/api.py`, `tests/test_api_analysis.py`. `requirements.txt` += fastapi, python-multipart, uvicorn, httpx.
* Endpoints: `GET /health`; `POST /analysis/cv` (multipart `user_id`, `file`, optional `target_career_id`); `POST /analysis/profile` (JSON). Order for CV: bounded read → `CVTextExtractor` → `redact_pii` → `CareerWorkflow` (Profile Agent receives only redacted text).
* Verification failure is HTTP 200 with `verified: false` and `final_status` `VERIFICATION_FAILED` or `REVISION_LIMIT_REACHED`; only `ERROR` returns HTTP 500. Responses omit `llm_error` detail and workflow exception messages.
* No schema, agent, or LLM-provider changes.
* Tests run: `python -m pytest tests\test_api_analysis.py -q` — 22 passed (23 LangGraph and 1 httpx deprecation warnings). Regression scripts for Steps 7–11 passed (Profile Agent smoke left test users 77 and 78).
* Limitations at initial API implementation: **no authentication, authorization, or ownership checks** (any caller can analyze or write to any `user_id`); no rate limiting or CORS; Starlette spools the multipart body before the size check, so a proxy-level limit is required; repeated-upload persistence had not yet been tested; synchronous, slow requests; no live Gemini integration test; three DB smoke tests not rerun; the scoring-weight filename mismatch and database credential risks were reported at that checkpoint.

## Step 14.1 Security and Configuration Hardening Record
* **DB config:** `core/db.py` kini membangun koneksi hanya dari `CAREER_DB_URL` atau `CAREER_DB_PASSWORD` (+ opsional `CAREER_DB_HOST/PORT/NAME/USER`), dengan engine lazy. Konfigurasi hilang → `DatabaseConfigurationError` (API: 503 `database_not_configured`). `scripts/import_kb.py` memakai `get_engine()`. Ditambahkan `backend/.env.example`.
* **Bobot skor:** `config/scoring_weight.yaml` diganti nama menjadi `scoring_weights.yaml` agar dimuat `load_scoring_weights()`. `PyYAML` dideklarasikan.
* **Batas request:** `app/api/boundary.py` (ASGI murni) menghitung byte body aktual; `/analysis/cv` dibatasi file limit + overhead, JSON dibatasi kecil. `Content-Length` bukan sumber kepercayaan.
* **Idempotensi profil:** penulisan pendidikan, pengalaman, proyek, sertifikasi, dan evidence berupa insert-if-absent pada kunci alami ternormalisasi, diserialisasi per user dengan advisory lock. Tanpa perubahan skema; best-effort.
* **Akses:** `/analysis/*` fail-closed kecuali `CAREER_API_ACKNOWLEDGE_NO_AUTH=true`, dan hanya untuk klien loopback kecuali `CAREER_API_ALLOW_REMOTE_CLIENTS=true`. **Ini bukan autentikasi.**
* **Status HTTP:** verifikasi FAIL/REVISE tetap HTTP 200 dengan `verified:false`; input salah 4xx; kegagalan internal 5xx (dikunci oleh tes).
* **Tes (dijalankan lokal oleh peneliti):**
* `test_db_config`, `test_scoring_weights_config`, `test_api_boundary`, `test_api_analysis`, `test_profile_idempotency` → **72 passed**.
  * Regresi: CV extraction, PII, privacy boundary, workflow, verification → **65 passed**.
  * Regresi skrip: career fit, skill gap (unit, smoke, agent), roadmap, user service smoke, profile agent smoke → lulus.
* **Risiko terbuka:** tanpa autentikasi/otorisasi/kepemilikan (IDOR), tanpa rate limiting; Starlette tetap men-spool body di bawah batas; idempotensi tidak menjamin unik (dua stint dengan perusahaan+jabatan sama bergabung; deskripsi evidence berbeda antar-eksekusi LLM bisa menambah baris); upsert `create_user_skill` bisa menimpa `proficiency`/`skill_id` saat upload ulang; `ProfileAgentResult.evidence_persisted` kini berarti "diproses"; loader bobot masih jatuh diam-diam ke default jika YAML rusak; `import_kb.py` tidak idempoten; manifest dependensi belum lengkap.


## Step 14.2 Runtime Integration Test Record

* Added `backend/tests/test_api_runtime_integration.py`. The suite is explicitly
  enabled with `CAREER_RUN_RUNTIME_DB_TESTS=1`, refuses non-loopback database
  hosts and requires the local `career_intelligence` database with all 10
  canonical careers. No separate test database or shared transaction fixture
  exists; each test creates a uniquely named synthetic user and deletes only
  that exact user ID. Existing foreign keys cascade its dependent rows.
* Using the actual FastAPI app/TestClient, real workflow/agents/services, local
  PostgreSQL and the local Knowledge Base, it exercises successful
  `/analysis/profile` and `/analysis/cv` requests; persisted-claim PII
  redaction; fake-LLM prompt privacy; malformed/oversized upload rejection;
  `/health`; missing user/career handling on both analysis routes; verification
  failure and revision exhaustion; and repeated CV requests. Repeat submission
  retained one row per expected category and preserved existing
  education/experience/project fields when fake extraction returned changed
  descriptions.
* Database configuration and connectivity failures are tested with injected
  exceptions rather than by taking the local database offline. These cases
  verify sanitized HTTP errors and logs. CV text, persisted claims, API
  responses, fake LLM prompts, and captured logs use only synthetic test
  values; no live LLM calls occur.
* Tests run from `backend`:
  * `$env:CAREER_RUN_RUNTIME_DB_TESTS='1'; python -m pytest tests\test_api_runtime_integration.py tests\test_profile_idempotency.py -q`
    — **18 passed, 10 warnings** (one Starlette/httpx deprecation and nine
    LangGraph `config_type` deprecations). The integration routes and
    idempotency checks exercised local PostgreSQL; the database-failure cases
    used mocks.
  * `$env:CAREER_RUN_RUNTIME_DB_TESTS='1'; python -m pytest tests\test_api_runtime_integration.py tests\test_api_analysis.py tests\test_profile_idempotency.py tests\test_skill_gap_privacy.py tests\test_career_workflow_unit.py tests\test_profile_privacy_boundary.py tests\test_verification_agent_unit.py -q`
    — **86 passed, 64 warnings** (one Starlette/httpx deprecation and 63
    LangGraph `config_type` deprecations).
  * `python -m py_compile tests\test_api_runtime_integration.py` — passed.
  * `git diff --check` — passed.
* Post-test cleanup check queried counts only: **zero** users in the synthetic
  integration namespace and **zero** related profile rows remained. The local
  database and KB connection were available; no credentials or connection
  details were printed.
* Scope limitation: TestClient exercised the ASGI application in-process, not a
  separately running Uvicorn server. Live Gemini/provider behavior was not
  tested. Repeat-upload tests verified unchanged education, experience, and
  project fields; `create_user_skill` still updates proficiency/normalization
  fields for a duplicate claim if later extraction returns different values,
  so that remains a profile-update risk.

## Step 14.3 Existing-Profile Privacy Hardening Record

* Added `backend/app/services/profile_privacy_service.py` to create
  privacy-safe copies of user-derived skill-gap claims, proficiency strings,
  narratives, recommendation reasoning, roadmap summaries, and verification
  findings. Canonical occupational fields, IDs, categories, evidence metadata,
  scores, and the source Step 9 result are preserved.
* Files changed: `backend/app/services/profile_privacy_service.py`,
  `backend/app/agents/skill_gap_agent.py`,
  `backend/app/agents/verification_agent.py`,
  `backend/app/workflows/career_workflow.py`, `backend/app/api/responses.py`,
  `backend/tests/test_skill_gap_privacy.py`,
  `backend/tests/test_api_analysis.py`,
  `backend/tests/test_verification_agent_unit.py`, and this state record.
* `SkillGapAgent` now redacts persisted claim/proficiency text before prompt
  construction and redacts narrative/error text before returning it. Its
  embedded `SkillGapResult` remains the original unchanged Step 9 object.
* `CareerWorkflow` passes sanitized copies to the Verification Agent.
  Verification compares user-claim text only after applying the same PII
  redactor to the expected deterministic result; deterministic IDs,
  classifications, evidence fields, and scores are still compared. The
  semantic-review prompt also sanitizes narrative text if the Verification
  Agent is called directly.
* API response construction sanitizes user-derived claim/proficiency fields and
  narrative/error text without mutating workflow outputs. No database schema,
  provider, API contract, or Step 9 calculation was changed.
* Synthetic regression coverage verifies Skill-Gap and semantic-verification
  LLM prompts, verifier inputs, API responses, captured logs, and preservation
  of Step 9 classifications/source data.
* Tests run:
  * `python -m pytest tests\test_skill_gap_privacy.py tests\test_api_analysis.py tests\test_career_workflow_unit.py tests\test_profile_privacy_boundary.py tests\test_verification_agent_unit.py -q`
    — **68 passed**, 55 existing framework deprecation warnings.
  * `python -m py_compile app\services\profile_privacy_service.py app\agents\skill_gap_agent.py app\agents\verification_agent.py app\workflows\career_workflow.py app\api\responses.py tests\test_skill_gap_privacy.py tests\test_api_analysis.py tests\test_verification_agent_unit.py`
    — passed.
  * `python tests\test_skill_gap_agent_unit.py` — passed.
* No live/paid LLM calls or real personal data were used. The redactor remains
  best-effort and can miss PII outside its supported patterns. Raw persisted
  profile values and the authoritative Step 9 object remain unchanged in
  storage/workflow state; other unreviewed consumers of that data must apply
  the same privacy boundary.

## Step 14.4 Insert-Only Skill Ingestion

* `user_repository.create_user_skill()` now uses `ON CONFLICT
  (user_id, claimed_skill) DO NOTHING`, then fetches and returns the existing
  row when a claim is already present. Repeated ingestion preserves the
  original row ID, `skill_id`, `normalized_skill`, and `proficiency`, including
  when a later extraction proposes different values or `NULL`. New claims are
  inserted normally. The service/agent return contract and database schema are
  unchanged.
* Added synthetic database regressions for identical claims, changed
  proficiency, changed canonical mapping/normalized value, incoming NULLs, and
  insertion of new claims. Strengthened the runtime CV repeat-submission test
  to assert that changed extracted proficiency does not overwrite the stored
  value.
* Files changed: `backend/app/repositories/user_repository.py`,
  `backend/tests/test_profile_idempotency.py`,
  `backend/tests/test_api_runtime_integration.py`, and this state record.
* Tests run from `backend` with the opt-in loopback PostgreSQL integration
  suite and local Knowledge Base:
  * `$env:CAREER_RUN_RUNTIME_DB_TESTS='1'; python -m pytest tests\test_profile_idempotency.py tests\test_api_runtime_integration.py -q`
    — **23 passed, 10 warnings** (one Starlette/httpx deprecation and nine
    LangGraph `config_type` deprecations).
  * `$env:CAREER_RUN_RUNTIME_DB_TESTS='1'; python -m pytest tests\test_api_runtime_integration.py tests\test_api_analysis.py tests\test_profile_idempotency.py tests\test_skill_gap_privacy.py tests\test_career_workflow_unit.py tests\test_profile_privacy_boundary.py tests\test_verification_agent_unit.py -q`
    — **91 passed, 64 warnings** (one Starlette/httpx deprecation and 63
    LangGraph `config_type` deprecations).
  * `python -m tests.test_career_fit_service_unit` — passed.
  * `python -m tests.test_skill_gap_service_unit` — passed.
  * `python -m tests.test_skill_gap_agent_unit` — passed.
* Database-backed tests used uniquely created synthetic users with cleanup of
  only those exact IDs; no schema or existing user data was changed. No live or
  paid LLM calls were made.
* Explicit user-directed skill editing remains future work. Until such a path
  is implemented, re-ingesting a claim is insert-only and cannot update the
  stored proficiency or canonical mapping. Canonicalization differences in
  `claimed_skill` text can still produce distinct claims because the existing
  unique key is intentionally unchanged.

## Step 15 Frontend Record

* Implemented a React 18 / Vite / TypeScript frontend under `frontend/` on top
  of the existing FastAPI API. Files: `src/App.tsx`, `src/pages.tsx`,
  `src/components.tsx`, `src/services/api.ts`, `src/types/api.ts`,
  `src/main.tsx`, `src/styles.css`, plus `src/services/api.test.ts` and
  `src/components.test.tsx`.
* Eight views: Home, User Profile, Skills & Evidence, Career Recommendations,
  Skill Gap, Learning Roadmap, Evidence / Sources, and Analysis Details. Home
  supports a backend health check, user creation/selection, stored-profile
  analysis, an optional canonical target career ID, and CV upload
  (PDF/DOCX/TXT). Analysis results are held in browser memory only; no
  frontend persistence was added.
* The API client uses the `/api` prefix; the Vite dev proxy rewrites it to
  `http://127.0.0.1:8000`, preserving the backend loopback boundary. Network
  failures and HTTP error bodies are exposed as distinct `ApiRequestError`
  kinds; quota and invalid-model errors are mapped to readable messages while
  raw stage identifiers are not shown to the user.
* The UI renders fields returned by the API. It explicitly marks unavailable
  data (stored profile details, evidence descriptions/URLs, provenance
  records, analysis ID/history/timestamps/model version) instead of inventing
  values. It displays deterministic recommendations, all four skill-gap
  categories, roadmap items, verification checks, and scoring weights.
* Tests run from `frontend` on 2026-10-26:
  * `npm run typecheck` — passed.
  * `npm test` — **2 files, 10 tests passed** (`api.test.ts` 8,
    `components.test.tsx` 2).
* Current coverage is API-contract and component-rendering only. No browser or
  end-to-end test ran against a live backend, no live LLM was used, and
  `npm run build` was not re-run during this reconciliation. The historical
  2026-10-18 record (1 file, 7 tests, build passed) predates the current
  2-file suite.
* Commits: `32f82da` (initial frontend) and `3d563c6` (Step 15 implementation).

## Step 16 Inspection and Career-Fit Verification Record

Status: **COMPLETE** (2026-10-27). The guarded isolated-database run produced
`619d709...` after the X2 fix; all 11 cross-stage checks (including X2) and
H1–H9 pass, the artifact contract reports zero violations, and the work is
committed.

### One artifact path and runtime metadata

* Connected the synthetic manual-validation runner to the existing `Recorder`,
  actual agent proxies, LangGraph node-update observer, and `build_artifact()`
  path. It now persists one inspection schema rather than the runner's prior
  competing trace schema. The original Step 16 implementation did not execute
  the runner; a later manual run produced the artifact described below.
* Artifacts record actual runtime client/model identity, installed SDK package
  version, per-call prompt identifiers and hashes, per-call token limits, Git
  revision, effective workflow revision cap/count, node and agent execution
  order, verification checks, revision targets and safe changed output fields,
  scoring weights, and final status. KB version is explicitly unavailable
  because no KB version is exposed. FakeLLM runs are labeled as test doubles;
  Gemini temperature and other unpinned settings are identified as SDK defaults
  with effective values unavailable.
* Trace privacy was tightened: exception messages, prompt/response text,
  extracted profile strings, user claims, narratives, and verifier free text
  are not serialized. Text-derived values use hashes/lengths; DB writes record
  field names/types only; workflow errors retain only safe stage/type and
  numeric or allowlisted status metadata. Agent start/duration is recorded;
  graph-only node start times are unavailable because LangGraph's observer
  exposes completed updates.
* Added an independent two-candidate career-fit numerical test. The current
  formula uses per-requirement weight `base_class_weight × KB_confidence` and
  contribution based on linked/claim-only/missing status, with a capped
  modifier for any reported proficiency; the score is clamped weighted
  contribution divided by total requirement weight, or zero for an empty
  denominator. Recommendations and Step 9 expose the score rounded to four
  decimals. Step 9 keeps no priority/rank/severity logic; its fit score still
  uses the shared Step 8 calculator. In the synthetic fixture, independent
  scores are `CAREER_A=1.7/2.625=0.647619...` (reported `0.6476`) and
  `CAREER_B=1.2/1.7=0.705882...` (reported `0.7059`); observed differences are
  bounded by `0.00005`, the four-decimal rounding tolerance. Additional edge
  tests cover linked/claimed-only proficiency, non-informative proficiency,
  case-insensitive CORE labels, duplicate requirements, unknown evidence
  status, and non-default weights.
* Committed inspection/Step 16-related files (some landed in `3d563c6`, others
  in `e9f09ee`): `backend/app/inspection/recorder.py`,
  `backend/app/inspection/artifact.py`, `backend/scripts/manual_validation.py`,
  `backend/tests/test_inspection_core.py`,
  `backend/tests/test_inspection_serialization.py`,
  `backend/tests/test_inspection_integration.py`,
  `backend/tests/test_manual_validation_workflow.py`,
  `backend/tests/test_career_fit_independent_verification.py`,
  `backend/tests/test_career_fit_edge_cases.py`, and this state record.
  Follow-up files are listed under X2 hardening below.

### X2 profile-view hardening (committed in ebf83fd)

* X2 previously compared every `get_user_full_profile` read. A read taken
  before the Profile Agent persisted the CV (for example the API's
  pre-workflow user check) could observe an empty profile and produce a false
  FAIL.
* `c_profile_views()` now derives a persistence cutoff from the latest Profile
  Agent run's own DB writes (or that run's sequence if it wrote nothing),
  excludes reads at or before the cutoff, and reports them under
  `compared.ignored_pre_persistence_reads`.
* X2 now requires at least two distinct workflow agents among the comparable
  reads. Repeated reads by the same agent do not satisfy the threshold; the
  post-run DB snapshot is a reference only and never counts as an agent read.
  Insufficient evidence returns `UNAVAILABLE`, not PASS or FAIL.
* Changed files in the working tree: `backend/app/inspection/artifact.py`,
  `backend/tests/test_inspection_profile_views.py` (new), and
  `backend/tests/test_inspection_integration.py` (real-Recorder precheck
  regression). The workflow's actual profile reads are in
  `career_recommendation_agent.py`, `skill_gap_service.py`, and
  `verification_agent.py`; the API pre-check is recorded under `workflow`.
* The existing-profile path (no Profile Agent run) keeps all reads comparable,
  but the `workflow` stage still does not count toward the two-agent threshold.

### Artifact evidence inspected (metadata only)

* Five files exist under `backend/artifacts/manual_validation/`. Four legacy
  311102-byte artifacts (2026-10-20/22) use the pre-0.3/legacy trace layout,
  record `database_name: career_intelligence`, and report all 11 cross-stage
  checks PASS with `VERIFIED`. They predate the coherent
  `manual_validation/0.3` schema and are not evidence for the current path.
* `facb7088776846358de47142954f589a.json` (266543 bytes,
  `schema_version: manual_validation/0.3`, started 2026-10-25T11:03:38Z, Git
  `e9f09ee`, FakeLLM test double, `google-genai` 2.31.0, 14 calls, 0 failures)
  is the latest artifact. The workflow final status was `VERIFIED`, but the
  harness cross-stage summary was **10 PASS / 1 FAIL**: X2 failed with
  "profile signature differs between reads"; reads were recorded for
  `workflow` 1, `career_recommendation` 1, `skill_gap` 1, `verification` 1,
  and `post_run` 1. This is the failure pattern the X2 cutoff fix addresses.
* The latest artifact predates the X2 fix and the runner safety guard. It does
  not record the database name; the runner at its recorded commit `e9f09ee`
  required `current_database() == "career_intelligence"`, so it did not
  exercise the current `career_intelligence_e2e_test` guard.
* Re-validated on 2026-10-27 with `scripts/check_artifact.py`: the latest
  artifact now returns **6 violations**, because the contract has since added
  the isolated-database and provenance fields. They are the three missing
  `run_metadata` fields (`database`, `git_dirty`, `git_diff_sha256`), the
  matching type checks (`database` must be an object; `git_dirty` must be
  boolean/`unavailable`), and "a cross-stage check reported FAIL" (X2). The
  artifact therefore fails the current contract for evidence-format reasons as
  well as for the X2 result; it is not a post-fix artifact.
* No artifact has been generated after the X2 fix, and no artifact records use
  of the guarded isolated database. The artifact was not regenerated during
  this reconciliation.

### Preflight audit for the isolated run (2026-10-26)

Static audit only: the runner was not executed, no database was contacted, and
no tests were re-run for this audit.

* The guard and the workflow services share the single cached engine from
  `app.core.db.get_engine()` (the `_LazyEngine` proxy), and no other
  `create_engine` call exists. The database checked by
  `_validate_isolated_db_safety()` is therefore the database the workflow uses.
* Guard order is fail-closed before mutation: explicit opt-in, `engine.url.host`,
  `engine.url.database`, then `SELECT current_database()`. The name check runs
  before the guard opens a connection, and every check runs before the
  synthetic user is created.
* `backend/.env` currently names the production database
  (`CAREER_DB_NAME=career_intelligence`) while the e2e opt-in is already set. A
  bare invocation therefore stops at the `engine.url.database` check without
  connecting to or modifying either database. The run must explicitly override
  `CAREER_DB_NAME` and must not set `CAREER_DB_URL`.
* The guard does not check the port. Both local databases are reached at
  `localhost:5433`, so the database-name check, not the port, is the
  distinguishing safety boundary. The effective port is now recorded but not
  used as a guard.
* Isolated-database readiness (schema plus exactly ten careers) cannot be
  verified offline. The runner checks `career_count == 10` before any mutation,
  so an unprepared database fails safely instead of producing evidence.

### Preflight fixes implemented (2026-10-26)

* **Database identity in the artifact.** `_validate_isolated_db_safety()` now
  returns, and the runner records, `name`, `host`, `port`, and the
  server-confirmed `server_current_database` under `run_metadata.database`.
  No user name, password, or connection URL is stored. `validate_artifact()`
  requires the exact e2e name, a loopback host, a valid port, matching
  URL/server-confirmed names, and rejects credential-like extra fields.
* **Truthful provenance.** `_git_provenance()` records the base `git_commit`,
  `git_dirty`, and `git_diff_sha256` (SHA-256 over the binary diff against HEAD
  plus each untracked, non-ignored file's path and content digest). The
  contract requires a 64-char digest when the tree is dirty and forbids one
  when clean. Only digests are stored, never file contents or paths.
* **Contract in the verdict.** The runner calls
  `app.inspection.contract.validate_artifact()` through `_final_verdict()`;
  contract violations, cross-stage FAIL/ERROR, failed independent checks, or a
  harness error now all force a nonzero exit. Violation messages contain paths
  and rules only.
* **Full synthetic-user cleanup.** `_cleanup_synthetic_user()` deletes
  `user_skill_evidence` first, then `user_skills`, `user_preferences`,
  `user_education`, `user_experience`, `user_projects`,
  `user_certifications`, `user_profiles`, and finally `users`, all by the
  exact user id and in one transaction. It then re-counts every table and
  fails H9 unless all remainders are zero; per-table deleted/remaining counts
  are recorded in H9. Cleanup no longer depends on undocumented cascade
  behaviour. The actual e2e schema and cascade have not been exercised.
* The fail-closed guard is unchanged in order and remains the only database
  gate. No production database was contacted and no runner or DB-backed test
  was executed.
* Older `manual_validation/0.3` artifacts lack `database`, `git_dirty`, and
  `git_diff_sha256`; `validate_artifact()` now rejects them. The schema version
  was not bumped because the fields are additive and no post-fix artifact
  exists yet.
* Offline focused suite: **126 passed, 1 warning** (10 files; command under
  Tests and checks). `py_compile` passed; `git diff --check` passed except the
  pre-existing LF/CRLF notice for `scripts/import_kb.py`.
* At the time of this audit: no post-fix artifact from the guarded isolated
  database existed; cleanup SQL and table names were validated only with mocks;
  isolated-DB readiness and actual FK behaviour were unverified; and the
  changes were uncommitted, so a run would have recorded a dirty digest. These
  were resolved on 2026-10-27 (see the final acceptance audit).
* Step 16 remained PARTIAL at the time of this audit.

### Final readiness audit (2026-10-26)

Static/offline audit only: the runner was not executed, no database was
contacted, and no DB-backed test, KB import, or live LLM/API call was made.

* **Schema/FK coverage is not verifiable offline.** The repository tracks no
  DDL, migrations, ORM models, or `CREATE TABLE` statements. `user_repository.py`
  is the only user-domain write path: it writes `users`, `user_profiles`,
  `user_education`, `user_experience`, `user_projects`,
  `user_certifications`, `user_skills`, and `user_skill_evidence`;
  `user_preferences` is read-only. `_cleanup_synthetic_user()` covers all nine
  user tables and deletes evidence before skills before the user row. The
  analysis tables named in MASTER_SPEC are not written anywhere in
  `backend/app`. The real FK graph, cascade rules, triggers, and any additional
  table referencing `users` remain **unverified** until the read-only
  `information_schema` inventory is approved and run.
* **X2 scope and completion gate.** `c_profile_views()` compares only the
  skill-level signature (skill id, evidence status, proficiency, evidence
  count), not education/experience/projects/certifications. The artifact
  contract and `_final_verdict()` treat `UNAVAILABLE` as non-failing, so
  Step 16 completion must require X2 = `PASS`, not merely the absence of FAIL.
* **Provenance gate.** A dirty tree with a valid reproducible digest satisfies
  the artifact contract, but Step 16 evidence should come from a committed
  Step 16 tree with `git_dirty = false` so `git_commit` identifies exactly what
  produced the artifact.
* Re-ran the 10-file offline suite during this audit: **126 passed, 1 warning**.
* Step 16 remained PARTIAL at the time of that audit; it was closed on
  2026-10-27 (see the final acceptance audit below).

### Tests and checks

* Preflight-fix re-run on 2026-10-26 from `backend` (offline files only; no
  database, runner, KB import, or live model):
  * `.\.venv\Scripts\python.exe -m pytest tests\test_manual_validation_gate.py tests\test_artifact_contract.py tests\test_inspection_integration.py tests\test_inspection_core.py tests\test_inspection_profile_views.py tests\test_inspection_serialization.py tests\test_manual_validation_workflow.py tests\test_career_fit_independent_verification.py tests\test_career_fit_edge_cases.py tests\test_career_workflow_unit.py -q -p no:cacheprovider`
    — **126 passed, 1 warning** (LangChain pending-deprecation).
  * `.\.venv\Scripts\python.exe -m py_compile app\inspection\artifact.py app\inspection\contract.py scripts\manual_validation.py tests\test_manual_validation_gate.py tests\test_artifact_contract.py tests\test_inspection_integration.py`
    — passed.
  * `git diff --check` — passed (pre-existing LF/CRLF notice for
    `backend/scripts/import_kb.py`).
* Prior reconciliation run on 2026-10-26: the same 10 files gave **117 passed,
  1 warning** before the preflight fixes and tests were added.
* `upload/cv2.pdf` exists at the repository root (217740 bytes) but was not
  read, parsed, or used; the executed tests use synthetic fixtures.
* Previously recorded but **not re-executed during this reconciliation**:
  focused inspection/workflow/scoring tests (51 passed), broader offline
  regressions (187 passed, 10 deselected, 1 warning), and the career-fit,
  skill-gap, and skill-gap-agent unit scripts. Treat those as prior evidence.
* The in-memory integration/contract tests exercise real agents, the real
  workflow, the real recorder/artifact builder, and a scripted LLM, but replace
  PostgreSQL and the KB with in-memory stand-ins. They do not establish a real
  database run or live-model behavior.

### Final acceptance audit (2026-10-27)

Read-only audit of the guarded run's artifact. No database connection, SQL,
KB import, live LLM call, or rerun was made; the artifact was validated with
`scripts/check_artifact.py`.

* Latest artifact: `backend/artifacts/manual_validation/619d7091a5674dbe92311630a93dc112.json`
  (267630 bytes, SHA-256 `F25992...F5B0`), schema `manual_validation/0.3`,
  started 2026-10-27T05:04:02Z, duration 3634.7 ms, FakeLLM test double,
  14 calls / 0 failures.
* Contract: `check_artifact.py` → **`CONTRACT OK`**, exit 0, zero violations.
* Cross-stage: **11/11 PASS**, including **X2 PASS** with
  `persistence_cutoff_seq = 11`, `ignored_pre_persistence_reads =
  [{seq: 1, stage: "workflow"}]`, and compared reads for
  career_recommendation, skill_gap, verification, and post_run.
* Independent: **H1–H9 PASS**. H9 records deleted rows (evidence 1, skills 3,
  education 1, projects 1, users 1; others 0) and **remaining = 0 in all nine
  user tables**.
* Workflow: `final_status = VERIFIED`, `verified = true`, revision_count 0,
  `errors = []`, `instrumentation_warnings = []`, `harness_error = []`.
* Isolated DB: `{name: career_intelligence_e2e_test, host: localhost,
  port: 5433, server_current_database: career_intelligence_e2e_test}`.
* KB: before = after = 10 careers / 87 skills / 155 career_skills /
  8 occupations; `kb_unchanged = true`. `kb_version` is still explicitly
  unavailable.
* Provenance: `git_commit = 1921d30` (still HEAD), `git_dirty = true`,
  `git_diff_sha256 = df01dc...`. The run began at 13:04 +08:00; `1921d30` was
  created at 13:02:51 and `ebf83fd` (all Step 16 code) at 12:53:15.
  `git diff ebf83fd..HEAD -- backend` is empty and no Step 16 file has a
  post-run modification time, so the code under test is the committed HEAD.
  The dirty overlay was non-code files (`.gitignore` ignore-rule edit at 12:51
  plus task-note markdowns). The recorded digest cannot be recomputed today
  because `opencode_instruction.md` was edited at 13:10, after the run.
* The artifact does not persist the runner's literal exit code. Recomputing
  `_final_verdict()` from its inputs (empty harness error, H1–H9 PASS, no
  cross-stage FAIL/ERROR, zero contract violations) yields PASS.
* No static FK/DDL inventory exists in the repository. H9 proves runtime
  cleanup for the nine tables the user domain writes; tables never written are
  not exercised.

### Remaining limitations and decision

* The isolated-DB guard, DB identity recording, child-row cleanup, and
  contract are now proven against `career_intelligence_e2e_test` for the
  synthetic path, not only by mocks.
* The artifact's provenance is dirty (`git_dirty = true`) even though the code
  under test is committed at the recorded HEAD; see the final acceptance audit
  for the non-code overlay and the non-reproducible digest.
* The schema/FK graph and triggers are still not inventoried from files or a DB
  query. H9 proves zero remaining rows in the nine written user tables; it does
  not prove the absence of unrelated tables that reference `users` but were
  never written.
* No live LLM/provider call was made. FakeLLM establishes path and privacy
  behavior only; provider/model settings, SDK defaults, retry behavior, and
  real-model quality remain unverified. KB version is explicitly unavailable.
* **Decision: Step 16 is COMPLETE.** The formal criteria — post-fix artifact
  from the guarded isolated-DB path, 11/11 cross-stage PASS including X2,
  H1–H9 PASS, zero contract violations, and committed changes — are met. A
  literally clean-tree artifact would require one guarded rerun from clean
  HEAD; it is optional and not needed for functional or contract acceptance.

Do not mark pending work complete without inspecting the code and running the relevant tests.

## Step 16 MASTER_SPEC §19 Analysis Logging Record (2026-10-29)

### Existing implementation and gap found

The existing Step 16 inspection harness (`app/inspection/recorder.py` and
`scripts/manual_validation.py`) writes a manual-validation artifact, but it is
explicitly not used by normal API runs. Neither `/analysis/cv` nor
`/analysis/profile` wrote a `MASTER_SPEC` §19 record. No analysis-log table or
migration infrastructure exists, so this stage uses privacy-safe file
persistence instead of an unapproved schema change.

### Implemented behavior

* Both normal analysis endpoints write exactly one JSON record after the
  workflow returns, including workflow `ERROR` outcomes. Requests rejected
  before the workflow (validation, 404, unsupported/oversized upload, LLM
  unavailable) do not create an analysis log.
* Each record contains every §19 field: `analysis_id`, `timestamp`,
  `user_profile_id`, `model`, `model_version`, `prompt_version_identifier`,
  `kb_version`, `agents_executed`, `agent_outputs`, `verification_result`,
  `revision_count`, and `final_result`.
* `agents_executed` comes from the workflow node observer and counts revision
  attempts. The existing-profile path reuses persisted data, so the Profile
  Agent is correctly recorded as not executed there.
* `agent_outputs` stores the sanitized final structured outputs. The Profile
  Agent output is reduced to persistence counts and claim hashes; extracted
  profile fields and raw CV text are never stored.
* `workflow_trace.nodes` records the observed node order (including revision
  loops), so the trace, revision count, verification status, and final status
  can be cross-checked.
* `model_version` and `kb_version` are explicitly recorded as unavailable rather
  than invented. Prompt identifiers are SHA-256 hashes of the existing system
  prompt constants for the agents that executed.
* Records default to `backend/artifacts/analysis_logs/<analysis_id>.json`
  (`backend/artifacts` is already git-ignored) and can be redirected with
  `CAREER_ANALYSIS_LOG_DIR`. Writes are atomic.
* All strings pass the existing best-effort PII/secret redactor and length cap;
  workflow exception messages are omitted entirely. A logging failure is
  reported as a type-only warning and cannot change the analysis response.

### Files created or modified

* Created `backend/app/services/analysis_log_service.py`.
* Modified `backend/app/api/routes/analysis.py`.
* Modified `backend/tests/test_api_analysis.py` and
  `backend/tests/test_api_runtime_integration.py` to isolate logs in `tmp_path`.
* Created `backend/tests/test_analysis_logging.py`.
* Modified `backend/.env.example` to document `CAREER_ANALYSIS_LOG_DIR`.
* No database, schema, migration, Knowledge Base, or API response-contract
  changes were made.

### Tests executed (actual results)

* From `backend`:
  `.\.venv\Scripts\python.exe -m pytest tests\test_analysis_logging.py -q`
  → **7 passed, 1 warning**.
* Focused regressions:
  `.\.venv\Scripts\python.exe -m pytest tests\test_api_analysis.py tests\test_career_workflow_unit.py tests\test_artifact_contract.py tests\test_inspection_core.py tests\test_inspection_integration.py tests\test_inspection_profile_views.py tests\test_inspection_serialization.py tests\test_manual_validation_workflow.py tests\test_api_boundary.py -q`
  → **151 passed, 1 warning**.
* Full offline suite:
  `.\.venv\Scripts\python.exe -m pytest -q`
  → **279 passed, 9 skipped, 1 failed, 1 warning**. The single failure is
  `tests/test_api_users.py::test_creates_user_and_returns_only_user_id`, caused
  by pre-existing uncommitted work in `backend/app/api/routes/users.py` that now
  reads `user.email`/`user.full_name` while that test still mocks only
  `user_id`. This task did not modify that route or test.
* The default `backend/artifacts/analysis_logs` directory was not created by
  the test runs; isolation worked.
* Database-backed runtime tests were not run because
  `CAREER_RUN_RUNTIME_DB_TESTS=1` was not set. No live/paid LLM call was made.

### Remaining limitations

* `model_version` is unavailable because the active `GeminiClient` exposes only
  the model identifier. `kb_version` is unavailable because the Knowledge Base
  has no exposed version identifier.
* The file log is the current persistence layer; it does not add the
  `analysis_id`/logging tables mentioned in `MASTER_SPEC` §22/§23.
* The full-suite failure above is unrelated to this task but remains in the
  working tree until the frontend/user API work is completed.

### Re-verification and hardening (2026-10-29)

* Re-audited the existing implementation before changing it. The
  `analysis_log_service` was already wired into both normal endpoints by
  `7020a9f`; no duplicate logging path or parallel artifact writer was added.
  The manual-validation recorder remains separate and is not treated as the
  normal-API log.
* Added explicit prompt-version strings (`version: "sha256:<digest>"`) and a
  `catalog_version` to `prompt_version_identifier`, so the required prompt
  version is readable without persisting prompt text.
* Added `final_result.revision_limit` and `final_result.revision_target` so the
  recorded revision count can be interpreted against the effective workflow cap
  and responsible stage.
* Expanded coverage in `backend/tests/test_analysis_logging.py` for model/model
  version availability, explicit revision-limit and verification-failure
  outcomes, persisted-profile PII redaction, and logging-failure behavior on the
  `/analysis/profile` endpoint.
* Extended the opt-in database-backed runtime tests to assert that both normal
  endpoints write §19 records, that the records carry the real synthetic user
  ID/source/agent set, and that synthetic PII does not appear in them.
* Files changed on 2026-10-29:
  `backend/app/services/analysis_log_service.py`,
  `backend/tests/test_analysis_logging.py`, and
  `backend/tests/test_api_runtime_integration.py`, plus this state record.
* Exact results are recorded in the Current Checkpoint above. No database
  schema, Knowledge Base data, agent contract, LLM client, or API response
  contract was changed. The unrelated `/analysis/users` contract test remains
  failing; it was not modified because it is outside Step 16.

**Status: COMPLETE for `MASTER_SPEC` §19 normal-API logging.** No further Step
16 logging work is required. Step 17 metric implementation is recorded below.

## Step 17 Evaluation Framework Record (2026-10-30)

### Existing implementation and gap found

The repository already contained a documented evaluation design
(`docs/evaluation/EVALUATION_PROTOCOL.md`, `EXPERIMENT_SPEC.md`,
`DATASET_AND_ANNOTATION.md`, `REPRODUCIBILITY_SPEC.md`, `DECISIONS.md`), but no
executable metric calculation, no reference-label input contract, no report
serialization, and no evaluation tests. Step 16 supplies privacy-safe
`analysis_log/1.0` file records, not database tables; those records do not
contain the experimental configuration or runtime latency/token counts.

### Implemented behavior

* Added `backend/app/evaluation/schemas.py`: strict Pydantic contracts for
  predictions, references, metric values, per-profile results, and reports.
  Duplicate IDs, negative relevance, mismatched profile IDs, fault IDs outside
  the audited pool, and inconsistent metric status/value pairs are rejected.
* Added `backend/app/evaluation/metrics.py`: deterministic formulas for Hit@1,
  Hit@3, nDCG@3, MRR, macro/per-class skill-gap classification, gap-set
  precision/recall/F1, over-credit rate, unmatched-claim set recall,
  verification recall/precision/false-positive rate, traceability levels L1-L3,
  roadmap coverage/grounding/consistency, tie-at-cutoff, top-k overlap, and
  pairwise stability. Empty denominators return `None` rather than a fabricated
  zero.
* Added `backend/app/evaluation/evaluator.py`: per-case evaluation,
  profile-first aggregation, report-level repeated-run stability, explicit
  coverage (`n`, `skipped`), and JSON-serializable `evaluation/1.0` reports.
  Empty batches and mixed configurations are rejected.
* Added `backend/app/evaluation/adapters.py`: read-only projections from Step
  16 `analysis_log/1.0` records and real agent output objects. The configuration
  must be supplied explicitly; unavailable runtime metrics stay unset.
* Added `backend/app/evaluation/configurations.py`: exactly B0, B2, B3, and F,
  with descriptive flags and manifest-ID validation only. No runtime switching
  or ablation execution was added.
* Preserved the four skill-gap categories. `unmatched_user_claims` remains a
  claim-level set and is never converted into a required-skill status.
* No agent, deterministic engine, Knowledge Base, API contract, LLM client,
  workflow, frontend, or Step 16 logging semantic was changed.

### Files created or modified

Created:

* `backend/app/evaluation/__init__.py`
* `backend/app/evaluation/schemas.py`
* `backend/app/evaluation/metrics.py`
* `backend/app/evaluation/evaluator.py`
* `backend/app/evaluation/adapters.py`
* `backend/app/evaluation/configurations.py`
* `backend/tests/test_evaluation_metrics.py`
* `backend/tests/test_evaluation_framework.py`
* `docs/evaluation/METRICS_IMPLEMENTATION.md`

Modified documentation:

* `docs/evaluation/EVALUATION_PROTOCOL.md` - step boundary and metric
  implementation note; research design unchanged.
* `docs/evaluation/EXPERIMENT_SPEC.md` - execution boundary now separates the
  Step 17 metric layer from the Step 18 runner.
* `docs/evaluation/DATASET_AND_ANNOTATION.md` - implemented contract status.
* `docs/evaluation/DECISIONS.md` - completion checklist and Step 16 log
  limitation recorded.
* `docs/evaluation/REPRODUCIBILITY_SPEC.md` - status wording only.
* `docs/evaluation/evaluation.md` - archived-draft pointer updated; content
  retained as historical context.
* `docs/PROJECT_STATE.md` - this record and checkpoint update.

### Tests executed (actual results)

From `backend/`:

```text
.\.venv\Scripts\python.exe -m pytest tests\test_evaluation_metrics.py tests\test_evaluation_framework.py -q
```

Result: **66 passed**.

```text
.\.venv\Scripts\python.exe -m py_compile app\evaluation\schemas.py app\evaluation\configurations.py app\evaluation\metrics.py app\evaluation\evaluator.py app\evaluation\adapters.py app\evaluation\__init__.py
```

Result: **py_compile OK**.

```text
.\.venv\Scripts\python.exe -m pytest -q
```

Result: **350 passed, 9 skipped, 1 failed, 1 warning** in 14.65 s. The single
failure is the pre-existing unrelated
`tests/test_api_users.py::test_creates_user_and_returns_only_user_id`
(`UserCreateResponse` reads `email`/`full_name` while the test's
`SimpleNamespace` supplies only `user_id`). It is outside Step 17 and was not
modified.

### Remaining limitations

* No validated reference corpus or annotation exists in the repository, so no
  label-dependent metric has been computed on real data and no effectiveness
  claim is made.
* Step 18 must provide the runner, configuration switching, manifests, repeated
  runs, and runtime latency/token/API-call metadata.
* The verification claim-key convention (`component::claim`) and the roadmap
  `knowledge_base_basis` string check are harness-level conventions.
* E8 weight sensitivity and E9 KB validity audit remain specified but not
  implemented as Step 17 metrics.

### Status

**COMPLETE for the Step 17 evaluation framework (metric implementation).** Every
metric, input contract, evaluation unit, missing-value policy, output format,
and test requirement identified for Step 17 is implemented and test-backed.
Steps 18-20 were not implemented. Experimental execution and scientific results
remain pending.

## Diagnostic CV Testing Workflow Record (2026-10-31)

### Existing implementation and gap found

The repository had a guarded manual-validation runner
(`backend/scripts/manual_validation.py`) that produces one inspection artifact
for a synthetic profile, plus the Step 16 `analysis_log/1.0` writer. Neither
runs the real `/analysis/cv` endpoint over a folder of real CV PDFs, and neither
records per-CV intermediate stage payloads. There was no repeatable way to see
which stage (extraction, profile, retrieval, fit, gap, roadmap, verification)
produced a given result. The 7 source PDFs under
`frontend/dignostic_testing/input_cvs/` had no diagnostic harness.

### Implemented behavior

* `backend/scripts/diagnostic_cv_runner.py` is the CLI. It runs each selected CV
  through a FastAPI `TestClient` `POST /analysis/cv`, using the real route,
  `CareerWorkflow`, five agents, `compute_career_fit()`, skill-gap engine,
  retrieval services, and Step 16 log writer.
* Only `get_workflow` is overridden: with an instrumented instance of the same
  `CareerWorkflow`, whose agents are `AgentProxy` wrappers and whose LLM client
  is a `RecordingLLMClient`. Arguments and returned objects are forwarded
  unchanged.
* Outputs per run: `run.json` (`diagnostic_manifest/1.0`), `manifest.csv` (one
  fixed-schema row per CV), `summary.md`, `traces/<cv_id>.trace.json`
  (`diagnostic_trace/1.0`), `analysis_logs/<cv_id>.analysis_log.json` (the
  unchanged Step 16 schema), and `errors/` only on failure.
* The trace covers extraction, profile/normalisation, the agents' own OKB
  reads, career fit and every observed `compute_career_fit()` call, the four
  frozen skill-gap categories, roadmap, verification/revisions, and final
  status. It records LLM call metadata, agent attempts, node events, and
  read-only consistency observations.
* Safety: live calls require `--approve-live-llm`; `--fake-llm` is a labelled
  plumbing double; the isolated-database gate and synthetic-user cleanup are
  reused from `scripts/manual_validation.py` without duplication; an existing
  run directory is never overwritten.
* Privacy: content-derived `cvNN_<sha8>` ids, neutral upload names, no raw CV
  text, no prompt/response text, no original file name, no evidence URLs (only
  presence), sanitised structured profile text, type-only errors, and
  repo-relative artifact paths. `frontend/dignostic_testing/results/.gitignore`
  ignores everything except itself.
* `run.json`, `manifest.csv`, and `summary.md` are rewritten after each CV so a
  partial or interrupted run is still usable. `PASS` means the run produced at
  least one row and no CV lacked an HTTP response; an unreadable CV (`422`) is
  recorded as failed without failing the whole run.
* No agent, workflow, schema, Knowledge Base, scoring weight, prompt, LLM
  client, API contract, or Step 16 logging semantic was changed.

### Files created or modified

Created:

* `backend/app/diagnostics/__init__.py`
* `backend/app/diagnostics/trace.py`
* `backend/app/diagnostics/runner.py`
* `backend/scripts/diagnostic_cv_runner.py`
* `backend/tests/test_diagnostic_trace.py`
* `backend/tests/test_diagnostic_runner.py`
* `frontend/dignostic_testing/results/.gitignore`
* `docs/DIAGNOSTIC_CV_TESTING.md`

Modified:

* `docs/PROJECT_STATE.md` (this record and the completed-steps list).

### Tests executed (actual results)

From `backend/`:

```text
python -m pytest tests/test_diagnostic_runner.py -q
```

Result: **15 passed, 6 warnings** in 7.09 s.

```text
python -m pytest tests/test_diagnostic_trace.py tests/test_analysis_logging.py tests/test_manual_validation_gate.py tests/test_inspection_integration.py -q
```

Result: **47 passed, 17 warnings** in 36.59 s.

```text
python -m pytest -q
```

Result: **381 passed, 9 skipped, 1 failed, 112 warnings** in 24.24 s. The single
failure is the pre-existing unrelated
`tests/test_api_users.py::test_creates_user_and_returns_only_user_id`
(`UserCreateResponse` reads `email`/`full_name` while the test supplies only
`user_id`). It is outside this work and was not modified.

```text
python -m scripts.diagnostic_cv_runner --dry-run
```

Result: exit 0; resolved 7 PDFs, a timestamped run directory under
`frontend/dignostic_testing/results/`, and `llm_mode: unset`. No directory, log,
database connection, or LLM call was made.

The runner tests use the real app, route, workflow, agents, recorder, trace
builder, and artifact writers, with an in-memory user/KB store, an injected
database seam, a scripted LLM, and `tmp_path`. They do not establish real-model
quality or real-database behavior.

### Remaining limitations

* No live/paid LLM call and no diagnostic run over the real PDFs had been
  executed as of this implementation record. All results above are offline. The
  first live run is recorded in the next subsection.
* Token counts, cost, separate `model_version`, KB version, and sampling
  parameters are unavailable from the current interfaces and are recorded as
  unavailable.
* The extractor is not separately timed; only total request duration is
  recorded. Stage `started_at` is unavailable from the observer.
* The isolated database's schema and 10-career readiness are not checked by this
  runner; verify that separately before a live run.
* Trace payloads retain sanitised structured profile content by design and
  remain sensitive local data; the PII redactor is best-effort.
* A crash between synthetic-user creation and cleanup can leave one user row.
* These artifacts are diagnostic only and must not be reported as B0/B2/B3/F or
  any formal experimental result.

### Next planned stage

Run the guarded live-LLM diagnostic pass over the 7 PDFs only after explicit
approval, the isolated database is prepared, and `CAREER_DB_NAME` is pointed at
it. That run is not implemented automatically by this change. Formal Steps 18-20
remain unstarted.

## First Live Diagnostic Run (2026-10-31)

Pre-flight verification (read-only) confirmed: 6 of 7 PDFs extract normally;
`H-Software_Engineer-2.pdf` is a scanned PDF without a text layer and is
rejected by the production extractor with `scanned_pdf_unsupported`. The
isolated database `career_intelligence_e2e_test` has the full schema, 10
careers, 87 skills, 155 career-skill links, and empty user tables. Provider is
`GeminiClient` with `CAREER_LLM_MODEL=gemini-3.5-flash-lite`.

Executed with explicit approval, excluding the scanned PDF:

```text
$env:CAREER_DB_NAME = "career_intelligence_e2e_test"
python -m scripts.diagnostic_cv_runner --run-id diag-20261031-live-run1 \
  --cv <6 readable PDFs> --approve-live-llm
```

Run directory: `frontend/dignostic_testing/results/diag-20261031-live-run1/`
(Git-ignored). Result: `PASS` by the runner's definition, counts total 6,
completed 2, failed 4, errored 0; all synthetic users were deleted and the
isolated database's user tables remain empty.

| cv_id | HTTP | final_status | top1 | gap E/C/M/U |
| --- | --- | --- | --- | --- |
| `cv01_c10c07dd` | 200 | VERIFIED | C02 (0.0393) | 0/1/13/30 |
| `cv02_8c22ecdc` | 200 | VERIFICATION_FAILED | C01 (0.0000) | 0/0/15/10 |
| `cv03_dab6e927` | 503 | ERROR | - | - |
| `cv04_58b407e9` | 503 | ERROR | - | - |
| `cv05_78b2b7a5` | 503 | ERROR | - | - |
| `cv06_02a46880` | 503 | ERROR | - | - |

Observed findings:

* **Provider rate limit.** `cv01` used its full 14 requests successfully; `cv02`
  succeeded on 2 of 14 and then received HTTP 429, mapped to
  `LLMQuotaExceededError`; `cv03`-`cv06` failed on their first request. A single
  probe call minutes later succeeded, so the limit is per-minute, not a daily
  cap. The LLM client has no retry or backoff, so back-to-back CVs exhaust it.
* **`cv02` is not a genuine verification failure.** Its only non-PASS check is
  `semantic.occupational_claims` with reason "Semantic review failed ...
  LLMQuotaExceededError", which the agent correctly reports as `REVISE` rather
  than a pass.
* **Skill normalization coverage is very low.** `cv01` extracted 31 claims, 1
  matched (`Software Architecture`); `cv02` extracted 10, 0 matched. All
  `candidate_skill_id` values returned by the model were `null`. Career-fit
  scores are therefore near zero and career separation collapses (0.0393 vs
  0.0367). The KB is an abstract competency taxonomy (e.g. `Programming`,
  `Database Management`) with no tool-level entries such as `SQL` or `Java`.
* **Verification prompt size.** The semantic-verification prompt was ~280k
  characters per CV, the largest single cost driver in the 14-call profile.

The manifest now records `input.selection_restricted` and
`input.selected_cv_ids` instead of the raw `--cv` values, so original file names
cannot enter an artifact even when a run selects CVs by name. Artifact scan
found no original file name; `tests/test_diagnostic_runner.py` and
`tests/test_diagnostic_trace.py`: **31 passed**.

Remaining 4 CVs are unprocessed and require either paced execution or a higher
provider quota. No model, provider, or LLM client change was made.

## Stage 2C Experiment Runner Record (2026-11-10)

### Existing implementation and gaps found

Stage 2/2B already provided `FrozenProfileBundle`, separate B0/B2 inference
paths, and B3/F workflow paths that accept the same shared bundle. What was
missing was an execution interface and dedicated persistence for paired
experiment runs. No dedicated `career_intelligence_eval` database exists; the
configured database was `career_intelligence_main`. No experiment tables or
prior experiment artifacts existed.

### Files created

* `backend/app/evaluation/experiment_store.py` - `experiment_run/1.0` and
  `experiment_manifest/1.0` schemas plus an atomic file store.
* `backend/app/evaluation/runner.py` - `ExperimentRunner`, bundle/OKB
  fingerprinting, isolation guard, failure classification, paired execution.
* `backend/tests/test_experiment_runner.py` - 14 focused tests.

No existing agent, workflow, scoring, OKB, schema, or configuration file was
modified for Stage 2C.

### Runner interface and behavior

`ExperimentRunner.run_configuration(...)` runs one configuration;
`ExperimentRunner.run_case(...)` runs B0, B2, B3, and F sequentially against the
same validated `FrozenProfileBundle`. Inputs are `case_id`, `run_id`,
`configuration_id`, the frozen bundle, `user_id`, experiment metadata, and an
optional timeout. The runner:

* computes one deterministic `sha256` bundle fingerprint and reuses it for every
  configuration;
* rejects ground-truth-like metadata keys before any execution;
* reuses `CareerWorkflow` and the existing LLM client; injected fake workflows
  are used in tests;
* records B0 with `okb_usage = NOT_APPLICABLE`, B2/B3/F with `USED` (or
  `RETRIEVAL_FAILED`), and marks skill-gap/roadmap/verification
  `NOT_APPLICABLE` exactly as their contracts require (B3 verification is
  `NOT_APPLICABLE`, never `0`/`false`);
* classifies `success`, `model_api_failure`, `retrieval_failure`,
  `validation_failure`, `timeout`, `incomplete_output`, and
  `persistence_failure`; a failed run always carries an error type and is never
  converted into an empty success;
* records case/run/configuration IDs, bundle fingerprint, timestamps, duration,
  raw structured output, normalized evaluation output where available,
  first-pass/final verification status, revision count, error details, LLM
  provider/model, prompt identifiers, inference settings, OKB snapshot
  fingerprint/counts, database target/guard, and Git commit/dirty state;
* omits the intermediate `profile_result` from persisted raw output to avoid
  duplicating CV-derived personal data.

Partial failures are isolated per configuration and summarized in a manifest
with `partial`, `successful_configurations`, and `failed_configurations`.

### Persistence schema and database target

Persistence is file-based JSON under `backend/artifacts/experiments/<case>/<run>/`
(already Git-ignored), overridable with `CAREER_EXPERIMENT_DIR`. Each
configuration writes `<config>.json`; each paired case writes `manifest.json`.
Writes are atomic (temporary file + `os.replace`). This avoids creating new
tables or migrations and keeps experiment records separate from
`analysis_log/1.0` and user-facing analysis records. No database table was
created or proposed.

Real B2/B3/F execution is fail-closed: it refuses a database unless its name
ends in `_eval` or `_test`, and explicitly rejects `career_intelligence`,
`career_intelligence_main`, `postgres`, `template0`, and `template1`.

### Main database

The main database was not written to. Stage 2C used no database writes; tests
inject fake workflows and a temporary experiment directory. The isolation guard
was tested against the configured main database.

### Tests executed (actual results)

```text
cd backend
.\.venv\Scripts\python.exe -m pytest tests\test_experiment_runner.py -q
-> 14 passed, 1 warning

.\.venv\Scripts\python.exe -m pytest tests\test_baseline_inference.py tests\test_career_workflow_unit.py tests\test_evaluation_framework.py tests\test_evaluation_metrics.py tests\test_analysis_logging.py -q
-> 117 passed, 1 warning
```

The 14 Stage 2C tests cover all nine required cases (four-configuration run,
identical fingerprints, per-configuration persistence, partial failure
isolation, NOT_APPLICABLE values, no ground-truth leakage, verification
recording, metadata/error recording, main-database write prevention) plus
retrieval failure, timeout/incomplete output, persistence failure, and the
real-execution isolation guard.

### CV test dataset status

`data/cv_test/` does not exist/is empty. The only CV file found is
`docs/cv_test/cv_test_001_CS.pdf` (33,233 bytes), which is not a formal
evaluation dataset. No CV file was modified, renamed, moved, or deleted, and no
CV was processed.

### Playwright MCP status

Playwright MCP is not available/connected in the current environment (MCP
resource discovery returned no resources or templates). It is not a dependency
of the runner.

### Remaining limitations and unresolved issues

* No dedicated `career_intelligence_eval` database exists, so real B2/B3/F
  execution has not been run; only mocked runner tests are verified.
* Real `ProfileAgent.run_from_bundle` for B3/F still reads/writes the database,
  so the isolation guard is mandatory for real execution.
* No validated annotation corpus exists, so formal experiment readiness cannot
  be claimed and no effectiveness metric can be reported.
* The 120 Lightcast `TECHNOLOGY` records remain in the OKB. Their contribution
  to the career-recommendation percentage is an **unresolved research
  decision**; the runner applies no weight or formula and records this in every
  artifact. Final scoring is therefore not fully aligned with the approved
  research design yet.
* OKB snapshot fingerprinting covers careers, skills, and career-skill relations
  only, consistent with the current scoring inputs.

### Next planned stage

Provision or confirm an isolated evaluation database and validated annotation
corpus before any real paired run. Stage 3 browser smoke testing may begin for
UI/upload/display checks only; it does not validate backend scoring, database
integrity, or experiment metrics. Formal experiments remain out of scope until
explicitly approved.

## Stage 3 End-to-End Smoke Test Record (2026-11-10)

### Input and isolation

* Single CV: `docs/cv_test/cv_test_001_CS.pdf` (33,233 bytes; 2 pages; 3,263 chars;
  SHA-256 `d83fbc43fa1a191b12e272ab5f46ed83aa706f62a257c7a8265acc409f9530a8`).
* Case `S3-CV-001`; authoritative run `stage3-20261110T040950Z`.
* Evaluation database `career_intelligence_e2e_test`; server-confirmed name and
  loopback host matched. Synthetic user 11 was removed after the run; all
  user-domain counts returned to 0. Main database counts were unchanged.
* Ground truth was not used: mapping status `NOT_MAPPED_NO_FILENAME_MATCH`, no
  annotation values in prompts, bundle, records, or runner metadata, and no
  formal metrics were calculated.

### Result

* Shared frozen bundle: 13 skill mentions, 13 evidence spans, 1 education,
  2 experience, 3 certifications; fingerprint
  `36f4303eb26d568e40707779222c50c6db2073458e45f2a38af23fdbce869b69`.
* `B0`: success. Ranked C09 (Cybersecurity Engineer/Analyst) first.
* `B2`: success. Ranked C09 first; skill gap for C09 was 11 matched-evidenced,
  0 matched-claimed-only, 1 missing, 7 unmatched claims (12 required skills).
* `B3`: success. All career fit scores were 0.0, so C01 won by deterministic
  tie-break; C01 gap was 0/0/15 with 13 unmatched claims; roadmap covered 15/15
  skills with a fallback narrative.
* `F`: success. Same deterministic result as B3; verification produced 41 checks,
  40 PASS and 1 REVISE ("Retry or manually complete semantic review of
  LLM-generated explanations"), 0 unsupported claims, 0 revisions.

### Changes made

* `FrozenProfileBundleExtractor` prompt now enumerates the exact bundle keys;
  the previous prompt caused schema drift (`title`, `dates`, `date`,
  `responsibilities`) and rejected all runs.
* B0/B2 prompts now require a top-level JSON object; the model previously
  returned a bare array and failed JSON envelope validation.
* B2 now permits one mention to support several matched skills, matching the
  documented `claim_matches` semantics; all other consistency rules are
  unchanged. The previous one-mention-per-skill rule had no basis in the
  experiment specification.
* The runner now records a real SHA-256 prompt hash for B0/B2 instead of `null`.

### Tests executed

`pytest backend/tests/test_baseline_inference.py
backend/tests/test_experiment_runner.py backend/tests/test_career_workflow_unit.py`
-> **57 passed, 1 warning**.

### Remaining limitations

* B3/F normalization coverage was zero for this CV: the OKB has no entries such
  as Network Security, SIEM, Penetration Testing, or Cloud Security, and all
  `candidate_skill_id` values are `null` in the bundle path. This reproduces
  the previously documented near-zero normalization finding.
* The extractor prompt requests proficiency but `FrozenProfileBundleExtractor`
  still drops it when constructing `SkillMention`.
* `F` semantic verification returned REVISE without a successful semantic
  review; the finding is reported, not silently resolved.
* Playwright MCP remains unavailable; no browser-level validation was done.

### Next planned stage

Researcher review of the Stage 3 artifacts and of the B2 validation change
before any Stage 4 work. Formal experiments still require an approved
annotation mapping and a decision on improving OKB/normalization coverage.

## Phase 3.2 — Verification-Centered Remediation Record (2026-11-26)

### Root cause

The Phase 3.1 F smoke result (`40 PASS`, `1 REVISE`, `0 revisions`) exposed a
semantic lifecycle defect. `VerificationAgent.run()` inferred semantic completion
from `failure_type`/`llm_error` instead of an explicit result state, and three
`_semantic_review()` failure paths returned a 4-tuple while `run()` unpacked 8
values because the trailing commas in the multi-line `return` statements did not
continue the expression. The workflow also allowed a `REVISE` result with no
actionable finding to trigger revision, overwrote the first-pass result during
revision, and did not bound `max_revisions` by the frozen value. Provider failure
was therefore reported as a semantic `REVISE` finding, and a workflow could
reach `VERIFIED` without a completed required semantic review.

### Corrected lifecycle

* `VerificationResult` now carries explicit
  `semantic_review_required`, `semantic_review_completed`, and
  `semantic_review_status` (`NOT_REQUIRED`/`COMPLETED`/`UNAVAILABLE`) fields.
  Defaults preserve legacy offline fixtures.
* Every `_semantic_review()` path now returns the full 8-value tuple
  `(unsupported, revisions, llm_error, retries, failure_type, required,
  completed, status)`. Missing client, quota/server failure, and malformed or
  incomplete responses set `semantic_review_status=UNAVAILABLE` and
  `completed=False`; they can never become PASS.
* An incomplete required semantic review is forced to REVISE, and the workflow
  records `verification_completed=False`, `verification_status="unavailable"`,
  and a sanitized unavailable reason. Revision is blocked unless a check is
  actionable (non-empty reason, owned field prefix) and semantic review either
  completed or the finding is independent deterministic evidence.
* Workflow state now preserves `verification_history`, `first_pass_verification`,
  `first_pass_verification_status`, and `revision_guard_violations`.
  `max_revisions` is capped at the frozen value 2.
* A deterministic snapshot guard blocks any verification-driven revision that
  changes career IDs, fit scores, score breakdowns, raw skill-gap categories, or
  roadmap items. Only LLM prose fields may change.

### Fields inspected and revisable

Inspection covers the redacted recommendation fields (`career_id`,
`canonical_name`, `domain`, `fit_score`, `score_breakdown`, matched/claimed-only/
missing skill references, `reasoning`, `reasoning_source`), the embedded Step 9
`SkillGapResult` plus Step 10 narrative, the roadmap items/summary plus embedded
gap, user evidence candidates and their acceptance decisions, and retrieved
occupational context/provenance records. Revision is limited to LLM prose:
`reasoning`, `reasoning_source`, `summary`, and `narrative`. All other fields are
inspection-only; a change to them fails the guard.

### Files created or modified

* `backend/app/schemas/verification.py` — explicit semantic lifecycle fields.
* `backend/app/agents/verification_agent.py` — fail-closed semantic lifecycle and
  complete tuple returns on all paths.
* `backend/app/workflows/career_workflow.py` — lifecycle state, revision guard,
  history preservation, and frozen revision cap.
* `backend/tests/test_phase32_verification_remediation.py` — new: 20 offline
  tests covering the 16-scenario matrix, five fault-injection fixtures, and B3/F
  stability regressions.
* `docs/PROJECT_STATE.md` — this record.

### Tests executed

From `backend/`:

```text
python -m py_compile app/agents/verification_agent.py app/schemas/verification.py app/workflows/career_workflow.py tests/test_phase32_verification_remediation.py
python -m pytest tests/test_phase32_verification_remediation.py tests/test_verification_agent_unit.py tests/test_career_workflow_unit.py -q -p no:cacheprovider --tb=short
```

Result: syntax check exit 0; **93 passed, 59 warnings in 24.19 s**.

```text
python -m pytest tests/test_baseline_inference.py tests/test_pilot_b3f_failure_classification.py tests/test_scoring_weights_config.py tests/test_skill_gap_service_unit.py tests/test_profile_privacy_boundary.py tests/test_pii_redaction_service.py tests/test_ablation_subset_manifest.py -q -p no:cacheprovider --tb=short
```

Result: **44 passed, 3 warnings in 122.27 s**. The 3 warnings are the existing
LangGraph `config_type` deprecation notices.

### Fault-injection summary

Deterministic detection is genuine for evidence-candidate revision findings and
score tampering. Unsupported career rationale, explanation/deterministic-result
contradiction, and unsupported skill assertions are detected only through
scripted LLM responses; these are mocked control-flow detections, not evidence
of genuine semantic capability. The valid no-fault fixture passes with
`semantic_review_status=NOT_REQUIRED`. Provider-unavailable cases are recorded
as `UNAVAILABLE` and never counted as detection or correction.

### Remaining limitations

* Genuine semantic detection and correction still require a controlled live
  verification test, which was explicitly not run.
* `SkillGapAnalysisOut` has no native semantic `FAIL` path; the matrix uses a
  schema-valid fake `FAIL` check to prove the workflow does not convert it to
  success.
* Evidence-gate correction is simulated by scripted profile-state transitions;
  the real database-backed evidence gate was not exercised.

### Next planned stage

Await explicit authorization for a controlled live verification test. Do not
start formal experiments, B2 remediation, or a full suite in this stage.

## Stage 5–6 — Ablation Regression and Documentation Record (2026-12-05)

Full detail: `docs/audits/STAGE_5_6_ABLATION_REMEDIATION.md`.

### Scope and protocol

Offline regression/integration verification and final documentation review for the
B0/B2/B3/F ablation under `ablation14-independent-inputs/1.0`. No new ablation, live
LLM call, or production-database access was performed; the historical artifact
`ablation-final-12cv-003` was read only and not modified.

All four configurations start from the same PII-redacted original CV text and own
their extraction. The only shared per-candidate input is the redacted original-CV
text envelope; no extracted profile bundle or skill/evidence content is shared.

| Configuration | Extraction | Ranking | OKB | Skill gap | Roadmap | Verification |
|---|---|---|---|---|---|---|
| B0 | LLM | LLM | No | LLM-inferred | No | No |
| B2 | LLM | LLM | Yes | LLM-decided | No | No |
| B3 | Deterministic | Deterministic | Yes | Deterministic | Yes | No |
| F | Profile Agent | Deterministic | Yes | Deterministic | Yes | Yes, max 2 revisions |

### Genuine defects corrected

* `_deterministic_snapshot()` now handles dict-shaped `skill_gap`/`roadmap` state in
  addition to attribute-shaped objects, keeping the verification revision guard
  correct for both.
* B3 resume no longer inherits B0/B2/F LLM provider/model/inference metadata.
* The batch dry-run plan now reports shared original-CV input
  (`shared_frozen_bundle_per_candidate: false`) instead of claiming a shared bundle.

### Historical artifact classification (read-only)

`ablation-final-12cv-003`: 48 planned configuration runs / 96 annotator case rows;
36 completed and 12 failed configuration runs; 24 non-success case rows
(B0: 3 runs/6 rows; B2: 9 runs/18 rows); 4 F verification-FAIL runs (8 rows).
That is 16 distinct problematic candidate × configuration pairs. The earlier "27
historical failures" figure cannot be re-derived from `summary.json`/`cases.csv` and
is superseded by these counts. The artifact was not re-executed.

### Tests updated and added

Retired shared-bundle assumptions were corrected in ten test files. A dedicated
offline cross-configuration independence test
(`test_experiment_runner.py::test_each_configuration_performs_independent_extraction_from_same_original_cv`)
asserts one extraction per configuration, identical redacted original-CV input, no
forwarded bundle, and distinct configuration-owned extraction provenance.

### Tests executed (actual results)

From `backend/`:

```text
.\.venv\Scripts\python.exe -m pytest -q --tb=short
```

Result: **760 passed, 47 skipped, 1 warning in 121.07 s**. Zero failures.

Focused 11-file ablation regression set: **175 passed, 2 skipped, 1 warning in
41.69 s**. The warning is the existing LangGraph deprecation notice.

### Remaining limitations

* No formal ablation, live LLM call, or production-database access was performed;
  execution still needs the isolated database, OKB target, paced provider access,
  and researcher approval.
* Historical B0/B2 execution failures and F verification failures were not re-run.
* The protected `career_intelligence_main` database remains unreachable by design;
  real-DB smoke tests skip when no safe database is configured.
* Local CV hash drift is handled by a conditional skip; user-owned data was not
  modified.

### Decision

**READY FOR FORMAL ABLATION EXECUTION** — offline validation is complete and the
repository is consistent with `ablation14-independent-inputs/1.0`, subject to the
documented pre-run conditions.

## Stage 5–6 — Pre-Ablation Ground-Truth and Subset Alignment (2026-12-06)

Full detail: `docs/audits/PRE_ABLATION_ALIGNMENT_20261206.md`.

* The researcher-approved workbook `data/ground_truth/Candidate_Profiles_Data.xlsx`
  has SHA-256 `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386`
  and 52 candidate rows. It is user-owned and was not modified or committed.
  All 12 subset candidate IDs and labels were validated against it.
* The 12-CV subset is researcher-defined (`ablation-cv-subset-12-v3-20261206`),
  not an algorithmic subset of the 43-row crosswalk. Misleading
  `source_crosswalk`, `source_crosswalk_sha256`, `source_candidate_count`,
  `source_category_counts`, `one_representative_per_category`,
  `additional_candidates`, and `seed` metadata were removed. The 43-row
  crosswalk remains a separate historical/supporting artifact.
* `shared_frozen_bundle_per_candidate` is now `false`, with explicit
  independent-extraction metadata for B0/B2/B3/F. The freeze script validates
  the researcher-provided CSV against the workbook and no longer applies the
  legacy seed-selection procedure.
* Formal execution compares the current workbook SHA-256 with the hash recorded
  in the approved subset manifest and refuses if it changed after approval.
  Provenance is recorded in `summary.json`, `checkpoint.json`, and per-case
  experiment metadata. Dry-run mode warns without modifying files.
* Tests executed from `backend/`: focused subset tests **17 passed**;
  batch/experiment-runner tests **63 passed, 1 skipped**; independent-extraction
  and related regression set **150 passed**; full suite **769 passed,
  47 skipped, 1 warning**. Safe `--subset-manifest --dry-run` planned 48 runs
  with zero LLM calls and zero database operations.
* No formal ablation, live LLM call, or production database operation was
  performed. Formal execution still requires researcher authorization.

## Stage 5–6 — Single Authoritative Ground-Truth Workbook (2026-12-06)

Full detail: `docs/audits/AUTHORITATIVE_GROUND_TRUTH_20261206.md`.

* The researcher declared `data/ground_truth/Candidate_Profiles_Data.xlsx` the
  ONLY authoritative ground-truth workbook for the entire ablation.
  `batch_runner.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK` now defines this path once
  and `DEFAULT_WORKBOOK` points to it. The SHA-256 was recomputed from the file
  as `34ce60e468d81971a32e20454b9faffa5ed9de02f620273fdbf649386ad04386`
  (52 rows); the prior value was not assumed.
* Ground-truth loading paths were audited: `load_candidate_manifest`,
  `build_ground_truth_provenance`, `build_dry_run_plan`, the batch runner guard,
  and the freeze script all resolve to this one workbook. The OKB workbook
  (`data/occupational_knowledge_base_verified_v1_0.xlsx`) serves output-vocabulary
  and OKB records only; `stage3_smoke.py` references the ground-truth filename as
  a metadata string only.
* Duplicate-source search found exactly one `Candidate_Profiles_Data.xlsx`. No
  duplicate/backup copy exists; the only other `.xlsx` is the OKB workbook.
  Nothing was deleted or renamed.
* Formal execution now refuses any non-authoritative workbook path (even a
  byte-identical copy) AND any hash change after manifest approval, before live
  clients are constructed. The manifest records
  `is_authoritative_workbook`, `authoritative_workbook`, label columns,
  per-annotator `subset_label_counts`, and
  `labels_shared_identically_by_configurations: [B0, B2, B3, F]`.
* Tests prove all four configurations resolve to identical workbook labels for
  every subset candidate and both annotators, and that the freeze/execution/CLI
  paths refuse a duplicate workbook.
* Tests executed from `backend/`: focused subset tests **23 passed**;
  batch/experiment-runner **63 passed, 1 skipped**; independent-extraction and
  related regression **150 passed**; full suite **775 passed, 47 skipped,
  1 warning**. Safe `--subset-manifest --dry-run` planned 48 runs with
  `source_workbook_is_authoritative: true`, hash match `true`, zero LLM calls,
  and zero database operations.
* No formal ablation, live LLM call, or production database operation was
  performed. Formal execution still requires explicit researcher authorization.

## Update Rule

Update this file after each completed development stage. Record actual test results, changed files, unresolved issues, and the next stage. Do not rely solely on conversation history.
