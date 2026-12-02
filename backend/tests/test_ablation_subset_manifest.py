from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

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


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [
            {key: (value or "").strip() for key, value in row.items()}
            for row in csv.DictReader(handle)
        ]


def test_frozen_subset_manifest_is_valid_and_plans_exactly_48_runs():
    assert SUBSET_CSV.is_file()
    manifest = json.loads(SUBSET_MANIFEST.read_text(encoding="utf-8"))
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


def test_authoritative_subset_version_and_hashes_are_internally_consistent():
    manifest = json.loads(SUBSET_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["subset_version"] == "ablation-cv-subset-12-v2-20261202"
    assert manifest["source_workbook_sha256"] == hashlib.sha256(WORKBOOK.read_bytes()).hexdigest()
    assert len(manifest["candidates"]) == 12
    assert len({c["candidate_id"] for c in manifest["candidates"]}) == 12
    expected_ids = [
        "A-Backend_Software_Engineer-1", "A-Data_Analyst-1", "A-Data_Engineer-1",
        "A-Data_Scientist-1", "A-DevOps_Engineer-1",
        "A-Frontend-Software-Engineer-1", "A-Fullstack_Software_Engineer-1",
        "A-Machine_Learning-1", "A-Machine_Learning-2", "A-QA_Engineer-1",
        "SoftwareIzz", "H-CybersecurityAnalyst-1",
    ]
    assert [c["candidate_id"] for c in manifest["candidates"]] == expected_ids
    for candidate in manifest["candidates"]:
        path = ROOT / candidate["proposed_cv_path"]
        assert path.is_file()
        assert candidate["cv_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest["planned_runs"] == 48
    assert manifest["same_candidates_for_all_configurations"] is True
    assert manifest["labels_policy"].startswith("evaluator_only")


def test_duplicate_career_categories_are_fullstack_and_machine_learning():
    manifest = json.loads(SUBSET_MANIFEST.read_text(encoding="utf-8"))
    counts = manifest["subset_category_counts"]
    assert {key: value for key, value in counts.items() if value == 2} == {"C03": 2, "C07": 2}
    assert len(counts) == 10
    extras = manifest["additional_candidates"]
    assert len(extras) == 2
    by_id = {candidate["candidate_id"]: candidate for candidate in manifest["candidates"]}
    assert {by_id[item]["annotator_1_career_id"] for item in extras} == {"C03", "C07"}


def test_subset_selection_rejects_a_source_without_all_ten_categories():
    rows = _rows(SOURCE_CROSSWALK)
    truncated = [row for row in rows if row["annotator_1_career_id"] != "C10"]
    with pytest.raises(SubsetSelectionError, match="exactly 10 career categories"):
        select_subset_rows(truncated)


def test_subset_loader_rejects_a_row_outside_the_workbook(tmp_path, monkeypatch):
    cv_root = tmp_path / "cvs"
    cv_root.mkdir()
    (cv_root / "candidate-1.txt").write_bytes(b"fixture")
    import hashlib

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
    manifest_hash = json.loads(manifest_before)["source_workbook_sha256"]
    assert plan["source_workbook_sha256_actual"] == actual_hash
    assert plan["source_workbook_sha256_manifest"] == manifest_hash
    assert plan["source_workbook_hash_match"] is (manifest_hash == actual_hash)
    if manifest_hash != actual_hash:
        assert plan["source_workbook_hash_warning"]
    assert SUBSET_MANIFEST.read_bytes() == manifest_before
    assert WORKBOOK.read_bytes() == workbook_before
