"""Freeze the researcher-defined 12-CV subset used by the B0/B2/B3/F ablation.

Run from ``backend/``:

    python -m scripts.freeze_ablation_subset

The 12 CVs are selected by the researcher. This script does not select or
re-rank candidates: it validates the researcher-provided subset CSV against the
current ground-truth workbook and writes the provenance manifest.

The script is offline: it hashes the already-labelled CV files, never opens a
CV body, never connects to a database, and never constructs a model client. It
does not modify the 43-row historical crosswalk, the ground-truth workbook, or
any source CV.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from app.evaluation import batch_runner as batch

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SUBSET_CSV = REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.csv"
DEFAULT_OUTPUT_MANIFEST = REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.manifest.json"

SUBSET_SCHEMA_VERSION = "ablation_subset_manifest/1.0"
SUBSET_VERSION = "ablation-cv-subset-12-v3-20261206"
SUBSET_SIZE = 12
SUBSET_CONFIGURATIONS = ("B0", "B2", "B3", "F")
EXPECTED_CAREER_IDS = tuple(f"C{number:02d}" for number in range(1, 11))
SUBSET_ORIGIN = "researcher_defined"
SELECTION_PROCEDURE = (
    "Researcher-defined 12-CV ablation subset. The researcher selected these "
    "12 CVs directly; no algorithmic selection, random seed, or derivation "
    "from the 43-candidate crosswalk was applied. The same 12 original CVs are "
    "processed independently by B0, B2, B3, and F."
)
HISTORICAL_CROSSWALK = REPO_ROOT / "docs/experiments/candidate_cv_career_crosswalk_draft.csv"
GROUND_TRUTH_WORKBOOK = REPO_ROOT / "data/ground_truth/Candidate_Profiles_Data.xlsx"


class FreezeError(ValueError):
    """The researcher-provided subset cannot be frozen safely."""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise FreezeError("subset CSV has no header")
            rows = [{key: (value or "").strip() for key, value in row.items()} for row in reader]
            return list(reader.fieldnames), rows
    except OSError as exc:
        raise FreezeError(f"cannot read subset CSV: {type(exc).__name__}") from None


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _workbook_candidate_count(workbook_path: Path) -> int:
    rows = batch._xlsx_sheet_rows(workbook_path, "Candidates Overview")
    return len(rows)


def build_manifest(
    *,
    subset_csv_path: Path,
    workbook_path: Path,
    cv_root: Path,
) -> tuple[list[str], list[dict[str, str]], dict[str, Any]]:
    """Validate the researcher-defined subset and build its provenance manifest."""
    resolved_workbook = Path(workbook_path).resolve()
    if resolved_workbook != batch.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK.resolve():
        raise FreezeError(
            "the ablation ground truth must be the single authoritative workbook "
            f"{_display_path(batch.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK)}; "
            f"got {_display_path(Path(workbook_path))}"
        )
    fieldnames, rows = _read_csv_rows(subset_csv_path)
    validated = batch.load_candidate_manifest(
        subset_csv_path,
        workbook_path,
        cv_root,
        expected_count=SUBSET_SIZE,
        allow_subset=True,
    )
    validated_by_id = {candidate.candidate_id: candidate for candidate in validated}
    if len(validated_by_id) != len(validated):
        raise FreezeError("validated subset contains duplicate candidate IDs")
    rows_by_id = {row["candidate_id"]: row for row in rows}
    if len(rows_by_id) != len(rows):
        raise FreezeError("subset CSV contains duplicate candidate IDs")

    missing = [candidate.candidate_id for candidate in validated if candidate.candidate_id not in rows_by_id]
    if missing:
        raise FreezeError(f"validated candidates are missing from the subset CSV: {missing}")

    subset_counts: dict[str, int] = {}
    for candidate in validated:
        # The validated hash and workbook labels are authoritative; refresh the
        # CSV echo so the frozen inputs cannot drift from the actual bytes.
        row = rows_by_id[candidate.candidate_id]
        row["cv_sha256"] = candidate.cv_sha256
        career_id = candidate.annotator_1_career_id
        subset_counts[career_id] = subset_counts.get(career_id, 0) + 1

    if set(subset_counts) != set(EXPECTED_CAREER_IDS):
        raise FreezeError(
            "researcher-defined subset must cover all 10 canonical career categories; "
            f"found {sorted(subset_counts)}"
        )

    workbook_sha256 = _sha256_file(workbook_path)
    label_counts: dict[str, dict[str, int]] = {}
    for annotator in batch.ANNOTATORS:
        counts: dict[str, int] = {}
        for candidate in validated:
            career_id = getattr(candidate, f"{annotator}_career_id")
            counts[career_id] = counts.get(career_id, 0) + 1
        label_counts[annotator] = dict(sorted(counts.items()))
    manifest: dict[str, Any] = {
        "schema_version": SUBSET_SCHEMA_VERSION,
        "subset_version": SUBSET_VERSION,
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "subset_origin": SUBSET_ORIGIN,
        "selection_procedure": SELECTION_PROCEDURE,
        "ground_truth_provenance": {
            "workbook": _display_path(workbook_path),
            "authoritative_workbook": _display_path(
                batch.AUTHORITATIVE_GROUND_TRUTH_WORKBOOK
            ),
            "is_authoritative_workbook": True,
            "workbook_sha256": workbook_sha256,
            "workbook_candidate_count": _workbook_candidate_count(workbook_path),
            "label_columns": list(batch.ANNOTATORS),
            "subset_label_counts": label_counts,
            "label_source": (
                "Candidates Overview sheet of the single researcher-approved "
                "ground-truth workbook. annotator_1 and annotator_2 labels are "
                "evaluated independently and are never passed to inference agents."
            ),
            "labels_validated_against_workbook": True,
            "labels_shared_identically_by_configurations": list(
                SUBSET_CONFIGURATIONS
            ),
        },
        "source_cv_root": _display_path(cv_root),
        "subset_size": len(validated),
        "subset_category_counts": dict(sorted(subset_counts.items())),
        "configurations": list(SUBSET_CONFIGURATIONS),
        "planned_runs": len(validated) * len(SUBSET_CONFIGURATIONS),
        "labels_policy": "evaluator_only; never passed to profile, recommendation, gap, roadmap, or verification agents",
        "same_candidates_for_all_configurations": True,
        "shared_frozen_bundle_per_candidate": False,
        "independent_original_cv_per_configuration": True,
        "independent_extraction": {
            "required": True,
            "shared_extracted_profile": False,
            "configurations": {
                "B0": "B0-specific LLM extraction from the original CV",
                "B2": "B2-specific LLM extraction from the original CV",
                "B3": "B3-specific deterministic extraction from the original CV (no LLM)",
                "F": "F-specific Profile Agent processing of the original CV",
            },
        },
        "historical_supporting_artifacts": {
            "crosswalk_43_candidates": {
                "path": _display_path(HISTORICAL_CROSSWALK),
                "role": (
                    "Separate 43-candidate crosswalk retained as historical/supporting "
                    "data. It is not the source of the researcher-defined 12-CV subset."
                ),
            }
        },
        "candidates": [
            {
                "candidate_id": candidate.candidate_id,
                "workbook_file": candidate.workbook_file,
                "proposed_cv_path": _display_path(candidate.cv_path),
                "cv_sha256": candidate.cv_sha256,
                "category_label": candidate.annotator_1,
                "annotator_1_career_id": candidate.annotator_1_career_id,
                "annotator_1_canonical_name": candidate.annotator_1_canonical_name,
                "annotator_1_mapping_status": candidate.annotator_1_mapping_status,
                "annotator_2": candidate.annotator_2,
                "annotator_2_career_id": candidate.annotator_2_career_id,
                "annotator_2_canonical_name": candidate.annotator_2_canonical_name,
                "annotator_2_mapping_status": candidate.annotator_2_mapping_status,
                "selection_role": "researcher_selected",
            }
            for candidate in validated
        ],
    }
    return fieldnames, rows, manifest


def _display_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(resolved)


def _csv_text(fieldnames: list[str], rows: list[dict[str, str]]) -> str:
    import io

    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subset-csv", type=Path, default=DEFAULT_SUBSET_CSV)
    parser.add_argument("--workbook", type=Path, default=batch.DEFAULT_WORKBOOK)
    parser.add_argument("--cv-root", type=Path, default=batch.DEFAULT_CV_ROOT)
    parser.add_argument("--output-manifest", type=Path, default=DEFAULT_OUTPUT_MANIFEST)
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=None,
        help="Optional path to rewrite the validated subset CSV; defaults to leaving it untouched.",
    )
    args = parser.parse_args(argv)

    try:
        fieldnames, rows, manifest = build_manifest(
            subset_csv_path=args.subset_csv,
            workbook_path=args.workbook,
            cv_root=args.cv_root,
        )
    except (FreezeError, batch.BatchValidationError) as exc:
        print(json.dumps({"status": "REFUSED", "error_type": type(exc).__name__, "message": str(exc)}))
        return 2

    if args.output_csv is not None:
        _atomic_write(args.output_csv, _csv_text(fieldnames, rows))
    _atomic_write(
        args.output_manifest,
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
    )
    print(json.dumps({
        "status": "frozen",
        "subset_origin": manifest["subset_origin"],
        "subset_size": manifest["subset_size"],
        "planned_runs": manifest["planned_runs"],
        "workbook_sha256": manifest["ground_truth_provenance"]["workbook_sha256"],
        "candidate_ids": [row["candidate_id"] for row in rows],
        "output_manifest": str(args.output_manifest),
        "output_csv": str(args.output_csv) if args.output_csv is not None else None,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
