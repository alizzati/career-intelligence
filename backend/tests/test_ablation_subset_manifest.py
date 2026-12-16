from __future__ import annotations

import csv
import hashlib
import json
import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.evaluation import batch_runner as batch
from app.evaluation.subset_selection import (
    SUBSET_SIZE,
    SubsetSelectionError,
    select_subset_rows,
)

ROOT = Path(__file__).resolve().parents[2]
SUBSET_CSV = ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.csv"
SUBSET_MANIFEST = ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.manifest.json"
SOURCE_CROSSWALK = ROOT / "docs/experiments/candidate_cv_career_crosswalk_draft.csv"
WORKBOOK = ROOT / "data/ground_truth/Candidate_Profiles_Data.xlsx"
CV_ROOT = ROOT / "frontend/dignostic_testing/input_cvs"

EXPECTED_IDS = [
    "A-Backend_Software_Engineer-1", "A-Data_Analyst-1", "A-Data_Engineer-1",
    "A-Data_Scientist-1", "A-DevOps_Engineer-1",
    "A-Frontend-Software-Engineer-1", "A-Fullstack_Software_Engineer-1",
    "A-Machine_Learning-1", "A-Machine_Learning-2", "A-QA_Engineer-1",
    "SoftwareIzz", "H-CybersecurityAnalyst-1",
]

STALE_SELECTION_KEYS = {
    "source_crosswalk",
    "source_crosswalk_sha256",
    "source_candidate_count",
    "source_category_counts",
    "one_representative_per_category",
    "additional_candidates",
    "seed",
}


def _manifest() -> dict:
    return json.loads(SUBSET_MANIFEST.read_text(encoding="utf-8"))


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [
            {key: (value or "").strip() for key, value in row.items()}
            for row in csv.DictReader(handle)
        ]


def _workbook_rows_by_id() -> dict[str, dict[str, str]]:
    return {
        row["user_id"]: row
        for row in batch._xlsx_sheet_rows(WORKBOOK, "Candidates Overview")
    }


def test_frozen_subset_manifest_is_valid_and_plans_exactly_48_runs():
    assert SUBSET_CSV.is_file()
    manifest = _manifest()
    candidates = batch.load_candidate_manifest(
        SUBSET_CSV, WORKBOOK, CV_ROOT, expected_count=SUBSET_SIZE, allow_subset=True,
    )
    assert len(candidates) == 12
    assert len({candidate.candidate_id for candidate in candidates}) == 12
    assert all(candidate.cv_path.is_file() for candidate in candidates)
    assert all(len(candidate.cv_sha256) == 64 for candidate in candidates)

    career_ids = {candidate.annotator_1_career_id for candidate in candidates}
    assert career_ids == {f"C{number:02d}" for number in range(1, 11)}
    assert {candidate.candidate_id for candidate in candidates} == {
        row["candidate_id"] for row in manifest["candidates"]
    }

    plan = batch.build_dry_run_plan(
        candidates, batch.ALL_CONFIGURATIONS, manifest_source=str(SUBSET_CSV),
    )
    assert plan["planned_configuration_runs"] == 48
    assert plan["candidate_count"] == 12
    assert plan["configurations"] == ["B0", "B2", "B3", "F"]
    assert plan["database_required"] is True
    assert plan["labels_evaluator_only"] is True
    assert plan["llm_calls"] == 0
    assert plan["database_operations"] == 0
    assert plan["inference_label_leakage"] is False
    assert plan["shared_frozen_bundle_per_candidate"] is False


def test_manifest_reports_researcher_defined_subset_without_stale_selection_metadata():
    manifest = _manifest()
    assert manifest["subset_version"] == "ablation-cv-subset-12-v3-20261206"
    assert manifest["subset_origin"] == "researcher_defined"
    assert "researcher" in manifest["selection_procedure"].lower()
    assert "43-candidate crosswalk" in manifest["selection_procedure"]
    assert STALE_SELECTION_KEYS.isdisjoint(manifest)
    assert len(manifest["candidates"]) == 12
    assert len({item["candidate_id"] for item in manifest["candidates"]}) == 12
    assert [item["candidate_id"] for item in manifest["candidates"]] == EXPECTED_IDS
    assert {item["selection_role"] for item in manifest["candidates"]} == {
        "researcher_selected"
    }
    assert manifest["historical_supporting_artifacts"]["crosswalk_43_candidates"][
        "path"
    ] == "docs/experiments/candidate_cv_career_crosswalk_draft.csv"
    assert "not the source" in manifest["historical_supporting_artifacts"][
        "crosswalk_43_candidates"
    ]["role"]


def test_ground_truth_provenance_matches_current_workbook_and_labels():
    manifest = _manifest()
    actual_hash = hashlib.sha256(WORKBOOK.read_bytes()).hexdigest()
    provenance = manifest["ground_truth_provenance"]
    assert provenance["workbook_sha256"] == actual_hash
    assert provenance["labels_validated_against_workbook"] is True
    assert provenance["workbook"] == "data/ground_truth/Candidate_Profiles_Data.xlsx"
    assert provenance["authoritative_workbook"] == (
        "data/ground_truth/Candidate_Profiles_Data.xlsx"
    )
    assert provenance["is_authoritative_workbook"] is True
    assert provenance["label_columns"] == ["annotator_1", "annotator_2"]
    assert provenance["labels_shared_identically_by_configurations"] == [
        "B0", "B2", "B3", "F",
    ]

    workbook_rows = _workbook_rows_by_id()
    assert provenance["workbook_candidate_count"] == len(workbook_rows)
    assert set(EXPECTED_IDS).issubset(workbook_rows)
    by_id = {item["candidate_id"]: item for item in manifest["candidates"]}
    expected_label_counts: dict[str, dict[str, int]] = {
        "annotator_1": {},
        "annotator_2": {},
    }
    for candidate_id in EXPECTED_IDS:
        row = workbook_rows[candidate_id]
        item = by_id[candidate_id]
        assert item["workbook_file"] == row["file"]
        assert item["category_label"] == row["annotator_1"]
        assert item["annotator_2"] == row["annotator_2"]
        for annotator in ("annotator_1", "annotator_2"):
            career_id = item[f"{annotator}_career_id"]
            expected_label_counts[annotator][career_id] = (
                expected_label_counts[annotator].get(career_id, 0) + 1
            )
        path = ROOT / item["proposed_cv_path"]
        assert path.is_file()
        assert item["cv_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()

    assert provenance["subset_label_counts"] == {
        annotator: dict(sorted(counts.items()))
        for annotator, counts in expected_label_counts.items()
    }

    # The raw annotator label is preserved even when it maps through the C09 alias.
    cybersecurity = by_id["H-CybersecurityAnalyst-1"]
    assert cybersecurity["category_label"] == "Cybersecurity Analyst"
    assert cybersecurity["annotator_1_career_id"] == "C09"
    assert cybersecurity["annotator_1_canonical_name"] == "Cybersecurity Engineer/Analyst"


def test_authoritative_workbook_is_the_single_ground_truth_source():
    assert batch.DEFAULT_WORKBOOK.resolve() == (
        batch.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK.resolve()
    )
    assert batch.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK == (
        ROOT / "data/ground_truth/Candidate_Profiles_Data.xlsx"
    )
    assert batch.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK.is_file()


def test_no_duplicate_ground_truth_workbook_files_exist():
    matches: list[Path] = []
    skipped = {".git", ".venv", "node_modules", "__pycache__"}
    for directory, subdirectories, filenames in os.walk(ROOT):
        subdirectories[:] = [name for name in subdirectories if name not in skipped]
        for filename in filenames:
            if filename == "Candidate_Profiles_Data.xlsx":
                matches.append((Path(directory) / filename).resolve())
    assert matches == [WORKBOOK.resolve()], (
        "expected exactly one ground-truth workbook; found "
        f"{[str(path) for path in matches]}"
    )


def test_all_four_configurations_use_identical_ground_truth_labels_from_single_workbook():
    candidates = batch.load_candidate_manifest(
        SUBSET_CSV, WORKBOOK, CV_ROOT, expected_count=SUBSET_SIZE, allow_subset=True,
    )
    workbook_rows = _workbook_rows_by_id()
    for candidate in candidates:
        row = workbook_rows[candidate.candidate_id]
        for annotator in ("annotator_1", "annotator_2"):
            # The subset loader maps the workbook label to the canonical career ID.
            assert row[annotator] == getattr(candidate, annotator)
            expected = getattr(candidate, f"{annotator}_career_id")
            observed = {}
            for configuration_id in batch.ALL_CONFIGURATIONS:
                case = batch._make_evaluation_case(
                    candidate, configuration_id, annotator, None
                )
                observed[configuration_id] = [
                    label.career_id
                    for label in case.references.recommendation.labels
                ]
            # Every configuration resolves to the same workbook label.
            assert set(map(tuple, observed.values())) == {(expected,)}
            assert set(observed) == {"B0", "B2", "B3", "F"}


def test_manifest_reports_independent_extraction_and_no_shared_bundle():
    manifest = _manifest()
    assert manifest["shared_frozen_bundle_per_candidate"] is False
    assert manifest["independent_original_cv_per_configuration"] is True
    independent = manifest["independent_extraction"]
    assert independent["required"] is True
    assert independent["shared_extracted_profile"] is False
    assert set(independent["configurations"]) == {"B0", "B2", "B3", "F"}
    assert "no llm" in independent["configurations"]["B3"].lower()
    assert "profile agent" in independent["configurations"]["F"].lower()
    assert manifest["planned_runs"] == 48
    assert manifest["same_candidates_for_all_configurations"] is True
    assert manifest["labels_policy"].startswith("evaluator_only")


def test_duplicate_career_categories_are_fullstack_and_machine_learning():
    manifest = _manifest()
    counts = manifest["subset_category_counts"]
    assert {key: value for key, value in counts.items() if value == 2} == {
        "C03": 2,
        "C07": 2,
    }
    assert len(counts) == 10


def test_freeze_script_emits_corrected_researcher_defined_manifest(tmp_path):
    from scripts import freeze_ablation_subset

    _, _, generated = freeze_ablation_subset.build_manifest(
        subset_csv_path=SUBSET_CSV,
        workbook_path=WORKBOOK,
        cv_root=CV_ROOT,
    )
    assert generated["subset_origin"] == "researcher_defined"
    assert generated["shared_frozen_bundle_per_candidate"] is False
    assert generated["independent_extraction"]["shared_extracted_profile"] is False
    assert STALE_SELECTION_KEYS.isdisjoint(generated)
    assert generated["ground_truth_provenance"]["workbook_sha256"] == hashlib.sha256(
        WORKBOOK.read_bytes()
    ).hexdigest()
    assert generated["ground_truth_provenance"]["is_authoritative_workbook"] is True
    assert generated["ground_truth_provenance"]["authoritative_workbook"] == (
        "data/ground_truth/Candidate_Profiles_Data.xlsx"
    )
    assert generated["ground_truth_provenance"]["label_columns"] == [
        "annotator_1", "annotator_2",
    ]
    assert [item["candidate_id"] for item in generated["candidates"]] == EXPECTED_IDS


def test_freeze_script_refuses_non_authoritative_workbook(tmp_path):
    from scripts import freeze_ablation_subset

    duplicate = tmp_path / "Candidate_Profiles_Data.xlsx"
    duplicate.write_bytes(WORKBOOK.read_bytes())
    with pytest.raises(freeze_ablation_subset.FreezeError, match="single authoritative workbook"):
        freeze_ablation_subset.build_manifest(
            subset_csv_path=SUBSET_CSV,
            workbook_path=duplicate,
            cv_root=CV_ROOT,
        )


def test_execution_ground_truth_validation_accepts_approved_workbook():
    provenance = batch.build_ground_truth_provenance(WORKBOOK, SUBSET_MANIFEST)
    assert provenance["workbook_hash_match"] is True
    batch.validate_ground_truth_provenance(provenance)


def test_execution_ground_truth_validation_refuses_post_approval_change(tmp_path):
    record = _manifest()
    record["ground_truth_provenance"]["workbook_sha256"] = "0" * 64
    altered = tmp_path / "altered.manifest.json"
    altered.write_text(json.dumps(record), encoding="utf-8")

    provenance = batch.build_ground_truth_provenance(WORKBOOK, altered)
    with pytest.raises(
        batch.BatchValidationError, match="changed after ablation approval"
    ):
        batch.validate_ground_truth_provenance(provenance)


def test_execution_ground_truth_validation_refuses_manifest_without_hash(tmp_path):
    record = _manifest()
    record.pop("ground_truth_provenance")
    without_hash = tmp_path / "no-hash.manifest.json"
    without_hash.write_text(json.dumps(record), encoding="utf-8")

    provenance = batch.build_ground_truth_provenance(WORKBOOK, without_hash)
    with pytest.raises(
        batch.BatchValidationError, match="does not record a valid ground-truth"
    ):
        batch.validate_ground_truth_provenance(provenance)


def test_execution_ground_truth_validation_refuses_duplicate_workbook(tmp_path):
    duplicate = tmp_path / "Candidate_Profiles_Data.xlsx"
    duplicate.write_bytes(WORKBOOK.read_bytes())

    provenance = batch.build_ground_truth_provenance(duplicate, SUBSET_MANIFEST)
    # Content is byte-identical, so the hash matches; the path guard must still refuse.
    assert provenance["workbook_hash_match"] is True
    assert provenance["is_authoritative_workbook"] is False
    with pytest.raises(
        batch.BatchValidationError, match="not the single authoritative workbook"
    ):
        batch.validate_ground_truth_provenance(provenance)


def _provenance_runner(
    tmp_path,
    *,
    subset_manifest_path,
    candidates=None,
    experiment_runner=None,
    bundle_builder=None,
):
    return batch.CandidateBatchRunner(
        candidates=candidates or [],
        configurations=["B0"],
        run_id="provenance-test",
        output_dir=tmp_path / "artifacts",
        bundle_cache=batch.RedactedBundleCache(tmp_path / "artifacts/frozen_inputs"),
        experiment_runner=experiment_runner or SimpleNamespace(),
        bundle_builder=bundle_builder or (lambda candidate: None),
        user_scope=lambda candidate: nullcontext(1),
        model="fake-model",
        extractor_prompt_sha256="e" * 64,
        ground_truth_workbook=WORKBOOK,
        subset_manifest_path=subset_manifest_path,
    )


def test_batch_runner_refuses_execution_when_workbook_changed_after_approval(tmp_path):
    record = _manifest()
    record["ground_truth_provenance"]["workbook_sha256"] = "0" * 64
    altered = tmp_path / "altered.manifest.json"
    altered.write_text(json.dumps(record), encoding="utf-8")

    runner = _provenance_runner(tmp_path, subset_manifest_path=altered)
    with pytest.raises(
        batch.BatchValidationError, match="changed after ablation approval"
    ):
        runner.run()


def test_batch_report_and_checkpoint_record_approved_workbook_provenance(tmp_path):
    from tests.test_batch_evaluation_runner import (
        _FakeExperimentRunner,
        _bundle,
        _temp_candidate,
    )

    runner = _provenance_runner(
        tmp_path,
        subset_manifest_path=SUBSET_MANIFEST,
        candidates=[_temp_candidate(tmp_path)],
        experiment_runner=_FakeExperimentRunner(),
        bundle_builder=lambda candidate: (_bundle(), [], {}),
    )
    report = runner.run()
    provenance = report["ground_truth_provenance"]
    assert provenance["workbook_hash_match"] is True
    assert provenance["workbook_sha256_actual"] == provenance["workbook_sha256_manifest"]
    assert provenance["workbook_sha256_manifest"] == hashlib.sha256(
        WORKBOOK.read_bytes()
    ).hexdigest()

    checkpoint = json.loads(
        (tmp_path / "artifacts/checkpoint.json").read_text(encoding="utf-8")
    )
    assert checkpoint["ground_truth_workbook_sha256"] == provenance[
        "workbook_sha256_manifest"
    ]


def test_cli_execute_refuses_post_approval_workbook_change_before_live_clients(
    tmp_path, monkeypatch, capsys
):
    record = _manifest()
    record["ground_truth_provenance"]["workbook_sha256"] = "0" * 64
    altered = tmp_path / "altered.manifest.json"
    altered.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(batch, "DEFAULT_SUBSET_MANIFEST", altered)
    monkeypatch.setattr(batch, "resolve_isolated_engine", lambda: pytest.fail("touched DB"))
    monkeypatch.setattr(batch, "GeminiClient", lambda: pytest.fail("constructed an LLM"))

    assert batch.main([
        "--subset-manifest", "--execute", "--approve-live-llm",
        "--cache-redacted-bundles", "--run-id", "guard-test",
        "--output-dir", str(tmp_path / "artifacts"),
    ]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "REFUSED"
    assert "changed after ablation approval" in payload["message"]
    assert not (tmp_path / "artifacts").exists()


def test_cli_execute_refuses_non_authoritative_workbook_before_live_clients(
    tmp_path, monkeypatch, capsys
):
    duplicate = tmp_path / "Candidate_Profiles_Data.xlsx"
    duplicate.write_bytes(WORKBOOK.read_bytes())
    monkeypatch.setattr(batch, "resolve_isolated_engine", lambda: pytest.fail("touched DB"))
    monkeypatch.setattr(batch, "GeminiClient", lambda: pytest.fail("constructed an LLM"))

    assert batch.main([
        "--subset-manifest", "--execute", "--approve-live-llm",
        "--cache-redacted-bundles", "--workbook", str(duplicate),
        "--run-id", "guard-test",
        "--output-dir", str(tmp_path / "artifacts"),
    ]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "REFUSED"
    assert "not the single authoritative workbook" in payload["message"]
    assert not (tmp_path / "artifacts").exists()


def test_subset_selection_rejects_a_source_without_all_ten_categories():
    rows = _rows(SOURCE_CROSSWALK)
    truncated = [row for row in rows if row["annotator_1_career_id"] != "C10"]
    with pytest.raises(SubsetSelectionError, match="exactly 10 career categories"):
        select_subset_rows(truncated)


def test_subset_loader_rejects_a_row_outside_the_workbook(tmp_path, monkeypatch):
    cv_root = tmp_path / "cvs"
    cv_root.mkdir()
    (cv_root / "candidate-1.txt").write_bytes(b"fixture")

    digest = hashlib.sha256(b"fixture").hexdigest()
    row = {
        "candidate_id": "candidate-1",
        "workbook_file": "candidate-1.txt",
        "proposed_cv_path": "candidate-1.txt",
        "cv_match_category": "EXACT",
        "cv_match_evidence": "fixture",
        "cv_sha256": digest,
        "annotator_1": "Data Analyst",
        "annotator_1_career_id": "C04",
        "annotator_1_canonical_name": "Data Analyst",
        "annotator_1_mapping_status": "EXACT",
        "annotator_2": "Data Analyst",
        "annotator_2_career_id": "C04",
        "annotator_2_canonical_name": "Data Analyst",
        "annotator_2_mapping_status": "EXACT",
        "annotator_agreement": "AGREE",
    }
    with (tmp_path / "crosswalk.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    monkeypatch.setattr(
        batch, "_xlsx_sheet_rows",
        lambda path, sheet: [{"user_id": "other-candidate", "file": "other.txt"}],
    )
    with pytest.raises(batch.BatchValidationError, match="not a subset of the workbook"):
        batch.load_candidate_manifest(
            tmp_path / "crosswalk.csv", tmp_path / "workbook.xlsx", cv_root,
            expected_count=1, allow_subset=True,
        )


def test_cli_subset_dry_run_plans_48_without_live_dependencies(monkeypatch, capsys):
    monkeypatch.setattr(batch, "resolve_isolated_engine", lambda: pytest.fail("dry-run touched DB"))
    monkeypatch.setattr(batch, "GeminiClient", lambda: pytest.fail("dry-run constructed an LLM"))
    assert batch.main([
        "--crosswalk", str(SUBSET_CSV), "--subset-manifest", "--dry-run",
    ]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["planned_configuration_runs"] == 48
    assert plan["candidate_count"] == 12
    assert plan["llm_calls"] == 0
    assert plan["database_operations"] == 0
    assert plan["shared_frozen_bundle_per_candidate"] is False


def test_cli_subset_mode_uses_subset_crosswalk_and_normal_mode_keeps_default(
    monkeypatch, capsys
):
    monkeypatch.setattr(batch, "resolve_isolated_engine", lambda: pytest.fail("dry-run touched DB"))
    monkeypatch.setattr(batch, "GeminiClient", lambda: pytest.fail("dry-run constructed an LLM"))
    real_loader = batch.load_candidate_manifest
    seen: list[Path] = []

    def recording_loader(crosswalk_path=batch.DEFAULT_CROSSWALK, *args, **kwargs):
        seen.append(Path(crosswalk_path))
        return real_loader(crosswalk_path, *args, **kwargs)

    # --subset-manifest selects the frozen 12-row crosswalk without --crosswalk.
    monkeypatch.setattr(batch, "load_candidate_manifest", recording_loader)
    assert batch.main(["--subset-manifest", "--dry-run"]) == 0
    subset_plan = json.loads(capsys.readouterr().out)
    assert seen == [SUBSET_CSV]
    assert subset_plan["candidate_count"] == 12
    assert Path(subset_plan["manifest_source"]) == SUBSET_CSV

    # Normal mode still selects the original 43-row crosswalk.
    def normal_loader(crosswalk_path=batch.DEFAULT_CROSSWALK, *args, **kwargs):
        seen.append(Path(crosswalk_path))
        return []

    monkeypatch.setattr(batch, "load_candidate_manifest", normal_loader)
    assert batch.main(["--dry-run"]) == 0
    normal_plan = json.loads(capsys.readouterr().out)
    assert seen == [SUBSET_CSV, SOURCE_CROSSWALK]
    assert len(_rows(SOURCE_CROSSWALK)) == 43
    assert Path(normal_plan["manifest_source"]) == SOURCE_CROSSWALK


def test_cli_subset_dry_run_records_actual_workbook_hash_without_changing_manifest(monkeypatch, capsys):
    monkeypatch.setattr(batch, "resolve_isolated_engine", lambda: pytest.fail("dry-run touched DB"))
    monkeypatch.setattr(batch, "GeminiClient", lambda: pytest.fail("dry-run constructed an LLM"))
    manifest_before = SUBSET_MANIFEST.read_bytes()
    workbook_before = WORKBOOK.read_bytes()

    assert batch.main([
        "--crosswalk", str(SUBSET_CSV), "--subset-manifest", "--dry-run",
    ]) == 0
    plan = json.loads(capsys.readouterr().out)

    actual_hash = hashlib.sha256(workbook_before).hexdigest()
    manifest_hash = json.loads(manifest_before)["ground_truth_provenance"]["workbook_sha256"]
    assert plan["source_workbook_sha256_actual"] == actual_hash
    assert plan["source_workbook_sha256_manifest"] == manifest_hash
    assert plan["source_workbook_hash_match"] is (manifest_hash == actual_hash)
    if manifest_hash != actual_hash:
        assert plan["source_workbook_hash_warning"]
    assert SUBSET_MANIFEST.read_bytes() == manifest_before
    assert WORKBOOK.read_bytes() == workbook_before
