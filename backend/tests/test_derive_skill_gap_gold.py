"""Synthetic tests for ``backend/scripts/derive_skill_gap_gold.py``.

Every fixture here is invented: a tiny OKB workbook, a tiny subset CSV and a
tiny mapping CSV built in ``tmp_path``. No real workbook, no real gold file and
no experiment artifact is read or written.

Covered behaviour:

* the three frozen gold statuses (evidenced / claimed-only / missing),
* Evidence winning over Skills for the same skill,
* ``;``-separated multi-ID cells,
* out-of-career mapped IDs (reported, never credited),
* ``uncertain`` rows (unmapped for gold, listed in the report),
* ``--allow-partial`` versus refusal,
* ``partial=true`` marking per candidate,
* ``--candidates`` pilot isolation,
* validation errors for malformed mapping rows,
* the per-candidate mapping worksheet output.
"""
from __future__ import annotations

import csv
import os
import sys

import pytest
from openpyxl import Workbook

BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _path in (BACKEND_ROOT, os.path.join(BACKEND_ROOT, "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_skill_gap_gold as gold  # noqa: E402


# --------------------------------------------------------------------- fixtures
SKILLS = [
    ("S001", "Access Control"),
    ("S002", "Algorithms"),
    ("S003", "Analytical Reporting"),
    ("S004", "Application Monitoring"),
    ("S005", "Authentication"),
]
CAREERS = [("C01", "Career One"), ("C02", "Career Two")]
REQUIREMENTS = [
    ("C01", "S001"),
    ("C01", "S002"),
    ("C01", "S003"),
    ("C01", "S005"),
    ("C02", "S002"),
    ("C02", "S004"),
]
SUBSET_DEFAULT = [("cand_a", "C01")]
SUBSET_TWO = [("cand_a", "C01"), ("cand_b", "C02")]


def make_okb(path, skills=None, careers=None, requirements=None, definitions=False):
    skills = SKILLS if skills is None else skills
    careers = CAREERS if careers is None else careers
    requirements = REQUIREMENTS if requirements is None else requirements

    wb = Workbook()
    ws = wb.active
    ws.title = "CAREER"
    ws.append(["career_id", "canonical_name", "domain"])
    for career_id, name in careers:
        ws.append([career_id, name, "Test"])

    ws = wb.create_sheet("SKILL")
    header = ["skill_id", "canonical_name", "skill_group_id", "status"]
    if definitions:
        header.append("definition")
    ws.append(header)
    for skill_id, name in skills:
        row = [skill_id, name, "SG01", "TEST"]
        if definitions:
            row.append(f"{name} definition")
        ws.append(row)

    ws = wb.create_sheet("CAREER_SKILL")
    ws.append(["relationship_id", "career_id", "skill_id", "skill_name"])
    for index, (career_id, skill_id) in enumerate(requirements, start=1):
        ws.append([f"R{index:03d}", career_id, skill_id, ""])

    wb.save(path)


def make_subset(path, rows=None):
    rows = SUBSET_DEFAULT if rows is None else rows
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["candidate_id", "annotator_1_career_id", "note"])
        for candidate_id, career_id in rows:
            writer.writerow([candidate_id, career_id, "synthetic"])


def mapping_row(
    candidate_id="cand_a",
    source_sheet="Skills",
    workbook_label="label",
    okb_skill_id="",
    mapper="",
    status="mapped",
    reviewer="tester",
    review_status="approved",
    notes="",
):
    return {
        "candidate_id": candidate_id,
        "source_sheet": source_sheet,
        "workbook_label": workbook_label,
        "okb_skill_id": okb_skill_id,
        "mapper": mapper,
        "status": status,
        "reviewer": reviewer,
        "review_status": review_status,
        "notes": notes,
    }


def make_mapping(path, rows):
    columns = [
        "candidate_id", "source_sheet", "workbook_label", "okb_skill_id",
        "mapper", "status", "reviewer", "review_status", "notes",
    ]
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


# --------------------------------------------------------------- default rows
# Complete mapping for cand_a (C01): S001 evidenced, S002 + S003 claimed only,
# S005 has no label at all -> missing. No blocking row.
COMPLETE_A = [
    mapping_row(source_sheet="Evidence", workbook_label="Access control audit",
                okb_skill_id="S001"),
    mapping_row(source_sheet="Skills", workbook_label="Algorithms",
                okb_skill_id="S002"),
    mapping_row(source_sheet="Skills", workbook_label="Analytical reporting",
                okb_skill_id="S003"),
]
COMPLETE_B = [
    mapping_row(candidate_id="cand_b", source_sheet="Skills",
                workbook_label="Algorithms", okb_skill_id="S002"),
    mapping_row(candidate_id="cand_b", source_sheet="Evidence",
                workbook_label="App monitoring", okb_skill_id="S004"),
]


class Run:
    def __init__(self, code, tmp_path):
        self.code = code
        self.tmp_path = tmp_path
        self.gold_path = tmp_path / "skill_gap_gold.csv"
        self.worksheet_dir = tmp_path / "worksheets"

    @property
    def gold_rows(self):
        with open(self.gold_path, encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def by_skill(self, candidate_id):
        return {row["skill_id"]: row for row in self.gold_rows
                if row["candidate_id"] == candidate_id}

    def worksheet(self, candidate_id):
        path = self.worksheet_dir / f"mapping_worksheet_{candidate_id}.csv"
        with open(path, encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))


def run_script(
    tmp_path,
    mapping_rows,
    *,
    subset_rows=None,
    candidates=None,
    allow_partial=False,
    worksheets=False,
    worksheets_only=False,
    definitions=False,
    okb_kwargs=None,
    out_name="skill_gap_gold.csv",
):
    okb_path = tmp_path / "okb.xlsx"
    make_okb(okb_path, definitions=definitions, **(okb_kwargs or {}))
    subset_path = tmp_path / "subset.csv"
    make_subset(subset_path, subset_rows)
    mapping_path = tmp_path / "mapping.csv"
    make_mapping(mapping_path, mapping_rows)

    result = Run(0, tmp_path)
    out_path = tmp_path / out_name
    argv = [
        "--okb", str(okb_path),
        "--subset", str(subset_path),
        "--mapping", str(mapping_path),
        "--out", str(out_path),
        "--worksheet-dir", str(result.worksheet_dir),
    ]
    if candidates is not None:
        argv += ["--candidates", candidates]
    if allow_partial:
        argv.append("--allow-partial")
    if worksheets:
        argv.append("--emit-mapping-worksheets")
    if worksheets_only:
        argv.append("--worksheets-only")

    result.code = gold.main(argv)
    result.gold_path = out_path
    return result


# ------------------------------------------------------------------ gold status
def test_each_status_and_column_contract(tmp_path):
    result = run_script(tmp_path, COMPLETE_A)
    assert result.code == 0

    with open(result.gold_path, encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle))
    assert header == [
        "candidate_id", "career_id", "skill_id", "canonical_name", "status",
        "evidence_labels", "skills_labels", "derived_by", "partial",
    ]

    rows = result.by_skill("cand_a")
    assert list(rows) == ["S001", "S002", "S003", "S005"]
    assert rows["S001"]["status"] == "matched_evidenced"
    assert rows["S001"]["evidence_labels"] == "Access control audit"
    assert rows["S001"]["skills_labels"] == ""
    assert rows["S002"]["status"] == "matched_claimed_only"
    assert rows["S002"]["skills_labels"] == "Algorithms"
    assert rows["S002"]["evidence_labels"] == ""
    assert rows["S003"]["status"] == "matched_claimed_only"
    assert rows["S005"]["status"] == "missing"
    assert rows["S005"]["canonical_name"] == "Authentication"
    assert all(row["career_id"] == "C01" for row in rows.values())
    assert all(row["derived_by"] == "workbook_rule" for row in rows.values())
    assert all(row["partial"] == "false" for row in rows.values())


def test_evidence_wins_over_skills_for_same_skill(tmp_path):
    rows = [
        mapping_row(source_sheet="Skills", workbook_label="Access control",
                    okb_skill_id="S001"),
        mapping_row(source_sheet="Evidence", workbook_label="Access audit",
                    okb_skill_id="S001"),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 0
    row = result.by_skill("cand_a")["S001"]
    assert row["status"] == "matched_evidenced"
    assert row["evidence_labels"] == "Access audit"
    assert row["skills_labels"] == "Access control"


def test_multi_id_cell_credits_each_required_skill_and_dedupes(tmp_path):
    rows = [
        mapping_row(source_sheet="Evidence", workbook_label="Sec/alg bundle",
                    okb_skill_id="S001; S002;S001"),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 0
    by_skill = result.by_skill("cand_a")
    assert by_skill["S001"]["status"] == "matched_evidenced"
    assert by_skill["S002"]["status"] == "matched_evidenced"
    assert by_skill["S001"]["evidence_labels"].count("Sec/alg bundle") == 1
    assert by_skill["S005"]["status"] == "missing"


def test_unverified_is_accepted_as_legacy_mapped_alias(tmp_path):
    rows = [mapping_row(source_sheet="Evidence", workbook_label="Access audit",
                        okb_skill_id="S001", status="unverified")]
    result = run_script(tmp_path, rows)
    assert result.code == 0
    assert result.by_skill("cand_a")["S001"]["status"] == "matched_evidenced"


# ------------------------------------------------------------------ off-career
def test_out_of_career_ids_are_reported_and_never_credited(tmp_path, capsys):
    rows = COMPLETE_A + [
        mapping_row(source_sheet="Skills", workbook_label="Monitoring",
                    okb_skill_id="S004"),
        mapping_row(source_sheet="Evidence", workbook_label="Monitoring audit",
                    okb_skill_id="S004"),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 0

    rows_by_skill = result.by_skill("cand_a")
    assert "S004" not in rows_by_skill
    # The off-career ID must not leak credit onto any required skill.
    assert rows_by_skill["S001"]["status"] == "matched_evidenced"
    assert rows_by_skill["S002"]["status"] == "matched_claimed_only"
    assert rows_by_skill["S005"]["status"] == "missing"

    output = capsys.readouterr().out
    assert "OUT-OF-CAREER MAPPED IDS (reported, never credited): 1" in output
    assert "S004" in output
    assert "Skills:Monitoring" in output and "Evidence:Monitoring audit" in output


def test_off_career_only_does_not_make_candidate_partial(tmp_path):
    rows = COMPLETE_A + [
        mapping_row(source_sheet="Skills", workbook_label="Monitoring",
                    okb_skill_id="S004"),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 0
    assert all(row["partial"] == "false" for row in result.gold_rows)


# ------------------------------------------------------------------- uncertain
def test_uncertain_row_is_unmapped_for_gold_but_listed(tmp_path, capsys):
    rows = COMPLETE_A + [
        mapping_row(source_sheet="Skills", workbook_label="Vague claim",
                    okb_skill_id="", mapper="", status="uncertain",
                    review_status="approved", notes="label too vague to map"),
    ]
    result = run_script(tmp_path, rows, allow_partial=True)
    assert result.code == 0

    assert result.by_skill("cand_a")["S005"]["status"] == "missing"
    assert all(row["partial"] == "true" for row in result.gold_rows)

    output = capsys.readouterr().out
    assert "UNCERTAIN ROWS (treated as unmapped for gold): 1" in output
    assert "Vague claim" in output
    assert "label too vague to map" in output
    assert "partial output: yes" in output


# --------------------------------------------------------------- partial / run
def test_refuses_to_run_with_unresolved_label(tmp_path, capsys):
    rows = COMPLETE_A + [
        mapping_row(source_sheet="Skills", workbook_label="Unmapped claim",
                    okb_skill_id="", mapper="", status="unmapped",
                    review_status="approved"),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 1
    assert not result.gold_path.exists()
    error = capsys.readouterr().err
    assert "REFUSED" in error
    assert "cand_a: 1 blocking row(s)" in error
    assert "Unmapped claim" in error
    assert "Re-run with --allow-partial" in error


def test_refuses_to_run_with_pending_review_status(tmp_path, capsys):
    rows = [
        mapping_row(source_sheet="Evidence", workbook_label="Access audit",
                    okb_skill_id="S001", review_status="pending"),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 1
    assert not result.gold_path.exists()
    assert "review_status=pending" in capsys.readouterr().err


def test_rejected_review_status_blocks_even_with_ids(tmp_path):
    rows = [
        mapping_row(source_sheet="Evidence", workbook_label="Access audit",
                    okb_skill_id="S001", review_status="rejected"),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 1
    assert not result.gold_path.exists()


def test_blank_review_status_does_not_block(tmp_path):
    rows = [
        mapping_row(source_sheet="Evidence", workbook_label="Access audit",
                    okb_skill_id="S001", review_status=""),
    ]
    result = run_script(tmp_path, rows)
    assert result.code == 0
    assert all(row["partial"] == "false" for row in result.gold_rows)


def test_allow_partial_marks_only_the_affected_candidate(tmp_path):
    rows = (
        [mapping_row(candidate_id="cand_a", source_sheet="Evidence",
                     workbook_label="Access audit", okb_skill_id="S001"),
         mapping_row(candidate_id="cand_a", source_sheet="Skills",
                     workbook_label="Unmapped claim", okb_skill_id="",
                     status="unmapped")]
        + COMPLETE_B
    )
    result = run_script(tmp_path, rows, subset_rows=SUBSET_TWO, allow_partial=True)
    assert result.code == 0

    assert all(row["partial"] == "true" for row in result.gold_rows
               if row["candidate_id"] == "cand_a")
    assert all(row["partial"] == "false" for row in result.gold_rows
               if row["candidate_id"] == "cand_b")


def test_candidates_pilot_writes_only_selected_candidate(tmp_path):
    rows = COMPLETE_A + COMPLETE_B
    full = run_script(tmp_path, rows, subset_rows=SUBSET_TWO, out_name="full.csv")
    assert full.code == 0
    assert {row["candidate_id"] for row in full.gold_rows} == {"cand_a", "cand_b"}

    pilot = run_script(tmp_path, rows, subset_rows=SUBSET_TWO,
                       candidates="cand_a", out_name="pilot.csv")
    assert pilot.code == 0
    assert pilot.gold_rows
    assert {row["candidate_id"] for row in pilot.gold_rows} == {"cand_a"}


def test_unknown_candidate_selection_is_invalid(tmp_path, capsys):
    result = run_script(tmp_path, COMPLETE_A, candidates="ghost")
    assert result.code == 2
    assert not result.gold_path.exists()
    assert "not in the subset CSV" in capsys.readouterr().err


# --------------------------------------------------------------- invalid input
@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda row: row.update(okb_skill_id="S999"), "unknown OKB skill_id"),
        (lambda row: row.update(status="done"), "unknown status"),
        (lambda row: row.update(status="uncertain", okb_skill_id="S001"),
         "must leave okb_skill_id empty"),
        (lambda row: row.update(status="uncertain", notes=""), "requires notes"),
        (lambda row: row.update(status="mapped", okb_skill_id=""),
         "requires at least one okb_skill_id"),
        (lambda row: row.update(status="unmapped", okb_skill_id="S001"),
         "must leave okb_skill_id empty"),
        (lambda row: row.update(candidate_id=""), "empty candidate_id"),
        (lambda row: row.update(source_sheet="Projects"), "source_sheet must be one of"),
        (lambda row: row.update(workbook_label=""), "empty workbook_label"),
    ],
)
def test_mapping_validation_errors_write_nothing(tmp_path, capsys, mutate, expected):
    row = mapping_row(source_sheet="Evidence", workbook_label="Access audit",
                      okb_skill_id="S001")
    mutate(row)
    result = run_script(tmp_path, [row])
    assert result.code == 2
    assert not result.gold_path.exists()
    error = capsys.readouterr().err
    assert "ERROR" in error
    assert expected in error


def test_mapping_candidate_outside_subset_is_invalid(tmp_path, capsys):
    rows = [mapping_row(candidate_id="ghost", source_sheet="Evidence",
                        workbook_label="Access audit", okb_skill_id="S001")]
    result = run_script(tmp_path, rows)
    assert result.code == 2
    assert not result.gold_path.exists()
    assert "outside the subset CSV" in capsys.readouterr().err


def test_selected_candidate_without_mapping_rows_is_invalid(tmp_path, capsys):
    result = run_script(tmp_path, COMPLETE_A, subset_rows=SUBSET_TWO,
                        candidates="cand_b")
    assert result.code == 2
    assert not result.gold_path.exists()
    assert "have no mapping rows" in capsys.readouterr().err


def test_subset_career_without_requirements_is_invalid(tmp_path, capsys):
    result = run_script(
        tmp_path,
        COMPLETE_A,
        subset_rows=[("cand_a", "C99")],
    )
    assert result.code == 2
    assert not result.gold_path.exists()
    assert "no CAREER_SKILL requirements" in capsys.readouterr().err


def test_missing_okb_sheet_is_invalid(tmp_path, capsys):
    okb_path = tmp_path / "broken.xlsx"
    wb = Workbook()
    wb.active.title = "CAREER"
    wb.active.append(["career_id", "canonical_name"])
    wb.active.append(["C01", "Career One"])
    wb.save(okb_path)

    subset_path = tmp_path / "subset.csv"
    make_subset(subset_path)
    mapping_path = tmp_path / "mapping.csv"
    make_mapping(mapping_path, COMPLETE_A)

    code = gold.main([
        "--okb", str(okb_path),
        "--subset", str(subset_path),
        "--mapping", str(mapping_path),
        "--out", str(tmp_path / "out.csv"),
        "--worksheet-dir", str(tmp_path / "worksheets"),
    ])
    assert code == 2
    assert not (tmp_path / "out.csv").exists()
    assert "missing sheet" in capsys.readouterr().err


# ------------------------------------------------------------------ worksheets
def test_worksheets_only_pairs_required_skills_with_unmapped_labels(tmp_path):
    rows = [
        mapping_row(source_sheet="Skills", workbook_label="Access Control",
                    okb_skill_id="S001", mapper="auto-exact", status="unverified"),
        mapping_row(source_sheet="Skills", workbook_label="Algorithms",
                    okb_skill_id="S002", mapper="auto-exact", status="unverified"),
        mapping_row(source_sheet="Skills", workbook_label="Vague claim",
                    okb_skill_id="", status="uncertain", notes="needs a decision"),
        mapping_row(source_sheet="Evidence", workbook_label="Unmapped evidence",
                    okb_skill_id="", status="unmapped"),
    ]
    result = run_script(tmp_path, rows, worksheets=True, worksheets_only=True)
    assert result.code == 0
    assert not result.gold_path.exists()

    worksheet = result.worksheet("cand_a")
    assert len(worksheet) == 4
    required = {row["required_skill_id"]: row for row in worksheet
                if row["required_skill_id"]}
    assert set(required) == {"S001", "S002", "S003", "S005"}
    assert required["S001"]["required_skill_name"] == "Access Control"
    assert required["S001"]["covered_by_exact"] == "true"
    assert required["S002"]["covered_by_exact"] == "true"
    assert required["S003"]["covered_by_exact"] == "false"
    assert required["S005"]["covered_by_exact"] == "false"
    assert required["S001"]["required_skill_definition"] == ""

    labels = [(row["label_source_sheet"], row["label_workbook_label"])
              for row in worksheet if row["label_workbook_label"]]
    assert labels == [("Skills", "Vague claim"), ("Evidence", "Unmapped evidence")]
    assert worksheet[0]["candidate_id"] == "cand_a"
    assert worksheet[0]["career_id"] == "C01"


def test_worksheet_uses_definition_column_when_present(tmp_path):
    rows = [
        mapping_row(source_sheet="Skills", workbook_label="Access Control",
                    okb_skill_id="S001", mapper="auto-exact", status="unverified"),
    ]
    result = run_script(tmp_path, rows, worksheets=True, worksheets_only=True,
                        definitions=True)
    assert result.code == 0
    required = {row["required_skill_id"]: row
                for row in result.worksheet("cand_a") if row["required_skill_id"]}
    assert required["S001"]["required_skill_definition"] == "Access Control definition"


def test_emit_worksheets_then_derive(tmp_path):
    rows = COMPLETE_A + [
        mapping_row(source_sheet="Skills", workbook_label="Unmapped claim",
                    okb_skill_id="", status="unmapped"),
    ]
    refused = run_script(tmp_path, rows, worksheets=True)
    assert refused.code == 1
    assert not refused.gold_path.exists()
    assert (refused.worksheet_dir / "mapping_worksheet_cand_a.csv").exists()

    partial = run_script(tmp_path, rows, worksheets=True, allow_partial=True,
                         out_name="partial.csv")
    assert partial.code == 0
    assert partial.gold_path.exists()
    assert all(row["partial"] == "true" for row in partial.gold_rows)
    assert (partial.worksheet_dir / "mapping_worksheet_cand_a.csv").exists()


def test_worksheets_are_per_candidate(tmp_path):
    result = run_script(tmp_path, COMPLETE_A + COMPLETE_B,
                        subset_rows=SUBSET_TWO, worksheets=True,
                        worksheets_only=True)
    assert result.code == 0
    for candidate_id in ("cand_a", "cand_b"):
        worksheet = result.worksheet(candidate_id)
        assert worksheet
        assert {row["candidate_id"] for row in worksheet} == {candidate_id}
        assert {row["career_id"] for row in worksheet} == (
            {"C01"} if candidate_id == "cand_a" else {"C02"}
        )
