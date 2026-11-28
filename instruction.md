# Phase 3.6.8 — Fail-Closed Label Isolation, Provider Observation, and Completion Gate Remediation

Perform targeted OFFLINE-ONLY remediation based on the independent Phase 3.6.7 review.

The current verdict is FAIL. Do not proceed to live execution.

## Primary objective

Correct all four High-severity findings (H1–H4), address Medium findings M1–M3 where feasible, and add meaningful negative tests.

The result must establish evidence-based label isolation and a trustworthy completion gate. Do not merely change status checks or add tests that mirror implementation assumptions.

## A. H1 — Replace count-based observation with correspondence-based evidence

Current defect:
- `observed_calls >= len(current_calls)` can pass without proving that observed provider payloads correspond to actual provenance calls.
- Excess observations currently pass.
- Mutable configuration selection can misattribute calls.

Required remediation:

1. Inspect the actual LLM client, retry wrapper, runner, and provenance lifecycle before choosing the instrumentation point.
2. Establish a stable per-call correlation mechanism between:
   - the actual provider-bound invocation,
   - its configuration and case,
   - its corresponding provenance record.
3. Do not use observation count alone as proof of correspondence.
4. Reject duplicate, missing, excess, orphaned, or cross-attributed observations.
5. Ensure B3 and F cannot share or overwrite each other's attribution.
6. Missing correlation evidence must result in UNKNOWN/INCOMPLETE or FAIL, never PASS.
7. Preserve original provenance and retry semantics. Never fabricate provenance or rewrite historical run IDs to make pairing pass.

A PASS must require a complete, unambiguous correspondence between the relevant observed provider invocations and their expected provenance.

If exact correspondence cannot be implemented safely without a broader architectural change, report the limitation and keep the gate fail-closed.

## B. H2 — Observe every provider-bound path, including retries and bundle construction

The current observer is outside `PacedRetryLLMClient`, and the bundle builder is created before the observer.

Required remediation:

1. Instrument at the lowest common provider-facing boundary, ideally immediately before the actual SDK submission.
2. Ensure every actual provider attempt is observed, including retries—not merely one logical `complete_json()` call.
3. Ensure bundle extraction/building calls are observed too.
4. If frozen-cache reuse is required for the controlled run, retain the existing frozen fingerprint and cache assertions.
5. A cache miss or alternate bundle-building path must either be fully observed or stop the controlled run with INCOMPLETE/FAIL.
6. Do not silently bypass observation when a client is constructed through a different factory or wrapper.
7. Ensure observation does not bypass `database_write_guard == "ENFORCED"` or alter the real workflow's database safety behavior.

Test:
- Normal B3 and F provider calls.
- Multiple retry attempts for one logical call.
- Bundle-builder provider calls.
- Missing observer installation.
- An alternate client path that bypasses the observer.
- Incorrect configuration attribution.
- Observation failure during an otherwise successful provider call.

Do not record raw prompts, CV text, API keys, or personal data in diagnostic artifacts. Record only the minimum correlation metadata and label findings required for validation.

## C. M1/M2 — Strengthen label detection and SHARED_INPUT handling

Review `find_reference_label_keys()` and the provenance rules.

1. Add nested-object and serialized-JSON tests.
2. Add tests for relevant label values without marker keys where reliable detection is possible.
3. Review depth limits and ensure reaching a depth limit cannot silently produce PASS.
4. Unknown or ambiguous structures must produce UNKNOWN/INCOMPLETE if they could contain reference labels.
5. A `SHARED_INPUT` marker must not automatically exempt a payload from label inspection.
6. Verify that a configuration-specific call cannot be misclassified as SHARED_INPUT to reduce the expected observation set.
7. Preserve the distinction between genuinely shared upstream extraction and configuration-specific inference.
8. Any reference label found in shared or configuration-specific provider payloads must cause FAIL.

Do not indiscriminately reject ordinary career predictions or output fields that legitimately contain predicted career labels after inference. Distinguish inference inputs from outputs.

## D. H3 — Make completion gate validate B3 and F independently

`evaluate_driver_completion()` must not trust only the top-level aggregate status.

Require all of the following:

- A valid B3 label-isolation result explicitly marked PASS.
- A valid F label-isolation result explicitly marked PASS.
- Evidence that each result belongs to the current run and expected configuration.
- Complete correspondence evidence for both configurations.
- No duplicate, missing, orphaned, or contradictory observations.

Reject:
- Top-level PASS with missing B3.
- Top-level PASS with missing F.
- Top-level PASS with B3 UNKNOWN or FAIL.
- Top-level PASS with F UNKNOWN or FAIL.
- Stale evidence from a previous run.
- Evidence whose configuration or run ID does not match the current run.

Add direct negative tests for each case.

## E. H4 — Derive prior-run non-overwrite evidence

Remove the hardcoded:

`"new_run_did_not_overwrite_prior": True`

Derive the result from actual execution evidence.

At minimum:
1. Capture the relevant prior-run artifact state before creating the new run output.
2. Verify the new run uses a genuinely fresh output location.
3. Recheck the protected prior-run artifacts after execution preparation.
4. Compare the relevant artifact identities/hashes before and after.
5. Detect missing, modified, or overwritten prior artifacts.
6. Missing baseline or post-check evidence must be UNKNOWN/INCOMPLETE, never PASS.

Do not modify prior artifacts to test this condition.

Add tests for:
- Fresh output and unchanged prior artifacts.
- Existing output-directory collision.
- Prior artifact modified.
- Prior artifact deleted.
- Missing baseline evidence.
- Missing post-check evidence.

The completion gate must require this derived evidence.

## F. M3 — Strengthen cleanup evidence consistency

Retain the strict controlled B3/F cleanup requirements.

Additionally:
1. Verify that the cleanup record emitted by the driver agrees with the original case-level cleanup observability.
2. Reject contradictory `cleanup_status`, `cleanup_verified`, timestamps, errors, or synthetic-user identities.
3. Add direct tests for case-level disagreement, missing timestamp, error type, and NOT_APPLICABLE.
4. Determine whether an independent residual-state check can safely be performed at the final completion point using the existing isolated test database.
5. Do not introduce an additional database connection, SQL operation, or cleanup operation during offline remediation.
6. If independent final-state verification cannot be implemented without a live isolated database, document it explicitly as a runtime limitation. Do not claim independent verification based solely on copied fields.

The controlled B3/F completion gate must remain fail-closed.

## G. Completion gate and regression tests

Trace the actual driver main path.

DONE/PASS must require all applicable conditions:
- B3 complete.
- F complete.
- F verification genuinely completed and not unavailable.
- B3 label isolation PASS.
- F label isolation PASS.
- Complete provider-attempt observation and provenance correspondence.
- No reference-label leakage.
- Cleanup verified and internally consistent.
- Prior-run non-overwrite evidence PASS.
- Pairing and frozen-input integrity PASS.
- Required artifacts exist and are readable.
- Fingerprints match.
- No unresolved integrity warnings.
- Database write guard remains ENFORCED.

Every condition must be derived from execution evidence. Missing or malformed evidence must not default to PASS.

Add negative tests for every completion condition, particularly the H1–H4 cases.

Do not weaken existing tests or remove safety checks to make the suite pass.

## H. Safety and scope

This phase is strictly offline.

- Do not run the live driver.
- Do not call Gemini, any LLM, or external APIs.
- Do not connect to PostgreSQL.
- Do not execute SQL, migrations, cleanup, smoke tests, or ablation runs.
- Do not access or modify `career_intelligence_main`.
- Do not modify frozen CVs, bundles, subset CSV/manifest, OKB snapshots, taxonomy, career definitions, or scoring formulas.
- Do not replace or relabel any CV.
- Preserve all pre-existing user changes.
- Do not reset, stash, discard, restore, or overwrite unrelated work.
- Do not run the full test suite.
- Use the offline guard for relevant tests.

Changes to the temporary controlled driver, relevant production source files, and targeted tests are allowed only where necessary to implement the remediation. Explain every modified file.

## I. Required report

Return:

1. Files modified and exact reasons.
2. The actual provider instrumentation point and why retries/bundle-building cannot bypass it.
3. How each observed provider attempt is correlated with provenance.
4. How B3/F attribution is isolated.
5. How SHARED_INPUT is validated without hiding leakage.
6. How prior-run non-overwrite evidence is derived.
7. Cleanup consistency and any remaining independent-verification limitation.
8. Exact test commands and results.
9. Frozen input, OKB, taxonomy, and scoring hashes before/after.
10. Confirmation that no live LLM/API, database, SQL, migration, cleanup, or ablation was executed.
11. Remaining limitations, explicitly separating offline proof from live-runtime proof.
12. Final verdict:
   - OFFLINE REMEDIATION PASSED — READY FOR INDEPENDENT READ-ONLY REVIEW
   - or NOT READY — REMEDIATION INCOMPLETE

Do not declare readiness merely because tests pass. If any required evidence cannot be established, preserve the fail-closed behavior and report it.