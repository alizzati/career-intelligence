# Phase 3.6.9 Offline Remediation Record

This record closes the concrete findings from the Phase 3.6.8 independent
review. It is an offline remediation record only: no live experiment driver was
executed and no provider, database, migration, cleanup, smoke-test, or ablation
operation was performed.

## EvidenceGate provenance integration

`ExperimentRunner._resolve_llm_client()` and
`ExperimentRunner._instrument_workflow_llm_calls()` now include
`workflow.evidence_gate`. A shared client is wrapped once per logical client
identity, so the workflow, its agents, and EvidenceGate share one provenance
wrapper and retries retain the same `logical_call_id` with separate attempt
records. EvidenceGate's semantic recheck therefore produces the same
`run_id`, `case_id`, `configuration_id`, `stage=workflow`, and
`logical_call_id` provenance as every other CareerWorkflow LLM call.

## Reference-label lineage

Label values are no longer classified by value equality alone. Findings are
interpreted against explicit lineage:

* `frozen_bundle` and `bundle_builder` prompts are
  `pre_prediction_inference_input`.
* `workflow` prompts and post-prediction system outputs are
  `post_prediction_inference_context`.
* Explicit evaluator-only wrappers are `evaluator_only_metadata`.
* Unestablished origin is `unknown_lineage`.

A ground-truth value injected into a pre-prediction inference input is `FAIL`;
the same value in legitimate downstream Skill Gap or Verification context is
`PASS`; evaluator-only metadata is `PASS`; ambiguous origin is `UNKNOWN`.
Forbidden evaluator field names, nested structures, and serialized JSON are
still detected. Provider observations carry lineage from the observed stage,
and mismatch between observation lineage and expected stage lineage is a
correspondence failure.

## Prior-run integrity coverage

The controlled-run driver watches every frozen artifact it consumes before and
after execution, including the scoring service, scoring weights, configuration
definitions, extractor prompt source, subset CSV and manifest, crosswalk CSV and
supporting note, candidate workbook, OKB workbook and prior snapshot, frozen CV
and bundle, and the prior experiment records. The completion gate consumes the
derived `prior_integrity` result directly; a missing or non-`PASS` result blocks
completion instead of relying on a separate pairing annotation.

## Cleanup run ownership

`CleanupObservability` emits `cleanup_run_id`, and batch summaries emit
`cleanup_run_id` plus `cleanup_run_ids`. The driver's cleanup check rejects
missing ownership, stale IDs, contradictory summary IDs, and case/summary
disagreement. Cleanup evidence is accepted only when it belongs to the current
`run_id`.

## Known pre-existing fingerprint discrepancy

Recomputing the canonical bundle fingerprint from the current cached
`frozen_inputs/12.json` with the unchanged `fingerprint_bundle()` implementation
yields `4bd254a76b5157d7a53af063aa84f7d66417a2919dcafffe3d5e8cda67d0c277`.
The prior records and the temporary driver's expected constant use
`e9e465a40b63d342e62d003f86acf94bafb175c977db6e69e9bc4d066df1dbfe`. No frozen
bundle, CV, label, manifest, or OKB record was changed during this remediation;
the cache file hash remains `25fbf7fd7135c73cb698da724c29ebacb45e3c35f45367830cc46904152cf6de`.
This pre-existing discrepancy is left for independent reconciliation and is a
reason to keep the live execution gate closed.

## Residual database verification

Residual database verification is a **live-runtime check**, not an independent
offline completion-gate check. This remediation verifies production code paths,
observation/provenance correlation, run ownership metadata, and fail-closed
decision logic with mocked provider and database boundaries. It does not and
cannot verify the final isolated-database row state offline. Database identity,
write enforcement, and synthetic-user removal must be confirmed only during the
actual controlled live run under its database guard. The live execution gate
remains closed until that live evidence is available.
