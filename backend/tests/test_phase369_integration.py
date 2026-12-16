"""Offline integration tests for Phase 3.6.9 provenance remediation.

The real CareerWorkflow graph, ExperimentRunner, provenance wrapper, and
GeminiClient boundary are exercised. Only the provider SDK and the unavoidable
database boundary in EvidenceGate are mocked; the production database guard is
left untouched and no live driver is executed.
"""
from __future__ import annotations

import ast
import collections
import csv
import hashlib
import json
import os
import pathlib
import re
import threading
from types import SimpleNamespace
from unittest import mock

import pytest

from app.agents.llm_client import GeminiClient
from app.agents.llm_observation import BUNDLE_INPUT_STAGE, WORKFLOW_STAGE
from app.evaluation.baseline_inference import (
    FrozenProfileBundle,
    SkillMention,
)
from app.evaluation.batch_runner import PacedRetryLLMClient
from app.evaluation.experiment_store import ExperimentStore
from app.evaluation.runner import (
    ExperimentRunner,
    LLMCallProvenance,
    OkbSnapshot,
    _ProvenanceLLMClient,
)
from app.schemas.career_fit import (
    CareerRecommendationOut,
    ScoreBreakdownOut,
    SkillRefOut,
)
from app.schemas.learning_roadmap import LearningRoadmapItem, LearningRoadmapOut
from app.schemas.skill_gap import SkillGapItem, SkillGapResult
from app.schemas.skill_gap_agent import SkillGapAnalysisOut, SkillGapNarrative
from app.schemas.verification import VerificationCheck, VerificationResult
from app.services import evidence_acceptance_service as evidence_service
from app.workflows.career_workflow import CareerWorkflow

RUN_ID = "phase369-integration-run"
CASE_ID = "cv-8db1b7206dab6578"
USER_ID = 101
CANONICAL_DRIVER = pathlib.Path(__file__).resolve().parents[1] / "scripts/phase36_live_driver.py"
DRIVER = pathlib.Path(os.environ.get("PHASE36_DRIVER_PATH", str(CANONICAL_DRIVER)))


class RecordingAttemptObserver:
    def __init__(self):
        self.attempts = []
        self.payloads = []
        self._lock = threading.Lock()

    def observe_attempt(self, attempt, submitted_payload):
        with self._lock:
            self.attempts.append(attempt)
            self.payloads.append(dict(submitted_payload))


class StaticProfileAgent:
    def __init__(self):
        self.bundle_calls = []

    def run_from_bundle(self, user_id, bundle):
        self.bundle_calls.append((user_id, bundle))
        return SimpleNamespace(user_id=user_id, extracted={"skills": []})

    def run(self, user_id, raw_profile_text):  # pragma: no cover - unused path
        return SimpleNamespace(user_id=user_id, extracted={"skills": []})


class StaticDeterministicProfileAgent:
    """Offline stand-in for B3's OKB-backed deterministic extractor.

    B3 owns a deterministic (non-LLM) extraction step. This test exercises the
    provenance boundary, so the KB lookup and persistence are stubbed while the
    extraction contract (no LLM, no evidence revision) is preserved.
    """

    def __init__(self):
        self.calls = []

    def run(self, user_id, redacted_cv_text):
        self.calls.append((user_id, redacted_cv_text))
        return SimpleNamespace(
            user_id=user_id,
            skills_persisted=0,
            evidence_revise=0,
            extraction_provenance=lambda: {
                "method": "deterministic_cv_profile/1.0",
                "llm_used": False,
            },
        )


class StaticRecommendationAgent:
    def __init__(self):
        self.calls = []

    def run(self, user_id):
        self.calls.append(user_id)
        score = ScoreBreakdownOut(
            total_weight=1.0,
            total_contribution=1.0,
            core_required_count=1,
            supporting_required_count=0,
            matched_linked_count=1,
            matched_claimed_only_count=0,
            missing_count=0,
            weights_used={"core": 1.0},
        )
        return [CareerRecommendationOut(
            career_id="C01",
            canonical_name="Software Engineer",
            domain="Engineering",
            fit_score=0.9,
            score_breakdown=score,
            matched_skills=[SkillRefOut(
                skill_id="S01", canonical_name="Python", evidence_class="CORE",
            )],
            claimed_only_skills=[],
            missing_skills_preview=[SkillRefOut(
                skill_id="S02", canonical_name="Testing", evidence_class="CORE",
            )],
            reasoning="Deterministic fit from the frozen bundle.",
            reasoning_source="fallback-template",
        )]


class StaticSkillGapAgent:
    def __init__(self):
        self.calls = []

    def run(self, user_id, career_id):
        self.calls.append((user_id, career_id))
        score = ScoreBreakdownOut(
            total_weight=1.0,
            total_contribution=1.0,
            core_required_count=1,
            supporting_required_count=0,
            matched_linked_count=1,
            matched_claimed_only_count=0,
            missing_count=0,
            weights_used={"core": 1.0},
        )
        gap = SkillGapResult(
            user_id=user_id,
            career_id=career_id,
            canonical_name="Software Engineer",
            domain="Engineering",
            fit_score=0.9,
            total_weight=1.0,
            total_contribution=1.0,
            score_breakdown=score,
            matched_evidenced=[SkillGapItem(
                skill_id="S01", canonical_name="Python", status="matched_evidenced",
                evidence_class="CORE", kb_confidence="high", weight=1.0,
                contribution=1.0,
            )],
            matched_claimed_only=[],
            missing=[SkillGapItem(
                skill_id="S02", canonical_name="Testing", status="missing",
                evidence_class="CORE", kb_confidence="high", weight=1.0,
                contribution=0.0,
            )],
            unmatched_user_claims=[],
        )
        return SkillGapAnalysisOut(
            skill_gap=gap,
            narrative=SkillGapNarrative(
                summary="Deterministic skill-gap result preserved.",
                conclusion="No unsupported changes were made.",
            ),
            narrative_source="fallback-template",
        )


class StaticRoadmapAgent:
    def __init__(self):
        self.calls = []

    def run(self, skill_gap):
        self.calls.append(skill_gap)
        return LearningRoadmapOut(
            skill_gap=skill_gap.skill_gap,
            items=[LearningRoadmapItem(
                skill_id="S02",
                canonical_name="Testing",
                gap_status="missing",
                evidence_class="CORE",
                kb_confidence="high",
                knowledge_base_basis="approved KB relation",
                learning_action="develop_skill",
            )],
            summary="Focus on the outstanding required skill.",
            narrative_source="fallback-template",
        )


class ScriptedVerificationAgent:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def run(self, recommendations, skill_gap, roadmap):
        self.calls.append((recommendations, skill_gap, roadmap))
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


def _bundle() -> FrozenProfileBundle:
    return FrozenProfileBundle(
        extracted_cv_text="Redacted CV: Python used in a project.",
        skill_mentions=[SkillMention(
            mention_id="m0001", text="Python", evidence_spans=["Python used in a project"],
        )],
        experience=[{"role_title": "Developer", "company": "Example"}],
        education=[{"institution": "Example University", "degree": "BSc"}],
    )


def _snapshot() -> OkbSnapshot:
    return OkbSnapshot(
        fingerprint="a" * 64,
        counts={"careers": 10, "skills": 2, "career_skills": 2},
        components=["careers", "skills", "career_skills"],
    )


def _gemini(*responses):
    sdk = mock.Mock()
    sdk.models.generate_content.side_effect = list(responses)
    with mock.patch("app.agents.llm_client.genai.Client", return_value=sdk):
        client = GeminiClient(model="fake-model", api_key="synthetic-test-key")
    return client, sdk


def _workflow(
    configuration_id: str, *, llm_client=None, verification_results=None
) -> CareerWorkflow:
    return CareerWorkflow(
        llm_client=llm_client,
        configuration_id=configuration_id,
        profile_agent=StaticProfileAgent(),
        deterministic_profile_agent=StaticDeterministicProfileAgent(),
        career_recommendation_agent=StaticRecommendationAgent(),
        skill_gap_agent=StaticSkillGapAgent(),
        learning_roadmap_agent=StaticRoadmapAgent(),
        verification_agent=(
            ScriptedVerificationAgent(verification_results)
            if verification_results is not None else None
        ),
    )


def _runner(tmp_path, workflows, paced_client):
    return ExperimentRunner(
        store=ExperimentStore(tmp_path / "experiments"),
        llm_client=paced_client,
        workflow_factory=lambda configuration_id: workflows[configuration_id],
        okb_fingerprint_provider=_snapshot,
        git_provenance_provider=lambda: {
            "git_commit": "b" * 40,
            "git_dirty": False,
            "git_diff_sha256": "c" * 64,
        },
        enforce_database_isolation=False,
    )


def _pass_verification() -> VerificationResult:
    return VerificationResult(
        status="PASS",
        checks=[VerificationCheck(
            check="recommendation.ranking", status="PASS", reason="deterministic",
        )],
    )


def _evidence_revision_verification() -> VerificationResult:
    return VerificationResult(
        status="REVISE",
        checks=[VerificationCheck(
            check="user_evidence.provenance", status="REVISE",
            reason="Evidence acceptance must be rechecked.",
        )],
        required_revision=["Reassess user evidence."],
    )


def _fake_evidence_reassessment(calls):
    def reassess(user_id, llm_client):
        calls.append((user_id, llm_client))
        candidate = {
            "skill_id": "S01",
            "source_type": "project",
            "evidence_text": "Built a Python service",
        }
        decision, reason = evidence_service._semantic_assess(
            llm_client, candidate, "Python", {"title": "Backend project"},
        )
        return {
            "reassessed": 1,
            "accepted": int(decision == evidence_service.SEMANTIC_PASS),
            "revise": int(decision == evidence_service.SEMANTIC_REVISE),
            "rejected": int(decision == evidence_service.SEMANTIC_FAIL),
        }

    return reassess


def test_f_evidence_revision_has_complete_provenance_and_retry_correlation(tmp_path):
    client, sdk = _gemini(
        TimeoutError("transient"),
        SimpleNamespace(text=json.dumps({
            "decision": "PASS", "reason": "Python is demonstrated.", "skill_id": "S01",
        })),
    )
    observer = RecordingAttemptObserver()
    client.set_attempt_observer(observer)
    paced = PacedRetryLLMClient(
        client, minimum_interval_seconds=0, max_retries=1,
        backoff_base_seconds=0, sleep=lambda _: None,
    )
    workflow = _workflow("F", llm_client=paced, verification_results=[
        _evidence_revision_verification(), _pass_verification(),
    ])
    runner = _runner(tmp_path, {"F": workflow}, paced)
    database_calls = []

    with mock.patch.object(
        evidence_service, "reassess_revise_candidates",
        side_effect=_fake_evidence_reassessment(database_calls),
    ):
        result = runner.run_case(
            case_id=CASE_ID, run_id=RUN_ID, bundle=_bundle(),
            user_id=USER_ID, configurations=["F"],
        )

    record = next(record for record in result.records if record.configuration_id == "F")
    assert record.execution_status == "success"
    assert record.revision_count == 1
    assert record.verification_revision_count == 1
    # The evidence gate was actually entered on the F evidence-revision path.
    assert [item[0] for item in database_calls] == [USER_ID]

    assert isinstance(workflow.llm_client, _ProvenanceLLMClient)
    assert isinstance(workflow.evidence_gate.llm_client, _ProvenanceLLMClient)
    assert workflow.evidence_gate.llm_client is workflow.llm_client
    assert workflow.evidence_gate.llm_client._client is paced

    calls = [
        call for call in record.llm_call_provenance
        if call["configuration_id"] == "F"
    ]
    assert len(calls) == 1
    call = calls[0]
    assert call["stage"] == WORKFLOW_STAGE
    assert call["run_id"] == RUN_ID
    assert call["case_id"] == CASE_ID
    assert call["retry_count"] == 1
    assert call["outcome"] == "success"
    assert call["logical_call_id"]

    assert sdk.models.generate_content.call_count == 2
    assert len(observer.attempts) == 2
    assert all(item.logical_call_id == call["logical_call_id"] for item in observer.attempts)
    assert [item.attempt_index for item in observer.attempts] == [1, 2]
    assert all(item.configuration_id == "F" for item in observer.attempts)
    assert all(item.stage == WORKFLOW_STAGE for item in observer.attempts)


def test_b3_and_f_provenance_correspondence_is_complete(tmp_path):
    client, sdk = _gemini(SimpleNamespace(text=json.dumps({
        "decision": "PASS", "reason": "Python is demonstrated.", "skill_id": "S01",
    })))
    observer = RecordingAttemptObserver()
    client.set_attempt_observer(observer)
    paced = PacedRetryLLMClient(
        client, minimum_interval_seconds=0, max_retries=0, sleep=lambda _: None,
    )
    workflows = {
        # B3 is deterministic-only: no LLM client may be constructed/passed.
        "B3": _workflow("B3", llm_client=None),
        "F": _workflow("F", llm_client=paced, verification_results=[
            _evidence_revision_verification(), _pass_verification(),
        ]),
    }
    runner = _runner(tmp_path, workflows, paced)

    with mock.patch.object(
        evidence_service, "reassess_revise_candidates",
        side_effect=_fake_evidence_reassessment([]),
    ):
        result = runner.run_case(
            case_id=CASE_ID, run_id=RUN_ID, bundle=_bundle(),
            user_id=USER_ID, configurations=["B3", "F"],
        )

    records = {record.configuration_id: record for record in result.records}
    assert set(records) == {"B3", "F"}
    assert all(record.execution_status == "success" for record in records.values())
    assert records["B3"].llm_call_provenance == []
    assert len(records["F"].llm_call_provenance) == 1

    expected = {
        (call["logical_call_id"], attempt_index)
        for call in records["F"].llm_call_provenance
        for attempt_index in range(1, call["retry_count"] + 2)
    }
    observed = {
        (attempt.logical_call_id, attempt.attempt_index)
        for attempt in observer.attempts
    }
    assert observed == expected
    assert all(attempt.configuration_id == "F" for attempt in observer.attempts)
    assert sdk.models.generate_content.call_count == 1


def _driver_definitions():
    if not DRIVER.is_file():  # pragma: no cover - explicit override may be unavailable
        pytest.skip("canonical Phase 3.6 driver is not available")
    needed = {
        "_path_segments", "_infer_lineage_from_path", "_effective_lineage",
        "_lineage_from_attempt", "_lineage_from_observation",
        "LabelLeakObservingClient", "find_reference_label_keys",
        "_finding_is_unknown",
    }
    tree = ast.parse(DRIVER.read_text(encoding="utf-8"), filename=str(DRIVER))
    nodes = [
        node for node in tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in needed
    ]
    assert {node.name for node in nodes} == needed
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {
        "collections": collections,
        "csv": csv,
        "hashlib": hashlib,
        "json": json,
        "pathlib": pathlib,
        "re": re,
        "threading": threading,
        "PRE_PREDICTION_LINEAGE": "pre_prediction_inference_input",
        "POST_PREDICTION_LINEAGE": "post_prediction_inference_context",
        "EVALUATOR_ONLY_LINEAGE": "evaluator_only_metadata",
        "UNKNOWN_LINEAGE": "unknown_lineage",
        "_EVALUATOR_ONLY_MARKERS": frozenset({
            "evaluator_only", "annotator_reference", "reference_metadata",
            "evaluator_metadata",
        }),
        "_POST_PREDICTION_MARKERS": frozenset({
            "target_career_id", "recommendations", "normalized_evaluation_output",
            "raw_structured_output", "verification", "skill_gap", "roadmap",
            "final_result",
        }),
        "_PRE_PREDICTION_MARKERS": frozenset({
            "frozen_bundle", "provider_payload", "input_profile_bundle",
            "system", "user", "prompt",
        }),
    }
    exec(compile(module, str(DRIVER), "exec"), namespace)
    return namespace


def test_predicted_career_values_in_downstream_prompt_are_not_leakage(tmp_path):
    namespace = _driver_definitions()
    client, _ = _gemini(SimpleNamespace(text='{"ok": true}'))
    observer = RecordingAttemptObserver()
    client.set_attempt_observer(observer)
    recorder = LLMCallProvenance(CASE_ID, RUN_ID, "F")

    recorder.wrap(client).complete_json(
        system="Verify the already-generated recommendation.",
        user="target_career_id=C03; predicted_career=Data Scientist",
    )

    assert len(observer.attempts) == 1
    assert observer.attempts[0].logical_call_id == recorder.snapshot()[0]["logical_call_id"]
    findings = namespace["find_reference_label_keys"](
        observer.payloads[0], "provider_payload",
        reference_values=frozenset({"c03", "data scientist"}),
        lineage=namespace["_lineage_from_observation"]({
            "input_lineage": None,
            "stage": observer.attempts[0].stage,
        }),
    )
    assert findings == []

    injected = namespace["find_reference_label_keys"](
        observer.payloads[0], "provider_payload",
        reference_values=frozenset({"c03", "data scientist"}),
        lineage=namespace["PRE_PREDICTION_LINEAGE"],
    )
    assert any("<reference_value:pre_prediction>" in item for item in injected)


def test_ground_truth_injection_into_pre_prediction_prompt_is_detected():
    namespace = _driver_definitions()
    client, sdk = _gemini(SimpleNamespace(text='{"ok": true}'))
    reference_values = frozenset({"data scientist"})
    observer = namespace["LabelLeakObservingClient"](
        RUN_ID,
        CASE_ID,
        lambda payload, lineage: namespace["find_reference_label_keys"](
            payload, "provider_payload",
            reference_values=reference_values, lineage=lineage,
        ),
        input_lineage=namespace["PRE_PREDICTION_LINEAGE"],
    )
    client.set_attempt_observer(observer)
    recorder = LLMCallProvenance(
        CASE_ID, RUN_ID, "SHARED_INPUT", stage=BUNDLE_INPUT_STAGE
    )

    recorder.wrap(client).complete_json(
        system="Extract a frozen profile bundle.",
        user="annotator_1: Data Scientist",
    )

    assert sdk.models.generate_content.call_count == 1
    assert len(observer.observations) == 1
    observation = observer.observations[0]
    assert observation["stage"] == BUNDLE_INPUT_STAGE
    assert observation["input_lineage"] == namespace["PRE_PREDICTION_LINEAGE"]
    assert observation["logical_call_id"] == recorder.snapshot()[0]["logical_call_id"]
    assert any(
        "<reference_value:pre_prediction>" in item
        for item in observation["findings"]
    )
