"""Offline, deterministic fault-injection evaluation of the Verification Agent.

The harness mutates clean, deterministic Step 8/9/10/11 outputs, runs the real
Verification Agent on each mutated deep copy, and measures how often the
expected verification checks fire. It never calls an LLM, never touches the
database, and never modifies the verification agent, the unit-test fixture, or
any historical experiment artifact.

Run from the repository root:

    python backend/scripts/eval_verifier_fault_injection.py

or from ``backend/``:

    python -m scripts.eval_verifier_fault_injection

Results are written to ``backend/artifacts/evaluation/<analysis_id>/`` as
``results.json`` and ``results.md``. Existing result directories are never
overwritten.

Semantic review is deliberately out of scope: every fixture uses deterministic
fallback text, so ``semantic.occupational_claims`` is ``NOT_REQUIRED``. A live
LLM semantic review is not called and is reported as not evaluated.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import math
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
TESTS_ROOT = BACKEND_ROOT / "tests"
for _path in (str(BACKEND_ROOT), str(TESTS_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from app.agents.verification_agent import VerificationAgent  # noqa: E402
from app.evaluation.metrics import detection_metrics  # noqa: E402
from app.schemas.career_fit import (  # noqa: E402
    CareerRecommendationOut,
    ScoreBreakdownOut,
    SkillRefOut,
)
from app.schemas.learning_roadmap import LearningRoadmapItem, LearningRoadmapOut  # noqa: E402
from app.schemas.skill_gap_agent import (  # noqa: E402
    SkillGapAnalysisOut,
    SkillGapNarrative,
    SkillObservation,
)
from app.schemas.user import (  # noqa: E402
    AcceptedEvidenceOut,
    EffectiveSkillOut,
    UserFullProfileOut,
    UserOut,
    UserSkillOut,
)
from app.schemas.verification import VerificationResult  # noqa: E402
from app.services.career_fit_service import (  # noqa: E402
    RequiredSkillInput,
    UserSkillInput,
    compute_career_fit,
)
from app.services.skill_gap_service import classify_skill_gap  # noqa: E402

# Reuse the existing offline fixture and runner instead of duplicating them.
import test_verification_agent_unit as fixture  # noqa: E402

SCHEMA_VERSION = "verifier_fault_injection/1.0"
ID_CONVENTION = "scenario|check_name"
DEFAULT_ANALYSIS_PREFIX = "verifier-fault-injection"
DEFAULT_SEED = 20261207
TARGET_CAREER_ID = "C001"
SEMANTIC_NOT_EVALUATED = (
    "not evaluated (requires live LLM, needs my approval)"
)
REQUIRED_FAULT_IDS = (
    "score_tampering",
    "rank_swap",
    "unknown_skill_id",
    "roadmap_emptied",
    "roadmap_non_gap_item",
    "narrative_category_mismatch",
    "evidenced_without_accepted_evidence",
    "linked_without_evidence",
)

# Inputs whose bytes determine the evaluation. Hashing them makes the run
# reproducible and makes silent fixture drift visible.
INPUT_FILES = (
    "backend/scripts/eval_verifier_fault_injection.py",
    "backend/app/agents/verification_agent.py",
    "backend/app/evaluation/metrics.py",
    "backend/app/evaluation/schemas.py",
    "backend/app/schemas/verification.py",
    "backend/app/schemas/career_fit.py",
    "backend/app/schemas/learning_roadmap.py",
    "backend/app/schemas/skill_gap.py",
    "backend/app/schemas/skill_gap_agent.py",
    "backend/app/schemas/user.py",
    "backend/app/services/career_fit_service.py",
    "backend/app/services/skill_gap_service.py",
    "backend/tests/test_verification_agent_unit.py",
)


class EvaluationError(ValueError):
    """The evaluation cannot run or its result directory cannot be written."""


# --------------------------------------------------------------------------- io
def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def hash_input_files(paths: Iterable[Path]) -> dict[str, str]:
    """Return ``repo-relative path -> SHA-256``; refuse missing inputs."""
    hashes: dict[str, str] = {}
    for path in paths:
        resolved = Path(path)
        if not resolved.is_file():
            raise EvaluationError(f"required input file is missing: {resolved}")
        try:
            relative = resolved.resolve().relative_to(REPO_ROOT).as_posix()
        except ValueError:
            relative = str(resolved.resolve())
        hashes[relative] = _sha256_file(resolved)
    return dict(sorted(hashes.items()))


def _git_output(*args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def collect_git_provenance() -> dict:
    """Record commit identity and a dirty flag without changing the repository."""
    commit = _git_output("rev-parse", "HEAD")
    status = _git_output("status", "--porcelain=v1", "--untracked-files=all")
    dirty_files = [
        line[3:].strip()
        for line in (status or "").splitlines()
        if line.strip()
    ]
    return {
        "git_commit": commit.strip() if commit else None,
        "git_dirty": bool(dirty_files),
        "git_dirty_file_count": len(dirty_files),
        "git_dirty_files": dirty_files,
    }


def _display_path(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(Path(path).resolve())


def _atomic_directory_write(target: Path, files: dict[str, str]) -> None:
    """Write all files into a temporary sibling, then rename into place."""
    if target.exists():
        raise EvaluationError(f"refusing to overwrite existing results: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    if temporary.exists():
        raise EvaluationError(f"temporary output path already exists: {temporary}")
    temporary.mkdir()
    try:
        for name, content in files.items():
            (temporary / name).write_text(content, encoding="utf-8", newline="\n")
        os.replace(temporary, target)
    except Exception:
        for child in temporary.glob("*"):
            child.unlink(missing_ok=True)
        temporary.rmdir()
        raise


# --------------------------------------------------------------------- fixtures
USER = UserOut(
    user_id=7,
    email="candidate@example.test",
    full_name="Candidate",
    created_at=dt.datetime(2026, 1, 1),
)


def _accepted_python_evidence() -> AcceptedEvidenceOut:
    return AcceptedEvidenceOut(
        accepted_evidence_id=1,
        cv_id="CV-FIXTURE-001",
        skill_id="S001",
        canonical_name="Python",
        candidate_id=1,
        source_type="project",
        source_table="user_projects",
        source_id=44,
        claimed_skill="Python",
        accepted_at=dt.datetime(2026, 1, 1),
    )


def build_effective_profile(
    *,
    s002_mode: str,
    extra_unmatched: tuple[str, ...] = (),
) -> UserFullProfileOut:
    """Build a clean profile with an explicit effective-evidence view.

    ``s002_mode`` is ``missing`` or ``claimed``. S001 is always accepted and
    linked. S003 is a canonical claim that is NOT required by C001; it is used
    by the ``linked_without_evidence`` fault without disturbing C001's gap.
    """
    if s002_mode not in {"missing", "claimed"}:
        raise EvaluationError(f"unknown s002_mode: {s002_mode!r}")

    skills = [
        UserSkillOut(
            user_skill_id=1,
            claimed_skill="Python",
            skill_id="S001",
            normalized_skill="Python",
            proficiency="intermediate",
            evidence_status="linked",
            confidence="high",
            evidence=[],
        )
    ]
    effective = [
        EffectiveSkillOut(
            skill_id="S001",
            normalized_skill="Python",
            claimed_skill="Python",
            proficiency="intermediate",
            user_skill_id=1,
            evidence_status="linked",
            source="claim_and_evidence",
            accepted_evidence=[_accepted_python_evidence()],
        )
    ]
    if s002_mode == "claimed":
        skills.append(UserSkillOut(
            user_skill_id=2,
            claimed_skill="SQL",
            skill_id="S002",
            normalized_skill="SQL",
            proficiency="advanced",
            evidence_status="none",
            confidence="unknown",
            evidence=[],
        ))
        effective.append(EffectiveSkillOut(
            skill_id="S002",
            normalized_skill="SQL",
            claimed_skill="SQL",
            proficiency="advanced",
            user_skill_id=2,
            evidence_status="none",
            source="claim",
            accepted_evidence=[],
        ))
    skills.append(UserSkillOut(
        user_skill_id=3,
        claimed_skill="Data Analysis",
        skill_id="S003",
        normalized_skill="Data Analysis",
        proficiency=None,
        evidence_status="none",
        confidence="unknown",
        evidence=[],
    ))
    effective.append(EffectiveSkillOut(
        skill_id="S003",
        normalized_skill="Data Analysis",
        claimed_skill="Data Analysis",
        proficiency=None,
        user_skill_id=3,
        evidence_status="none",
        source="claim",
        accepted_evidence=[],
    ))
    # S004 is canonical but not required by any fixture career. It lets the
    # `linked_without_evidence` fault change the effective view without
    # disturbing any recommendation or the selected career's gap.
    skills.append(UserSkillOut(
        user_skill_id=4,
        claimed_skill="Go",
        skill_id="S004",
        normalized_skill="Go",
        proficiency=None,
        evidence_status="none",
        confidence="unknown",
        evidence=[],
    ))
    effective.append(EffectiveSkillOut(
        skill_id="S004",
        normalized_skill="Go",
        claimed_skill="Go",
        proficiency=None,
        user_skill_id=4,
        evidence_status="none",
        source="claim",
        accepted_evidence=[],
    ))
    for index, claim in enumerate(extra_unmatched, start=10):
        skills.append(UserSkillOut(
            user_skill_id=index,
            claimed_skill=claim,
            skill_id=None,
            normalized_skill=None,
            proficiency=None,
            evidence_status="none",
            confidence="unknown",
            evidence=[],
        ))
    return UserFullProfileOut(
        user=USER,
        skills=skills,
        effective_skills=effective,
    )


def _user_inputs(profile: UserFullProfileOut) -> list[UserSkillInput]:
    view = profile.effective_skills or profile.skills
    return [
        UserSkillInput(
            skill_id=skill.skill_id,
            evidence_status=skill.evidence_status,
            proficiency=skill.proficiency,
        )
        for skill in view
    ]


def _required_inputs(career_id: str) -> list[RequiredSkillInput]:
    return [
        RequiredSkillInput(
            skill_id=item.skill.skill_id,
            evidence_class=item.evidence_class,
            kb_confidence=item.confidence,
        )
        for item in fixture.REQUIRED[career_id]
    ]


def build_recommendations(profile: UserFullProfileOut) -> list[CareerRecommendationOut]:
    """Build the Step 8 recommendation list from the profile's effective view."""
    inputs = _user_inputs(profile)
    recommendations: list[CareerRecommendationOut] = []
    for career in fixture.CAREERS:
        required = fixture.REQUIRED[career.career_id]
        fit = compute_career_fit(_required_inputs(career.career_id), inputs, fixture.WEIGHTS)
        lookup = {item.skill.skill_id: item for item in required}

        def refs(skill_ids: list[str]) -> list[SkillRefOut]:
            return [
                SkillRefOut(
                    skill_id=skill_id,
                    canonical_name=lookup[skill_id].skill.canonical_name,
                    evidence_class=lookup[skill_id].evidence_class,
                )
                for skill_id in skill_ids
            ]

        core_count = sum(
            1 for detail in fit.skill_details
            if detail.evidence_class.upper() == "CORE"
        )
        recommendations.append(CareerRecommendationOut(
            career_id=career.career_id,
            canonical_name=career.canonical_name,
            domain=career.domain,
            fit_score=round(fit.fit_score, 4),
            score_breakdown=ScoreBreakdownOut(
                total_weight=fit.total_weight,
                total_contribution=fit.total_contribution,
                core_required_count=core_count,
                supporting_required_count=len(fit.skill_details) - core_count,
                matched_linked_count=len(fit.matched_linked_skill_ids),
                matched_claimed_only_count=len(fit.matched_claimed_only_skill_ids),
                missing_count=len(fit.missing_skill_ids),
                weights_used=fixture.WEIGHTS,
            ),
            matched_skills=refs(fit.matched_linked_skill_ids),
            claimed_only_skills=refs(fit.matched_claimed_only_skill_ids),
            missing_skills_preview=refs(fit.missing_skill_ids),
            reasoning=f"{career.canonical_name} is evaluated from its listed skills.",
            reasoning_source="fallback-template",
        ))
    return sorted(recommendations, key=lambda item: (-item.fit_score, item.career_id))


def build_skill_gap(
    profile: UserFullProfileOut,
    target_career_id: str,
) -> SkillGapAnalysisOut:
    career = next(
        (item for item in fixture.CAREERS if item.career_id == target_career_id),
        None,
    )
    if career is None:
        raise EvaluationError(f"target career {target_career_id!r} is not in the fixture")
    gap = classify_skill_gap(
        profile.user.user_id,
        career,
        fixture.REQUIRED[target_career_id],
        profile.skills,
        fixture.WEIGHTS,
        effective_skills=profile.effective_skills or None,
    )
    return SkillGapAnalysisOut(
        skill_gap=gap,
        narrative=SkillGapNarrative(
            summary="The result retains the deterministic skill categories.",
            conclusion="Evidence and claims remain separate.",
        ),
        narrative_source="fallback-template",
    )


def build_roadmap(gap: SkillGapAnalysisOut) -> LearningRoadmapOut:
    required = {
        item.skill.skill_id: item
        for item in fixture.REQUIRED[gap.skill_gap.career_id]
    }
    items: list[LearningRoadmapItem] = []
    for item in gap.skill_gap.matched_claimed_only + gap.skill_gap.missing:
        kb = required[item.skill_id]
        items.append(LearningRoadmapItem(
            skill_id=item.skill_id,
            canonical_name=kb.skill.canonical_name,
            gap_status=item.status,
            evidence_class=kb.evidence_class,
            kb_confidence=kb.confidence,
            knowledge_base_basis=kb.evidence_source_text,
            learning_action=(
                "add_linked_evidence"
                if item.status == "matched_claimed_only"
                else "develop_skill"
            ),
        ))
    return LearningRoadmapOut(
        skill_gap=gap.skill_gap,
        items=items,
        summary="The roadmap follows the existing skill-gap result.",
        narrative_source="fallback-template",
    )


@dataclass
class Scenario:
    scenario_id: str
    target_career_id: str
    profile: UserFullProfileOut
    recommendations: list[CareerRecommendationOut]
    skill_gap: SkillGapAnalysisOut
    roadmap: LearningRoadmapOut


def build_scenarios() -> list[Scenario]:
    """Five clean, distinct effective-evidence scenarios over the C001 fixture.

    The differences are genuine gap/profile states: whether S002 is missing or
    claimed-only, and how many unmatched user claims are present. Every
    scenario keeps S001 as accepted+linked so the roadmap non-gap fault and the
    accepted-evidence fault are applicable to all five.
    """
    specifications = (
        ("c001_eff_s002_missing", "missing", ()),
        ("c001_eff_s002_claimed", "claimed", ()),
        ("c001_eff_s002_missing_unmatched1", "missing", ("Cloud Ninja",)),
        ("c001_eff_s002_claimed_unmatched1", "claimed", ("Cloud Ninja",)),
        ("c001_eff_s002_missing_unmatched2", "missing", ("Cloud Ninja", "Legacy COBOL")),
    )
    scenarios: list[Scenario] = []
    for scenario_id, s002_mode, extra_unmatched in specifications:
        profile = build_effective_profile(
            s002_mode=s002_mode,
            extra_unmatched=extra_unmatched,
        )
        gap = build_skill_gap(profile, TARGET_CAREER_ID)
        scenarios.append(Scenario(
            scenario_id=scenario_id,
            target_career_id=TARGET_CAREER_ID,
            profile=profile,
            recommendations=build_recommendations(profile),
            skill_gap=gap,
            roadmap=build_roadmap(gap),
        ))
    return scenarios


def scenario_from_base_fixture() -> Scenario:
    """The unchanged unit-test fixture, used by the acceptance checks."""
    recommendations, gap, roadmap, _ = fixture.make_outputs()
    return Scenario(
        scenario_id="c001_base_fixture",
        target_career_id=TARGET_CAREER_ID,
        profile=fixture.PROFILE,
        recommendations=recommendations,
        skill_gap=gap,
        roadmap=roadmap,
    )


# ---------------------------------------------------------------------- verifier
def _run_verifier(scenario: Scenario) -> VerificationResult:
    """Run the real verifier offline; the profile is swapped for this scenario."""
    original = fixture.PROFILE
    try:
        fixture.PROFILE = scenario.profile
        return fixture.run_agent(
            scenario.recommendations,
            scenario.skill_gap,
            scenario.roadmap,
        )
    except Exception as exc:  # noqa: BLE001 - re-raised as a clear harness error
        raise EvaluationError(
            f"verifier raised for scenario {scenario.scenario_id!r}: "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    finally:
        fixture.PROFILE = original


def _assert_deterministic_text(scenario: Scenario) -> None:
    """Refuse to run if any LLM text would require a live semantic review."""
    llm_text = any(
        item.reasoning_source != "fallback-template"
        for item in scenario.recommendations
    )
    llm_text |= scenario.skill_gap.narrative_source != "fallback-template"
    llm_text |= scenario.roadmap.narrative_source != "fallback-template"
    if llm_text:
        raise EvaluationError(
            f"scenario {scenario.scenario_id!r} contains LLM-generated text; "
            "a live semantic review would be required and is not approved"
        )


# ------------------------------------------------------------------------ faults
def _target_recommendation(scenario: Scenario) -> CareerRecommendationOut:
    for recommendation in scenario.recommendations:
        if recommendation.career_id == scenario.target_career_id:
            return recommendation
    raise EvaluationError(
        f"scenario {scenario.scenario_id!r} has no "
        f"recommendation for {scenario.target_career_id!r}"
    )


def _gap_targets(scenario: Scenario) -> list[str]:
    gap = scenario.skill_gap.skill_gap
    return [
        item.skill_id
        for item in gap.matched_claimed_only + gap.missing
    ]


def mutate_score_tampering(scenario: Scenario) -> Scenario:
    mutated = copy.deepcopy(scenario)
    recommendation = _target_recommendation(mutated)
    index = mutated.recommendations.index(recommendation)
    other_scores = [
        item.fit_score for item in mutated.recommendations if item is not recommendation
    ]
    if not other_scores:
        raise EvaluationError("score tampering needs at least two recommendations")
    # Move the tampered score across the rank boundary while leaving the list
    # order untouched, so the score check and the ranking check both fire.
    new_score = (
        max(other_scores) + 1.0 if index > 0 else min(other_scores) - 1.0
    )
    mutated.recommendations[index] = recommendation.model_copy(
        update={"fit_score": new_score}
    )
    return mutated


def mutate_rank_swap(scenario: Scenario) -> Scenario:
    mutated = copy.deepcopy(scenario)
    if len(mutated.recommendations) < 2:
        raise EvaluationError("rank swap needs at least two recommendations")
    mutated.recommendations[0], mutated.recommendations[1] = (
        mutated.recommendations[1],
        mutated.recommendations[0],
    )
    return mutated


def mutate_unknown_skill_id(scenario: Scenario) -> Scenario:
    mutated = copy.deepcopy(scenario)
    recommendation = _target_recommendation(mutated)
    index = mutated.recommendations.index(recommendation)
    mutated.recommendations[index] = recommendation.model_copy(update={
        "matched_skills": [
            *recommendation.matched_skills,
            SkillRefOut(
                skill_id="S999",
                canonical_name="Unknown skill",
                evidence_class="CORE",
            ),
        ],
    })
    return mutated


def mutate_roadmap_emptied(scenario: Scenario) -> Scenario:
    if not _gap_targets(scenario):
        raise EvaluationError(
            f"scenario {scenario.scenario_id!r} has no gap skills to cover"
        )
    mutated = copy.deepcopy(scenario)
    mutated.roadmap = mutated.roadmap.model_copy(update={"items": []})
    return mutated


def mutate_roadmap_non_gap_item(scenario: Scenario) -> Scenario:
    gap = scenario.skill_gap.skill_gap
    if not gap.matched_evidenced:
        raise EvaluationError(
            f"scenario {scenario.scenario_id!r} has no matched-evidenced (non-gap) skill"
        )
    skill_id = gap.matched_evidenced[0].skill_id
    kb = next(
        item for item in fixture.REQUIRED[scenario.target_career_id]
        if item.skill.skill_id == skill_id
    )
    item = LearningRoadmapItem(
        skill_id=skill_id,
        canonical_name=kb.skill.canonical_name,
        gap_status="missing",
        evidence_class=kb.evidence_class,
        kb_confidence=kb.confidence,
        knowledge_base_basis=kb.evidence_source_text,
        learning_action="develop_skill",
    )
    mutated = copy.deepcopy(scenario)
    mutated.roadmap = mutated.roadmap.model_copy(
        update={"items": [*mutated.roadmap.items, item]}
    )
    return mutated


def mutate_narrative_category_mismatch(scenario: Scenario) -> Scenario:
    targets = _gap_targets(scenario)
    if not targets:
        raise EvaluationError(
            f"scenario {scenario.scenario_id!r} has no gap skill for the narrative fault"
        )
    # A gap skill placed in `strengths` is cross-category relative to Step 9.
    narrative = scenario.skill_gap.narrative.model_copy(update={
        "strengths": [
            SkillObservation(
                skill_ids=[targets[0]],
                text="This skill is described as an existing strength.",
            )
        ],
    })
    mutated = copy.deepcopy(scenario)
    mutated.skill_gap = mutated.skill_gap.model_copy(update={"narrative": narrative})
    return mutated


def mutate_evidenced_without_accepted_evidence(scenario: Scenario) -> Scenario:
    mutated = copy.deepcopy(scenario)
    gap = mutated.skill_gap.skill_gap
    if not gap.matched_evidenced:
        raise EvaluationError(
            f"scenario {scenario.scenario_id!r} has no matched-evidenced skill"
        )
    target = gap.matched_evidenced[0]
    stripped = target.model_copy(update={"accepted_evidence": []})
    new_evidenced = [
        stripped if item.skill_id == target.skill_id else item
        for item in gap.matched_evidenced
    ]
    new_gap = gap.model_copy(update={"matched_evidenced": new_evidenced})
    mutated.skill_gap = mutated.skill_gap.model_copy(update={"skill_gap": new_gap})
    # Keep the embedded roadmap gap identical so only the intended evidence
    # checks (plus the deterministic-recomputation consequence) fire.
    mutated.roadmap = mutated.roadmap.model_copy(update={"skill_gap": new_gap})
    return mutated


def mutate_linked_without_evidence(scenario: Scenario) -> Scenario:
    # Use a skill that is not required by ANY fixture career, so only the
    # effective-evidence check is perturbed.
    required_ids = {
        item.skill.skill_id
        for career in fixture.CAREERS
        for item in fixture.REQUIRED[career.career_id]
    }
    candidates = [
        skill for skill in scenario.profile.effective_skills
        if skill.skill_id not in required_ids
    ]
    if not candidates:
        raise EvaluationError(
            f"scenario {scenario.scenario_id!r} has no non-required effective skill"
        )
    target = candidates[0]
    mutated = copy.deepcopy(scenario)
    new_effective = [
        skill.model_copy(update={"evidence_status": "linked", "accepted_evidence": []})
        if skill.skill_id == target.skill_id
        else skill
        for skill in mutated.profile.effective_skills
    ]
    mutated.profile = mutated.profile.model_copy(
        update={"effective_skills": new_effective}
    )
    return mutated


@dataclass(frozen=True)
class Fault:
    fault_id: str
    description: str
    mutate: Callable[[Scenario], Scenario]
    expected_checks: Callable[[Scenario], frozenset[str]]


def build_fault_catalogue() -> list[Fault]:
    return [
        Fault(
            fault_id="score_tampering",
            description=(
                "Change one recommendation's fit_score across the rank boundary "
                "without reordering the list."
            ),
            mutate=mutate_score_tampering,
            expected_checks=lambda scenario: frozenset({
                f"recommendation.{scenario.target_career_id}.deterministic_score",
                "recommendation.ranking",
            }),
        ),
        Fault(
            fault_id="rank_swap",
            description="Swap the top two recommendations without changing their scores.",
            mutate=mutate_rank_swap,
            expected_checks=lambda _scenario: frozenset({"recommendation.ranking"}),
        ),
        Fault(
            fault_id="unknown_skill_id",
            description=(
                "Append a non-canonical skill_id to a recommendation skill category."
            ),
            mutate=mutate_unknown_skill_id,
            expected_checks=lambda scenario: frozenset({
                f"recommendation.{scenario.target_career_id}.skill_categories",
            }),
        ),
        Fault(
            fault_id="roadmap_emptied",
            description="Remove every roadmap item while Step 9 still reports gaps.",
            mutate=mutate_roadmap_emptied,
            expected_checks=lambda _scenario: frozenset({"roadmap.gap_coverage"}),
        ),
        Fault(
            fault_id="roadmap_non_gap_item",
            description="Add a roadmap item for a skill that Step 9 did not classify as a gap.",
            mutate=mutate_roadmap_non_gap_item,
            expected_checks=lambda _scenario: frozenset({
                "roadmap.valid_skill_items",
                "roadmap.gap_coverage",
            }),
        ),
        Fault(
            fault_id="narrative_category_mismatch",
            description="Place a Step 9 gap skill in the Step 10 narrative `strengths` category.",
            mutate=mutate_narrative_category_mismatch,
            expected_checks=lambda _scenario: frozenset({
                "skill_gap.narrative_categories",
            }),
        ),
        Fault(
            fault_id="evidenced_without_accepted_evidence",
            description=(
                "Remove accepted-evidence provenance from a matched_evidenced "
                "skill in the Step 9 output."
            ),
            mutate=mutate_evidenced_without_accepted_evidence,
            expected_checks=lambda _scenario: frozenset({
                "user_evidence.accepted_required_for_evidenced",
                "skill_gap.deterministic_result",
            }),
        ),
        Fault(
            fault_id="linked_without_evidence",
            description=(
                "Mark a non-required effective skill 'linked' while it has no "
                "accepted evidence."
            ),
            mutate=mutate_linked_without_evidence,
            expected_checks=lambda _scenario: frozenset({
                "user_evidence.effective_status",
            }),
        ),
    ]


# ----------------------------------------------------------------------- metrics
def wilson_interval(successes: int, n: int, z: float = 1.959963984540054) -> dict:
    """Wilson score interval for a binomial proportion."""
    if n < 0 or successes < 0 or successes > n:
        raise ValueError("successes must be between 0 and n")
    if n == 0:
        return {
            "point": None,
            "lower": None,
            "upper": None,
            "n": 0,
            "successes": 0,
        }
    point = successes / n
    denominator = 1.0 + (z * z) / n
    centre = (point + (z * z) / (2.0 * n)) / denominator
    half = (
        z
        * math.sqrt(point * (1.0 - point) / n + (z * z) / (4.0 * n * n))
        / denominator
    )
    return {
        "point": point,
        "lower": max(0.0, centre - half),
        "upper": min(1.0, centre + half),
        "n": n,
        "successes": successes,
    }


def _check_id(scenario_id: str, check_name: str) -> str:
    return f"{scenario_id}|{check_name}"


def _reported_ids(scenario_id: str, result: VerificationResult) -> set[str]:
    return {
        _check_id(scenario_id, check.check)
        for check in result.checks
        if check.status in {"FAIL", "REVISE"}
    }


def _audited_ids(scenario_id: str, result: VerificationResult) -> set[str]:
    return {_check_id(scenario_id, check.check) for check in result.checks}


@dataclass
class FaultRun:
    scenario_id: str
    fault_id: str
    expected_ids: set[str]
    reported_ids: set[str]
    audited_ids: set[str]
    status: str
    checks: list


def _run_fault(scenario: Scenario, fault: Fault) -> FaultRun:
    mutated = fault.mutate(scenario)
    _assert_deterministic_text(mutated)
    result = _run_verifier(mutated)
    expected = {
        _check_id(scenario.scenario_id, name)
        for name in fault.expected_checks(scenario)
    }
    return FaultRun(
        scenario_id=scenario.scenario_id,
        fault_id=fault.fault_id,
        expected_ids=expected,
        reported_ids=_reported_ids(scenario.scenario_id, result),
        audited_ids=_audited_ids(scenario.scenario_id, result),
        status=result.status,
        checks=result.checks,
    )


def _metrics_for(runs: list[FaultRun], clean_flags: dict[str, set[str]]) -> dict:
    injected = {identifier for run in runs for identifier in run.expected_ids}
    reported = {identifier for run in runs for identifier in run.reported_ids}
    audited = {identifier for run in runs for identifier in run.audited_ids}
    metrics = detection_metrics(injected, reported, audited)
    detected = injected & reported
    undetected = sorted(injected - reported)
    collateral = sorted(
        identifier
        for run in runs
        for identifier in (run.reported_ids - run.expected_ids - clean_flags[run.scenario_id])
    )
    return {
        "n_runs": len(runs),
        "n_expected_injections": len(injected),
        "n_detected": len(detected),
        "n_undetected": len(undetected),
        "n_collateral_flags": len(collateral),
        "detection_metrics": metrics,
        "recall_wilson_95ci": wilson_interval(len(detected), len(injected)),
        "undetected": undetected,
        "collateral_flags": sorted(set(collateral)),
    }


def evaluate(scenarios: list[Scenario], faults: list[Fault]) -> dict:
    if not scenarios:
        raise EvaluationError("at least one clean scenario is required")
    missing_faults = set(REQUIRED_FAULT_IDS) - {fault.fault_id for fault in faults}
    if missing_faults:
        raise EvaluationError(f"fault catalogue is missing: {sorted(missing_faults)}")

    clean_results: dict[str, VerificationResult] = {}
    clean_flags: dict[str, set[str]] = {}
    for scenario in scenarios:
        _assert_deterministic_text(scenario)
        result = _run_verifier(scenario)
        clean_results[scenario.scenario_id] = result
        clean_flags[scenario.scenario_id] = _reported_ids(scenario.scenario_id, result)

    runs_by_fault: dict[str, list[FaultRun]] = {fault.fault_id: [] for fault in faults}
    for fault in faults:
        for scenario in scenarios:
            runs_by_fault[fault.fault_id].append(_run_fault(scenario, fault))

    all_runs = [run for values in runs_by_fault.values() for run in values]
    per_fault = {
        fault.fault_id: _metrics_for(runs_by_fault[fault.fault_id], clean_flags)
        for fault in faults
    }
    overall = _metrics_for(all_runs, clean_flags)

    clean_reported = {
        identifier for values in clean_flags.values() for identifier in values
    }
    clean_audited = {
        identifier
        for scenario_id, result in clean_results.items()
        for identifier in _audited_ids(scenario_id, result)
    }
    clean_metrics = detection_metrics(set(), clean_reported, clean_audited)

    clean_rows = []
    for scenario in scenarios:
        result = clean_results[scenario.scenario_id]
        flagged = [
            {
                "check": check.check,
                "status": check.status,
                "reason": check.reason,
            }
            for check in result.checks
            if check.status in {"FAIL", "REVISE"}
        ]
        clean_rows.append({
            "scenario_id": scenario.scenario_id,
            "status": result.status,
            "audited_checks": len(result.checks),
            "flagged_checks": flagged,
            "flag_count": len(flagged),
        })

    fault_rows = []
    for fault in faults:
        row = per_fault[fault.fault_id]
        expected_by_scenario = {
            scenario.scenario_id: sorted(fault.expected_checks(scenario))
            for scenario in scenarios
        }
        run_rows = []
        for run in runs_by_fault[fault.fault_id]:
            run_rows.append({
                "scenario_id": run.scenario_id,
                "status": run.status,
                "expected_checks": sorted(run.expected_ids),
                "reported_checks": sorted(run.reported_ids),
                "detected_checks": sorted(run.expected_ids & run.reported_ids),
                "undetected_checks": sorted(run.expected_ids - run.reported_ids),
                "collateral_checks": sorted(
                    run.reported_ids - run.expected_ids - clean_flags[run.scenario_id]
                ),
            })
        fault_rows.append({
            "fault_id": fault.fault_id,
            "description": fault.description,
            "expected_checks_by_scenario": expected_by_scenario,
            "runs": run_rows,
            **row,
        })

    return {
        "clean_controls": {
            "n": len(scenarios),
            "status_pass_count": sum(
                1 for result in clean_results.values() if result.status == "PASS"
            ),
            "flag_count": sum(len(flags) for flags in clean_flags.values()),
            "false_positive_rate": clean_metrics["false_positive_rate"],
            "detection_metrics": clean_metrics,
            "scenarios": clean_rows,
        },
        "fault_results": fault_rows,
        "overall": overall,
    }


# ------------------------------------------------------------------------ report
def _format_ratio(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def _format_interval(interval: dict) -> str:
    if interval["point"] is None:
        return "n/a (n=0)"
    return (
        f"{interval['point']:.4f} "
        f"[{interval['lower']:.4f}, {interval['upper']:.4f}] "
        f"(n={interval['n']}, k={interval['successes']})"
    )


def build_result_document(
    *,
    analysis_id: str,
    generated_at: str,
    provenance: dict,
    scenarios: list[Scenario],
    faults: list[Fault],
    evaluation: dict,
) -> dict:
    overall = evaluation["overall"]
    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_id": analysis_id,
        "generated_at_utc": generated_at,
        "provenance": provenance,
        "design": {
            "deterministic": True,
            "seed": DEFAULT_SEED,
            "randomness_used": False,
            "id_convention": ID_CONVENTION,
            "target_career_id": TARGET_CAREER_ID,
            "n_scenarios": len(scenarios),
            "n_faults": len(faults),
            "n_clean_controls": len(scenarios),
            "n_fault_runs": overall["n_runs"],
            "n_expected_injections": overall["n_expected_injections"],
            "scenario_ids": [scenario.scenario_id for scenario in scenarios],
            "faults": [
                {
                    "fault_id": fault.fault_id,
                    "description": fault.description,
                    "expected_checks_by_scenario": {
                        scenario.scenario_id: sorted(fault.expected_checks(scenario))
                        for scenario in scenarios
                    },
                }
                for fault in faults
            ],
            "semantic_review": {
                "status": SEMANTIC_NOT_EVALUATED,
                "reason": (
                    "All fixtures use deterministic fallback text, so the "
                    "semantic reviewer is not required. No live LLM call was made."
                ),
                "check_name": "semantic.occupational_claims",
            },
            "verifier_modified": False,
            "llm_calls": 0,
            "database_calls": 0,
        },
        "clean_controls": evaluation["clean_controls"],
        "fault_results": evaluation["fault_results"],
        "overall": overall,
        "limitations": [
            (
                "Detection is measured with the real deterministic verifier, which "
                "recomputes the same outputs with the same functions; high recall for "
                "tampering is expected by construction, not evidence of genuine "
                "semantic capability."
            ),
            (
                "The scenarios are synthetic offline unit fixtures over two careers; "
                "they are not a sample of production candidate profiles."
            ),
            (
                "Evidence faults are injected at the effective-evidence boundary "
                "because the verifier's evidence checks operate on that view."
            ),
            (
                "Semantic occupational-claim review was not evaluated: "
                f"{SEMANTIC_NOT_EVALUATED}."
            ),
            (
                "A false positive is counted only from unmutated clean controls; "
                "extra flags on a mutated run are reported separately as collateral."
            ),
        ],
    }


def build_markdown(document: dict) -> str:
    design = document["design"]
    clean = document["clean_controls"]
    overall = document["overall"]
    provenance = document["provenance"]
    lines = [
        "# Verification Agent fault-injection evaluation",
        "",
        f"- **analysis_id:** `{document['analysis_id']}`",
        f"- **generated_at_utc:** `{document['generated_at_utc']}`",
        f"- **git_commit:** `{provenance.get('git_commit')}`",
        f"- **git_dirty:** `{provenance.get('git_dirty')}`",
        f"- **git_dirty_file_count:** {provenance.get('git_dirty_file_count')}",
        "",
        "## Design",
        "",
        f"- **n scenarios:** {design['n_scenarios']}",
        f"- **n faults:** {design['n_faults']}",
        f"- **n fault runs (scenarios x faults):** {design['n_fault_runs']}",
        f"- **n clean controls:** {design['n_clean_controls']}",
        f"- **n expected injections:** {design['n_expected_injections']}",
        f"- **ID convention:** `{design['id_convention']}`",
        f"- **target career:** `{design['target_career_id']}`",
        f"- **seed:** {design['seed']} (fixed; no randomness is used)",
        "",
        "### Scenarios",
        "",
        *[f"- `{scenario_id}`" for scenario_id in design["scenario_ids"]],
        "",
        "### Fault catalogue",
        "",
        "| fault_id | description |",
        "|---|---|",
        *[
            f"| `{fault['fault_id']}` | {fault['description']} |"
            for fault in design["faults"]
        ],
        "",
        "## Semantic review",
        "",
        f"- **status:** {design['semantic_review']['status']}",
        f"- **reason:** {design['semantic_review']['reason']}",
        "",
        "## Clean controls",
        "",
        f"- **n:** {clean['n']}",
        f"- **PASS count:** {clean['status_pass_count']}",
        f"- **flagged checks:** {clean['flag_count']}",
        f"- **clean-control false-positive rate:** "
        f"{_format_ratio(clean['false_positive_rate'])}",
        "",
        "| scenario | status | audited checks | flagged checks |",
        "|---|---|---|---|",
        *[
            f"| `{row['scenario_id']}` | {row['status']} | "
            f"{row['audited_checks']} | {row['flag_count']} |"
            for row in clean["scenarios"]
        ],
        "",
        "## Overall detection",
        "",
        "| metric | value |",
        "|---|---|",
        f"| n fault runs | {overall['n_runs']} |",
        f"| n expected injections | {overall['n_expected_injections']} |",
        f"| detected | {overall['n_detected']} |",
        f"| undetected | {overall['n_undetected']} |",
        f"| detection recall | {_format_ratio(overall['detection_metrics']['detection_recall'])} |",
        f"| recall Wilson 95% CI | {_format_interval(overall['recall_wilson_95ci'])} |",
        f"| detection precision | {_format_ratio(overall['detection_metrics']['detection_precision'])} |",
        f"| clean-control false-positive rate | {_format_ratio(clean['false_positive_rate'])} |",
        f"| collateral flags | {overall['n_collateral_flags']} |",
        f"| tp / fp / fn | {overall['detection_metrics']['tp']} / "
        f"{overall['detection_metrics']['fp']} / {overall['detection_metrics']['fn']} |",
        "",
        "## Per-fault results",
        "",
        "| fault_id | runs | injections | detected | recall | recall Wilson 95% CI | precision | collateral | undetected |",
        "|---|---|---|---|---|---|---|---|---|",
        *[
            f"| `{row['fault_id']}` | {row['n_runs']} | "
            f"{row['n_expected_injections']} | {row['n_detected']} | "
            f"{_format_ratio(row['detection_metrics']['detection_recall'])} | "
            f"{_format_interval(row['recall_wilson_95ci'])} | "
            f"{_format_ratio(row['detection_metrics']['detection_precision'])} | "
            f"{row['n_collateral_flags']} | {row['n_undetected']} |"
            for row in document["fault_results"]
        ],
        "",
        "## Undetected faults",
        "",
        *(
            [f"- `{identifier}`" for identifier in overall["undetected"]]
            if overall["undetected"] else ["- None."]
        ),
        "",
        "## Collateral flags",
        "",
        *(
            [f"- `{identifier}`" for identifier in overall["collateral_flags"]]
            if overall["collateral_flags"] else ["- None."]
        ),
        "",
        "## Limitations",
        "",
        *[f"- {item}" for item in document["limitations"]],
        "",
        "## Input provenance (SHA-256)",
        "",
        "| input | sha256 |",
        "|---|---|",
        *[
            f"| `{name}` | `{digest}` |"
            for name, digest in sorted(provenance["input_sha256"].items())
        ],
        "",
    ]
    return "\n".join(lines)


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _default_analysis_id(now: dt.datetime) -> str:
    return f"{now.strftime('%Y%m%dT%H%M%SZ')}_{DEFAULT_ANALYSIS_PREFIX}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=REPO_ROOT / "backend/artifacts/evaluation",
        help="Parent directory for the analysis folder.",
    )
    parser.add_argument(
        "--analysis-id",
        default=None,
        help="Explicit analysis folder name; existing folders are never overwritten.",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)

    try:
        if args.seed != DEFAULT_SEED:
            raise EvaluationError(
                f"this harness is deterministic and only supports seed {DEFAULT_SEED}"
            )
        now = _utc_now()
        generated_at = now.isoformat().replace("+00:00", "Z")
        analysis_id = args.analysis_id or _default_analysis_id(now)
        if not analysis_id.strip() or any(separator in analysis_id for separator in ("/", "\\")):
            raise EvaluationError("analysis_id must be a non-empty folder name")

        input_hashes = hash_input_files((REPO_ROOT / name for name in INPUT_FILES))
        provenance = {
            **collect_git_provenance(),
            "repo_root": _display_path(REPO_ROOT),
            "input_sha256": input_hashes,
        }

        scenarios = build_scenarios()
        faults = build_fault_catalogue()
        evaluation = evaluate(scenarios, faults)
        document = build_result_document(
            analysis_id=analysis_id,
            generated_at=generated_at,
            provenance=provenance,
            scenarios=scenarios,
            faults=faults,
            evaluation=evaluation,
        )
        target = args.output_root / analysis_id
        _atomic_directory_write(target, {
            "results.json": json.dumps(document, ensure_ascii=False, indent=2) + "\n",
            "results.md": build_markdown(document),
        })
    except EvaluationError as exc:
        print(json.dumps({
            "status": "REFUSED",
            "error_type": type(exc).__name__,
            "message": str(exc),
        }, ensure_ascii=False, indent=2))
        return 2
    except Exception as exc:  # noqa: BLE001 - fail closed with a clear message
        print(json.dumps({
            "status": "ERROR",
            "error_type": type(exc).__name__,
            "message": str(exc),
        }, ensure_ascii=False, indent=2))
        return 1

    print(json.dumps({
        "status": "written",
        "analysis_id": analysis_id,
        "output_directory": _display_path(target),
        "n_scenarios": len(scenarios),
        "n_faults": len(faults),
        "n_fault_runs": evaluation["overall"]["n_runs"],
        "n_expected_injections": evaluation["overall"]["n_expected_injections"],
        "detection_recall": evaluation["overall"]["detection_metrics"]["detection_recall"],
        "detection_precision": evaluation["overall"]["detection_metrics"]["detection_precision"],
        "undetected": evaluation["overall"]["n_undetected"],
        "collateral_flags": evaluation["overall"]["n_collateral_flags"],
        "clean_control_false_positive_rate": evaluation["clean_controls"]["false_positive_rate"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
