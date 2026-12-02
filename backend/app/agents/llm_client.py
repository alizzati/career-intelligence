import json
import os
from pathlib import Path
from typing import Protocol

from dotenv import load_dotenv
from google import genai
from google.genai import types

from app.agents.llm_errors import (
    LLMInvalidResponseError,
    LLMQuotaExceededError,
    retry_after_seconds,
)
from app.agents.llm_observation import (
    ProviderAttemptObserver,
    assert_llm_allowed,
    next_provider_attempt,
)
from app.services.pii_redaction_service import sanitize_provider_payload


def _omit_submitted_content_from_error(exc: Exception) -> None:
    """Prevent a provider exception from echoing the submitted payload.

    The exception type and ``code`` attribute are preserved so existing retry
    classification still works; only free-form provider text is discarded.
    """
    if exc.args:
        try:
            exc.args = ("Gemini provider request failed; submitted content omitted.",)
        except Exception:
            pass


class LLMClient(Protocol):
    def complete_json(
        self, system: str, user: str, max_tokens: int = 2000
    ) -> dict:
        """Return a parsed JSON object from the model's response."""
        ...


class GeminiClient:
    """Gemini implementation of the project's JSON LLM interface."""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
    ):
        load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
        self.model = (
            model
            or os.environ.get("CAREER_LLM_MODEL")
            or "gemini-3.8-flash"
        )
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        # Optional controlled-run observer. It is invoked at the real SDK
        # boundary, after sanitization and before submission, on every retry.
        self.attempt_observer: ProviderAttemptObserver | None = None

        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. "
                "Configure it in the environment before calling Gemini."
            )

        self.client = genai.Client(api_key=self.api_key)

    def set_attempt_observer(self, observer: ProviderAttemptObserver | None) -> None:
        """Install or remove the provider-attempt observer for controlled runs."""
        self.attempt_observer = observer

    def complete_json(
        self, system: str, user: str, max_tokens: int = 2000
    ) -> dict:
        # Central boundary: every provider submission (normal calls, retries,
        # evidence assessment, and semantic verification) is rejected for
        # no-LLM configurations and sanitized immediately before the SDK
        # request is constructed.
        assert_llm_allowed()
        safe_payload = sanitize_provider_payload({"system": system, "user": user})
        safe_system = safe_payload.get("system")
        safe_user = safe_payload.get("user")

        # Observation is part of the submission boundary: observer failure
        # aborts the call before the SDK request and is never swallowed.
        if self.attempt_observer is not None:
            attempt = next_provider_attempt(model=self.model)
            self.attempt_observer.observe_attempt(
                attempt,
                {"system": safe_system, "user": safe_user, "max_tokens": max_tokens},
            )

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=safe_user,
                config=types.GenerateContentConfig(
                    system_instruction=safe_system,
                    response_mime_type="application/json",
                    max_output_tokens=max_tokens,
                ),
            )
        except Exception as exc:
            if getattr(exc, "code", None) == 429:
                raise LLMQuotaExceededError(retry_after_seconds(exc)) from None
            _omit_submitted_content_from_error(exc)
            raise

        raw = (response.text or "").strip()
        if not raw:
            raise LLMInvalidResponseError()

        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            raise LLMInvalidResponseError() from None
        if not isinstance(result, dict):
            raise LLMInvalidResponseError()

        # Defense in depth: a model echo of submitted details is also sanitized.
        return sanitize_provider_payload(result)
