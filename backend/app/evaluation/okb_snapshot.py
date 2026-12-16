"""Immutable, batch-scoped OKB snapshot views.

The experiment must not issue fresh retrieval queries during inference.  All
records consumed by the baseline, deterministic, and verification paths are
materialised once from the canonical snapshot rows and exposed through the
same read-only interface as ``retrieval_service``.  This module performs no
database access and never modifies the source records.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.schemas.retrieval import (
    CareerOut,
    CareerSkillOut,
    EvidenceItem,
    OccupationalContextOut,
    OccupationCompetencyOut,
    OccupationOut,
    OccupationSourceMappingOut,
    ProvenanceOut,
    SkillOut,
    TaskOut,
    TechnologyOut,
)

VIEW_SCHEMA = "okb_snapshot_views/1.0"


def _rows(rows: Mapping[str, Any], component: str) -> list[dict[str, Any]]:
    value = rows.get(component, [])
    return [dict(row) for row in value if isinstance(row, Mapping)] if isinstance(value, list) else []


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _optional_text(value: Any) -> str | None:
    return None if value is None else str(value)


def _optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _provenance(row: Mapping[str, Any]) -> ProvenanceOut | None:
    provenance_id = row.get("provenance_id")
    if not provenance_id:
        return None
    return ProvenanceOut(
        provenance_id=str(provenance_id),
        source_name=_text(row.get("source_name")),
        document_id=_text(row.get("document_id")),
        document_title=_text(row.get("document_title")),
        version_or_year=_text(row.get("version_or_year")),
        page_or_section=_optional_text(row.get("page_or_section")),
        url=_optional_text(row.get("url")),
        source_type=_text(row.get("source_type")),
        scope_note=_optional_text(row.get("scope_note")),
    )


def build_snapshot_views(rows: Mapping[str, Any]) -> dict[str, Any]:
    """Materialise every retrieval-shaped view from canonical snapshot rows."""
    career_rows = [_text(row.get("career_id")) for row in _rows(rows, "careers") if row.get("career_id")]
    career_records = [
        CareerOut(
            career_id=_text(row.get("career_id")),
            canonical_name=_text(row.get("canonical_name")),
            domain=_text(row.get("domain")),
        ).model_dump()
        for row in _rows(rows, "careers")
        if row.get("career_id") is not None
    ]
    career_ids = list(dict.fromkeys(career_rows))

    skill_records = [
        SkillOut(
            skill_id=_text(row.get("skill_id")),
            canonical_name=_text(row.get("canonical_name")),
            skill_group_id=_text(row.get("skill_group_id")),
            status=_text(row.get("status")),
        ).model_dump()
        for row in _rows(rows, "skills")
        if row.get("skill_id") is not None
    ]
    skills_by_id = {row["skill_id"]: row for row in skill_records}

    occupations_by_id = {
        _text(row.get("occupation_id")): OccupationOut(
            occupation_id=_text(row.get("occupation_id")),
            canonical_name=_text(row.get("canonical_name")),
            classification=_text(row.get("classification")),
        )
        for row in _rows(rows, "occupations")
        if row.get("occupation_id") is not None
    }

    provenance_by_id: dict[str, dict[str, Any]] = {}
    for row in _rows(rows, "provenance"):
        item = _provenance(row)
        if item is not None:
            provenance_by_id[item.provenance_id] = item.model_dump()

    career_skill_records: dict[str, list[dict[str, Any]]] = {}
    for row in _rows(rows, "career_skills"):
        career_id = row.get("career_id")
        skill_id = row.get("skill_id")
        if career_id is None or skill_id is None or str(skill_id) not in skills_by_id:
            continue
        item = CareerSkillOut(
            relationship_id=_text(row.get("relationship_id")),
            skill=SkillOut(**skills_by_id[str(skill_id)]),
            evidence_class=_text(row.get("evidence_class")),
            confidence=_text(row.get("confidence")),
            mapping_method=_text(row.get("mapping_method")),
            evidence_source_text=_text(row.get("evidence_source")),
        ).model_dump()
        career_skill_records.setdefault(str(career_id), []).append(item)

    occupation_ids_by_career: dict[str, list[str]] = {}
    for row in _rows(rows, "career_occupations"):
        career_id, occupation_id = row.get("career_id"), row.get("occupation_id")
        if career_id is None or occupation_id is None:
            continue
        ids = occupation_ids_by_career.setdefault(str(career_id), [])
        if str(occupation_id) not in ids:
            ids.append(str(occupation_id))

    standards_by_id = {
        _text(row.get("standard_id")): _text(row.get("title"))
        for row in _rows(rows, "skkni_standards")
        if row.get("standard_id") is not None
    }
    units_by_standard: dict[str, list[dict[str, Any]]] = {}
    for row in _rows(rows, "competency_units"):
        standard_id = row.get("standard_id")
        if standard_id is None:
            continue
        units_by_standard.setdefault(str(standard_id), []).append({
            "unit_id": _text(row.get("unit_id")),
            "code": _text(row.get("code")),
            "title": _text(row.get("title")),
            "standard_id": str(standard_id),
        })

    tasks_by_occupation: dict[str, list[dict[str, Any]]] = {}
    for row in _rows(rows, "tasks"):
        occupation_id = row.get("occupation_id")
        if occupation_id is None:
            continue
        tasks_by_occupation.setdefault(str(occupation_id), []).append(
            TaskOut(
                task_id=_text(row.get("task_id")),
                task_description=_text(row.get("task_description")),
                task_category=_text(row.get("task_category")),
                importance=_optional_float(row.get("importance")),
                source=_text(row.get("source")),
                source_code=_optional_text(row.get("source_code")),
                source_period=_optional_int(row.get("source_period")),
                geography=_optional_text(row.get("geography")),
            ).model_dump()
        )

    technologies_by_occupation: dict[str, list[dict[str, Any]]] = {}
    for row in _rows(rows, "technologies"):
        occupation_id = row.get("occupation_id")
        if occupation_id is None:
            continue
        technologies_by_occupation.setdefault(str(occupation_id), []).append(
            TechnologyOut(
                technology_id=_text(row.get("technology_id")),
                technology_name=_text(row.get("technology_name")),
                technology_type=_text(row.get("technology_type")),
                frequency_pct=_optional_float(row.get("frequency_pct")),
                source=_text(row.get("source")),
                source_period=_optional_int(row.get("source_period")),
                geography=_optional_text(row.get("geography")),
                evidence_note=_optional_text(row.get("evidence_note")),
            ).model_dump()
        )

    mappings_by_occupation: dict[str, list[dict[str, Any]]] = {}
    for row in _rows(rows, "occupation_source_mapping"):
        occupation_id = row.get("occupation_id")
        if occupation_id is None:
            continue
        mapping = OccupationSourceMappingOut(
            mapping_id=_text(row.get("mapping_id")),
            source_name=_text(row.get("source_name")),
            source_code=_text(row.get("source_code")),
            source_title=_optional_text(row.get("source_title")),
            source_scope=_optional_text(row.get("source_scope")),
            confidence=_text(row.get("confidence")),
            mapping_basis=_text(row.get("mapping_basis")),
            provenance=provenance_by_id.get(str(row.get("provenance_id")))
            if row.get("provenance_id") else None,
        ).model_dump()
        mappings_by_occupation.setdefault(str(occupation_id), []).append(mapping)

    evidence_records: dict[str, list[dict[str, Any]]] = {}
    for row in _rows(rows, "skill_source_evidence"):
        skill_id = row.get("skill_id")
        if skill_id is None:
            continue
        item = EvidenceItem(
            granularity="skill-level",
            source_name=_text(row.get("source_name")),
            reference=_text(row.get("source_reference")),
            confidence=_optional_text(row.get("confidence")),
            evidence_type=_optional_text(row.get("evidence_type")),
            provenance=provenance_by_id.get(str(row.get("provenance_id")))
            if row.get("provenance_id") else None,
            mapping_basis=_optional_text(row.get("mapping_basis")),
        ).model_dump()
        evidence_records.setdefault(str(skill_id), []).append(item)
    for row in _rows(rows, "career_skills"):
        skill_id, career_id = row.get("skill_id"), row.get("career_id")
        if skill_id is None or career_id is None:
            continue
        item = EvidenceItem(
            granularity="career-skill-level",
            source_name=f"career:{career_id}",
            reference=_text(row.get("evidence_source")),
            confidence=_optional_text(row.get("confidence")),
            evidence_type=None,
            provenance=None,
            mapping_basis=None,
        ).model_dump()
        evidence_records.setdefault(str(skill_id), []).append(item)

    occupation_competencies: dict[str, dict[str, Any]] = {}
    for row in _rows(rows, "occupation_competencies"):
        occupation_id, standard_id = row.get("occupation_id"), row.get("standard_id")
        if occupation_id is None or standard_id is None:
            continue
        key = f"{occupation_id}::{standard_id}"
        if key not in occupation_competencies:
            occupation_competencies[key] = OccupationCompetencyOut(
                standard_id=str(standard_id),
                standard_title=standards_by_id.get(str(standard_id), ""),
                mapping_confidence=_text(row.get("mapping_confidence")),
                units=[],
            ).model_dump()
        for unit in units_by_standard.get(str(standard_id), []):
            if unit not in occupation_competencies[key]["units"]:
                occupation_competencies[key]["units"].append(unit)

    context_records: dict[str, dict[str, Any]] = {}
    for career_id in career_ids:
        career = next(
            (row for row in career_records if row["career_id"] == career_id),
            None,
        )
        if career is None:
            continue
        occupation_ids = occupation_ids_by_career.get(career_id, [])
        occupations = [
            occupations_by_id[oid].model_dump()
            for oid in occupation_ids if oid in occupations_by_id
        ]
        competencies: dict[str, dict[str, Any]] = {}
        tasks: dict[str, list[dict[str, Any]]] = {}
        technologies: dict[str, list[dict[str, Any]]] = {}
        mappings: dict[str, list[dict[str, Any]]] = {}
        for oid in occupation_ids:
            for row in _rows(rows, "occupation_competencies"):
                sid = row.get("standard_id")
                if str(row.get("occupation_id")) == oid and sid is not None and str(sid) not in competencies:
                    competency = occupation_competencies.get(f"{oid}::{sid}")
                    if competency is not None:
                        competencies[str(sid)] = competency
            tasks[oid] = tasks_by_occupation.get(oid, [])
            technologies[oid] = technologies_by_occupation.get(oid, [])
            mappings[oid] = mappings_by_occupation.get(oid, [])
        context_records[career_id] = OccupationalContextOut(
            career=CareerOut(**career),
            occupations=[OccupationOut(**row) for row in occupations],
            career_skills=[CareerSkillOut(**row) for row in career_skill_records.get(career_id, [])],
            competencies=[OccupationCompetencyOut(**row) for row in competencies.values()],
            tasks={oid: [TaskOut(**row) for row in value] for oid, value in tasks.items()},
            technologies={oid: [TechnologyOut(**row) for row in value] for oid, value in technologies.items()},
            source_mappings={
                oid: [OccupationSourceMappingOut(**row) for row in value]
                for oid, value in mappings.items()
            },
        ).model_dump()

    return {
        "schema": VIEW_SCHEMA,
        "careers": career_records,
        "skills": skill_records,
        "career_skills": career_skill_records,
        "occupational_contexts": context_records,
        "skill_evidence": evidence_records,
    }


class SnapshotRetrieval:
    """Read-only retrieval interface backed exclusively by a frozen snapshot."""

    def __init__(self, views: Mapping[str, Any]):
        self._views = dict(views)
        if self._views.get("schema") != VIEW_SCHEMA:
            raise ValueError("unsupported OKB snapshot view schema")

    def get_all_careers(self) -> list[CareerOut]:
        return [CareerOut(**row) for row in self._views.get("careers", [])]

    def list_all_careers(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._views.get("careers", [])]

    def get_career(self, career_id: str) -> CareerOut | None:
        for row in self._views.get("careers", []):
            if row.get("career_id") == career_id:
                return CareerOut(**row)
        return None

    def get_all_skills(self) -> list[SkillOut]:
        return [SkillOut(**row) for row in self._views.get("skills", [])]

    def get_career_skills(self, career_id: str) -> list[CareerSkillOut]:
        return [
            CareerSkillOut(**row)
            for row in self._views.get("career_skills", {}).get(career_id, [])
        ]

    def get_all_career_skills(self) -> dict[str, list[CareerSkillOut]]:
        return {
            career_id: [CareerSkillOut(**row) for row in rows]
            for career_id, rows in self._views.get("career_skills", {}).items()
        }

    def get_skill_evidence(self, skill_id: str) -> list[EvidenceItem]:
        return [
            EvidenceItem(**row)
            for row in self._views.get("skill_evidence", {}).get(skill_id, [])
        ]

    def get_occupational_context(self, career_id: str) -> OccupationalContextOut | None:
        row = self._views.get("occupational_contexts", {}).get(career_id)
        return OccupationalContextOut(**row) if row is not None else None
