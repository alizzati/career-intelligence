"""Step 13 LangGraph orchestration tests; all agent dependencies are fakes."""
import logging
from types import SimpleNamespace
from unittest import mock

import pytest
from google.genai.errors import ServerError

from app.schemas.verification import VerificationCheck, VerificationResult
from app.workflows.career_workflow import CareerWorkflow


class FakeProfileAgent:
    def __init__(self, result=None, error=None):
        self.result = result or SimpleNamespace(user_id=17, extracted={"skills": []})
        self.error = error
        self.calls = []
        self.bundle_calls = []

    def run(self, user_id, raw_profile_text):
        self.calls.append((user_id, raw_profile_text))
        if self.error:
            raise self.error
        return self.result

    def run_from_bundle(self, user_id, bundle):
        self.bundle_calls.append((user_id, bundle))
        if self.error:
            raise self.error
        return self.result


class FakeCareerRecommendationAgent:
    def __init__(self, recommendations=None, error=None):
        self.recommendations = recommendations or [
            SimpleNamespace(career_id="C01", fit_score=0.9),
            SimpleNamespace(career_id="C02", fit_score=0.7),
        ]
        self.error = error
        self.calls = []

    def run(self, user_id):
        self.calls.append(user_id)
        if self.error:
            raise self.error
        return self.recommendations


class FakeSkillGapAgent:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def run(self, user_id, career_id):
        self.calls.append((user_id, career_id))
        if self.error:
            raise self.error
        gap = FakeGap(career_id)
        return SimpleNamespace(skill_gap=gap)


class FakeGap:
    def __init__(self, career_id):
        self.career_id = career_id

    def model_dump(self):
        return {"career_id": self.career_id}


class FakeRoadmapAgent:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def run(self, skill_gap):
        self.calls.append(skill_gap)
        if self.error:
            raise self.error
        return SimpleNamespace(skill_gap=skill_gap.skill_gap)


class FakeEvidenceGate:
    def __init__(self, error=None):
        self.error = error
        self.calls = []
        self.discard_calls = []

    def reassess_user_evidence(self, user_id):
        self.calls.append(user_id)
        if self.error:
            raise self.error
        return {"reassessed": 0, "accepted": 0, "revise": 0, "rejected": 0}

    def discard_revise_spans(self, user_id):
        self.discard_calls.append(user_id)
        return 0


class FakeVerificationAgent:
    def __init__(self, results=None, error=None):
        self.results = list(results or [VerificationResult(status="PASS", checks=[])])
        self.error = error
        self.calls = []

    def run(self, recommendations, skill_gap, roadmap):
        self.calls.append((recommendations, skill_gap, roadmap))
        if self.error:
            raise self.error
        if len(self.results) > 1:
            return self.results.pop(0)
        return self.results[0]


def verification(status, check, component=None):
    claim_list = []
    if component:
        from app.schemas.verification import UnsupportedClaim

        claim_list.append(UnsupportedClaim(
            component=component, claim="Unsupported claim", source_ids=[],
        ))
    return VerificationResult(
        status=status,
        checks=[
            VerificationCheck(check=check, status=status, reason="test finding")
        ],
        unsupported_claims=claim_list,
        required_revision=["test revision"] if status != "PASS" else [],
    )


def make_workflow(max_revisions=2, **overrides):
    configuration_id = overrides.pop("configuration_id", "F")
    dependencies = {
        "profile_agent": FakeProfileAgent(),
        "career_recommendation_agent": FakeCareerRecommendationAgent(),
        "skill_gap_agent": FakeSkillGapAgent(),
        "learning_roadmap_agent": FakeRoadmapAgent(),
        "verification_agent": FakeVerificationAgent(),
        "evidence_gate": FakeEvidenceGate(),
    }
    dependencies.update(overrides)
    return CareerWorkflow(
        max_revisions=max_revisions, configuration_id=configuration_id, **dependencies
    ), dependencies


def test_graph_compiles_with_expected_nodes_and_edges():
    workflow, _ = make_workflow()
    graph = workflow.graph.get_graph()
    nodes = set(graph.nodes)
    assert {
        "profile_analysis", "evidence_gate", "career_recommendation", "skill_gap_analysis",
        "learning_roadmap", "verification", "verification_decision", "final_result",
    }.issubset(nodes)
    assert "__start__" in nodes and "__end__" in nodes


def test_successful_workflow_skips_profile_parsing_for_existing_user():
    workflow, dependencies = make_workflow()
    existing_profile = SimpleNamespace(user_id=17)
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=existing_profile,
    ):
        result = workflow.run(user_id=17)

    assert result["final_status"] == "VERIFIED"
    assert result["profile_result"] is existing_profile
    assert result["target_career_id"] == "C01"
    assert result["stage"] == "final_result"
    assert result["revision_count"] == 0
    assert result["verification"].status == "PASS"
    assert result["first_pass_verification_status"] == "PASS"
    assert dependencies["profile_agent"].calls == []
    assert dependencies["skill_gap_agent"].calls == [(17, "C01")]
    assert dependencies["learning_roadmap_agent"].calls == [result["skill_gap"]]
    verified_inputs = dependencies["verification_agent"].calls[0]
    assert verified_inputs[0] is result["recommendations"]
    assert verified_inputs[1] is result["skill_gap"]
    assert verified_inputs[2] is result["roadmap"]


def test_b3_executes_pipeline_without_verification_or_revision():
    deterministic_result = SimpleNamespace(
        user_id=17,
        extracted={"skills": []},
        evidence_revise=0,
    )
    deterministic_result.extraction_provenance = lambda: {
        "method": "deterministic_cv_profile/1.0",
        "llm_used": False,
    }
    deterministic_agent = SimpleNamespace(
        run=lambda user_id, cv_text: deterministic_result,
    )
    dependencies = {
        "profile_agent": FakeProfileAgent(),
        "career_recommendation_agent": FakeCareerRecommendationAgent(),
        "skill_gap_agent": FakeSkillGapAgent(),
        "learning_roadmap_agent": FakeRoadmapAgent(),
        "verification_agent": FakeVerificationAgent(),
        "deterministic_profile_agent": deterministic_agent,
    }
    workflow = CareerWorkflow(configuration_id="B3", **dependencies)
    result = workflow.run(user_id=17, redacted_profile_text="Redacted candidate CV")

    assert result["configuration_id"] == "B3"
    assert result["final_status"] == "UNVERIFIED"
    assert result["first_pass_verification_status"] is None
    assert result["revision_count"] == 0
    assert dependencies["skill_gap_agent"].calls == [(17, "C01")]
    assert dependencies["learning_roadmap_agent"].calls == [result["skill_gap"]]
    assert result["roadmap"] is not None
    assert dependencies["verification_agent"].calls == []


def test_b3_generates_a_roadmap_without_executing_verification_or_revision():
    deterministic_result = SimpleNamespace(
        user_id=17,
        extracted={"skills": []},
        evidence_revise=0,
    )
    deterministic_result.extraction_provenance = lambda: {
        "method": "deterministic_cv_profile/1.0",
        "llm_used": False,
    }
    roadmap_agent = FakeRoadmapAgent()
    verification_agent = FakeVerificationAgent()
    workflow = CareerWorkflow(
        configuration_id="B3",
        deterministic_profile_agent=SimpleNamespace(
            run=lambda user_id, cv_text: deterministic_result,
        ),
        career_recommendation_agent=FakeCareerRecommendationAgent(),
        skill_gap_agent=FakeSkillGapAgent(),
        learning_roadmap_agent=roadmap_agent,
        verification_agent=verification_agent,
    )

    nodes = set(workflow.graph.get_graph().nodes)
    assert "learning_roadmap" in nodes
    assert "verification" not in nodes
    assert "verification_decision" not in nodes

    result = workflow.run(user_id=17, redacted_profile_text="Redacted candidate CV")

    assert result["final_status"] == "UNVERIFIED"
    assert result["roadmap"] is not None
    assert result["roadmap"].skill_gap is result["skill_gap"].skill_gap
    assert roadmap_agent.calls == [result["skill_gap"]]
    assert verification_agent.calls == []
    assert result["revision_count"] == 0
    assert result["verification_history"] == []


def test_b3_real_deterministic_profile_path_makes_zero_provider_submissions(monkeypatch):
    from app.agents.deterministic_profile_agent import DeterministicProfileAgent
    from app.agents.llm_client import GeminiClient
    from app.agents.llm_observation import forbid_llm

    catalog = [
        {
            "skill_id": "S01",
            "canonical_name": "Python",
        }
    ]
    class CatalogRetrieval:
        def get_all_skills(self):
            return [SimpleNamespace(model_dump=lambda item=row: item) for row in catalog]

    monkeypatch.setattr(
        "app.agents.deterministic_profile_agent.us.add_user_skill",
        lambda *args, **kwargs: None,
    )
    deterministic_profile = DeterministicProfileAgent(retrieval=CatalogRetrieval())

    provider_calls = []
    def provider_spy(self, *args, **kwargs):
        provider_calls.append((args, kwargs))
        raise AssertionError("B3 attempted an LLM provider submission")

    monkeypatch.setattr(GeminiClient, "complete_json", provider_spy)

    dependencies = {
        "deterministic_profile_agent": deterministic_profile,
        "career_recommendation_agent": FakeCareerRecommendationAgent(),
        "skill_gap_agent": FakeSkillGapAgent(),
        "learning_roadmap_agent": FakeRoadmapAgent(),
        "verification_agent": FakeVerificationAgent(),
    }
    workflow = CareerWorkflow(configuration_id="B3", **dependencies)
    with forbid_llm("B3"):
        result = workflow.run(
            user_id=17,
            redacted_profile_text="Skills: Python",
        )

    assert provider_calls == []
    assert result["configuration_id"] == "B3"
    assert result["roadmap"] is not None
    assert result["verification"] is None
    assert len(dependencies["learning_roadmap_agent"].calls) == 1
    assert dependencies["verification_agent"].calls == []
    assert result["revision_count"] == 0


@pytest.mark.parametrize("configuration_id", ["B0", "B2"])
def test_llm_baselines_require_an_injected_llm_client(configuration_id):
    with pytest.raises(ValueError, match="requires the configured LLM client"):
        CareerWorkflow(configuration_id=configuration_id)


def test_raw_profile_is_analyzed_only_when_supplied():
    profile_agent = FakeProfileAgent()
    workflow, _ = make_workflow(profile_agent=profile_agent)
    result = workflow.run(user_id=17, raw_profile_text="candidate profile text")
    assert result["final_status"] == "VERIFIED"
    assert profile_agent.calls == [(17, "candidate profile text")]
    assert profile_agent.bundle_calls == []


def test_initial_revise_evidence_uses_the_existing_revision_budget():
    profile_agent = FakeProfileAgent(result=SimpleNamespace(
        user_id=17, extracted={"skills": []}, evidence_revise=1,
    ))
    evidence_gate = FakeEvidenceGate()
    workflow, _ = make_workflow(
        profile_agent=profile_agent, evidence_gate=evidence_gate,
    )

    result = workflow.run(user_id=17, raw_profile_text="candidate profile text")

    assert result["final_status"] == "VERIFIED"
    assert result["revision_count"] == 1
    assert evidence_gate.calls == [17]
    assert evidence_gate.discard_calls == []


@pytest.mark.parametrize("configuration_id", ["B3", "F"])
def test_configurations_reject_the_frozen_pre_normalization_bundle(configuration_id):
    from app.evaluation.baseline_inference import FrozenProfileBundle, SkillMention

    bundle = FrozenProfileBundle(
        extracted_cv_text="Redacted candidate CV used Python in a project",
        skill_mentions=[SkillMention(mention_id="m1", text="Python", evidence_spans=["Python in a project"] )],
        experience=[{"role_title": "Developer"}],
        education=[{"institution": "University"}],
    )
    profile_agent = FakeProfileAgent()
    workflow, dependencies = make_workflow(configuration_id=configuration_id, profile_agent=profile_agent)
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17, profile_bundle=bundle)
    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["stage"] == "input_validation"
    assert profile_agent.bundle_calls == []
    assert result.get("input_profile_bundle") is None


def test_explicit_canonical_career_is_propagated_to_skill_gap_agent():
    workflow, dependencies = make_workflow()
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17, target_career_id="C02")
    assert result["final_status"] == "VERIFIED"
    assert result["target_career_id"] == "C02"
    assert dependencies["skill_gap_agent"].calls == [(17, "C02")]


def test_fail_routes_to_responsible_upstream_agent_and_reverifies_dependents():
    career_agent = FakeCareerRecommendationAgent()
    gap_agent = FakeSkillGapAgent()
    roadmap_agent = FakeRoadmapAgent()
    verifier = FakeVerificationAgent(results=[
        verification("FAIL", "recommendation.C01.deterministic_score"),
        VerificationResult(status="PASS", checks=[]),
    ])
    workflow, _ = make_workflow(
        career_recommendation_agent=career_agent,
        skill_gap_agent=gap_agent,
        learning_roadmap_agent=roadmap_agent,
        verification_agent=verifier,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)

    assert result["final_status"] == "VERIFIED"
    assert result["revision_count"] == 1
    assert result["first_pass_verification_status"] == "FAIL"
    assert career_agent.calls == [17, 17]
    assert gap_agent.calls == [(17, "C01"), (17, "C01")]
    assert len(roadmap_agent.calls) == 2
    assert len(verifier.calls) == 2


def test_revise_routes_to_roadmap_only_and_preserves_final_findings():
    gap_agent = FakeSkillGapAgent()
    roadmap_agent = FakeRoadmapAgent()
    verifier = FakeVerificationAgent(results=[
        verification("REVISE", "roadmap.gap_coverage"),
        VerificationResult(status="PASS", checks=[]),
    ])
    workflow, dependencies = make_workflow(
        skill_gap_agent=gap_agent,
        learning_roadmap_agent=roadmap_agent,
        verification_agent=verifier,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)
    assert result["final_status"] == "VERIFIED"
    assert result["revision_count"] == 1
    assert len(gap_agent.calls) == 1
    assert len(roadmap_agent.calls) == 2
    assert dependencies["career_recommendation_agent"].calls == [17]


def test_unsupported_claim_routes_to_owning_agent():
    career_agent = FakeCareerRecommendationAgent()
    verifier = FakeVerificationAgent(results=[
        verification("REVISE", "semantic.occupational_claims", "recommendation:C01"),
        VerificationResult(status="PASS", checks=[]),
    ])
    workflow, _ = make_workflow(
        career_recommendation_agent=career_agent,
        verification_agent=verifier,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)
    assert result["final_status"] == "VERIFIED"
    assert result["revision_count"] == 1
    assert career_agent.calls == [17, 17]
    assert len(verifier.calls) == 2


def test_semantic_provider_failure_does_not_consume_revision_budget_or_reroute():
    verification_result = VerificationResult(
        status="REVISE",
        checks=[
            VerificationCheck(
                check="semantic.occupational_claims",
                status="REVISE",
                reason="Semantic review unavailable; verification is incomplete.",
            ),
        ],
        required_revision=["Retry semantic review when the provider is available."],
        semantic_review_retry_count=2,
        semantic_review_failure_type="provider_unavailable",
    )
    verifier = FakeVerificationAgent(results=[verification_result])
    career_agent = FakeCareerRecommendationAgent()
    gap_agent = FakeSkillGapAgent()
    roadmap_agent = FakeRoadmapAgent()
    workflow, _ = make_workflow(
        verification_agent=verifier,
        career_recommendation_agent=career_agent,
        skill_gap_agent=gap_agent,
        learning_roadmap_agent=roadmap_agent,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)

    assert result["final_status"] == "VERIFICATION_FAILED"
    assert result["revision_count"] == 0
    assert result["revision_target"] is None
    assert result["verification"].status == "REVISE"
    assert result["verification"].semantic_review_failure_type == "provider_unavailable"
    assert career_agent.calls == [17]
    assert gap_agent.calls == [(17, "C01")]
    assert len(roadmap_agent.calls) == 1
    assert len(verifier.calls) == 1


def test_semantic_provider_failure_does_not_hide_genuine_revision_target():
    verification_result = VerificationResult(
        status="REVISE",
        checks=[
            VerificationCheck(
                check="semantic.occupational_claims",
                status="REVISE",
                reason="Semantic review unavailable.",
            ),
            VerificationCheck(
                check="roadmap.gap_coverage",
                status="FAIL",
                reason="A roadmap item is missing.",
            ),
        ],
        required_revision=["Review roadmap coverage."],
        semantic_review_failure_type="provider_unavailable",
    )
    verifier = FakeVerificationAgent(results=[
        verification_result,
        VerificationResult(status="PASS", checks=[]),
    ])
    roadmap_agent = FakeRoadmapAgent()
    workflow, _ = make_workflow(
        verification_agent=verifier,
        learning_roadmap_agent=roadmap_agent,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)
    assert result["final_status"] == "VERIFIED"
    assert result["revision_count"] == 1
    assert len(roadmap_agent.calls) == 2


def test_revision_limit_terminates_and_does_not_turn_failure_into_success():
    verifier = FakeVerificationAgent(results=[
        verification("FAIL", "skill_gap.deterministic_result"),
        verification("FAIL", "skill_gap.deterministic_result"),
    ])
    workflow, dependencies = make_workflow(
        max_revisions=1,
        verification_agent=verifier,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)
    assert result["final_status"] == "REVISION_LIMIT_REACHED"
    assert result["revision_count"] == 1
    assert result["verification"].status == "FAIL"
    assert len(verifier.calls) == 2
    assert len(dependencies["skill_gap_agent"].calls) == 2


def test_user_evidence_failure_routes_through_evidence_gate_and_regenerates():
    career_agent = FakeCareerRecommendationAgent()
    gap_agent = FakeSkillGapAgent()
    roadmap_agent = FakeRoadmapAgent()
    evidence_gate = FakeEvidenceGate()
    verifier = FakeVerificationAgent(results=[
        verification("REVISE", "user_evidence.provenance"),
        VerificationResult(status="PASS", checks=[]),
    ])
    workflow, _ = make_workflow(
        career_recommendation_agent=career_agent,
        skill_gap_agent=gap_agent,
        learning_roadmap_agent=roadmap_agent,
        verification_agent=verifier,
        evidence_gate=evidence_gate,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)

    assert result["final_status"] == "VERIFIED"
    assert result["revision_count"] == 1
    assert result["first_pass_verification_status"] == "REVISE"
    assert evidence_gate.calls == [17]
    # Evidence acceptance is upstream, so the skill-derived outputs rerun.
    assert career_agent.calls == [17, 17]
    assert gap_agent.calls == [(17, "C01"), (17, "C01")]
    assert len(roadmap_agent.calls) == 2
    assert len(verifier.calls) == 2


def test_user_evidence_revision_precedes_recommendation_revision():
    evidence_gate = FakeEvidenceGate()
    second = VerificationResult(
        status="REVISE",
        checks=[
            VerificationCheck(check="user_evidence.single_credit", status="REVISE", reason="dup"),
            VerificationCheck(check="recommendation.C01.deterministic_score", status="REVISE", reason="mismatch"),
        ],
    )
    verifier = FakeVerificationAgent(results=[
        second,
        VerificationResult(status="PASS", checks=[]),
    ])
    workflow, dependencies = make_workflow(
        verification_agent=verifier, evidence_gate=evidence_gate,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)

    assert result["final_status"] == "VERIFIED"
    assert evidence_gate.calls == [17]
    assert dependencies["career_recommendation_agent"].calls == [17, 17]


def test_evidence_revision_stops_at_the_existing_revision_limit():
    verifier = FakeVerificationAgent(results=[
        verification("FAIL", "user_evidence.single_credit"),
        verification("FAIL", "user_evidence.single_credit"),
    ])
    evidence_gate = FakeEvidenceGate()
    workflow, dependencies = make_workflow(
        max_revisions=1,
        verification_agent=verifier,
        evidence_gate=evidence_gate,
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)

    assert result["final_status"] == "REVISION_LIMIT_REACHED"
    assert result["revision_count"] == 1
    assert evidence_gate.calls == [17]
    assert len(verifier.calls) == 2
    assert result["verification"].status == "FAIL"
    assert len(dependencies["career_recommendation_agent"].calls) == 2


def test_evidence_gate_exception_is_a_structured_workflow_error():
    workflow, _ = make_workflow(
        verification_agent=FakeVerificationAgent(results=[
            verification("REVISE", "user_evidence.provenance"),
        ]),
        evidence_gate=FakeEvidenceGate(error=RuntimeError("gate failed")),
    )
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)

    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["stage"] == "evidence_gate"


def test_nonpassing_result_without_supported_revision_route_stays_nonpassing():
    verifier = FakeVerificationAgent(results=[
        verification("REVISE", "evidence.provenance_references"),
    ])
    workflow, _ = make_workflow(verification_agent=verifier)
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)
    assert result["final_status"] == "VERIFICATION_FAILED"
    assert result["verification"].status == "REVISE"


def test_pass_status_with_failed_check_cannot_become_verified():
    contradictory_result = VerificationResult(
        status="PASS",
        checks=[
            VerificationCheck(
                check="roadmap.gap_coverage", status="FAIL", reason="coverage failed",
            ),
        ],
    )
    verifier = FakeVerificationAgent(results=[contradictory_result])
    workflow, _ = make_workflow(max_revisions=0, verification_agent=verifier)
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(user_id=17)
    assert result["final_status"] == "REVISION_LIMIT_REACHED"
    assert result["verification"].status == "PASS"
    assert any(check.status == "FAIL" for check in result["verification"].checks)


@pytest.mark.parametrize(
    ("kwargs", "expected_stage"),
    [
        ({"user_id": 0}, "input_validation"),
        ({"user_id": "bad"}, "input_validation"),
        ({"user_id": 17, "target_career_id": ""}, "input_validation"),
        ({"user_id": 17, "raw_profile_text": " "}, "input_validation"),
    ],
)
def test_invalid_inputs_return_structured_errors(kwargs, expected_stage):
    workflow, dependencies = make_workflow()
    result = workflow.run(**kwargs)
    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["stage"] == expected_stage
    assert dependencies["career_recommendation_agent"].calls == []


@pytest.mark.parametrize(
    ("agent_key", "expected_stage"),
    [
        ("profile_agent", "profile_analysis"),
        ("career_recommendation_agent", "career_recommendation"),
        ("skill_gap_agent", "skill_gap_analysis"),
        ("learning_roadmap_agent", "learning_roadmap"),
        ("verification_agent", "verification"),
    ],
)
def test_agent_exceptions_are_structured_workflow_errors(agent_key, expected_stage):
    dependencies = {
        "profile_agent": FakeProfileAgent(),
        "career_recommendation_agent": FakeCareerRecommendationAgent(),
        "skill_gap_agent": FakeSkillGapAgent(),
        "learning_roadmap_agent": FakeRoadmapAgent(),
        "verification_agent": FakeVerificationAgent(),
    }
    failing_agents = {
        "profile_agent": lambda: FakeProfileAgent(error=RuntimeError("agent failed")),
        "career_recommendation_agent": lambda: FakeCareerRecommendationAgent(
            error=RuntimeError("agent failed")
        ),
        "skill_gap_agent": lambda: FakeSkillGapAgent(error=RuntimeError("agent failed")),
        "learning_roadmap_agent": lambda: FakeRoadmapAgent(error=RuntimeError("agent failed")),
        "verification_agent": lambda: FakeVerificationAgent(error=RuntimeError("agent failed")),
    }
    dependencies[agent_key] = failing_agents[agent_key]()
    workflow, _ = make_workflow(**dependencies)
    kwargs = {"user_id": 17}
    if agent_key == "profile_agent":
        kwargs["raw_profile_text"] = "candidate profile"
    with mock.patch(
        "app.workflows.career_workflow.us.get_user_full_profile",
        return_value=SimpleNamespace(user_id=17),
    ):
        result = workflow.run(**kwargs)
    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["stage"] == expected_stage
    assert result["final_status"] != "VERIFIED"


def test_local_diagnostics_log_safe_exception_metadata_only(monkeypatch, caplog):
    class SyntheticProviderFailure(Exception):
        code = 503

    monkeypatch.setenv("CAREER_API_DIAGNOSTIC_LOGGING", "true")
    monkeypatch.setenv("CAREER_API_ALLOW_REMOTE_CLIENTS", "false")
    caplog.set_level(logging.ERROR, logger="app.workflows.career_workflow")
    workflow, _ = make_workflow(
        profile_agent=FakeProfileAgent(
            error=SyntheticProviderFailure(
                "private exception text; synthetic.person@example.test"
            )
        )
    )

    result = workflow.run(
        user_id=17,
        raw_profile_text="Synthetic Candidate synthetic.person@example.test",
    )

    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["stage"] == "profile_analysis"
    assert result["errors"][0]["message"] == (
        "Profile analysis failed; submitted profile details were omitted."
    )
    assert "stage=profile_analysis" in caplog.text
    assert "SyntheticProviderFailure" in caplog.text
    assert "provider_code=503" in caplog.text
    assert "provider_status=unavailable" in caplog.text
    assert "_profile_analysis" in caplog.text
    assert "synthetic.person@example.test" not in caplog.text
    assert "private exception text" not in caplog.text
    assert "Synthetic Candidate" not in caplog.text
    assert "Traceback" not in caplog.text


def test_local_diagnostics_log_real_google_server_error_metadata(monkeypatch, caplog):
    error = ServerError(
        503,
        {"error": {"message": "synthetic provider details", "status": "UNAVAILABLE"}},
    )
    monkeypatch.setenv("CAREER_API_DIAGNOSTIC_LOGGING", "true")
    monkeypatch.setenv("CAREER_API_ALLOW_REMOTE_CLIENTS", "false")
    caplog.set_level(logging.ERROR, logger="app.workflows.career_workflow")
    workflow, _ = make_workflow(profile_agent=FakeProfileAgent(error=error))

    result = workflow.run(user_id=17, raw_profile_text="synthetic profile")

    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["stage"] == "profile_analysis"
    assert "exception=google.genai.errors.ServerError" in caplog.text
    assert "provider_code=503" in caplog.text
    assert "provider_status=unavailable" in caplog.text
    assert "frames=" in caplog.text and "_profile_analysis" in caplog.text
    assert "synthetic provider details" not in caplog.text
    assert "UNAVAILABLE" not in caplog.text


def test_local_diagnostics_are_disabled_when_remote_clients_are_allowed(
    monkeypatch, caplog,
):
    class SyntheticProviderFailure(Exception):
        code = 503

    monkeypatch.setenv("CAREER_API_DIAGNOSTIC_LOGGING", "true")
    monkeypatch.setenv("CAREER_API_ALLOW_REMOTE_CLIENTS", "true")
    caplog.set_level(logging.ERROR, logger="app.workflows.career_workflow")
    workflow, _ = make_workflow(
        profile_agent=FakeProfileAgent(error=SyntheticProviderFailure())
    )

    result = workflow.run(user_id=17, raw_profile_text="synthetic profile")

    assert result["final_status"] == "ERROR"
    assert caplog.text == ""


def test_raw_profile_without_profile_client_is_controlled_error():
    workflow, _ = make_workflow(profile_agent=None)
    workflow.profile_agent = None
    result = workflow.run(user_id=17, raw_profile_text="candidate profile")
    assert result["final_status"] == "ERROR"
    assert result["errors"][0]["stage"] == "profile_analysis"


@pytest.mark.parametrize("max_revisions", [-1, True, 1.5])
def test_revision_limit_must_be_a_nonnegative_integer(max_revisions):
    with pytest.raises(ValueError, match="max_revisions"):
        CareerWorkflow(max_revisions=max_revisions)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
