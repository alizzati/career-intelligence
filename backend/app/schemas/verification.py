"""Structured findings produced by the Step 12 verification agent."""
from typing import Literal

from pydantic import BaseModel


VerificationStatus = Literal["PASS", "FAIL", "REVISE"]


class VerificationCheck(BaseModel):
    check: str
    status: VerificationStatus
    reason: str
    source_ids: list[str] = []


class UnsupportedClaim(BaseModel):
    component: str
    claim: str
    source_ids: list[str] = []


class VerificationResult(BaseModel):
    status: VerificationStatus
    checks: list[VerificationCheck]
    unsupported_claims: list[UnsupportedClaim] = []
    required_revision: list[str] = []
    llm_error: str | None = None
    semantic_review_retry_count: int = 0
    semantic_review_failure_type: str | None = None
    # Explicit lifecycle state. Defaults preserve legacy/offline fixtures; the
    # real VerificationAgent always sets these from the semantic-review outcome.
    semantic_review_required: bool = False
    semantic_review_completed: bool = True
    semantic_review_status: Literal["NOT_REQUIRED", "COMPLETED", "UNAVAILABLE"] = "COMPLETED"
