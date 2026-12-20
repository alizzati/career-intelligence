"""Focused offline regressions for Phase 2 runtime/reproducibility remediation.

No database, LLM, API, or live experiment is used. All OKB data is an in-memory
fixture and all workflows/LLMs are test doubles.
"""
from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.evaluation import batch_runner as batch
from app.evaluation.baseline_inference import BaselineInferenceAgent
from app.evaluation.configurations import (
    CONFIGURATION_DEFINITIONS,
    FROZEN_MAX_VERIFICATION_REVISIONS,
    ConfigurationDefinition,
    assert_frozen_revision_limit,
    get_configuration,
)
from app.evaluation.evaluator import evaluate_case
from app.evaluation.experiment_store import ExperimentStore
from app.evaluation.okb_snapshot import SnapshotRetrieval, build_snapshot_views
from app.evaluation.runner import (
    ExperimentRunner,
    OkbSnapshot,
    _classify_exception,
    _classify_workflow_error,
    fingerprint_bundle,
)
from app.evaluation.schemas import (
    CareerRelevanceLabel,
    EvaluationCase,
    EvaluationReferences,
    RecommendationReference,
)
from app.inspection.recorder import sha256_text
from app.schemas.verification import VerificationCheck, VerificationResult
from app.services.retrieval_service import RequestScopedRetrieval
from app.workflows.career_workflow import CareerWorkflow


# --------------------------------------------------------------------------- fixtures

def _bundle():
    from app.evaluation.baseline_inference import FrozenProfileBundle, SkillMention

    return FrozenProfileBundle(
        extracted_cv_text="[REDACTED] Python project work",
        skill_mentions=[
            SkillMention(
                mention_id="m0001", text="Python", evidence_spans=["Python project"]
            )
        ],
    )


def _snapshot() -> OkbSnapshot:
    rows = {
        "careers": [
            {"career_id": f"C{index:02d}", "canonical_name": f"Career {index}", "domain": "Data"}
            for index in range(1, 11)
        ],
        "skills": [
            {"skill_id": "S01", "canonical_name": "Python", "skill_group_id": "G01", "status": "ACTIVE"},
            {"skill_id": "S02", "canonical_name": "SQL", "skill_group_id": "G01", "status": "ACTIVE"},
        ],
        "career_skills": [
            {
                "relationship_id": "R01", "career_id": "C01", "skill_id": "S01",
                "evidence_class": "direct", "confidence": "high",
                "mapping_method": "manual", "evidence_source": "KBJI",
            },
            {
                "relationship_id": "R02", "career_id": "C01", "skill_id": "S02",
                "evidence_class": "direct", "confidence": "high",
                "mapping_method": "manual", "evidence_source": "SKKNI",
            },
        ],
    }
    views = build_snapshot_views(rows)
    payload = {
        "schema": "okb_snapshot/3.0",
        "components": rows,
        "views": views,
    }
    fingerprint = sha256_text(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    )
    return OkbSnapshot(
        fingerprint=fingerprint,
        counts={name: len(value) for name, value in rows.items()},
        components=list(rows),
        rows=rows,
        views=views,
    )


def _baseline_state(configuration_id: str) -> dict:
    recommendations = [
        {
            "career_id": f"C{index:02d}",
            "rank": index,
            "rationale": "Profile evidence supports this ranking.",
        }
        for index in range(1, 11)
    ]
    if configuration_id == "B0":
        gap = {
            "career_id": "C01",
            "career_name": "Career 1",
            "candidate_skills": ["Python"],
            "expected_skills": ["Python", "SQL"],
            "matched_skills": ["Python"],
            "missing_or_insufficient_skills": ["SQL"],
            "unmatched_user_claims": [],
            "evidence_or_explanation": "Python is stated in the supplied CV.",
            "generating_method": "llm_internal_inference_without_okb",
        }
    else:
        gap = {
            "career_id": "C01",
            "matched_evidenced": ["S01"],
            "matched_claimed_only": [],
            "missing": ["S02"],
            "unmatched_user_claims": [],
            "claim_matches": {"S01": ["m0001"]},
            "claim_evidence": {
                "S01": [
                    {"mention_id": "m0001", "evidence_spans": ["Python project"]}
                ]
            },
        }
    return {
        "configuration_id": configuration_id,
        "final_status": "UNVERIFIED",
        "stage": "final_result",
        "revision_count": 0,
        "errors": [],
        "baseline_result": {
            "configuration_id": configuration_id,
            "recommendations": recommendations,
            "skill_gap": gap,
            "roadmap": {"status": "NOT_APPLICABLE", "reason": "no roadmap"},
            "verification": {"status": "NOT_APPLICABLE", "reason": "no verifier"},
        },
        "recommendations": recommendations,
        "skill_gap": None,
        "roadmap": None,
        "verification": None,
        "first_pass_verification_status": None,
    }


def _standard_state(configuration_id: str) -> dict:
    full = configuration_id == "F"
    return {
        "configuration_id": configuration_id,
        "final_status": "UNVERIFIED" if configuration_id == "B3" else "VERIFIED",
        "stage": "final_result",
        "revision_count": 0,
        "errors": [],
        "recommendations": [
            {
                "career_id": "C01",
                "fit_score": 0.9,
                "matched_skills": [{"skill_id": "S01"}],
                "claimed_only_skills": [],
                "missing_skills_preview": [{"skill_id": "S02"}],
            }
        ],
        "skill_gap": {
            "skill_gap": {
                "career_id": "C01",
                "matched_evidenced": [{"skill_id": "S01"}],
                "matched_claimed_only": [],
                "missing": [{"skill_id": "S02"}],
                "unmatched_user_claims": [],
            }
        },
        "roadmap": {
            "items": [
                {
                    "skill_id": "S02",
                    "gap_status": "missing",
                    "learning_action": "develop_skill",
                    "knowledge_base_basis": "frozen OKB relation",
                }
            ]
        },
        "verification": {"status": "PASS", "checks": []} if full else None,
        "first_pass_verification_status": "PASS" if full else None,
        "verification_invoked": full,
        "verification_completed": full,
        "verification_status": "PASS" if full else "NOT_APPLICABLE",
        "verification_revision_count": 0,
        "evidence_recheck_count": 0,
        "total_revision_count": 0,
    }


def _state_for(configuration_id: str) -> dict:
    return (
        _baseline_state(configuration_id)
        if get_configuration(configuration_id).uses_baseline_inference
        else _standard_state(configuration_id)
    )


class _FakeLLM:
    def __init__(self, payload: dict):
        self.payload = payload
        self.calls: list[dict] = []

    def complete_json(self, *, system, user, max_tokens):
        self.calls.append({"system": system, "user": user, "max_tokens": max_tokens})
        return self.payload


class _FakeWorkflow:
    def __init__(self, configuration_id: str):
        self.configuration_id = configuration_id
        self.calls: list[dict] = []
        self.okb_snapshot = None
        self.retrieval = None

    def run(self, **kwargs):
        self.calls.append(kwargs)
        return _state_for(self.configuration_id)


def _runner(tmp_path, *, workflow_factory=None, okb_provider=None, llm_client=None):
    store = ExperimentStore(tmp_path / "experiments")
    runner = ExperimentRunner(
        store=store,
        llm_client=llm_client,
        career_labels=None,
        workflow_factory=workflow_factory,
        okb_fingerprint_provider=okb_provider,
        git_provenance_provider=lambda: {"git_commit": "offline", "git_dirty": False},
        enforce_database_isolation=False,
    )
    return runner, store


def _record_for(runner, configuration_id: str, state: dict, snapshot=None):
    prepared = runner._prepare(
        case_id="case-offline", run_id="run-offline",
        cv_text=_bundle().extracted_cv_text, bundle=None, metadata=None,
    )
    return runner._build_record(
        prepared=prepared,
        configuration_id=configuration_id,
        user_id=1,
        timeout_seconds=None,
        state=state,
        execution_status="success",
        error_type=None,
        error_message=None,
        error_stage=None,
        okb_snapshot=snapshot,
        okb_error=None,
        workflow=SimpleNamespace(),
        llm_calls=[],
        started_at="2026-01-01T00:00:00Z",
        completed_at="2026-01-01T00:00:01Z",
        duration_ms=1.0,
    )


# --------------------------------------------------------------- priority A: capabilities

def test_all_frozen_configurations_pass_capability_validation():
    assert set(CONFIGURATION_DEFINITIONS) == {"B0", "B2", "B3", "F"}
    b0, b2, b3, full = (get_configuration(item) for item in ("B0", "B2", "B3", "F"))

    assert b0.uses_baseline_inference and not b0.uses_occupational_kb
    assert b0.uses_skill_gap and b0.llm_decides_skill_gap
    assert not b0.uses_learning_roadmap
    assert not b0.uses_verification_agent and not b0.uses_revision_loop

    assert b2.uses_baseline_inference and b2.uses_occupational_kb
    assert b2.uses_skill_gap and b2.llm_decides_skill_gap
    assert not b2.uses_deterministic_matching
    assert not b2.uses_learning_roadmap and not b2.uses_verification_agent

    assert b3.uses_standard_graph and b3.uses_occupational_kb
    assert b3.uses_skill_gap and b3.uses_learning_roadmap
    assert not b3.llm_decides_ranking and not b3.llm_decides_skill_gap
    assert not b3.uses_verification_agent and not b3.uses_revision_loop

    assert full.uses_standard_graph and full.uses_occupational_kb
    assert full.uses_verification_agent and full.uses_revision_loop
    assert full.uses_skill_gap and full.uses_learning_roadmap


@pytest.mark.parametrize(
    ("base_id", "overrides"),
    [
        ("B3", {"llm_decides_ranking": True}),
        ("B0", {"uses_deterministic_matching": True, "llm_decides_ranking": False}),
        ("B0", {"uses_deterministic_matching": False, "llm_decides_ranking": False}),
        ("B3", {"llm_decides_skill_gap": True}),
        ("B0", {"uses_learning_roadmap": True}),
        ("B3", {"uses_verification_agent": True, "uses_learning_roadmap": False}),
        ("B3", {"uses_revision_loop": True}),
        ("B0", {"uses_revision_loop": True}),
    ],
)
def test_invalid_capability_combinations_are_rejected(base_id, overrides):
    data = get_configuration(base_id).model_dump()
    data.update(overrides)
    with pytest.raises(ValueError):
        ConfigurationDefinition.model_validate(data)


def test_baseline_configurations_do_not_compile_the_standard_graph():
    b0 = CareerWorkflow(configuration_id="B0", llm_client=_FakeLLM({}))
    b2 = CareerWorkflow(
        configuration_id="B2", llm_client=_FakeLLM({}), okb_snapshot=_snapshot()
    )
    b3 = CareerWorkflow(configuration_id="B3")
    full = CareerWorkflow(configuration_id="F")

    assert b0.graph is None and b2.graph is None
    assert b3.graph is not None and full.graph is not None
    assert b0.baseline_agent is not None and b2.baseline_agent is not None
    assert b3.baseline_agent is None and full.baseline_agent is None

    b3_nodes = set(b3.graph.get_graph().nodes)
    assert "verification" not in b3_nodes and "verification_decision" not in b3_nodes
    assert "skill_gap_analysis" in b3_nodes and "learning_roadmap" in b3_nodes

    full_nodes = set(full.graph.get_graph().nodes)
    assert "verification" in full_nodes and "verification_decision" in full_nodes


def test_b0_snapshot_rejection_and_no_snapshot_resolution(tmp_path):
    def forbidden_provider():
        raise AssertionError("B0 must not resolve an OKB snapshot")

    runner, _ = _runner(tmp_path, okb_provider=forbidden_provider)
    assert runner._resolve_okb(("B0",)) == (None, None)

    workflows = {}
    factory = lambda config_id: workflows.setdefault(config_id, _FakeWorkflow(config_id))
    runner.workflow_factory = factory
    record = runner.run_configuration(
        case_id="case-b0", run_id="run-b0", configuration_id="B0",
        bundle=_bundle(), user_id=1,
    )
    assert record.execution_status == "success"
    assert record.okb_usage == "NOT_APPLICABLE"
    assert record.okb_snapshot_id is None and record.okb_snapshot_fingerprint is None
    assert record.capabilities["verification"] == "NOT_APPLICABLE"
    assert record.verification_status == "NOT_APPLICABLE"

    with pytest.raises(ValueError, match="must not consume an OKB snapshot"):
        CareerWorkflow(configuration_id="B0", llm_client=_FakeLLM({}), okb_snapshot=_snapshot())


# ------------------------------------------------------------- priority B: pinned snapshot

def test_snapshot_artifact_persists_exact_content(tmp_path):
    snapshot = _snapshot()
    store = ExperimentStore(tmp_path / "experiments")
    path = store.write_okb_snapshot("batch-offline", snapshot)
    persisted = store.read_okb_snapshot("batch-offline")

    assert path.is_file()
    assert persisted["fingerprint"] == snapshot.fingerprint
    assert persisted["rows"] == snapshot.rows
    assert persisted["views"] == snapshot.views


def test_b2_b3_f_share_one_snapshot_object_and_fingerprint(tmp_path):
    snapshot = _snapshot()
    workflows: dict[str, _FakeWorkflow] = {}

    def factory(configuration_id):
        return workflows.setdefault(configuration_id, _FakeWorkflow(configuration_id))

    runner, store = _runner(tmp_path, workflow_factory=factory)
    result = runner.run_case(
        case_id="case-shared", run_id="run-shared", bundle=_bundle(), user_id=1,
        configurations=("B0", "B2", "B3", "F"), okb_snapshot=snapshot,
    )

    by_config = {record.configuration_id: record for record in result.records}
    assert all(record.execution_status == "success" for record in result.records)
    assert by_config["B0"].okb_snapshot_id is None
    assert {by_config[item].okb_snapshot_id for item in ("B2", "B3", "F")} == {
        snapshot.snapshot_id
    }
    assert {by_config[item].okb_snapshot_fingerprint for item in ("B2", "B3", "F")} == {
        snapshot.fingerprint
    }
    assert result.manifest.okb_snapshot_id == snapshot.snapshot_id
    assert len({record.input_bundle_fingerprint for record in result.records}) == 1

    for configuration_id in ("B2", "B3", "F"):
        workflow = workflows[configuration_id]
        assert workflow.okb_snapshot is snapshot
        assert isinstance(workflow.retrieval, RequestScopedRetrieval)
        assert isinstance(workflow.retrieval._retrieval, SnapshotRetrieval)
        assert workflow.retrieval.get_all_careers() == snapshot.retrieval().get_all_careers()
        assert len(store.list_run_records("case-shared", "run-shared")) == 4


@pytest.mark.parametrize("configuration_id", ["B3", "F"])
def test_raw_snapshot_attachment_reproduces_request_scope_failure(configuration_id):
    """Without the wrapper, B3/F fail at workflow startup with AttributeError."""
    snapshot = _snapshot()
    workflow = CareerWorkflow(
        configuration_id=configuration_id,
        llm_client=None if configuration_id == "B3" else _FakeLLM({}),
        okb_snapshot=snapshot,
    )
    raw_snapshot = snapshot.retrieval()
    assert not hasattr(raw_snapshot, "request_scope")
    # This is the legacy _attach_snapshot assignment that caused the defect.
    workflow.retrieval = raw_snapshot
    result = workflow.run(
        user_id=1, redacted_profile_text="[REDACTED] Python project work",
    )
    assert result["stage"] == "workflow"
    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["error_type"] == "AttributeError"
    assert "request_scope" in result["errors"][0]["message"]


@pytest.mark.parametrize("configuration_id", ["B3", "F"])
def test_default_factory_attaches_request_scoped_snapshot_and_runs(
    tmp_path, configuration_id
):
    snapshot = _snapshot()
    runner, _ = _runner(tmp_path, llm_client=_FakeLLM({}))
    workflow = runner._factory(configuration_id, snapshot)
    assert isinstance(workflow, CareerWorkflow)
    assert workflow.okb_snapshot is snapshot
    assert isinstance(workflow.retrieval, RequestScopedRetrieval)
    assert isinstance(workflow.retrieval._retrieval, SnapshotRetrieval)
    assert workflow.retrieval.get_all_careers() == snapshot.retrieval().get_all_careers()
    for attribute in (
        "baseline_agent", "profile_agent", "deterministic_profile_agent",
        "career_recommendation_agent", "skill_gap_agent",
        "learning_roadmap_agent", "verification_agent",
    ):
        agent = getattr(workflow, attribute, None)
        if agent is not None:
            assert agent.retrieval is workflow.retrieval
    with workflow.retrieval.request_scope():
        first = workflow.retrieval.get_all_careers()
        assert workflow.retrieval.get_all_careers() is first

    scope_entries = []
    original_scope = workflow.retrieval.request_scope

    @contextmanager
    def tracked_scope():
        scope_entries.append(True)
        with original_scope():
            yield

    workflow.retrieval.request_scope = tracked_scope
    result = workflow.run(
        user_id=1, redacted_profile_text="[REDACTED] Python project work",
    )
    assert scope_entries == [True]
    assert result["stage"] != "workflow"
    assert not any(
        error.get("error_type") == "AttributeError"
        and "request_scope" in error.get("message", "")
        for error in result.get("errors", [])
    )


def test_snapshot_retrieval_is_the_only_context_for_b2_llm_decision():
    snapshot = _snapshot()
    payload = {
        "recommendations": [
            {"career_id": f"C{index:02d}", "rank": index, "rationale": "offline ranking"}
            for index in range(1, 11)
        ],
        "skill_gap": {
            "career_id": "C01",
            "matched_evidenced": ["S01"],
            "matched_claimed_only": [],
            "missing": ["S02"],
            "unmatched_user_claims": [],
            "claim_matches": {"S01": ["m0001"]},
            "claim_evidence": {
                "S01": [
                    {"mention_id": "m0001", "evidence_spans": ["Python project"]}
                ]
            },
        },
    }
    llm = _FakeLLM(payload)
    agent = BaselineInferenceAgent(
        llm_client=llm, configuration_id="B2", retrieval=snapshot.retrieval()
    )
    from app.services import retrieval_service as live_retrieval

    original = live_retrieval.get_all_careers
    live_retrieval.get_all_careers = lambda: (_ for _ in ()).throw(
        AssertionError("B2 must not use live OKB retrieval")
    )
    try:
        result = agent.run(_bundle())
    finally:
        live_retrieval.get_all_careers = original

    assert len(llm.calls) == 1
    assert all(row.fit_score is None for row in result.recommendations)
    assert result.skill_gap.matched_evidenced == ["S01"]
    assert result.skill_gap.missing == ["S02"]


def test_b3_deterministic_path_has_roadmap_but_no_verification_node():
    workflow = CareerWorkflow(configuration_id="B3", okb_snapshot=_snapshot())
    nodes = set(workflow.graph.get_graph().nodes)
    assert "skill_gap_analysis" in nodes
    assert "learning_roadmap" in nodes
    assert "verification" not in nodes and "verification_decision" not in nodes
    assert workflow.configuration.uses_deterministic_matching


# ------------------------------------------------- priorities C/D/E: observation semantics

class _FakeVerifier:
    def __init__(self, result: VerificationResult):
        self.result = result
        self.calls = 0

    def run(self, *args, **kwargs):
        self.calls += 1
        return self.result


def _verification_result(
    *,
    status: str = "PASS",
    unavailable: str | None = None,
    check_status: str = "PASS",
    check_name: str = "recommendation.ranking",
):
    return VerificationResult(
        status=status,  # type: ignore[arg-type]
        checks=[
            VerificationCheck(
                check=check_name, status=check_status,  # type: ignore[arg-type]
                reason="offline",
            )
        ],
        semantic_review_failure_type=unavailable,
    )


def test_f_invokes_verification_and_observes_completion(tmp_path):
    verifier = _FakeVerifier(_verification_result())
    workflow = CareerWorkflow(configuration_id="F", verification_agent=verifier)
    update = workflow._verification(_standard_state("F"))

    assert verifier.calls == 1
    assert update["verification_invoked"] is True
    assert update["verification_completed"] is True
    assert update["verification_status"] == "PASS"


def test_unavailable_verification_is_never_recorded_as_pass(tmp_path):
    verifier = _FakeVerifier(_verification_result(status="PASS", unavailable="provider_unavailable"))
    workflow = CareerWorkflow(configuration_id="F", verification_agent=verifier)
    update = workflow._verification(_standard_state("F"))
    state = {**_standard_state("F"), **update}
    runner, _ = _runner(tmp_path)
    record = _record_for(runner, "F", state, _snapshot())

    assert update["verification_status"] == "unavailable"
    assert update["verification_completed"] is False
    assert record.verification_status == "unavailable"
    assert record.final_verification_status == "unavailable"
    assert record.verification_completed is False
    assert record.verification_unavailable_reason == "provider_unavailable"
    assert any("unavailable" in note for note in record.notes)


def test_provider_failure_revise_is_distinct_from_completed_genuine_revise(tmp_path):
    runner, _ = _runner(tmp_path)
    records = {}
    for label, provider_failure in (("provider", True), ("genuine", False)):
        state = _standard_state("F")
        state.update(
            verification_invoked=True,
            verification_completed=not provider_failure,
            verification_status="unavailable" if provider_failure else "REVISE",
            verification_unavailable_reason=(
                "provider_unavailable" if provider_failure else None
            ),
            verification=_verification_result(
                status="REVISE",
                unavailable="provider_unavailable" if provider_failure else None,
                check_status="REVISE",
                check_name="semantic.occupational_claims",
            ),
            first_pass_verification_status="REVISE",
        )
        records[label] = _record_for(runner, "F", state, _snapshot())

    provider = records["provider"]
    genuine = records["genuine"]
    assert provider.verification_status == "unavailable"
    assert provider.final_verification_status == "unavailable"
    assert provider.verification_completed is False
    assert provider.verification_unavailable_reason == "provider_unavailable"
    assert provider.first_pass_verification_status == "REVISE"
    assert provider.normalized_evaluation_output["verification"]["status"] == "REVISE"
    assert provider.normalized_evaluation_output["verification"]["first_pass_status"] == "REVISE"
    assert any(
        check["check"] == "semantic.occupational_claims" and check["status"] == "REVISE"
        for check in provider.normalized_evaluation_output["verification"]["checks"]
    )

    assert genuine.verification_status == "REVISE"
    assert genuine.final_verification_status == "REVISE"
    assert genuine.verification_completed is True
    assert genuine.verification_unavailable_reason is None
    assert genuine.first_pass_verification_status == "REVISE"

    workflow = CareerWorkflow(
        configuration_id="F",
        verification_agent=_FakeVerifier(_verification_result(
            status="REVISE", unavailable="provider_unavailable",
            check_status="REVISE", check_name="semantic.occupational_claims",
        )),
    )
    provider_update = workflow._verification(_standard_state("F"))
    genuine_workflow = CareerWorkflow(
        configuration_id="F",
        verification_agent=_FakeVerifier(_verification_result(
            status="REVISE", check_status="REVISE",
            check_name="semantic.occupational_claims",
        )),
    )
    genuine_update = genuine_workflow._verification(_standard_state("F"))
    assert provider_update["verification_status"] == "unavailable"
    assert provider_update["verification_completed"] is False
    assert genuine_update["verification_status"] == "REVISE"
    assert genuine_update["verification_completed"] is True


def test_zero_verification_revisions_does_not_claim_a_revision(tmp_path):
    state = _standard_state("F")
    state.update(
        verification_invoked=True,
        verification_completed=True,
        verification_status="PASS",
        verification={"status": "PASS", "checks": []},
        verification_revision_count=0,
        revision_count=0,
        total_revision_count=0,
    )
    runner, _ = _runner(tmp_path)
    record = _record_for(runner, "F", state, _snapshot())
    assert record.verification_revision_count == 0
    assert record.total_revision_count == 0
    assert any("revisions executed: 0" in note for note in record.notes)


def test_verification_revision_budget_is_independent_and_capped_at_two():
    workflow = CareerWorkflow(configuration_id="F", max_revisions=2)
    base = {
        **_standard_state("F"),
        "verification": _verification_result(status="FAIL", check_status="FAIL"),
        "verification_completed": True,
        "revision_count": 2,
        "total_revision_count": 2,
    }

    at_limit = {**base, "verification_revision_count": 2}
    update = workflow._verification_decision(at_limit)
    assert update["final_status"] == "REVISION_LIMIT_REACHED"
    assert "verification_revision_count" not in update

    one_used = {**base, "verification_revision_count": 1}
    update = workflow._verification_decision(one_used)
    assert update["final_status"] == "RUNNING"
    assert update["verification_revision_count"] == 2
    assert update["revision_count"] == 3

    none_used = {**base, "verification_revision_count": 0}
    update = workflow._verification_decision(none_used)
    assert update["verification_revision_count"] == 1

    over_limit = {**base, "verification_revision_count": 3}
    assert workflow._verification_decision(over_limit)["final_status"] == "REVISION_LIMIT_REACHED"


def test_evidence_rechecks_and_verification_revisions_are_counted_separately():
    workflow = CareerWorkflow(configuration_id="F", max_revisions=2)
    evidence = workflow._profile_result_update(
        _standard_state("F"), SimpleNamespace(evidence_revise=1)
    )
    assert evidence["evidence_recheck_count"] == 1
    assert evidence.get("verification_revision_count", 0) == 0

    verification_state = {
        **_standard_state("F"),
        **evidence,
        "verification": _verification_result(status="FAIL", check_status="FAIL"),
        "verification_completed": True,
    }
    update = workflow._verification_decision(verification_state)
    merged = {**verification_state, **update}
    assert update["verification_revision_count"] == 1
    assert merged["evidence_recheck_count"] == 1
    assert merged["total_revision_count"] == 2


@pytest.mark.parametrize("value", [0, 1, 3, None, True, "2"])
def test_non_frozen_revision_overrides_are_rejected(value):
    assert FROZEN_MAX_VERIFICATION_REVISIONS == 2
    with pytest.raises(ValueError, match="max_revisions"):
        assert_frozen_revision_limit(value)
    with pytest.raises(ValueError, match="max_revisions"):
        ExperimentRunner(
            store=ExperimentStore(), max_revisions=value, enforce_database_isolation=False
        )
    if isinstance(value, int) and not isinstance(value, bool):
        with pytest.raises(ValueError, match="max_revisions"):
            batch.main(["--max-revisions", str(value)])


def test_cli_default_revision_override_is_accepted_without_execution(tmp_path, capsys):
    # The frozen value must pass the revision guard. If manifest validation
    # refuses the dry run, that refusal must be unrelated to max_revisions.
    result = batch.main(["--max-revisions", "2", "--output-dir", str(tmp_path)])
    output = capsys.readouterr().out
    assert result in (0, 2)
    assert "max_revisions" not in output
    payload = json.loads(output)
    if payload.get("status") == "REFUSED":
        assert payload["error_type"] == "BatchValidationError"


def test_not_applicable_is_distinct_from_unavailable_and_failure(tmp_path):
    runner, _ = _runner(tmp_path)
    for configuration_id in ("B0", "B2", "B3"):
        assert ExperimentRunner._verification_values(configuration_id, {}) == (
            "NOT_APPLICABLE", "NOT_APPLICABLE"
        )
        record = _record_for(runner, configuration_id, _state_for(configuration_id))
        assert record.verification_status == "NOT_APPLICABLE"
        assert record.final_verification_status == "NOT_APPLICABLE"
        assert record.verification_invoked is False

    state = _standard_state("F")
    state.update(
        first_pass_verification_status="unavailable",
        verification_status="unavailable",
        verification=None,
    )
    assert ExperimentRunner._verification_values("F", state) == ("unavailable", "unavailable")
    assert ExperimentRunner._verification_values("F", state) != ("NOT_APPLICABLE", "NOT_APPLICABLE")


def test_unknown_internal_errors_are_not_classified_as_model_api_failure():
    kind, _, _, _ = _classify_workflow_error({
        "final_status": "ERROR",
        "stage": "roadmap",
        "errors": [{"stage": "roadmap", "error_type": "GraphRuntimeError", "message": "unexpected node failure"}],
    })
    assert kind == "runtime_failure"
    assert _classify_exception(RuntimeError("graph compilation failed"))[0] == "runtime_failure"

    provider = _classify_workflow_error({
        "final_status": "ERROR",
        "stage": "verification",
        "errors": [{"stage": "verification", "error_type": "ProviderUnavailable", "message": "provider unavailable"}],
    })
    assert provider[0] == "model_api_failure"
    assert _classify_exception(ValueError("invalid input"))[0] == "validation_failure"
    assert _classify_exception(RuntimeError("database constraint failure"))[0] == "retrieval_failure"


def test_failed_prediction_is_excluded_from_ranking_metrics():
    case = EvaluationCase(
        profile_id="offline",
        config_id="B3",
        run_status="failed",
        references=EvaluationReferences(
            recommendation=RecommendationReference(
                profile_id="offline",
                labels=[CareerRelevanceLabel(career_id="C01", relevance=1.0)],
            )
        ),
        recommendation=None,
    )
    # A failed run with usable labels must not be scored as a zero prediction.
    metrics = evaluate_case(case).metrics
    assert metrics["career.hit_at_1"].status == "unavailable"
    assert metrics["career.hit_at_1"].value is None
    assert metrics["career.mrr"].status == "unavailable"


# --------------------------------------------------------------- priority E: batch pairing

def test_batch_pairing_validates_bundle_and_snapshot_identity(tmp_path):
    snapshot = _snapshot()
    candidate = batch.CandidateInput(
        candidate_id="offline",
        workbook_file="offline.txt",
        cv_path=tmp_path / "offline.txt",
        cv_sha256="a" * 64,
        annotator_1="Data Analyst",
        annotator_1_career_id="C01",
        annotator_1_canonical_name="Career 1",
        annotator_1_mapping_status="EXACT",
        annotator_2="Data Scientist",
        annotator_2_career_id="C02",
        annotator_2_canonical_name="Career 2",
        annotator_2_mapping_status="EXACT",
    )
    runner = batch.CandidateBatchRunner(
        candidates=[candidate],
        configurations=("B0", "B2", "B3", "F"),
        run_id="pairing-offline",
        output_dir=tmp_path / "artifacts",
        bundle_cache=batch.RedactedBundleCache(tmp_path / "frozen_inputs"),
        experiment_runner=_FakeWorkflow("B0"),
        bundle_builder=lambda item: (_bundle(), [], {}),
        user_scope=lambda item: SimpleNamespace(__enter__=lambda self: 1, __exit__=lambda *a: None),
        model="offline-model",
        extractor_prompt_sha256="e" * 64,
    )
    bundle = _bundle()
    expected = fingerprint_bundle(bundle)

    original_sha = hashlib.sha256(bundle.extracted_cv_text.encode("utf-8")).hexdigest()

    def record(configuration_id, *, bundle_fp=expected, snapshot_id=None, original_cv_sha256=original_sha):
        return SimpleNamespace(
            configuration_id=configuration_id,
            input_bundle_fingerprint=bundle_fp,
            original_cv_sha256=original_cv_sha256,
            okb_snapshot_id=snapshot_id,
        )

    configs = ("B0", "B2", "B3", "F")
    valid = [record(item, snapshot_id=snapshot.snapshot_id) for item in configs]
    runner.okb_snapshot_id = snapshot.snapshot_id
    runner._validate_paired_records(bundle, valid)

    bad_cv = [record(item, snapshot_id=snapshot.snapshot_id) for item in configs]
    bad_cv[0] = record("B0", bundle_fp="b" * 64, snapshot_id=snapshot.snapshot_id, original_cv_sha256="b" * 64)
    with pytest.raises(batch.BatchValidationError, match="original CV fingerprint"):
        runner._validate_paired_records(bundle, bad_cv)

    bad_snapshot = [record(item, snapshot_id=snapshot.snapshot_id) for item in configs]
    bad_snapshot[1] = record("B2", snapshot_id="okb-other")
    with pytest.raises(batch.BatchValidationError, match="OKB snapshot"):
        runner._validate_paired_records(bundle, bad_snapshot)

    with pytest.raises(batch.BatchValidationError, match="missing one or more configurations"):
        runner._validate_paired_records(bundle, [record("B0"), record("B2")])
