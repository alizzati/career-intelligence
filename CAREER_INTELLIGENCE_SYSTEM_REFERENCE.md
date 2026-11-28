# System Reference — Career Intelligence Thesis Project

**Purpose:** Authoritative project-context and constraint file for AI CLI agents auditing or modifying the `career-intelligence` repository.

**Status:** This document records the research and implementation decisions known as of 18 November 2026. It is a reference for consistency checks, not proof that the current repository implements every item correctly. The AI CLI must verify the actual code, environment files, schemas, tests, and runtime behavior before making claims.

---

## 1. Project purpose and research framing

The project develops and evaluates a **Hybrid Verification Multi-Agent System** for CV-based hard-skill analysis, IT career recommendation, skill-gap analysis, and learning-roadmap generation for fresh IT graduates / IT graduates in Indonesia.

The research objective is to **design, build, and evaluate the system**. Do not describe it as a finished commercial product or a production-ready career recommendation service.

Core qualities the system is intended to support:

- Grounded and evidence-based outputs.
- Explainable and traceable decisions.
- Verifiable claims and controlled revision.
- Deterministic/data-first decisions where the research design requires them.
- LLM assistance for bounded extraction, reasoning, and narrative generation—not as the sole authority for every system decision.

Do not frame the research as **career transition**.

## 2. Frozen scope and research constraints

Treat the following as frozen unless the project owner explicitly authorizes a change:

1. The recommendation space contains exactly **10 selected IT career categories**.
2. The analysis covers **hard skills only**. Do not add soft-skill assessment.
3. Analyze only information explicitly present in the CV. Do not infer unsupported skills, experience, proficiency, education, or qualifications.
4. Do not crawl external links found in CVs.
5. Only skills that can be normalized and matched to the Occupational Knowledge Base (OKB) are in scope.
6. The knowledge-base source scope is based on Indonesian national occupational standards/classifications as defined by the project's frozen OKB.
7. **ESCO and O*NET are excluded. Do not reintroduce or mention them as active knowledge-base sources.**
8. The system is an academic research prototype, not a commercial recruitment or automated hiring system.
9. Do not expand the 10-career taxonomy without explicit approval.
10. Do not change frozen taxonomy, career-skill relationships, OKB workbook/snapshot, scoring formula, scoring weights, or approved skill-gap categories without explicit approval.

## 3. Architecture and component responsibilities

The intended architecture includes the following components. Verify each responsibility against implementation; report deviations rather than silently changing the design.

### 3.1 Profile processing

- Accept and validate CV input.
- Extract text from supported file formats.
- Build a profile representation from explicit CV evidence.
- Normalize skill mentions to the project's canonical skill vocabulary.
- Preserve evidence/provenance so downstream decisions can be traced to CV content.
- Do not invent facts or fill missing profile data through unsupported inference.

### 3.2 Occupational Knowledge Base (OKB)

- Supplies the frozen career taxonomy and career-skill/occupational context used by the system.
- Retrieval must use the project's actual persisted or loaded OKB data.
- Preserve source traceability and relationships.
- Do not fabricate OKB entities, skills, relationships, proficiency levels, or learning resources.
- Do not modify frozen OKB source files or snapshots during an audit.

### 3.3 Career recommendation

- The full system's career ranking is determined by the approved deterministic career-fit/scoring logic and the frozen OKB relationships.
- The LLM may generate or explain recommendation rationales, but must not silently override deterministic ranking in the full configuration.
- A Career Fit score is **not** a calibrated probability of being qualified for a career.
- Ground explanations in available profile evidence and OKB requirements.

### 3.4 Skill-gap analysis

Use the four approved categories exactly:

- `matched_evidenced`
- `matched_claimed_only`
- `missing`
- `unmatched_user_claims`

The classification is deterministic in the full system. The LLM may explain results, but must not silently reclassify skills or override deterministic outputs.

Do not treat a user claim as independently evidenced unless the evidence rules in the implementation support it.

### 3.5 Learning roadmap

- Derive roadmap recommendations from the actual skill-gap results and supported OKB context.
- Do not invent courses, providers, URLs, durations, schedules, proficiency targets, or prerequisites that are not supported by the available data.
- If the knowledge base does not support a detail, omit it or clearly mark it unavailable.
- Do not imply that B0 or B2 produces a roadmap when those ablation configurations explicitly exclude roadmap generation.

### 3.6 Verification Agent and revision

- The Verification Agent checks deterministic outputs, semantic claims, evidence, provenance, and consistency of generated content within its implemented scope.
- The revision mechanism is bounded. The known intended/default maximum is **2 revisions** (`max_revisions=2`), subject to verification in the current code and CLI configuration.
- Do not claim feedback-conditioned self-correction or guarantees beyond what the code actually implements.
- Report verifier bypasses, missing checks, unbounded loops, or mismatches between configured and effective revision limits.

### 3.7 Orchestration

The full workflow is orchestrated through the project's multi-agent workflow (known implementation path: `backend/app/workflows/career_workflow.py`; verify current repository).

The intended full-system stages include profile analysis, evidence gating, career recommendation, skill-gap analysis, learning-roadmap generation, verification, bounded revision/decision handling, and final result compilation. Actual stage names and conditional routing must be checked in code.

## 4. Ablation configurations — frozen experimental meaning

The experiment uses four configurations. Their **intended meanings** are:

| ID | Intended configuration | Expected exclusions |
|---|---|---|
| **B0 — LLM-only** | LLM ranks the fixed set of 10 career labels. | No OKB, no deterministic matching/scoring, no skill-gap analysis, no roadmap, no verifier/revision. |
| **B2 — Occupational data + LLM matching/scoring** | Uses the same frozen OKB context as B3/F. LLM determines matching/scoring and skill-gap decisions according to the experimental design. | No deterministic career scoring/gap classification, no roadmap, no verifier/revision. |
| **B3 — Occupational data + deterministic matching/scoring** | Uses frozen OKB plus deterministic career fit and skill-gap analysis; includes roadmap generation. | No Verification Agent and no verification-driven revision. |
| **F — Full Hybrid MAS** | B3 capabilities plus Verification Agent and bounded revision. | No intended ablation exclusions beyond those in the frozen project scope. |

Important audit requirements:

- Inspect runtime configuration, not only descriptive metadata.
- Ensure the selected configuration actually controls the workflow and agent/service behavior.
- Ensure B0/B2 do not accidentally invoke roadmap or verifier stages.
- Ensure B3 bypasses verifier/revision.
- Ensure F includes verifier and bounded revision.
- Ensure B2 uses the intended LLM-driven matching/scoring and skill-gap behavior, rather than accidentally using B3 deterministic decisions.
- Ensure B3/F use the same deterministic scoring and gap logic, with F differing by verification/revision.
- Ensure all configurations use the same frozen input bundle per candidate.
- Ensure B2/B3/F use the same frozen OKB snapshot.
- Ground-truth labels are evaluator-only. They must never be passed into inference, prompts, profile creation, ranking, or any agent.
- B0 has no OKB context.
- B0/B2 roadmap and verifier fields should be represented as **NOT_APPLICABLE**, not fabricated zero scores or empty outputs that could be misinterpreted as failed performance.
- Do not compare roadmap quality for B0/B2 because those configurations do not generate roadmaps.
- B2 vs B0 is intended to examine the effect of occupational-data context; B3 vs B2 examines deterministic versus LLM-driven matching/scoring/gap behavior; F vs B3 examines verification/revision impact. Confirm the actual experiment implementation supports these interpretations.

**Known prior metadata/code warning:** `backend/app/evaluation/configurations.py` was previously found to contain descriptive metadata stating that those definitions alone do not implement runtime switching or the ablation runner. Do not assume that metadata proves runtime behavior. Audit the actual runtime configuration path and batch runner end-to-end.

## 5. Evaluation design

### 5.1 Primary career-ranking metrics

The approved primary metrics are exactly:

- `Hit@1`
- `Hit@3`
- `MRR`
- `nDCG@3`

Do not add P@K, R@K, Jaccard, or other metrics as new primary evaluation metrics without explicit approval.

The dataset uses one positive reference career label per CV. P@K/R@K are considered redundant for this setup. nDCG@3 is rank-sensitive and distinct from MRR.

### 5.2 Ground truth and interpretation

- Ground truth labels are used only by the evaluator after inference.
- Never expose labels to the inference pipeline.
- A single positive label does not prove that the other nine careers are irrelevant; state this limitation when interpreting results.
- Career-fit scores are not calibrated probabilities.
- Do not use career labels as skill-gap ground truth.
- Do not invent independent ground truth for skill-gap quality, roadmap quality, or verification fault-detection quality when no independent reference exists.
- Extraction and normalization should be evaluated separately if their outputs are not part of the shared pre-normalized experimental input.

### 5.3 Dataset and frozen subset

Known dataset workbook:

`data/ground_truth/Candidate_Profiles_Data.xlsx`

Latest known workbook report:

- 43 candidate rows.
- 43 labels from annotator 1 and 43 labels from annotator 2.
- 10 canonical career categories.
- Both annotators were reported to agree on all 43 rows.
- A legacy alias `Cybersecurity Analyst` was mapped to canonical C09 `Cybersecurity Engineer/Analyst` for evaluation only.

These counts and mappings are historical reported facts. Re-read the current workbook before relying on them.

Frozen 12-CV ablation subset files:

- `docs/experiments/ABLATION_CV_SUBSET_12.manifest.json`
- `docs/experiments/ABLATION_CV_SUBSET_12.csv`
- `docs/experiments/ABLATION_CV_SUBSET_12.md`

The manifest is authoritative for subset membership. Do not substitute all CVs in a directory for the 12 manifest entries.

Known intended CV root:

`frontend/dignostic_testing/input_cvs/`

Do not move the CV dataset or change the CV root unless explicitly authorized.

The 12-candidate subset is paired across B0/B2/B3/F, for 48 planned configuration-candidate runs.

A prior read-only crosswalk audit reported 12/12 files found with matching filenames and hashes. Re-check current state before execution.

## 6. Data, privacy, and provenance constraints

- Preserve CV-to-profile evidence traceability.
- Apply the implemented PII handling/redaction rules before sending data to external LLM services.
- Do not send unredacted sensitive personal information to an LLM.
- Do not log API keys, secrets, raw credentials, or unnecessary personal data.
- Do not use CV ground-truth labels in inference.
- Do not silently change redaction, retention, caching, or privacy behavior while fixing unrelated issues.
- For experiment caching, verify that cached bundles are redacted and that cache keys prevent accidental cross-candidate or cross-run contamination.
- Verify file-type validation, size limits, extraction errors, empty text handling, and malformed input handling.

## 7. Database and environment safety — critical

The repository may contain multiple database configurations. Treat database safety as a hard constraint.

### 7.1 Protected database

**Never connect to, query, mutate, migrate, truncate, seed, clean, or run DB-backed tests against `career_intelligence_main`.**

Do not modify its data or schema. Do not use it for smoke tests.

### 7.2 Isolated experiment database

The previously approved pilot used the isolated test database settings:

- `CAREER_DB_NAME=career_intelligence_e2e_test`
- `CAREER_DB_HOST=localhost`
- `CAREER_DB_PORT=5433`
- `CAREER_E2E_ISOLATED_DB_OK=career_intelligence_e2e_test`

These are historical settings, not permission to connect. Verify current environment safely. Never print secret values.

Any database-backed operation requires explicit user approval for that specific operation, even if it appears to target the isolated database.

### 7.3 Prohibited actions without explicit approval

- Database migrations or schema changes.
- Database cleanup, deletion, truncation, reseeding, or manual row edits.
- Live LLM/API calls.
- Live experiment runs or batch execution.
- Tests that connect to or mutate a database.
- Changes to protected database routing or safety guards.

Do not infer approval for a full experiment from prior approval of a one-candidate pilot.

### 7.4 Known unsafe tests and operations

Do not run:

- `test_profile_agent_smoke.py`
- The full test suite.
- Any known DB-backed or destructive test whose safety has not been established.

Prefer static inspection and narrowly scoped tests that do not connect to a database, call external APIs, or mutate persistent state.

## 8. Known pilot incident — unresolved until verified

A one-candidate live pilot was previously approved for candidate `12` / `12.pdf`, across B0, B2, B3, and F.

The AI CLI reported:

- B0 succeeded.
- B2 succeeded.
- B3 failed during `profile_analysis` with SQLAlchemy `IntegrityError`.
- F failed during `profile_analysis` with SQLAlchemy `IntegrityError`.
- F was classified as `model_api_failure` even though the report showed no configuration-level LLM calls for F.
- The pilot overall status was `complete_with_failures`.
- Three LLM calls were reported: shared profile-bundle extraction, B0, and B2. B3/F had no configuration-level LLM calls.
- B3/F did not produce valid recommendation, skill-gap, and roadmap outputs.
- B0/B2 metrics on this single CV are diagnostic only, not final research results.

**The root cause has not been confirmed in the context available to this document.** Do not assume it is a duplicate user ID, a foreign-key issue, a unique constraint, or any particular schema problem. Inspect the exact exception, SQLSTATE, constraint name, SQL operation, transaction state, and relevant code paths.

Do not rerun the pilot or the 48-run experiment until:
1. The root cause is established.
2. Any code fix is reviewed and tested safely.
3. Any required DB/schema action is separately explained and explicitly approved.
4. A fresh preflight is completed.
5. The project owner explicitly approves the next live operation.

## 9. Repository areas previously identified

These paths were identified in a previous review of the remote `master` branch. Verify they still exist and inspect the current local working tree; do not assume remote and local code are identical.

| Concern | Previously identified path |
|---|---|
| CV analysis API | `backend/app/api/routes/analysis.py` |
| CV text extraction | `backend/app/services/cv_text_extraction_service.py` |
| Upload validation/bounded reading | `backend/app/api/uploads.py` |
| Profile Agent | `backend/app/agents/profile_agent.py` |
| Skill normalization | `backend/app/agents/skill_normalizer.py` |
| Evidence acceptance | `backend/app/services/evidence_acceptance_service.py` |
| OKB retrieval | `backend/app/services/retrieval_service.py` |
| Career Recommendation Agent | `backend/app/agents/career_recommendation_agent.py` |
| Deterministic career fit | `backend/app/services/career_fit_service.py` |
| Deterministic skill gap | `backend/app/services/skill_gap_service.py` |
| Skill-Gap Agent | `backend/app/agents/skill_gap_agent.py` |
| Learning Roadmap Agent | `backend/app/agents/learning_roadmap_agent.py` |
| Verification Agent | `backend/app/agents/verification_agent.py` |
| Multi-agent workflow | `backend/app/workflows/career_workflow.py` |
| Ablation metadata/configurations | `backend/app/evaluation/configurations.py` |
| Ablation batch runner | `backend/app/evaluation/batch_runner.py` |
| Frontend application | `frontend/src/App.tsx` |
| Frontend pages | `frontend/src/pages.tsx` |
| Frontend API client | `frontend/src/services/api.ts` |
| Shared UI components | `frontend/src/components.tsx` |

## 10. Required audit behavior for AI CLI agents

When asked to audit configuration consistency:

1. Read this document first.
2. Identify the actual repository root, current branch, working-tree status, and uncommitted changes. Do not reset, stash, discard, checkout, or overwrite user changes.
3. Inventory configuration-bearing files, including (where present):
   - `.env.example`, `.env.*`, environment loaders, settings classes, and configuration validators.
   - Python/TOML/YAML/JSON project configuration.
   - Database URLs, connection factories, session management, and test database fixtures.
   - LLM provider/model/temperature/token/timeout/retry settings.
   - API and frontend environment configuration.
   - CORS, upload limits, file-type allowlists, and security/privacy settings.
   - Agent/workflow configuration and conditional routing.
   - Ablation configuration metadata and runtime selection.
   - Batch runner CLI defaults and safety guards.
   - Docker/Compose, deployment, CI, and test configuration, if present.
4. Trace each important setting from declaration to runtime use. A setting existing in a file does not prove it is used.
5. Detect:
   - Missing required settings.
   - Conflicting values across files/environments.
   - Incorrect defaults or fallback behavior.
   - Stale/unused settings.
   - Typos in environment variable names.
   - Inconsistent model/provider identifiers.
   - Unsafe secret handling.
   - Wrong database target or missing isolation guard.
   - Inconsistent timeout/retry/concurrency/revision settings.
   - Mismatch between ablation metadata and actual runtime behavior.
   - Configuration that silently changes the frozen research design.
6. Distinguish confirmed defects from potential risks and informational observations.
7. For every finding, provide file path, line number(s), observed value/behavior, expected behavior from this reference, impact, severity, and evidence.
8. Check whether the pilot `IntegrityError` could be explained by configuration, but do not guess. Follow the actual exception evidence.
9. Do not make changes during the initial audit. Produce the report first.
10. If a fix is requested later, propose the smallest safe patch, list affected files, preserve all user changes, and avoid modifying frozen artifacts or protected databases.
11. Run only narrowly scoped, demonstrably safe checks. State exactly which commands were run and whether they could access a database or external API.
12. Never claim a test passed unless it was actually executed and its output inspected.

## 11. Required audit report format

The AI CLI must return:

1. **Repository state:** root, branch, working-tree status; note any user changes.
2. **Configuration inventory:** files inspected and their purpose.
3. **Configuration flow map:** source setting → loader → runtime consumer.
4. **Findings table:** ID, severity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`), file/line, issue, expected behavior, evidence, impact.
5. **Research-design consistency:** scope, taxonomy, OKB, scoring, skill-gap categories, agent responsibilities, and ablation semantics.
6. **Environment/database safety:** target resolution, isolation guards, and any unsafe path found. Never reveal secrets.
7. **Pilot incident analysis:** whether available evidence explains the B3/F `IntegrityError`; if not, state exactly what evidence is missing.
8. **Safe checks performed:** exact commands and results; explicitly state whether DB/API/network operations occurred.
9. **Recommended fixes:** ordered by priority, with minimal proposed changes. Do not implement unless explicitly asked.
10. **Unresolved questions / owner decisions:** only decisions that genuinely require the project owner's approval.

---

## 12. Change-control rule

This file is a project reference, not permission to alter the project.

**No silent scope changes. No silent taxonomy/OKB/scoring changes. No protected-database access. No migrations or cleanup. No live LLM calls or experiment runs without explicit approval. Preserve the user's working-tree changes.**

If the actual code conflicts with this document, report the discrepancy with evidence. Do not automatically change either the code or this document to make them agree. Ask the project owner to resolve genuine research-design decisions.
