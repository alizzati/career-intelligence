"""Offline tests for sanitization at the real Gemini submission boundary.

The SDK client is always mocked; no provider request, database connection, or
external network access occurs in this module.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest import mock

import pytest

from app.agents.llm_client import GeminiClient
from app.evaluation.batch_runner import PacedRetryLLMClient
from app.services.evidence_acceptance_service import _semantic_assess


EMAIL = "sinta@example.test"
PHONE = "+62 812-3456-7890"
NIK = "3174012345678901"
NAME = "Sinta Contoh"
PRIVATE_TOKEN = "PRIVATE-TOKEN-12345"
KB_URL = "https://kbji.example.go.id/skill/S01"


def _mocked_client(response: str = '{"ok": true}'):
    sdk = mock.Mock()
    sdk.models.generate_content.return_value = SimpleNamespace(text=response)
    with mock.patch("app.agents.llm_client.genai.Client", return_value=sdk):
        client = GeminiClient(api_key="synthetic-test-key")
    return client, sdk


def _submitted_text(sdk) -> str:
    call = sdk.models.generate_content.call_args
    kwargs = call.kwargs
    return "\n".join([
        str(kwargs.get("contents")),
        str(getattr(kwargs.get("config"), "system_instruction", None)),
    ])


def test_provider_boundary_sanitizes_nested_identifiers_but_keeps_occupational_evidence():
    client, sdk = _mocked_client()
    user = json.dumps({
        "candidate": {
            "full_name": NAME,
            "email_address": EMAIL,
            "phone_number": PHONE,
            "government_id": NIK,
        },
        "occupational_evidence": [{
            "claimed_skill": "Python",
            "description": f"Built a Python API. Contact {EMAIL} or {PHONE}.",
            "provenance": "okb-skill-S01",
            "source": {"url": KB_URL},
        }],
    })

    result = client.complete_json(
        system=f"Evaluate a Data Analyst candidate {EMAIL}",
        user=user,
        max_tokens=1200,
    )

    assert result == {"ok": True}
    assert sdk.models.generate_content.call_count == 1
    submitted = _submitted_text(sdk)
    for sensitive in (NAME, EMAIL, PHONE, NIK):
        assert sensitive not in submitted
    assert "[REDACTED_IDENTIFIER]" in submitted
    assert "[REDACTED_EMAIL]" in submitted
    assert "[REDACTED_PHONE]" in submitted
    assert "[REDACTED_GOVERNMENT_ID]" in submitted
    for preserved in ("Python", "Data Analyst", "okb-skill-S01", KB_URL):
        assert preserved in submitted


def test_provider_boundary_handles_private_and_personal_urls():
    client, sdk = _mocked_client()
    user = (
        "Portfolio: https://www.linkedin.com/in/sinta-contoh\n"
        f"Private dashboard: http://localhost:5433/cv?token={PRIVATE_TOKEN}\n"
        f"Public KB reference: {KB_URL}\n"
    )

    client.complete_json(system="Review evidence", user=user)

    submitted = _submitted_text(sdk)
    assert "[REDACTED_URL]" in submitted
    for sensitive in ("linkedin.com/in/sinta-contoh", "localhost:5433", PRIVATE_TOKEN):
        assert sensitive not in submitted
    assert KB_URL in submitted


def test_retry_submissions_receive_the_same_boundary_protection():
    client, sdk = _mocked_client()
    sdk.models.generate_content.side_effect = [
        TimeoutError("transient provider timeout"),
        SimpleNamespace(text='{"ok": true}'),
    ]
    paced = PacedRetryLLMClient(
        client,
        minimum_interval_seconds=0,
        max_retries=1,
        backoff_base_seconds=0,
        sleep=lambda _delay: None,
    )

    assert paced.complete_json(system="Review", user=f"Email: {EMAIL}") == {"ok": True}
    assert sdk.models.generate_content.call_count == 2
    for call in sdk.models.generate_content.call_args_list:
        submitted = "\n".join([
            str(call.kwargs.get("contents")),
            str(getattr(call.kwargs.get("config"), "system_instruction", None)),
        ])
        assert EMAIL not in submitted
        assert "[REDACTED_EMAIL]" in submitted


def test_evidence_assessment_uses_the_protected_provider_path():
    client, sdk = _mocked_client(
        '{"decision": "PASS", "reason": "Activity demonstrates Python.", "skill_id": "S01"}'
    )
    candidate = {
        "skill_id": "S01",
        "source_type": "work_experience",
        "evidence_text": f"Built a Python API. Contact {EMAIL} or {PHONE}.",
    }
    source_record = {
        "description": f"Backend engineer; portfolio at http://localhost/cv?email={EMAIL}",
    }

    decision, reason = _semantic_assess(client, candidate, "Python", source_record)

    assert decision == "PASS"
    assert reason == "Activity demonstrates Python."
    assert sdk.models.generate_content.call_count == 1
    submitted = _submitted_text(sdk)
    for sensitive in (EMAIL, PHONE, "localhost/cv"):
        assert sensitive not in submitted
    assert "[REDACTED_EMAIL]" in submitted
    assert "[REDACTED_URL]" in submitted
    assert "Python" in submitted
    assert "Built a Python API" in submitted


def test_f_semantic_verification_uses_the_protected_provider_path():
    from tests.test_verification_agent_unit import make_outputs, run_agent

    client, sdk = _mocked_client('{"unsupported_claims": []}')
    recommendations, gap, roadmap, _ = make_outputs()
    flagged = recommendations[0].model_copy(
        update={
            "reasoning": f"Built a Python API; contact {EMAIL} or {PHONE}.",
            "reasoning_source": "llm",
        }
    )

    result = run_agent(
        [flagged, *recommendations[1:]], gap, roadmap, llm=client,
    )

    assert result.status in {"PASS", "REVISE", "FAIL"}
    assert sdk.models.generate_content.call_count == 1
    submitted = _submitted_text(sdk)
    for sensitive in (EMAIL, PHONE):
        assert sensitive not in submitted
    assert "[REDACTED_EMAIL]" in submitted
    assert "[REDACTED_PHONE]" in submitted
    assert any(
        check.check == "semantic.occupational_claims"
        for check in result.checks
    )
    assert "Python" in submitted or "Backend Engineer" in submitted


def test_provider_error_does_not_echo_submitted_content():
    class ProviderError(Exception):
        code = 503

    client, _ = _mocked_client()
    client.client.models.generate_content.side_effect = ProviderError(
        f"provider rejected payload containing {EMAIL} and {NIK}"
    )

    with pytest.raises(ProviderError) as exc_info:
        client.complete_json(system="Review", user=f"Contact {EMAIL}")

    message = str(exc_info.value)
    assert "submitted content omitted" in message
    for sensitive in (EMAIL, NIK):
        assert sensitive not in message
    assert exc_info.value.code == 503
