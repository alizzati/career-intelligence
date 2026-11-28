"""Focused regressions for the approved 1-CV pilot B3/F failure handling.

These tests cover code-level classification/diagnostic fixes only:
- no database connection or query
- no LLM call
- no experiment execution
- no frozen artifact modification
"""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy.exc import IntegrityError

from app.agents import profile_agent as profile_agent_module
from app.agents.profile_agent import ProfileAgent
from app.evaluation.baseline_inference import ExperienceFact, FrozenProfileBundle
from app.evaluation.runner import _classify_workflow_error
from app.workflows.career_workflow import CareerWorkflow


def _bundle():
    # Minimal bundle-like object accepted by run_from_bundle path in the test.
    return SimpleNamespace(
        model_dump=lambda: {
            "extracted_cv_text": "REDACTED",
            "skill_mentions": [],
            "education": [],
            "experience": [],
            "projects": [],
            "certifications": [],
        }
    )


def test_profile_analysis_records_safe_integrity_error_detail_for_frozen_bundle():
    class FailingProfileAgent:
        def run_from_bundle(self, user_id, bundle):
            raise IntegrityError("insert", {"id": 1}, Exception("db constraint failed"))

    workflow = CareerWorkflow.__new__(CareerWorkflow)
    workflow.profile_agent = FailingProfileAgent()

    state = {
        "user_id": 93,
        "revision_count": 0,
        "input_profile_bundle": _bundle(),
        "errors": [],
    }

    result = CareerWorkflow._profile_analysis(workflow, state)

    assert result["final_status"] == "ERROR"
    assert result["stage"] == "profile_analysis"
    assert result["errors"][0]["error_type"] == "IntegrityError"
    assert result["errors"][0]["message"] == (
        "Profile analysis failed; submitted profile details were omitted."
    )
    detail = result["errors"][0].get("detail", "")
    assert "IntegrityError" in detail
    assert "submitted profile details were omitted" not in detail or "IntegrityError" in detail


def test_b3_finish_does_not_mask_profile_analysis_error_as_unverified():
    state = {
        "configuration_id": "B3",
        "final_status": "ERROR",
        "verification": None,
        "errors": [{
            "stage": "profile_analysis",
            "error_type": "IntegrityError",
            "message": "Profile analysis failed; submitted profile details were omitted.",
        }],
    }

    result = CareerWorkflow._finish(state)

    assert result == {"stage": "final_result"}
    assert result.get("final_status") != "UNVERIFIED"


def test_b3_finish_still_reports_unverified_without_errors():
    state = {
        "configuration_id": "B3",
        "final_status": "RUNNING",
        "verification": None,
        "errors": [],
    }

    result = CareerWorkflow._finish(state)

    assert result["final_status"] == "UNVERIFIED"
    assert result["stage"] == "final_result"


def test_classify_workflow_error_treats_integrity_error_as_db_failure_not_model_api():
    state = {
        "stage": "final_result",
        "final_status": "ERROR",
        "errors": [{
            "stage": "profile_analysis",
            "error_type": "IntegrityError",
            "message": "Profile analysis failed; submitted profile details were omitted.",
            "detail": "sqlalchemy.exc.IntegrityError; orig=psycopg2.errors.UniqueViolation; sqlstate=23505",
        }],
    }

    kind, error_type, message, stage = _classify_workflow_error(state)

    assert kind == "retrieval_failure"
    assert error_type == "IntegrityError"
    assert stage == "profile_analysis"
    assert "Profile analysis failed" in message
    assert kind != "model_api_failure"


def test_classify_workflow_error_still_maps_provider_failures_to_model_api_failure():
    state = {
        "errors": [{
            "stage": "career_recommendation",
            "error_type": "LLMQuotaExceededError",
            "message": "provider quota exceeded",
        }],
    }

    kind, _, _, _ = _classify_workflow_error(state)

    assert kind == "model_api_failure"


def test_bundle_experience_without_company_does_not_pass_null_to_database(monkeypatch):
    experience_calls: list[dict] = []

    def fake_add_experience(user_id, **fields):
        experience_calls.append(fields)
        return SimpleNamespace(experience_id=1)

    monkeypatch.setattr(profile_agent_module.us, "add_experience", fake_add_experience)
    monkeypatch.setattr(
        profile_agent_module.evidence_gate,
        "evaluate_user_candidates",
        lambda *args, **kwargs: {"accepted": 0, "revise": 0, "rejected": 0},
    )
    agent = ProfileAgent(
        llm_client=None,
        retrieval=SimpleNamespace(get_all_skills=lambda: []),
    )
    bundle = FrozenProfileBundle(
        extracted_cv_text="REDACTED CV",
        experience=[ExperienceFact(company=None, role_title="Software Developer")],
    )

    result = agent.run_from_bundle(93, bundle)

    assert result.user_id == 93
    assert len(experience_calls) == 1
    assert experience_calls[0]["company"] == ""
    assert experience_calls[0]["role_title"] == "Software Developer"
