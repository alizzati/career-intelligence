"""Regression tests for the B0 and B2 ablation validation contracts.

These tests are offline: no LLM provider, database, or experiment artifact is
touched. They exercise the shared ``BaselineInferenceAgent`` through fake
clients/models so that only the prompt, normalizer, and validator are involved.
"""
import json
from types import SimpleNamespace

import pytest

from app.evaluation.baseline_inference import (
    BaselineInferenceAgent,
    CareerOutputLabel,
    FrozenProfileBundle,
    SkillMention,
    _normalize_b2_skill_gap_payload,
    _skill_is_supported_by_mentions,
)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


def _labels():
    return [
        CareerOutputLabel(career_id=f"C{i:02d}", career_name=f"Career {i}")
        for i in range(1, 11)
    ]


def _ranked(labels):
    return [
        {"career_id": item.career_id, "rank": index, "rationale": "Profile evidence."}
        for index, item in enumerate(labels, start=1)
    ]


class FakeLLM:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def complete_json(self, *, system, user, max_tokens):
        self.calls.append({"system": system, "user": user, "max_tokens": max_tokens})
        return self.result


def _profile(mentions: list[SkillMention]) -> FrozenProfileBundle:
    parts = [mention.text for mention in mentions]
    for mention in mentions:
        parts.extend(mention.evidence_spans)
    return FrozenProfileBundle(
        extracted_cv_text=" | ".join(parts),
        skill_mentions=mentions,
    )


def _mention(mention_id, text, evidence=None):
    return SkillMention(
        mention_id=mention_id, text=text, evidence_spans=evidence or []
    )


# ---------------------------------------------------------------------------
# B0 candidate-skill evidence grounding
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mention_text", "skill", "expected"),
    [
        # Exact mention match.
        ("Python", "Python", True),
        # Skill contained in a broader mention.
        ("Programming Languages (Python, Java, SQL)", "Python", True),
        ("Programming Languages (Python, Java, SQL)", "Java", True),
        ("Programming Languages (Python, Java, SQL)", "SQL", True),
        # Case-insensitive matching.
        ("python", "PYTHON", True),
        ("JavaScript", "javascript", True),
        # Formatting and punctuation variations.
        ("Scikit-learn, Node.js, C++", "scikit learn", True),
        ("Scikit-learn, Node.js, C++", "Node.js", True),
        ("Scikit-learn, Node.js, C++", "C++", True),
        ("Languages: Python; Java | SQL", "SQL", True),
        ("Python. Java", "Java", True),
        # Token boundaries: partial-token matches must fail.
        ("JavaScript", "Java", False),
        ("JavaScript", "Script", False),
        ("MySQL", "SQL", False),
        ("C++", "C", False),
        ("ASP.NET", "ASP", False),
        (".NET", "NET", False),
        (".NET", ".NET", True),
        ("Node.js", "Node", False),
        ("Node.js", "Node.js", True),
        # Unsupported skill.
        ("Python", "Go", False),
    ],
)
def test_b0_candidate_skill_evidence_grounding(mention_text, skill, expected):
    mention = SkillMention(mention_id="m0001", text=mention_text)
    assert _skill_is_supported_by_mentions(skill, [mention]) is expected


def test_b0_candidate_skill_empty_or_malformed_values_are_rejected():
    mention = SkillMention(mention_id="m0001", text="Python")
    assert _skill_is_supported_by_mentions("", [mention]) is False
    assert _skill_is_supported_by_mentions("   ", [mention]) is False
    assert _skill_is_supported_by_mentions("Python", []) is False


def test_b0_candidate_skill_overlapping_mentions_are_checked_independently():
    mentions = [
        SkillMention(mention_id="m0001", text="Python"),
        SkillMention(mention_id="m0002", text="Python, Java"),
        SkillMention(mention_id="m0003", text="JavaScript"),
    ]
    assert _skill_is_supported_by_mentions("Python", mentions) is True
    assert _skill_is_supported_by_mentions("Java", mentions) is True
    # "Script" only exists inside "JavaScript" and must not be over-credited.
    assert _skill_is_supported_by_mentions("Script", mentions) is False


def _b0_llm(candidate_skills, labels):
    return FakeLLM({
        "recommendations": _ranked(labels),
        "skill_gap": {
            "career_id": "C01",
            "career_name": "Career 1",
            "candidate_skills": candidate_skills,
            "expected_skills": [],
            "matched_skills": [],
            "missing_or_insufficient_skills": [],
            "unmatched_user_claims": [],
            "evidence_or_explanation": "",
        },
    })


def _run_b0(profile, candidate_skills):
    labels = _labels()
    llm = _b0_llm(candidate_skills, labels)
    return BaselineInferenceAgent(llm_client=llm, configuration_id="B0").run(
        profile, career_labels=labels
    )


def test_b0_accepts_candidate_skills_contained_in_a_broader_mention():
    profile = _profile([
        _mention("m0001", "Programming Languages (Python, Java, SQL)"),
    ])
    result = _run_b0(profile, ["Python", "Java", "SQL"])
    assert result.skill_gap.candidate_skills == ["Python", "Java", "SQL"]


def test_b0_rejects_unsupported_candidate_skill():
    profile = _profile([_mention("m0001", "Python")])
    with pytest.raises(ValueError, match="not supported by an extracted CV mention"):
        _run_b0(profile, ["Python", "Go"])


def test_b0_rejects_empty_candidate_skill():
    profile = _profile([_mention("m0001", "Python")])
    with pytest.raises(ValueError, match="non-empty skill names"):
        _run_b0(profile, ["Python", "   "])


def test_b0_rejects_partial_token_candidate_skill():
    profile = _profile([_mention("m0001", "JavaScript")])
    with pytest.raises(ValueError, match="not supported by an extracted CV mention"):
        _run_b0(profile, ["Java"])


def test_b0_accepts_candidate_skill_explicit_in_cv_text_when_mention_omitted():
    profile = FrozenProfileBundle(
        extracted_cv_text="Certifications: Python",
        skill_mentions=[_mention("m0001", "Certifications")],
    )
    result = _run_b0(profile, ["Python"])
    assert result.skill_gap.candidate_skills == ["Python"]


def test_b0_rejects_candidate_skill_not_explicit_in_cv_text_or_mentions():
    profile = FrozenProfileBundle(
        extracted_cv_text="Certifications: JavaScript",
        skill_mentions=[_mention("m0001", "JavaScript")],
    )
    with pytest.raises(ValueError, match="not supported by an extracted CV mention"):
        _run_b0(profile, ["Java"])
    with pytest.raises(ValueError, match="not supported by an extracted CV mention"):
        _run_b0(profile, ["Go"])


def test_frozen_profile_bundle_accepts_line_wrapped_hyphenated_mentions():
    bundle = FrozenProfileBundle(
        extracted_cv_text=(
            "Main areas of expertise include Front-\n"
            "End and Full-Stack Web Development."
        ),
        skill_mentions=[
            SkillMention(
                mention_id="m0001",
                text="Front-End",
                evidence_spans=["Front-End and Full-Stack Web Development"],
            )
        ],
    )
    assert bundle.skill_mentions[0].text == "Front-End"


def test_frozen_profile_bundle_still_rejects_ungrounded_mentions_and_spans():
    with pytest.raises(Exception, match="skill mentions must be explicit"):
        FrozenProfileBundle(
            extracted_cv_text="Main areas include Front-\nEnd development.",
            skill_mentions=[_mention("m0001", "Back-End")],
        )
    with pytest.raises(Exception, match="evidence spans must quote"):
        FrozenProfileBundle(
            extracted_cv_text="Main areas include Front-\nEnd development.",
            skill_mentions=[
                SkillMention(
                    mention_id="m0001",
                    text="Front-End",
                    evidence_spans=["Back-End"],
                )
            ],
        )


# ---------------------------------------------------------------------------
# B2 prompt / status / evidence contract
# ---------------------------------------------------------------------------


def test_b2_prompt_states_the_status_and_evidence_invariants():
    prompt = BaselineInferenceAgent.system_prompt("B2")
    for phrase in (
        "matched_evidenced",
        "matched_claimed_only",
        "none of the supporting mentions has an evidence_spans list",
        "Every supplied mention_id must appear either",
        "never in both",
        "Never leave the list empty",
        "one mention may support several matched skills",
        "VALID EXAMPLE",
        "INVALID EXAMPLES",
    ):
        assert phrase in prompt


def test_b2_prompt_does_not_leak_into_b0_contract():
    b0 = BaselineInferenceAgent.system_prompt("B0")
    b2 = BaselineInferenceAgent.system_prompt("B2")
    assert b0 != b2
    # B0 uses its own LLM-inferred schema and must not receive B2's evidence
    # relationship contract.
    assert "claim_evidence" not in b0
    assert "matched_evidenced" not in b0
    assert "claim_evidence" in b2
    assert "matched_evidenced" in b2


# ---------------------------------------------------------------------------
# B2 execution/validation fixtures
# ---------------------------------------------------------------------------


def _b2_careers_and_rows():
    careers = [
        SimpleNamespace(career_id=f"C{i:02d}", canonical_name=f"Career {i}", domain="IT")
        for i in range(1, 11)
    ]
    rows = {}
    for career in careers:
        rows[career.career_id] = [
            SimpleNamespace(
                relationship_id=f"R-{career.career_id}",
                skill=SimpleNamespace(
                    skill_id=f"S-{career.career_id}",
                    canonical_name="Skill",
                    skill_group_id="G",
                    status="active",
                ),
                evidence_class="CORE",
                confidence="high",
                mapping_method="approved",
                evidence_source_text="source",
            )
        ]
    rows["C01"] = [
        SimpleNamespace(
            relationship_id="R-A",
            skill=SimpleNamespace(
                skill_id="S-A", canonical_name="Skill A",
                skill_group_id="G", status="active",
            ),
            evidence_class="CORE", confidence="high",
            mapping_method="approved", evidence_source_text="source",
        ),
        SimpleNamespace(
            relationship_id="R-B",
            skill=SimpleNamespace(
                skill_id="S-B", canonical_name="Skill B",
                skill_group_id="G", status="active",
            ),
            evidence_class="CORE", confidence="high",
            mapping_method="approved", evidence_source_text="source",
        ),
        SimpleNamespace(
            relationship_id="R-C",
            skill=SimpleNamespace(
                skill_id="S-C", canonical_name="Skill C",
                skill_group_id="G", status="active",
            ),
            evidence_class="CORE", confidence="high",
            mapping_method="approved", evidence_source_text="source",
        ),
    ]
    return careers, rows


def _run_b2(monkeypatch, profile, skill_gap):
    careers, rows = _b2_careers_and_rows()
    monkeypatch.setattr(
        "app.evaluation.baseline_inference.rs.get_all_careers", lambda: careers
    )
    monkeypatch.setattr(
        "app.evaluation.baseline_inference.rs.get_career_skills", lambda cid: rows[cid]
    )
    labels = [
        CareerOutputLabel(career_id=c.career_id, career_name=c.canonical_name)
        for c in careers
    ]
    llm = FakeLLM({
        "recommendations": _ranked(labels),
        "skill_gap": skill_gap,
    })
    return BaselineInferenceAgent(llm_client=llm, configuration_id="B2").run(profile)


def _b2_profile():
    return _profile([
        _mention("m0001", "Python", ["Python used in a project"]),
        _mention("m0002", "SQL"),
        _mention("m0003", "Excel"),
    ])


def _valid_b2_gap():
    return {
        "career_id": "C01",
        "matched_evidenced": ["S-A"],
        "matched_claimed_only": ["S-B"],
        "missing": ["S-C"],
        "unmatched_user_claims": ["m0003"],
        "claim_matches": {"S-A": ["m0001"], "S-B": ["m0002"]},
        "claim_evidence": {
            "S-A": [{"mention_id": "m0001", "evidence_spans": ["Python used in a project"]}],
            "S-B": [{"mention_id": "m0002", "evidence_spans": ["SQL"]}],
        },
    }


def test_b2_accepts_valid_matched_and_claimed_only_output(monkeypatch):
    result = _run_b2(monkeypatch, _b2_profile(), _valid_b2_gap())
    assert result.skill_gap.matched_evidenced == ["S-A"]
    assert result.skill_gap.matched_claimed_only == ["S-B"]
    assert result.skill_gap.missing == ["S-C"]
    assert result.skill_gap.unmatched_user_claims == ["m0003"]


def test_b2_accepts_one_mention_supporting_multiple_matched_skills(monkeypatch):
    gap = {
        "career_id": "C01",
        "matched_evidenced": ["S-A", "S-C"],
        "matched_claimed_only": ["S-B"],
        "missing": [],
        "unmatched_user_claims": ["m0003"],
        "claim_matches": {"S-A": ["m0001"], "S-B": ["m0002"], "S-C": ["m0001"]},
        "claim_evidence": {
            "S-A": [{"mention_id": "m0001", "evidence_spans": ["Python used in a project"]}],
            "S-B": [{"mention_id": "m0002", "evidence_spans": ["SQL"]}],
            "S-C": [{"mention_id": "m0001", "evidence_spans": ["Python used in a project"]}],
        },
    }
    result = _run_b2(monkeypatch, _b2_profile(), gap)
    assert set(result.skill_gap.matched_evidenced) == {"S-A", "S-C"}


def test_b2_rejects_claimed_only_skill_that_cites_mention_with_evidence(monkeypatch):
    gap = _valid_b2_gap()
    gap["matched_evidenced"] = []
    gap["matched_claimed_only"] = ["S-A", "S-B"]
    gap["claim_evidence"]["S-A"] = [
        {"mention_id": "m0001", "evidence_spans": ["Python used in a project"]}
    ]
    with pytest.raises(ValueError, match="matched_claimed_only cannot cite"):
        _run_b2(monkeypatch, _b2_profile(), gap)


def test_b2_rejects_mention_that_is_both_matched_and_unmatched(monkeypatch):
    gap = _valid_b2_gap()
    gap["unmatched_user_claims"] = ["m0002", "m0003"]
    with pytest.raises(ValueError, match="both matched and unmatched"):
        _run_b2(monkeypatch, _b2_profile(), gap)


def test_b2_rejects_empty_evidence_spans_for_evidenced_skill(monkeypatch):
    gap = _valid_b2_gap()
    gap["claim_evidence"]["S-A"] = [
        {"mention_id": "m0001", "evidence_spans": []}
    ]
    with pytest.raises(Exception) as exc_info:
        _run_b2(monkeypatch, _b2_profile(), gap)
    assert "evidence_spans" in str(exc_info.value)


def test_b2_rejects_malformed_evidence_span(monkeypatch):
    gap = _valid_b2_gap()
    gap["claim_evidence"]["S-A"] = [
        {"mention_id": "m0001", "evidence_spans": ["not present in the CV"]}
    ]
    with pytest.raises(ValueError, match="cited spans must be exact"):
        _run_b2(monkeypatch, _b2_profile(), gap)


def test_b2_rejects_unsupported_skill_claim(monkeypatch):
    gap = _valid_b2_gap()
    gap["claim_matches"]["S-Z"] = ["m0003"]
    gap["claim_evidence"]["S-Z"] = [
        {"mention_id": "m0003", "evidence_spans": ["Excel"]}
    ]
    with pytest.raises(ValueError, match="unsupported skill ID"):
        _run_b2(monkeypatch, _b2_profile(), gap)


def test_b2_normalizes_empty_claim_trace_for_claimed_only_mention(monkeypatch):
    gap = _valid_b2_gap()
    gap["claim_evidence"]["S-B"] = [
        {"mention_id": "m0002", "evidence_spans": []}
    ]
    result = _run_b2(monkeypatch, _b2_profile(), gap)
    # The status is unchanged and the claim trace is the supplied mention text.
    assert result.skill_gap.matched_claimed_only == ["S-B"]
    assert result.skill_gap.claim_evidence["S-B"][0].evidence_spans == ["SQL"]


def test_b2_normalization_does_not_rescue_a_contradictory_output():
    profile = _b2_profile()
    gap = _valid_b2_gap()
    gap["unmatched_user_claims"] = ["m0002", "m0003"]
    normalized = _normalize_b2_skill_gap_payload(gap, profile.skill_mentions)
    # The normalizer only repairs the claim-trace field; the contradictory
    # matched/unmatched mention is preserved for the validator to reject.
    assert "m0002" in normalized["unmatched_user_claims"]
    assert "m0002" in normalized["claim_matches"]["S-B"]


def test_b2_schema_and_prompt_use_the_same_evidence_rule():
    """A claimed-only mention's claim trace is the exact mention text."""
    profile = _b2_profile()
    gap = _valid_b2_gap()
    gap["claim_evidence"]["S-B"] = [
        {"mention_id": "m0002", "evidence_spans": []}
    ]
    normalized = _normalize_b2_skill_gap_payload(gap, profile.skill_mentions)
    assert normalized["claim_evidence"]["S-B"][0]["evidence_spans"] == ["SQL"]
