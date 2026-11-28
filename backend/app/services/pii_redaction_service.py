"""Best-effort PII detection and redaction for profile text and provider payloads.

This deterministic service targets common CV contact details, Indonesian
identifiers, and private/personal URLs. It is not a complete DLP system;
callers must not treat a clean result as proof that text contains no personal
data. Provider-boundary sanitization is deliberately conservative: it preserves
occupational evidence, technical skills, provenance identifiers, and ordinary
employer or institution context unless a supported sensitive pattern matches.
"""
from collections.abc import Mapping
from dataclasses import dataclass
import json
import re
from typing import Any


_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "name",
        re.compile(
            r"\b(?:full\s+name|name)\s*[:#-]\s*[^\r\n;|]+",
            re.IGNORECASE,
        ),
    ),
    (
        "government_id",
        re.compile(
            r"\b(?:NIK|KTP)\s*[:#-]?\s*\d[\d -]{8,20}\d"
            r"|\bNPWP\s*[:#-]?\s*\d[\d. -]{8,20}\d"
            r"|\bpassport(?:\s*(?:no|number))?\s*[:#-]?\s*[A-Z0-9]{6,12}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "email",
        re.compile(
            r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w.-])",
            re.IGNORECASE,
        ),
    ),
    (
        "phone",
        re.compile(r"(?<!\w)(?:\+\d[\d(). \t-]{7,}\d|0[\d(). \t-]{8,}\d)(?!\w)"),
    ),
    (
        "address",
        re.compile(
            r"\b(?:home\s+address|address|alamat|domisili|residence)\s*[:#-]\s*"
            r"[^\r\n;|]+",
            re.IGNORECASE,
        ),
    ),
    (
        "address",
        re.compile(
            r"\b(?:Jalan|Jl\.?)\s+[^\r\n;|]{4,}",
            re.IGNORECASE,
        ),
    ),
    (
        "government_id",
        re.compile(r"(?<!\d)\d{16}(?!\d)"),
    ),
)

_REDACTION_TOKENS = {
    "name": "[REDACTED_NAME]",
    "government_id": "[REDACTED_GOVERNMENT_ID]",
    "email": "[REDACTED_EMAIL]",
    "phone": "[REDACTED_PHONE]",
    "address": "[REDACTED_ADDRESS]",
    "url": "[REDACTED_URL]",
    "identifier": "[REDACTED_IDENTIFIER]",
}

_URL_PATTERN = re.compile(r"\b(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
_LABELED_PERSONAL_URL_PATTERN = re.compile(
    r"\b(?:linkedin|portfolio|personal\s+(?:website|site)|cv|resume)\s*[:#-]\s*"
    r"(?:https?://|www\.)\S+",
    re.IGNORECASE,
)

# Only query/fragment keys that can carry contact details or credentials cause
# a whole-URL redaction. Ordinary occupational URLs (documentation, KB records,
# repositories, certification verification pages) are preserved.
_SENSITIVE_URL_QUERY_KEYS = frozenset({
    "email", "e_mail", "mail", "phone", "tel", "mobile", "whatsapp",
    "name", "full_name", "fullname", "nama", "nama_lengkap", "contact_name",
    "address", "home_address", "alamat", "nik", "ktp", "npwp", "passport",
    "government_id", "identity_number", "token", "api_key", "key", "secret",
    "password", "passwd", "credential", "auth", "authorization", "session",
    "sess", "cv", "resume",
})
_PRIVATE_URL_PATH_MARKERS = ("/cv/", "/resume/", "/portfolio/", "/curriculum-vitae")
_PRIVATE_URL_SUFFIXES = (".local", ".internal", ".test", ".invalid", ".example")
_PRIVATE_IPV4_PREFIXES = ("127.", "10.", "192.168.")

# Keys that identify a person rather than a skill, career, employer, or source
# record. ``name`` is intentionally absent: it is widely used for canonical
# skills, careers, institutions, and certifications.
_DIRECT_IDENTIFIER_KEYS = frozenset({
    "full_name", "fullname", "candidate_name", "applicant_name", "person_name",
    "contact_name", "user_name", "email", "e_mail", "email_address", "mail",
    "phone", "phone_number", "mobile", "mobile_number", "mobile_phone",
    "whatsapp", "telephone", "address", "home_address", "residential_address",
    "current_address", "nik", "ktp", "npwp", "passport", "passport_number",
    "government_id", "identity_number", "id_number", "date_of_birth",
    "birth_date", "place_of_birth", "personal_url", "profile_url",
    "linkedin_url", "portfolio_url", "personal_website", "cv_url",
    "resume_url", "photo_url",
})


@dataclass(frozen=True)
class RedactionResult:
    """Redacted content and non-sensitive detection metadata."""

    redacted_text: str
    detected_types: tuple[str, ...]
    replacement_count: int


def redact_pii(text: str) -> RedactionResult:
    """Redact recognizable PII without retaining or returning matched values."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    redacted = text
    detected_types: list[str] = []
    replacement_count = 0

    for entity_type, pattern in _PATTERNS:
        def replace_match(match: re.Match[str]) -> str:
            if entity_type == "phone":
                digits = sum(char.isdigit() for char in match.group())
                if digits < 10:
                    return match.group()
            return _REDACTION_TOKENS[entity_type]

        redacted, replacements = pattern.subn(replace_match, redacted)
        if replacements:
            replacement_count += replacements
            if entity_type not in detected_types:
                detected_types.append(entity_type)

    return RedactionResult(
        redacted_text=redacted,
        detected_types=tuple(detected_types),
        replacement_count=replacement_count,
    )


def redact_structured_value(value: Any) -> Any:
    """Recursively redact string values returned by an extraction model."""
    if isinstance(value, str):
        return redact_pii(value).redacted_text
    if isinstance(value, Mapping):
        return {
            redact_pii(key).redacted_text if isinstance(key, str) else key:
            redact_structured_value(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_structured_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_structured_value(item) for item in value)
    return value


def _normalized_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", key.casefold()).strip("_")


def _is_private_or_personal_url(url: str) -> bool:
    """Identify URLs that expose a person, a private host, or a credential.

    Public occupational URLs are intentionally preserved. The check is pattern
    based and best-effort, not a complete URL classifier.
    """
    lowered = url.casefold()
    authority = re.split(r"[/?#]", re.split(r"://", lowered, maxsplit=1)[-1], maxsplit=1)[0]
    if "@" in authority:  # user:password@host or user@host
        return True
    hostname = authority.rsplit(":", 1)[0] if authority.count(":") == 1 else authority
    hostname = hostname.strip("[]")
    if (
        hostname in {"localhost", "::1"}
        or hostname.startswith(_PRIVATE_IPV4_PREFIXES)
        or re.match(r"^172\.(1[6-9]|2\d|3[01])\.", hostname) is not None
        or hostname.endswith(_PRIVATE_URL_SUFFIXES)
    ):
        return True

    query = lowered.partition("?")[2].partition("#")[0]
    fragment = lowered.partition("#")[2]
    for part in (query, fragment):
        for item in re.split(r"[&;]", part):
            key = _normalized_key(item.split("=", 1)[0])
            if key in _SENSITIVE_URL_QUERY_KEYS:
                return True

    path = lowered.partition("?")[0].partition("#")[0]
    return any(marker in path for marker in _PRIVATE_URL_PATH_MARKERS)


def redact_provider_text(text: str) -> RedactionResult:
    """Sanitize free-form text immediately before a provider submission.

    Supported patterns are the existing CV contact/identifier patterns plus
    private/personal URLs. This is not a guarantee that every possible
    identifier has been removed.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    base = redact_pii(text)
    redacted = base.redacted_text
    detected = list(base.detected_types)
    replacements = base.replacement_count

    def replace_labeled_url(match: re.Match[str]) -> str:
        nonlocal replacements
        replacements += 1
        if "url" not in detected:
            detected.append("url")
        return _REDACTION_TOKENS["url"]

    redacted, labeled_urls = _LABELED_PERSONAL_URL_PATTERN.subn(replace_labeled_url, redacted)
    replacements += labeled_urls

    def replace_url(match: re.Match[str]) -> str:
        nonlocal replacements
        url = match.group(0)
        if not _is_private_or_personal_url(url):
            return url
        replacements += 1
        if "url" not in detected:
            detected.append("url")
        return _REDACTION_TOKENS["url"]

    redacted, urls = _URL_PATTERN.subn(replace_url, redacted)
    replacements += urls

    return RedactionResult(
        redacted_text=redacted,
        detected_types=tuple(detected),
        replacement_count=replacements,
    )


def _try_parse_json_string(text: str) -> dict | list | None:
    stripped = text.strip()
    if not stripped or stripped[0] not in "{[":
        return None
    try:
        parsed = json.loads(stripped)
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, (dict, list)) else None


def redact_provider_value(value: Any, *, key: str | None = None,
                          _depth: int = 0) -> Any:
    """Recursively sanitize a structured provider payload.

    Keys themselves are preserved so deterministic metadata and provenance stay
    readable; only string values are changed. A direct-identifier key whose
    value has no recognizable pattern is replaced conservatively.
    """
    if isinstance(value, str):
        if _depth < 4:
            parsed = _try_parse_json_string(value)
            if parsed is not None:
                safe_parsed = redact_provider_value(parsed, _depth=_depth + 1)
                return json.dumps(safe_parsed, ensure_ascii=False, separators=(",", ":"))
        safe_text = redact_provider_text(value).redacted_text
        if key is not None and _normalized_key(key) in _DIRECT_IDENTIFIER_KEYS:
            if not safe_text.strip():
                return safe_text
            if "[REDACTED_" in safe_text:
                return safe_text
            return _REDACTION_TOKENS["identifier"]
        return safe_text
    if isinstance(value, Mapping):
        sanitized: dict[Any, Any] = {}
        for item_key, item_value in value.items():
            safe_key = (
                redact_provider_text(item_key).redacted_text
                if isinstance(item_key, str) else item_key
            )
            sanitized[safe_key] = redact_provider_value(
                item_value,
                key=safe_key if isinstance(safe_key, str) else None,
                _depth=_depth + 1,
            )
        return sanitized
    if isinstance(value, list):
        return [redact_provider_value(item, _depth=_depth + 1) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_provider_value(item, _depth=_depth + 1) for item in value)
    return value


def sanitize_provider_payload(payload: Any) -> Any:
    """Sanitize the complete object that is about to be sent to a provider."""
    return redact_provider_value(payload)
