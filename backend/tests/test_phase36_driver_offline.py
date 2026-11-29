"""Focused offline tests for the Phase 3.6.8 fail-closed remediation.

The live driver performs work on import, so these tests extract only its pure
definitions via AST and execute them with stdlib-only dependencies.
"""
from __future__ import annotations

import ast
import collections
import csv
import hashlib
import json
import os
import pathlib
import re
import threading

import pytest


CANONICAL_DRIVER = pathlib.Path(__file__).resolve().parents[1] / "scripts/phase36_live_driver.py"
DRIVER = pathlib.Path(os.environ.get("PHASE36_DRIVER_PATH", str(CANONICAL_DRIVER)))
if not DRIVER.is_file():  # pragma: no cover - explicit override may be unavailable
    pytest.skip("canonical Phase 3.6 driver is not available", allow_module_level=True)
NEEDED_DEFINITIONS = {
    "ObservedScope",
    "missing_record_warning",
    "build_integrity_results",
    "f_verification_payload",
    "sanitized_finding",
    "deterministic_hash",
    "sha256_file",
    "watched_key",
    "capture_artifact_state",
    "evaluate_prior_run_integrity",
    "load_reference_label_values",
    "_path_segments",
    "_infer_lineage_from_path",
    "_effective_lineage",
    "_lineage_from_attempt",
    "_lineage_from_observation",
    "find_reference_label_keys",
    "_finding_is_unknown",
    "_finding_lineage",
    "_expected_stage_lineage",
    "_is_correlated_call",
    "LabelLeakObservingClient",
    "evaluate_reference_label_isolation",
    "evaluate_cleanup_integrity",
    "evaluate_driver_completion",
    "resolve_provider_case_id",
    "configuration_run_lists",
}


def _load_driver_definitions() -> dict:
    tree = ast.parse(DRIVER.read_text(encoding="utf-8"), filename=str(DRIVER))
    nodes = [
        node
        for node in tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef))
        and node.name in NEEDED_DEFINITIONS
    ]
    assert {node.name for node in nodes} == NEEDED_DEFINITIONS
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {
        "BACKEND": pathlib.Path("D:/phase36-unused-backend"),
        "collections": collections,
        "csv": csv,
        "hashlib": hashlib,
        "json": json,
        "pathlib": pathlib,
        "re": re,
        "threading": threading,
        "PRE_PREDICTION_LINEAGE": "pre_prediction_inference_input",
        "POST_PREDICTION_LINEAGE": "post_prediction_inference_context",
        "EVALUATOR_ONLY_LINEAGE": "evaluator_only_metadata",
        "UNKNOWN_LINEAGE": "unknown_lineage",
        "_EVALUATOR_ONLY_MARKERS": frozenset({
            "evaluator_only", "annotator_reference", "reference_metadata",
            "evaluator_metadata",
        }),
        "_POST_PREDICTION_MARKERS": frozenset({
            "target_career_id", "recommendations", "normalized_evaluation_output",
            "raw_structured_output", "verification", "skill_gap", "roadmap",
            "final_result",
        }),
        "_PRE_PREDICTION_MARKERS": frozenset({
            "frozen_bundle", "provider_payload", "input_profile_bundle",
            "system", "user", "prompt",
        }),
    }
    exec(compile(module, str(DRIVER), "exec"), namespace)
    return namespace


RUN_ID = "run-current"
CASE_ID = "12"
PROVIDER_CASE_ID = "cv-8db1b7206dab6578"


def test_canonical_driver_is_repository_owned():
    """The offline suite must exercise the manual entry point in the repository."""
    assert DRIVER.resolve() == CANONICAL_DRIVER.resolve()
    source = DRIVER.read_text(encoding="utf-8")
    assert r"AppData\Local\Temp\opencode" not in source
    assert 'pathlib.Path(__file__).resolve().parents[1]' in source
    assert "load_dotenv(BACKEND / \".env\", override=False)" in source


def test_canonical_driver_does_not_gate_on_prior_bundle_fingerprint():
    """The known prior-run discrepancy must not abort the controlled run."""
    source = DRIVER.read_text(encoding="utf-8")
    assert "assert bundle_fingerprint == EXPECTED_BUNDLE" not in source
    assert '"bundle": {"expected": bundle_fingerprint, "actual": bundle_fingerprint}' in source


def test_canonical_driver_uses_resolved_provider_case_id_for_label_audit():
    source = DRIVER.read_text(encoding="utf-8")
    assert 'provider_case_id = resolve_provider_case_id(results, ("B3", "F"))' in source
    assert "run_id=run_id, case_id=provider_case_id," in source
    assert 'case_id=candidate.candidate_id,\n        extraction=case.get("extraction")' not in source


def test_canonical_driver_emits_configuration_run_id_lists():
    source = DRIVER.read_text(encoding="utf-8")
    assert '"completed_configuration_runs": completed_configuration_runs,' in source
    assert '"failed_configuration_runs": failed_configuration_runs,' in source
    assert '"completed_configuration_runs": report["completed_configuration_runs"],' not in source
    assert '"failed_configuration_runs": report["failed_configuration_runs"],' not in source


def _successful_record(configuration_id: str, *, run_id=RUN_ID, case_id=CASE_ID) -> dict:
    return {
        "configuration_id": configuration_id,
        "run_id": run_id,
        "case_id": case_id,
        "execution_status": "success",
        "persisted": True,
        "database_target": "career_intelligence_e2e_test",
        "database_write_guard": "ENFORCED",
        "duration_ms": 12.5,
        "llm_provider": "fake-provider",
        "llm_model": "fake-model",
        "prompt_identifiers": {"extractor": "fake-sha256"},
        "record_path": f"run_records/{case_id}/{configuration_id}.json",
        "metadata": {},
        "raw_structured_output": {},
        "normalized_evaluation_output": {
            "recommendation": {"ranking": ["C01"], "fit_scores": {"C01": 1.0}},
            "skill_gap": {
                "career_id": "C01",
                "required_skill_status": {"S01": "matched_evidenced"},
                "unmatched_user_claim_keys": [],
            },
            "roadmap": {"items": [{"skill_id": "S01"}]},
            "verification": {"status": "PASS", "first_pass_status": "PASS", "revision_count": 0},
        },
        "final_verification_status": "PASS",
        "verification_invoked": True,
        "verification_completed": True,
        "first_pass_verification_status": "PASS",
        "verification_status": "PASS",
        "verification_unavailable_reason": None,
        "revision_count": 0,
        "verification_revision_count": 0,
        "total_revision_count": 0,
        "evidence_recheck_count": 0,
        "notes": [],
        "llm_call_provenance": [{
            "case_id": case_id,
            "run_id": run_id,
            "configuration_id": configuration_id,
            "stage": "workflow",
            "logical_call_id": f"{configuration_id}-logical-1",
            "retry_count": 0,
            "call_index": 1,
            "system_prompt_sha256": "a" * 64,
            "user_prompt_sha256": "b" * 64,
            "outcome": "success",
        }],
        "historical_shared_input_provenance": [],
    }


def _label_results(*, run_id=RUN_ID, case_id=CASE_ID) -> dict:
    return {
        configuration: {
            "record": _successful_record(configuration, run_id=run_id, case_id=case_id),
            "payload": {"artifact_path": f"{configuration}.json"},
        }
        for configuration in ("B3", "F")
    }


def _observation(
    configuration_id,
    logical_id=None,
    *,
    run_id=RUN_ID,
    case_id=CASE_ID,
    stage="workflow",
    attempt_index=1,
    findings=None,
):
    return {
        "logical_call_id": logical_id or f"{configuration_id}-logical-1",
        "run_id": run_id,
        "case_id": case_id,
        "configuration_id": configuration_id,
        "stage": stage,
        "attempt_index": attempt_index,
        "model": "fake-model",
        "findings": list(findings or []),
    }


def _clean_observations() -> list:
    return [_observation(configuration) for configuration in ("B3", "F")]


def _label_evaluation(namespace, *, observations=None, results=None, **kwargs):
    return namespace["evaluate_reference_label_isolation"](
        {},
        results if results is not None else _label_results(),
        _clean_observations() if observations is None else observations,
        ("B3", "F"),
        run_id=RUN_ID,
        case_id=CASE_ID,
        extraction=kwargs.pop("extraction", {"status": "reused"}),
        **kwargs,
    )


def _completion_inputs(tmp_path, *, run_id=RUN_ID, case_id=CASE_ID):
    cases_dir = tmp_path / "cases"
    records_dir = tmp_path / "run_records"
    snapshots_dir = tmp_path / "_snapshots"
    cases_dir.mkdir()
    records_dir.mkdir()
    snapshots_dir.mkdir()

    case_path = cases_dir / f"{case_id}.json"
    summary_path = tmp_path / "summary.json"
    b3_path = records_dir / "B3.json"
    f_path = records_dir / "F.json"
    okb_path = snapshots_dir / "okb.json"
    for path in (case_path, summary_path, b3_path, f_path, okb_path):
        path.write_text("{}", encoding="utf-8")

    case = {
        "candidate_id": case_id,
        "cv_sha256": "c" * 64,
        "extraction": {"status": "reused"},
        "cleanup_status": "success",
        "cleanup_verified": True,
        "cleanup_error_type": None,
        "cleanup_completed_at": "2026-11-27T00:00:00Z",
        "cleanup_run_id": run_id,
        "cleanup_synthetic_user_ids": [4242],
        "configurations": {
            configuration: {
                "execution_status": "success",
                "record": _successful_record(configuration, run_id=run_id, case_id=case_id),
            }
            for configuration in ("B3", "F")
        },
    }
    summary = {
        "cases": [case],
        "cleanup_run_id": run_id,
        "cleanup_run_ids": [run_id],
        "cleanup_status_counts": {"success": 1, "failed": 0, "not_applicable": 0},
    }
    execution = {
        "candidate_count": 1,
        "configurations": ["B3", "F"],
        "completed_configuration_runs": ["B3", "F"],
        "failed_configuration_runs": [],
        "failed_or_incomplete": [],
        "failed_or_incomplete_count": 0,
    }
    results = {
        configuration: {
            "record": case["configurations"][configuration]["record"],
            "payload": {
                "configuration_id": configuration,
                "persisted": True,
                "database_write_guard": "ENFORCED",
                "execution_status": "success",
                "deterministic_hash": f"hash-{configuration}",
                "artifact_path": str(records_dir / f"{configuration}.json"),
            },
        }
        for configuration in ("B3", "F")
    }
    verification = {
        "verification_invoked": True,
        "verification_completed": True,
        "record_final_status": "PASS",
        "nested_final_status": "PASS",
        "verification_unavailable_reason": None,
        "final_result_downgraded": False,
    }
    pairing = {
        "same_candidate": True,
        "same_cv_sha256": True,
        "same_bundle_fingerprint": True,
        "same_okb_snapshot": True,
        "same_deterministic_hash": True,
        "frozen_artifacts_unchanged": True,
        "new_run_did_not_overwrite_prior": True,
    }
    cleanup = {
        "status": "success",
        "verified": True,
        "error_type": None,
        "completed_at": case["cleanup_completed_at"],
        "run_id": run_id,
        "case_run_id": case["cleanup_run_id"],
        "summary_run_id": summary["cleanup_run_id"],
        "summary_run_ids": summary["cleanup_run_ids"],
        "synthetic_user_ids": [4242],
    }
    artifacts = {
        "output_dir": str(tmp_path),
        "summary_path": str(summary_path),
        "case_paths": [str(case_path)],
        "record_paths": [str(b3_path), str(f_path)],
        "okb_snapshot_artifact": str(okb_path),
    }
    fingerprints = {
        "cv": {"expected": "c" * 64, "actual": "c" * 64},
        "bundle": {"expected": "b" * 64, "actual": "b" * 64},
        "okb": {"expected": "o" * 64, "actual": "o" * 64},
    }
    label_isolation = _label_evaluation(_load_driver_definitions())
    prior_integrity = {
        "status": "PASS",
        "reason": "fresh_output_and_prior_artifacts_unchanged",
        "detail": {
            "baseline_captured": True,
            "post_check_captured": True,
            "fresh_output_directory": True,
            "missing_paths": [],
            "modified_paths": [],
        },
    }
    return {
        "case": case,
        "summary": summary,
        "execution": execution,
        "results": results,
        "verification": verification,
        "pairing": pairing,
        "cleanup": cleanup,
        "artifacts": artifacts,
        "fingerprints": fingerprints,
        "label_isolation": label_isolation,
        "integrity_warnings": [],
        "run_id": run_id,
        "case_id": case_id,
        "prior_integrity": prior_integrity,
    }


def _completion_status(namespace, inputs):
    return namespace["evaluate_driver_completion"](**inputs)


def test_build_integrity_results_reads_successful_records(tmp_path):
    namespace = _load_driver_definitions()
    emitted = []
    case = _completion_inputs(tmp_path)["case"]
    results, warnings = namespace["build_integrity_results"](
        case, lambda stage, payload: emitted.append((stage, payload))
    )
    assert warnings == []
    assert results["B3"]["payload"]["execution_status"] == "success"
    assert results["F"]["payload"]["llm_call_provenance_count"] == 1


def test_missing_record_warning_is_sanitized():
    namespace = _load_driver_definitions()
    warning = namespace["missing_record_warning"]("F", {
        "execution_status": "failed",
        "error_type": "ValidationError",
        "error_stage": "bundle_or_inference",
        "exception_origin": {"exception_type": "ValidationError"},
    })
    assert warning["configuration_id"] == "F"
    assert warning["reason"] == "missing_record"
    assert warning["exception_origin"] == {"exception_type": "ValidationError"}


# --------------------------------------------------------------- completion gate
def test_driver_completion_passes_when_all_required_evidence_exists(tmp_path):
    namespace = _load_driver_definitions()
    outcome = _completion_status(namespace, _completion_inputs(tmp_path))
    assert outcome["status"] == "PASS"
    assert outcome["failed_conditions"] == []
    assert len(outcome["conditions"]) == 12


def test_driver_completion_fails_closed_on_integer_run_counts(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["execution"]["completed_configuration_runs"] = 2
    inputs["execution"]["failed_configuration_runs"] = 0
    outcome = _completion_status(namespace, inputs)
    assert outcome["status"] != "PASS"
    assert "required_executions_completed" in outcome["failed_conditions"]


def test_configuration_run_lists_derive_ids_from_execution_statuses():
    namespace = _load_driver_definitions()
    report = {
        "configurations": ["B3", "F"],
        "cases": [{
            "configurations": {
                "B3": {"execution_status": "success"},
                "F": {"execution_status": "incomplete_output"},
            },
        }],
    }
    completed, failed = namespace["configuration_run_lists"](report)
    assert completed == ["B3"]
    assert failed == ["F"]


def test_driver_completion_rejects_b3_failure(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["case"]["configurations"]["B3"].update({"execution_status": "failed", "record": None})
    inputs["results"]["B3"]["payload"] = None
    inputs["execution"]["failed_configuration_runs"] = ["B3"]
    inputs["execution"]["failed_or_incomplete_count"] = 1
    outcome = _completion_status(namespace, inputs)
    assert outcome["status"] != "PASS"
    assert "no_failed_or_incomplete_configuration" in outcome["failed_conditions"]


def test_driver_completion_rejects_f_failure(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["case"]["configurations"]["F"].update({"execution_status": "failed", "record": None})
    inputs["results"]["F"]["payload"] = None
    inputs["execution"]["failed_configuration_runs"] = ["F"]
    inputs["execution"]["failed_or_incomplete_count"] = 1
    outcome = _completion_status(namespace, inputs)
    assert outcome["status"] != "PASS"
    assert "no_failed_or_incomplete_configuration" in outcome["failed_conditions"]


def test_driver_completion_rejects_unavailable_f_verification(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["verification"].update({
        "record_final_status": "unavailable",
        "verification_unavailable_reason": "semantic provider unavailable",
    })
    outcome = _completion_status(namespace, inputs)
    assert "f_verification_completed" in outcome["failed_conditions"]


def test_driver_completion_rejects_incomplete_f_verification(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["verification"]["verification_completed"] = False
    outcome = _completion_status(namespace, inputs)
    assert "f_verification_completed" in outcome["failed_conditions"]


def test_driver_completion_rejects_pairing_failure(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["pairing"]["same_deterministic_hash"] = False
    outcome = _completion_status(namespace, inputs)
    assert "pairing_and_frozen_input_integrity" in outcome["failed_conditions"]


def test_driver_completion_rejects_cleanup_failure(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["cleanup"]["status"] = "failed"
    inputs["cleanup"]["verified"] = False
    inputs["summary"]["cleanup_status_counts"] = {"success": 0, "failed": 1, "not_applicable": 0}
    outcome = _completion_status(namespace, inputs)
    assert "cleanup_verified_for_controlled_b3f" in outcome["failed_conditions"]


def test_driver_completion_rejects_missing_cleanup_evidence(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["cleanup"] = {}
    outcome = _completion_status(namespace, inputs)
    assert "cleanup_verified_for_controlled_b3f" in outcome["failed_conditions"]


def test_driver_completion_rejects_stale_cleanup_run_evidence(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["cleanup"]["run_id"] = "older-run"
    inputs["case"]["cleanup_run_id"] = "older-run"
    inputs["summary"]["cleanup_run_id"] = "older-run"
    inputs["summary"]["cleanup_run_ids"] = ["older-run"]
    outcome = _completion_status(namespace, inputs)
    assert "cleanup_verified_for_controlled_b3f" in outcome["failed_conditions"]


def test_driver_completion_rejects_missing_required_artifact(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    (tmp_path / "cases" / "12.json").unlink()
    outcome = _completion_status(namespace, inputs)
    assert "required_artifacts_present_and_readable" in outcome["failed_conditions"]


def test_driver_completion_rejects_frozen_fingerprint_mismatch(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["fingerprints"]["okb"]["actual"] = "x" * 64
    outcome = _completion_status(namespace, inputs)
    assert "frozen_fingerprints_match" in outcome["failed_conditions"]


def test_driver_completion_rejects_integrity_warning(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["integrity_warnings"] = [{"reason": "missing_record", "configuration_id": "B3"}]
    outcome = _completion_status(namespace, inputs)
    assert outcome["status"] == "INTEGRITY_WARNING"
    assert outcome["integrity_warning_count"] == 1


def test_driver_completion_rejects_missing_execution_summary(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["summary"] = {}
    inputs["execution"] = {}
    outcome = _completion_status(namespace, inputs)
    assert "execution_summary_present" in outcome["failed_conditions"]


def test_driver_completion_rejects_unverified_not_applicable_cleanup(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["cleanup"].update({"status": "not_applicable", "verified": False})
    outcome = _completion_status(namespace, inputs)
    assert "cleanup_verified_for_controlled_b3f" in outcome["failed_conditions"]


def test_driver_completion_rejects_top_level_label_pass_without_b3(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["label_isolation"]["configurations"].pop("B3")
    outcome = _completion_status(namespace, inputs)
    assert "reference_labels_not_sent_to_inference" in outcome["failed_conditions"]
    assert "provider_attempt_correspondence_complete" in outcome["failed_conditions"]


def test_driver_completion_rejects_top_level_label_pass_without_f(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["label_isolation"]["configurations"].pop("F")
    outcome = _completion_status(namespace, inputs)
    assert "reference_labels_not_sent_to_inference" in outcome["failed_conditions"]


@pytest.mark.parametrize("configuration", ["B3", "F"])
@pytest.mark.parametrize("status", ["UNKNOWN", "FAIL"])
def test_driver_completion_rejects_non_pass_configuration_label_status(tmp_path, configuration, status):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["label_isolation"]["configurations"][configuration]["status"] = status
    outcome = _completion_status(namespace, inputs)
    assert "reference_labels_not_sent_to_inference" in outcome["failed_conditions"]


def test_driver_completion_rejects_stale_label_evidence(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["label_isolation"]["configurations"]["B3"]["run_id"] = "older-run"
    outcome = _completion_status(namespace, inputs)
    assert "reference_labels_not_sent_to_inference" in outcome["failed_conditions"]


def test_driver_completion_rejects_label_evidence_for_wrong_configuration(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["label_isolation"]["configurations"]["F"]["configuration_id"] = "B3"
    outcome = _completion_status(namespace, inputs)
    assert "reference_labels_not_sent_to_inference" in outcome["failed_conditions"]


def test_driver_completion_rejects_label_evidence_for_wrong_case(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["label_isolation"]["configurations"]["F"]["case_id"] = "99"
    outcome = _completion_status(namespace, inputs)
    assert "reference_labels_not_sent_to_inference" in outcome["failed_conditions"]


def test_driver_completion_rejects_missing_correspondence_evidence(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["label_isolation"]["configurations"]["B3"]["correspondence"]["status"] = "UNKNOWN"
    outcome = _completion_status(namespace, inputs)
    assert "provider_attempt_correspondence_complete" in outcome["failed_conditions"]


def test_driver_completion_rejects_missing_prior_integrity_baseline(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["prior_integrity"] = {"status": "INCOMPLETE", "detail": {"baseline_captured": False}}
    outcome = _completion_status(namespace, inputs)
    assert "prior_run_non_overwrite_verified" in outcome["failed_conditions"]


def test_driver_completion_rejects_prior_integrity_failure(tmp_path):
    namespace = _load_driver_definitions()
    inputs = _completion_inputs(tmp_path)
    inputs["prior_integrity"] = {"status": "FAIL", "reason": "prior_artifact_modified"}
    outcome = _completion_status(namespace, inputs)
    assert "prior_run_non_overwrite_verified" in outcome["failed_conditions"]


# ------------------------------------------------------------ label isolation
def test_label_observer_records_attempts_without_payload():
    namespace = _load_driver_definitions()
    observer = namespace["LabelLeakObservingClient"](
        RUN_ID, CASE_ID, lambda payload, lineage: []
    )
    attempt = type(
        "Attempt", (), {
            "logical_call_id": "log-1", "run_id": RUN_ID, "case_id": CASE_ID,
            "configuration_id": "B3", "stage": "workflow", "attempt_index": 2,
            "model": "fake-model",
        }
    )()
    observer.observe_attempt(attempt, {"system": "secret prompt", "user": "private CV"})
    assert observer.observations[0]["attempt_index"] == 2
    assert observer.observations[0]["configuration_id"] == "B3"
    assert observer.observations[0]["input_lineage"] == "post_prediction_inference_context"
    assert "secret prompt" not in json.dumps(observer.observations)
    assert "private CV" not in json.dumps(observer.observations)


def test_reference_label_isolation_passes_for_clean_b3_and_f_payloads():
    namespace = _load_driver_definitions()
    evaluation = _label_evaluation(namespace)
    assert evaluation["status"] == "PASS"
    for configuration in ("B3", "F"):
        entry = evaluation["configurations"][configuration]
        assert entry["status"] == "PASS"
        assert entry["correspondence"]["status"] == "PASS"
        assert entry["findings"] == []


def test_resolve_provider_case_id_uses_persisted_provenance_case_id():
    namespace = _load_driver_definitions()
    results = _label_results(case_id=PROVIDER_CASE_ID)
    assert namespace["resolve_provider_case_id"](results) == PROVIDER_CASE_ID


def test_resolve_provider_case_id_fails_closed_on_conflicting_ids():
    namespace = _load_driver_definitions()
    results = _label_results(case_id=PROVIDER_CASE_ID)
    results["F"]["record"]["llm_call_provenance"][0]["case_id"] = "cv-conflicting"
    assert namespace["resolve_provider_case_id"](results) is None


def test_first_run_case_id_mismatch_reproduces_correspondence_failure():
    namespace = _load_driver_definitions()
    results = _label_results(case_id=PROVIDER_CASE_ID)
    observations = [
        _observation(configuration, case_id=PROVIDER_CASE_ID)
        for configuration in ("B3", "F")
    ]
    evaluation = namespace["evaluate_reference_label_isolation"](
        {}, results, observations, ("B3", "F"),
        run_id=RUN_ID, case_id=CASE_ID, extraction={"status": "reused"},
    )
    assert evaluation["status"] == "FAIL"
    assert evaluation["bundle_findings"] == []
    for configuration in ("B3", "F"):
        entry = evaluation["configurations"][configuration]
        assert entry["status"] == "FAIL"
        assert entry["reason"] == "correspondence_failure"
        assert entry["correspondence"]["expected_attempts"] == 0
        assert any("invalid_correlation" in item for item in entry["findings"])


def test_resolved_provider_case_id_restores_exact_correspondence():
    namespace = _load_driver_definitions()
    results = _label_results(case_id=PROVIDER_CASE_ID)
    observations = [
        _observation(configuration, case_id=PROVIDER_CASE_ID)
        for configuration in ("B3", "F")
    ]
    provider_case_id = namespace["resolve_provider_case_id"](results)
    evaluation = namespace["evaluate_reference_label_isolation"](
        {}, results, observations, ("B3", "F"),
        run_id=RUN_ID, case_id=provider_case_id, extraction={"status": "reused"},
    )
    assert evaluation["status"] == "PASS"
    for configuration in ("B3", "F"):
        entry = evaluation["configurations"][configuration]
        assert entry["status"] == "PASS"
        assert entry["correspondence"]["expected_attempts"] == 1
        assert entry["correspondence"]["observed_attempts"] == 1
        assert entry["findings"] == []


def test_reference_label_isolation_unknown_when_provider_observations_missing():
    namespace = _load_driver_definitions()
    evaluation = _label_evaluation(namespace, observations=[])
    assert evaluation["status"] == "UNKNOWN"
    for configuration in ("B3", "F"):
        assert evaluation["configurations"][configuration]["status"] == "UNKNOWN"
        assert evaluation["configurations"][configuration]["correspondence"]["status"] == "UNKNOWN"


def test_reference_label_isolation_unknown_when_configuration_record_missing():
    namespace = _load_driver_definitions()
    results = _label_results()
    results["F"] = {"record": None, "payload": None}
    evaluation = _label_evaluation(namespace, results=results)
    assert evaluation["status"] == "UNKNOWN"
    assert evaluation["configurations"]["B3"]["status"] == "PASS"
    assert evaluation["configurations"]["F"]["status"] == "UNKNOWN"


def test_reference_label_isolation_detects_label_in_frozen_bundle():
    namespace = _load_driver_definitions()
    results = _label_results()
    evaluation = namespace["evaluate_reference_label_isolation"](
        {"annotator_1": "Software Engineer"}, results, _clean_observations(), ("B3", "F"),
        run_id=RUN_ID, case_id=CASE_ID, extraction={"status": "reused"},
    )
    assert evaluation["status"] == "FAIL"
    assert any("annotator_1" in item for item in evaluation["bundle_findings"])


def test_reference_label_detection_covers_nested_and_serialized_payloads():
    namespace = _load_driver_definitions()
    payload = {
        "outer": [{"inner": {"gold_label": "C03"}}],
        "encoded": json.dumps({"reference_label": "C03"}),
    }
    findings = namespace["find_reference_label_keys"](payload)
    assert any("gold_label" in item for item in findings)
    assert any("reference_label" in item for item in findings)


def test_reference_label_injection_into_pre_prediction_provider_input_fails():
    namespace = _load_driver_definitions()
    findings = namespace["find_reference_label_keys"](
        {"user": "Evaluate this CV for Full-Stack Software Engineer"},
        reference_values=frozenset({"full-stack software engineer"}),
        lineage=namespace["PRE_PREDICTION_LINEAGE"],
    )
    assert any("<reference_value:pre_prediction>" in item for item in findings)


def test_predicted_career_id_in_downstream_skill_gap_context_passes():
    namespace = _load_driver_definitions()
    findings = namespace["find_reference_label_keys"](
        {"target_career_id": "C03", "skill_gap": {"career_id": "C03"}},
        reference_values=frozenset({"c03"}),
        lineage=namespace["POST_PREDICTION_LINEAGE"],
    )
    assert findings == []


def test_predicted_career_name_in_downstream_verification_context_passes():
    namespace = _load_driver_definitions()
    findings = namespace["find_reference_label_keys"](
        {"verification": {"predicted_career": "Data Scientist"}},
        reference_values=frozenset({"data scientist"}),
        lineage=namespace["POST_PREDICTION_LINEAGE"],
    )
    assert findings == []


def test_ground_truth_in_evaluator_only_metadata_passes():
    namespace = _load_driver_definitions()
    findings = namespace["find_reference_label_keys"](
        {"annotator_1": "Data Scientist", "ground_truth": "C03"},
        "evaluator_only.metadata",
        reference_values=frozenset({"data scientist", "c03"}),
        lineage=namespace["EVALUATOR_ONLY_LINEAGE"],
    )
    assert findings == []


def test_ambiguous_label_origin_is_unknown():
    namespace = _load_driver_definitions()
    findings = namespace["find_reference_label_keys"](
        {"payload": "Data Scientist"},
        reference_values=frozenset({"data scientist"}),
    )
    assert any("<reference_value:unknown>" in item for item in findings)
    assert all(namespace["_finding_is_unknown"](item) for item in findings)


def test_shared_bundle_construction_leakage_fails():
    namespace = _load_driver_definitions()
    results = _label_results()
    observations = _clean_observations() + [
        _observation(
            "SHARED_INPUT", "shared-logical-1", stage="bundle_builder",
            findings=["frozen_bundle.annotator_1<reference_value:pre_prediction>"],
        )
    ]
    results["B3"]["record"]["llm_call_provenance"].append({
        "case_id": CASE_ID,
        "run_id": RUN_ID,
        "configuration_id": "SHARED_INPUT",
        "stage": "bundle_builder",
        "logical_call_id": "shared-logical-1",
        "retry_count": 0,
        "call_index": 2,
    })
    results["F"]["record"]["llm_call_provenance"].append(
        dict(results["B3"]["record"]["llm_call_provenance"][-1])
    )
    evaluation = _label_evaluation(
        namespace, observations=observations, results=results,
        extraction={"status": "success"},
    )
    assert evaluation["status"] == "FAIL"
    assert all(
        evaluation["configurations"][config]["status"] == "FAIL"
        for config in ("B3", "F")
    )


def test_reference_label_detection_depth_limit_is_unknown_not_clean():
    namespace = _load_driver_definitions()
    payload = current = {}
    for _ in range(11):
        current["next"] = {}
        current = current["next"]
    current["annotator_1"] = "C03"
    findings = namespace["find_reference_label_keys"](payload)
    assert any("<depth_limit>" in item for item in findings)
    assert namespace["_finding_is_unknown"]("<depth_limit>") is True


def test_reference_label_detection_uninspectable_value_is_unknown():
    namespace = _load_driver_definitions()
    findings = namespace["find_reference_label_keys"]({"blob": b"bytes"})
    assert any("<uninspectable:bytes>" in item for item in findings)


def test_reference_label_isolation_fails_only_affected_configuration():
    namespace = _load_driver_definitions()
    observations = _clean_observations()
    observations[0]["findings"] = ["user<reference_label>"]
    evaluation = _label_evaluation(namespace, observations=observations)
    assert evaluation["status"] == "FAIL"
    assert evaluation["configurations"]["B3"]["status"] == "FAIL"
    assert evaluation["configurations"]["F"]["status"] == "PASS"


def test_reference_label_isolation_validates_shared_input_provenance():
    namespace = _load_driver_definitions()
    results = _label_results()
    for record in (results["B3"]["record"], results["F"]["record"]):
        record["llm_call_provenance"].append({
            "case_id": CASE_ID,
            "run_id": RUN_ID,
            "configuration_id": "SHARED_INPUT",
            "stage": "bundle_builder",
            "logical_call_id": "shared-logical-1",
            "retry_count": 0,
            "call_index": 2,
        })
    observations = _clean_observations() + [
        _observation("SHARED_INPUT", "shared-logical-1", stage="bundle_builder")
    ]
    evaluation = _label_evaluation(
        namespace, observations=observations, results=results,
        extraction={"status": "success"},
    )
    assert evaluation["status"] == "PASS"
    assert evaluation["extraction_status"] == "success"

    leaked = [dict(item) for item in observations]
    leaked[-1]["findings"] = ["user<reference_label>"]
    failed = _label_evaluation(
        namespace, observations=leaked, results=results,
        extraction={"status": "success"},
    )
    assert failed["status"] == "FAIL"
    assert failed["configurations"]["B3"]["status"] == "FAIL"
    assert failed["configurations"]["F"]["status"] == "FAIL"


def test_reference_label_isolation_rejects_misclassified_shared_input_call():
    namespace = _load_driver_definitions()
    results = _label_results()
    results["B3"]["record"]["llm_call_provenance"][0]["configuration_id"] = "SHARED_INPUT"
    evaluation = _label_evaluation(namespace, results=results)
    assert evaluation["status"] != "PASS"
    assert evaluation["configurations"]["B3"]["status"] != "PASS"


def test_reference_label_isolation_accepts_retry_attempt_correspondence():
    namespace = _load_driver_definitions()
    results = _label_results()
    for record in (results["B3"]["record"], results["F"]["record"]):
        record["llm_call_provenance"][0]["retry_count"] = 2
    observations = []
    for configuration in ("B3", "F"):
        for attempt_index in (1, 2, 3):
            observations.append(_observation(
                configuration, f"{configuration}-logical-1", attempt_index=attempt_index
            ))
    evaluation = _label_evaluation(namespace, observations=observations, results=results)
    assert evaluation["status"] == "PASS"
    assert evaluation["configurations"]["B3"]["correspondence"]["observed_attempts"] == 3


def test_reference_label_isolation_rejects_duplicate_attempt():
    namespace = _load_driver_definitions()
    observations = _clean_observations()
    observations.append(_observation("B3"))
    evaluation = _label_evaluation(namespace, observations=observations)
    assert evaluation["status"] == "FAIL"
    assert evaluation["configurations"]["B3"]["correspondence"]["status"] == "FAIL"


def test_reference_label_isolation_rejects_missing_attempt():
    namespace = _load_driver_definitions()
    results = _label_results()
    results["F"]["record"]["llm_call_provenance"][0]["retry_count"] = 1
    evaluation = _label_evaluation(namespace, results=results)
    assert evaluation["status"] == "FAIL"
    assert evaluation["configurations"]["F"]["correspondence"]["status"] == "FAIL"


def test_reference_label_isolation_rejects_excess_observation():
    namespace = _load_driver_definitions()
    observations = _clean_observations() + [
        _observation("B3", "b3-logical-1", attempt_index=2)
    ]
    evaluation = _label_evaluation(namespace, observations=observations)
    assert evaluation["status"] == "FAIL"


def test_reference_label_isolation_rejects_orphan_observation():
    namespace = _load_driver_definitions()
    observations = _clean_observations() + [_observation("B3", "orphan-logical")]
    evaluation = _label_evaluation(namespace, observations=observations)
    assert evaluation["status"] == "FAIL"


def test_reference_label_isolation_rejects_cross_attributed_observation():
    namespace = _load_driver_definitions()
    observations = _clean_observations()
    observations[1]["configuration_id"] = "B3"
    evaluation = _label_evaluation(namespace, observations=observations)
    assert evaluation["status"] == "FAIL"
    assert evaluation["configurations"]["F"]["status"] == "FAIL"


def test_reference_label_isolation_rejects_wrong_run_or_case_observation():
    namespace = _load_driver_definitions()
    for field, value in (("run_id", "old-run"), ("case_id", "99")):
        observations = _clean_observations()
        observations[0][field] = value
        evaluation = _label_evaluation(namespace, observations=observations)
        assert evaluation["status"] == "FAIL"


# ------------------------------------------------------------ cleanup integrity
def _cleanup_success_inputs():
    return (
        {
            "status": "success",
            "verified": True,
            "error_type": None,
            "completed_at": "2026-11-27T00:00:00Z",
            "synthetic_user_ids": [4242],
        },
        {
            "cleanup_status": "success",
            "cleanup_verified": True,
            "cleanup_error_type": None,
            "cleanup_completed_at": "2026-11-27T00:00:00Z",
            "cleanup_synthetic_user_ids": [4242],
        },
        {"cleanup_status_counts": {"success": 1, "failed": 0, "not_applicable": 0}},
    )


def test_cleanup_integrity_accepts_verified_success():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup.update({
        "run_id": RUN_ID,
        "case_run_id": RUN_ID,
        "summary_run_id": RUN_ID,
        "summary_run_ids": [RUN_ID],
    })
    case["cleanup_run_id"] = RUN_ID
    summary.update({"cleanup_run_id": RUN_ID, "cleanup_run_ids": [RUN_ID]})
    evaluation = namespace["evaluate_cleanup_integrity"](
        cleanup, case, summary, run_id=RUN_ID
    )
    assert evaluation["status"] == "PASS"


def test_cleanup_integrity_rejects_missing_run_ownership():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    summary.update({"cleanup_run_id": RUN_ID, "cleanup_run_ids": [RUN_ID]})
    evaluation = namespace["evaluate_cleanup_integrity"](
        cleanup, case, summary, run_id=RUN_ID
    )
    assert evaluation["status"] == "INCOMPLETE"
    assert evaluation["reason"] == "missing_cleanup_run_ownership"


def test_cleanup_integrity_rejects_stale_run_evidence():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup.update({"run_id": "older-run", "case_run_id": "older-run"})
    case["cleanup_run_id"] = "older-run"
    summary.update({"cleanup_run_id": "older-run", "cleanup_run_ids": ["older-run"]})
    evaluation = namespace["evaluate_cleanup_integrity"](
        cleanup, case, summary, run_id=RUN_ID
    )
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "stale_cleanup_run_evidence"


def test_cleanup_integrity_rejects_contradictory_summary_run_evidence():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup.update({
        "run_id": RUN_ID,
        "case_run_id": RUN_ID,
        "summary_run_id": "older-run",
        "summary_run_ids": [RUN_ID],
    })
    case["cleanup_run_id"] = RUN_ID
    summary.update({"cleanup_run_id": "older-run", "cleanup_run_ids": [RUN_ID]})
    evaluation = namespace["evaluate_cleanup_integrity"](
        cleanup, case, summary, run_id=RUN_ID
    )
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "contradictory_cleanup_run_evidence"


def test_cleanup_integrity_rejects_case_run_id_disagreement():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup.update({
        "run_id": RUN_ID, "case_run_id": "older-run",
        "summary_run_id": RUN_ID, "summary_run_ids": [RUN_ID],
    })
    case["cleanup_run_id"] = "older-run"
    summary.update({"cleanup_run_id": RUN_ID, "cleanup_run_ids": [RUN_ID]})
    evaluation = namespace["evaluate_cleanup_integrity"](
        cleanup, case, summary, run_id=RUN_ID
    )
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "cleanup_run_id_disagrees_with_case"


def test_cleanup_integrity_rejects_failed_cleanup():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup.update({"status": "failed", "verified": False, "error_type": "RuntimeError"})
    summary["cleanup_status_counts"] = {"success": 0, "failed": 1, "not_applicable": 0}
    assert namespace["evaluate_cleanup_integrity"](cleanup, case, summary)["status"] == "FAIL"


def test_cleanup_integrity_rejects_missing_evidence():
    namespace = _load_driver_definitions()
    evaluation = namespace["evaluate_cleanup_integrity"]({}, {}, {})
    assert evaluation["status"] == "INCOMPLETE"


def test_cleanup_integrity_rejects_not_applicable():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup.update({"status": "not_applicable", "verified": False})
    evaluation = namespace["evaluate_cleanup_integrity"](cleanup, case, summary)
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "unverified_not_applicable"


def test_cleanup_integrity_rejects_case_level_disagreement():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    case["cleanup_status"] = "failed"
    evaluation = namespace["evaluate_cleanup_integrity"](cleanup, case, summary)
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "cleanup_not_verified"


def test_cleanup_integrity_rejects_emitted_field_disagreement():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup["verified"] = False
    evaluation = namespace["evaluate_cleanup_integrity"](cleanup, case, summary)
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "cleanup_not_verified"


def test_cleanup_integrity_rejects_missing_timestamp():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup["completed_at"] = None
    evaluation = namespace["evaluate_cleanup_integrity"](cleanup, case, summary)
    assert evaluation["status"] == "INCOMPLETE"
    assert evaluation["reason"] == "missing_cleanup_completion"


def test_cleanup_integrity_rejects_error_type():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    cleanup["error_type"] = "RuntimeError"
    evaluation = namespace["evaluate_cleanup_integrity"](cleanup, case, summary)
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "cleanup_error"


def test_cleanup_integrity_rejects_synthetic_user_identity_disagreement():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    case["cleanup_synthetic_user_ids"] = [999]
    evaluation = namespace["evaluate_cleanup_integrity"](cleanup, case, summary)
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "synthetic_user_identity_disagrees"


def test_cleanup_integrity_rejects_summary_disagreement():
    namespace = _load_driver_definitions()
    cleanup, case, summary = _cleanup_success_inputs()
    summary["cleanup_status_counts"] = {"success": 0, "failed": 0, "not_applicable": 1}
    evaluation = namespace["evaluate_cleanup_integrity"](cleanup, case, summary)
    assert evaluation["status"] == "FAIL"
    assert evaluation["reason"] == "summary_reports_unclean_cleanup"


# ------------------------------------------------------- prior-run non-overwrite
def test_prior_run_integrity_accepts_fresh_output_with_unchanged_artifacts(tmp_path):
    namespace = _load_driver_definitions()
    prior_root = tmp_path / "prior"
    prior_root.mkdir()
    baseline = {"a": "x" * 64, "b": "y" * 64}
    outcome = namespace["evaluate_prior_run_integrity"](
        baseline=baseline, post_check=dict(baseline),
        output_dir=tmp_path / "new-run", prior_root=prior_root,
        fresh_output_directory=True,
    )
    assert outcome["status"] == "PASS"


def test_prior_run_integrity_rejects_output_collision(tmp_path):
    namespace = _load_driver_definitions()
    prior_root = tmp_path / "prior"
    prior_root.mkdir()
    baseline = {"a": "x" * 64}
    outcome = namespace["evaluate_prior_run_integrity"](
        baseline=baseline, post_check=dict(baseline),
        output_dir=tmp_path / "new-run", prior_root=prior_root,
        fresh_output_directory=False,
    )
    assert outcome["status"] == "FAIL"
    assert outcome["reason"] == "output_directory_collision"


def test_prior_run_integrity_rejects_output_inside_prior(tmp_path):
    namespace = _load_driver_definitions()
    prior_root = tmp_path / "prior"
    prior_root.mkdir()
    baseline = {"a": "x" * 64}
    outcome = namespace["evaluate_prior_run_integrity"](
        baseline=baseline, post_check=dict(baseline),
        output_dir=prior_root / "new-run", prior_root=prior_root,
        fresh_output_directory=True,
    )
    assert outcome["status"] == "FAIL"
    assert outcome["reason"] == "new_output_inside_prior_run"


def test_prior_run_integrity_rejects_modified_artifact(tmp_path):
    namespace = _load_driver_definitions()
    prior_root = tmp_path / "prior"
    prior_root.mkdir()
    outcome = namespace["evaluate_prior_run_integrity"](
        baseline={"a": "x" * 64}, post_check={"a": "z" * 64},
        output_dir=tmp_path / "new-run", prior_root=prior_root,
        fresh_output_directory=True,
    )
    assert outcome["status"] == "FAIL"
    assert outcome["reason"] == "prior_artifact_modified"


def test_prior_run_integrity_rejects_deleted_artifact(tmp_path):
    namespace = _load_driver_definitions()
    prior_root = tmp_path / "prior"
    prior_root.mkdir()
    outcome = namespace["evaluate_prior_run_integrity"](
        baseline={"a": "x" * 64}, post_check={"a": None},
        output_dir=tmp_path / "new-run", prior_root=prior_root,
        fresh_output_directory=True,
    )
    assert outcome["status"] == "FAIL"
    assert outcome["reason"] == "prior_artifact_missing"


@pytest.mark.parametrize("missing_key", ["baseline", "post_check"])
def test_prior_run_integrity_missing_evidence_is_incomplete(tmp_path, missing_key):
    namespace = _load_driver_definitions()
    prior_root = tmp_path / "prior"
    prior_root.mkdir()
    baseline = {} if missing_key == "baseline" else {"a": "x" * 64}
    post_check = {} if missing_key == "post_check" else {"a": "x" * 64}
    outcome = namespace["evaluate_prior_run_integrity"](
        baseline=baseline, post_check=post_check,
        output_dir=tmp_path / "new-run", prior_root=prior_root,
        fresh_output_directory=True,
    )
    assert outcome["status"] == "INCOMPLETE"


def test_capture_artifact_state_marks_missing_files(tmp_path):
    namespace = _load_driver_definitions()
    existing = tmp_path / "ok.json"
    existing.write_text("{}", encoding="utf-8")
    missing = tmp_path / "missing.json"
    state = namespace["capture_artifact_state"]([existing, missing])
    assert state[str(existing)] == hashlib.sha256(b"{}").hexdigest()
    assert state[str(missing)] is None
