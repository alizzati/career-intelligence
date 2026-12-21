from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import posixpath
import re
import sys
import tempfile
import threading
import time
import uuid
import zipfile
import xml.etree.ElementTree as ET
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from app.agents.llm_client import GeminiClient
from app.agents.llm_observation import BUNDLE_INPUT_STAGE
from app.evaluation.baseline_inference import (
    CareerOutputLabel,
    FrozenProfileBundle,
    FrozenProfileBundleExtractor,
)
from app.evaluation.configurations import (
    CANONICAL_SKILL_GAP_CONFIGURATIONS,
    FROZEN_MAX_VERIFICATION_REVISIONS,
    assert_frozen_revision_limit,
    get_configuration,
)
from app.evaluation.evaluator import evaluate_case, evaluate_report
from app.evaluation.experiment_store import ExperimentStore
from app.evaluation.runner import (
    ALL_CONFIGURATIONS,
    ExperimentRunner,
    LLMCallProvenance,
    fingerprint_bundle,
)
from app.evaluation.schemas import (
    CareerRelevanceLabel,
    EvaluationCase,
    EvaluationReferences,
    RecommendationPrediction,
    RecommendationReference,
)
from app.inspection.recorder import sha256_text
from app.evaluation.subset_selection import SUBSET_SIZE
from app.services.cv_text_extraction_service import CVTextExtractor
from app.services.pii_redaction_service import redact_pii
from sqlalchemy import text as sql_text


REPO_ROOT = Path(__file__).resolve().parents[3]
REDACTION_PIPELINE_VERSION = "pii_redaction/1.0"
DEFAULT_CROSSWALK = REPO_ROOT / "docs/experiments/candidate_cv_career_crosswalk_draft.csv"
# Single authoritative ground-truth workbook for the entire ablation. Every
# configuration's evaluator-only reference labels derive from this one file.
AUTHORITATIVE_GROUND_TRUTH_WORKBOOK = (
    REPO_ROOT / "data/ground_truth/Candidate_Profiles_Data.xlsx"
)
DEFAULT_WORKBOOK = AUTHORITATIVE_GROUND_TRUTH_WORKBOOK
DEFAULT_CV_ROOT = REPO_ROOT / "frontend/dignostic_testing/input_cvs"
DEFAULT_OKB_WORKBOOK = REPO_ROOT / "data/occupational_knowledge_base_verified_v1_0.xlsx"
DEFAULT_SUBSET_CROSSWALK = REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.csv"
DEFAULT_SUBSET_MANIFEST = REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.manifest.json"
EXPECTED_CANDIDATES = 43
ANNOTATORS = ("annotator_1", "annotator_2")
ALLOWED_DATABASE = "career_intelligence_e2e_test"
ALLOWED_DATABASE_HOST = "localhost"
ALLOWED_DATABASE_PORT = 5433
DATABASE_OPT_IN = "CAREER_E2E_ISOLATED_DB_OK"
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}
XLSX_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
XLSX_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"


class BatchValidationError(ValueError):
    """The crosswalk, input files, or run contract is invalid."""


class BatchSafetyError(RuntimeError):
    """Live execution failed a database or LLM opt-in gate."""


@dataclass
class CleanupObservability:
    """Sanitized, explicit outcome of synthetic-user cleanup for one candidate."""

    status: str = "not_applicable"
    verified: bool = False
    error_type: str | None = None
    completed_at: str | None = None
    run_id: str | None = None

    def to_fields(self) -> dict[str, Any]:
        return {
            "cleanup_status": self.status,
            "cleanup_verified": self.verified,
            "cleanup_error_type": self.error_type,
            "cleanup_completed_at": self.completed_at,
            "cleanup_run_id": self.run_id,
        }


def _cleanup_observability(scope: Any) -> CleanupObservability:
    state = getattr(scope, "cleanup_observability", None)
    return state if isinstance(state, CleanupObservability) else CleanupObservability()


def _safe_cleanup_error_type(exc: BaseException | None = None) -> str:
    if exc is None:
        return "SyntheticUserCleanupUnverified"
    name = re.sub(r"[^A-Za-z0-9_]", "", type(exc).__name__)[:80]
    return name or "SyntheticUserCleanupError"


def _safe_diagnostic_text(
    value: Any, *, allow_dots: bool = False, fallback: str = "unknown", limit: int = 120
) -> str:
    """Keep only structural identifier characters; never return arbitrary text."""
    if value is None:
        return fallback
    pattern = r"[^A-Za-z0-9_.]" if allow_dots else r"[^A-Za-z0-9_]"
    cleaned = re.sub(pattern, "", str(value))[:limit]
    return cleaned or fallback


def _sanitized_exception_origin(exc: BaseException, stage: str | None) -> dict[str, Any]:
    """Return sanitized origin metadata without retaining exception text."""
    trace = exc.__traceback__
    last_trace = None
    last_frame = None
    while trace is not None:
        last_trace = trace
        last_frame = trace.tb_frame
        trace = trace.tb_next

    filename = "unknown"
    if last_frame is not None and last_frame.f_code.co_filename:
        raw_filename = last_frame.f_code.co_filename
        try:
            relative = Path(raw_filename).resolve().relative_to(REPO_ROOT.resolve())
            filename = relative.as_posix()
        except (OSError, ValueError):
            filename = Path(raw_filename).name or "unknown"

    return {
        "exception_type": _safe_diagnostic_text(
            type(exc).__name__, fallback="UnknownException", limit=80
        ),
        "exception_module": _safe_diagnostic_text(
            getattr(type(exc), "__module__", None), allow_dots=True, limit=120
        ),
        "exception_origin_filename": filename,
        "exception_origin_lineno": (
            int(last_trace.tb_lineno) if last_trace is not None else "unknown"
        ),
        "exception_origin_function": (
            _safe_diagnostic_text(last_frame.f_code.co_name, limit=120)
            if last_frame is not None else "unknown"
        ),
        "execution_stage": _safe_diagnostic_text(stage, limit=80) if stage else "unknown",
    }


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _declared_capabilities(configuration_id: str) -> dict[str, str]:
    configuration = get_configuration(configuration_id)
    return {
        "roadmap": "AVAILABLE" if configuration.uses_learning_roadmap else "NOT_APPLICABLE",
        "verification": (
            "AVAILABLE" if configuration.uses_verification_agent else "NOT_APPLICABLE"
        ),
        "okb_snapshot": (
            "REQUIRED" if configuration.uses_occupational_kb else "NOT_APPLICABLE"
        ),
    }


@dataclass(frozen=True)
class CandidateInput:
    candidate_id: str
    workbook_file: str
    cv_path: Path
    cv_sha256: str
    annotator_1: str
    annotator_1_career_id: str
    annotator_1_canonical_name: str
    annotator_1_mapping_status: str
    annotator_2: str
    annotator_2_career_id: str
    annotator_2_canonical_name: str
    annotator_2_mapping_status: str

    def reference(self, annotator: str) -> RecommendationReference:
        if annotator not in ANNOTATORS:
            raise ValueError(f"unknown annotator {annotator!r}")
        return RecommendationReference(
            profile_id=self.candidate_id,
            labels=[CareerRelevanceLabel(
                career_id=getattr(self, f"{annotator}_career_id"),
                relevance=1,
            )],
        )


def _column_number(cell_reference: str) -> int:
    match = re.match(r"[A-Z]+", cell_reference)
    if not match:
        raise BatchValidationError("workbook contains an invalid cell reference")
    value = 0
    for character in match.group(0):
        value = value * 26 + ord(character) - ord("A") + 1
    return value


def _xlsx_sheet_rows(
    path: Path,
    sheet_name: str,
    *,
    required_headers: set[str] | None = None,
) -> list[dict[str, str]]:
    """Read workbook cell values only; never opens or extracts a CV document."""
    try:
        with zipfile.ZipFile(path) as archive:
            workbook = ET.fromstring(archive.read("xl/workbook.xml"))
            relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            targets = {
                relation.attrib["Id"]: relation.attrib["Target"]
                for relation in relationships.findall(PKG_REL + "Relationship")
            }
            shared: list[str] = []
            if "xl/sharedStrings.xml" in archive.namelist():
                shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
                shared = [
                    "".join(text.text or "" for text in item.iter(XLSX_MAIN + "t"))
                    for item in shared_root.findall(XLSX_MAIN + "si")
                ]
            sheets = workbook.find(XLSX_MAIN + "sheets")
            sheet = next(
                item for item in (sheets if sheets is not None else [])
                if item.attrib.get("name") == sheet_name
            )
            target = targets[sheet.attrib[XLSX_REL + "id"]]
            member = posixpath.normpath(
                target.lstrip("/") if target.startswith("/")
                else posixpath.join("xl", target)
            )
            root = ET.fromstring(archive.read(member))
    except (OSError, KeyError, StopIteration, zipfile.BadZipFile, ET.ParseError) as exc:
        raise BatchValidationError(
            f"cannot read workbook sheet {sheet_name!r}: {type(exc).__name__}"
        ) from None

    rows = root.findall(".//" + XLSX_MAIN + "sheetData/" + XLSX_MAIN + "row")

    def cell_text(cell: ET.Element) -> str:
        value = cell.find(XLSX_MAIN + "v")
        if cell.attrib.get("t") == "s" and value is not None:
            try:
                return shared[int(value.text or "")]
            except (ValueError, IndexError):
                raise BatchValidationError("workbook has an invalid shared-string index") from None
        if cell.attrib.get("t") == "inlineStr":
            return "".join(text.text or "" for text in cell.iter(XLSX_MAIN + "t"))
        return value.text if value is not None and value.text else ""

    parsed = [
        { _column_number(cell.attrib["r"]): cell_text(cell) for cell in row.findall(XLSX_MAIN + "c") }
        for row in rows
    ]
    required = required_headers or {"user_id", "file", "annotator_1", "annotator_2"}
    header_index = next(
        (
            index for index, row in enumerate(parsed)
            if required.issubset({value.strip() for value in row.values()})
        ),
        None,
    )
    if header_index is None:
        raise BatchValidationError(f"sheet {sheet_name!r} lacks the required headers")
    header = {column: value.strip() for column, value in parsed[header_index].items()}
    result = []
    for row in parsed[header_index + 1:]:
        record = {
            header[column]: value.strip()
            for column, value in row.items()
            if column in header and header[column]
        }
        if any(record.get(field) for field in required):
            result.append(record)
    return result


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _validate_mapping(row: dict[str, str], label_key: str) -> None:
    label = row[label_key]
    career_id = row[f"{label_key}_career_id"]
    canonical_name = row[f"{label_key}_canonical_name"]
    status = row[f"{label_key}_mapping_status"]
    if status not in {"EXACT", "ALIAS"}:
        raise BatchValidationError(f"{label_key} has unresolved mapping for {row['candidate_id']}")
    if not re.fullmatch(r"C(?:0[1-9]|10)", career_id):
        raise BatchValidationError(f"{label_key} maps outside the frozen 10-career IDs")
    if label == "Cybersecurity Analyst":
        if (career_id, canonical_name, status) != (
            "C09", "Cybersecurity Engineer/Analyst", "ALIAS",
        ):
            raise BatchValidationError("Cybersecurity Analyst must remain the C09 evaluation alias")
    elif status != "EXACT" or label != canonical_name:
        raise BatchValidationError(f"{label_key} must retain its exact frozen-name mapping")


def load_candidate_manifest(
    crosswalk_path: str | Path = DEFAULT_CROSSWALK,
    workbook_path: str | Path = DEFAULT_WORKBOOK,
    cv_root: str | Path = DEFAULT_CV_ROOT,
    *,
    expected_count: int = EXPECTED_CANDIDATES,
    allow_subset: bool = False,
) -> list[CandidateInput]:
    """Validate workbook rows, crosswalk labels, unique paths, and content hashes.

    ``allow_subset`` validates a frozen subset crosswalk (for example the 12-CV
    ablation manifest): every subset row must still match its workbook row, but
    the crosswalk need not list all workbook candidates. The default keeps the
    original all-candidates contract.
    """
    crosswalk_path = Path(crosswalk_path)
    workbook_path = Path(workbook_path)
    root = Path(cv_root).resolve()
    workbook_rows = _xlsx_sheet_rows(workbook_path, "Candidates Overview")
    workbook_by_id: dict[str, dict[str, str]] = {}
    for row in workbook_rows:
        candidate_id = row.get("user_id", "").strip()
        if not candidate_id or candidate_id in workbook_by_id:
            raise BatchValidationError("workbook candidate identifiers must be present and unique")
        workbook_by_id[candidate_id] = row

    try:
        with crosswalk_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required_columns = {
                "candidate_id", "workbook_file", "proposed_cv_path", "cv_match_category",
                "cv_sha256", "annotator_1", "annotator_1_career_id",
                "annotator_1_canonical_name", "annotator_1_mapping_status",
                "annotator_2", "annotator_2_career_id", "annotator_2_canonical_name",
                "annotator_2_mapping_status",
            }
            if not reader.fieldnames or not required_columns.issubset(reader.fieldnames):
                raise BatchValidationError("crosswalk is missing required columns")
            crosswalk_rows = list(reader)
    except OSError as exc:
        raise BatchValidationError(f"cannot read crosswalk: {type(exc).__name__}") from None

    if allow_subset:
        if len(crosswalk_rows) != expected_count:
            raise BatchValidationError(
                f"expected {expected_count} crosswalk rows; found {len(crosswalk_rows)}"
            )
        if len(workbook_rows) < expected_count:
            raise BatchValidationError(
                f"workbook must contain at least {expected_count} candidate rows; "
                f"found {len(workbook_rows)}"
            )
    elif len(workbook_rows) != expected_count or len(crosswalk_rows) != expected_count:
        raise BatchValidationError(
            f"expected {expected_count} workbook and crosswalk rows; found "
            f"{len(workbook_rows)} and {len(crosswalk_rows)}"
        )
    ids = [row.get("candidate_id", "").strip() for row in crosswalk_rows]
    if any(not value for value in ids) or len(set(ids)) != len(ids):
        raise BatchValidationError("crosswalk candidate identifiers must be present and unique")
    if allow_subset:
        if not set(ids).issubset(workbook_by_id):
            raise BatchValidationError("crosswalk candidate IDs are not a subset of the workbook")
    elif set(ids) != set(workbook_by_id):
        raise BatchValidationError("crosswalk candidate IDs do not exactly match the workbook")

    seen_paths: set[Path] = set()
    mapping_by_label: dict[str, tuple[str, str, str]] = {}
    candidates: list[CandidateInput] = []
    for row in crosswalk_rows:
        row = {key: (value or "").strip() for key, value in row.items()}
        candidate_id = row["candidate_id"]
        workbook_row = workbook_by_id[candidate_id]
        if row["workbook_file"] != workbook_row.get("file", "").strip():
            raise BatchValidationError(f"workbook filename mismatch for {candidate_id}")
        for annotator in ANNOTATORS:
            if row[annotator] != workbook_row.get(annotator, "").strip():
                raise BatchValidationError(f"{annotator} label mismatch for {candidate_id}")
            _validate_mapping(row, annotator)
            mapping = (
                row[f"{annotator}_career_id"],
                row[f"{annotator}_canonical_name"],
                row[f"{annotator}_mapping_status"],
            )
            previous = mapping_by_label.setdefault(row[annotator], mapping)
            if previous != mapping:
                raise BatchValidationError(f"inconsistent mapping for label {row[annotator]!r}")

        if row["cv_match_category"] != "EXACT":
            raise BatchValidationError(f"unresolved CV match for {candidate_id}")
        declared_path = Path(row["proposed_cv_path"])
        if declared_path.is_absolute():
            raise BatchValidationError("crosswalk CV paths must be relative to the CV root")
        try:
            repo_relative_root = root.relative_to(REPO_ROOT)
        except ValueError:
            repo_relative_root = None
        if (
            repo_relative_root is not None
            and declared_path.parts[:len(repo_relative_root.parts)] == repo_relative_root.parts
        ):
            path = (REPO_ROOT / declared_path).resolve()
        else:
            path = (root / declared_path).resolve()
        try:
            contained = os.path.commonpath((str(root), str(path))) == str(root)
        except ValueError:
            contained = False
        if not contained:
            raise BatchValidationError(f"CV path escapes the configured root for {candidate_id}")
        if path in seen_paths:
            raise BatchValidationError(f"multiple candidates reference the same CV path: {declared_path}")
        seen_paths.add(path)
        if path.name != row["workbook_file"]:
            raise BatchValidationError(f"explicit workbook filename mismatch for {candidate_id}")
        if path.suffix.lower() not in {".pdf", ".txt", ".docx"} or not path.is_file():
            raise BatchValidationError(f"CV is missing or has an unsupported format for {candidate_id}")
        try:
            actual_hash = _sha256_file(path)
        except OSError as exc:
            raise BatchValidationError(f"CV is unreadable for {candidate_id}: {type(exc).__name__}") from None
        expected_hash = row["cv_sha256"].lower()
        if not re.fullmatch(r"[0-9a-f]{64}", expected_hash) or actual_hash != expected_hash:
            raise BatchValidationError(f"CV SHA-256 mismatch for {candidate_id}")

        candidates.append(CandidateInput(
            candidate_id=candidate_id,
            workbook_file=row["workbook_file"],
            cv_path=path,
            cv_sha256=actual_hash,
            annotator_1=row["annotator_1"],
            annotator_1_career_id=row["annotator_1_career_id"],
            annotator_1_canonical_name=row["annotator_1_canonical_name"],
            annotator_1_mapping_status=row["annotator_1_mapping_status"],
            annotator_2=row["annotator_2"],
            annotator_2_career_id=row["annotator_2_career_id"],
            annotator_2_canonical_name=row["annotator_2_canonical_name"],
            annotator_2_mapping_status=row["annotator_2_mapping_status"],
        ))
    return candidates


def load_career_output_labels(path: str | Path = DEFAULT_OKB_WORKBOOK) -> list[CareerOutputLabel]:
    """Load only the frozen CAREER label space for B0; no relationships are read."""
    rows = _xlsx_sheet_rows(
        Path(path), "CAREER", required_headers={"career_id", "canonical_name"}
    )
    labels = [
        CareerOutputLabel(career_id=row.get("career_id", ""), career_name=row.get("canonical_name", ""))
        for row in rows
    ]
    expected = {f"C{number:02d}" for number in range(1, 11)}
    if len(labels) != 10 or {label.career_id for label in labels} != expected:
        raise BatchValidationError("frozen CAREER sheet must contain exactly canonical IDs C01-C10")
    return labels


def manifest_fingerprint(candidates: Iterable[CandidateInput]) -> str:
    payload = [
        {
            "candidate_id": row.candidate_id,
            "workbook_file": row.workbook_file,
            "cv_sha256": row.cv_sha256,
            "annotator_1": [row.annotator_1, row.annotator_1_career_id],
            "annotator_2": [row.annotator_2, row.annotator_2_career_id],
        }
        for row in candidates
    ]
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def manifest_workbook_sha256(subset_manifest_path: str | Path | None) -> str | None:
    """Return the ground-truth workbook hash recorded in a subset manifest.

    The nested ``ground_truth_provenance`` block is authoritative. The legacy
    top-level ``source_workbook_sha256`` key is accepted for older artifacts.
    """
    if subset_manifest_path is None:
        return None
    path = Path(subset_manifest_path)
    if not path.is_file():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(record, dict):
        return None
    provenance = record.get("ground_truth_provenance")
    if isinstance(provenance, dict):
        value = provenance.get("workbook_sha256")
        if isinstance(value, str):
            return value
    value = record.get("source_workbook_sha256")
    return value if isinstance(value, str) else None


def manifest_subset_size(subset_manifest_path: str | Path | None) -> int | None:
    """Return the declared subset size from a subset manifest, when present."""
    if subset_manifest_path is None:
        return None
    path = Path(subset_manifest_path)
    if not path.is_file():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(record, dict):
        return None
    value = record.get("subset_size")
    if isinstance(value, int) and value > 0:
        return value
    return None


def build_ground_truth_provenance(
    workbook_path: str | Path,
    subset_manifest_path: str | Path | None,
) -> dict[str, Any]:
    """Build the workbook provenance identity used for execution-time validation."""
    workbook = Path(workbook_path)
    try:
        actual_hash = _sha256_file(workbook)
        candidate_count = len(_xlsx_sheet_rows(workbook, "Candidates Overview"))
    except OSError as exc:
        raise BatchValidationError(
            f"cannot read ground-truth workbook: {type(exc).__name__}"
        ) from None
    expected_hash = manifest_workbook_sha256(subset_manifest_path)
    try:
        is_authoritative = workbook.resolve() == AUTHORITATIVE_GROUND_TRUTH_WORKBOOK.resolve()
    except OSError:
        is_authoritative = False
    return {
        "workbook": str(workbook),
        "authoritative_workbook": str(AUTHORITATIVE_GROUND_TRUTH_WORKBOOK),
        "is_authoritative_workbook": is_authoritative,
        "workbook_sha256_actual": actual_hash,
        "workbook_sha256_manifest": expected_hash,
        "workbook_hash_match": (
            actual_hash == expected_hash if expected_hash is not None else None
        ),
        "workbook_candidate_count": candidate_count,
        "subset_manifest": (
            str(subset_manifest_path) if subset_manifest_path is not None else None
        ),
    }


def validate_ground_truth_provenance(provenance: dict[str, Any]) -> None:
    """Refuse execution unless the single authoritative workbook is used.

    Two independent conditions are enforced:

    1. The workbook must be the one authoritative ground-truth file. A different
       workbook (a duplicate, legacy copy, or alternative source) is refused even
       if its hash happens to match the manifest.
    2. The workbook's SHA-256 must equal the hash recorded in the approved subset
       manifest. This detects edits made after approval. The comparison is against
       the manifest-recorded hash, not any historical committed workbook; an
       intentionally updated workbook is supported by regenerating and
       re-approving the manifest.
    """
    if provenance.get("is_authoritative_workbook") is not True:
        raise BatchValidationError(
            "ground-truth workbook is not the single authoritative workbook: "
            f"expected {AUTHORITATIVE_GROUND_TRUTH_WORKBOOK}, "
            f"got {provenance.get('workbook')}. Refusing execution."
        )
    expected = provenance.get("workbook_sha256_manifest")
    actual = provenance.get("workbook_sha256_actual")
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise BatchValidationError(
            "subset manifest does not record a valid ground-truth workbook SHA-256"
        )
    if actual != expected:
        raise BatchValidationError(
            "ground-truth workbook changed after ablation approval: manifest "
            f"SHA-256 {expected}, current workbook SHA-256 {actual}. Refusing "
            "execution; regenerate and re-approve the subset manifest before running."
        )


def build_dry_run_plan(
    candidates: list[CandidateInput],
    configurations: Iterable[str] = ALL_CONFIGURATIONS,
    *,
    run_id: str = "dry-run",
    manifest_source: str | None = None,
    workbook_path: Path | None = None,
    subset_manifest_path: Path | None = None,
) -> dict[str, Any]:
    selected = list(configurations)
    if not selected or len(selected) != len(set(selected)):
        raise BatchValidationError("select one or more distinct experiment configurations")
    for configuration in selected:
        get_configuration(configuration)
    definitions = [get_configuration(configuration) for configuration in selected]
    workbook_provenance: dict[str, Any] = {}
    if workbook_path is not None:
        provenance = build_ground_truth_provenance(workbook_path, subset_manifest_path)
        actual_hash = provenance["workbook_sha256_actual"]
        manifest_hash = provenance["workbook_sha256_manifest"]
        matches = provenance["workbook_hash_match"]
        workbook_provenance = {
            "source_workbook": provenance["workbook"],
            "source_workbook_is_authoritative": provenance["is_authoritative_workbook"],
            "source_workbook_sha256_actual": actual_hash,
            "source_workbook_sha256_manifest": manifest_hash,
            "source_workbook_hash_match": matches,
            "source_workbook_hash_warning": (
                None if matches else (
                    "The current ground-truth workbook does not match the SHA-256 "
                    "recorded in the approved subset manifest; formal execution will "
                    "refuse until the manifest is regenerated and re-approved. "
                    "Frozen labels were not altered."
                )
            ),
        }
    return {
        **workbook_provenance,
        "mode": "dry_run",
        "run_id": run_id,
        "manifest_source": manifest_source,
        "candidate_count": len(candidates),
        "configurations": selected,
        "planned_configuration_runs": len(candidates) * len(selected),
        "manifest_sha256": manifest_fingerprint(candidates),
        "database_required": any(item.uses_occupational_kb for item in definitions),
        "profile_persistence_required": any(
            item.uses_deterministic_matching for item in definitions
        ),
        "okb_snapshot_required": any(item.uses_occupational_kb for item in definitions),
        "okb_snapshot_scoped_to_batch": True,
        "llm_ranking_configurations": [
            item.config_id for item in definitions if item.llm_decides_ranking
        ],
        "deterministic_ranking_configurations": [
            item.config_id for item in definitions if item.uses_deterministic_matching
        ],
        "verification_configurations": [
            item.config_id for item in definitions if item.uses_verification_agent
        ],
        "max_verification_revisions": FROZEN_MAX_VERIFICATION_REVISIONS,
        "shared_original_cv_input_per_candidate": True,
        "shared_frozen_bundle_per_candidate": False,
        "independent_original_cv_per_configuration": True,
        "labels_evaluator_only": True,
        "candidate_inputs": [
            {
                "candidate_id": row.candidate_id,
                "cv_filename": row.workbook_file,
                "cv_sha256": row.cv_sha256,
                "category_label": row.annotator_1,
                "references": {
                    "annotator_1": row.annotator_1_career_id,
                    "annotator_2": row.annotator_2_career_id,
                },
            }
            for row in candidates
        ],
        "inference_label_leakage": False,
        "llm_calls": 0,
        "database_operations": 0,
    }


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


class RedactedBundleCache:
    """Cache the PII-redacted original CV envelope for resume/reproducibility.

    The envelope is not a shared extraction.  B0 and B2 extract independently
    at execution time, B3 uses deterministic extraction, and F uses ProfileAgent.run().
    """

    def __init__(self, root: str | Path):
        self.root = Path(root)

    @staticmethod
    def _key(candidate_id: str) -> str:
        return re.sub(r"[^A-Za-z0-9._-]", "_", candidate_id)[:120]

    def load(
        self,
        candidate: CandidateInput,
        *,
        extractor_prompt_sha256: str,
        model: str,
        redaction_pipeline_version: str = REDACTION_PIPELINE_VERSION,
    ) -> tuple[FrozenProfileBundle, list[dict[str, Any]]] | None:
        path = self.root / f"{self._key(candidate.candidate_id)}.json"
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if (
                payload.get("candidate_id") != candidate.candidate_id
                or payload.get("cv_sha256") != candidate.cv_sha256
                or payload.get("protocol_id") != "ablation14-independent-inputs/1.0"
                or payload.get("extractor_prompt_sha256") != extractor_prompt_sha256
                or payload.get("model") != model
                or payload.get("redaction_pipeline_version") != redaction_pipeline_version
            ):
                raise BatchValidationError(
                    f"independent CV cache identity mismatch for {candidate.candidate_id}; use a new run ID"
                )
            bundle = FrozenProfileBundle.model_validate(payload["bundle"])
            if (
                bundle.skill_mentions
                or bundle.experience
                or bundle.education
                or bundle.projects
                or bundle.certifications
            ):
                raise BatchValidationError(
                    "independent CV cache must not contain extracted profile or analysis fields"
                )
            if payload.get("redacted_cv_sha256") != sha256_text(bundle.extracted_cv_text):
                raise BatchValidationError(
                    "independent CV cache redacted-text fingerprint mismatch"
                )
            calls = payload.get("shared_input_llm_calls", [])
            if not isinstance(calls, list):
                raise BatchValidationError("cached shared-input LLM provenance must be a list")
            return bundle, calls
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            if isinstance(exc, BatchValidationError):
                raise
            raise BatchValidationError(
                f"invalid frozen bundle cache for {candidate.candidate_id}: {type(exc).__name__}"
            ) from None

    def save(
        self,
        candidate: CandidateInput,
        bundle: FrozenProfileBundle,
        *,
        extractor_prompt_sha256: str,
        model: str,
        shared_input_llm_calls: list[dict[str, Any]],
        redaction_pipeline_version: str = REDACTION_PIPELINE_VERSION,
    ) -> Path:
        path = self.root / f"{self._key(candidate.candidate_id)}.json"
        envelope = FrozenProfileBundle(
            extracted_cv_text=bundle.extracted_cv_text,
            skill_mentions=[],
            experience=[],
            education=[],
            projects=[],
            certifications=[],
        )
        _atomic_json(path, {
            "schema_version": "independent_original_cv_cache/1.0",
            "protocol_id": "ablation14-independent-inputs/1.0",
            "candidate_id": candidate.candidate_id,
            "cv_filename": candidate.workbook_file,
            "cv_sha256": candidate.cv_sha256,
            "extractor_prompt_sha256": extractor_prompt_sha256,
            "model": model,
            "redaction_pipeline_version": redaction_pipeline_version,
            "redacted_cv_sha256": sha256_text(envelope.extracted_cv_text),
            "cached_at_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
            "bundle": envelope.model_dump(mode="json"),
            "shared_input_llm_calls": [],
            "contains_redacted_cv_derived_data": True,
        })
        return path


class PacedRetryLLMClient:
    """Sequential LLM wrapper with configurable pacing and transient backoff."""

    def __init__(
        self,
        client: Any,
        *,
        minimum_interval_seconds: float = 2.0,
        max_retries: int = 4,
        backoff_base_seconds: float = 2.0,
        backoff_max_seconds: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        if minimum_interval_seconds < 0 or max_retries < 0 or backoff_base_seconds < 0:
            raise ValueError("pacing and retry settings must be non-negative")
        if backoff_max_seconds < backoff_base_seconds:
            raise ValueError("backoff_max_seconds must be >= backoff_base_seconds")
        self._client = client
        self._inner = client
        self.minimum_interval_seconds = minimum_interval_seconds
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self.backoff_max_seconds = backoff_max_seconds
        self._sleep = sleep
        self._clock = clock
        self._lock = threading.Lock()
        self._next_call_at = 0.0
        self.last_call_retry_count = 0
        self.total_retries = 0

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    @staticmethod
    def _transient(exc: BaseException) -> bool:
        code = getattr(exc, "code", None)
        if code in {408, 429, 500, 502, 503, 504}:
            return True
        if isinstance(exc, (TimeoutError, ConnectionError)):
            return True
        return type(exc).__name__ in {
            "DeadlineExceeded", "InternalServerError", "LLMQuotaExceededError",
            "RateLimitError", "ResourceExhausted", "ServiceUnavailable",
        }

    def _pace(self) -> None:
        delay = self._next_call_at - self._clock()
        if delay > 0:
            self._sleep(delay)
        self._next_call_at = self._clock() + self.minimum_interval_seconds

    def complete_json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        with self._lock:
            retries = 0
            while True:
                self._pace()
                try:
                    result = self._client.complete_json(*args, **kwargs)
                    self.last_call_retry_count = retries
                    return result
                except Exception as exc:
                    if retries >= self.max_retries or not self._transient(exc):
                        self.last_call_retry_count = retries
                        raise
                    delay = min(
                        self.backoff_max_seconds,
                        self.backoff_base_seconds * (2 ** retries),
                    )
                    retries += 1
                    self.total_retries += 1
                    if delay:
                        self._sleep(delay)


def _is_isolated_engine(engine: Any) -> dict[str, Any]:
    if os.environ.get("CAREER_DB_URL", "").strip():
        raise BatchSafetyError("CAREER_DB_URL must be unset; it can override the isolated database name")
    if os.environ.get("CAREER_DB_NAME", "").strip() != ALLOWED_DATABASE:
        raise BatchSafetyError(f"CAREER_DB_NAME must be {ALLOWED_DATABASE}")
    if os.environ.get("CAREER_DB_HOST", "").strip().lower() != ALLOWED_DATABASE_HOST:
        raise BatchSafetyError(f"CAREER_DB_HOST must be explicitly set to {ALLOWED_DATABASE_HOST}")
    try:
        configured_port = int(os.environ.get("CAREER_DB_PORT", ""))
    except ValueError:
        configured_port = None
    if configured_port != ALLOWED_DATABASE_PORT:
        raise BatchSafetyError(f"CAREER_DB_PORT must be explicitly set to {ALLOWED_DATABASE_PORT}")
    if os.environ.get(DATABASE_OPT_IN, "") != ALLOWED_DATABASE:
        raise BatchSafetyError(f"explicit opt-in {DATABASE_OPT_IN}={ALLOWED_DATABASE} is required")
    url = engine.url
    host = (url.host or "").lower()
    if (
        host != ALLOWED_DATABASE_HOST
        or url.port != ALLOWED_DATABASE_PORT
        or url.database != ALLOWED_DATABASE
    ):
        raise BatchSafetyError("configured database must be the loopback isolated e2e database")
    with engine.connect() as connection:
        current = connection.execute(sql_text("SELECT current_database()"))
        server_database = current.scalar_one()
    if server_database != ALLOWED_DATABASE or server_database == "career_intelligence_main":
        raise BatchSafetyError("server-confirmed database is not the isolated e2e database")
    return {"name": url.database, "host": host, "port": url.port, "server_current_database": server_database}


def resolve_isolated_engine() -> tuple[Any, dict[str, Any]]:
    """Construct an engine only after requiring explicit isolated-target settings."""
    if os.environ.get("CAREER_DB_URL", "").strip():
        raise BatchSafetyError("CAREER_DB_URL must be unset before live batch execution")
    if os.environ.get("CAREER_DB_NAME", "").strip() != ALLOWED_DATABASE:
        raise BatchSafetyError(f"set CAREER_DB_NAME={ALLOWED_DATABASE} in the execution environment")
    if os.environ.get("CAREER_DB_HOST", "").strip().lower() != ALLOWED_DATABASE_HOST:
        raise BatchSafetyError(f"set CAREER_DB_HOST={ALLOWED_DATABASE_HOST} explicitly in the execution environment")
    try:
        configured_port = int(os.environ.get("CAREER_DB_PORT", ""))
    except ValueError:
        configured_port = None
    if configured_port != ALLOWED_DATABASE_PORT:
        raise BatchSafetyError(f"set CAREER_DB_PORT={ALLOWED_DATABASE_PORT} explicitly in the execution environment")
    if os.environ.get(DATABASE_OPT_IN, "") != ALLOWED_DATABASE:
        raise BatchSafetyError(f"set {DATABASE_OPT_IN}={ALLOWED_DATABASE} for explicit opt-in")
    from app.core import db

    # Mask any URL loaded from backend/.env so it cannot override CAREER_DB_NAME.
    prior_url = os.environ.get("CAREER_DB_URL")
    os.environ["CAREER_DB_URL"] = ""
    try:
        engine = db.get_engine()
    finally:
        if prior_url is None:
            os.environ.pop("CAREER_DB_URL", None)
        else:
            os.environ["CAREER_DB_URL"] = prior_url
    return engine, _is_isolated_engine(engine)


def _recommendation_prediction(record: Any | None) -> RecommendationPrediction | None:
    if record is None or record.execution_status != "success":
        return None
    normalized = record.normalized_evaluation_output
    if not isinstance(normalized, dict) or not isinstance(normalized.get("recommendation"), dict):
        return None
    try:
        prediction = RecommendationPrediction.model_validate(normalized["recommendation"])
    except Exception:
        return None
    canonical_ids = {f"C{number:02d}" for number in range(1, 11)}
    if len(prediction.ranking) != 10 or set(prediction.ranking) != canonical_ids:
        return None
    return prediction


def _make_evaluation_case(
    candidate: CandidateInput,
    configuration_id: str,
    annotator: str,
    record: Any | None,
) -> EvaluationCase:
    recommendation = _recommendation_prediction(record)
    # Record execution success separately from prediction validity. A run that
    # completed but produced an unusable output is not an execution failure.
    execution_status = getattr(record, "execution_status", None)
    return EvaluationCase(
        profile_id=candidate.candidate_id,
        config_id=configuration_id,  # type: ignore[arg-type]
        run_status="completed" if execution_status == "success" else "failed",
        references=EvaluationReferences(recommendation=candidate.reference(annotator)),
        recommendation=recommendation,
    )


def _metric_value(profile: dict[str, Any], name: str) -> float | None:
    metric = profile.get("metrics", {}).get(name, {})
    return metric.get("value") if metric.get("status") == "computed" else None


def _case_csv_rows(candidate_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    columns = (
        "candidate_id", "cv_filename", "cv_sha256", "configuration_id", "execution_status",
        "annotator", "reference_label", "reference_career_id", "prediction_valid",
        "top1_career_id", "ranking_json", "top1_accuracy", "hit_at_1", "hit_at_3",
        "mrr", "ndcg_at_3", "model", "revision_count", "verification_outcome",
        "error_type", "error_stage",
    )
    output: list[dict[str, Any]] = []
    for case in candidate_results:
        for configuration_id, config_result in case["configurations"].items():
            for annotator in ANNOTATORS:
                profile = config_result["evaluations"][annotator]
                normalized = config_result.get("normalized_evaluation_output") or {}
                prediction = normalized.get("recommendation") if config_result["execution_status"] == "success" else None
                ranking = prediction.get("ranking", []) if isinstance(prediction, dict) else []
                record = config_result.get("record") or {}
                row = {
                    "candidate_id": case["candidate_id"],
                    "cv_filename": case["cv_filename"],
                    "cv_sha256": case["cv_sha256"],
                    "configuration_id": configuration_id,
                    "execution_status": config_result["execution_status"],
                    "annotator": annotator,
                    "reference_label": getattr(case["candidate"], annotator),
                    "reference_career_id": getattr(case["candidate"], f"{annotator}_career_id"),
                    "prediction_valid": bool(prediction and ranking),
                    "top1_career_id": ranking[0] if ranking else "",
                    "ranking_json": json.dumps(ranking, ensure_ascii=False),
                    "top1_accuracy": _metric_value(profile, "career.top1_accuracy"),
                    "hit_at_1": _metric_value(profile, "career.hit_at_1"),
                    "hit_at_3": _metric_value(profile, "career.hit_at_3"),
                    "mrr": _metric_value(profile, "career.mrr"),
                    "ndcg_at_3": _metric_value(profile, "career.ndcg_at_3"),
                    "model": record.get("llm_model"),
                    "revision_count": record.get("revision_count"),
                    "verification_outcome": record.get("final_verification_status"),
                    "error_type": config_result.get("error_type"),
                    "error_stage": config_result.get("error_stage"),
                }
                output.append({key: row.get(key) for key in columns})
    return output


class CandidateBatchRunner:
    """Sequential paired batch orchestration over validated candidate inputs."""

    def __init__(
        self,
        *,
        candidates: list[CandidateInput],
        configurations: Iterable[str],
        run_id: str,
        output_dir: str | Path,
        bundle_cache: RedactedBundleCache,
        experiment_runner: ExperimentRunner,
        bundle_builder: Callable[[CandidateInput], tuple[FrozenProfileBundle, list[dict[str, Any]], dict[str, Any]]],
        user_scope: Callable[[CandidateInput], Any],
        model: str,
        extractor_prompt_sha256: str,
        database_identity: dict[str, Any] | None = None,
        reference_source: str = "docs/experiments/candidate_cv_career_crosswalk_draft.csv",
        ground_truth_workbook: str | Path | None = None,
        subset_manifest_path: str | Path | None = None,
    ):
        self.candidates = candidates
        self.configurations = list(configurations)
        if not self.configurations or len(set(self.configurations)) != len(self.configurations):
            raise BatchValidationError("configurations must be non-empty and unique")
        for configuration_id in self.configurations:
            get_configuration(configuration_id)
        self.run_id = run_id
        self.output_dir = Path(output_dir)
        self.bundle_cache = bundle_cache
        self.experiment_runner = experiment_runner
        self.bundle_builder = bundle_builder
        self.user_scope = user_scope
        self.model = model
        self.extractor_prompt_sha256 = extractor_prompt_sha256
        self.database_identity = database_identity
        self.reference_source = reference_source
        if (ground_truth_workbook is None) != (subset_manifest_path is None):
            raise BatchValidationError(
                "ground_truth_workbook and subset_manifest_path must be supplied together"
            )
        self.ground_truth_workbook = (
            Path(ground_truth_workbook) if ground_truth_workbook is not None else None
        )
        self.subset_manifest_path = (
            Path(subset_manifest_path) if subset_manifest_path is not None else None
        )
        self.ground_truth_provenance: dict[str, Any] | None = None
        self._evaluation_cases: dict[tuple[str, str, str], EvaluationCase] = {}
        self.okb_snapshot: Any | None = None
        self.okb_snapshot_id: str | None = None
        self.okb_snapshot_fingerprint: str | None = None
        self.okb_snapshot_path: str | None = None
        configured_revisions = getattr(experiment_runner, "max_revisions", None)
        if configured_revisions is not None:
            assert_frozen_revision_limit(configured_revisions)

    def _approved_workbook_sha256(self) -> str | None:
        if self.ground_truth_provenance is None:
            return None
        value = self.ground_truth_provenance.get("workbook_sha256_manifest")
        return value if isinstance(value, str) else None

    def _evaluation_workbook_metadata(self) -> dict[str, Any]:
        if self.ground_truth_provenance is None:
            return {}
        return {
            "evaluation_workbook_sha256": self._approved_workbook_sha256(),
            "evaluation_workbook_candidate_count": self.ground_truth_provenance.get(
                "workbook_candidate_count"
            ),
            "evaluation_label_source": "researcher_approved_ground_truth_workbook",
        }

    def _bundle_for(self, candidate: CandidateInput):
        cached = self.bundle_cache.load(
            candidate,
            extractor_prompt_sha256=self.extractor_prompt_sha256,
            model=self.model,
        )
        if cached is not None:
            bundle, shared_calls = cached
            return bundle, shared_calls, {"status": "reused", "llm_calls": 0}
        started = time.monotonic()
        bundle, shared_calls, extraction_metadata = self.bundle_builder(candidate)
        bundle = FrozenProfileBundle.model_validate(bundle)
        # This cache is an immutable redacted-input envelope only. Strip all
        # profile/extraction fields before both persistence and downstream use;
        # B0/B2/B3/F execute their own extraction and analysis separately.
        bundle = FrozenProfileBundle(
            extracted_cv_text=bundle.extracted_cv_text,
            skill_mentions=[],
            experience=[],
            education=[],
            projects=[],
            certifications=[],
        )
        shared_calls = []
        path = self.bundle_cache.save(
            candidate,
            bundle,
            extractor_prompt_sha256=self.extractor_prompt_sha256,
            model=self.model,
            shared_input_llm_calls=shared_calls,
        )
        return bundle, shared_calls, {
            **extraction_metadata,
            "status": "success",
            "duration_ms": round((time.monotonic() - started) * 1000, 2),
            "bundle_fingerprint": fingerprint_bundle(bundle),
            "cache_path": str(path),
        }

    def _validate_paired_records(
        self,
        bundle: FrozenProfileBundle,
        records: list[Any],
        *,
        original_cv_sha256: str | None = None,
    ) -> None:
        """Reject mismatched original-CV pairing before any record contributes to a metric."""
        expected_cv = original_cv_sha256 or sha256_text(bundle.extracted_cv_text)
        observed_cvs = {
            value for value in (
                getattr(record, "original_cv_sha256", None) for record in records
            ) if value is not None
        }
        if len(observed_cvs) > 1 or (observed_cvs and expected_cv not in observed_cvs):
            raise BatchValidationError("paired records must share the original CV fingerprint")

        observed_snapshots = {
            value for value in (
                getattr(record, "okb_snapshot_id", None) for record in records
            ) if value is not None
        }
        if len(observed_snapshots) > 1:
            raise BatchValidationError("paired records must share one OKB snapshot identifier")
        if (
            self.okb_snapshot_id is not None
            and observed_snapshots
            and self.okb_snapshot_id not in observed_snapshots
        ):
            raise BatchValidationError("paired records reference a different OKB snapshot")

        observed_configurations = [
            getattr(record, "configuration_id", None) for record in records
        ]
        if (
            len(observed_configurations) != len(self.configurations)
            or set(observed_configurations) != set(self.configurations)
        ):
            raise BatchValidationError("a paired run is missing one or more configurations")

    def _record_case_failure(
        self,
        candidate: CandidateInput,
        extraction: dict[str, Any],
        exc: BaseException,
        stage: str,
        cleanup: CleanupObservability | None = None,
    ) -> dict[str, Any]:
        configurations: dict[str, Any] = {}
        exception_origin = _sanitized_exception_origin(exc, stage)
        for configuration_id in self.configurations:
            evaluations = {}
            for annotator in ANNOTATORS:
                evaluation = evaluate_case(
                    _make_evaluation_case(candidate, configuration_id, annotator, None)
                )
                evaluations[annotator] = evaluation.model_dump(mode="json")
                self._evaluation_cases[(configuration_id, annotator, candidate.candidate_id)] = (
                    _make_evaluation_case(candidate, configuration_id, annotator, None)
                )
            configurations[configuration_id] = {
                "execution_status": "failed",
                "error_type": type(exc).__name__,
                "error_stage": stage,
                "error_message": "Exception details omitted to protect CV-derived data.",
                "exception_origin": dict(exception_origin),
                "record": None,
                "normalized_evaluation_output": None,
                "evaluations": evaluations,
                "capabilities": {
                    **_declared_capabilities(configuration_id),
                    "roadmap": (
                        "unavailable"
                        if get_configuration(configuration_id).uses_learning_roadmap
                        else "NOT_APPLICABLE"
                    ),
                    "verification": (
                        "unavailable"
                        if get_configuration(configuration_id).uses_verification_agent
                        else "NOT_APPLICABLE"
                    ),
                },
            }
        return {
            "candidate_id": candidate.candidate_id,
            "cv_filename": candidate.workbook_file,
            "cv_sha256": candidate.cv_sha256,
            "extraction": extraction,
            "configurations": configurations,
            "candidate": candidate,
            **(cleanup if cleanup is not None else CleanupObservability()).to_fields(),
        }

    def run(self) -> dict[str, Any]:
        checkpoint_path = self.output_dir / "checkpoint.json"
        fingerprint = manifest_fingerprint(self.candidates)
        if self.ground_truth_workbook is not None and self.subset_manifest_path is not None:
            self.ground_truth_provenance = build_ground_truth_provenance(
                self.ground_truth_workbook, self.subset_manifest_path
            )
            validate_ground_truth_provenance(self.ground_truth_provenance)
        needs_snapshot = any(
            get_configuration(configuration_id).uses_occupational_kb
            for configuration_id in self.configurations
        )
        if needs_snapshot and isinstance(self.experiment_runner, ExperimentRunner):
            resolver = getattr(self.experiment_runner, "resolve_okb_snapshot", None)
            if resolver is None:
                raise BatchValidationError(
                    "the experiment runner cannot resolve a batch-scoped OKB snapshot"
                )
            self.okb_snapshot = resolver(self.configurations)
            if self.okb_snapshot is None:
                raise BatchValidationError("the batch requires one OKB snapshot")
            self.okb_snapshot_id = self.okb_snapshot.snapshot_id
            self.okb_snapshot_fingerprint = self.okb_snapshot.fingerprint
            store = getattr(self.experiment_runner, "store", None)
            write_snapshot = getattr(store, "write_okb_snapshot", None)
            if write_snapshot is not None:
                path = write_snapshot(self.run_id, self.okb_snapshot)
                self.okb_snapshot_path = str(path)
        if checkpoint_path.exists():
            try:
                prior = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                raise BatchValidationError("existing batch checkpoint is unreadable") from None
            if (
                prior.get("manifest_sha256") != fingerprint
                or prior.get("run_id") != self.run_id
                or prior.get("configurations") != self.configurations
                or prior.get("model") != self.model
                or prior.get("extractor_prompt_sha256") != self.extractor_prompt_sha256
                or prior.get("okb_snapshot_id") != self.okb_snapshot_id
                or prior.get("ground_truth_workbook_sha256")
                != self._approved_workbook_sha256()
            ):
                raise BatchValidationError("checkpoint identity changed; choose a new run ID")

        candidate_results: list[dict[str, Any]] = []
        completed: list[str] = []
        for candidate in self.candidates:
            extraction = {"status": "not_started"}
            records: list[Any] = []
            scope: Any = None
            try:
                bundle, shared_calls, extraction = self._bundle_for(candidate)
                needs_user = any(
                    get_configuration(configuration).uses_deterministic_matching
                    for configuration in self.configurations
                )
                scope = self.user_scope(candidate) if needs_user else nullcontext(1)
                with scope as user_id:
                    result = self.experiment_runner.run_case(
                        case_id=f"cv-{candidate.cv_sha256[:16]}",
                        run_id=self.run_id,
                        cv_text=bundle.extracted_cv_text,
                        original_cv_sha256=candidate.cv_sha256,
                        user_id=user_id,
                        configurations=self.configurations,
                        metadata={
                            "cv_sha256": candidate.cv_sha256,
                            "shared_input_llm_calls": shared_calls,
                            "reference_source": (
                                "evaluator_only_researcher_defined_subset"
                                if self.ground_truth_provenance is not None
                                else "evaluator_only_crosswalk"
                            ),
                            "okb_snapshot_id": self.okb_snapshot_id,
                            "okb_snapshot_fingerprint": self.okb_snapshot_fingerprint,
                            **self._evaluation_workbook_metadata(),
                        },
                        resume=True,
                        okb_snapshot=self.okb_snapshot,
                    )
                records = result.records
                self._validate_paired_records(
                    bundle,
                    records,
                    original_cv_sha256=candidate.cv_sha256,
                )
            except BatchSafetyError as exc:
                cleanup = _cleanup_observability(scope)
                if cleanup.status == "failed":
                    setattr(exc, "cleanup_observability", cleanup.to_fields())
                    candidate_results.append(
                        self._record_case_failure(
                            candidate, extraction, exc, "synthetic_user_cleanup", cleanup
                        )
                    )
                    self._write_case_artifact(candidate_results[-1])
                    self._write_checkpoint(checkpoint_path, fingerprint, completed, candidate_results)
                raise
            except Exception as exc:
                candidate_results.append(
                    self._record_case_failure(
                        candidate,
                        extraction,
                        exc,
                        "bundle_or_inference",
                        _cleanup_observability(scope),
                    )
                )
                self._write_case_artifact(candidate_results[-1])
                self._write_checkpoint(checkpoint_path, fingerprint, completed, candidate_results)
                continue

            by_configuration = {record.configuration_id: record for record in records}
            configuration_results: dict[str, Any] = {}
            for configuration_id in self.configurations:
                record = by_configuration.get(configuration_id)
                prediction = _recommendation_prediction(record)
                record_status = record.execution_status if record else "failed"
                batch_status = record_status if prediction is not None else (
                    record_status if record_status != "success" else "incomplete_output"
                )
                evaluations = {}
                for annotator in ANNOTATORS:
                    evaluation_case = _make_evaluation_case(
                        candidate, configuration_id, annotator, record
                    )
                    self._evaluation_cases[(configuration_id, annotator, candidate.candidate_id)] = evaluation_case
                    evaluations[annotator] = evaluate_case(evaluation_case).model_dump(mode="json")
                normalized = record.normalized_evaluation_output if record else None
                configuration_results[configuration_id] = {
                    "execution_status": batch_status,
                    "source_execution_status": record_status,
                    "error_type": (
                        record.error_type if record and record_status != "success"
                        else None if prediction is not None else "IncompleteRecommendation"
                    ),
                    "error_stage": (
                        record.error_stage if record and record_status != "success"
                        else None if prediction is not None else "output_validation"
                    ),
                    "record": record.model_dump(mode="json") if record else None,
                    "normalized_evaluation_output": normalized if prediction is not None else None,
                    "evaluations": evaluations,
                    "capabilities": record.capabilities if record else {},
                }
            case_result = {
                "candidate_id": candidate.candidate_id,
                "cv_filename": candidate.workbook_file,
                "cv_sha256": candidate.cv_sha256,
                "extraction": extraction,
                "configurations": configuration_results,
                "candidate": candidate,
                **_cleanup_observability(scope).to_fields(),
                "cleanup_synthetic_user_ids": [user_id],
            }
            candidate_results.append(case_result)
            completed.append(candidate.candidate_id)
            self._write_case_artifact(case_result)
            self._write_checkpoint(checkpoint_path, fingerprint, completed, candidate_results)

        aggregates: dict[str, Any] = {}
        for configuration_id in self.configurations:
            aggregates[configuration_id] = {}
            for annotator in ANNOTATORS:
                cases = [
                    self._evaluation_cases[(configuration_id, annotator, candidate.candidate_id)]
                    for candidate in self.candidates
                ]
                aggregates[configuration_id][annotator] = evaluate_report(cases).to_dict()

        planned_runs = len(self.candidates) * len(self.configurations)
        execution_by_configuration: dict[str, dict[str, Any]] = {}
        completed_runs = 0
        valid_predictions = 0
        for configuration_id in self.configurations:
            planned = len(self.candidates)
            completed = 0
            valid = 0
            for case in candidate_results:
                value = case["configurations"].get(configuration_id)
                if value is None:
                    continue
                source_status = value.get(
                    "source_execution_status", value.get("execution_status")
                )
                if source_status == "success":
                    completed += 1
                    if value.get("normalized_evaluation_output") is not None:
                        valid += 1
            execution_by_configuration[configuration_id] = {
                "planned_runs": planned,
                "completed_runs": completed,
                "failed_runs": planned - completed,
                "valid_predictions": valid,
                "invalid_or_incomplete_predictions": completed - valid,
                "prediction_coverage": (valid / planned) if planned else 0.0,
                "execution_success_rate": (completed / planned) if planned else 0.0,
            }
            completed_runs += completed
            valid_predictions += valid
        failed_runs = planned_runs - completed_runs
        invalid_predictions = completed_runs - valid_predictions

        serializable_cases = [self._public_case_result(item) for item in candidate_results]
        report = {
            "schema_version": "candidate_batch_report/1.0",
            "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
            "run_id": self.run_id,
            "manifest_sha256": fingerprint,
            "configurations": self.configurations,
            "candidate_count": len(self.candidates),
            "planned_configuration_runs": planned_runs,
            "completed_configuration_runs": completed_runs,
            "failed_configuration_runs": failed_runs,
            "valid_prediction_count": valid_predictions,
            "invalid_or_incomplete_prediction_count": invalid_predictions,
            "prediction_coverage": (
                valid_predictions / planned_runs if planned_runs else 0.0
            ),
            "execution_success_rate": (
                completed_runs / planned_runs if planned_runs else 0.0
            ),
            "execution_summary_by_configuration": execution_by_configuration,
            "run_count_definitions": {
                "planned_configuration_runs": (
                    "Candidate CVs multiplied by selected configurations."
                ),
                "completed_configuration_runs": (
                    "Runs whose source execution completed successfully, regardless "
                    "of whether the output was a valid prediction."
                ),
                "failed_configuration_runs": (
                    "Planned runs that did not complete execution successfully."
                ),
                "valid_prediction_count": (
                    "Completed runs that produced a valid, complete prediction. "
                    "Prediction metrics are computed only over these runs."
                ),
                "invalid_or_incomplete_prediction_count": (
                    "Completed runs whose output was unusable or incomplete; these "
                    "are not assigned prediction scores."
                ),
                "prediction_coverage": "valid predictions / planned runs.",
                "execution_success_rate": "completed runs / planned runs.",
            },
            "cleanup_run_id": self.run_id,
            "cleanup_run_ids": sorted({
                str(case["cleanup_run_id"])
                for case in candidate_results
                if case.get("cleanup_run_id") is not None
            }),
            "cleanup_status_counts": {
                status: sum(
                    1 for case in candidate_results
                    if case.get("cleanup_status") == status
                )
                for status in ("success", "failed", "not_applicable")
            },
            "okb_snapshot_required": needs_snapshot,
            "okb_snapshot_id": self.okb_snapshot_id,
            "okb_snapshot_fingerprint": self.okb_snapshot_fingerprint,
            "okb_snapshot_artifact": self.okb_snapshot_path,
            "database_identity": self.database_identity,
            "ground_truth_provenance": self.ground_truth_provenance,
            "model": self.model,
            "reference_policy": "Annotator 1 and annotator 2 are evaluated independently; no consensus is inferred.",
            "single_label_metric_limit": "Each annotator supplies one positive career label; unlabeled careers are not asserted irrelevant. Precision@K and Recall@K are not reported.",
            "technology_weight": "UNRESOLVED; no wT is applied by the experiment runner.",
            "aggregate_by_configuration_and_annotator": aggregates,
            "canonical_skill_gap_configurations": sorted(CANONICAL_SKILL_GAP_CONFIGURATIONS),
            "skill_gap_metric_scope": (
                "E3 canonical skill-gap Macro-F1 and per-category metrics are reported "
                "only for the OKB-grounded configurations in "
                "canonical_skill_gap_configurations. B0 emits non-canonical "
                "LLM-inferred skill labels; its raw skill-gap output is retained in the "
                "per-case records for separate qualitative or independently annotated "
                "evaluation."
            ),
            "cases": serializable_cases,
            "failed_or_incomplete": [
                {
                    "candidate_id": case["candidate_id"],
                    "configuration_id": configuration_id,
                    "execution_status": value["execution_status"],
                    "error_type": value.get("error_type"),
                    "error_stage": value.get("error_stage"),
                }
                for case in candidate_results
                for configuration_id, value in case["configurations"].items()
                if value["execution_status"] != "success"
            ],
        }
        _atomic_json(self.output_dir / "summary.json", report)
        self._write_case_csv(candidate_results)
        self._write_summary_markdown(report)
        return report

    def _public_case_result(self, case: dict[str, Any]) -> dict[str, Any]:
        candidate: CandidateInput = case["candidate"]
        output = {key: value for key, value in case.items() if key != "candidate"}
        references = {
            "source": self.reference_source,
        }
        for annotator in ANNOTATORS:
            references[annotator] = {
                "label": getattr(candidate, annotator),
                "career_id": getattr(candidate, f"{annotator}_career_id"),
                "canonical_name": getattr(candidate, f"{annotator}_canonical_name"),
                "mapping_status": getattr(candidate, f"{annotator}_mapping_status"),
            }
        output["references"] = references
        return output

    def _write_case_artifact(self, case: dict[str, Any]) -> None:
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", case["candidate_id"])[:120]
        _atomic_json(self.output_dir / "cases" / f"{safe}.json", self._public_case_result(case))

    def _write_checkpoint(
        self,
        path: Path,
        fingerprint: str,
        completed: list[str],
        results: list[dict[str, Any]],
    ) -> None:
        _atomic_json(path, {
            "schema_version": "candidate_batch_checkpoint/1.0",
            "run_id": self.run_id,
            "manifest_sha256": fingerprint,
            "configurations": self.configurations,
            "model": self.model,
            "extractor_prompt_sha256": self.extractor_prompt_sha256,
            "okb_snapshot_id": self.okb_snapshot_id,
            "okb_snapshot_fingerprint": self.okb_snapshot_fingerprint,
            "ground_truth_workbook_sha256": self._approved_workbook_sha256(),
            "completed_candidates": completed,
            "case_count": len(results),
            "updated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        })

    def _write_case_csv(self, cases: list[dict[str, Any]]) -> None:
        path = self.output_dir / "cases.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        fieldnames = [
            "candidate_id", "cv_filename", "cv_sha256", "configuration_id", "execution_status",
            "annotator", "reference_label", "reference_career_id", "prediction_valid",
            "top1_career_id", "ranking_json", "top1_accuracy", "hit_at_1", "hit_at_3",
            "mrr", "ndcg_at_3", "model", "revision_count", "verification_outcome",
            "error_type", "error_stage",
        ]
        try:
            with temporary.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                for row in _case_csv_rows(cases):
                    writer.writerow(row)
            os.replace(temporary, path)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    def _write_summary_markdown(self, report: dict[str, Any]) -> None:
        def rate(value: float) -> str:
            return f"{value:.4f}"

        lines = [
            "# Candidate Batch Evaluation Summary",
            "",
            f"- Run: `{report['run_id']}`",
            f"- Candidates: {report['candidate_count']}",
            f"- Configurations: {', '.join(report['configurations'])}",
            "- Labels: annotator reports remain separate; no consensus rule applied.",
            "- Technology weight: unresolved; no `wT` applied.",
            "- Prediction metrics use valid predictions only. Failed or incomplete "
            "runs are reported separately and are never assigned a prediction score.",
            "",
            "## Execution and prediction coverage",
            "",
            "| Configuration | Planned runs | Completed runs | Failed runs | Valid predictions | Invalid or incomplete | Prediction coverage | Execution success rate |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for configuration_id, summary in report["execution_summary_by_configuration"].items():
            lines.append(
                f"| {configuration_id} | {summary['planned_runs']} | "
                f"{summary['completed_runs']} | {summary['failed_runs']} | "
                f"{summary['valid_predictions']} | "
                f"{summary['invalid_or_incomplete_predictions']} | "
                f"{rate(summary['prediction_coverage'])} | "
                f"{rate(summary['execution_success_rate'])} |"
            )
        lines.extend([
            "",
            "## Recommendation metrics over valid predictions",
            "",
            "Metric `n` is the number of profiles contributing a value; `skipped` "
            "counts profiles where the metric applied but could not be computed.",
            "",
            "| Configuration | Annotator | Metric n | Skipped | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for configuration_id, annotator_reports in report["aggregate_by_configuration_and_annotator"].items():
            for annotator, evaluation in annotator_reports.items():
                metrics = evaluation["metrics"]
                def value(key: str) -> str:
                    metric = metrics.get(key)
                    if metric and metric["status"] == "computed":
                        return f"{metric['value']:.4f}"
                    return "unavailable"
                def count(key: str, field: str) -> int:
                    metric = metrics.get(key)
                    return int(metric[field]) if metric else 0
                lines.append(
                    f"| {configuration_id} | {annotator} | "
                    f"{count('career.top1_accuracy', 'n')} | "
                    f"{count('career.top1_accuracy', 'skipped')} | "
                    f"{value('career.top1_accuracy')} | "
                    f"{value('career.hit_at_1')} | {value('career.hit_at_3')} | "
                    f"{value('career.mrr')} | {value('career.ndcg_at_3')} |"
                )
        lines.extend([
            "",
            "Failed or incomplete cases are listed in `summary.json` and `cases.csv`.",
            "The machine-readable `summary.json` carries the same counts and metric "
            "values, plus the per-run detail needed to audit coverage.",
        ])
        path = self.output_dir / "summary.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.replace(temporary, path)


def _case_csv_rows(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for case in cases:
        candidate: CandidateInput = case["candidate"]
        for configuration_id, config_result in case["configurations"].items():
            normalized = config_result.get("normalized_evaluation_output") or {}
            prediction = (
                normalized.get("recommendation")
                if config_result["execution_status"] == "success" else None
            )
            ranking = prediction.get("ranking", []) if isinstance(prediction, dict) else []
            record = config_result.get("record") or {}
            for annotator in ANNOTATORS:
                profile = config_result["evaluations"][annotator]
                metrics = profile.get("metrics", {})
                value = lambda name: (
                    metrics[name].get("value")
                    if name in metrics and metrics[name].get("status") == "computed" else ""
                )
                output.append({
                    "candidate_id": candidate.candidate_id,
                    "cv_filename": candidate.workbook_file,
                    "cv_sha256": candidate.cv_sha256,
                    "configuration_id": configuration_id,
                    "execution_status": config_result["execution_status"],
                    "annotator": annotator,
                    "reference_label": getattr(candidate, annotator),
                    "reference_career_id": getattr(candidate, f"{annotator}_career_id"),
                    "prediction_valid": bool(prediction and ranking),
                    "top1_career_id": ranking[0] if ranking else "",
                    "ranking_json": json.dumps(ranking, ensure_ascii=False),
                    "top1_accuracy": value("career.top1_accuracy"),
                    "hit_at_1": value("career.hit_at_1"),
                    "hit_at_3": value("career.hit_at_3"),
                    "mrr": value("career.mrr"),
                    "ndcg_at_3": value("career.ndcg_at_3"),
                    "model": record.get("llm_model"),
                    "revision_count": record.get("revision_count"),
                    "verification_outcome": record.get("final_verification_status"),
                    "error_type": config_result.get("error_type"),
                    "error_stage": config_result.get("error_stage"),
                })
    return output


def _live_bundle_builder(client: PacedRetryLLMClient, run_id: str):
    # The independent-input protocol does not pre-extract a bundle.  This
    # compatibility envelope carries only the redacted original CV; B0/B2/F
    # each invoke their own extraction path later in the runner.
    prompt_hash = hashlib.sha256(b"independent-original-cv/1.0").hexdigest()

    def build(candidate: CandidateInput):
        extraction = CVTextExtractor().extract(candidate.cv_path.read_bytes(), candidate.workbook_file)
        redacted = redact_pii(extraction.extracted_text).redacted_text
        bundle = FrozenProfileBundle(
            extracted_cv_text=redacted,
            skill_mentions=[],
            experience=[],
            education=[],
            projects=[],
            certifications=[],
        )
        return bundle, [], {
            "source_format": extraction.metadata.format,
            "source_size_bytes": extraction.metadata.size_bytes,
            "page_count": extraction.metadata.page_count,
            "character_count": extraction.metadata.character_count,
            "extractor_prompt_sha256": prompt_hash,
        }

    return build, prompt_hash


class _CleanupObservedScope:
    """Context manager wrapper exposing sanitized cleanup observability."""

    def __init__(self, wrapped: Any, observability: CleanupObservability):
        self._wrapped = wrapped
        self.cleanup_observability = observability

    def __enter__(self) -> int:
        return self._wrapped.__enter__()

    def __exit__(self, exc_type, exc, traceback) -> bool:
        return self._wrapped.__exit__(exc_type, exc, traceback)


def _isolated_user_scope(engine: Any, candidate: CandidateInput, run_id: str):
    observability = CleanupObservability(run_id=run_id)

    @contextmanager
    def scope() -> Iterator[int]:
        from app.services import user_service as us
        from scripts.manual_validation import _cleanup_synthetic_user

        unique = uuid.uuid4().hex
        user = us.create_user(
            f"batch_{candidate.cv_sha256[:12]}_{unique}@example.invalid",
            "Synthetic Batch Evaluation User",
        )
        try:
            yield user.user_id
        finally:
            try:
                ok, details = _cleanup_synthetic_user(engine, user.user_id)
            except Exception as cleanup_exc:
                observability.status = "failed"
                observability.verified = False
                observability.error_type = _safe_cleanup_error_type(cleanup_exc)
                observability.completed_at = _utc_now()
                cleanup_error = BatchSafetyError(
                    "synthetic user cleanup could not be verified "
                    f"(error_type={observability.error_type})"
                )
                setattr(cleanup_error, "cleanup_observability", observability.to_fields())
                raise cleanup_error from cleanup_exc
            observability.completed_at = _utc_now()
            if ok:
                observability.status = "success"
                observability.verified = True
            else:
                observability.status = "failed"
                observability.verified = False
                observability.error_type = _safe_cleanup_error_type()
                remaining = details.get("remaining") if isinstance(details, dict) else "unknown"
                cleanup_error = BatchSafetyError(
                    "synthetic user cleanup could not be verified "
                    f"(error_type={observability.error_type}; remaining={remaining})"
                )
                setattr(cleanup_error, "cleanup_observability", observability.to_fields())
                raise cleanup_error

    return _CleanupObservedScope(scope(), observability)


def _default_output_dir(run_id: str) -> Path:
    return ExperimentStore().root / "candidate_batches" / run_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crosswalk", type=Path, default=DEFAULT_CROSSWALK)
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK)
    parser.add_argument("--cv-root", type=Path, default=DEFAULT_CV_ROOT)
    parser.add_argument("--okb-workbook", type=Path, default=DEFAULT_OKB_WORKBOOK)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--configuration", action="append", choices=ALL_CONFIGURATIONS)
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N manifest rows.")
    parser.add_argument(
        "--subset-manifest", action="store_true",
        help=(
            "Validate the frozen 12-CV ablation crosswalk (subset of the workbook) "
            "instead of requiring all 43 candidates."
        ),
    )
    parser.add_argument(
        "--subset-crosswalk",
        type=Path,
        default=None,
        help=(
            "Subset crosswalk CSV for --subset-manifest; defaults to the frozen "
            "12-CV ablation crosswalk."
        ),
    )
    parser.add_argument(
        "--subset-manifest-file",
        type=Path,
        default=None,
        help=(
            "Subset provenance manifest JSON for --subset-manifest; defaults to "
            "the frozen 12-CV ablation manifest."
        ),
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate and print the plan without LLM or database operations.")
    parser.add_argument("--execute", action="store_true", help="Run real inference; default mode is dry-run.")
    parser.add_argument("--approve-live-llm", action="store_true")
    parser.add_argument("--cache-redacted-bundles", action="store_true")
    parser.add_argument("--minimum-request-interval", type=float, default=2.0)
    parser.add_argument("--max-retries", type=int, default=4)
    parser.add_argument("--backoff-base-seconds", type=float, default=2.0)
    parser.add_argument("--concurrency", type=int, default=1, choices=[1])
    parser.add_argument("--max-revisions", type=int, default=2)
    parser.add_argument("--timeout-seconds", type=float, default=300.0)
    args = parser.parse_args(argv)
    assert_frozen_revision_limit(args.max_revisions)

    try:
        subset_crosswalk = args.subset_crosswalk or DEFAULT_SUBSET_CROSSWALK
        subset_manifest_file = args.subset_manifest_file or DEFAULT_SUBSET_MANIFEST
        crosswalk = subset_crosswalk if args.subset_manifest else args.crosswalk
        if args.subset_manifest:
            expected_count = manifest_subset_size(subset_manifest_file) or SUBSET_SIZE
            candidates = load_candidate_manifest(
                crosswalk,
                args.workbook,
                args.cv_root,
                expected_count=expected_count,
                allow_subset=True,
            )
        else:
            candidates = load_candidate_manifest(crosswalk, args.workbook, args.cv_root)
        if args.limit is not None:
            if args.limit <= 0:
                raise BatchValidationError("--limit must be positive")
            candidates = candidates[:args.limit]
        configurations = args.configuration or list(ALL_CONFIGURATIONS)
        run_id = args.run_id or dt.datetime.now(dt.timezone.utc).strftime("batch-%Y%m%dT%H%M%SZ")
        if args.dry_run and args.execute:
            raise BatchValidationError("choose either --dry-run or --execute")
        if not args.execute:
            print(json.dumps(
                build_dry_run_plan(
                    candidates, configurations, run_id=run_id,
                    manifest_source=str(crosswalk),
                    workbook_path=args.workbook,
                    subset_manifest_path=(
                        subset_manifest_file if args.subset_manifest else None
                    ),
                ),
                ensure_ascii=False,
                indent=2,
            ))
            return 0
        if not args.approve_live_llm:
            raise BatchSafetyError("live inference requires --approve-live-llm")
        if not args.cache_redacted_bundles:
            raise BatchSafetyError(
                "resume requires --cache-redacted-bundles; the cache contains PII-redacted CV-derived profile data"
            )
        if args.minimum_request_interval < 0 or args.max_retries < 0 or args.backoff_base_seconds < 0:
            raise BatchValidationError("pacing and retry values must be non-negative")

        if args.subset_manifest:
            # Refuse before constructing a model client if the researcher's
            # workbook changed after the subset manifest was approved.
            validate_ground_truth_provenance(
                build_ground_truth_provenance(args.workbook, subset_manifest_file)
            )

        needs_database = any(configuration != "B0" for configuration in configurations)
        engine = None
        identity = None
        if needs_database:
            engine, identity = resolve_isolated_engine()

        base_client = GeminiClient()
        llm_client = PacedRetryLLMClient(
            base_client,
            minimum_interval_seconds=args.minimum_request_interval,
            max_retries=args.max_retries,
            backoff_base_seconds=args.backoff_base_seconds,
        )
        career_labels = load_career_output_labels(args.okb_workbook)
        output_dir = args.output_dir or _default_output_dir(run_id)
        record_store = ExperimentStore(output_dir / "run_records")
        experiment_runner = ExperimentRunner(
            store=record_store,
            llm_client=llm_client,
            career_labels=career_labels,
            max_revisions=args.max_revisions,
            timeout_seconds=args.timeout_seconds,
            enforce_database_isolation=needs_database,
        )
        bundle_builder, prompt_hash = _live_bundle_builder(llm_client, run_id)

        def user_scope(candidate: CandidateInput):
            if engine is None:
                return nullcontext(1)
            return _isolated_user_scope(engine, candidate, run_id)

        batch = CandidateBatchRunner(
            candidates=candidates,
            configurations=configurations,
            run_id=run_id,
            output_dir=output_dir,
            bundle_cache=RedactedBundleCache(output_dir / "frozen_inputs"),
            experiment_runner=experiment_runner,
            bundle_builder=bundle_builder,
            user_scope=user_scope,
            model=base_client.model,
            extractor_prompt_sha256=prompt_hash,
            database_identity=identity,
            reference_source=str(crosswalk),
            ground_truth_workbook=args.workbook if args.subset_manifest else None,
            subset_manifest_path=(
                subset_manifest_file if args.subset_manifest else None
            ),
        )
        report = batch.run()
        print(json.dumps({
            "status": "complete_with_failures" if report["failed_or_incomplete"] else "complete",
            "run_id": run_id,
            "candidate_count": len(candidates),
            "output_dir": str(output_dir),
            "okb_snapshot_id": report.get("okb_snapshot_id"),
            "planned_configuration_runs": report["planned_configuration_runs"],
            "completed_configuration_runs": report["completed_configuration_runs"],
            "failed_configuration_runs": report["failed_configuration_runs"],
            "valid_prediction_count": report["valid_prediction_count"],
            "failed_configuration_count": len(report["failed_or_incomplete"]),
            "llm_retry_count": llm_client.total_retries,
        }, ensure_ascii=False, indent=2))
        return 0 if not report["failed_or_incomplete"] else 2
    except (BatchValidationError, BatchSafetyError) as exc:
        payload = {"status": "REFUSED", "error_type": type(exc).__name__, "message": str(exc)}
        cleanup = getattr(exc, "cleanup_observability", None)
        if isinstance(cleanup, dict):
            payload.update(cleanup)
        print(json.dumps(payload))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())