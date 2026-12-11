"""Derive the skill-gap gold set from the reviewed workbook label mapping.

The gold labels follow the frozen TASK A2 rule and nothing else:

    for every REQUIRED skill of a candidate's reference career:
        matched_evidenced    the skill is mapped from >= 1 "Evidence" label
        matched_claimed_only the skill is mapped only from "Skills" labels
        missing              no mapping at all

The script never reads ``system_output``, any experiment artifact, or any
F/B3 skill-gap prediction. It reads only:

    * the reviewed mapping CSV (``data/gold/skill_mapping_template.csv``),
    * the Occupational Knowledge Base (CAREER / SKILL / CAREER_SKILL),
    * the frozen 12-CV subset CSV (for candidate -> reference career).

Mapping-file contract
----------------------
``okb_skill_id`` may hold one or more OKB skill IDs separated by ``;``.
``status`` is one of:

    mapped      at least one OKB skill ID is required; every ID must exist in SKILL
    uncertain   no ID; ``notes`` must explain why (treated as unmapped for gold)
    unmapped    no ID

``unverified`` is accepted as a legacy alias of ``mapped`` so the Step 2 template
does not have to be rewritten. A row blocks the run when it resolves to zero
skill IDs, or when ``review_status`` is explicitly ``pending``/``rejected``.
Unmapped/uncertain rows are never credited; mapped IDs outside the reference
career's CAREER_SKILL set are reported and never credited.

Usage (from the repository root)::

    python backend/scripts/derive_skill_gap_gold.py --emit-mapping-worksheets --worksheets-only
    python backend/scripts/derive_skill_gap_gold.py --candidates A-Data_Analyst-1 --allow-partial
    python backend/scripts/derive_skill_gap_gold.py

Exit codes: 0 success, 1 blocked by unmapped/pending labels, 2 invalid input.
"""
from __future__ import annotations

import argparse
import collections
import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OKB = REPO_ROOT / "data/occupational_knowledge_base_verified_v1_0.xlsx"
DEFAULT_SUBSET = REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.csv"
DEFAULT_MAPPING = REPO_ROOT / "data/gold/skill_mapping_template.csv"
DEFAULT_OUT = REPO_ROOT / "data/gold/skill_gap_gold.csv"
DEFAULT_WORKSHEET_DIR = REPO_ROOT / "data/gold"

GOLD_STATUSES = ("matched_evidenced", "matched_claimed_only", "missing")
SHEETS = ("Skills", "Evidence")
MAPPED_STATUSES = {"mapped", "unverified"}
BLOCKING_REVIEW_STATUSES = {"pending", "rejected"}
DERIVED_BY = "workbook_rule"
MAPPING_COLUMNS = ("candidate_id", "source_sheet", "workbook_label", "okb_skill_id", "status")
GOLD_COLUMNS = (
    "candidate_id", "career_id", "skill_id", "canonical_name", "status",
    "evidence_labels", "skills_labels", "derived_by", "partial",
)
WORKSHEET_COLUMNS = (
    "candidate_id", "career_id",
    "required_skill_id", "required_skill_name", "required_skill_definition",
    "covered_by_exact",
    "label_source_sheet", "label_workbook_label", "label_status", "label_notes",
)


class GoldDerivationError(Exception):
    """Invalid input; the caller must abort without writing the gold file."""


# --------------------------------------------------------------------------- OKB
@dataclass(frozen=True)
class OkbData:
    careers: dict[str, str]
    skill_names: dict[str, str]
    skill_definitions: dict[str, str]
    required: dict[str, tuple[str, ...]]


def _cell(value) -> str:
    return "" if value is None else str(value).strip()


def _header_index(rows: list[tuple], sheet: str) -> tuple[int, dict[str, int]]:
    for i in range(min(6, len(rows))):
        cells = [_cell(c) for c in rows[i]]
        if cells and any(cells):
            return i, {name: j for j, name in enumerate(cells) if name}
    raise GoldDerivationError(f"sheet {sheet!r} has no header row")


def _require_columns(sheet: str, index: dict[str, int], required: tuple[str, ...]) -> None:
    missing = [name for name in required if name not in index]
    if missing:
        raise GoldDerivationError(f"sheet {sheet!r} is missing column(s): {missing}")


def load_okb(path: str | Path) -> OkbData:
    path = Path(path)
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - surfaced as a clean validation error
        raise GoldDerivationError(f"cannot open OKB workbook {path}: {exc}") from exc
    try:
        sheets = set(wb.sheetnames)
        for name in ("CAREER", "SKILL", "CAREER_SKILL"):
            if name not in sheets:
                raise GoldDerivationError(f"OKB workbook is missing sheet {name!r}")

        rows = list(wb["CAREER"].iter_rows(values_only=True))
        h, ix = _header_index(rows, "CAREER")
        _require_columns("CAREER", ix, ("career_id", "canonical_name"))
        careers: dict[str, str] = {}
        for r in rows[h + 1:]:
            cid, name = _cell(r[ix["career_id"]]), _cell(r[ix["canonical_name"]])
            if not cid:
                continue
            if cid in careers:
                raise GoldDerivationError(f"duplicate career_id {cid!r} in CAREER")
            careers[cid] = name

        rows = list(wb["SKILL"].iter_rows(values_only=True))
        h, ix = _header_index(rows, "SKILL")
        _require_columns("SKILL", ix, ("skill_id", "canonical_name"))
        definition_col = next(
            (name for name in ("definition", "description") if name in ix), None
        )
        skill_names: dict[str, str] = {}
        skill_definitions: dict[str, str] = {}
        for r in rows[h + 1:]:
            sid, name = _cell(r[ix["skill_id"]]), _cell(r[ix["canonical_name"]])
            if not sid:
                continue
            if sid in skill_names:
                raise GoldDerivationError(f"duplicate skill_id {sid!r} in SKILL")
            skill_names[sid] = name
            skill_definitions[sid] = _cell(r[ix[definition_col]]) if definition_col else ""

        rows = list(wb["CAREER_SKILL"].iter_rows(values_only=True))
        h, ix = _header_index(rows, "CAREER_SKILL")
        _require_columns("CAREER_SKILL", ix, ("career_id", "skill_id"))
        required: dict[str, list[str]] = collections.defaultdict(list)
        for r in rows[h + 1:]:
            cid, sid = _cell(r[ix["career_id"]]), _cell(r[ix["skill_id"]])
            if not cid or not sid:
                continue
            if cid not in careers:
                raise GoldDerivationError(
                    f"CAREER_SKILL references unknown career_id {cid!r}"
                )
            if sid not in skill_names:
                raise GoldDerivationError(
                    f"CAREER_SKILL references unknown skill_id {sid!r}"
                )
            if sid in required[cid]:
                raise GoldDerivationError(
                    f"CAREER_SKILL repeats ({cid}, {sid})"
                )
            required[cid].append(sid)
    finally:
        wb.close()

    if not careers:
        raise GoldDerivationError("OKB CAREER sheet is empty")
    return OkbData(
        careers=careers,
        skill_names=skill_names,
        skill_definitions=skill_definitions,
        required={cid: tuple(sids) for cid, sids in required.items()},
    )


# ------------------------------------------------------------------------ subset
def load_subset(path: str | Path) -> tuple[list[str], dict[str, str]]:
    path = Path(path)
    if not path.exists():
        raise GoldDerivationError(f"subset CSV not found: {path}")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise GoldDerivationError("subset CSV has no header")
        missing = [c for c in ("candidate_id", "annotator_1_career_id")
                   if c not in reader.fieldnames]
        if missing:
            raise GoldDerivationError(f"subset CSV is missing column(s): {missing}")
        order: list[str] = []
        careers: dict[str, str] = {}
        for row in reader:
            cid = _cell(row.get("candidate_id"))
            career = _cell(row.get("annotator_1_career_id"))
            if not cid:
                continue
            if cid in careers:
                raise GoldDerivationError(f"duplicate candidate_id {cid!r} in subset CSV")
            careers[cid] = career
            order.append(cid)
    if not order:
        raise GoldDerivationError("subset CSV contains no candidates")
    return order, careers


# ----------------------------------------------------------------------- mapping
@dataclass
class MappingRow:
    line: int
    candidate_id: str
    source_sheet: str
    workbook_label: str
    status: str
    notes: str
    review_status: str
    mapper: str
    okb_skill_ids: tuple[str, ...] = field(default_factory=tuple)

    @property
    def review_pending(self) -> bool:
        return self.review_status.strip().casefold() in BLOCKING_REVIEW_STATUSES

    @property
    def blocking(self) -> bool:
        return not self.okb_skill_ids or self.review_pending


def load_mapping(path: str | Path, okb: OkbData) -> list[MappingRow]:
    path = Path(path)
    if not path.exists():
        raise GoldDerivationError(f"mapping CSV not found: {path}")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise GoldDerivationError("mapping CSV has no header")
        missing = [c for c in MAPPING_COLUMNS if c not in reader.fieldnames]
        if missing:
            raise GoldDerivationError(f"mapping CSV is missing column(s): {missing}")
        rows: list[MappingRow] = []
        errors: list[str] = []
        for line, row in enumerate(reader, start=2):
            cid = _cell(row.get("candidate_id"))
            sheet = _cell(row.get("source_sheet"))
            label = _cell(row.get("workbook_label"))
            status = _cell(row.get("status")).casefold()
            notes = _cell(row.get("notes"))
            review_status = _cell(row.get("review_status"))
            mapper = _cell(row.get("mapper"))
            raw_ids = [part.strip() for part in _cell(row.get("okb_skill_id")).split(";")]
            ids = tuple(dict.fromkeys(part for part in raw_ids if part))
            where = f"line {line} ({cid or '?'} / {sheet or '?'} / {label or '?'})"

            if not cid:
                errors.append(f"{where}: empty candidate_id")
            if sheet not in SHEETS:
                errors.append(f"{where}: source_sheet must be one of {SHEETS}")
            if not label:
                errors.append(f"{where}: empty workbook_label")
            if status in MAPPED_STATUSES:
                if not ids:
                    errors.append(f"{where}: status={status!r} requires at least one okb_skill_id")
                for sid in ids:
                    if sid not in okb.skill_names:
                        errors.append(f"{where}: unknown OKB skill_id {sid!r}")
            elif status == "uncertain":
                if ids:
                    errors.append(f"{where}: status='uncertain' must leave okb_skill_id empty")
                if not notes:
                    errors.append(f"{where}: status='uncertain' requires notes")
            elif status == "unmapped":
                if ids:
                    errors.append(f"{where}: status='unmapped' must leave okb_skill_id empty")
            else:
                errors.append(f"{where}: unknown status {status!r} (expected mapped/uncertain/unmapped)")

            rows.append(MappingRow(
                line=line, candidate_id=cid, source_sheet=sheet,
                workbook_label=label, status=status, notes=notes,
                review_status=review_status, mapper=mapper, okb_skill_ids=ids,
            ))
    if errors:
        raise GoldDerivationError("mapping validation failed:\n  " + "\n  ".join(errors))
    if not rows:
        raise GoldDerivationError("mapping CSV contains no rows")
    return rows


def group_mapping(
    rows: list[MappingRow], subset_order: list[str]
) -> dict[str, list[MappingRow]]:
    known = set(subset_order)
    unknown = sorted({r.candidate_id for r in rows if r.candidate_id not in known})
    if unknown:
        raise GoldDerivationError(
            f"mapping references candidate(s) outside the subset CSV: {unknown}"
        )
    grouped: dict[str, list[MappingRow]] = collections.defaultdict(list)
    for row in rows:
        grouped[row.candidate_id].append(row)
    for rows_for_candidate in grouped.values():
        rows_for_candidate.sort(key=lambda r: r.line)
    return grouped


# -------------------------------------------------------------------- derivation
def derive_candidate(
    candidate_id: str, career_id: str, rows: list[MappingRow], okb: OkbData
) -> tuple[list[dict], list[str], bool]:
    """Return (gold rows, out-of-career skill IDs, candidate_is_partial)."""
    if career_id not in okb.required:
        raise GoldDerivationError(
            f"candidate {candidate_id!r} has reference career {career_id!r} "
            "with no CAREER_SKILL requirements"
        )
    required = okb.required[career_id]
    required_set = set(required)

    evidence_labels: dict[str, list[str]] = collections.defaultdict(list)
    skill_labels: dict[str, list[str]] = collections.defaultdict(list)
    mapped_ids: set[str] = set()
    for row in rows:
        for sid in row.okb_skill_ids:
            mapped_ids.add(sid)
            target = evidence_labels if row.source_sheet == "Evidence" else skill_labels
            if row.workbook_label not in target[sid]:
                target[sid].append(row.workbook_label)

    gold: list[dict] = []
    for sid in required:
        if sid in evidence_labels:
            status = "matched_evidenced"
        elif sid in skill_labels:
            status = "matched_claimed_only"
        else:
            status = "missing"
        gold.append({
            "candidate_id": candidate_id,
            "career_id": career_id,
            "skill_id": sid,
            "canonical_name": okb.skill_names.get(sid, ""),
            "status": status,
            "evidence_labels": "; ".join(evidence_labels.get(sid, [])),
            "skills_labels": "; ".join(skill_labels.get(sid, [])),
        })

    out_of_career = sorted(mapped_ids - required_set)
    partial = any(row.blocking for row in rows)
    return gold, out_of_career, partial


# ------------------------------------------------------------------------- output
def write_gold(path: str | Path, rows: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=GOLD_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "derived_by": DERIVED_BY})


def emit_mapping_worksheets(
    directory: str | Path,
    candidates: list[str],
    careers: dict[str, str],
    grouped: dict[str, list[MappingRow]],
    okb: OkbData,
) -> list[Path]:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for cid in candidates:
        career_id = careers[cid]
        rows = grouped.get(cid, [])
        exact_ids = {
            sid for row in rows if row.mapper.casefold() == "auto-exact"
            for sid in row.okb_skill_ids
        }
        required = okb.required.get(career_id, ())
        labels = [row for row in rows if not row.okb_skill_ids]
        width = max(len(required), len(labels))
        path = directory / f"mapping_worksheet_{cid}.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=WORKSHEET_COLUMNS)
            writer.writeheader()
            for i in range(width):
                record = {name: "" for name in WORKSHEET_COLUMNS}
                record["candidate_id"] = cid
                record["career_id"] = career_id
                if i < len(required):
                    sid = required[i]
                    record["required_skill_id"] = sid
                    record["required_skill_name"] = okb.skill_names.get(sid, "")
                    record["required_skill_definition"] = okb.skill_definitions.get(sid, "")
                    record["covered_by_exact"] = "true" if sid in exact_ids else "false"
                if i < len(labels):
                    row = labels[i]
                    record["label_source_sheet"] = row.source_sheet
                    record["label_workbook_label"] = row.workbook_label
                    record["label_status"] = row.status
                    record["label_notes"] = row.notes
                writer.writerow(record)
        written.append(path)
    return written


# ---------------------------------------------------------------------------- CLI
def _parse_candidates(raw: str | None, subset_order: list[str]) -> list[str]:
    if raw is None:
        return list(subset_order)
    selected = [part.strip() for part in raw.split(",") if part.strip()]
    if not selected:
        raise GoldDerivationError("--candidates was given but no candidate ID was parsed")
    unknown = [cid for cid in selected if cid not in subset_order]
    if unknown:
        raise GoldDerivationError(f"--candidates not in the subset CSV: {unknown}")
    return list(dict.fromkeys(selected))


def _print_status_counts(rows: list[dict]) -> None:
    counts = collections.Counter(row["status"] for row in rows)
    print("status counts: " + ", ".join(
        f"{status}={counts.get(status, 0)}" for status in GOLD_STATUSES
    ))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Derive skill_gap_gold.csv from the reviewed workbook label mapping."
    )
    parser.add_argument("--mapping", default=str(DEFAULT_MAPPING))
    parser.add_argument("--okb", default=str(DEFAULT_OKB))
    parser.add_argument("--subset", default=str(DEFAULT_SUBSET))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--candidates", default=None,
                        help="comma-separated subset candidate IDs (pilot mode)")
    parser.add_argument("--allow-partial", action="store_true",
                        help="derive despite unmapped/uncertain/pending labels")
    parser.add_argument("--emit-mapping-worksheets", action="store_true")
    parser.add_argument("--worksheet-dir", default=str(DEFAULT_WORKSHEET_DIR))
    parser.add_argument("--worksheets-only", action="store_true")
    args = parser.parse_args(argv)

    try:
        okb = load_okb(args.okb)
        subset_order, careers = load_subset(args.subset)
        mapping_rows = load_mapping(args.mapping, okb)
        grouped = group_mapping(mapping_rows, subset_order)
        selected = _parse_candidates(args.candidates, subset_order)

        missing_rows = [cid for cid in selected if not grouped.get(cid)]
        if missing_rows:
            raise GoldDerivationError(
                f"selected candidate(s) have no mapping rows: {missing_rows}"
            )

        if args.emit_mapping_worksheets or args.worksheets_only:
            written = emit_mapping_worksheets(
                args.worksheet_dir, selected, careers, grouped, okb
            )
            print(f"mapping worksheets written: {len(written)}")
            for path in written:
                print(f"  {path}")
            if args.worksheets_only:
                return 0

        blocked = {
            cid: [row for row in grouped[cid] if row.blocking] for cid in selected
        }
        blocked = {cid: rows for cid, rows in blocked.items() if rows}
        if blocked and not args.allow_partial:
            print("REFUSED: selected candidate(s) still have unmapped/uncertain/pending labels.",
                  file=sys.stderr)
            for cid, rows in blocked.items():
                print(f"  {cid}: {len(rows)} blocking row(s)", file=sys.stderr)
                for row in rows[:5]:
                    reason = (
                        "review_status=" + (row.review_status or "pending")
                        if row.okb_skill_ids else f"status={row.status}"
                    )
                    print(
                        f"    line {row.line}: {row.source_sheet} / "
                        f"{row.workbook_label!r} ({reason})",
                        file=sys.stderr,
                    )
                if len(rows) > 5:
                    print(f"    ... {len(rows) - 5} more", file=sys.stderr)
            print("Re-run with --allow-partial to write a partial gold set.", file=sys.stderr)
            return 1

        all_gold: list[dict] = []
        out_of_career_report: list[tuple[str, str, str, str]] = []
        partial_candidates: list[str] = []
        per_candidate: list[tuple[str, str, int, int, int, int, int, bool]] = []
        for cid in selected:
            career_id = careers[cid]
            gold, out_of_career, partial = derive_candidate(cid, career_id, grouped[cid], okb)
            for row in gold:
                row["partial"] = "true" if partial else "false"
            all_gold.extend(gold)
            if partial:
                partial_candidates.append(cid)
            for sid in out_of_career:
                labels = sorted({
                    f"{row.source_sheet}:{row.workbook_label}"
                    for row in grouped[cid] if sid in row.okb_skill_ids
                })
                out_of_career_report.append(
                    (cid, career_id, sid, okb.skill_names.get(sid, ""), "; ".join(labels))
                )
            counts = collections.Counter(row["status"] for row in gold)
            per_candidate.append((
                cid, career_id, len(gold),
                counts.get("matched_evidenced", 0),
                counts.get("matched_claimed_only", 0),
                counts.get("missing", 0),
                len(blocked.get(cid, [])),
                partial,
            ))

        write_gold(args.out, all_gold)

        print("GOLD DERIVATION — derived_by=workbook_rule")
        print(f"mapping : {args.mapping}")
        print(f"output  : {args.out}")
        print(f"candidates: {len(selected)}  rows: {len(all_gold)}")
        print(f"partial output: {'yes' if partial_candidates else 'no'}"
              + (f" ({', '.join(partial_candidates)})" if partial_candidates else ""))
        _print_status_counts(all_gold)
        print()
        head = (f"{'candidate':38} {'career':6} {'req':>4} {'ev':>3} {'co':>3} "
                f"{'miss':>4} {'block':>5} {'partial':>7}")
        print(head)
        print("-" * len(head))
        for cid, career_id, n, ev, co, mi, block, partial in per_candidate:
            print(f"{cid:38} {career_id:6} {n:>4} {ev:>3} {co:>3} {mi:>4} "
                  f"{block:>5} {('yes' if partial else 'no'):>7}")

        uncertain = [row for cid in selected for row in grouped[cid]
                     if row.status == "uncertain"]
        print(f"\nUNCERTAIN ROWS (treated as unmapped for gold): {len(uncertain)}")
        for row in uncertain:
            print(f"  {row.candidate_id} | {row.source_sheet} | {row.workbook_label!r} "
                  f"| notes={row.notes!r}")

        print(f"\nOUT-OF-CAREER MAPPED IDS (reported, never credited): {len(out_of_career_report)}")
        for cid, career_id, sid, name, labels in out_of_career_report:
            print(f"  {cid} | {career_id} | {sid} {name!r} | {labels}")
        return 0
    except GoldDerivationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
