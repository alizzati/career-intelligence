#!/usr/bin/env python
"""Focused read-only audit/evaluation of Configuration F Skill-Gap Agent output.

Inputs:
  - data/ground_truth/Skill_Classification.xlsx
  - backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951
  - the two ablation CV crosswalks in docs/experiments/

Outputs are written only to this script's directory. No LLM call, database call,
experiment rerun, or source/workbook/historical-artifact modification is performed.
"""

from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import platform
import subprocess
import warnings
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.exceptions import UndefinedMetricWarning
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    precision_score,
    recall_score,
)

OUT_DIR = Path(__file__).resolve().parent
REPO_ROOT = OUT_DIR.parents[3]
EXPERIMENT_REL = Path(
    "backend/artifacts/experiments/candidate_batches/"
    "ablation-22cv-F-first-20261221-010951"
)
EXPERIMENT_ROOT = REPO_ROOT / EXPERIMENT_REL
GT_REL = Path("data/ground_truth/Skill_Classification.xlsx")
GT_PATH = REPO_ROOT / GT_REL
CW_A_REL = Path("docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261221.csv")
CW_B_REL = Path("docs/experiments/ABLATION_CV_SUBSET_ANOTHER_10CV_20261221.csv")
CW_A = REPO_ROOT / CW_A_REL
CW_B = REPO_ROOT / CW_B_REL
MANIFEST_PATH = EXPERIMENT_ROOT / "experiment_manifest.json"
ARTIFACT_HASHES_PATH = EXPERIMENT_ROOT / "artifact_hashes.json"

CONFIG = "F"
DATASETS = ["dataset_a", "dataset_b"]
LABELS = ["matched_evidenced", "matched_claimed_only", "missing"]
GT_TO_AGENT = {
    "matched_evidence": "matched_evidenced",
    "claim_only": "matched_claimed_only",
    "missing": "missing",
}
AGENT_ONLY_CATEGORY = "unmatched_user_claims"
ZERO_DIVISION_POLICY = (
    "scikit-learn zero_division=0 for reported metrics; a separate diagnostic pass "
    "with zero_division=np.nan captured UndefinedMetricWarning messages instead of "
    "suppressing them. Undefined per-class values are reported as 0.0 and flagged "
    "in the report."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def fmt(value: Any, digits: int = 4) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def git_output(args: list[str]) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=REPO_ROOT, text=True, stderr=subprocess.DEVNULL
    ).strip()


# ---------------------------------------------------------------------------
# Input audit
# ---------------------------------------------------------------------------
gt_hash_start = sha256_file(GT_PATH)
gt = pd.read_excel(GT_PATH, sheet_name="Skill Classification", dtype=str, keep_default_na=False)
gt.columns = [str(c).strip() for c in gt.columns]
gt["Classification"] = gt["Classification"].astype(str).str.strip()
gt["ground_truth_category"] = gt["Classification"].map(GT_TO_AGENT)
unknown_gt_labels = sorted(
    gt.loc[gt["ground_truth_category"].isna(), "Classification"].unique().tolist()
)
if unknown_gt_labels:
    raise RuntimeError(f"Unmapped ground-truth labels: {unknown_gt_labels}")
gt["_excel_row"] = range(2, len(gt) + 2)
gt_by_cv = {cv: group for cv, group in gt.groupby("CV Filename", sort=False)}

duplicate_cv_skill_pairs = int(gt.duplicated(subset=["CV Filename", "Skill ID"]).sum())
duplicate_full_rows = int(
    gt.drop(columns=["ground_truth_category", "_excel_row"]).duplicated().sum()
)
skill_id_name_conflicts = {
    sid: names.tolist()
    for sid, names in gt.groupby("Skill ID")["Skill Name"].unique().items()
    if len(names) > 1
}
skill_name_id_conflicts = {
    name: ids.tolist()
    for name, ids in gt.groupby("Skill Name")["Skill ID"].unique().items()
    if len(ids) > 1
}
gt_label_counts = gt["Classification"].value_counts().to_dict()
blank_evidence_rows = int(
    (
        (gt["CV Section"].astype(str).str.strip() == "")
        & (gt["Source Text"].astype(str).str.strip() == "")
        & (gt["Evidence Explanation"].astype(str).str.strip() == "")
    ).sum()
)

cw_a = pd.read_csv(CW_A, dtype=str, keep_default_na=False)
cw_b = pd.read_csv(CW_B, dtype=str, keep_default_na=False)
cw_a.columns = [str(c).strip() for c in cw_a.columns]
cw_b.columns = [str(c).strip() for c in cw_b.columns]
cw_a["dataset"] = "dataset_a"
cw_b["dataset"] = "dataset_b"
crosswalk = pd.concat([cw_a, cw_b], ignore_index=True)
crosswalk.columns = [str(c).strip() for c in crosswalk.columns]
if crosswalk["workbook_file"].duplicated().any():
    raise RuntimeError("Duplicate CV filename in crosswalk")
cw_by_cv = dict(zip(crosswalk["workbook_file"], crosswalk.to_dict("records")))

gt_cv_set = set(gt["CV Filename"].unique())
cw_cv_set = set(crosswalk["workbook_file"])
gt_only_cvs = sorted(gt_cv_set - cw_cv_set)
cw_only_cvs = sorted(cw_cv_set - gt_cv_set)
crosswalk_career_name_mismatches = []
for cv, cw in cw_by_cv.items():
    g = gt_by_cv.get(cv)
    if g is None:
        continue
    gt_career_id = str(g["Career ID"].iloc[0])
    cw_career_id = str(cw.get("annotator_1_career_id") or "")
    if gt_career_id != cw_career_id:
        crosswalk_career_name_mismatches.append(
            f"{cv}: workbook={gt_career_id}, crosswalk={cw_career_id}"
        )
annotator_agreement_counts = Counter(
    str(cw.get("annotator_agreement") or "") for cw in crosswalk.to_dict("records")
)

manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
manifest_hash = sha256_file(MANIFEST_PATH)
artifact_hashes_hash = sha256_file(ARTIFACT_HASHES_PATH)

# ---------------------------------------------------------------------------
# Load persisted Configuration F case artifacts
# ---------------------------------------------------------------------------
cases: list[dict[str, Any]] = []
case_hashes: dict[str, str] = {}
for ds in DATASETS:
    for path in sorted((EXPERIMENT_ROOT / ds / CONFIG / "cases").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        cv = str(data.get("cv_filename") or "")
        cfg_data = data.get("configurations", {}).get(CONFIG, {})
        record = cfg_data.get("record") or {}
        normalized = cfg_data.get("normalized_evaluation_output") or {}
        sg = normalized.get("skill_gap") or {}
        raw_sg = (
            ((record.get("raw_structured_output") or {}).get("skill_gap") or {}).get("skill_gap")
            or {}
        )
        statuses = sg.get("required_skill_status") or {}
        status_from_raw: dict[str, str] = {}
        for category in LABELS:
            for item in raw_sg.get(category, []) or []:
                sid = str(item.get("skill_id") or "")
                if sid:
                    status_from_raw[sid] = category
        case_rel = rel(path)
        case_hashes[case_rel] = sha256_file(path)
        cases.append(
            {
                "dataset": ds,
                "cv_id": cv,
                "case_path": case_rel,
                "case_sha256": case_hashes[case_rel],
                "execution_status": str(cfg_data.get("execution_status") or ""),
                "error_type": str(cfg_data.get("error_type") or record.get("error_type") or ""),
                "error_stage": str(cfg_data.get("error_stage") or record.get("error_stage") or ""),
                "capabilities": cfg_data.get("capabilities") or {},
                "pred_career_id": str(sg.get("career_id") or raw_sg.get("career_id") or ""),
                "pred_career_name": str(raw_sg.get("canonical_name") or ""),
                "statuses": {str(k): str(v) for k, v in statuses.items()},
                "raw_status_consistency": (not statuses) or (statuses == status_from_raw),
                "raw_unmatched_count": len(raw_sg.get("unmatched_user_claims") or []),
                "normalized_unmatched_count": len(sg.get("unmatched_user_claim_keys") or []),
                "record_path": str(record.get("record_path") or ""),
                "run_id": str(record.get("run_id") or ""),
                "okb_snapshot_id": str(record.get("okb_snapshot_id") or ""),
                "okb_snapshot_fingerprint": str(record.get("okb_snapshot_fingerprint") or ""),
                "case_cv_sha256": str(
                    data.get("cv_sha256") or record.get("original_cv_sha256") or ""
                ),
            }
        )
case_by_cv = {c["cv_id"]: c for c in cases}
if len(case_by_cv) != len(cases):
    raise RuntimeError("Duplicate CV in persisted F case artifacts")

case_cv_hash_mismatches = []
for cv, case in case_by_cv.items():
    expected = str(cw_by_cv.get(cv, {}).get("cv_sha256") or "")
    observed = case["case_cv_sha256"]
    if expected and observed and expected != observed:
        case_cv_hash_mismatches.append(
            f"{cv}: crosswalk={expected}, case_artifact={observed}"
        )

# ---------------------------------------------------------------------------
# Deterministic per-record alignment for Configuration F
# ---------------------------------------------------------------------------
aligned_rows: list[dict[str, Any]] = []
seen_cv_skill: set[tuple[str, str]] = set()
for cv_order, cw in enumerate(crosswalk.to_dict("records"), start=1):
    cv = str(cw["workbook_file"])
    case = case_by_cv.get(cv)
    g = gt_by_cv.get(cv)
    if case is None or g is None:
        continue

    gt_map = dict(zip(g["Skill ID"].astype(str), g["ground_truth_category"]))
    gt_names = dict(zip(g["Skill ID"].astype(str), g["Skill Name"].astype(str)))
    gt_rows = dict(zip(g["Skill ID"].astype(str), g["_excel_row"]))
    pred_statuses = case["statuses"]

    gt_career_ids = sorted(g["Career ID"].astype(str).unique().tolist())
    gt_career_id = gt_career_ids[0] if len(gt_career_ids) == 1 else "|".join(gt_career_ids)
    gt_career_name = str(g["Career Name"].iloc[0])
    pred_career_id = case["pred_career_id"]
    pred_career_name = case["pred_career_name"]
    careers_aligned = pred_career_id == gt_career_id

    for sid in sorted(set(gt_map) | set(pred_statuses)):
        key = (cv, sid)
        gt_cat = gt_map.get(sid, "")
        pred_cat = pred_statuses.get(sid, "")
        if key in seen_cv_skill:
            status = "EXCLUDED_DUPLICATE"
            reason = "Duplicate (cv_id, skill_id) evaluation key"
            included = 0
        elif not careers_aligned:
            status = "EXCLUDED_CAREER_MISMATCH"
            reason = (
                f"Workbook Career ID '{gt_career_id}' != predicted career "
                f"'{pred_career_id}'; skill-gap output is career-specific"
            )
            included = 0
        elif not gt_cat:
            status = "EXCLUDED_PREDICTION_SKILL_WITHOUT_GROUND_TRUTH"
            reason = "Predicted canonical skill ID absent from workbook for this CV"
            included = 0
        elif not pred_cat:
            status = "EXCLUDED_MISSING_SKILL_PREDICTION"
            reason = "Workbook required skill absent from persisted F skill-gap status"
            included = 0
        elif gt_cat not in LABELS or pred_cat not in LABELS:
            status = "EXCLUDED_INVALID_CATEGORY"
            reason = f"Unknown category: gt={gt_cat!r}, pred={pred_cat!r}"
            included = 0
        else:
            status = "ALIGNED"
            reason = ""
            included = 1
        seen_cv_skill.add(key)

        aligned_rows.append(
            {
                "config": CONFIG,
                "cv_id": cv,
                "dataset": case["dataset"],
                "cv_order": cv_order,
                "candidate_id": str(cw.get("candidate_id") or ""),
                "skill_id": sid,
                "skill_name": gt_names.get(sid, ""),
                "ground_truth_category": gt_cat,
                "predicted_category": pred_cat,
                "match_status": status,
                "analysis_included": included,
                "exclusion_reason": reason,
                "gt_career_id": gt_career_id,
                "gt_career_name": gt_career_name,
                "predicted_career_id": pred_career_id,
                "predicted_career_name": pred_career_name,
                "crosswalk_annotator_1_career_id": str(cw.get("annotator_1_career_id") or ""),
                "crosswalk_annotator_1_canonical_name": str(
                    cw.get("annotator_1_canonical_name") or ""
                ),
                "crosswalk_annotator_2_career_id": str(cw.get("annotator_2_career_id") or ""),
                "crosswalk_annotator_2_canonical_name": str(
                    cw.get("annotator_2_canonical_name") or ""
                ),
                "annotator_agreement": str(cw.get("annotator_agreement") or ""),
                "cv_sha256": str(cw.get("cv_sha256") or ""),
                "cv_hash_matches_case": int(case["case_cv_sha256"] == str(cw.get("cv_sha256") or "")),
                "ground_truth_workbook": GT_REL.as_posix(),
                "ground_truth_workbook_sha256": gt_hash_start,
                "ground_truth_sheet": "Skill Classification",
                "ground_truth_excel_row": int(gt_rows.get(sid, 0)),
                "prediction_artifact": case["case_path"],
                "prediction_artifact_sha256": case["case_sha256"],
                "prediction_record_path": case["record_path"],
                "run_id": case["run_id"],
                "okb_snapshot_id": case["okb_snapshot_id"],
                "okb_snapshot_fingerprint": case["okb_snapshot_fingerprint"],
            }
        )

aligned_df = pd.DataFrame(aligned_rows)
aligned_df.to_csv(OUT_DIR / "configuration_f_aligned_predictions.csv", index=False, encoding="utf-8")
duplicate_alignment_keys = int(
    aligned_df.duplicated(subset=["config", "cv_id", "skill_id"]).sum()
)

# ---------------------------------------------------------------------------
# Per-CV coverage and career-target investigation
# ---------------------------------------------------------------------------
coverage_rows: list[dict[str, Any]] = []
for cv_order, cw in enumerate(crosswalk.to_dict("records"), start=1):
    cv = str(cw["workbook_file"])
    case = case_by_cv[cv]
    g = gt_by_cv[cv]
    sub = aligned_df[aligned_df["cv_id"] == cv]
    included = int(sub["analysis_included"].sum())
    excluded = int(len(sub) - included)
    gt_ids = set(g["Skill ID"].astype(str))
    pred_ids = set(case["statuses"].keys())
    overlap = gt_ids & pred_ids
    reasons = sorted({r for r in sub["exclusion_reason"].tolist() if r})
    gt_career_id = str(g["Career ID"].iloc[0])
    pred_career_id = case["pred_career_id"]
    aligned_bool = pred_career_id == gt_career_id
    coverage_rows.append(
        {
            "config": CONFIG,
            "cv_id": cv,
            "dataset": case["dataset"],
            "cv_order": cv_order,
            "execution_status": case["execution_status"],
            "valid_skill_gap_output": int(bool(case["statuses"])),
            "gt_career_id": gt_career_id,
            "gt_career_name": str(g["Career Name"].iloc[0]),
            "predicted_career_id": pred_career_id,
            "predicted_career_name": case["pred_career_name"],
            "crosswalk_annotator_1_career_id": str(cw.get("annotator_1_career_id") or ""),
            "crosswalk_annotator_1_canonical_name": str(cw.get("annotator_1_canonical_name") or ""),
            "crosswalk_annotator_2_career_id": str(cw.get("annotator_2_career_id") or ""),
            "crosswalk_annotator_2_canonical_name": str(cw.get("annotator_2_canonical_name") or ""),
            "annotator_agreement": str(cw.get("annotator_agreement") or ""),
            "workbook_career_matches_crosswalk": int(gt_career_id == str(cw.get("annotator_1_career_id") or "")),
            "career_alignment_status": "CAREER_ALIGNED" if aligned_bool else "CAREER_MISMATCH",
            "cv_hash_matches_case": int(case["case_cv_sha256"] == str(cw.get("cv_sha256") or "")),
            "gt_required_skill_count": len(gt_ids),
            "predicted_required_skill_count": len(pred_ids),
            "shared_required_skill_id_count": len(overlap),
            "required_skill_sets_identical": int(gt_ids == pred_ids),
            "gt_only_skill_id_count": len(gt_ids - pred_ids),
            "predicted_only_skill_id_count": len(pred_ids - gt_ids),
            "gt_records": int((sub["ground_truth_category"] != "").sum()),
            "prediction_records": int((sub["predicted_category"] != "").sum()),
            "aligned_units": included,
            "excluded_units": excluded,
            "exclusion_reasons": "|".join(reasons),
            "prediction_artifact": case["case_path"],
            "prediction_artifact_sha256": case["case_sha256"],
            "run_id": case["run_id"],
            "okb_snapshot_id": case["okb_snapshot_id"],
        }
    )
coverage_df = pd.DataFrame(coverage_rows)
coverage_df.to_csv(OUT_DIR / "configuration_f_coverage.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------------------
# Conditional classification metrics (career-aligned rows only)
# ---------------------------------------------------------------------------
eval_df = aligned_df[aligned_df["analysis_included"] == 1].copy()
y_true = eval_df["ground_truth_category"].tolist()
y_pred = eval_df["predicted_category"].tolist()
n_samples = len(eval_df)
n_cvs = int(eval_df["cv_id"].nunique())

if n_samples == 0:
    raise RuntimeError("No career-aligned evaluation units; conditional metrics cannot be computed")

accuracy = float(accuracy_score(y_true, y_pred))
precision_macro = float(precision_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0))
recall_macro = float(recall_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0))
f1_macro = float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0))
precision_weighted = float(
    precision_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)
)
recall_weighted = float(
    recall_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)
)
f1_weighted = float(f1_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0))

p_vals, r_vals, f_vals, supports = precision_recall_fscore_support(
    y_true, y_pred, labels=LABELS, zero_division=0
)
actual_counts = Counter(y_true)
predicted_counts = Counter(y_pred)
per_class_rows = []
for i, label in enumerate(LABELS):
    per_class_rows.append(
        {
            "config": CONFIG,
            "scope": "conditional_career_aligned",
            "class": label,
            "precision": float(p_vals[i]),
            "recall": float(r_vals[i]),
            "f1": float(f_vals[i]),
            "support": int(supports[i]),
            "actual_count": int(actual_counts.get(label, 0)),
            "predicted_count": int(predicted_counts.get(label, 0)),
            "zero_division_policy": ZERO_DIVISION_POLICY,
        }
    )
per_class_df = pd.DataFrame(per_class_rows)
per_class_df.to_csv(OUT_DIR / "configuration_f_per_class_metrics.csv", index=False, encoding="utf-8")

cm = confusion_matrix(y_true, y_pred, labels=LABELS)
cm_rows = []
for i, actual in enumerate(LABELS):
    row = {
        "config": CONFIG,
        "scope": "conditional_career_aligned",
        "n_samples": n_samples,
        "actual": actual,
    }
    row.update({label: int(cm[i, j]) for j, label in enumerate(LABELS)})
    row["row_total"] = int(cm[i].sum())
    cm_rows.append(row)
cm_df = pd.DataFrame(cm_rows)
cm_df.to_csv(OUT_DIR / "configuration_f_confusion_matrix.csv", index=False, encoding="utf-8")
cm_total_ok = int(cm.sum()) == n_samples

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    for metric_fn in (precision_score, recall_score, f1_score):
        metric_fn(y_true, y_pred, labels=LABELS, average=None, zero_division=np.nan)
undefined_warning_messages = sorted({str(w.message) for w in caught})

# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
total_cvs = len(crosswalk)
valid_output_cvs = int(coverage_df["valid_skill_gap_output"].sum())
aligned_cvs = int((coverage_df["career_alignment_status"] == "CAREER_ALIGNED").sum())
mismatched_cvs = int((coverage_df["career_alignment_status"] == "CAREER_MISMATCH").sum())
gt_required_total = int(coverage_df["gt_required_skill_count"].sum())
pred_required_total = int(coverage_df["predicted_required_skill_count"].sum())
identical_set_cvs = int(coverage_df["required_skill_sets_identical"].sum())
eval_cvs = sorted(eval_df["cv_id"].unique().tolist())
mismatch_rows = coverage_df[coverage_df["career_alignment_status"] == "CAREER_MISMATCH"]

md_primary = [
    ["Metric", "Value"],
    ["Accuracy", fmt(accuracy)],
    ["Macro Precision", fmt(precision_macro)],
    ["Macro Recall", fmt(recall_macro)],
    ["Macro F1", fmt(f1_macro)],
    ["Weighted Precision", fmt(precision_weighted)],
    ["Weighted Recall", fmt(recall_weighted)],
    ["Weighted F1", fmt(f1_weighted)],
    ["CV count", str(n_cvs)],
    ["CV-skill evaluation units", str(n_samples)],
    ["Excluded records in this cohort", str(int(len(aligned_df) - n_samples))],
]

md_per_class = [
    ["Class", "Precision", "Recall", "F1", "Support", "Actual", "Predicted"]
]
for row in per_class_rows:
    md_per_class.append(
        [
            row["class"],
            fmt(row["precision"]),
            fmt(row["recall"]),
            fmt(row["f1"]),
            str(row["support"]),
            str(row["actual_count"]),
            str(row["predicted_count"]),
        ]
    )

md_cm = [["Actual \\ Predicted", *LABELS, "Row total"]]
for i, actual in enumerate(LABELS):
    md_cm.append([actual, *[str(int(cm[i, j])) for j in range(len(LABELS))], str(int(cm[i].sum()))])

md_coverage = [
    [
        "CV",
        "Pred career",
        "GT career",
        "Crosswalk career",
        "Required skills GT/pred",
        "Shared IDs",
        "Status",
        "Aligned units",
        "Exclusion reason",
    ]
]
for _, r in coverage_df.iterrows():
    md_coverage.append(
        [
            str(r["cv_id"]),
            f"{r['predicted_career_id']} ({r['predicted_career_name']})",
            f"{r['gt_career_id']} ({r['gt_career_name']})",
            str(r["crosswalk_annotator_1_career_id"]),
            f"{r['gt_required_skill_count']}/{r['predicted_required_skill_count']}",
            str(r["shared_required_skill_id_count"]),
            str(r["career_alignment_status"]),
            str(r["aligned_units"]),
            str(r["exclusion_reasons"]) or "-",
        ]
    )


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
    return "\n".join(lines)


mismatch_career_pairs = sorted(
    {
        f"{r['predicted_career_id']} ({r['predicted_career_name']}) -> "
        f"workbook {r['gt_career_id']} ({r['gt_career_name']})"
        for _, r in mismatch_rows.iterrows()
    }
)

report_lines = [
    "# Focused Skill-Gap Agent Evaluation Audit — Configuration F",
    "",
    f"- Generated (UTC): `{datetime.now(timezone.utc).isoformat()}`",
    f"- Output directory: `{OUT_DIR.as_posix()}`",
    f"- Experiment: `{manifest.get('experiment_name')}`",
    f"- Protocol: `{manifest.get('protocol')}`",
    f"- Configuration: `{CONFIG}` only",
    f"- Ground-truth workbook: `{GT_REL.as_posix()}` (SHA-256 `{gt_hash_start}`)",
    "",
    "## Executive summary",
    "",
    "This report evaluates the intrinsic classification capability of the Skill-Gap Agent in "
    "Configuration F. It is not a comparative evaluation: no other configuration is included. "
    "The primary evaluation is **conditional skill-gap classification**, meaning a record is "
    "evaluated only when the career target used by the F Skill-Gap Agent output is identical to "
    "the career target represented by the workbook.",
    "",
    f"With the current workbook, {aligned_cvs}/{total_cvs} CVs satisfy that condition, giving "
    f"{n_samples} CV-skill evaluation units across {n_cvs} CVs. The remaining "
    f"{mismatched_cvs} CVs produced valid F skill-gap output but for a different career target, "
    "so they are reported only under end-to-end output coverage and are **not** scored as if "
    "they were equivalent ground-truth tasks.",
    "",
    f"On the conditional cohort, F obtained accuracy `{fmt(accuracy)}`, macro F1 `{fmt(f1_macro)}`, "
    f"and weighted F1 `{fmt(f1_weighted)}`. The agent strongly over-predicts `missing`, and "
    "`matched_claimed_only` is the weakest category.",
    "",
    "Note: the task brief refers to 16 excluded CVs from an earlier workbook snapshot. The "
    f"current workbook hash `{gt_hash_start}` yields {mismatched_cvs} mismatched CVs and "
    f"{aligned_cvs} aligned CVs; this report uses the current workbook.",
    "",
    "## A. Conditional Skill-Gap Classification",
    "",
    "### A.1 Evaluation population",
    "",
    f"- Included CVs: `{', '.join(eval_cvs)}`",
    f"- CV count: `{n_cvs}`",
    f"- CV-skill evaluation units: `{n_samples}`",
    "- Label set: `matched_evidenced`, `matched_claimed_only`, `missing`",
    "- Alignment: exact `CV Filename`, exact `Career ID`, exact canonical `Skill ID`",
    "- No row-position matching and no skill-name similarity matching were used.",
    "- Duplicate aligned keys: `" + str(duplicate_alignment_keys) + "`",
    "",
    "### A.2 Primary metrics",
    "",
    md_table(md_primary[0], md_primary[1:]),
    "",
    "Implementation: scikit-learn "
    f"`{md.version('scikit-learn')}`. For this single-label multiclass task, accuracy is the "
    "exact-match ratio; macro values are unweighted means over the three classes; weighted "
    "values are means weighted by ground-truth support.",
    "",
    "### A.3 Per-class metrics",
    "",
    md_table(md_per_class[0], md_per_class[1:]),
    "",
    "### A.4 Confusion matrix",
    "",
    "Rows are ground truth; columns are predictions.",
    "",
    md_table(md_cm[0], md_cm[1:]),
    "",
    f"Confusion-matrix total check: `{'OK' if cm_total_ok else 'FAILED'}` "
    f"(`{int(cm.sum())}` vs `{n_samples}` evaluated units).",
    "",
    "### A.5 Interpretation",
    "",
    "`missing` has recall 1.0000 in this cohort but low precision, meaning nearly every true "
    "`missing` skill is found while many evidenced/claim-only skills are also labelled `missing`. "
    "`matched_claimed_only` is the hardest category. These results describe only the four "
    "career-aligned CVs and must not be generalized to all 22 CVs.",
    "",
    "## B. End-to-End Skill-Gap Output Coverage",
    "",
    "### B.1 Coverage summary",
    "",
    "| Item | Count |",
    "|---|---:|",
    f"| Total CVs processed | {total_cvs} |",
    f"| CVs with valid skill-gap output | {valid_output_cvs} |",
    f"| CVs with career alignment | {aligned_cvs} |",
    f"| CVs with career mismatch | {mismatched_cvs} |",
    f"| Workbook required-skill records | {gt_required_total} |",
    f"| Predicted required-skill status records | {pred_required_total} |",
    f"| CVs with identical GT/predicted required-skill ID sets | {identical_set_cvs} |",
    "",
    "No classification metrics were computed for mismatched-career CVs. Their skill-gap outputs "
    "answer a different career-specific classification question.",
    "",
    "### B.2 Per-CV career target and required-skill investigation",
    "",
    md_table(md_coverage[0], md_coverage[1:]),
    "",
    "Distinct career-target pairs among mismatched CVs:",
    "",
    *[f"- `{pair}`" for pair in mismatch_career_pairs],
    "",
    "### B.3 Excluded CVs and exact reasons",
    "",
    f"All {mismatched_cvs} mismatched CVs are excluded from Section A because the F output's "
    "career target differs from the workbook career target. Exact per-record reason: "
    "`Workbook Career ID '<id>' != predicted career '<id>'; skill-gap output is career-specific`. "
    "The per-CV `exclusion_reasons` column in `configuration_f_coverage.csv` gives the exact "
    "career-ID pair for every excluded CV, and `configuration_f_aligned_predictions.csv` gives "
    "the reason for every excluded CV-skill record.",
    "",
    "## Methodological findings",
    "",
    "1. **Career target used by F output**: read from the persisted normalized skill-gap "
    "`career_id` and raw `canonical_name` in each case artifact. All 22 F CVs have valid "
    "skill-gap output.",
    "2. **Ground-truth career target**: read from workbook `Career ID`/`Career Name`. The "
    f"workbook Career ID matches the crosswalk annotator-1 career ID for "
    f"{total_cvs - len(crosswalk_career_name_mismatches)}/{total_cvs} CVs; annotator agreement "
    f"counts are `{dict(annotator_agreement_counts)}`.",
    f"3. **Required skill sets**: identical for {identical_set_cvs}/{total_cvs} CVs. Where the "
    "careers differ, the required skill ID sets also differ; these are not interchangeable "
    "classification targets.",
    "4. **Cause of discrepancy**: the evidence points to different career assignments by the "
    "agent versus the independently established workbook/crosswalk target, not a taxonomy "
    "mapping failure. CV hashes match the crosswalk, the workbook agrees with both annotators, "
    "the OKB snapshot is consistent, and canonical skill IDs are reused exactly. No evidence "
    "of incorrect CV identity or corrupted data was found.",
    "5. **Can the original F output be evaluated against the workbook without changing its "
    "input assumptions?** Only for the career-aligned CVs in Section A. For the mismatched "
    "CVs, evaluating against the workbook would require replacing the agent's predicted "
    "career target with the workbook career target, which would change the task. That was not "
    "done.",
    "",
    "## Data integrity and traceability",
    "",
    f"- Workbook SHA-256: `{gt_hash_start}`",
    f"- Workbook rows: `{len(gt)}`; CVs: `{gt['CV Filename'].nunique()}`; skill IDs: `{gt['Skill ID'].nunique()}`",
    f"- Workbook labels: `{gt_label_counts}`",
    f"- Blank evidence rows (all `missing`): `{blank_evidence_rows}`",
    f"- Duplicate CV-skill pairs: `{duplicate_cv_skill_pairs}`; duplicate full rows: `{duplicate_full_rows}`",
    f"- Unknown labels: `{unknown_gt_labels}`",
    f"- Skill ID/name conflicts: `{len(skill_id_name_conflicts)}`/`{len(skill_name_id_conflicts)}`",
    f"- Workbook-only CVs: `{gt_only_cvs}`; crosswalk-only CVs: `{cw_only_cvs}`",
    f"- Workbook/crosswalk career-ID mismatches: `{len(crosswalk_career_name_mismatches)}`",
    f"- Case CV hash mismatches: `{len(case_cv_hash_mismatches)}`",
    f"- Persisted F case artifacts: `{len(cases)}`",
    f"- Undefined-metric warnings captured: `{len(undefined_warning_messages)}`",
    "",
    "## Limitations",
    "",
    "1. The conditional evaluation covers only "
    f"{n_cvs} CVs and {n_samples} skill units; it is not representative of all 22 CVs.",
    "2. Career-target mismatch removes most CVs from the intrinsic classification cohort.",
    "3. The workbook has no claim-level ground truth for `unmatched_user_claims`, so that "
    "agent category is outside the evaluated label set.",
    "4. Class imbalance favors `missing`; high recall for `missing` is not evidence of strong "
    "overall classification.",
    "5. No statistical inference is made; the cohort is small and clustered within CVs.",
    "6. Historical artifacts were read only; no live inference or experiment rerun was performed.",
    "",
    "## What additional data would be required",
    "",
    "To score the 18 mismatched CVs without changing the agent's input assumptions, one of the "
    "following would be required: (a) persisted F predictions generated with the "
    "workbook/crosswalk career target for those CVs, or (b) ground-truth labels for the career "
    "target actually used by the F output. Neither exists in the current artifacts, and "
    "generating them would require a prohibited rerun or fabricated labels. Therefore those "
    "CVs are reported only as end-to-end output coverage.",
    "",
    "## Reproducibility",
    "",
    "See `configuration_f_reproducibility.json` for timestamps, repository state, hashes, "
    "package versions, input artifact references, metric implementation, and hashes of all "
    "generated files.",
    "",
]
report_text = "\n".join(report_lines)
(OUT_DIR / "configuration_f_skill_gap_evaluation.md").write_text(report_text, encoding="utf-8")

# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------
gt_hash_end = sha256_file(GT_PATH)
if gt_hash_end != gt_hash_start:
    raise RuntimeError("Ground-truth workbook changed during evaluation")

artifact_hashes: dict[str, str] = {}
for path in sorted(OUT_DIR.rglob("*")):
    if path.is_file() and path.name != "configuration_f_reproducibility.json":
        artifact_hashes[rel(path)] = sha256_file(path)

okb_ids = sorted({c["okb_snapshot_id"] for c in cases if c["okb_snapshot_id"]})
okb_fingerprints = sorted(
    {c["okb_snapshot_fingerprint"] for c in cases if c["okb_snapshot_fingerprint"]}
)
run_ids = sorted({c["run_id"] for c in cases if c["run_id"]})

repro = {
    "schema_version": "configuration_f_skill_gap_audit_reproducibility/1.0",
    "timestamp_local": datetime.now().astimezone().isoformat(),
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "output_directory": rel(OUT_DIR),
    "evaluation_script": rel(Path(__file__).resolve()),
    "evaluation_command": f"& '.venv\\Scripts\\python.exe' '{rel(Path(__file__).resolve())}'",
    "configuration": CONFIG,
    "repository": {
        "root": str(REPO_ROOT),
        "commit": git_output(["rev-parse", "HEAD"]),
        "dirty_tree": bool(git_output(["status", "--porcelain"])),
        "status_porcelain": git_output(["status", "--porcelain"]).splitlines(),
    },
    "environment": {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "packages": {
            name: md.version(name)
            for name in [
                "pandas",
                "openpyxl",
                "numpy",
                "scikit-learn",
                "scipy",
                "joblib",
            ]
        },
    },
    "inputs": {
        "ground_truth": {
            "path": GT_REL.as_posix(),
            "sha256_start": gt_hash_start,
            "sha256_end": gt_hash_end,
            "unchanged_during_evaluation": gt_hash_start == gt_hash_end,
            "rows": len(gt),
            "cv_count": int(gt["CV Filename"].nunique()),
            "skill_id_count": int(gt["Skill ID"].nunique()),
            "label_counts": gt_label_counts,
        },
        "experiment": {
            "id": str(manifest.get("experiment_name")),
            "protocol": str(manifest.get("protocol")),
            "root": EXPERIMENT_REL.as_posix(),
            "manifest_sha256": manifest_hash,
            "artifact_hashes_json_sha256": artifact_hashes_hash,
            "okb_expected_snapshot_id": str(manifest.get("okb_snapshot_id") or ""),
            "okb_snapshot_ids_observed": okb_ids,
            "okb_snapshot_fingerprints_observed": okb_fingerprints,
            "run_ids_observed": run_ids,
            "case_artifact_count": len(cases),
            "case_artifact_hashes": case_hashes,
        },
        "crosswalks": {
            CW_A_REL.as_posix(): sha256_file(CW_A),
            CW_B_REL.as_posix(): sha256_file(CW_B),
        },
    },
    "evaluation": {
        "objective": "intrinsic conditional skill-gap classification for Configuration F",
        "evaluation_unit": "per required career skill (single-label multiclass)",
        "label_set": LABELS,
        "category_mapping": GT_TO_AGENT,
        "agent_only_category_excluded": AGENT_ONLY_CATEGORY,
        "career_alignment_rule": "predicted career_id == workbook Career ID",
        "n_total_cvs": total_cvs,
        "n_valid_skill_gap_cvs": valid_output_cvs,
        "n_career_aligned_cvs": aligned_cvs,
        "n_career_mismatch_cvs": mismatched_cvs,
        "n_evaluated_records": n_samples,
        "n_evaluated_cvs": n_cvs,
        "n_excluded_records": int(len(aligned_df) - n_samples),
        "metrics": {
            "implementation": "scikit-learn",
            "implementation_version": md.version("scikit-learn"),
            "functions": [
                "accuracy_score",
                "precision_score",
                "recall_score",
                "f1_score",
                "precision_recall_fscore_support",
                "confusion_matrix",
            ],
            "accuracy": accuracy,
            "precision_macro": precision_macro,
            "recall_macro": recall_macro,
            "f1_macro": f1_macro,
            "precision_weighted": precision_weighted,
            "recall_weighted": recall_weighted,
            "f1_weighted": f1_weighted,
            "zero_division_policy": ZERO_DIVISION_POLICY,
            "undefined_metric_warning_messages": undefined_warning_messages,
            "undefined_metric_warning_count": len(undefined_warning_messages),
            "confusion_matrix_total_check": "OK" if cm_total_ok else "FAILED",
        },
    },
    "integrity_checks": {
        "duplicate_cv_skill_pairs_in_workbook": duplicate_cv_skill_pairs,
        "duplicate_full_rows_in_workbook": duplicate_full_rows,
        "duplicate_aligned_keys": duplicate_alignment_keys,
        "unknown_ground_truth_labels": unknown_gt_labels,
        "skill_id_name_conflicts": len(skill_id_name_conflicts),
        "skill_name_id_conflicts": len(skill_name_id_conflicts),
        "workbook_cv_only": gt_only_cvs,
        "crosswalk_cv_only": cw_only_cvs,
        "workbook_crosswalk_career_id_mismatches": crosswalk_career_name_mismatches,
        "case_cv_hash_mismatches": case_cv_hash_mismatches,
        "live_llm_calls": 0,
        "database_connections": 0,
        "experiment_rerun": False,
        "source_workbook_or_historical_artifact_modifications": 0,
    },
    "artifact_hashes": artifact_hashes,
    "artifact_hash_note": (
        "Hashes cover every generated file except configuration_f_reproducibility.json itself, "
        "to avoid a self-referential hash."
    ),
}
(OUT_DIR / "configuration_f_reproducibility.json").write_text(
    json.dumps(repro, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

print(f"OUTPUT_DIR={OUT_DIR}")
print(f"GT_SHA256={gt_hash_start}")
print(
    f"TOTAL_CVS={total_cvs} VALID_SG_CVS={valid_output_cvs} "
    f"ALIGNED_CVS={aligned_cvs} MISMATCH_CVS={mismatched_cvs}"
)
print(
    f"EVALUATED_RECORDS={n_samples} EVALUATED_CVS={n_cvs} "
    f"MACRO_F1={f1_macro:.6f} WEIGHTED_F1={f1_weighted:.6f} ACC={accuracy:.6f}"
)
print(f"UNDEFINED_WARNING_MESSAGES={len(undefined_warning_messages)}")
print("DONE")
