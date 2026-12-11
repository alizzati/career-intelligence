"""Tests for the offline Verification Agent fault-injection evaluation."""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import os
import sys

import pytest

BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _path in (BACKEND_ROOT, os.path.join(BACKEND_ROOT, "scripts"), os.path.join(BACKEND_ROOT, "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import eval_verifier_fault_injection as harness  # noqa: E402


def _non_pass(result):
    return {check.check for check in result.checks if check.status != "PASS"}


# ------------------------------------------------------------------ catalogue
def test_fault_catalogue_covers_every_required_check():
    faults = {fault.fault_id: fault for fault in harness.build_fault_catalogue()}
    assert set(faults) == set(harness.REQUIRED_FAULT_IDS)

    scenario = harness.build_scenarios()[0]
    expected = {
        "score_tampering": {
            "recommendation.C001.deterministic_score",
            "recommendation.ranking",
        },
        "rank_swap": {"recommendation.ranking"},
        "unknown_skill_id": {"recommendation.C001.skill_categories"},
        "roadmap_emptied": {"roadmap.gap_coverage"},
        "roadmap_non_gap_item": {
            "roadmap.valid_skill_items",
            "roadmap.gap_coverage",
        },
        "narrative_category_mismatch": {"skill_gap.narrative_categories"},
        "evidenced_without_accepted_evidence": {
            "user_evidence.accepted_required_for_evidenced",
            "skill_gap.deterministic_result",
        },
        "linked_without_evidence": {"user_evidence.effective_status"},
    }
    for fault_id, checks in expected.items():
        assert faults[fault_id].expected_checks(scenario) == frozenset(checks)


# ------------------------------------------------------------------ scenarios
def test_scenarios_provide_at_least_five_clean_controls():
    scenarios = harness.build_scenarios()
    assert len(scenarios) >= 5
    assert len({scenario.scenario_id for scenario in scenarios}) == len(scenarios)
    for scenario in scenarios:
        result = harness._run_verifier(scenario)
        assert result.status == "PASS", scenario.scenario_id
        assert _non_pass(result) == set(), scenario.scenario_id


def test_each_fault_detects_all_expected_checks_on_every_scenario():
    scenarios = harness.build_scenarios()
    faults = harness.build_fault_catalogue()
    clean_flags = {
        scenario.scenario_id: _non_pass(harness._run_verifier(scenario))
        for scenario in scenarios
    }
    assert all(not flags for flags in clean_flags.values())

    for fault in faults:
        for scenario in scenarios:
            run = harness._run_fault(scenario, fault)
            undetected = run.expected_ids - run.reported_ids
            collateral = (
                run.reported_ids - run.expected_ids - clean_flags[scenario.scenario_id]
            )
            assert not undetected, (fault.fault_id, scenario.scenario_id, undetected)
            assert not collateral, (fault.fault_id, scenario.scenario_id, collateral)


# --------------------------------------------------------------- acceptance
def test_base_fixture_is_clean_and_passes():
    scenario = harness.scenario_from_base_fixture()
    result = harness._run_verifier(scenario)
    assert result.status == "PASS"
    assert _non_pass(result) == set()


def test_score_tampering_on_c001_flags_score_and_ranking():
    scenario = harness.scenario_from_base_fixture()
    fault = next(
        item for item in harness.build_fault_catalogue()
        if item.fault_id == "score_tampering"
    )
    run = harness._run_fault(scenario, fault)
    assert harness._check_id(
        scenario.scenario_id, "recommendation.C001.deterministic_score"
    ) in run.reported_ids
    assert harness._check_id(
        scenario.scenario_id, "recommendation.ranking"
    ) in run.reported_ids


def test_emptying_roadmap_flags_gap_coverage():
    scenario = harness.scenario_from_base_fixture()
    fault = next(
        item for item in harness.build_fault_catalogue()
        if item.fault_id == "roadmap_emptied"
    )
    run = harness._run_fault(scenario, fault)
    assert run.reported_ids == {f"{scenario.scenario_id}|roadmap.gap_coverage"}


# ------------------------------------------------------------------- metrics
@pytest.fixture(scope="module")
def evaluation():
    scenarios = harness.build_scenarios()
    faults = harness.build_fault_catalogue()
    return scenarios, faults, harness.evaluate(scenarios, faults)


def test_overall_metrics_state_n_and_wilson_interval(evaluation):
    scenarios, faults, result = evaluation
    overall = result["overall"]
    assert overall["n_runs"] == len(scenarios) * len(faults) == 40
    assert overall["n_expected_injections"] > 0
    assert overall["detection_metrics"]["detection_recall"] == 1.0
    assert overall["detection_metrics"]["detection_precision"] == 1.0
    assert overall["detection_metrics"]["tp"] == overall["n_expected_injections"]
    assert overall["detection_metrics"]["fp"] == 0
    assert overall["detection_metrics"]["fn"] == 0
    assert overall["n_undetected"] == 0
    assert overall["n_collateral_flags"] == 0

    interval = overall["recall_wilson_95ci"]
    assert interval["n"] == overall["n_expected_injections"]
    assert interval["successes"] == interval["n"]
    assert interval["point"] == 1.0
    assert 0.0 < interval["lower"] < 1.0
    assert interval["upper"] == pytest.approx(1.0)


def test_clean_control_false_positive_rate_is_reported(evaluation):
    scenarios, _, result = evaluation
    clean = result["clean_controls"]
    assert clean["n"] == len(scenarios) == 5
    assert clean["status_pass_count"] == 5
    assert clean["flag_count"] == 0
    assert clean["false_positive_rate"] == 0.0
    assert clean["detection_metrics"]["detection_recall"] is None
    assert clean["detection_metrics"]["detection_precision"] is None


def test_per_fault_rows_report_n_and_detection_metrics_contract(evaluation):
    _, faults, result = evaluation
    assert [row["fault_id"] for row in result["fault_results"]] == [
        fault.fault_id for fault in faults
    ]
    for row in result["fault_results"]:
        metrics = row["detection_metrics"]
        assert set(metrics) >= {
            "detection_recall",
            "detection_precision",
            "false_positive_rate",
            "tp",
            "fp",
            "fn",
        }
        assert row["n_runs"] == 5
        assert row["n_expected_injections"] == row["n_detected"]
        assert row["n_undetected"] == 0
        assert row["recall_wilson_95ci"]["n"] == row["n_expected_injections"]


# -------------------------------------------------------------------- report
def test_result_document_marks_semantic_review_not_evaluated():
    scenarios = harness.build_scenarios()
    faults = harness.build_fault_catalogue()
    result = harness.evaluate(scenarios, faults)
    provenance = {
        "git_commit": "deadbeef",
        "git_dirty": True,
        "git_dirty_file_count": 1,
        "git_dirty_files": ["example"],
        "repo_root": ".",
        "input_sha256": {"backend/tests/test_verification_agent_unit.py": "abc"},
    }
    document = harness.build_result_document(
        analysis_id="unit-test",
        generated_at="2026-12-07T00:00:00Z",
        provenance=provenance,
        scenarios=scenarios,
        faults=faults,
        evaluation=result,
    )
    assert document["schema_version"] == harness.SCHEMA_VERSION
    assert document["analysis_id"] == "unit-test"
    assert document["design"]["n_scenarios"] == 5
    assert document["design"]["n_faults"] == 8
    assert document["design"]["n_fault_runs"] == 40
    assert document["design"]["llm_calls"] == 0
    assert document["design"]["semantic_review"]["status"] == harness.SEMANTIC_NOT_EVALUATED
    assert "requires live LLM" in document["design"]["semantic_review"]["status"]

    markdown = harness.build_markdown(document)
    assert "# Verification Agent fault-injection evaluation" in markdown
    assert "n fault runs (scenarios x faults):** 40" in markdown
    assert "not evaluated (requires live LLM" in markdown


# --------------------------------------------------------------- main / safety
def test_main_writes_results_json_and_markdown(tmp_path):
    output_root = tmp_path / "evaluation"
    exit_code = harness.main([
        "--output-root", str(output_root),
        "--analysis-id", "fixture-run",
    ])
    assert exit_code == 0
    target = output_root / "fixture-run"
    assert sorted(path.name for path in target.iterdir()) == ["results.json", "results.md"]

    document = json.loads((target / "results.json").read_text(encoding="utf-8"))
    assert document["analysis_id"] == "fixture-run"
    assert document["overall"]["n_runs"] == 40
    assert document["overall"]["n_expected_injections"] == 45
    assert document["clean_controls"]["flag_count"] == 0
    assert document["provenance"]["input_sha256"]
    assert document["provenance"]["git_commit"] is not None
    assert (target / "results.md").read_text(encoding="utf-8").strip()


def test_atomic_write_refuses_to_overwrite_existing_results(tmp_path):
    target = tmp_path / "evaluation" / "existing"
    target.mkdir(parents=True)
    sentinel = target / "results.json"
    sentinel.write_text("do-not-overwrite", encoding="utf-8")

    with pytest.raises(harness.EvaluationError, match="refusing to overwrite"):
        harness._atomic_directory_write(
            target,
            {"results.json": "new", "results.md": "new"},
        )
    assert sentinel.read_text(encoding="utf-8") == "do-not-overwrite"


def test_missing_input_file_is_refused(tmp_path):
    with pytest.raises(harness.EvaluationError, match="required input file is missing"):
        harness.hash_input_files([tmp_path / "does-not-exist.py"])


def test_main_refuses_non_default_seed_without_writing(tmp_path):
    output_root = tmp_path / "evaluation"
    assert harness.main([
        "--output-root", str(output_root),
        "--analysis-id", "seed-run",
        "--seed", "1",
    ]) == 2
    assert not (output_root / "seed-run").exists()


def test_main_refuses_unsafe_analysis_id_without_writing(tmp_path):
    output_root = tmp_path / "evaluation"
    assert harness.main([
        "--output-root", str(output_root),
        "--analysis-id", "../escape",
    ]) == 2
    assert not (output_root / "escape").exists()


# -------------------------------------------------------------------- helpers
def _snapshot(scenario):
    return (
        [item.model_dump() for item in scenario.recommendations],
        scenario.skill_gap.model_dump(),
        scenario.roadmap.model_dump(),
        scenario.profile.model_dump(),
    )


def test_every_mutation_works_on_a_copy_and_does_not_touch_the_clean_scenario():
    scenario = harness.build_scenarios()[0]
    before = _snapshot(scenario)
    for fault in harness.build_fault_catalogue():
        mutated = fault.mutate(scenario)
        assert _snapshot(scenario) == before, fault.fault_id
        assert _snapshot(mutated) != before, fault.fault_id


def test_deterministic_text_guard_refuses_llm_text():
    scenario = harness.scenario_from_base_fixture()
    mutated = copy.deepcopy(scenario)
    mutated.recommendations[0] = mutated.recommendations[0].model_copy(
        update={"reasoning_source": "llm"}
    )
    with pytest.raises(harness.EvaluationError, match="live semantic review"):
        harness._assert_deterministic_text(mutated)


def test_hash_input_files_returns_deterministic_sha256(tmp_path):
    source = tmp_path / "input.txt"
    source.write_bytes(b"deterministic-bytes")
    hashes = harness.hash_input_files([source])
    assert hashes == {
        str(source.resolve()): hashlib.sha256(b"deterministic-bytes").hexdigest()
    }


def test_display_path_and_default_analysis_id():
    tracked = harness.BACKEND_ROOT / "app" / "agents" / "verification_agent.py"
    assert harness._display_path(tracked) == "backend/app/agents/verification_agent.py"
    now = dt.datetime(2026, 12, 7, 1, 2, 3, tzinfo=dt.timezone.utc)
    assert harness._default_analysis_id(now) == (
        "20261207T010203Z_verifier-fault-injection"
    )


def test_format_helpers_mark_undefined_metrics():
    assert harness._format_ratio(None) == "n/a"
    assert harness._format_ratio(0.5) == "0.5000"
    assert "n/a" in harness._format_interval({
        "point": None, "lower": None, "upper": None, "n": 0, "successes": 0,
    })
    assert "[0.1000, 0.5000]" in harness._format_interval({
        "point": 0.3, "lower": 0.1, "upper": 0.5, "n": 10, "successes": 3,
    })


def test_git_provenance_has_the_required_fields():
    provenance = harness.collect_git_provenance()
    assert set(provenance) == {
        "git_commit",
        "git_dirty",
        "git_dirty_file_count",
        "git_dirty_files",
    }
    assert provenance["git_commit"] is None or len(provenance["git_commit"]) == 40
    assert isinstance(provenance["git_dirty"], bool)
    assert provenance["git_dirty_file_count"] == len(provenance["git_dirty_files"])


def test_run_verifier_wraps_failures_with_scenario_context(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(harness.fixture, "run_agent", boom)
    with pytest.raises(harness.EvaluationError, match="verifier raised"):
        harness._run_verifier(harness.scenario_from_base_fixture())


# -------------------------------------------------------------------- wilson
def test_wilson_interval_boundaries_and_known_value():
    empty = harness.wilson_interval(0, 0)
    assert empty["point"] is None and empty["lower"] is None and empty["upper"] is None

    complete = harness.wilson_interval(10, 10)
    assert complete["point"] == 1.0
    assert complete["upper"] == pytest.approx(1.0)
    assert 0.70 < complete["lower"] < 0.73

    zero = harness.wilson_interval(0, 10)
    assert zero["point"] == 0.0
    assert zero["lower"] == 0.0
    assert 0.25 < zero["upper"] < 0.35

    with pytest.raises(ValueError):
        harness.wilson_interval(11, 10)
