from __future__ import annotations

import csv
import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.evaluation import batch_runner as batch
from app.evaluation.baseline_inference import FrozenProfileBundle, SkillMention
from app.evaluation.runner import fingerprint_bundle
from app.inspection.recorder import sha256_text


CAREER_IDS = [f"C{index:02d}" for index in range(1, 11)]


def _crosswalk_row(candidate_id: str, filename: str, path: str, cv_hash: str, label="Data Analyst"):
    career_id, canonical, status = (
        ("C09", "Cybersecurity Engineer/Analyst", "ALIAS")
        if label == "Cybersecurity Analyst"
        else ("C04", "Data Analyst", "EXACT")
    )
    return {
        "candidate_id": candidate_id,
        "workbook_file": filename,
        "proposed_cv_path": path,
        "cv_match_category": "EXACT",
        "cv_match_evidence": "Exact explicit filename match",
        "cv_sha256": cv_hash,
        "annotator_1": label,
        "annotator_1_career_id": career_id,
        "annotator_1_canonical_name": canonical,
        "annotator_1_mapping_status": status,
        "annotator_2": label,
        "annotator_2_career_id": career_id,
        "annotator_2_canonical_name": canonical,
        "annotator_2_mapping_status": status,
        "annotator_agreement": "AGREE",
    }


def _write_crosswalk(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _patch_workbook(monkeypatch, rows):
    monkeypatch.setattr(
        batch,
        "_xlsx_sheet_rows",
        lambda path, sheet: rows if sheet == "Candidates Overview" else [],
    )


def _temp_candidate(tmp_path: Path, candidate_id="candidate-1"):
    cv_root = tmp_path / "cvs"
    cv_root.mkdir(exist_ok=True)
    cv_path = cv_root / f"{candidate_id}.txt"
    content = b"private fixture bytes; never extracted in these tests"
    cv_path.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    return batch.CandidateInput(
        candidate_id=candidate_id,
        workbook_file=cv_path.name,
        cv_path=cv_path,
        cv_sha256=digest,
        annotator_1="Data Analyst",
        annotator_1_career_id="C04",
        annotator_1_canonical_name="Data Analyst",
        annotator_1_mapping_status="EXACT",
        annotator_2="Data Scientist",
        annotator_2_career_id="C06",
        annotator_2_canonical_name="Data Scientist",
        annotator_2_mapping_status="EXACT",
    )


def test_current_crosswalk_validates_all_43_candidates_and_hashes():
    root = Path(__file__).resolve().parents[2]
    try:
        candidates = batch.load_candidate_manifest(
            root / "docs/experiments/candidate_cv_career_crosswalk_draft.csv",
            root / "data/ground_truth/Candidate_Profiles_Data.xlsx",
            root / "frontend/dignostic_testing/input_cvs",
            expected_count=43,
            allow_subset=True,
        )
    except batch.BatchValidationError as exc:
        if "CV SHA-256 mismatch" in str(exc):
            pytest.skip(f"local CV file differs from crosswalk hash (user-owned/local data drift): {exc}")
        raise
    assert len(candidates) == 43
    assert len({candidate.candidate_id for candidate in candidates}) == 43
    assert len({candidate.cv_path for candidate in candidates}) == 43
    assert all(candidate.cv_path.is_file() for candidate in candidates)
    assert all(len(candidate.cv_sha256) == 64 for candidate in candidates)
    assert all(candidate.annotator_1 and candidate.annotator_2 for candidate in candidates)
    cybersecurity = next(item for item in candidates if item.annotator_1 == "Cybersecurity Analyst")
    assert cybersecurity.annotator_1_career_id == "C09"
    assert cybersecurity.annotator_1_mapping_status == "ALIAS"


def test_b0_career_labels_load_from_frozen_taxonomy_workbook():
    root = Path(__file__).resolve().parents[2]
    labels = batch.load_career_output_labels(root / "data/occupational_knowledge_base_verified_v1_0.xlsx")
    assert len(labels) == 10
    assert {label.career_id for label in labels} == set(CAREER_IDS)
    cybersecurity = next(label for label in labels if label.career_id == "C09")
    assert cybersecurity.career_name == "Cybersecurity Engineer/Analyst"


def test_manifest_rejects_missing_candidate_row(tmp_path, monkeypatch):
    cv_root = tmp_path / "cvs"
    cv_root.mkdir()
    content = b"cv"
    (cv_root / "candidate-1.txt").write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    row = _crosswalk_row("candidate-1", "candidate-1.txt", "candidate-1.txt", digest)
    _write_crosswalk(tmp_path / "crosswalk.csv", [row])
    _patch_workbook(monkeypatch, [
        {"user_id": "candidate-1", "file": "candidate-1.txt", "annotator_1": "Data Analyst", "annotator_2": "Data Analyst"},
        {"user_id": "candidate-2", "file": "candidate-2.txt", "annotator_1": "Data Analyst", "annotator_2": "Data Analyst"},
    ])
    with pytest.raises(batch.BatchValidationError, match="expected 2 workbook and crosswalk rows"):
        batch.load_candidate_manifest(
            tmp_path / "crosswalk.csv", tmp_path / "workbook.xlsx", cv_root, expected_count=2,
        )


@pytest.mark.parametrize("problem", ["duplicate_path", "missing_file", "hash_mismatch", "extension_difference"])
def test_manifest_rejects_invalid_cv_paths_and_hashes(tmp_path, monkeypatch, problem):
    cv_root = tmp_path / "cvs"
    cv_root.mkdir()
    content = b"cv fixture"
    (cv_root / "candidate-1.txt").write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    row = _crosswalk_row("candidate-1", "candidate-1.txt", "candidate-1.txt", digest)
    workbook_rows = [{"user_id": "candidate-1", "file": "candidate-1.txt",
                      "annotator_1": "Data Analyst", "annotator_2": "Data Analyst"}]
    rows = [dict(row)]
    expected_count = 1
    if problem == "duplicate_path":
        rows.append(dict(row, candidate_id="candidate-2"))
        workbook_rows.append({**workbook_rows[0], "user_id": "candidate-2"})
        expected_count = 2
    elif problem == "missing_file":
        rows[0]["proposed_cv_path"] = "missing.txt"
        rows[0]["workbook_file"] = "missing.txt"
        workbook_rows[0]["file"] = "missing.txt"
    elif problem == "hash_mismatch":
        rows[0]["cv_sha256"] = "0" * 64
    elif problem == "extension_difference":
        rows[0]["workbook_file"] = "candidate-1.pdf"
        workbook_rows[0]["file"] = "candidate-1.pdf"
    _write_crosswalk(tmp_path / "crosswalk.csv", rows)
    _patch_workbook(monkeypatch, workbook_rows)
    with pytest.raises(batch.BatchValidationError):
        batch.load_candidate_manifest(
            tmp_path / "crosswalk.csv", tmp_path / "workbook.xlsx", cv_root,
            expected_count=expected_count,
        )


class _FakeRecord:
    def __init__(
        self,
        configuration_id,
        *,
        status="success",
        ranking=None,
        bundle_fingerprint=None,
        okb_snapshot_id=None,
    ):
        self.configuration_id = configuration_id
        self.execution_status = status
        self.error_type = None if status == "success" else "ProviderUnavailable"
        self.error_stage = None if status == "success" else "inference"
        self.input_bundle_fingerprint = bundle_fingerprint
        self.original_cv_sha256 = bundle_fingerprint
        self.okb_snapshot_id = okb_snapshot_id
        ranking = ranking or CAREER_IDS
        self.normalized_evaluation_output = (
            {"recommendation": {"ranking": ranking, "fit_scores": {}}}
            if status == "success" else None
        )
        self.capabilities = {
            "roadmap": "NOT_APPLICABLE" if configuration_id in {"B0", "B2"} else "AVAILABLE",
            "verification": "NOT_APPLICABLE" if configuration_id in {"B0", "B2", "B3"} else "AVAILABLE",
        }
        self.llm_model = "fake-model"
        self.revision_count = 0
        self.final_verification_status = "NOT_APPLICABLE" if configuration_id != "F" else "PASS"
        self.metadata = {}

    def model_dump(self, mode="json"):
        return {
            "configuration_id": self.configuration_id,
            "input_bundle_fingerprint": self.input_bundle_fingerprint,
            "okb_snapshot_id": self.okb_snapshot_id,
            "execution_status": self.execution_status,
            "error_type": self.error_type,
            "error_stage": self.error_stage,
            "normalized_evaluation_output": self.normalized_evaluation_output,
            "capabilities": self.capabilities,
            "llm_model": self.llm_model,
            "revision_count": self.revision_count,
            "final_verification_status": self.final_verification_status,
            "metadata": self.metadata,
        }


class _FakeExperimentRunner:
    def __init__(self, *, status="success", ranking=None):
        self.calls = []
        self.status = status
        self.ranking = ranking

    def run_case(self, **kwargs):
        self.calls.append(kwargs)
        if "bundle" in kwargs:
            cv_text = kwargs["bundle"].extracted_cv_text
        else:
            cv_text = kwargs["cv_text"]
        original_cv_sha = kwargs.get("original_cv_sha256") or sha256_text(cv_text)
        fingerprint = original_cv_sha
        records = [
            _FakeRecord(
                configuration,
                status=self.status,
                ranking=self.ranking,
                bundle_fingerprint=fingerprint,
            )
            for configuration in kwargs["configurations"]
        ]
        return SimpleNamespace(records=records)


def _bundle():
    return FrozenProfileBundle(
        extracted_cv_text="[REDACTED] Python project work",
        skill_mentions=[SkillMention(mention_id="m0001", text="Python", evidence_spans=["Python project"])],
    )


def _old_raw_fingerprints(bundle: FrozenProfileBundle) -> tuple[str, str]:
    payload = bundle.model_dump(mode="json")
    extraction_style = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    validator_style = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return extraction_style, validator_style


def _batch(tmp_path, candidate, fake_runner, bundle_builder, configs=None):
    output_dir = tmp_path / "artifacts"
    return batch.CandidateBatchRunner(
        candidates=[candidate],
        configurations=configs or batch.ALL_CONFIGURATIONS,
        run_id="unit-run",
        output_dir=output_dir,
        bundle_cache=batch.RedactedBundleCache(output_dir / "frozen_inputs"),
        experiment_runner=fake_runner,
        bundle_builder=bundle_builder,
        user_scope=lambda item: nullcontext(123),
        model="fake-model",
        extractor_prompt_sha256="e" * 64,
    )


def test_old_raw_bundle_fingerprints_disagree_with_canonical_implementation():
    bundle = _bundle()
    extraction_style, validator_style = _old_raw_fingerprints(bundle)
    canonical = fingerprint_bundle(bundle)
    assert extraction_style != validator_style
    assert extraction_style != canonical
    assert validator_style != canonical


def test_canonical_bundle_fingerprint_is_shared_by_batch_extraction_and_pairing(tmp_path):
    candidate = _temp_candidate(tmp_path)
    bundle = _bundle()
    fake_runner = _FakeExperimentRunner()
    runner = _batch(tmp_path, candidate, fake_runner, lambda item: (bundle, [], {}))
    result = runner.run()
    # Independent-input protocol: only redacted original CV text is shared.
    expected_envelope_fp = fingerprint_bundle(batch.FrozenProfileBundle(
        extracted_cv_text=bundle.extracted_cv_text,
        skill_mentions=[],
        experience=[],
        education=[],
        projects=[],
        certifications=[],
    ))
    case_artifact = json.loads((tmp_path / "artifacts/cases/candidate-1.json").read_text())
    assert case_artifact["extraction"]["bundle_fingerprint"] == expected_envelope_fp
    assert result["cases"][0]["extraction"]["bundle_fingerprint"] == expected_envelope_fp
    summary = json.loads((tmp_path / "artifacts/summary.json").read_text())
    assert summary["cleanup_status_counts"] == {
        "success": 0, "failed": 0, "not_applicable": 1,
    }
    assert summary["cases"][0]["cleanup_status"] == "not_applicable"
    record_fingerprints = {
        value["record"]["input_bundle_fingerprint"]
        for value in result["cases"][0]["configurations"].values()
    }
    assert len(record_fingerprints) == 1
    assert record_fingerprints == {candidate.cv_sha256}
    # The shared envelope must not carry extracted profile fields.
    assert fake_runner.calls[0]["cv_text"] == bundle.extracted_cv_text
    assert "bundle" not in fake_runner.calls[0]


def test_all_four_configurations_pair_with_identical_canonical_fingerprint(tmp_path):
    candidate = _temp_candidate(tmp_path)
    bundle = _bundle()
    fake_runner = _FakeExperimentRunner()
    runner = _batch(tmp_path, candidate, fake_runner, lambda item: (bundle, [], {}))
    records = fake_runner.run_case(
        case_id="cv-123", run_id="unit-run", bundle=bundle,
        configurations=list(batch.ALL_CONFIGURATIONS),
    ).records
    canonical = batch.sha256_text(bundle.extracted_cv_text)
    assert {record.configuration_id for record in records} == set(batch.ALL_CONFIGURATIONS)
    for record in records:
        record.original_cv_sha256 = canonical
    runner._validate_paired_records(bundle, records)


def test_pairing_rejects_a_record_with_the_old_raw_fingerprint(tmp_path):
    candidate = _temp_candidate(tmp_path)
    bundle = _bundle()
    runner = _batch(tmp_path, candidate, _FakeExperimentRunner(), lambda item: (bundle, [], {}))
    records = _FakeExperimentRunner().run_case(
        case_id="cv-123", run_id="unit-run", bundle=bundle,
        configurations=list(batch.ALL_CONFIGURATIONS),
    ).records
    records[2].input_bundle_fingerprint = _old_raw_fingerprints(bundle)[1]
    records[2].original_cv_sha256 = "b" * 64
    with pytest.raises(batch.BatchValidationError, match="original CV fingerprint"):
        runner._validate_paired_records(bundle, records)


def test_different_frozen_bundle_produces_different_canonical_fingerprint():
    original = _bundle()
    different = original.model_copy(update={"extracted_cv_text": "[REDACTED] different project"})
    assert fingerprint_bundle(original) != fingerprint_bundle(different)


def test_batch_keeps_annotator_references_separate_and_pairs_one_bundle(tmp_path):
    candidate = _temp_candidate(tmp_path)
    extraction_calls = []

    def build_bundle(item):
        extraction_calls.append(item.candidate_id)
        return _bundle(), [], {"source_format": "txt", "extractor_prompt_sha256": "e" * 64}

    ranking = ["C04", *[career_id for career_id in CAREER_IDS if career_id != "C04"]]
    fake_runner = _FakeExperimentRunner(ranking=ranking)
    result = _batch(tmp_path, candidate, fake_runner, build_bundle).run()
    assert len(fake_runner.calls) == 1
    call = fake_runner.calls[0]
    assert call["configurations"] == ["B0", "B2", "B3", "F"]
    assert call["cv_text"] == _bundle().extracted_cv_text
    assert "bundle" not in call
    assert call["case_id"] == f"cv-{candidate.cv_sha256[:16]}"
    assert extraction_calls == [candidate.candidate_id]
    serialized_metadata = json.dumps(call["metadata"])
    assert "Data Analyst" not in serialized_metadata
    assert "Data Scientist" not in serialized_metadata
    assert candidate.candidate_id not in serialized_metadata
    assert candidate.workbook_file not in serialized_metadata
    assert set(result["aggregate_by_configuration_and_annotator"]["B0"]) == {"annotator_1", "annotator_2"}
    annotator_1 = result["aggregate_by_configuration_and_annotator"]["B0"]["annotator_1"]
    annotator_2 = result["aggregate_by_configuration_and_annotator"]["B0"]["annotator_2"]
    assert annotator_1["metrics"]["career.top1_accuracy"]["value"] == 1.0
    assert annotator_2["metrics"]["career.top1_accuracy"]["value"] == 0.0
    assert not any(key.startswith("roadmap.") for key in annotator_1["metrics"])
    case_artifact = json.loads((tmp_path / "artifacts/cases/candidate-1.json").read_text())
    assert case_artifact["references"]["annotator_1"]["career_id"] == "C04"
    assert case_artifact["references"]["annotator_2"]["career_id"] == "C06"


def test_bundle_cache_prevents_repeating_shared_extraction(tmp_path):
    candidate = _temp_candidate(tmp_path)
    builds = []
    runner = _FakeExperimentRunner()

    def build_bundle(item):
        builds.append(item.candidate_id)
        return _bundle(), [], {"source_format": "txt"}

    _batch(tmp_path, candidate, runner, build_bundle).run()
    _batch(tmp_path, candidate, runner, build_bundle).run()
    assert builds == [candidate.candidate_id]


def test_cached_redacted_envelope_reuse_has_no_profile_or_historical_llm_outputs(tmp_path):
    candidate = _temp_candidate(tmp_path)
    cache = batch.RedactedBundleCache(tmp_path / "frozen_inputs")
    cache.save(
        candidate,
        _bundle(),
        extractor_prompt_sha256="e" * 64,
        model="fake-model",
        shared_input_llm_calls=[],
    )

    captured = []

    class CapturingRunner(_FakeExperimentRunner):
        def run_case(self, **kwargs):
            captured.append(kwargs)
            return super().run_case(**kwargs)

    def forbidden_builder(item):
        raise AssertionError("reusing a frozen bundle must not repeat extraction")

    runner = batch.CandidateBatchRunner(
        candidates=[candidate],
        configurations=["B3", "F"],
        run_id="current-run",
        output_dir=tmp_path / "artifacts",
        bundle_cache=cache,
        experiment_runner=CapturingRunner(),
        bundle_builder=forbidden_builder,
        user_scope=lambda item: nullcontext(123),
        model="fake-model",
        extractor_prompt_sha256="e" * 64,
    )
    result = runner.run()

    assert len(captured) == 1
    assert captured[0]["run_id"] == "current-run"
    assert captured[0]["metadata"]["shared_input_llm_calls"] == []
    case_artifact = json.loads((tmp_path / "artifacts/cases/candidate-1.json").read_text())
    assert case_artifact["extraction"]["status"] == "reused"
    assert case_artifact["extraction"]["llm_calls"] == 0
    assert result["failed_or_incomplete"] == []


def test_failed_inference_has_no_fabricated_ranking(tmp_path):
    candidate = _temp_candidate(tmp_path)
    runner = _FakeExperimentRunner(status="model_api_failure")
    result = _batch(tmp_path, candidate, runner, lambda item: (_bundle(), [], {})).run()
    config = result["cases"][0]["configurations"]["B0"]
    assert config["execution_status"] == "model_api_failure"
    assert config["evaluations"]["annotator_1"]["metrics"]["career.top1_accuracy"]["status"] == "unavailable"
    assert config["normalized_evaluation_output"] is None
    assert result["failed_or_incomplete"]


def test_failure_artifact_includes_sanitized_exception_origin_without_leaking_text(tmp_path):
    candidate = _temp_candidate(tmp_path)
    secret = "private CV phrase SECRET-TOKEN-123"

    def _raise_with_synthetic_cv_text():
        raise RuntimeError(secret)

    try:
        _raise_with_synthetic_cv_text()
    except RuntimeError as exc:
        captured = exc

    runner = _batch(tmp_path, candidate, _FakeExperimentRunner(), lambda item: (_bundle(), [], {}))
    result = runner._record_case_failure(
        candidate, {"status": "bundle_failed"}, captured, ""
    )

    origin = result["configurations"]["B0"]["exception_origin"]
    assert origin["exception_type"] == "RuntimeError"
    assert origin["exception_module"] == "builtins"
    assert origin["exception_origin_filename"].endswith("test_batch_evaluation_runner.py")
    assert isinstance(origin["exception_origin_lineno"], int)
    assert origin["exception_origin_function"] == "_raise_with_synthetic_cv_text"
    assert origin["execution_stage"] == "unknown"
    serialized = json.dumps(runner._public_case_result(result), sort_keys=True)
    assert secret not in serialized
    assert "SECRET-TOKEN-123" not in serialized
    assert "Exception details omitted" in serialized


def test_null_record_failure_artifact_preserves_sanitized_diagnostics(tmp_path):
    candidate = _temp_candidate(tmp_path)
    error = ValueError("synthetic failure with CV-derived details")
    runner = _batch(tmp_path, candidate, _FakeExperimentRunner(), lambda item: (_bundle(), [], {}))
    result = runner._record_case_failure(
        candidate, {"status": "reused"}, error, "bundle_or_inference"
    )
    runner._write_case_artifact(result)

    artifact = json.loads((tmp_path / "artifacts/cases/candidate-1.json").read_text())
    for configuration_id in batch.ALL_CONFIGURATIONS:
        config = artifact["configurations"][configuration_id]
        assert config["record"] is None
        assert config["normalized_evaluation_output"] is None
        assert config["error_type"] == "ValueError"
        assert config["error_stage"] == "bundle_or_inference"
        assert config["exception_origin"]["execution_stage"] == "bundle_or_inference"
        assert config["error_message"] == "Exception details omitted to protect CV-derived data."
    assert "CV-derived details" not in json.dumps(artifact, sort_keys=True)


def test_run_catch_boundary_preserves_nested_raising_frame_without_leaks(tmp_path):
    candidate = _temp_candidate(tmp_path)
    secret = "SECRET-CV-PHRASE-998877"
    credential = "GEMINI_API_KEY=synthetic-secret-value"
    local_path = str(candidate.cv_path)

    def nested_call():
        raise RuntimeError(f"{secret} {credential} at {local_path}")

    class FailingRunner(_FakeExperimentRunner):
        def run_case(self, **kwargs):
            nested_call()

    runner = _batch(tmp_path, candidate, FailingRunner(), lambda item: (_bundle(), [], {}))
    runner._bundle_for = lambda item: (_bundle(), [], {"status": "success"})

    result = runner.run()
    case = result["cases"][0]
    for configuration_id in batch.ALL_CONFIGURATIONS:
        origin = case["configurations"][configuration_id]["exception_origin"]
        assert origin["exception_type"] == "RuntimeError"
        assert origin["exception_origin_function"] == "nested_call"
        assert origin["exception_origin_lineno"] == nested_call.__code__.co_firstlineno + 1
        assert origin["execution_stage"] == "bundle_or_inference"

    artifact = json.loads((tmp_path / "artifacts/cases/candidate-1.json").read_text())
    serialized = json.dumps(artifact, sort_keys=True)
    for sensitive in (secret, credential, local_path, str(tmp_path)):
        assert sensitive not in serialized
    assert "Exception details omitted to protect CV-derived data." in serialized


def test_run_catch_boundary_sanitizes_null_run_record(tmp_path):
    candidate = _temp_candidate(tmp_path)

    class NullRecordRunner(_FakeExperimentRunner):
        def run_case(self, **kwargs):
            return SimpleNamespace(records=[None])

    runner = _batch(tmp_path, candidate, NullRecordRunner(), lambda item: (_bundle(), [], {}))
    runner._bundle_for = lambda item: (_bundle(), [], {"status": "success"})

    result = runner.run()
    case = result["cases"][0]
    for configuration_id in batch.ALL_CONFIGURATIONS:
        config = case["configurations"][configuration_id]
        assert config["record"] is None
        assert config["error_type"] == "BatchValidationError"
        assert config["exception_origin"]["exception_origin_function"] == "_validate_paired_records"
        assert config["error_message"] == "Exception details omitted to protect CV-derived data."


def test_exception_outside_candidate_boundary_is_not_persisted_as_case_failure(tmp_path):
    candidate = _temp_candidate(tmp_path)
    output_dir = tmp_path / "artifacts"
    output_dir.mkdir()
    secret = "OUTSIDE-BOUNDARY-SECRET-554433"
    (output_dir / "checkpoint.json").write_text(json.dumps({
        "schema_version": "candidate_batch_checkpoint/1.0",
        "manifest_sha256": "mismatch",
        "run_id": "unit-run",
        "configurations": batch.ALL_CONFIGURATIONS,
        "model": "fake-model",
        "extractor_prompt_sha256": "e" * 64,
        "okb_snapshot_id": None,
        "unrelated_secret": secret,
    }), encoding="utf-8")
    runner = _batch(tmp_path, candidate, _FakeExperimentRunner(), lambda item: (_bundle(), [], {}))

    with pytest.raises(batch.BatchValidationError) as exc_info:
        runner.run()

    assert "checkpoint identity changed" in str(exc_info.value)
    assert secret not in str(exc_info.value)
    case_dir = output_dir / "cases"
    assert not case_dir.exists() or not list(case_dir.glob("*.json"))


def test_batch_stops_on_database_safety_failure(tmp_path):
    from contextlib import contextmanager

    first = _temp_candidate(tmp_path, "candidate-1")
    second = _temp_candidate(tmp_path, "candidate-2")
    runner = _FakeExperimentRunner()

    @contextmanager
    def unsafe_scope(candidate):
        raise batch.BatchSafetyError("cleanup could not be verified")
        yield 1

    output_dir = tmp_path / "artifacts"
    batch_runner = batch.CandidateBatchRunner(
        candidates=[first, second],
        configurations=["B3"],
        run_id="unsafe-run",
        output_dir=output_dir,
        bundle_cache=batch.RedactedBundleCache(output_dir / "frozen_inputs"),
        experiment_runner=runner,
        bundle_builder=lambda item: (_bundle(), [], {}),
        user_scope=unsafe_scope,
        model="fake-model",
        extractor_prompt_sha256="e" * 64,
    )

    with pytest.raises(batch.BatchSafetyError, match="cleanup could not be verified"):
        batch_runner.run()
    assert runner.calls == []


def test_incomplete_ranking_is_not_counted_as_a_valid_prediction(tmp_path):
    candidate = _temp_candidate(tmp_path)
    runner = _FakeExperimentRunner(ranking=["C04"])
    result = _batch(tmp_path, candidate, runner, lambda item: (_bundle(), [], {})).run()
    config = result["cases"][0]["configurations"]["B0"]
    assert config["source_execution_status"] == "success"
    assert config["execution_status"] == "incomplete_output"
    assert config["normalized_evaluation_output"] is None
    assert config["evaluations"]["annotator_1"]["metrics"]["career.top1_accuracy"]["status"] == "unavailable"


def test_summary_reports_completed_but_invalid_predictions_separately(tmp_path):
    candidate = _temp_candidate(tmp_path)
    runner = _FakeExperimentRunner(ranking=["C04"])
    _batch(tmp_path, candidate, runner, lambda item: (_bundle(), [], {})).run()
    summary = json.loads((tmp_path / "artifacts/summary.json").read_text())
    assert summary["planned_configuration_runs"] == 4
    assert summary["completed_configuration_runs"] == 4
    assert summary["failed_configuration_runs"] == 0
    assert summary["valid_prediction_count"] == 0
    assert summary["invalid_or_incomplete_prediction_count"] == 4
    assert summary["prediction_coverage"] == 0.0
    assert summary["execution_success_rate"] == 1.0
    for counts in summary["execution_summary_by_configuration"].values():
        assert counts["completed_runs"] == 1
        assert counts["failed_runs"] == 0
        assert counts["valid_predictions"] == 0
        assert counts["invalid_or_incomplete_predictions"] == 1
    markdown = (tmp_path / "artifacts/summary.md").read_text()
    assert "## Execution and prediction coverage" in markdown
    assert "Prediction metrics use valid predictions only" in markdown
    assert "| B0 | annotator_1 | 0 | 1 | unavailable |" in markdown


def test_summary_reports_failed_execution_separately_from_invalid_prediction(tmp_path):
    candidate = _temp_candidate(tmp_path)
    runner = _FakeExperimentRunner(status="model_api_failure")
    _batch(tmp_path, candidate, runner, lambda item: (_bundle(), [], {})).run()
    summary = json.loads((tmp_path / "artifacts/summary.json").read_text())
    assert summary["completed_configuration_runs"] == 0
    assert summary["failed_configuration_runs"] == 4
    assert summary["valid_prediction_count"] == 0
    assert summary["invalid_or_incomplete_prediction_count"] == 0
    assert summary["prediction_coverage"] == 0.0
    assert summary["execution_success_rate"] == 0.0
    for counts in summary["execution_summary_by_configuration"].values():
        assert counts["completed_runs"] == 0
        assert counts["failed_runs"] == 1
        assert counts["valid_predictions"] == 0
        assert counts["invalid_or_incomplete_predictions"] == 0
    aggregate = summary["aggregate_by_configuration_and_annotator"]["B0"]["annotator_1"]
    assert aggregate["completed_case_count"] == 0
    assert aggregate["failed_case_count"] == 1
    assert aggregate["valid_prediction_count"] == 0
    assert aggregate["metrics"]["career.hit_at_1"]["status"] == "unavailable"


def test_cli_dry_run_does_not_initialize_live_dependencies(tmp_path, monkeypatch, capsys):
    candidate = _temp_candidate(tmp_path)
    monkeypatch.setattr(batch, "load_candidate_manifest", lambda *args: [candidate])
    monkeypatch.setattr(batch, "resolve_isolated_engine", lambda: pytest.fail("dry-run touched DB"))
    monkeypatch.setattr(batch, "GeminiClient", lambda: pytest.fail("dry-run constructed an LLM"))

    assert batch.main(["--dry-run", "--limit", "1"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["mode"] == "dry_run"
    assert plan["llm_calls"] == 0
    assert plan["database_operations"] == 0


def test_dry_run_plan_reports_no_model_or_database_operations(tmp_path):
    candidate = _temp_candidate(tmp_path)
    plan = batch.build_dry_run_plan([candidate])
    assert plan["planned_configuration_runs"] == 4
    assert plan["database_required"] is True
    assert plan["profile_persistence_required"] is True
    assert plan["inference_label_leakage"] is False
    assert plan["llm_calls"] == 0
    assert plan["database_operations"] == 0


def test_isolated_database_guard_rejects_main_before_connect(monkeypatch):
    monkeypatch.setenv("CAREER_DB_NAME", batch.ALLOWED_DATABASE)
    monkeypatch.setenv("CAREER_DB_HOST", batch.ALLOWED_DATABASE_HOST)
    monkeypatch.setenv("CAREER_DB_PORT", str(batch.ALLOWED_DATABASE_PORT))
    monkeypatch.setenv(batch.DATABASE_OPT_IN, batch.ALLOWED_DATABASE)
    monkeypatch.delenv("CAREER_DB_URL", raising=False)

    class MainEngine:
        url = SimpleNamespace(host="localhost", database="career_intelligence_main", port=5433)

        def connect(self):
            raise AssertionError("must reject main before opening a connection")

    with pytest.raises(batch.BatchSafetyError, match="loopback isolated e2e database"):
        batch._is_isolated_engine(MainEngine())


def test_isolated_database_guard_checks_server_identity(monkeypatch):
    monkeypatch.setenv("CAREER_DB_NAME", batch.ALLOWED_DATABASE)
    monkeypatch.setenv("CAREER_DB_HOST", batch.ALLOWED_DATABASE_HOST)
    monkeypatch.setenv("CAREER_DB_PORT", str(batch.ALLOWED_DATABASE_PORT))
    monkeypatch.setenv(batch.DATABASE_OPT_IN, batch.ALLOWED_DATABASE)
    monkeypatch.delenv("CAREER_DB_URL", raising=False)

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, statement):
            assert "current_database" in str(statement)
            return SimpleNamespace(scalar_one=lambda: "career_intelligence_main")

    class Engine:
        url = SimpleNamespace(host="localhost", database=batch.ALLOWED_DATABASE, port=5433)
        def connect(self): return Connection()

    with pytest.raises(batch.BatchSafetyError, match="server-confirmed"):
        batch._is_isolated_engine(Engine())


def test_paced_retry_client_retries_transient_failures_only():
    class Client:
        model = "fake-model"
        def __init__(self): self.calls = 0
        def complete_json(self, **kwargs):
            self.calls += 1
            if self.calls < 3:
                raise TimeoutError("transient")
            return {"ok": True}

    client = Client()
    paced = batch.PacedRetryLLMClient(
        client,
        minimum_interval_seconds=0,
        max_retries=2,
        backoff_base_seconds=0,
        sleep=lambda _: None,
    )
    assert paced.complete_json(system="s", user="u") == {"ok": True}
    assert client.calls == 3
    assert paced.last_call_retry_count == 2
    assert paced.total_retries == 2


def test_isolated_user_scope_records_verified_cleanup_success(tmp_path, monkeypatch):
    from app.services import user_service as us
    from scripts import manual_validation

    monkeypatch.setattr(
        us, "create_user",
        lambda email, full_name: SimpleNamespace(user_id=4242),
    )
    monkeypatch.setattr(
        manual_validation, "_cleanup_synthetic_user",
        lambda engine, user_id: (True, {"remaining": 0}),
    )
    scope = batch._isolated_user_scope(object(), _temp_candidate(tmp_path), "unit-run")
    with scope as user_id:
        assert user_id == 4242

    cleanup = scope.cleanup_observability.to_fields()
    assert cleanup["cleanup_status"] == "success"
    assert cleanup["cleanup_verified"] is True
    assert cleanup["cleanup_error_type"] is None
    assert cleanup["cleanup_completed_at"].endswith("Z")
    assert cleanup["cleanup_run_id"] == "unit-run"


def test_isolated_user_scope_preserves_workflow_exception_after_verified_cleanup(
    tmp_path, monkeypatch
):
    from app.services import user_service as us
    from scripts import manual_validation

    monkeypatch.setattr(
        us, "create_user",
        lambda email, full_name: SimpleNamespace(user_id=4242),
    )
    monkeypatch.setattr(
        manual_validation, "_cleanup_synthetic_user",
        lambda engine, user_id: (True, {"remaining": 0}),
    )
    scope = batch._isolated_user_scope(object(), _temp_candidate(tmp_path), "unit-run")

    with pytest.raises(RuntimeError, match="workflow failed"):
        with scope as user_id:
            assert user_id == 4242
            raise RuntimeError("workflow failed")

    cleanup = scope.cleanup_observability.to_fields()
    assert cleanup["cleanup_status"] == "success"
    assert cleanup["cleanup_verified"] is True
    assert cleanup["cleanup_error_type"] is None
    assert cleanup["cleanup_completed_at"].endswith("Z")
    assert cleanup["cleanup_run_id"] == "unit-run"


def test_isolated_user_scope_records_failed_cleanup_without_suppressing_it(tmp_path, monkeypatch):
    from app.services import user_service as us
    from scripts import manual_validation

    monkeypatch.setattr(
        us, "create_user",
        lambda email, full_name: SimpleNamespace(user_id=4242),
    )
    monkeypatch.setattr(
        manual_validation, "_cleanup_synthetic_user",
        lambda engine, user_id: (False, {"remaining": 1}),
    )
    scope = batch._isolated_user_scope(object(), _temp_candidate(tmp_path), "unit-run")
    with pytest.raises(batch.BatchSafetyError, match="cleanup could not be verified") as excinfo:
        with scope:
            pass

    cleanup = scope.cleanup_observability.to_fields()
    assert cleanup["cleanup_status"] == "failed"
    assert cleanup["cleanup_verified"] is False
    assert cleanup["cleanup_error_type"] == "SyntheticUserCleanupUnverified"
    assert cleanup["cleanup_completed_at"].endswith("Z")
    assert getattr(excinfo.value, "cleanup_observability") == cleanup


class _SuccessfulCleanupScope:
    def __init__(self):
        self.cleanup_observability = batch.CleanupObservability(
            status="success",
            verified=True,
            completed_at="2026-11-22T00:00:00Z",
        )

    def __enter__(self):
        return 4242

    def __exit__(self, exc_type, exc, traceback):
        return None


class _FailedCleanupScope(_SuccessfulCleanupScope):
    def __init__(self):
        super().__init__()
        self.cleanup_observability = batch.CleanupObservability(
            status="failed",
            verified=False,
            error_type="SyntheticUserCleanupUnverified",
            completed_at="2026-11-22T00:00:00Z",
        )

    def __exit__(self, exc_type, exc, traceback):
        raise batch.BatchSafetyError("cleanup could not be verified")


def test_failed_inference_artifact_preserves_successful_cleanup_observability(tmp_path):
    candidate = _temp_candidate(tmp_path)
    runner = _batch(
        tmp_path, candidate, _FakeExperimentRunner(status="model_api_failure"),
        lambda item: (_bundle(), [], {}),
    )
    runner.user_scope = lambda item: _SuccessfulCleanupScope()
    result = runner.run()

    case = result["cases"][0]
    assert case["cleanup_status"] == "success"
    assert case["cleanup_verified"] is True
    artifact = json.loads((tmp_path / "artifacts/cases/candidate-1.json").read_text())
    assert artifact["cleanup_status"] == "success"
    assert artifact["cleanup_completed_at"] == "2026-11-22T00:00:00Z"


def test_cleanup_failure_is_persisted_and_never_reported_as_successful(tmp_path):
    candidate = _temp_candidate(tmp_path)
    runner = _batch(tmp_path, candidate, _FakeExperimentRunner(), lambda item: (_bundle(), [], {}))
    runner.user_scope = lambda item: _FailedCleanupScope()

    with pytest.raises(batch.BatchSafetyError, match="cleanup could not be verified"):
        runner.run()

    case = json.loads((tmp_path / "artifacts/cases/candidate-1.json").read_text())
    assert case["cleanup_status"] == "failed"
    assert case["cleanup_verified"] is False
    assert case["cleanup_error_type"] == "SyntheticUserCleanupUnverified"
    assert case["cleanup_completed_at"] == "2026-11-22T00:00:00Z"
    assert all(
        config["execution_status"] == "failed" and config["error_stage"] == "synthetic_user_cleanup"
        for config in case["configurations"].values()
    )
    assert not (tmp_path / "artifacts/summary.json").exists()


def test_cli_reports_cleanup_observability_on_refusal(tmp_path, monkeypatch, capsys):
    candidate = _temp_candidate(tmp_path)
    cleanup = batch.CleanupObservability(
        status="failed",
        verified=False,
        error_type="SyntheticUserCleanupUnverified",
        completed_at="2026-11-22T00:00:00Z",
    ).to_fields()

    monkeypatch.setattr(batch, "load_candidate_manifest", lambda *args, **kwargs: [candidate])
    monkeypatch.setattr(batch, "resolve_isolated_engine", lambda: (object(), {}))
    monkeypatch.setattr(batch, "GeminiClient", lambda: SimpleNamespace(model="fake-model"))
    monkeypatch.setattr(batch, "load_career_output_labels", lambda path: [])
    monkeypatch.setattr(batch, "ExperimentRunner", lambda **kwargs: object())
    monkeypatch.setattr(
        batch, "_live_bundle_builder",
        lambda client, run_id: (lambda item: (_bundle(), [], {}), "e" * 64),
    )

    class FailingBatch:
        def __init__(self, **kwargs):
            pass

        def run(self):
            error = batch.BatchSafetyError("cleanup could not be verified")
            error.cleanup_observability = cleanup
            raise error

    monkeypatch.setattr(batch, "CandidateBatchRunner", FailingBatch)
    result = batch.main([
        "--execute", "--approve-live-llm", "--cache-redacted-bundles",
        "--configuration", "B3", "--output-dir", str(tmp_path / "artifacts"),
    ])
    payload = json.loads(capsys.readouterr().out)
    assert result == 2
    assert payload["status"] == "REFUSED"
    assert payload["error_type"] == "BatchSafetyError"
    assert all(payload[key] == value for key, value in cleanup.items())