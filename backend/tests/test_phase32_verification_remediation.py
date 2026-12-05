"""PHASE 3.2 focused offline tests for Verification Agent lifecycle and F/B3.

All LLM responses, agent outputs and profile-state changes in this module are
scripted. No provider, database, migration, frozen CV subset or configuration
file is used.
"""
import copy
from types import SimpleNamespace
from unittest import mock

import pytest

from app.agents.llm_errors import LLMQuotaExceededError
from app.agents.verification_agent import VerificationAgent
from app.evaluation.configurations import (
    FROZEN_MAX_VERIFICATION_REVISIONS, get_configuration,
)
from app.schemas.user import EvidenceCandidateOut
from app.schemas.verification import (
    UnsupportedClaim, VerificationCheck, VerificationResult,
)
from app.services.career_fit_service import (
    DEFAULT_WEIGHTS, RequiredSkillInput, UserSkillInput, compute_career_fit,
)
from app.services.skill_gap_service import classify_skill_gap
from app.workflows.career_workflow import CareerWorkflow

from test_verification_agent_unit import (
    CAREERS, PROFILE, REQUIRED, WEIGHTS, ProviderServerError, ScriptedLLM,
    ScriptedSequenceLLM, make_outputs,
)


# ---------------------------------------------------------------------------
# Deterministic fixtures and scripted agents
# ---------------------------------------------------------------------------

def _contexts():
    return make_outputs()[3]


def _base_outputs():
    recommendations, gap, roadmap, contexts = make_outputs()
    return recommendations, gap, roadmap, contexts


def _llm_outputs():
    recommendations, gap, roadmap, contexts = _base_outputs()
    recommendations = [item.model_copy(update={
        "reasoning": "Grounded in the listed occupational skills.",
        "reasoning_source": "llm",
    }) for item in recommendations]
    gap = gap.model_copy(update={"narrative_source": "llm"})
    roadmap = roadmap.model_copy(update={"narrative_source": "llm"})
    return recommendations, gap, roadmap, contexts


def _claim(component, claim, source_ids=None):
    return UnsupportedClaim(
        component=component,
        claim=claim,
        source_ids=source_ids or ["C001"],
    )


def _unsupported_response(component, claim, source_ids=None):
    return {"unsupported_claims": [
        _claim(component, claim, source_ids).model_dump()
    ]}


class SequenceCareerAgent:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    def run(self, user_id):
        index = min(len(self.calls), len(self.outputs) - 1)
        self.calls.append(user_id)
        return copy.deepcopy(self.outputs[index])


class SequenceGapAgent:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    def run(self, user_id, career_id):
        index = min(len(self.calls), len(self.outputs) - 1)
        self.calls.append((user_id, career_id))
        return copy.deepcopy(self.outputs[index])


class SequenceRoadmapAgent:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    def run(self, skill_gap):
        index = min(len(self.calls), len(self.outputs) - 1)
        self.calls.append(skill_gap)
        return copy.deepcopy(self.outputs[index])


class FakeEvidenceGate:
    def __init__(self):
        self.calls = []
        self.discard_calls = []

    def reassess_user_evidence(self, user_id):
        self.calls.append(user_id)
        return {"reassessed": 0, "accepted": 0, "revise": 0, "rejected": 0}

    def discard_revise_spans(self, user_id):
        self.discard_calls.append(user_id)
        return 0


class FakeVerificationAgent:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def run(self, recommendations, skill_gap, roadmap):
        index = min(len(self.calls), len(self.results) - 1)
        self.calls.append((recommendations, skill_gap, roadmap))
        return copy.deepcopy(self.results[index])


def _verification_result(
    status,
    checks,
    *,
    claims=None,
    required_revision=None,
    semantic_required=True,
    semantic_completed=True,
    llm_error=None,
    failure_type=None,
):
    return VerificationResult(
        status=status,
        checks=checks,
        unsupported_claims=claims or [],
        required_revision=required_revision or [],
        llm_error=llm_error,
        semantic_review_required=semantic_required,
        semantic_review_completed=semantic_completed,
        semantic_review_status=(
            "UNAVAILABLE" if not semantic_completed else "COMPLETED"
        ),
        semantic_review_failure_type=failure_type,
    )


def _real_verifier(responses, *, semantic_max_retries=0):
    return VerificationAgent(
        llm_client=ScriptedSequenceLLM(list(responses)),
        weights=WEIGHTS,
        semantic_max_retries=semantic_max_retries,
        semantic_retry_sleep=lambda _delay: None,
        semantic_retry_jitter=lambda _low, _high: 0.0,
    )


def _run_workflow(
    *,
    verification_agent,
    recommendations=None,
    gap=None,
    roadmap=None,
    max_revisions=2,
    configuration_id="F",
    profile=None,
    profile_side_effect=None,
):
    base_recs, base_gap, base_roadmap, _ = _base_outputs()
    recommendations = recommendations or base_recs
    gap = gap or base_gap
    roadmap = roadmap or base_roadmap
    padding = max(4, max_revisions + 2)
    career_agent = SequenceCareerAgent([recommendations] * padding)
    gap_agent = SequenceGapAgent([gap] * padding)
    roadmap_agent = SequenceRoadmapAgent([roadmap] * padding)
    evidence_gate = FakeEvidenceGate()
    workflow = CareerWorkflow(
        configuration_id=configuration_id,
        max_revisions=max_revisions,
        career_recommendation_agent=career_agent,
        skill_gap_agent=gap_agent,
        learning_roadmap_agent=roadmap_agent,
        verification_agent=verification_agent,
        evidence_gate=evidence_gate,
    )
    profile_patch = (
        mock.patch(
            "app.workflows.career_workflow.us.get_user_full_profile",
            side_effect=profile_side_effect,
        )
        if profile_side_effect is not None
        else mock.patch(
            "app.workflows.career_workflow.us.get_user_full_profile",
            return_value=profile if profile is not None else PROFILE,
        )
    )
    with profile_patch:
        if configuration_id == "B3":
            # B3 is deterministic-only and must start from original CV text.
            # This unit test stubs downstream agents; mock deterministic
            # extraction to keep focus on ranking/gap/roadmap/verification.
            deterministic_result = SimpleNamespace(
                evidence_revise=0,
                extraction_provenance=lambda: {
                    "method": "deterministic_cv_profile/1.0",
                    "llm_used": False,
                },
            )
            with mock.patch.object(
                workflow.deterministic_profile_agent, "run", return_value=deterministic_result
            ):
                state = workflow.run(
                    user_id=7,
                    target_career_id="C001",
                    redacted_profile_text="sample cv with python and sql",
                )
        else:
            state = workflow.run(user_id=7, target_career_id="C001")
    return state, {
        "career": career_agent,
        "gap": gap_agent,
        "roadmap": roadmap_agent,
        "evidence": evidence_gate,
        "verifier": verification_agent,
    }


@pytest.fixture(autouse=True)
def _mock_okb_and_profile_services():
    _, _, _, contexts = _base_outputs()
    with (
        mock.patch(
            "app.agents.verification_agent.us.get_user_full_profile",
            return_value=PROFILE,
        ),
        mock.patch(
            "app.agents.verification_agent.rs.get_all_careers",
            return_value=CAREERS,
        ),
        mock.patch(
            "app.agents.verification_agent.rs.get_career_skills",
            side_effect=lambda career_id: REQUIRED[career_id],
        ),
        mock.patch(
            "app.agents.verification_agent.rs.get_skill_evidence",
            return_value=[],
        ),
        mock.patch(
            "app.agents.verification_agent.rs.get_occupational_context",
            side_effect=lambda career_id: contexts[career_id],
        ),
    ):
        yield


def _matrix_record(state, verifier=None):
    del verifier  # verification invocation is read from workflow state
    verification = state.get("verification")
    assert verification is not None
    semantic_check = next(
        (item for item in verification.checks
         if item.check == "semantic.occupational_claims"),
        None,
    )
    deterministic_checks = [
        item for item in verification.checks
        if not item.check.startswith("semantic.")
    ]
    if any(item.status == "FAIL" for item in deterministic_checks):
        deterministic_result = "FAIL"
    elif any(item.status == "REVISE" for item in deterministic_checks):
        deterministic_result = "REVISE"
    else:
        deterministic_result = "PASS"
    return {
        "final_status": state["final_status"],
        "semantic_completed": state["verification_completed"],
        "revision_invoked": state["verification_revision_count"] > 0,
        "revision_count": state["verification_revision_count"],
        "deterministic_check_result": deterministic_result,
        "semantic_check_result": (
            semantic_check.status if semantic_check is not None else "NOT_REQUIRED"
        ),
        "verification_status": state["verification_status"],
        "verification_unavailable_reason": state["verification_unavailable_reason"],
        "workflow_completed": state["stage"] == "final_result",
        "first_pass_status": state["first_pass_verification_status"],
        "history_length": len(state["verification_history"]),
    }


def _assert_matrix(record, expected):
    for key, value in expected.items():
        assert record[key] == value, f"{key}: {record[key]!r} != {value!r}"


# ---------------------------------------------------------------------------
# Workstream C — 16-scenario offline lifecycle matrix
# ---------------------------------------------------------------------------

def test_matrix_01_deterministic_pass_and_valid_semantic_pass():
    recommendations, gap, roadmap, _ = _llm_outputs()
    verifier = _real_verifier([{"unsupported_claims": []}])
    state, agents = _run_workflow(
        verification_agent=verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
    )
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "VERIFIED",
        "semantic_completed": True,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "PASS",
        "verification_status": "PASS",
        "workflow_completed": True,
        "history_length": 1,
    })
    assert state["verification"].semantic_review_status == "COMPLETED"
    assert agents["career"].calls == [7]


def test_matrix_02_unsupported_claim_produces_valid_revise():
    recommendations, gap, roadmap, _ = _llm_outputs()
    verifier = _real_verifier([_unsupported_response(
        "recommendation:C001", "This role requires quantum robotics."
    )])
    state, agents = _run_workflow(
        verification_agent=verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
        max_revisions=0,
    )
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "REVISION_LIMIT_REACHED",
        "semantic_completed": True,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "REVISE",
        "verification_status": "REVISE",
        "workflow_completed": True,
    })
    assert state["verification"].semantic_review_status == "COMPLETED"
    assert state["verification"].unsupported_claims[0].claim == (
        "This role requires quantum robotics."
    )
    assert state["revision_target"] == "career_recommendation"


def test_matrix_03_valid_revision_corrects_the_finding_and_is_reverified():
    recommendations, gap, roadmap, _ = _llm_outputs()
    corrected = [
        item.model_copy(update={"reasoning": "Grounded in the retrieved competency units."})
        for item in recommendations
    ]
    career_agent = SequenceCareerAgent([recommendations, corrected])
    verifier = _real_verifier([
        _unsupported_response("recommendation:C001", "The rationale is unsupported."),
        {"unsupported_claims": []},
    ])
    workflow = CareerWorkflow(
        configuration_id="F",
        max_revisions=2,
        career_recommendation_agent=career_agent,
        skill_gap_agent=SequenceGapAgent([gap] * 3),
        learning_roadmap_agent=SequenceRoadmapAgent([roadmap] * 3),
        verification_agent=verifier,
        evidence_gate=FakeEvidenceGate(),
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=PROFILE,
    ):
        state = workflow.run(user_id=7, target_career_id="C001")
    record = _matrix_record(state, verifier)
    _assert_matrix(record, {
        "final_status": "VERIFIED",
        "semantic_completed": True,
        "revision_invoked": True,
        "revision_count": 1,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "PASS",
        "verification_status": "PASS",
        "workflow_completed": True,
        "history_length": 2,
    })
    assert len(career_agent.calls) == 2
    assert state["first_pass_verification"].status == "REVISE"
    assert state["verification"].status == "PASS"


def test_matrix_04_revision_introduces_new_issue_detected_on_reverification():
    recommendations, gap, roadmap, _ = _llm_outputs()
    new_fault = [
        item.model_copy(update={
            "reasoning": "This role requires quantum robotics.",
        })
        for item in recommendations
    ]
    career_agent = SequenceCareerAgent([recommendations, new_fault])
    verifier = _real_verifier([
        _unsupported_response("recommendation:C001", "The original rationale is unsupported."),
        _unsupported_response("recommendation:C001", "This role requires quantum robotics."),
    ])
    workflow = CareerWorkflow(
        configuration_id="F",
        max_revisions=1,
        career_recommendation_agent=career_agent,
        skill_gap_agent=SequenceGapAgent([gap] * 3),
        learning_roadmap_agent=SequenceRoadmapAgent([roadmap] * 3),
        verification_agent=verifier,
        evidence_gate=FakeEvidenceGate(),
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=PROFILE,
    ):
        state = workflow.run(user_id=7, target_career_id="C001")
    record = _matrix_record(state, verifier)
    _assert_matrix(record, {
        "final_status": "REVISION_LIMIT_REACHED",
        "semantic_completed": True,
        "revision_invoked": True,
        "revision_count": 1,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "REVISE",
        "verification_status": "REVISE",
        "workflow_completed": True,
        "history_length": 2,
    })
    assert "quantum robotics" in state["verification"].unsupported_claims[0].claim


def test_matrix_05_valid_semantic_fail_is_not_reported_as_success():
    verifier = FakeVerificationAgent([_verification_result(
        "FAIL",
        [VerificationCheck(
            check="semantic.occupational_claims",
            status="FAIL",
            reason="A generated explanation contradicts the KB record.",
        )],
        required_revision=["Correct the contradictory explanation."],
    )])
    state, agents = _run_workflow(verification_agent=verifier, max_revisions=2)
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "VERIFICATION_FAILED",
        "semantic_completed": True,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "FAIL",
        "verification_status": "FAIL",
        "workflow_completed": True,
    })
    assert state["revision_target"] is None


def test_matrix_06_quota_failure_is_unavailable_not_completed():
    recommendations, gap, roadmap, _ = _llm_outputs()
    verifier = _real_verifier([LLMQuotaExceededError()])
    state, agents = _run_workflow(
        verification_agent=verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
    )
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "VERIFICATION_FAILED",
        "semantic_completed": False,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "REVISE",
        "verification_status": "unavailable",
        "verification_unavailable_reason": "provider_unavailable",
        "workflow_completed": True,
    })
    assert state["verification"].semantic_review_status == "UNAVAILABLE"
    assert state["revision_target"] is None


def test_matrix_07_server_error_is_unavailable_not_completed():
    recommendations, gap, roadmap, _ = _llm_outputs()
    verifier = _real_verifier([ProviderServerError(503)])
    state, agents = _run_workflow(
        verification_agent=verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
    )
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "VERIFICATION_FAILED",
        "semantic_completed": False,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "REVISE",
        "verification_status": "unavailable",
        "verification_unavailable_reason": "provider_unavailable",
        "workflow_completed": True,
    })
    assert state["verification"].semantic_review_status == "UNAVAILABLE"


@pytest.mark.parametrize("response", [
    {"not_unsupported_claims": []},
    {"unsupported_claims": [{"component": "roadmap_summary", "claim": "A claim."}]},
])
def test_matrix_08_and_09_malformed_or_incomplete_response_never_passes(response):
    recommendations, gap, roadmap, _ = _llm_outputs()
    verifier = _real_verifier([response])
    state, agents = _run_workflow(
        verification_agent=verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
    )
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "VERIFICATION_FAILED",
        "semantic_completed": False,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "REVISE",
        "verification_status": "unavailable",
        "workflow_completed": True,
    })
    assert state["verification"].semantic_review_failure_type == "invalid_response"
    assert state["revision_target"] is None


def test_matrix_10_revision_is_never_executed_without_a_valid_revise_finding():
    verifier = FakeVerificationAgent([_verification_result(
        "REVISE",
        [VerificationCheck(
            check="semantic.occupational_claims",
            status="REVISE",
            reason="Details omitted.",
        )],
        required_revision=["Retry the semantic review when available."],
        semantic_completed=False,
        llm_error="Semantic review did not complete; details omitted.",
        failure_type="provider_unavailable",
    )])
    state, agents = _run_workflow(verification_agent=verifier)
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "VERIFICATION_FAILED",
        "semantic_completed": False,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "REVISE",
        "verification_status": "unavailable",
        "workflow_completed": True,
    })
    assert len(agents["career"].calls) == 1
    assert len(agents["gap"].calls) == 1
    assert len(agents["roadmap"].calls) == 1
    assert agents["evidence"].calls == []


def test_matrix_11_and_12_revision_limit_is_exactly_two_and_not_success():
    assert FROZEN_MAX_VERIFICATION_REVISIONS == 2
    with pytest.raises(ValueError, match="frozen limit of 2"):
        CareerWorkflow(max_revisions=3, configuration_id="F")
    failing_result = _verification_result(
        "FAIL",
        [VerificationCheck(
            check="skill_gap.deterministic_result",
            status="FAIL",
            reason="Step 9 categories were changed.",
        )],
        required_revision=["Restore the deterministic gap result."],
    )
    verifier = FakeVerificationAgent([failing_result])
    state, agents = _run_workflow(verification_agent=verifier, max_revisions=2)
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "REVISION_LIMIT_REACHED",
        "semantic_completed": True,
        "revision_invoked": True,
        "revision_count": 2,
        "deterministic_check_result": "FAIL",
        "semantic_check_result": "NOT_REQUIRED",
        "verification_status": "FAIL",
        "workflow_completed": True,
        "history_length": 3,
    })
    assert state["max_verification_revisions"] == 2
    assert len(agents["gap"].calls) == 3
    assert state["final_status"] != "VERIFIED"


def test_matrix_13_deterministic_failure_remains_visible_with_semantic_pass():
    recommendations, gap, roadmap, _ = _llm_outputs()
    tampered = [
        item.model_copy(update={"fit_score": 0.1})
        for item in recommendations
    ]
    verifier = _real_verifier([{"unsupported_claims": []}])
    state, agents = _run_workflow(
        verification_agent=verifier,
        recommendations=tampered,
        gap=gap,
        roadmap=roadmap,
        max_revisions=0,
    )
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "REVISION_LIMIT_REACHED",
        "semantic_completed": True,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "FAIL",
        "semantic_check_result": "PASS",
        "verification_status": "FAIL",
        "workflow_completed": True,
    })
    assert any(
        check.status == "FAIL" and "recommendation" in check.check
        for check in state["verification"].checks
    )


def test_matrix_14_findings_and_evidence_references_survive_state_transitions():
    recommendations, gap, roadmap, _ = _llm_outputs()
    verifier = _real_verifier([
        _unsupported_response(
            "recommendation:C001",
            "Unsupported rationale.",
            source_ids=["C001", "S001"],
        ),
        {"unsupported_claims": []},
    ])
    state, _ = _run_workflow(
        verification_agent=verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
        max_revisions=1,
    )
    assert len(state["verification_history"]) == 2
    first = state["first_pass_verification"]
    assert first is state["verification_history"][0]["result"]
    assert first.status == "REVISE"
    assert first.unsupported_claims[0].source_ids == ["C001", "S001"]
    assert state["verification_history"][1]["result"].status == "PASS"
    assert state["final_status"] == "VERIFIED"


def test_matrix_15_verification_cannot_modify_deterministic_scores():
    recommendations, gap, roadmap, _ = _llm_outputs()
    changed_score = [
        item.model_copy(update={
            "fit_score": 0.42,
            "score_breakdown": item.score_breakdown.model_copy(update={
                "total_contribution": 0.2,
            }),
        })
        for item in recommendations
    ]
    career_agent = SequenceCareerAgent([recommendations, changed_score])
    verifier = _real_verifier([
        _unsupported_response("recommendation:C001", "Unsupported rationale."),
        {"unsupported_claims": []},
    ])
    workflow = CareerWorkflow(
        configuration_id="F",
        max_revisions=1,
        career_recommendation_agent=career_agent,
        skill_gap_agent=SequenceGapAgent([gap] * 3),
        learning_roadmap_agent=SequenceRoadmapAgent([roadmap] * 3),
        verification_agent=verifier,
        evidence_gate=FakeEvidenceGate(),
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=PROFILE,
    ):
        state = workflow.run(user_id=7, target_career_id="C001")
    assert state["final_status"] == "ERROR"
    assert state["errors"][0]["stage"] == "verification"
    assert state["revision_guard_violations"]
    assert len(state["verification_history"]) == 1


def test_matrix_16_unavailable_verifier_cannot_be_counted_as_completed():
    verifier = FakeVerificationAgent([_verification_result(
        "PASS",
        [VerificationCheck(check="roadmap.gap_coverage", status="PASS", reason="ok")],
        semantic_completed=False,
        semantic_required=True,
        llm_error="Semantic review did not complete; details omitted.",
        failure_type="client_unavailable",
    )])
    state, agents = _run_workflow(verification_agent=verifier)
    record = _matrix_record(state, agents["verifier"])
    _assert_matrix(record, {
        "final_status": "VERIFICATION_FAILED",
        "semantic_completed": False,
        "revision_invoked": False,
        "revision_count": 0,
        "deterministic_check_result": "PASS",
        "semantic_check_result": "NOT_REQUIRED",
        "verification_status": "unavailable",
        "workflow_completed": True,
    })
    assert state["verification"].status == "PASS"
    assert state["final_status"] != "VERIFIED"


# ---------------------------------------------------------------------------
# Workstream D — offline fault injection
# ---------------------------------------------------------------------------

def _fault_profile():
    return PROFILE.model_copy(update={
        "evidence_candidates": [EvidenceCandidateOut(
            candidate_id=12,
            skill_id="S001",
            source_type="project",
            source_table="user_projects",
            source_id=44,
            structural_status="passed",
            semantic_status="REVISE",
            acceptance_status="revise",
            decision_reason="The referenced evidence cannot be matched to the supplied profile.",
        )],
    })


def test_fault_injection_detection_and_correction_summary():
    _, gap, roadmap, _ = _llm_outputs()
    baseline_recommendations, _, _, _ = _llm_outputs()

    # Fault 1: unsupported career rationale (mocked semantic control flow).
    fault_recs = [item.model_copy(update={
        "reasoning": "This role requires quantum robotics.",
    }) for item in baseline_recommendations]
    corrected_recs = [item.model_copy(update={
        "reasoning": "Grounded in the retrieved competency units.",
    }) for item in baseline_recommendations]
    career_agent = SequenceCareerAgent([fault_recs, corrected_recs])
    verifier = _real_verifier([
        _unsupported_response("recommendation:C001", "This role requires quantum robotics."),
        {"unsupported_claims": []},
    ])
    workflow = CareerWorkflow(
        configuration_id="F", max_revisions=1,
        career_recommendation_agent=career_agent,
        skill_gap_agent=SequenceGapAgent([gap] * 3),
        learning_roadmap_agent=SequenceRoadmapAgent([roadmap] * 3),
        verification_agent=verifier,
        evidence_gate=FakeEvidenceGate(),
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=PROFILE,
    ):
        state = workflow.run(user_id=7, target_career_id="C001")
    assert state["final_status"] == "VERIFIED"
    assert state["verification_history"][0]["result"].unsupported_claims[0].claim == (
        "This role requires quantum robotics."
    )
    assert state["verification_history"][1]["result"].unsupported_claims == []
    assert [item.fit_score for item in corrected_recs] == [
        item.fit_score for item in baseline_recommendations
    ]

    # Fault 2: evidence reference inconsistent with supplied profile (deterministic).
    verifier = _real_verifier([{"unsupported_claims": []}, {"unsupported_claims": []}])
    state, _ = _run_workflow(
        verification_agent=verifier,
        recommendations=baseline_recommendations,
        gap=gap,
        roadmap=roadmap,
        max_revisions=1,
        profile_side_effect=[_fault_profile(), _fault_profile(), PROFILE],
    )
    evidence_check = next(
        check for check in state["verification_history"][0]["result"].checks
        if check.check == "user_evidence.candidate_decisions"
    )
    assert evidence_check.status == "REVISE"
    assert evidence_check.source_ids == ["S001"]
    assert state["verification_history"][1]["result"].status == "PASS"

    # Fault 3: explanation contradicts deterministic result (mocked semantic control flow).
    verifier = _real_verifier([_unsupported_response(
        "recommendation:C001",
        "Claims Python is missing although Step 9 marks it matched-linked.",
    )])
    state, _ = _run_workflow(
        verification_agent=verifier,
        recommendations=baseline_recommendations,
        gap=gap,
        roadmap=roadmap,
        max_revisions=0,
    )
    assert state["verification"].status == "REVISE"
    assert "matched-linked" in state["verification"].unsupported_claims[0].claim

    # Fault 4: unsupported skill assertion (mocked semantic control flow).
    verifier = _real_verifier([_unsupported_response(
        "skill_gap_narrative", "Python has an unlisted advanced proficiency level."
    )])
    state, _ = _run_workflow(
        verification_agent=verifier,
        recommendations=baseline_recommendations,
        gap=gap,
        roadmap=roadmap,
        max_revisions=0,
    )
    assert state["revision_target"] == "skill_gap"
    assert state["verification"].unsupported_claims[0].component == "skill_gap_narrative"

    # Fault 5: valid output with no injected fault.
    fallback_recs, fallback_gap, fallback_roadmap, _ = _base_outputs()
    verifier = _real_verifier([])
    state, _ = _run_workflow(
        verification_agent=verifier,
        recommendations=fallback_recs,
        gap=fallback_gap,
        roadmap=fallback_roadmap,
    )
    assert state["final_status"] == "VERIFIED"
    assert state["verification"].semantic_review_status == "NOT_REQUIRED"
    assert state["verification"].unsupported_claims == []


# ---------------------------------------------------------------------------
# Workstream E — B3/F baseline stability
# ---------------------------------------------------------------------------

def test_b3_frozen_fit_and_gap_calculations_are_unchanged():
    fit = compute_career_fit(
        [
            RequiredSkillInput(item.skill.skill_id, item.evidence_class, item.confidence)
            for item in REQUIRED["C001"]
        ],
        [
            UserSkillInput(skill.skill_id, skill.evidence_status, skill.proficiency)
            for skill in PROFILE.skills
        ],
        WEIGHTS,
    )
    assert fit.fit_score == pytest.approx(0.7017543859649122)
    assert fit.total_weight == pytest.approx(1.425)
    assert fit.total_contribution == pytest.approx(1.0)
    assert [detail.status for detail in fit.skill_details] == [
        "matched-linked", "missing",
    ]

    gap = classify_skill_gap(
        7, CAREERS[0], REQUIRED["C001"], PROFILE.skills, WEIGHTS,
    )
    assert [item.skill_id for item in gap.matched_evidenced] == ["S001"]
    assert [item.skill_id for item in gap.matched_claimed_only] == []
    assert [item.skill_id for item in gap.missing] == ["S002"]
    assert len(gap.unmatched_user_claims) == 1
    assert gap.unmatched_user_claims[0].claimed_skill == "Unmapped skill"


def test_b3_and_f_have_equivalent_deterministic_outputs_before_verification():
    recommendations, gap, roadmap, _ = _base_outputs()
    b3_verifier = FakeVerificationAgent([_verification_result("PASS", [])])
    f_verifier = FakeVerificationAgent([_verification_result(
        "PASS",
        [VerificationCheck(check="roadmap.gap_coverage", status="PASS", reason="ok")],
    )])
    b3_state, b3_agents = _run_workflow(
        verification_agent=b3_verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
        configuration_id="B3",
    )
    f_state, f_agents = _run_workflow(
        verification_agent=f_verifier,
        recommendations=recommendations,
        gap=gap,
        roadmap=roadmap,
        configuration_id="F",
    )
    assert b3_state["final_status"] == "UNVERIFIED"
    assert f_state["final_status"] == "VERIFIED"
    assert b3_agents["verifier"].calls == []
    assert len(f_agents["verifier"].calls) == 1
    for key in ("recommendations", "skill_gap", "roadmap", "target_career_id"):
        assert f_state[key] == b3_state[key]
    assert f_state["recommendations"][0].score_breakdown.weights_used == WEIGHTS
    assert WEIGHTS == DEFAULT_WEIGHTS


def test_b3_output_does_not_depend_on_verification_agent_state():
    recommendations, gap, roadmap, _ = _base_outputs()
    good_verifier = FakeVerificationAgent([_verification_result("PASS", [])])
    failing_verifier = FakeVerificationAgent([_verification_result(
        "FAIL",
        [VerificationCheck(check="roadmap.gap_coverage", status="FAIL", reason="bad")],
    )])
    first, first_agents = _run_workflow(
        verification_agent=good_verifier,
        recommendations=recommendations, gap=gap, roadmap=roadmap,
        configuration_id="B3",
    )
    second, second_agents = _run_workflow(
        verification_agent=failing_verifier,
        recommendations=recommendations, gap=gap, roadmap=roadmap,
        configuration_id="B3",
    )
    assert first_agents["verifier"].calls == []
    assert second_agents["verifier"].calls == []
    for key in ("recommendations", "skill_gap", "roadmap", "final_status"):
        assert first[key] == second[key]


def test_deterministic_ranking_is_repeatable_and_weight_unchanged():
    recommendations, gap, roadmap, _ = _base_outputs()
    first, _ = _run_workflow(
        verification_agent=FakeVerificationAgent([_verification_result("PASS", [])]),
        recommendations=recommendations, gap=gap, roadmap=roadmap,
        configuration_id="B3",
    )
    second, _ = _run_workflow(
        verification_agent=FakeVerificationAgent([_verification_result("PASS", [])]),
        recommendations=recommendations, gap=gap, roadmap=roadmap,
        configuration_id="B3",
    )
    first_ranking = [(item.career_id, item.fit_score) for item in first["recommendations"]]
    second_ranking = [(item.career_id, item.fit_score) for item in second["recommendations"]]
    assert first_ranking == second_ranking
    assert first_ranking == [("C001", pytest.approx(0.7018, abs=1e-4)),
                             ("C002", pytest.approx(first_ranking[1][1]))]
    assert first["recommendations"][0].score_breakdown.weights_used == DEFAULT_WEIGHTS
    assert get_configuration("F").uses_verification_agent is True
    assert get_configuration("B3").uses_verification_agent is False
