"""Deterministic-only CV profile extraction for the B3 ablation configuration.

This module has no LLM client, no LLM prompts, and no provider boundary. It
recognizes only names that already exist in the Occupational Knowledge Base
skill catalog and conservative aliases derived directly from those names. Any
other skill-section entry is retained as an unmatched mention; it is never
assigned an invented canonical identifier.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.agents.profile_agent import SkillNormalizationReport
from app.agents.skill_gap_grounding import _tech_aliases, _word_re
from app.agents.skill_normalizer import NormalizationResult, _norm, normalize_skill
from app.inspection.recorder import sha256_text
from app.services import retrieval_service as rs
from app.services import user_service as us

DETERMINISTIC_PROFILE_METHOD = "deterministic_cv_profile/1.0"

_SKILL_SECTION = re.compile(
    r"(?im)^\s*(?:technical\s+|core\s+)?skills?\b"
    r"(?:\s*(?:&|and)\s*(?:tools|technologies|competencies|expertise))?\s*[:—-]?\s*$"
)
_OTHER_SECTION = re.compile(
    r"(?im)^\s*(?:summary|profile|experience|work\s+experience|employment|education|"
    r"projects?|certifications?|awards?|languages?|interests?)\s*[:—-]?\s*$"
)
_ENTRY_SPLIT = re.compile(r"[,;|•·\n\r]+")
_URL_OR_CONTACT = re.compile(r"(?:https?://|www\.|\S+@\S+|\b\d{4}[-/]\d{1,2}\b)")


@dataclass
class DeterministicProfileResult:
    """Outcome of B3's deterministic extraction and claim persistence."""

    user_id: int
    skills_persisted: int = 0
    normalizations: list[SkillNormalizationReport] = field(default_factory=list)
    matched_mentions: list[dict[str, Any]] = field(default_factory=list)
    unmatched_mentions: list[dict[str, Any]] = field(default_factory=list)
    normalization_coverage: dict[str, Any] = field(default_factory=dict)
    extraction_fingerprint: str = ""

    def extraction_provenance(self) -> dict[str, Any]:
        """Return privacy-preserving provenance for the runner/workflow state."""
        return {
            "method": DETERMINISTIC_PROFILE_METHOD,
            "extraction_fingerprint": self.extraction_fingerprint,
            "matched_mentions": [
                {
                    "skill_id": item["skill_id"],
                    "canonical_name": item["canonical_name"],
                    "method": item["method"],
                    "mention_sha256": item["mention_sha256"],
                }
                for item in self.matched_mentions
            ],
            "unmatched_mentions": [
                {
                    "text": item["text"],
                    "mention_sha256": item["mention_sha256"],
                }
                for item in self.unmatched_mentions
            ],
            "normalization_coverage": dict(self.normalization_coverage),
            "llm_used": False,
        }


class DeterministicProfileAgent:
    """Persist canonical skill claims found by deterministic catalog matching."""

    def __init__(self, retrieval=None):
        self.retrieval = retrieval if retrieval is not None else rs

    def _catalog(self) -> list[dict[str, Any]]:
        return [skill.model_dump() for skill in self.retrieval.get_all_skills()]

    @staticmethod
    def _matched_mentions(cv_text: str, catalog: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Find explicit KB names and names derived from KB names in the CV."""
        matches: list[dict[str, Any]] = []
        for skill in catalog:
            skill_id = str(skill.get("skill_id") or "").strip()
            canonical_name = str(skill.get("canonical_name") or "").strip()
            if not skill_id or not canonical_name:
                continue
            aliases = []
            for alias in _tech_aliases(canonical_name):
                if alias.strip() and alias not in aliases:
                    aliases.append(alias)
            # Prefer the full name, then the longest derived alias, so a short
            # acronym cannot shadow a fuller explicit KB name.
            aliases.sort(key=lambda value: (value != canonical_name, -len(value), value))
            for alias in aliases:
                match = _word_re(alias, ignore_case=True).search(cv_text)
                if match is None:
                    continue
                exact = alias == canonical_name
                matches.append({
                    "skill_id": skill_id,
                    "canonical_name": canonical_name,
                    "matched_text": match.group(0),
                    "mention_sha256": sha256_text(match.group(0)),
                    "method": (
                        DETERMINISTIC_PROFILE_METHOD + ":catalog_name"
                        if exact else DETERMINISTIC_PROFILE_METHOD + ":derived_alias"
                    ),
                    "exact_match": exact,
                })
                break
        return matches

    @staticmethod
    def _skill_section_entries(cv_text: str) -> list[str]:
        lines = cv_text.splitlines()
        entries: list[str] = []
        in_section = False
        for line in lines:
            if _SKILL_SECTION.search(line):
                in_section = True
                continue
            if not in_section:
                continue
            if _OTHER_SECTION.search(line):
                break
            for raw in _ENTRY_SPLIT.split(line):
                entry = raw.strip().lstrip("-*–—").strip()
                if not entry:
                    continue
                if len(entry) > 80 or len(entry.split()) > 6 or _URL_OR_CONTACT.search(entry):
                    continue
                entries.append(entry)
        return entries

    @classmethod
    def extract(
        cls, cv_text: str, catalog: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Return deterministic catalog matches and unmatched skill-section mentions."""
        matches = cls._matched_mentions(cv_text, catalog)
        seen_ids = {item["skill_id"] for item in matches}
        unmatched: list[dict[str, Any]] = []
        seen_unmatched: set[str] = set()

        for entry in cls._skill_section_entries(cv_text):
            normalized = normalize_skill(entry, catalog)
            if normalized.skill_id is not None:
                if normalized.skill_id in seen_ids:
                    continue
                seen_ids.add(normalized.skill_id)
                canonical_name = normalized.normalized_name or entry
                matches.append({
                    "skill_id": normalized.skill_id,
                    "canonical_name": canonical_name,
                    "matched_text": entry,
                    "mention_sha256": sha256_text(entry),
                    "method": DETERMINISTIC_PROFILE_METHOD + ":" + normalized.method,
                    "exact_match": normalized.exact_match,
                })
                continue
            key = _norm(entry)
            if not key or key in seen_unmatched:
                continue
            seen_unmatched.add(key)
            unmatched.append({
                "text": entry[:120],
                "mention_sha256": sha256_text(entry),
                "method": normalized.method,
            })
        return matches, unmatched

    def run(self, user_id: int, redacted_cv_text: str) -> DeterministicProfileResult:
        """Extract, normalize, and persist canonical claims without any LLM."""
        catalog = self._catalog()
        matches, unmatched = self.extract(redacted_cv_text, catalog)
        result = DeterministicProfileResult(user_id=user_id)

        for item in matches:
            normalization = NormalizationResult(
                skill_id=item["skill_id"],
                normalized_name=item["canonical_name"],
                method=item["method"],
                score=None,
                outcome="matched",
                exact_match=bool(item["exact_match"]),
            )
            result.normalizations.append(
                SkillNormalizationReport(
                    claimed_skill=item["canonical_name"],
                    result=normalization,
                    mention_id=item["mention_sha256"][:16],
                )
            )
            # A deterministic mention is a claim. No evidence candidate is
            # created, so evidence_status remains 'none' and the existing
            # deterministic skill-gap categories remain authoritative.
            us.add_user_skill(
                user_id=user_id,
                claimed_skill=item["canonical_name"],
                skill_id=item["skill_id"],
                normalized_skill=item["canonical_name"],
                proficiency=None,
            )
            result.skills_persisted += 1

        result.matched_mentions = matches
        result.unmatched_mentions = unmatched
        mention_count = len(matches) + len(unmatched)
        methods: dict[str, int] = {}
        for item in matches:
            methods[item["method"]] = methods.get(item["method"], 0) + 1
        result.normalization_coverage = {
            "mention_count": mention_count,
            "matched_count": len(matches),
            "unmatched_count": len(unmatched),
            "match_rate": round(len(matches) / mention_count, 4) if mention_count else None,
            "methods": dict(sorted(methods.items())),
        }
        fingerprint_payload = {
            "method": DETERMINISTIC_PROFILE_METHOD,
            "cv_sha256": sha256_text(redacted_cv_text),
            "catalog_ids": sorted(
                str(skill.get("skill_id") or "") for skill in catalog if skill.get("skill_id")
            ),
            "matched_skill_ids": sorted(item["skill_id"] for item in matches),
            "unmatched_hashes": sorted(item["mention_sha256"] for item in unmatched),
        }
        result.extraction_fingerprint = sha256_text(
            json.dumps(
                fingerprint_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
        )
        return result
