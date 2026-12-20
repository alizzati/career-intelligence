from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from app.evaluation import batch_runner as batch

ROOT = Path(__file__).resolve().parents[2]
SUBSET_CSV = (
    ROOT
    / "docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261218.csv"
)
SUBSET_MANIFEST = (
    ROOT
    / "docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261218.manifest.json"
)
WORKBOOK = ROOT / "data/ground_truth/Candidate_Profiles_Data.xlsx"
CV_ROOT = ROOT / "data/ablation_inputs/ablation_new_12_cv"
EXPECTED_IDS = [f"Profile ({number})" for number in range(27, 39)]


def test_new_12cv_manifest_validates_and_plans_48_runs():
    manifest = json.loads(SUBSET_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["subset_version"] == "ablation-new-12cv-v1-20261218"
    assert manifest["subset_origin"] == "researcher_defined"
    assert manifest["subset_size"] == 12
    assert manifest["planned_runs"] == 48
    assert manifest["source_cv_root"] == "data/ablation_inputs/ablation_new_12_cv"
    assert manifest["shared_frozen_bundle_per_candidate"] is False
    assert manifest["independent_original_cv_per_configuration"] is True
    assert [item["candidate_id"] for item in manifest["candidates"]] == EXPECTED_IDS

    actual_hash = hashlib.sha256(WORKBOOK.read_bytes()).hexdigest()
    provenance = manifest["ground_truth_provenance"]
    assert provenance["workbook"] == "data/ground_truth/Candidate_Profiles_Data.xlsx"
    assert provenance["workbook_sha256"] == actual_hash
    assert provenance["labels_validated_against_workbook"] is True

    candidates = batch.load_candidate_manifest(
        SUBSET_CSV,
        WORKBOOK,
        CV_ROOT,
        expected_count=12,
        allow_subset=True,
    )
    assert [candidate.candidate_id for candidate in candidates] == EXPECTED_IDS
    assert all(candidate.cv_path.is_file() for candidate in candidates)
    assert all(
        candidate.cv_sha256
        == hashlib.sha256(candidate.cv_path.read_bytes()).hexdigest()
        for candidate in candidates
    )

    plan = batch.build_dry_run_plan(
        candidates,
        batch.ALL_CONFIGURATIONS,
        manifest_source=str(SUBSET_CSV),
        workbook_path=WORKBOOK,
        subset_manifest_path=SUBSET_MANIFEST,
    )
    assert plan["candidate_count"] == 12
    assert plan["planned_configuration_runs"] == 48
    assert plan["configurations"] == ["B0", "B2", "B3", "F"]
    assert plan["source_workbook_hash_match"] is True
    assert plan["llm_calls"] == 0
    assert plan["database_operations"] == 0


def test_cli_new_subset_flags_dry_run_without_live_dependencies(monkeypatch, capsys):
    monkeypatch.setattr(
        batch, "resolve_isolated_engine", lambda: pytest.fail("dry-run touched DB")
    )
    monkeypatch.setattr(
        batch, "GeminiClient", lambda: pytest.fail("dry-run constructed an LLM")
    )
    assert (
        batch.main(
            [
                "--subset-manifest",
                "--subset-crosswalk",
                str(SUBSET_CSV),
                "--subset-manifest-file",
                str(SUBSET_MANIFEST),
                "--cv-root",
                str(CV_ROOT),
                "--workbook",
                str(WORKBOOK),
                "--run-id",
                "new-subset-dry-run-test",
                "--dry-run",
            ]
        )
        == 0
    )
    plan = json.loads(capsys.readouterr().out)
    assert Path(plan["manifest_source"]) == SUBSET_CSV
    assert plan["candidate_count"] == 12
    assert plan["planned_configuration_runs"] == 48
    assert plan["source_workbook_hash_match"] is True
    assert plan["source_workbook_sha256_manifest"] == hashlib.sha256(
        WORKBOOK.read_bytes()
    ).hexdigest()
