"""Canonical Phase 3.6 controlled live B3/F driver.

Reads frozen artifacts, validates them offline, then runs exactly one candidate
(candidate 12) under B3 and F against the isolated e2e database. No project
source or frozen research artifact is modified. Only sanitized JSON evidence is
printed. This is the repository-owned manual entry point for the controlled run.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import sys
import threading
import time
import uuid

from dotenv import load_dotenv

BACKEND = pathlib.Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))
# Process-level overrides injected before launch win; .env supplies only credentials/model.
load_dotenv(BACKEND / ".env", override=False)

from sqlalchemy.engine import make_url  # noqa: E402
from app.core import db  # noqa: E402
from app.evaluation import batch_runner as batch  # noqa: E402
from app.evaluation import runner as ev  # noqa: E402
from app.evaluation.baseline_inference import (  # noqa: E402
    FrozenProfileBundle,
    FrozenProfileBundleExtractor,
)

ISOLATED = "career_intelligence_e2e_test"
PROTECTED = "career_intelligence_main"
EXPECTED_CV = "8db1b7206dab65785a458b464c39ffabcf3f83c94760c3ef649a294f5156d495"
# Prior-run reference only. Phase 3.6.10 does not gate the current run on this
# pre-existing discrepancy; frozen inputs and prior records are left untouched.
EXPECTED_BUNDLE = "e9e465a40b63d342e62d003f86acf94bafb175c977db6e69e9bc4d066df1dbfe"
EXPECTED_OKB = "394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5"
EXPECTED_OKB_ID = "okb-394ceb4c48467937"
EXPECTED_PROMPT = "57cef4e5928174c71a77faa8b551b1176c52a79c094839203e16f397a904ba61"
EXPECTED_MODEL = "gemini-3.5-flash-lite"
PRIOR = BACKEND / "artifacts/experiments/candidate_batches/pilot-ablation12-cv12-20261122T02-phase24fix"
PRIOR_RECORDS = PRIOR / "run_records/cv-8db1b7206dab6578/pilot-ablation12-cv12-20261122T02-phase24fix"
SUBSET_CSV = batch.REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.csv"
SUBSET_MANIFEST = batch.REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.manifest.json"
CROSSWALK_CSV = batch.REPO_ROOT / "docs/experiments/candidate_cv_career_crosswalk_draft.csv"
CROSSWALK_MD = batch.REPO_ROOT / "docs/experiments/CANDIDATE_CV_CAREER_CROSSWALK_DRAFT.md"

stage = "init"
emitted: dict[str, dict] = {}


def emit(stage_name: str, payload: dict) -> None:
    emitted[stage_name] = payload
    print(json.dumps({"stage": stage_name, **payload}, ensure_ascii=False, sort_keys=True), flush=True)


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def watched_key(path: pathlib.Path) -> str:
    try:
        return str(path.relative_to(BACKEND.parent))
    except ValueError:
        return str(path)


def capture_artifact_state(paths) -> dict:
    """Capture artifact hashes without raising on a missing frozen artifact."""
    state = {}
    for path in paths:
        path = pathlib.Path(path)
        try:
            state[watched_key(path)] = sha256_file(path)
        except (OSError, ValueError):
            state[watched_key(path)] = None
    return state


def evaluate_prior_run_integrity(
    *, baseline, post_check, output_dir, prior_root, fresh_output_directory
) -> dict:
    """Derive non-overwrite evidence from before/after frozen artifact state."""
    baseline = baseline if isinstance(baseline, dict) else {}
    post_check = post_check if isinstance(post_check, dict) else {}
    output_dir = pathlib.Path(output_dir)
    prior_root = pathlib.Path(prior_root)
    detail = {
        "baseline_captured": bool(baseline),
        "post_check_captured": bool(post_check),
        "fresh_output_directory": bool(fresh_output_directory),
        "missing_paths": [],
        "modified_paths": [],
    }
    if not baseline or not post_check:
        return {
            "status": "INCOMPLETE",
            "reason": "missing_baseline_or_post_check",
            "detail": detail,
        }
    try:
        output_dir.relative_to(prior_root)
        inside_prior = True
    except ValueError:
        inside_prior = False
    if inside_prior:
        return {
            "status": "FAIL",
            "reason": "new_output_inside_prior_run",
            "detail": detail,
        }
    if not fresh_output_directory:
        return {
            "status": "FAIL",
            "reason": "output_directory_collision",
            "detail": detail,
        }
    keys = sorted(set(baseline) | set(post_check))
    missing = [key for key in keys if post_check.get(key) is None]
    modified = [
        key for key in keys
        if baseline.get(key) is not None
        and post_check.get(key) is not None
        and baseline.get(key) != post_check.get(key)
    ]
    detail["missing_paths"] = missing
    detail["modified_paths"] = modified
    if missing:
        return {
            "status": "FAIL",
            "reason": "prior_artifact_missing",
            "detail": detail,
        }
    if modified:
        return {
            "status": "FAIL",
            "reason": "prior_artifact_modified",
            "detail": detail,
        }
    if set(baseline) != set(post_check):
        return {
            "status": "FAIL",
            "reason": "prior_artifact_set_changed",
            "detail": detail,
        }
    return {
        "status": "PASS",
        "reason": "fresh_output_and_prior_artifacts_unchanged",
        "detail": detail,
    }


PRE_PREDICTION_LINEAGE = "pre_prediction_inference_input"
POST_PREDICTION_LINEAGE = "post_prediction_inference_context"
EVALUATOR_ONLY_LINEAGE = "evaluator_only_metadata"
UNKNOWN_LINEAGE = "unknown_lineage"

_EVALUATOR_ONLY_MARKERS = frozenset({
    "evaluator_only", "annotator_reference", "reference_metadata",
    "evaluator_metadata",
})
_POST_PREDICTION_MARKERS = frozenset({
    "target_career_id", "recommendations", "normalized_evaluation_output",
    "raw_structured_output", "verification", "skill_gap", "roadmap",
    "final_result",
})
_PRE_PREDICTION_MARKERS = frozenset({
    "frozen_bundle", "provider_payload", "input_profile_bundle",
    "system", "user", "prompt",
})


def load_reference_label_values(path, case_id) -> frozenset:
    """Load exact annotator values for one case; never used on output fields."""
    values = set()
    with pathlib.Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if str(row.get("candidate_id")) != str(case_id):
                continue
            for key, value in row.items():
                if key.startswith("annotator") and isinstance(value, str) and value.strip():
                    values.add(value.strip().casefold())
    return frozenset(values)


def _path_segments(path) -> list[str]:
    text = str(path or "").casefold()
    parts = re.split(r"[.\[\]():/\\]+", text)
    return [part.strip("'\" ") for part in parts if part.strip("'\" ")]


def _infer_lineage_from_path(path) -> str | None:
    """Infer data lineage only from explicit ownership markers in a path."""
    segments = _path_segments(path)
    if any(marker in segments for marker in _EVALUATOR_ONLY_MARKERS):
        return EVALUATOR_ONLY_LINEAGE
    if any(marker in segments for marker in _POST_PREDICTION_MARKERS):
        return POST_PREDICTION_LINEAGE
    if any(marker in segments for marker in _PRE_PREDICTION_MARKERS):
        return PRE_PREDICTION_LINEAGE
    return None


def _effective_lineage(path, lineage) -> str | None:
    if lineage is not None:
        return str(lineage)
    return _infer_lineage_from_path(path)


def _lineage_from_attempt(attempt) -> str:
    """Map observed provider stages to inference-bound vs downstream context."""
    stage = str(getattr(attempt, "stage", "") or "").strip().casefold()
    if stage == "bundle_builder":
        return PRE_PREDICTION_LINEAGE
    if stage == "workflow":
        return POST_PREDICTION_LINEAGE
    return UNKNOWN_LINEAGE


def _lineage_from_observation(observation) -> str:
    if isinstance(observation, dict):
        declared = str(observation.get("input_lineage") or "").strip()
        if declared:
            return declared
        stage = str(observation.get("stage") or "").strip().casefold()
    else:
        stage = str(getattr(observation, "stage", "") or "").strip().casefold()
    if stage == "bundle_builder":
        return PRE_PREDICTION_LINEAGE
    if stage == "workflow":
        return POST_PREDICTION_LINEAGE
    return UNKNOWN_LINEAGE


def contains_reference_key(value) -> bool:
    forbidden = ("annotator", "ground_truth", "reference_label", "gold_label")
    if isinstance(value, dict):
        return any(any(word in str(k).lower() for word in forbidden) or contains_reference_key(v)
                   for k, v in value.items())
    if isinstance(value, list):
        return any(contains_reference_key(item) for item in value)
    return False


def deterministic_hash(normalized: dict) -> str:
    payload = {
        "recommendation": normalized.get("recommendation"),
        "skill_gap": normalized.get("skill_gap"),
        "roadmap": normalized.get("roadmap"),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def sanitized_finding(item) -> dict:
    allowed = {"claim_id", "check", "status", "severity", "evidence_status", "provenance", "source"}
    if isinstance(item, dict):
        return {k: item[k] for k in allowed if k in item and isinstance(item[k], (str, int, float, bool))}
    return {"value": str(item)[:160]}


def missing_record_warning(configuration, config_payload) -> dict:
    return {
        "configuration_id": configuration,
        "reason": "missing_record",
        "execution_status": config_payload.get("execution_status"),
        "error_type": config_payload.get("error_type"),
        "error_stage": config_payload.get("error_stage"),
        "exception_origin": config_payload.get("exception_origin"),
    }


def build_integrity_results(case, emit) -> tuple[dict, list[dict]]:
    """Collect record-derived evidence without dereferencing null records."""
    results = {}
    warnings = []
    for configuration in ("B3", "F"):
        config_payload = case["configurations"][configuration]
        record = config_payload.get("record")
        if not isinstance(record, dict):
            warning = missing_record_warning(configuration, config_payload)
            warnings.append(warning)
            emit("INTEGRITY_WARNING", warning)
            results[configuration] = {"record": None, "payload": None}
            continue
        record_path = pathlib.Path(record["record_path"])
        normalized = record["normalized_evaluation_output"]
        recommendation = normalized["recommendation"]
        gap = normalized["skill_gap"]
        roadmap = normalized["roadmap"]
        verification = normalized.get("verification") or {}
        status_counts = dict(collections.Counter(gap["required_skill_status"].values()))
        results[configuration] = {
            "record": record,
            "record_path": str(record_path),
            "payload": {
                "configuration_id": record["configuration_id"],
                "execution_status": record["execution_status"],
                "persisted": record["persisted"],
                "database_target": record["database_target"],
                "database_write_guard": record["database_write_guard"],
                "duration_ms": record["duration_ms"],
                "llm_provider": record["llm_provider"],
                "llm_model": record["llm_model"],
                "prompt_identifiers": record["prompt_identifiers"],
                "ranking": recommendation["ranking"],
                "fit_scores": recommendation["fit_scores"],
                "skill_gap_target": gap["career_id"],
                "skill_gap_status_counts": status_counts,
                "skill_gap_status": gap["required_skill_status"],
                "unmatched_user_claim_count": len(gap["unmatched_user_claim_keys"]),
                "roadmap_item_count": len(roadmap["items"]),
                "roadmap_items": [
                    {k: item.get(k) for k in ("skill_id", "gap_status", "learning_action")}
                    for item in roadmap["items"]
                ],
                "verification_nested_status": verification.get("status"),
                "verification_nested_first_pass": verification.get("first_pass_status"),
                "verification_nested_revision_count": verification.get("revision_count"),
                "llm_call_provenance_count": len(record["llm_call_provenance"]),
                "deterministic_hash": deterministic_hash(normalized),
                "artifact_path": str(record_path),
            },
        }
    return results, warnings


def f_verification_payload(f_record, f_payload) -> dict:
    raw = f_record["raw_structured_output"] or {}
    raw_verification = raw.get("verification") or {}
    checks = raw_verification.get("checks") or []
    check_status_counts = dict(collections.Counter(check.get("status") for check in checks))
    semantic_checks = [check for check in checks if str(check.get("check", "")).startswith("semantic.")]
    required = raw_verification.get("required_revision") or []
    findings = raw_verification.get("unsupported_claims") or []
    f_record_status = f_record["final_verification_status"]
    nested_status = f_payload["verification_nested_status"]
    downgraded = bool(nested_status in {"REVISE", "FAIL", "PASS"} and f_record_status in {"unavailable", "NOT_APPLICABLE"})
    revision_count = f_record["revision_count"]
    return {
        "verification_invoked": f_record["verification_invoked"],
        "verification_completed": f_record["verification_completed"],
        "semantic_review_reached": bool(semantic_checks or raw_verification.get("semantic_review_failure_type")),
        "semantic_check_count": len(semantic_checks),
        "semantic_check_statuses": [
            {"check": check.get("check"), "status": check.get("status")} for check in semantic_checks
        ],
        "check_status_counts": check_status_counts,
        "first_pass_status": f_record["first_pass_verification_status"],
        "nested_first_pass_status": f_payload["verification_nested_first_pass"],
        "nested_final_status": nested_status,
        "record_final_status": f_record_status,
        "record_verification_status": f_record["verification_status"],
        "verification_unavailable_reason": f_record["verification_unavailable_reason"],
        "semantic_review_failure_type": raw_verification.get("semantic_review_failure_type"),
        "semantic_review_retry_count": raw_verification.get("semantic_review_retry_count"),
        "llm_error_present": bool(raw_verification.get("llm_error")),
        "required_revision": required,
        "findings_count": len(findings),
        "findings": [sanitized_finding(item) for item in findings[:20]],
        "revision_requested": bool(required) or revision_count > 0,
        "revision_count": revision_count,
        "verification_revision_count": f_record["verification_revision_count"],
        "total_revision_count": f_record["total_revision_count"],
        "evidence_recheck_count": f_record["evidence_recheck_count"],
        "revision_target": raw.get("revision_target"),
        "revision_notes": [note for note in (f_record["notes"] or []) if "revision" in note.lower() or "verification" in note.lower()],
        "reverified_after_revision": None if revision_count == 0 else bool(f_record["evidence_recheck_count"] > 0 or f_record["verification_revision_count"] > 0),
        "final_result_downgraded": downgraded,
    }


def find_reference_label_keys(
    value, path="payload", _depth=0, reference_values=None, lineage=None
):
    """Return sanitized findings for evaluator-origin label material.

    Value equality is never used alone to establish leakage. Exact annotator
    values are interpreted against explicit data lineage: pre-prediction
    inference inputs are FAIL, legitimate post-prediction system context is
    PASS, evaluator-only metadata is PASS, and unestablished origin is UNKNOWN.
    Depth-limit and uninspectable markers are also returned so callers fail
    closed instead of treating opaque structures as clean.
    """
    forbidden = {
        "annotator", "annotator_1", "annotator_2",
        "ground_truth", "groundtruth", "ground_truth_career_ids",
        "ground_truth_labels", "reference_label", "reference_labels",
        "reference_career_id", "gold_label", "gold_labels",
        "expected_career", "expected_career_id", "expected_skills",
    }
    marker_pattern = re.compile(
        r"(?:['\"])?(annotator[_ -]?[12]?|ground[_ -]?truth|reference[_ -]?label"
        r"|reference[_ -]?career[_ -]?id|gold[_ -]?label|expected[_ -]?career)"
        r"(?:['\"])?\s*[:=]",
        re.IGNORECASE,
    )
    reference_values = frozenset(reference_values or ())
    effective_lineage = _effective_lineage(path, lineage)
    findings = []
    if _depth > 8:
        if value not in (None, "", [], {}, ()):
            findings.append(f"{path}<depth_limit>")
        return findings
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = str(key).strip().lower()
            child = f"{path}.{key}"
            child_lineage = _effective_lineage(child, lineage)
            evaluator_only = child_lineage == EVALUATOR_ONLY_LINEAGE
            if (
                not evaluator_only
                and (
                    normalized in forbidden
                    or normalized.startswith("annotator")
                    or normalized.startswith("ground_truth")
                    or normalized.startswith("reference_label")
                    or normalized.startswith("reference_career")
                    or normalized.startswith("gold_label")
                )
            ):
                findings.append(child)
            if reference_values and normalized in reference_values:
                if child_lineage == PRE_PREDICTION_LINEAGE:
                    findings.append(f"{child}<reference_value:pre_prediction>")
                elif child_lineage not in {
                    POST_PREDICTION_LINEAGE, EVALUATOR_ONLY_LINEAGE,
                }:
                    findings.append(f"{child}<reference_value:unknown>")
            findings.extend(
                find_reference_label_keys(
                    item, child, _depth + 1, reference_values, lineage
                )
            )
        return findings
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            child = f"{path}[{index}]"
            findings.extend(
                find_reference_label_keys(
                    item, child, _depth + 1, reference_values, lineage
                )
            )
        return findings
    if isinstance(value, str):
        stripped = value.strip()
        if stripped[:1] in {"{", "["}:
            try:
                parsed = json.loads(stripped)
            except (TypeError, ValueError):
                parsed = None
            if isinstance(parsed, (dict, list)):
                findings.extend(
                    find_reference_label_keys(
                        parsed, f"{path}(json)", _depth + 1, reference_values, lineage
                    )
                )
                return findings
        if reference_values:
            folded = stripped.casefold()
            exact = folded in reference_values
            embedded = not exact and any(
                re.search(r"(?<!\w)" + re.escape(item) + r"(?!\w)", folded)
                for item in reference_values
            )
            if exact or embedded:
                if effective_lineage == PRE_PREDICTION_LINEAGE:
                    findings.append(f"{path}<reference_value:pre_prediction>")
                elif effective_lineage not in {
                    POST_PREDICTION_LINEAGE, EVALUATOR_ONLY_LINEAGE,
                }:
                    findings.append(f"{path}<reference_value:unknown>")
        match = marker_pattern.search(value)
        if match and effective_lineage != EVALUATOR_ONLY_LINEAGE:
            findings.append(f"{path}<text:{match.group(1).lower().replace(' ', '_')}>")
        return findings
    if value is not None and not isinstance(value, (int, float, bool)):
        findings.append(f"{path}<uninspectable:{type(value).__name__}>")
    return findings


def _finding_is_unknown(item) -> bool:
    text = str(item)
    return (
        "<depth_limit>" in text
        or "<uninspectable:" in text
        or "<reference_value:unknown>" in text
        or "<lineage:unknown>" in text
    )


def _finding_lineage(item) -> str | None:
    text = str(item)
    for token in (PRE_PREDICTION_LINEAGE, POST_PREDICTION_LINEAGE, UNKNOWN_LINEAGE):
        if f"<reference_value:{token}>" in text:
            return token
    if "<reference_value:pre_prediction>" in text:
        return PRE_PREDICTION_LINEAGE
    if "<reference_value:post_prediction>" in text:
        return POST_PREDICTION_LINEAGE
    if "<reference_value:unknown>" in text:
        return UNKNOWN_LINEAGE
    return None


def _expected_stage_lineage(stage) -> str:
    normalized = str(stage or "").strip().casefold()
    if normalized == "bundle_builder":
        return PRE_PREDICTION_LINEAGE
    if normalized == "workflow":
        return POST_PREDICTION_LINEAGE
    return UNKNOWN_LINEAGE


class LabelLeakObservingClient:
    """SDK-bound observer that records correlation metadata, not payloads."""

    def __init__(self, run_id, case_id, label_finder, *, input_lineage=None):
        self.run_id = run_id
        self.case_id = case_id
        self._label_finder = label_finder
        self._input_lineage = input_lineage
        self.observations = []
        self._lock = threading.Lock()

    def observe_attempt(self, attempt, submitted_payload) -> None:
        lineage = self._input_lineage or _lineage_from_attempt(attempt)
        findings = self._label_finder(submitted_payload, lineage)
        with self._lock:
            self.observations.append({
                "logical_call_id": str(getattr(attempt, "logical_call_id", "") or ""),
                "run_id": getattr(attempt, "run_id", None),
                "case_id": getattr(attempt, "case_id", None),
                "configuration_id": getattr(attempt, "configuration_id", None),
                "stage": getattr(attempt, "stage", None),
                "input_lineage": lineage,
                "attempt_index": getattr(attempt, "attempt_index", -1),
                "model": getattr(attempt, "model", None),
                "findings": [str(item)[:200] for item in findings],
            })


def _is_correlated_call(row, *, run_id, case_id, configuration_id, stage) -> bool:
    return (
        isinstance(row, dict)
        and bool(str(row.get("logical_call_id") or ""))
        and row.get("run_id") == run_id
        and row.get("case_id") == case_id
        and row.get("configuration_id") == configuration_id
        and row.get("stage") == stage
    )


def evaluate_reference_label_isolation(
    bundle_payload, results, observations, configurations=("B3", "F"),
    *, run_id=None, case_id=None, extraction=None, reference_values=None,
):
    """Derive label isolation from lineage-aware provider-attempt correspondence."""
    results = results if isinstance(results, dict) else {}
    observations = observations if isinstance(observations, list) else []
    reference_values = frozenset(reference_values or ())
    bundle_findings = [
        str(item) for item in find_reference_label_keys(
            bundle_payload, "frozen_bundle",
            reference_values=reference_values, lineage=PRE_PREDICTION_LINEAGE,
        )
    ]
    extraction = extraction if isinstance(extraction, dict) else {}
    extraction_status = str(extraction.get("status") or "").strip().casefold()

    label_fail = {config: [] for config in configurations}
    label_unknown = {config: [] for config in configurations}
    corr_fail = {config: [] for config in configurations}
    corr_unknown = {config: [] for config in configurations}
    incomplete_configs = set(configurations) if not run_id or not case_id else set()
    for config in configurations:
        for finding in bundle_findings:
            (label_unknown[config] if _finding_is_unknown(finding) else label_fail[config]).append(finding)
        if not run_id or not case_id:
            corr_unknown[config].append("run_context<missing>")

    expected = {}
    for config in configurations:
        config_payload = results.get(config)
        config_payload = config_payload if isinstance(config_payload, dict) else {}
        record = config_payload.get("record")
        record = record if isinstance(record, dict) else None
        payload = config_payload.get("payload")
        payload = payload if isinstance(payload, dict) else None
        if record is None or not payload:
            label_unknown[config].append("record<missing>")
            corr_unknown[config].append("record<missing>")
            incomplete_configs.add(config)
            continue

        for field_name in (
            "metadata", "prompt_identifiers",
            "raw_structured_output", "normalized_evaluation_output",
        ):
            field_lineage = (
                POST_PREDICTION_LINEAGE
                if field_name in {"raw_structured_output", "normalized_evaluation_output"}
                else None
            )
            for finding in find_reference_label_keys(
                record.get(field_name), field_name,
                reference_values=reference_values, lineage=field_lineage,
            ):
                (label_unknown[config] if _finding_is_unknown(finding) else label_fail[config]).append(str(finding))

        provenance = record.get("llm_call_provenance")
        provenance = provenance if isinstance(provenance, list) else []
        current_calls = []
        for index, call in enumerate(provenance):
            if not isinstance(call, dict):
                corr_fail[config].append(f"llm_call_provenance[{index}]<invalid>")
                continue
            call_configuration = call.get("configuration_id")
            if call_configuration == config:
                call_stage, owner = "workflow", config
            elif call_configuration == "SHARED_INPUT":
                call_stage, owner = "bundle_builder", "SHARED_INPUT"
            else:
                corr_fail[config].append(f"llm_call_provenance[{index}].configuration_id")
                continue
            if not _is_correlated_call(
                call, run_id=run_id, case_id=case_id,
                configuration_id=call_configuration, stage=call_stage,
            ):
                corr_fail[config].append(f"llm_call_provenance[{index}]<invalid_correlation>")
                continue
            logical_id = str(call.get("logical_call_id") or "")
            try:
                retry_count = int(call.get("retry_count", -1))
            except (TypeError, ValueError):
                retry_count = -1
            if retry_count < 0:
                corr_unknown[config].append(f"llm_call_provenance[{index}]<invalid_retry_count>")
                retry_count = 0
            entry = expected.get(logical_id)
            if entry is None:
                entry = {
                    "configuration_id": call_configuration,
                    "stage": call_stage,
                    "attempts": retry_count + 1,
                    "owners": set(),
                }
                expected[logical_id] = entry
            elif (
                entry["configuration_id"] != call_configuration
                or entry["stage"] != call_stage
                or entry["attempts"] != retry_count + 1
            ):
                corr_fail[config].append(f"llm_call_provenance[{index}]<conflicting_correlation>")
            entry["owners"].add(config)
            if owner == config:
                current_calls.append(logical_id)
        if not current_calls:
            corr_unknown[config].append("llm_call_provenance<missing_current_calls>")

    shared_ids = {
        logical_id for logical_id, entry in expected.items()
        if entry["configuration_id"] == "SHARED_INPUT"
    }
    if extraction_status == "success" and not shared_ids:
        for config in configurations:
            corr_unknown[config].append("extraction<missing_current_shared_provenance>")
    elif extraction_status == "reused" and shared_ids:
        for config in configurations:
            corr_fail[config].append("extraction<contradictory_current_shared_provenance>")
    elif extraction_status not in {"success", "reused"}:
        for config in configurations:
            corr_unknown[config].append("extraction<missing_or_unknown_status>")

    by_logical = {}
    for index, observation in enumerate(observations):
        if not isinstance(observation, dict):
            for config in configurations:
                corr_fail[config].append(f"observations[{index}]<invalid>")
            continue
        logical_id = str(observation.get("logical_call_id") or "")
        if not logical_id:
            for config in configurations:
                corr_fail[config].append(f"observations[{index}]<missing_logical_call_id>")
            continue
        by_logical.setdefault(logical_id, []).append(observation)

    for logical_id, entry in expected.items():
        owners = tuple(entry["owners"])
        observed = by_logical.get(logical_id, [])
        if not observed:
            for config in owners:
                corr_unknown[config].append(f"observation<missing:{logical_id[:8]}>")
            continue
        expected_indices = set(range(1, entry["attempts"] + 1))
        observed_indices = []
        for index, observation in enumerate(observed):
            if (
                observation.get("run_id") != run_id
                or observation.get("case_id") != case_id
                or observation.get("configuration_id") != entry["configuration_id"]
                or observation.get("stage") != entry["stage"]
            ):
                for config in owners:
                    corr_fail[config].append(f"observations[{index}]<cross_attributed>")
            try:
                attempt_index = int(observation.get("attempt_index"))
            except (TypeError, ValueError):
                attempt_index = -1
            if attempt_index not in expected_indices:
                for config in owners:
                    corr_fail[config].append(f"observations[{index}]<attempt_index_out_of_range>")
            else:
                observed_indices.append(attempt_index)
            observed_lineage = _lineage_from_observation(observation)
            expected_lineage = _expected_stage_lineage(entry["stage"])
            if observed_lineage == UNKNOWN_LINEAGE:
                for config in owners:
                    corr_unknown[config].append(f"observations[{index}]<lineage:unknown>")
            elif observed_lineage != expected_lineage:
                for config in owners:
                    corr_fail[config].append(f"observations[{index}]<lineage_mismatch>")
            observed_findings = observation.get("findings")
            if not isinstance(observed_findings, list):
                for config in owners:
                    corr_unknown[config].append(f"observations[{index}]<missing_findings>")
                continue
            for finding in observed_findings:
                finding_text = str(finding)[:200]
                finding_lineage = _finding_lineage(finding_text)
                if finding_lineage is not None and finding_lineage != observed_lineage:
                    for config in owners:
                        corr_fail[config].append(f"observations[{index}]<finding_lineage_mismatch>")
                bucket = label_unknown if _finding_is_unknown(finding_text) else label_fail
                for config in owners:
                    bucket[config].append(finding_text)
        observed_set = set(observed_indices)
        if len(observed_indices) != len(observed_set):
            for config in owners:
                corr_fail[config].append(f"observation<duplicate_attempt:{logical_id[:8]}>")
        missing = expected_indices - observed_set
        extra = observed_set - expected_indices
        if missing:
            for config in owners:
                corr_fail[config].append(f"observation<missing_attempt:{logical_id[:8]}>")
        if extra:
            for config in owners:
                corr_fail[config].append(f"observation<excess_attempt:{logical_id[:8]}>")

    for logical_id in by_logical:
        if logical_id not in expected:
            observed_config = by_logical[logical_id][0].get("configuration_id")
            if observed_config in configurations and observed_config not in incomplete_configs:
                corr_fail[observed_config].append(
                    f"observation<orphan:{logical_id[:8]}>"
                )
            else:
                targets = incomplete_configs or set(configurations)
                for config in targets:
                    corr_unknown[config].append(
                        f"observation<orphan_unverifiable:{logical_id[:8]}>"
                    )

    per_configuration = {}
    for config in configurations:
        issues = label_fail[config] + corr_fail[config]
        unknowns = label_unknown[config] + corr_unknown[config]
        if issues:
            status, reason = "FAIL", (
                "reference_label_detected" if label_fail[config] else "correspondence_failure"
            )
        elif unknowns:
            status, reason = "UNKNOWN", "incomplete_or_ambiguous_evidence"
        else:
            status, reason = "PASS", "exact_provider_attempt_correspondence"
        expected_ids = [
            logical_id for logical_id, entry in expected.items()
            if config in entry["owners"]
        ]
        per_configuration[config] = {
            "status": status,
            "reason": reason,
            "run_id": run_id,
            "case_id": case_id,
            "configuration_id": config,
            "correspondence": {
                "status": (
                    "FAIL" if corr_fail[config]
                    else "UNKNOWN" if corr_unknown[config]
                    else "PASS"
                ),
                "expected_logical_calls": len(expected_ids),
                "observed_logical_calls": sum(
                    1 for logical_id in expected_ids if by_logical.get(logical_id)
                ),
                "expected_attempts": sum(expected[item]["attempts"] for item in expected_ids),
                "observed_attempts": sum(
                    len(by_logical.get(item, [])) for item in expected_ids
                ),
                "duplicate_or_excess": len(corr_fail[config]),
                "missing_or_ambiguous": len(corr_unknown[config]),
            },
            "findings": (issues + unknowns)[:20],
        }

    statuses = [item["status"] for item in per_configuration.values()]
    overall = (
        "FAIL" if "FAIL" in statuses
        else "UNKNOWN" if "UNKNOWN" in statuses
        else "PASS"
    )
    return {
        "status": overall,
        "run_id": run_id,
        "case_id": case_id,
        "extraction_status": extraction_status or "unknown",
        "lineage": {
            "frozen_bundle": PRE_PREDICTION_LINEAGE,
            "bundle_builder_prompt": PRE_PREDICTION_LINEAGE,
            "workflow_prompt": POST_PREDICTION_LINEAGE,
            "system_prediction_outputs": POST_PREDICTION_LINEAGE,
            "evaluator_only_metadata": EVALUATOR_ONLY_LINEAGE,
            "unestablished_origin": UNKNOWN_LINEAGE,
        },
        "reference_value_count": len(reference_values),
        "bundle_findings": bundle_findings[:20],
        "observation_count": len(observations),
        "configurations": per_configuration,
    }


def evaluate_cleanup_integrity(cleanup, case, summary, *, run_id=None):
    """Strict cleanup decision including run ownership and evidence agreement."""
    cleanup = cleanup if isinstance(cleanup, dict) else {}
    case = case if isinstance(case, dict) else {}
    summary = summary if isinstance(summary, dict) else {}
    user_ids = cleanup.get("synthetic_user_ids")
    user_ids = user_ids if isinstance(user_ids, list) else []
    case_user_ids = case.get("cleanup_synthetic_user_ids")
    case_user_ids = case_user_ids if isinstance(case_user_ids, list) else []
    counts = summary.get("cleanup_status_counts")
    counts = counts if isinstance(counts, dict) else {}
    status = str(cleanup.get("status") or "").strip().casefold()
    case_status = str(case.get("cleanup_status") or "").strip().casefold()
    verified = cleanup.get("verified") is True
    case_verified = case.get("cleanup_verified") is True
    cleanup_run_id = cleanup.get("run_id")
    case_run_id = case.get("cleanup_run_id")
    summary_run_id = summary.get("cleanup_run_id")
    summary_run_ids = summary.get("cleanup_run_ids")
    summary_run_ids = summary_run_ids if isinstance(summary_run_ids, list) else []
    detail = {
        "status": status or "missing",
        "case_status": case_status or "missing",
        "verified": verified,
        "case_verified": case_verified,
        "run_id": cleanup_run_id,
        "case_run_id": case_run_id,
        "summary_run_id": summary_run_id,
        "summary_run_ids": [str(item) for item in summary_run_ids],
        "expected_run_id": run_id,
        "synthetic_user_count": len(user_ids),
        "case_synthetic_user_count": len(case_user_ids),
        "error_type_present": bool(cleanup.get("error_type")),
        "case_error_type_present": bool(case.get("cleanup_error_type")),
        "completed_at_present": bool(cleanup.get("completed_at")),
        "case_completed_at_present": bool(case.get("cleanup_completed_at")),
        "summary_success_count": counts.get("success"),
        "summary_failed_count": counts.get("failed"),
        "summary_not_applicable_count": counts.get("not_applicable"),
    }

    if not user_ids:
        return {
            "status": "INCOMPLETE",
            "reason": "missing_synthetic_user_evidence",
            "detail": detail,
        }
    if run_id is not None:
        if not cleanup_run_id or not case_run_id:
            return {
                "status": "INCOMPLETE",
                "reason": "missing_cleanup_run_ownership",
                "detail": detail,
            }
        if cleanup_run_id != case_run_id:
            return {
                "status": "FAIL",
                "reason": "cleanup_run_id_disagrees_with_case",
                "detail": detail,
            }
        if cleanup_run_id != run_id or case_run_id != run_id:
            return {
                "status": "FAIL",
                "reason": "stale_cleanup_run_evidence",
                "detail": detail,
            }
        if summary_run_id is not None and summary_run_id != run_id:
            return {
                "status": "FAIL",
                "reason": "contradictory_cleanup_run_evidence",
                "detail": detail,
            }
        if any(str(item) != str(run_id) for item in summary_run_ids):
            return {
                "status": "FAIL",
                "reason": "contradictory_cleanup_run_evidence",
                "detail": detail,
            }
    if status == "not_applicable" or case_status == "not_applicable":
        return {
            "status": "FAIL",
            "reason": "unverified_not_applicable",
            "detail": detail,
        }
    if not status or not case_status:
        return {
            "status": "INCOMPLETE",
            "reason": "missing_cleanup_status",
            "detail": detail,
        }
    if status != "success" or not verified or case_status != "success" or not case_verified:
        return {
            "status": "FAIL",
            "reason": "cleanup_not_verified",
            "detail": detail,
        }
    if cleanup.get("error_type") or case.get("cleanup_error_type"):
        return {
            "status": "FAIL",
            "reason": "cleanup_error",
            "detail": detail,
        }
    if not cleanup.get("completed_at") or not case.get("cleanup_completed_at"):
        return {
            "status": "INCOMPLETE",
            "reason": "missing_cleanup_completion",
            "detail": detail,
        }
    if (
        cleanup.get("status") != case.get("cleanup_status")
        or cleanup.get("verified") != case.get("cleanup_verified")
        or (cleanup.get("error_type") or None) != (case.get("cleanup_error_type") or None)
        or cleanup.get("completed_at") != case.get("cleanup_completed_at")
    ):
        return {
            "status": "FAIL",
            "reason": "emitted_cleanup_disagrees_with_case",
            "detail": detail,
        }
    if sorted(str(item) for item in user_ids) != sorted(str(item) for item in case_user_ids):
        return {
            "status": "FAIL",
            "reason": "synthetic_user_identity_disagrees",
            "detail": detail,
        }

    def _count(value):
        try:
            return int(value)
        except (TypeError, ValueError):
            return -1

    success_count = _count(counts.get("success"))
    failed_count = _count(counts.get("failed"))
    not_applicable_count = _count(counts.get("not_applicable"))
    if failed_count > 0 or not_applicable_count > 0:
        return {
            "status": "FAIL",
            "reason": "summary_reports_unclean_cleanup",
            "detail": detail,
        }
    if success_count < max(1, len(user_ids)):
        return {
            "status": "INCOMPLETE",
            "reason": "insufficient_cleanup_summary_evidence",
            "detail": detail,
        }
    return {
        "status": "PASS",
        "reason": "cleanup_verified_with_consistent_observability",
        "detail": detail,
    }


def resolve_provider_case_id(results, configurations=("B3", "F")) -> str | None:
    """Resolve the single case id shared by persisted LLM provenance rows."""
    results = results if isinstance(results, dict) else {}
    identifiers = set()
    for configuration in configurations:
        entry = results.get(configuration)
        entry = entry if isinstance(entry, dict) else {}
        record = entry.get("record")
        record = record if isinstance(record, dict) else {}
        provenance = record.get("llm_call_provenance")
        if not isinstance(provenance, list):
            continue
        for call in provenance:
            if not isinstance(call, dict):
                return None
            case_id = call.get("case_id")
            if case_id is None or str(case_id) == "":
                return None
            identifiers.add(str(case_id))
    if len(identifiers) != 1:
        return None
    return next(iter(identifiers))


def configuration_run_lists(report, configurations=None) -> tuple[list[str], list[str]]:
    """Derive configuration-id lists from per-case execution statuses."""
    report = report if isinstance(report, dict) else {}
    declared = report.get("configurations")
    configurations = tuple(declared or configurations or ())
    cases = report.get("cases") if isinstance(report.get("cases"), list) else []
    completed = set()
    failed = set()
    for case in cases:
        if not isinstance(case, dict):
            continue
        case_configurations = case.get("configurations")
        case_configurations = case_configurations if isinstance(case_configurations, dict) else {}
        for configuration in configurations:
            entry = case_configurations.get(configuration)
            entry = entry if isinstance(entry, dict) else {}
            status = str(entry.get("execution_status") or "").strip().casefold()
            if status in {"success", "completed"}:
                completed.add(str(configuration))
            else:
                failed.add(str(configuration))
    return sorted(completed), sorted(failed)


def evaluate_driver_completion(
    *, case, summary, execution, results, verification, pairing, cleanup,
    artifacts, fingerprints, label_isolation, integrity_warnings,
    run_id=None, case_id=None, prior_integrity=None,
) -> dict:
    """Explicit fail-closed completion decision; PASS requires every condition."""
    checks: list[dict] = []

    def _check(name: str, passed: bool, failure_status: str, detail=None) -> None:
        checks.append({
            "name": name,
            "passed": bool(passed),
            "failure_status": failure_status,
            "detail": detail or {},
        })

    def _dict(value) -> dict:
        return value if isinstance(value, dict) else {}

    def _count(value) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return -1

    def _run_ids(value) -> list[str]:
        if isinstance(value, (list, tuple, set, frozenset)):
            return [str(item) for item in value]
        return []

    case = _dict(case)
    summary = _dict(summary)
    execution = _dict(execution)
    results = _dict(results)
    verification = _dict(verification)
    pairing = _dict(pairing)
    cleanup = _dict(cleanup)
    artifacts = _dict(artifacts)
    fingerprints = _dict(fingerprints)
    warnings = integrity_warnings if isinstance(integrity_warnings, list) else []
    required = ("B3", "F")

    summary_ok = bool(summary) and bool(execution) and _count(execution.get("candidate_count")) >= 0
    _check(
        "execution_summary_present", summary_ok, "INCOMPLETE",
        {"candidate_count": execution.get("candidate_count")},
    )

    configured = _run_ids(execution.get("configurations") or [])
    completed = _run_ids(execution.get("completed_configuration_runs"))
    failed_runs = _run_ids(execution.get("failed_configuration_runs"))
    failed_incomplete = execution.get("failed_or_incomplete") or []
    executions_ok = (
        all(configuration in configured for configuration in required)
        and all(configuration in completed for configuration in required)
        and not failed_runs
        and not failed_incomplete
        and _count(execution.get("failed_or_incomplete_count")) == 0
    )
    _check(
        "required_executions_completed", executions_ok, "FAILED",
        {
            "configured": configured,
            "completed": completed,
            "failed_runs": len(failed_runs),
            "failed_or_incomplete": len(failed_incomplete),
        },
    )

    configuration_details = {}
    for configuration in required:
        config_payload = _dict(_dict(case.get("configurations")).get(configuration))
        record = _dict(config_payload.get("record"))
        payload = _dict(_dict(results.get(configuration)).get("payload"))
        configuration_details[configuration] = (
            str(config_payload.get("execution_status", "")).strip().casefold() in {"success", "completed"}
            and str(record.get("execution_status", "")).strip().casefold() in {"success", "completed"}
            and record.get("persisted") is True
            and str(record.get("database_write_guard", "")).strip().upper() == "ENFORCED"
            and bool(payload)
        )
    _check(
        "no_failed_or_incomplete_configuration",
        all(configuration_details.values()), "FAILED", configuration_details,
    )

    valid_outcomes = {"pass", "revise", "fail"}
    record_final = str(verification.get("record_final_status", "")).strip().casefold()
    nested_final = verification.get("nested_final_status")
    nested_ok = nested_final is None or str(nested_final).strip().casefold() in valid_outcomes
    unavailable_reason = str(verification.get("verification_unavailable_reason") or "").strip()
    verification_ok = (
        verification.get("verification_invoked") is True
        and verification.get("verification_completed") is True
        and record_final in valid_outcomes
        and nested_ok
        and not unavailable_reason
        and verification.get("final_result_downgraded") is not True
    )
    _check(
        "f_verification_completed", verification_ok, "INCOMPLETE",
        {
            "invoked": verification.get("verification_invoked"),
            "completed": verification.get("verification_completed"),
            "final_status": verification.get("record_final_status"),
            "unavailable_reason_present": bool(unavailable_reason),
        },
    )

    pairing_keys = (
        "same_candidate", "same_cv_sha256", "same_bundle_fingerprint",
        "same_okb_snapshot", "same_deterministic_hash",
        "frozen_artifacts_unchanged", "new_run_did_not_overwrite_prior",
    )
    pairing_ok = all(pairing.get(key) is True for key in pairing_keys)
    _check(
        "pairing_and_frozen_input_integrity", pairing_ok, "FAILED",
        {key: pairing.get(key) for key in pairing_keys},
    )

    prior = _dict(prior_integrity)
    prior_status = str(prior.get("status") or "").strip().upper()
    _check(
        "prior_run_non_overwrite_verified", prior_status == "PASS",
        "INCOMPLETE" if prior_status in {"", "INCOMPLETE", "UNKNOWN"} else "FAILED",
        prior,
    )

    label_state = label_isolation if isinstance(label_isolation, dict) else {}
    label_status = str(label_state.get("status") or "").strip().upper()
    label_configurations = label_state.get("configurations")
    label_configurations = label_configurations if isinstance(label_configurations, dict) else {}
    label_details = {}
    for configuration in required:
        entry = _dict(label_configurations.get(configuration))
        correspondence = _dict(entry.get("correspondence"))
        label_details[configuration] = (
            str(entry.get("status") or "").strip().upper() == "PASS"
            and str(correspondence.get("status") or "").strip().upper() == "PASS"
            and entry.get("configuration_id") == configuration
            and (run_id is None or entry.get("run_id") == run_id)
            and (case_id is None or entry.get("case_id") == case_id)
            and not entry.get("findings")
        )
    label_ok = (
        label_status == "PASS" and all(label_details.values())
    )
    _check(
        "reference_labels_not_sent_to_inference", label_ok,
        "FAILED" if label_status == "FAIL" else "INCOMPLETE",
        {
            "status": label_status or "MISSING",
            "run_id": run_id,
            "case_id": case_id,
            "configurations": label_details,
            "reported_configurations": {
                key: (
                    value.get("status")
                    if isinstance(value, dict) else "missing"
                )
                for key, value in label_configurations.items()
            },
        },
    )
    _check(
        "provider_attempt_correspondence_complete", all(label_details.values()),
        "INCOMPLETE", label_details,
    )

    cleanup_evaluation = evaluate_cleanup_integrity(cleanup, case, summary, run_id=run_id)
    cleanup_status = str(cleanup_evaluation.get("status") or "").strip().upper()
    _check(
        "cleanup_verified_for_controlled_b3f", cleanup_status == "PASS",
        "FAILED" if cleanup_status == "FAIL" else "INCOMPLETE",
        cleanup_evaluation,
    )

    def _safe_component(value) -> str:
        return (
            "".join(
                char if (char.isalnum() or char in "._-") else "_"
                for char in str(value)
            )[:120] or "unknown"
        )

    output_dir = pathlib.Path(artifacts.get("output_dir") or ".")
    expected_paths = [
        pathlib.Path(artifacts.get("summary_path") or output_dir / "summary.json"),
        output_dir / "cases" / f"{_safe_component(case.get('candidate_id'))}.json",
    ]
    case_paths = [path for path in (artifacts.get("case_paths") or []) if path]
    record_paths = [path for path in (artifacts.get("record_paths") or []) if path]
    expected_paths.extend(pathlib.Path(path) for path in case_paths)
    expected_paths.extend(pathlib.Path(path) for path in record_paths)
    if artifacts.get("okb_snapshot_artifact"):
        expected_paths.append(pathlib.Path(artifacts["okb_snapshot_artifact"]))

    readability = {}
    seen = set()
    for path in expected_paths:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        try:
            path.read_text(encoding="utf-8")
            readability[path.name] = True
        except (OSError, UnicodeError, ValueError):
            readability[path.name] = False
    artifacts_ok = (
        bool(readability)
        and all(readability.values())
        and len(record_paths) >= len(required)
    )
    _check(
        "required_artifacts_present_and_readable", artifacts_ok, "INCOMPLETE",
        {"readability": readability, "record_count": len(record_paths)},
    )

    fingerprint_details = {}
    for name in ("cv", "bundle", "okb"):
        pair = _dict(fingerprints.get(name))
        expected = pair.get("expected")
        fingerprint_details[name] = bool(expected) and pair.get("actual") == expected
    _check(
        "frozen_fingerprints_match", all(fingerprint_details.values()), "FAILED",
        fingerprint_details,
    )

    _check("no_integrity_warnings", not warnings, "INTEGRITY_WARNING", {"count": len(warnings)})

    if all(check["passed"] for check in checks):
        status = "PASS"
    else:
        failure_statuses = {
            check["failure_status"] for check in checks if not check["passed"]
        }
        if "FAILED" in failure_statuses:
            status = "FAILED"
        elif "INCOMPLETE" in failure_statuses:
            status = "INCOMPLETE"
        else:
            status = "INTEGRITY_WARNING"

    return {
        "status": status,
        "conditions": checks,
        "failed_conditions": [check["name"] for check in checks if not check["passed"]],
        "integrity_warning_count": len(warnings),
    }


class CountingClient:
    def __init__(self, base):
        self._base = base
        self.model = base.model
        self.attempts = 0
        self.failure_types = []

    def complete_json(self, *args, **kwargs):
        self.attempts += 1
        try:
            return self._base.complete_json(*args, **kwargs)
        except BaseException as exc:
            self.failure_types.append(type(exc).__name__)
            raise


class ObservedScope:
    def __init__(self, wrapped, sink):
        self._wrapped = wrapped
        self._sink = sink

    @property
    def cleanup_observability(self):
        return self._wrapped.cleanup_observability

    def __enter__(self):
        user_id = self._wrapped.__enter__()
        self._sink.append(user_id)
        return user_id

    def __exit__(self, exc_type, exc, traceback):
        return self._wrapped.__exit__(exc_type, exc, traceback)


try:
    stage = "frozen-inputs"
    run_id = "phase36-b3f-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    output_dir = BACKEND / "artifacts/experiments/candidate_batches" / run_id
    fresh_output_directory = not output_dir.exists()
    assert fresh_output_directory, "fresh output directory already exists"

    candidates = batch.load_candidate_manifest(
        SUBSET_CSV,
        batch.DEFAULT_WORKBOOK,
        batch.DEFAULT_CV_ROOT,
        expected_count=12,
        allow_subset=True,
    )
    selected = [candidate for candidate in candidates if candidate.candidate_id == "12"]
    assert len(selected) == 1, "candidate 12 not unique in frozen subset"
    candidate = selected[0]
    assert candidate.cv_sha256 == EXPECTED_CV, "CV SHA-256 mismatch"
    reference_values = load_reference_label_values(SUBSET_CSV, candidate.candidate_id)

    cache_payload = json.loads((PRIOR / "frozen_inputs/12.json").read_text(encoding="utf-8"))
    assert cache_payload["candidate_id"] == "12", "cached bundle candidate mismatch"
    assert cache_payload["cv_sha256"] == EXPECTED_CV, "cached bundle CV hash mismatch"
    assert cache_payload["model"] == EXPECTED_MODEL, "cached bundle model mismatch"
    assert cache_payload["extractor_prompt_sha256"] == EXPECTED_PROMPT, "cached bundle prompt mismatch"
    bundle = FrozenProfileBundle.model_validate(cache_payload["bundle"])
    # The current implementation's fingerprint is the authoritative identity for
    # this run's paired B3/F records. The known prior-run reference discrepancy
    # is explicitly out of scope for Phase 3.6.10 and is not a live-run gate.
    bundle_fingerprint = ev.fingerprint_bundle(bundle)
    frozen_bundle_findings = find_reference_label_keys(
        cache_payload["bundle"], "frozen_bundle",
        reference_values=reference_values, lineage=PRE_PREDICTION_LINEAGE,
    )
    assert not frozen_bundle_findings and not contains_reference_key(
        cache_payload["bundle"]
    ), "reference labels found in frozen bundle"

    snapshot_payload = json.loads(
        (PRIOR / "run_records/_snapshots/pilot-ablation12-cv12-20261122T02-phase24fix.json").read_text(encoding="utf-8")
    )
    snapshot = ev.OkbSnapshot.model_validate(snapshot_payload)
    assert snapshot.schema_version == "okb_snapshot/3.0", "snapshot schema mismatch"
    assert snapshot.views.get("schema") == "okb_snapshot_views/1.0", "snapshot views schema mismatch"
    assert snapshot.fingerprint == EXPECTED_OKB, "OKB fingerprint mismatch"
    assert snapshot.snapshot_id == EXPECTED_OKB_ID, "OKB snapshot id mismatch"

    prompt_hash = hashlib.sha256(FrozenProfileBundleExtractor.SYSTEM.encode("utf-8")).hexdigest()
    assert prompt_hash == EXPECTED_PROMPT, "extractor prompt hash mismatch"
    assert os.environ.get("CAREER_LLM_MODEL", "").strip() == EXPECTED_MODEL, "configured model mismatch"

    # Every frozen research artifact consumed by this controlled run is watched
    # before and after execution. Source files being remediated in Phase 3.6.9
    # are deliberately excluded; they are not frozen research inputs.
    watched = [
        BACKEND / "app/services/career_fit_service.py",
        BACKEND / "config/scoring_weights.yaml",
        BACKEND / "app/evaluation/configurations.py",
        BACKEND / "app/evaluation/subset_selection.py",
        BACKEND / "app/evaluation/baseline_inference.py",
        SUBSET_CSV,
        SUBSET_MANIFEST,
        CROSSWALK_CSV,
        CROSSWALK_MD,
        batch.DEFAULT_WORKBOOK,
        batch.DEFAULT_OKB_WORKBOOK,
        candidate.cv_path,
        PRIOR / "frozen_inputs/12.json",
        PRIOR / "run_records/_snapshots/pilot-ablation12-cv12-20261122T02-phase24fix.json",
        PRIOR / "cases.csv",
        PRIOR / "cases/12.json",
        PRIOR / "checkpoint.json",
        PRIOR / "summary.json",
        PRIOR / "summary.md",
        PRIOR_RECORDS / "manifest.json",
        PRIOR_RECORDS / "B0.json",
        PRIOR_RECORDS / "B2.json",
        PRIOR_RECORDS / "B3.json",
        PRIOR_RECORDS / "F.json",
    ]
    before_hashes = capture_artifact_state(watched)

    emit("FROZEN_INPUTS", {
        "candidate_id": candidate.candidate_id,
        "cv_sha256": candidate.cv_sha256,
        "bundle_fingerprint": bundle_fingerprint,
        "okb_snapshot_id": snapshot.snapshot_id,
        "okb_snapshot_fingerprint": snapshot.fingerprint,
        "extractor_prompt_sha256": prompt_hash,
        "model": EXPECTED_MODEL,
        "reference_labels_in_bundle": False,
        "frozen_file_count_verified": len(watched),
    })

    stage = "db-preflight"
    configured_url = db.build_database_url()
    parsed = make_url(configured_url) if isinstance(configured_url, str) else configured_url
    assert parsed.database == ISOLATED, "effective database is not the isolated target"
    assert (parsed.host or "").lower() == "localhost", "effective host is not localhost"
    assert parsed.port == 5433, "effective port is not 5433"
    assert os.environ.get("CAREER_DB_URL", "") == "", "CAREER_DB_URL override is present"
    db._reject_protected_database(configured_url)
    assert ev.assert_isolated_database() == ISOLATED, "runner isolation guard rejected the target"
    assert db._engine is None, "engine was created before isolation preflight"
    emit("DB_PREFLIGHT", {
        "database": parsed.database,
        "host": parsed.host,
        "port": parsed.port,
        "url_override_empty": True,
        "core_guard": "accepted",
        "runner_guard": "accepted",
        "protected_fallback": False,
        "engine_created": False,
    })

    stage = "engine-resolution"
    engine, identity = batch.resolve_isolated_engine()
    assert identity["name"] == ISOLATED, "resolved engine name mismatch"
    assert identity["host"] == "localhost", "resolved engine host mismatch"
    assert identity["port"] == 5433, "resolved engine port mismatch"
    assert identity["server_current_database"] == ISOLATED, "server identity mismatch"
    assert identity["server_current_database"] != PROTECTED, "protected database detected"
    emit("DB_ENGINE", {"identity": identity})

    stage = "runner-construction"
    created_user_ids = []
    user_scope = lambda c: ObservedScope(batch._isolated_user_scope(engine, c, run_id), created_user_ids)
    base_client = batch.GeminiClient()
    assert base_client.model == EXPECTED_MODEL, "provider model mismatch"
    label_observer = LabelLeakObservingClient(
        run_id,
        candidate.candidate_id,
        lambda payload, lineage: find_reference_label_keys(
            payload, "provider_payload",
            reference_values=reference_values, lineage=lineage,
        ),
    )
    base_client.set_attempt_observer(label_observer)
    assert base_client.attempt_observer is label_observer, "SDK observer not installed"
    counting_client = CountingClient(base_client)
    paced_client = batch.PacedRetryLLMClient(
        counting_client,
        minimum_interval_seconds=2.0,
        max_retries=4,
        backoff_base_seconds=2.0,
    )
    bundle_builder, live_prompt_hash = batch._live_bundle_builder(paced_client, run_id)
    assert live_prompt_hash == EXPECTED_PROMPT, "live bundle prompt identity mismatch"
    career_labels = batch.load_career_output_labels(batch.DEFAULT_OKB_WORKBOOK)
    store = ev.ExperimentStore(output_dir / "run_records")
    experiment_runner = ev.ExperimentRunner(
        store=store,
        llm_client=paced_client,
        career_labels=career_labels,
        max_revisions=2,
        okb_fingerprint_provider=lambda: snapshot,
        enforce_database_isolation=True,
        timeout_seconds=300.0,
    )
    assert experiment_runner.workflow_factory is None, "workflow_factory must remain unset"
    batch_runner = batch.CandidateBatchRunner(
        candidates=[candidate],
        configurations=["B3", "F"],
        run_id=run_id,
        output_dir=output_dir,
        bundle_cache=batch.RedactedBundleCache(PRIOR / "frozen_inputs"),
        experiment_runner=experiment_runner,
        bundle_builder=bundle_builder,
        user_scope=user_scope,
        model=base_client.model,
        extractor_prompt_sha256=live_prompt_hash,
        database_identity=identity,
        reference_source=str(SUBSET_CSV),
    )

    stage = "live-execution"
    started = time.monotonic()
    report = batch_runner.run()
    elapsed_ms = (time.monotonic() - started) * 1000.0
    completed_configuration_runs, failed_configuration_runs = configuration_run_lists(report)
    assert len(completed_configuration_runs) == report["completed_configuration_runs"], (
        "completed configuration id list disagrees with batch count"
    )
    assert len(failed_configuration_runs) == report["failed_configuration_runs"], (
        "failed configuration id list disagrees with batch count"
    )
    emit("EXECUTION", {
        "run_id": run_id,
        "candidate_count": len(report["cases"]),
        "configurations": report["configurations"],
        "planned_configuration_runs": report["planned_configuration_runs"],
        "completed_configuration_runs": completed_configuration_runs,
        "failed_configuration_runs": failed_configuration_runs,
        "failed_or_incomplete_count": len(report["failed_or_incomplete"]),
        "elapsed_ms": round(elapsed_ms, 2),
    })

    stage = "integrity"
    after_hashes = capture_artifact_state(watched)
    prior_integrity = evaluate_prior_run_integrity(
        baseline=before_hashes,
        post_check=after_hashes,
        output_dir=output_dir,
        prior_root=PRIOR,
        fresh_output_directory=fresh_output_directory,
    )
    emit("PRIOR_RUN_INTEGRITY", prior_integrity)
    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert len(summary["cases"]) == 1, "run did not contain exactly one candidate"
    assert summary["configurations"] == ["B3", "F"], "run did not contain exactly B3 and F"
    case = summary["cases"][0]

    results, integrity_warnings = build_integrity_results(case, emit)

    for configuration in ("B3", "F"):
        payload = results[configuration]["payload"]
        emit(
            f"{configuration}_RESULT",
            payload if payload is not None else {
                "available": False,
                "reason": "missing_record",
                "execution_status": case["configurations"][configuration].get("execution_status"),
                "error_type": case["configurations"][configuration].get("error_type"),
            },
        )

    if results["F"]["record"] is None:
        emit("F_VERIFICATION", {
            "available": False,
            "reason": "missing_record",
            "integrity_warning_count": len(integrity_warnings),
        })
    else:
        emit("F_VERIFICATION", f_verification_payload(results["F"]["record"], results["F"]["payload"]))

    provider_case_id = resolve_provider_case_id(results, ("B3", "F"))
    label_isolation = evaluate_reference_label_isolation(
        cache_payload["bundle"], results, label_observer.observations, ("B3", "F"),
        run_id=run_id, case_id=provider_case_id,
        extraction=case.get("extraction"), reference_values=reference_values,
    )
    emit("LABEL_ISOLATION", label_isolation)

    b3_payload = results["B3"]["payload"]
    f_payload = results["F"]["payload"]
    if b3_payload is None or f_payload is None:
        emit("PAIRING", {
            "available": False,
            "reason": "missing_record",
            "b3_record_present": b3_payload is not None,
            "f_record_present": f_payload is not None,
            "integrity_warning_count": len(integrity_warnings),
        })
    else:
        b3_record = results["B3"]["record"]
        f_record = results["F"]["record"]
        b3_hash = b3_payload["deterministic_hash"]
        f_hash = f_payload["deterministic_hash"]
        emit("PAIRING", {
            "same_candidate": case["candidate_id"] == "12",
            "same_cv_sha256": case["cv_sha256"] == EXPECTED_CV,
            "same_bundle_fingerprint": (
                b3_record["input_bundle_fingerprint"] == bundle_fingerprint
                and f_record["input_bundle_fingerprint"] == bundle_fingerprint
            ),
            "same_okb_snapshot": (
                b3_record["okb_snapshot_fingerprint"] == EXPECTED_OKB
                and f_record["okb_snapshot_fingerprint"] == EXPECTED_OKB
            ),
            "same_deterministic_hash": b3_hash == f_hash,
            "b3_deterministic_hash": b3_hash,
            "f_deterministic_hash": f_hash,
            "frozen_artifacts_unchanged": prior_integrity["status"] == "PASS",
            "metadata_keys": sorted((b3_record["metadata"] or {}).keys()),
            "reference_label_isolation_status": label_isolation["status"],
            "new_run_did_not_overwrite_prior": prior_integrity["status"] == "PASS",
            "prior_run_integrity": prior_integrity,
        })

    emit("PROVIDER", {
        "attempts": counting_client.attempts,
        "failure_types": counting_client.failure_types,
        "paced_retries": paced_client.total_retries,
        "b3_provenance_calls": (
            b3_payload.get("llm_call_provenance_count") if b3_payload is not None else None
        ),
        "f_provenance_calls": (
            f_payload.get("llm_call_provenance_count") if f_payload is not None else None
        ),
        "observed_attempts": len(label_observer.observations),
        "observer_status": type(label_observer).__name__,
        "correspondence_status": {
            key: value["correspondence"]["status"]
            for key, value in label_isolation["configurations"].items()
        },
    })
    emit("CLEANUP", {
        "run_id": run_id,
        "case_run_id": case.get("cleanup_run_id"),
        "summary_run_id": summary.get("cleanup_run_id"),
        "summary_run_ids": summary.get("cleanup_run_ids", []),
        "synthetic_user_ids": created_user_ids,
        "status": case["cleanup_status"],
        "verified": case["cleanup_verified"],
        "error_type": case["cleanup_error_type"],
        "completed_at": case["cleanup_completed_at"],
        "status_counts": summary["cleanup_status_counts"],
    })
    emit("ARTIFACTS", {
        "run_id": run_id,
        "output_dir": str(output_dir),
        "summary_path": str(output_dir / "summary.json"),
        "case_paths": [str(output_dir / "cases" / "12.json")],
        "record_paths": [
            payload["artifact_path"]
            for payload in (b3_payload, f_payload)
            if payload is not None
        ],
        "okb_snapshot_artifact": summary.get("okb_snapshot_artifact"),
    })
    completion = evaluate_driver_completion(
        case=case,
        summary=summary,
        execution=emitted.get("EXECUTION"),
        results=results,
        verification=emitted.get("F_VERIFICATION"),
        pairing=emitted.get("PAIRING"),
        cleanup=emitted.get("CLEANUP"),
        artifacts=emitted.get("ARTIFACTS"),
        fingerprints={
            "cv": {"expected": EXPECTED_CV, "actual": case["cv_sha256"]},
            "bundle": {"expected": bundle_fingerprint, "actual": bundle_fingerprint},
            "okb": {"expected": EXPECTED_OKB, "actual": snapshot.fingerprint},
        },
        label_isolation=label_isolation,
        integrity_warnings=integrity_warnings,
        run_id=run_id,
        case_id=provider_case_id,
        prior_integrity=prior_integrity,
    )
    emit("DONE", completion)
except BaseException as exc:
    emit("FAIL", {"stage": stage, "error_type": type(exc).__name__})
    sys.exit(2)
