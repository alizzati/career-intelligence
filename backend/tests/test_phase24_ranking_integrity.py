"""Offline regression for the frozen deterministic tie-break observed in B3/F.

No database, LLM, labels, or live experiment artifact is used. The ten careers and
one required skill per career are in-memory fixtures; the reference label C03 is
deliberately absent from inference.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.agents import career_recommendation_agent as recommendations
from app.evaluation.adapters import recommendation_prediction_from_outputs
from app.services import user_service as us
from app.services.career_fit_service import load_scoring_weights

CAREER_IDS = [f"C{index:02d}" for index in range(1, 11)]


def test_all_zero_fit_scores_rank_by_canonical_career_id(monkeypatch):
    # An empty effective skill view mirrors the preserved pilot's unmatched
    # normalization diagnostics: no user skill can satisfy any OKB requirement.
    monkeypatch.setattr(
        us,
        "get_user_full_profile",
        lambda user_id: SimpleNamespace(effective_skills=[], skills=[]),
    )

    careers = [
        SimpleNamespace(career_id=career_id, canonical_name=f"Career {index}", domain="IT")
        for index, career_id in enumerate(CAREER_IDS, start=1)
    ]

    def career_skills(career_id: str):
        index = CAREER_IDS.index(career_id) + 1
        return [SimpleNamespace(
            evidence_class="CORE",
            confidence="high",
            skill=SimpleNamespace(
                skill_id=f"S{index:02d}",
                canonical_name=f"Required skill {index}",
            ),
        )]

    agent = recommendations.CareerRecommendationAgent(
        llm_client=None,
        weights=load_scoring_weights(),
        retrieval=SimpleNamespace(
            get_all_careers=lambda: careers,
            get_career_skills=career_skills,
        ),
    )

    results = agent.run(user_id=999)
    assert [result.career_id for result in results] == CAREER_IDS
    assert all(result.fit_score == 0.0 for result in results)
    assert all(not result.matched_skills for result in results)
    assert all(not result.claimed_only_skills for result in results)
    assert all(result.score_breakdown.missing_count == 1 for result in results)
    assert all(result.reasoning_source == "fallback-template" for result in results)

    prediction = recommendation_prediction_from_outputs(results)
    assert prediction.ranking == CAREER_IDS
    assert prediction.fit_scores == {career_id: 0.0 for career_id in CAREER_IDS}
