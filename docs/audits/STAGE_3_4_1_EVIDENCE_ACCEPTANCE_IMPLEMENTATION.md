# Stage 3.4.1 — Evidence Acceptance Implementation Report

## Status

Implementation and regression tests are present, but Stage 3.4.1 is **not yet verified complete**: automated tests could not be executed in this environment. The configured backend virtual environment's interpreter resolves to a Python 3.13 installation that returns `Access is denied`; no Python installation is registered with the `py` launcher. VS Code test discovery is still pending and found no matching test items. The database integration suite was not enabled or run.

## Files changed and purpose

The working tree was already dirty before this implementation pass. Existing edits and untracked files were preserved. The feature implementation spans these files:

- `backend/app/services/evidence_acceptance_service.py` — deterministic structural gate, content classification, separate semantic-review prompt, acceptance transition, deduplication handling, and temporary-span lifecycle. This pass corrected label-only activity classification and REVISE rechecking.
- `backend/app/repositories/user_repository.py` — candidate/accepted-evidence persistence, source ownership lookup, raw-span cleanup, and privacy-minimal decision lookup.
- `backend/app/services/user_service.py` and `backend/app/schemas/user.py` — effective profile construction, accepted-evidence provenance, and candidate decision serialization without CV spans.
- `backend/app/agents/profile_agent.py` — existing dirty-tree integration that persists claims and evidence candidates, resolves source records, and invokes the acceptance gate.
- `backend/app/agents/career_recommendation_agent.py` and `backend/app/services/skill_gap_service.py` — existing dirty-tree integration using the de-duplicated effective skill view while retaining `compute_career_fit()` as the scoring source of truth.
- `backend/app/agents/verification_agent.py` — deterministic effective-evidence checks and a REVISE finding for unresolved candidate decisions.
- `backend/app/workflows/career_workflow.py` — initial evidence reassessment routed through the existing revision cap; no-revision paths clear spans and leave candidates non-accepted.
- `backend/app/schemas/skill_gap.py` — existing dirty-tree schema for accepted evidence references in skill-gap output.
- `backend/scripts/migrations/2026_11_14_001_evidence_acceptance.sql` — existing untracked migration adds separate candidate and accepted-evidence tables; it was not applied.
- `backend/tests/test_evidence_acceptance_unit.py` — content classification, semantic response safety, and hash/key unit coverage.
- `backend/tests/test_evidence_acceptance_integration.py` — guarded database scenarios for structural/source checks, acceptance outcomes, categories, deduplication, privacy lifecycle, and historical linked evidence; this pass added REVISE lifecycle coverage.
- `backend/tests/test_career_workflow_unit.py` and `backend/tests/test_verification_agent_unit.py` — existing revision-cap tests plus new initial-REVISE routing and unresolved-candidate verification coverage.
- `docs/audits/STAGE_3_4_1_EVIDENCE_ACCEPTANCE_IMPLEMENTATION.md` — this implementation report.

Other pre-existing modified/untracked files in the repository were left untouched.

## Database and evidence lifecycle

The migration creates `user_evidence_candidates` and `user_accepted_evidence`. Candidate rows retain source identity, canonical skill, structural/semantic status, decision reason, and a hash of the evidence span. Accepted rows contain only minimal provenance. A unique constraint on `(user_id, cv_id, skill_id)` prevents repeated evidence from adding more than one credit for a CV and canonical skill. Separate skills from one activity may each be accepted.

There is no backfill that promotes historical `linked` evidence. The effective profile derives `linked` only from the new accepted-evidence table; legacy explicit claims remain eligible for `matched_claimed_only`.

Structural checks run before semantic review and verify canonical skill existence, whitelisted source table, user ownership/source-row existence, nonempty evidence, URL-only rejection, and exact normalized span presence in the supplied redacted CV. Failed structural checks do not call the semantic verifier. Self-report content is rejected; ambiguous activity is not inferred from the source-type label. A separate verifier prompt returns PASS/REVISE/FAIL; unavailable or malformed responses become REVISE. Only the deterministic service can create accepted evidence.

PASS and FAIL/structural rejection clear raw spans after recording the outcome. REVISE spans remain only when the configured workflow has revision capacity for the bounded Evidence Gate recheck. They are cleared after that recheck. If no revision loop/budget is available, the workflow clears the span immediately and preserves the non-accepted REVISE decision. The verifier reports unresolved candidates as REVISE, allowing the existing workflow cap to govern any further handling. API/profile serialization reads decision fields without selecting raw candidate spans; skill-gap output contains provenance references only.

## Integration behavior

Accepted evidence is merged with claims into a canonical, de-duplicated effective profile. Evidence-only entries have `user_skill_id=None`, `claimed_skill=None`, and accepted provenance. The career recommender and skill-gap service pass this effective view to the existing deterministic career-fit function. Thus accepted evidence can produce `matched_evidenced`; claims without accepted evidence can produce `matched_claimed_only`; unsupported required skills remain `missing`; and unnormalized claims remain `unmatched_user_claims`.

Source-specific behavior follows the approved policy: certification title/description can use a deterministic explicit-skill anchor or semantic review; expiry and issuer are not gates; project URLs are never fetched and URL-only evidence is rejected; education/work/project ambiguity is sent for semantic assessment rather than assumed to demonstrate skill.

## Tests and validation

Tests added or updated cover source-label-independent classification, bare self-report, REVISE retention/recheck/cleanup, unresolved-candidate verification, and routing through the configured revision budget. The existing guarded integration scenarios cover the broader acceptance requirements, including evidence-only skills, four gap categories, certification rules, URL-only projects, duplicate suppression, historical evidence, and revision cap.

Executed validation:

- `backend/.venv/Scripts/python.exe -m pytest tests/test_evidence_acceptance_unit.py -q` — **not executed**; interpreter launch failed with `Access is denied` for the configured Python 3.13 executable.
- VS Code test discovery for `test_evidence_acceptance_unit.py` — **not executed**; discovery remained pending and returned no matching test items.
- Static Problems checks for the modified Python implementation and test files — **no errors reported**.

Passed: **0 tests executed**. Failed: **0 test assertions** (the runner did not start). Skipped: **0 tests**. The guarded database integration tests were not run because no safe test-database connection/migration was verified. No live LLM behavior, database integration, migration, or runtime persistence is claimed as verified.

## Frozen-design compliance and limitations

No OKB content, workbook, career taxonomy, career-fit formula/weights, skill-gap categories, B0/B2/B3/F definitions, or C1/C2/C3 definitions were changed in this pass. Technology scoring remains out of scope; no contribution weight or aggregation formula was added. No ground-truth labels were used in prompts or prediction logic.

`career_intelligence_main` was not connected to or modified. No database was connected to, migrated, or written during this pass.

Remaining limitations are test/runtime verification, applying the migration only after the designated evaluation database is independently confirmed, and the Stage 3.4.2 researcher decision on TECHNOLOGY aggregation. No external credential verification or URL fetching is implemented, as required by the approved policy.

## Stage 3.4.2

Stage 3.4.2 remains separate: resolve the researcher-owned TECHNOLOGY aggregation/denominator/contribution decision, implement its binary matching without changing the frozen career-fit formula until approved, and validate against the designated test database. Formal Stage 4 experiments have not started.

## Validation execution addendum (2026-11-14)

The researcher-provided interpreter path was used without recreating the virtual environment. The first direct launch from the restricted shell returned `Access is denied` for the base Python target. An approved elevated execution of the same interpreter succeeded.

Commands actually executed from `backend/`:

- `& '.\.venv\Scripts\python.exe' -m pytest tests/test_evidence_acceptance_unit.py -q` — **12 passed**.
- `& '.\.venv\Scripts\python.exe' -m pytest tests/test_career_workflow_unit.py tests/test_verification_agent_unit.py tests/test_profile_agent_smoke.py tests/test_skill_gap_service_unit.py tests/test_skill_gap_service_smoke.py tests/test_skill_gap_agent_unit.py tests/test_skill_gap_agent_smoke.py tests/test_career_recommendation_agent_smoke.py -q` — **54 passed, 1 failed**, with 1 dependency deprecation warning. Failure: `test_b1_evidence_matching` expected one persisted evidence record, received zero; the profile pipeline logged a SQLAlchemy `ProgrammingError`.

Important execution-safety incident: static inspection after that run found `backend/app/core/db.py::build_database_url()` loads `backend/.env` with `override=False`. The file's effective non-secret settings show loopback host `localhost`, port `5433`, and database `career_intelligence_main`; `CAREER_E2E_ISOLATED_DB_OK` names `career_intelligence_e2e_test`, but the profile smoke test does not use that integration-test guard. Its `test_b1_evidence_matching` calls `us.create_user(...)` before invoking `ProfileAgent`. Therefore the test process was configured to target the main database and likely inserted a synthetic test user before failing. No database query was performed to confirm the actual server identity or the row's persistence, and no cleanup or corrective database action was attempted. It is not accurate to claim that `career_intelligence_main` was untouched; its modification status is **not verified, with a likely synthetic-user insert**. Stop further database-backed tests and obtain researcher direction for safe incident handling.

The guarded evidence integration suite was not run: its fixture requires explicit runtime opt-in and confirms database identity, but its configured safety marker alone does not override `CAREER_DB_NAME=career_intelligence_main`. The migration remains unapplied and unverified against a database. Static review confirms `CREATE TABLE/INDEX IF NOT EXISTS` and unique/FK constraints, but it also declares `ON DELETE CASCADE` from knowledge-base skills to evidence rows; idempotency does not establish compatibility or safety for an existing database.

Counts to date: **66 passed, 1 failed, 0 skipped, 0 blocked test cases in executed commands**. The database integration suite and broader backend suite are **not executed**. The 54 passing cases in the related batch must not be taken as evidence of safe database isolation because the command included a DB-backed profile smoke test. The failure cannot be attributed solely to Stage 3.4.1 versus environment/schema without the hidden `ProgrammingError` details; classify it as **unresolved, likely schema/configuration mismatch**. No live LLM test was run.

Behavioral coverage established by actual execution is limited to the 12 passing evidence unit tests and the passing cases in the related batch; it does not establish database persistence, live semantic review, migration correctness, or the entire 17-item acceptance checklist. The report's earlier statement that the main database was not connected or modified is superseded by this addendum and must not be relied on.

Final validation status: **NOT VERIFIED COMPLETE**. Do not run further tests that construct the application engine until database target selection is explicitly redirected and independently verified as the designated isolated test database. `career_intelligence_main` was not intentionally migrated or directly queried; whether the test process wrote to it is unresolved and likely affected as described above.
