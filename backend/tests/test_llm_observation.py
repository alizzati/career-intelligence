"""Offline tests for provider-attempt observation and provenance correlation."""
from __future__ import annotations

import json
import threading
from types import SimpleNamespace
from unittest import mock

import pytest

from app.agents.llm_client import GeminiClient
from app.agents.llm_observation import (
    BUNDLE_INPUT_STAGE,
    WORKFLOW_STAGE,
    current_provider_context,
    next_provider_attempt,
    provider_call_scope,
)
from app.evaluation.batch_runner import PacedRetryLLMClient
from app.evaluation.runner import LLMCallProvenance


class RecordingObserver:
    def __init__(self):
        self.attempts = []
        self.payloads = []
        self.error = None

    def observe_attempt(self, attempt, submitted_payload):
        if self.error is not None:
            raise self.error
        self.attempts.append(attempt)
        self.payloads.append(dict(submitted_payload))


def _gemini(response='{"ok": true}', error=None):
    sdk = mock.Mock()
    if error is not None:
        sdk.models.generate_content.side_effect = error
    else:
        sdk.models.generate_content.return_value = SimpleNamespace(text=response)
    with mock.patch("app.agents.llm_client.genai.Client", return_value=sdk):
        client = GeminiClient(api_key="synthetic-test-key")
    return client, sdk


def test_provider_scope_shares_logical_id_across_retries():
    with provider_call_scope(
        run_id="run-1", case_id="12", configuration_id="B3", stage=WORKFLOW_STAGE
    ) as context:
        first = next_provider_attempt(model="fake-model")
        second = next_provider_attempt(model="fake-model")
        third = next_provider_attempt(model="fake-model")

    assert first.logical_call_id == second.logical_call_id == third.logical_call_id == context.logical_call_id
    assert [first.attempt_index, second.attempt_index, third.attempt_index] == [1, 2, 3]
    assert current_provider_context() is None


def test_unscoped_attempt_is_flagged_for_fail_closed_evaluation():
    attempt = next_provider_attempt(model="fake-model")
    assert attempt.logical_call_id == ""
    assert attempt.stage == "unscoped"
    assert attempt.attempt_index == 1


def test_nested_provider_scope_is_rejected():
    with provider_call_scope(
        run_id="run-1", case_id="12", configuration_id="B3", stage=WORKFLOW_STAGE
    ):
        with pytest.raises(RuntimeError, match="nested provider call scopes"):
            with provider_call_scope(
                run_id="run-1", case_id="12", configuration_id="F", stage=WORKFLOW_STAGE
            ):
                pass


def test_gemini_observer_sees_every_retry_before_sdk_submission():
    client, sdk = _gemini(error=[TimeoutError("transient"), None])
    sdk.models.generate_content.side_effect = [
        TimeoutError("transient"),
        SimpleNamespace(text='{"ok": true}'),
    ]
    observer = RecordingObserver()
    client.set_attempt_observer(observer)
    paced = PacedRetryLLMClient(
        client, minimum_interval_seconds=0, max_retries=2,
        sleep=lambda _: None,
    )

    with provider_call_scope(
        run_id="run-1", case_id="12", configuration_id="B3", stage=WORKFLOW_STAGE
    ) as context:
        result = paced.complete_json("system", "synthetic CV")

    assert result == {"ok": True}
    assert sdk.models.generate_content.call_count == 2
    assert paced.last_call_retry_count == 1
    assert [item.attempt_index for item in observer.attempts] == [1, 2]
    assert all(item.logical_call_id == context.logical_call_id for item in observer.attempts)
    assert all(item.configuration_id == "B3" for item in observer.attempts)
    assert "synthetic CV" in observer.payloads[0]["user"]


def test_bundle_builder_provenance_records_shared_input_stage_and_correlation():
    client, _ = _gemini()
    observer = RecordingObserver()
    client.set_attempt_observer(observer)
    paced = PacedRetryLLMClient(client, minimum_interval_seconds=0, max_retries=0)
    recorder = LLMCallProvenance(
        "cv-8db1b7206dab", "run-1", "SHARED_INPUT", stage=BUNDLE_INPUT_STAGE
    )

    recorder.wrap(paced).complete_json("extract", "synthetic CV")

    row = recorder.snapshot()[0]
    assert row["configuration_id"] == "SHARED_INPUT"
    assert row["stage"] == BUNDLE_INPUT_STAGE
    assert row["logical_call_id"]
    assert observer.attempts[0].logical_call_id == row["logical_call_id"]
    assert observer.attempts[0].stage == BUNDLE_INPUT_STAGE


def test_missing_observer_installation_produces_no_observation():
    client, sdk = _gemini()
    observer = RecordingObserver()
    client.set_attempt_observer(None)

    with provider_call_scope(
        run_id="run-1", case_id="12", configuration_id="B3", stage=WORKFLOW_STAGE
    ):
        client.complete_json("system", "synthetic CV")

    assert sdk.models.generate_content.call_count == 1
    assert observer.attempts == []


def test_alternate_client_path_without_observer_is_unobserved():
    primary, _ = _gemini()
    installed = RecordingObserver()
    primary.set_attempt_observer(installed)
    alternate, alternate_sdk = _gemini()

    with provider_call_scope(
        run_id="run-1", case_id="12", configuration_id="B3", stage=WORKFLOW_STAGE
    ):
        alternate.complete_json("system", "synthetic CV")

    assert alternate_sdk.models.generate_content.call_count == 1
    assert installed.attempts == []
    assert installed.payloads == []


def test_observer_failure_prevents_sdk_submission():
    client, sdk = _gemini()
    observer = RecordingObserver()
    observer.error = RuntimeError("observer failed")
    client.set_attempt_observer(observer)

    with provider_call_scope(
        run_id="run-1", case_id="12", configuration_id="B3", stage=WORKFLOW_STAGE
    ):
        with pytest.raises(RuntimeError, match="observer failed"):
            client.complete_json("system", "synthetic CV")

    assert sdk.models.generate_content.call_count == 0


def test_observer_replacement_during_one_logical_call_switches_observation_owner():
    client, sdk = _gemini()
    initial = RecordingObserver()
    replacement = RecordingObserver()
    client.set_attempt_observer(initial)

    with provider_call_scope(
        run_id="run-1", case_id="12", configuration_id="F", stage=WORKFLOW_STAGE
    ) as context:
        client.complete_json("system", "first submission")
        client.set_attempt_observer(replacement)
        client.complete_json("system", "second submission")

    assert sdk.models.generate_content.call_count == 2
    assert [item.attempt_index for item in initial.attempts] == [1]
    assert [item.attempt_index for item in replacement.attempts] == [2]
    assert initial.attempts[0].logical_call_id == context.logical_call_id
    assert replacement.attempts[0].logical_call_id == context.logical_call_id
    assert "second submission" not in json.dumps(initial.payloads)
    assert "second submission" in json.dumps(replacement.payloads)


def test_concurrent_provider_scopes_keep_distinct_logical_identity():
    barrier = threading.Barrier(2)
    outcomes: dict[str, tuple] = {}
    errors: list[BaseException] = []

    def observe(configuration_id: str) -> None:
        try:
            with provider_call_scope(
                run_id=f"run-{configuration_id}",
                case_id="12",
                configuration_id=configuration_id,
                stage=WORKFLOW_STAGE,
            ) as context:
                barrier.wait(timeout=5)
                first = next_provider_attempt(model="fake-model")
                barrier.wait(timeout=5)
                second = next_provider_attempt(model="fake-model")
            outcomes[configuration_id] = (context.logical_call_id, first, second)
        except BaseException as exc:  # pragma: no cover - surfaced below
            errors.append(exc)

    threads = [
        threading.Thread(target=observe, args=(configuration_id,))
        for configuration_id in ("B3", "F")
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert errors == []
    assert set(outcomes) == {"B3", "F"}
    b3_id, b3_first, b3_second = outcomes["B3"]
    f_id, f_first, f_second = outcomes["F"]
    assert b3_id != f_id
    for logical_id, first, second, configuration_id in (
        (b3_id, b3_first, b3_second, "B3"),
        (f_id, f_first, f_second, "F"),
    ):
        assert first.logical_call_id == second.logical_call_id == logical_id
        assert [first.attempt_index, second.attempt_index] == [1, 2]
        assert first.configuration_id == second.configuration_id == configuration_id
        assert first.run_id == second.run_id == f"run-{configuration_id}"
