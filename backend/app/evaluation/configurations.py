from __future__ import annotations

from pydantic import BaseModel, model_validator

from app.evaluation.schemas import ConfigId


# Frozen research decision for the 12-CV experiment: F may perform at most two
# verification-driven revisions. This value is validated at configuration load
# and at the experiment entry points; conflicting overrides are rejected.
FROZEN_MAX_VERIFICATION_REVISIONS = 2

# Independent-input protocol. Every configuration starts from the same
# PII-redacted original CV text, but each configuration owns its extraction.
EXTRACTION_METHOD_LLM_B0 = "llm_cv_profile_extraction_b0/1.0"
EXTRACTION_METHOD_LLM_B2 = "llm_cv_profile_extraction_b2/1.0"
EXTRACTION_METHOD_DETERMINISTIC = "deterministic_cv_profile/1.0"
EXTRACTION_METHOD_PROFILE_AGENT = "profile_agent_run/1.0"

# E3 canonical skill-gap Macro-F1 only covers configurations that emit the
# repository's OKB-grounded four-status gap schema. B0 produces non-canonical
# LLM-inferred skill labels (generating_method=llm_internal_inference_without_okb);
# its raw output is retained for separate qualitative evaluation, not E3.
CANONICAL_SKILL_GAP_CONFIGURATIONS: frozenset[ConfigId] = frozenset({"B2", "B3", "F"})


class ConfigurationDefinition(BaseModel):
    config_id: ConfigId
    label: str
    uses_occupational_kb: bool
    uses_deterministic_matching: bool
    uses_verification_agent: bool
    uses_revision_loop: bool
    uses_skill_gap: bool
    uses_learning_roadmap: bool
    llm_decides_ranking: bool
    llm_decides_skill_gap: bool
    extraction_method: str
    description: str

    @property

    def uses_baseline_inference(self) -> bool:
        """True when ranking is owned by a single LLM baseline decision."""
        return self.llm_decides_ranking and not self.uses_deterministic_matching

    @property
    def uses_standard_graph(self) -> bool:
        """True when ranking is owned by the deterministic career-fit engine."""
        return self.uses_deterministic_matching and not self.llm_decides_ranking

    @model_validator(mode="after")
    def _capabilities_are_consistent(self) -> "ConfigurationDefinition":
        # Exactly one owner for ranking and for skill-gap classification.
        if self.uses_deterministic_matching and self.llm_decides_ranking:
            raise ValueError("ranking cannot be both deterministic and LLM-decided")
        if not self.uses_deterministic_matching and not self.llm_decides_ranking:
            raise ValueError("a configuration must declare a ranking owner")
        if self.uses_deterministic_matching and self.llm_decides_skill_gap:
            raise ValueError("skill gap cannot be both deterministic and LLM-decided")
        if self.llm_decides_skill_gap and not self.uses_skill_gap:
            raise ValueError("LLM skill-gap decisions require uses_skill_gap")
        if self.uses_learning_roadmap and not self.uses_skill_gap:
            raise ValueError("a roadmap requires a skill-gap result")
        if self.uses_verification_agent and not self.uses_learning_roadmap:
            raise ValueError("verification requires recommendations, skill gap, and roadmap")
        if self.uses_revision_loop and not self.uses_verification_agent:
            raise ValueError("a revision loop requires the Verification Agent")
        if not self.uses_occupational_kb and (
            self.uses_deterministic_matching
            or self.uses_learning_roadmap
            or self.uses_verification_agent
            or self.uses_revision_loop
            or (self.uses_skill_gap and not self.llm_decides_skill_gap)
        ):
            raise ValueError("a configuration without the OKB cannot use OKB-derived capabilities")
        if not self.uses_baseline_inference and not self.uses_standard_graph:
            raise ValueError("a configuration must resolve to exactly one execution path")
        if self.config_id == "B3":
            if self.uses_verification_agent or self.uses_revision_loop:
                raise ValueError("B3 must not run verification or verification-driven revisions")
            if not self.uses_learning_roadmap:
                raise ValueError("B3 must generate a learning roadmap")
            if self.extraction_method != EXTRACTION_METHOD_DETERMINISTIC:
                raise ValueError("B3 must use deterministic CV extraction")
        return self


CONFIGURATION_DEFINITIONS: dict[ConfigId, ConfigurationDefinition] = {
    "B0": ConfigurationDefinition(
        config_id="B0",
        label="LLM-only baseline",
        uses_occupational_kb=False,
        uses_deterministic_matching=False,
        uses_verification_agent=False,
        uses_revision_loop=False,
        uses_skill_gap=True,
        uses_learning_roadmap=False,
        llm_decides_ranking=True,
        llm_decides_skill_gap=True,
        extraction_method=EXTRACTION_METHOD_LLM_B0,
        description=(
            "LLM-only baseline with no Occupational Knowledge Base access, no "
            "deterministic matching/scoring or verification; the LLM performs "
            "ranking and internally inferred skill-gap analysis."
        ),
    ),
    "B2": ConfigurationDefinition(
        config_id="B2",
        label="LLM with OKB relations",
        uses_occupational_kb=True,
        uses_deterministic_matching=False,
        uses_verification_agent=False,
        uses_revision_loop=False,
        uses_skill_gap=True,
        uses_learning_roadmap=False,
        llm_decides_ranking=True,
        llm_decides_skill_gap=True,
        extraction_method=EXTRACTION_METHOD_LLM_B2,
        description=(
            "The LLM receives the occupational relationship data and canonical "
            "career/skill space, but performs matching, ranking, and gap "
            "classification itself; no deterministic engine and no verifier."
        ),
    ),
    "B3": ConfigurationDefinition(
        config_id="B3",
        label="Deterministic-only pipeline without verification",
        uses_occupational_kb=True,
        uses_deterministic_matching=True,
        uses_verification_agent=False,
        uses_revision_loop=False,
        uses_skill_gap=True,
        uses_learning_roadmap=True,
        llm_decides_ranking=False,
        llm_decides_skill_gap=False,
        extraction_method=EXTRACTION_METHOD_DETERMINISTIC,
        description=(
            "Deterministic-only pipeline: non-LLM CV extraction, catalog-grounded "
            "normalization, OKB retrieval, compute_career_fit, deterministic "
            "skill-gap analysis, and deterministic roadmap generation, with no "
            "verifier or verification-driven revision loop."
        ),
    ),
    "F": ConfigurationDefinition(
        config_id="F",
        label="Full hybrid verified multi-agent system",
        uses_occupational_kb=True,
        uses_deterministic_matching=True,
        uses_verification_agent=True,
        uses_revision_loop=True,
        uses_skill_gap=True,
        uses_learning_roadmap=True,
        llm_decides_ranking=False,
        llm_decides_skill_gap=False,
        extraction_method=EXTRACTION_METHOD_PROFILE_AGENT,
        description=(
            "The complete architecture: OKB access, deterministic career-fit "
            "and skill-gap engines, recommendation/roadmap generation, the "
            "Verification Agent, and the bounded revision loop."
        ),
    ),
}


def assert_frozen_revision_limit(max_revisions: int) -> None:
    """Reject any verification-revision budget other than the frozen value."""
    if (
        not isinstance(max_revisions, int)
        or isinstance(max_revisions, bool)
        or max_revisions != FROZEN_MAX_VERIFICATION_REVISIONS
    ):
        raise ValueError(
            f"the frozen experiment requires max_revisions="
            f"{FROZEN_MAX_VERIFICATION_REVISIONS}; got {max_revisions!r}"
        )


def get_configuration(config_id: str) -> ConfigurationDefinition:
    """Return the definition for one of the four agreed configuration IDs."""
    try:
        return CONFIGURATION_DEFINITIONS[config_id]  # type: ignore[index]
    except KeyError as exc:
        raise ValueError(
            f"unknown configuration {config_id!r}; expected one of "
            f"{sorted(CONFIGURATION_DEFINITIONS)}"
        ) from exc


# Fail at import time if a frozen declaration becomes internally inconsistent.
for _definition in CONFIGURATION_DEFINITIONS.values():
    _definition._capabilities_are_consistent()


def validate_configuration_manifest(manifest: dict) -> ConfigurationDefinition:
    """Validate a Step 18 run manifest describes an agreed configuration.

    Only the configuration declaration is checked here. The manifest may carry
    additional reproducibility fields; they are ignored rather than interpreted.
    """
    if not isinstance(manifest, dict):
        raise ValueError("configuration manifest must be a mapping")
    config_id = manifest.get("config_id")
    if not isinstance(config_id, str):
        raise ValueError("configuration manifest must declare a string config_id")
    return get_configuration(config_id)
