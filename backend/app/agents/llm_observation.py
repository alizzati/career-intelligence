"""Correlation primitives for provider-bound LLM attempts.

This module does not retain prompts or provider output. It only carries the
minimum identifiers needed to correlate one provider attempt with the
provenance row of the logical call that requested it.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Iterator
from uuid import uuid4

WORKFLOW_STAGE = "workflow"
BUNDLE_INPUT_STAGE = "bundle_builder"
UNSCOPED_STAGE = "unscoped"


class LLMBlockedError(RuntimeError):
    """Raised when a configuration forbids all LLM provider submissions."""


_no_llm_configuration: ContextVar[str | None] = ContextVar(
    "career_intelligence_no_llm_configuration", default=None
)


@contextmanager
def forbid_llm(configuration_id: str):
    """Fail closed if any LLM client is invoked inside this context."""
    token = _no_llm_configuration.set(configuration_id)
    try:
        yield
    finally:
        _no_llm_configuration.reset(token)


def assert_llm_allowed() -> None:
    """Reject provider submissions from configurations that forbid LLM use."""
    configuration_id = _no_llm_configuration.get()
    if configuration_id is not None:
        raise LLMBlockedError(
            f"configuration {configuration_id} forbids direct and indirect LLM calls"
        )


@dataclass
class ProviderCallContext:
    """Mutable context for one logical provider call and all of its retries."""

    logical_call_id: str
    run_id: str | None
    case_id: str | None
    configuration_id: str | None
    stage: str
    _attempt_counter: list[int]

    @property
    def attempt_index(self) -> int:
        return self._attempt_counter[0]


@dataclass(frozen=True)
class ProviderAttempt:
    """Immutable snapshot of one actual provider submission."""

    logical_call_id: str
    run_id: str | None
    case_id: str | None
    configuration_id: str | None
    stage: str
    attempt_index: int
    model: str | None = None


_provider_call_context: ContextVar[ProviderCallContext | None] = ContextVar(
    "career_intelligence_provider_call_context", default=None
)


def current_provider_context() -> ProviderCallContext | None:
    return _provider_call_context.get()


@contextmanager
def provider_call_scope(
    *,
    run_id: str,
    case_id: str,
    configuration_id: str,
    stage: str,
    logical_call_id: str | None = None,
) -> Iterator[ProviderCallContext]:
    """Bind one logical provider call; retries share its correlation identity."""
    if _provider_call_context.get() is not None:
        raise RuntimeError("nested provider call scopes are not allowed")
    context = ProviderCallContext(
        logical_call_id=logical_call_id or uuid4().hex,
        run_id=run_id,
        case_id=case_id,
        configuration_id=configuration_id,
        stage=stage,
        _attempt_counter=[0],
    )
    token = _provider_call_context.set(context)
    try:
        yield context
    finally:
        _provider_call_context.reset(token)


def next_provider_attempt(*, model: str | None = None) -> ProviderAttempt:
    """Advance the attempt counter immediately before an SDK submission."""
    context = _provider_call_context.get()
    if context is None:
        return ProviderAttempt(
            logical_call_id="",
            run_id=None,
            case_id=None,
            configuration_id=None,
            stage=UNSCOPED_STAGE,
            attempt_index=1,
            model=model,
        )
    context._attempt_counter[0] += 1
    return ProviderAttempt(
        logical_call_id=context.logical_call_id,
        run_id=context.run_id,
        case_id=context.case_id,
        configuration_id=context.configuration_id,
        stage=context.stage,
        attempt_index=context.attempt_index,
        model=model,
    )


class ProviderAttemptObserver:
    """Interface for fail-closed observers installed at the SDK boundary."""

    def observe_attempt(
        self, attempt: ProviderAttempt, submitted_payload: dict[str, Any]
    ) -> None:
        raise NotImplementedError
