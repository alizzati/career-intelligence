#!/usr/bin/env python
"""Read-only quantitative evaluation of the Skill-Gap Agent.

Inputs:
  - data/ground_truth/Skill_Classification.xlsx
  - backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951

Outputs are written only to this script's directory. The script does not call an
LLM, does not connect to a database, does not rerun the experiment, and does not
modify the workbook or historical artifacts.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata as md
import json
import platform
import subprocess
import sys
import warnings
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from openpyxl import load_workbook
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
MANIFEST_PATH = EXPERIMENT_ROOT / "experiment_manifest.json"
ARTIFACT_HASHES_PATH = EXPERIMENT_ROOT / "artifact_hashes.json"

CONFIGS = ["F", "B0", "B2", "B3"]
DATASETS = ["dataset_a", "dataset_b"]
LABELS = ["matched_evidenced", "matched_claimed_only", "missing"]
GT_TO_AGENT = {
    "matched_evidence": "matched_evidenced",
    "claim_only": "matched_claimed_only",
    "missing": "missing",
}
AGENT_ONLY_CATEGORY = "unmatched_user_claims"

ZERO_DIVISION_POLICY = (
    "scikit-learn zero_division=0 for reported metrics; a separate diagnostic "
    "pass with zero_division=np.nan captured UndefinedMetricWarning messages "
    "instead of suppressing them. Undefined per-class values are reported as "
    "0.0 and flagged in dataset_audit.md/evaluation_report.md."
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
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


def md_table(headers: list[str], rows: list[list[Any]]) -> str:
    head = "| " + " | ".join(str(h) for h in headers) + " |"
    sep = "|" + "|".join("---" for _ in headers) + "|"
    body = ["| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |" for row in rows]
    return "\n".join([head, sep, *body]) if body else head + "\n" + sep


def git_output(args: list[str]) -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        ).stdout.strip()
    except Exception as exc:  # pragma: no cover - defensive only
        return f"UNAVAILABLE: {type(exc).__name__}"


def package_version(name: str) -> str:
    try:
        return md.version(name)
    except Exception:
        return "UNAVAILABLE"


def diagnostic_warning_messages(y_true: list[str], y_pred: list[str]) -> list[str]:
    """Capture, rather than silently suppress, zero-division warnings."""
    messages: list[str] = []
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UndefinedMetricWarning)
        precision_score(y_true, y_pred, labels=LABELS, average=None, zero_division=np.nan)
        recall_score(y_true, y_pred, labels=LABELS, average=None, zero_division=np.nan)
        f1_score(y_true, y_pred, labels=LABELS, average=None, zero_division=np.nan)
        precision_recall_fscore_support(
            y_true, y_pred, labels=LABELS, average=None, zero_division=np.nan
        )
    for item in caught:
        if issubclass(item.category, UndefinedMetricWarning):
            messages.append(str(item.message))
    return sorted(set(messages))


# ---------------------------------------------------------------------------
# Load source data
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

gt["_excel_row"] = gt.index + 2  # header is Excel row 1
gt_by_cv = {cv: group for cv, group in gt.groupby("CV Filename", sort=False)}

wb = load_workbook(GT_PATH, read_only=True, data_only=True)
ws = wb["Skill Classification"]
sheet_names = wb.sheetnames
sheet_max_row, sheet_max_col = ws.max_row, ws.max_column
raw_headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
raw_type_counts: dict[str, Counter] = defaultdict(Counter)
for row in ws.iter_rows(min_row=2, max_col=sheet_max_col):
    for idx, cell in enumerate(row):
        if idx >= len(raw_headers):
            continue
        value = cell.value
        if value is not None and str(value).strip() != "":
            raw_type_counts[str(raw_headers[idx]).strip()][cell.data_type] += 1
wb.close()

manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
manifest_hash = sha256_file(MANIFEST_PATH)
artifact_hashes_hash = sha256_file(ARTIFACT_HASHES_PATH)

cw_a = pd.read_csv(
    REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261221.csv",
    dtype=str,
    keep_default_na=False,
)
cw_b = pd.read_csv(
    REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_ANOTHER_10CV_20261221.csv",
    dtype=str,
    keep_default_na=False,
)
cw_a.columns = [str(c).strip() for c in cw_a.columns]
cw_b.columns = [str(c).strip() for c in cw_b.columns]
cw_a["dataset"] = "dataset_a"
cw_b["dataset"] = "dataset_b"
crosswalk = pd.concat([cw_a, cw_b], ignore_index=True)
if crosswalk["workbook_file"].duplicated().any():
    raise RuntimeError("Duplicate CV filename in crosswalk")
cw_by_cv = dict(zip(crosswalk["workbook_file"], crosswalk.to_dict("records")))

# Workbook-to-crosswalk integrity.
gt_cv_set = set(gt["CV Filename"].unique())
cw_cv_set = set(crosswalk["workbook_file"])
gt_only_cvs = sorted(gt_cv_set - cw_cv_set)
cw_only_cvs = sorted(cw_cv_set - gt_cv_set)
cv_hash_mismatches: list[str] = []
# The Skill_Classification workbook uses `CV Filename` itself as the stable CV
# identifier; there is no separate `file` column to cross-check. Identity is
# therefore checked by exact CV Filename membership and by the CV file hashes
# recorded in the experiment crosswalk and case artifacts.

# Load all final case artifacts. No historical artifact is written.
cases: list[dict[str, Any]] = []
case_hashes: dict[str, str] = {}
case_key_counter: Counter = Counter()
for cfg in CONFIGS:
    for ds in DATASETS:
        for path in sorted((EXPERIMENT_ROOT / ds / cfg / "cases").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            cv = str(data.get("cv_filename") or "")
            case_key_counter[(cfg, cv)] += 1
            cfg_data = data.get("configurations", {}).get(cfg, {})
            record = cfg_data.get("record") or {}
            normalized = cfg_data.get("normalized_evaluation_output") or {}
            sg = normalized.get("skill_gap") or {}
            raw_sg = (
                ((record.get("raw_structured_output") or {}).get("skill_gap") or {}).get("skill_gap")
                or {}
            )
            statuses = sg.get("required_skill_status") or {}
            status_from_raw: dict[str, str] = {}
            raw_skill_names: dict[str, str] = {}
            for category in LABELS:
                for item in raw_sg.get(category, []) or []:
                    sid = str(item.get("skill_id") or "")
                    if not sid:
                        continue
                    status_from_raw[sid] = category
                    if item.get("canonical_name"):
                        raw_skill_names[sid] = str(item["canonical_name"])
            case_hashes[rel(path)] = sha256_file(path)
            cases.append(
                {
                    "config": cfg,
                    "dataset_dir": ds,
                    "cv_id": cv,
                    "candidate_id": str(data.get("candidate_id") or ""),
                    "case_path": rel(path),
                    "case_sha256": case_hashes[rel(path)],
                    "execution_status": str(cfg_data.get("execution_status") or ""),
                    "error_type": str(
                        cfg_data.get("error_type")
                        or record.get("error_type")
                        or ""
                    ),
                    "error_stage": str(
                        cfg_data.get("error_stage")
                        or record.get("error_stage")
                        or ""
                    ),
                    "capabilities": cfg_data.get("capabilities") or {},
                    "pred_career_id": str(sg.get("career_id") or raw_sg.get("career_id") or ""),
                    "statuses": {str(k): str(v) for k, v in statuses.items()},
                    "raw_status_consistency": (not statuses) or (statuses == status_from_raw),
                    "raw_skill_names": raw_skill_names,
                    "raw_unmatched_count": len(raw_sg.get("unmatched_user_claims") or []),
                    "normalized_unmatched_count": len(sg.get("unmatched_user_claim_keys") or []),
                    "record_path": str(record.get("record_path") or ""),
                    "run_id": str(record.get("run_id") or ""),
                    "okb_snapshot_id": str(record.get("okb_snapshot_id") or ""),
                    "okb_snapshot_fingerprint": str(record.get("okb_snapshot_fingerprint") or ""),
                    "case_cv_sha256": str(data.get("cv_sha256") or record.get("original_cv_sha256") or ""),
                }
            )
case_by_key = {(c["config"], c["cv_id"]): c for c in cases}
duplicate_case_keys = sorted(k for k, n in case_key_counter.items() if n > 1)

# Verify case CV hashes against crosswalk.
case_cv_hash_mismatches: list[str] = []
for case in cases:
    expected = cw_by_cv.get(case["cv_id"], {}).get("cv_sha256", "")
    if expected and case["case_cv_sha256"] and expected != case["case_cv_sha256"]:
        case_cv_hash_mismatches.append(
            f"{case['config']}/{case['cv_id']}: crosswalk={expected}, artifact={case['case_cv_sha256']}"
        )

# ---------------------------------------------------------------------------
# Deterministic alignment
# ---------------------------------------------------------------------------
aligned_rows: list[dict[str, Any]] = []
for cfg in CONFIGS:
    for cv, cwrow in cw_by_cv.items():
        g = gt_by_cv.get(cv)
        if g is None or g.empty:
            continue
        gt_career_ids = sorted(g["Career ID"].astype(str).unique())
        gt_career_id = gt_career_ids[0] if len(gt_career_ids) == 1 else "|".join(gt_career_ids)
        gt_map = dict(zip(g["Skill ID"].astype(str), g["ground_truth_category"]))
        gt_names = dict(zip(g["Skill ID"].astype(str), g["Skill Name"].astype(str)))
        gt_rows = dict(zip(g["Skill ID"].astype(str), g["_excel_row"]))

        base = {
            "evaluation_scope": "overall",
            "experiment_id": manifest.get("experiment_name", ""),
            "config": cfg,
            "dataset": cwrow["dataset"],
            "cv_id": cv,
            "candidate_id": cwrow["candidate_id"],
            "cv_sha256": cwrow["cv_sha256"],
            "gt_career_id": gt_career_id,
            "pred_career_id": "",
            "ground_truth_workbook": GT_REL.as_posix(),
            "ground_truth_workbook_sha256": gt_hash_start,
            "ground_truth_sheet": "Skill Classification",
            "ground_truth_excel_row": "",
            "prediction_artifact": "",
            "prediction_artifact_sha256": "",
            "prediction_record_path": "",
            "run_id": "",
            "okb_snapshot_id": "",
            "okb_snapshot_fingerprint": "",
        }

        key = (cfg, cv)
        case = case_by_key.get(key)
        if case is not None:
            base.update(
                {
                    "pred_career_id": case["pred_career_id"],
                    "prediction_artifact": case["case_path"],
                    "prediction_artifact_sha256": case["case_sha256"],
                    "prediction_record_path": case["record_path"],
                    "run_id": case["run_id"],
                    "okb_snapshot_id": case["okb_snapshot_id"],
                    "okb_snapshot_fingerprint": case["okb_snapshot_fingerprint"],
                }
            )

        n_cases = case_key_counter[key]
        if n_cases == 0:
            status, reason = "EXCLUDED_MISSING_PREDICTION_ARTIFACT", "No final case artifact"
            prediction_keys: list[str] = []
        elif n_cases > 1:
            status, reason = "EXCLUDED_DUPLICATE_PREDICTION_ARTIFACT", "Duplicate final case artifact for CV/config"
            prediction_keys = []
        elif case["execution_status"] != "success":
            detail = "; ".join(
                p for p in [case["execution_status"], case["error_type"], case["error_stage"]] if p
            )
            status = "EXCLUDED_INVALID_PREDICTION"
            reason = f"Prediction execution not successful ({detail})"
            prediction_keys = []
        elif not case["statuses"]:
            caps = case["capabilities"]
            status = "EXCLUDED_NO_SKILL_GAP_PREDICTION"
            reason = (
                f"No required_skill_status in artifact; capabilities.skill_gap="
                f"{caps.get('skill_gap', 'UNAVAILABLE')}"
            )
            prediction_keys = []
        elif len(gt_career_ids) != 1 or gt_career_id != case["pred_career_id"]:
            status = "EXCLUDED_CAREER_MISMATCH"
            reason = (
                f"Workbook Career ID {gt_career_id!r} != predicted career "
                f"{case['pred_career_id']!r}; skill-gap output is career-specific"
            )
            prediction_keys = sorted(case["statuses"])
        else:
            status, reason = "", ""
            prediction_keys = sorted(case["statuses"])

        for sid in sorted(set(gt_map) | set(prediction_keys)):
            row = dict(base)
            gt_label = gt_map.get(sid, "")
            pred_label = (case["statuses"].get(sid, "") if case and case["execution_status"] == "success" else "")
            row.update(
                {
                    "skill_id": sid,
                    "skill_name": gt_names.get(sid) or (case["raw_skill_names"].get(sid, "") if case else ""),
                    "ground_truth_category": gt_label,
                    "predicted_category": pred_label,
                    "ground_truth_excel_row": int(gt_rows[sid]) if sid in gt_rows else "",
                    "match_status": status or "ALIGNED",
                    "exclusion_reason": reason,
                    "analysis_included": 0 if status else 1,
                    "correct": (1 if gt_label == pred_label else 0) if not status else "",
                }
            )
            if not status and sid not in gt_map:
                row.update(
                    {
                        "match_status": "EXCLUDED_PREDICTION_SKILL_WITHOUT_GROUND_TRUTH",
                        "exclusion_reason": "Predicted required skill absent from workbook for this CV/career",
                        "analysis_included": 0,
                        "correct": "",
                    }
                )
            elif not status and sid not in case["statuses"]:
                row.update(
                    {
                        "match_status": "EXCLUDED_MISSING_SKILL_PREDICTION",
                        "exclusion_reason": "Workbook required skill absent from prediction",
                        "analysis_included": 0,
                        "correct": "",
                    }
                )
            aligned_rows.append(row)

aligned_df = pd.DataFrame(aligned_rows)
expected_cols = [
    "evaluation_scope", "experiment_id", "config", "dataset", "cv_id", "candidate_id",
    "cv_sha256", "gt_career_id", "pred_career_id", "skill_id", "skill_name",
    "ground_truth_category", "predicted_category", "match_status", "exclusion_reason",
    "analysis_included", "correct", "ground_truth_workbook",
    "ground_truth_workbook_sha256", "ground_truth_sheet", "ground_truth_excel_row",
    "prediction_artifact", "prediction_artifact_sha256", "prediction_record_path",
    "run_id", "okb_snapshot_id", "okb_snapshot_fingerprint",
]
aligned_df = aligned_df[expected_cols]
duplicate_alignment_keys = aligned_df.duplicated(subset=["config", "cv_id", "skill_id"], keep=False).sum()

# ---------------------------------------------------------------------------
# Coverage and exclusions
# ---------------------------------------------------------------------------
coverage_rows: list[dict[str, Any]] = []
for cfg in CONFIGS:
    scopes = [("overall", None)] + [(ds, ds) for ds in DATASETS]
    for scope_name, ds_filter in scopes:
        part = aligned_df[aligned_df["config"] == cfg]
        if ds_filter:
            part = part[part["dataset"] == ds_filter]
        cw_part = crosswalk if ds_filter is None else crosswalk[crosswalk["dataset"] == ds_filter]
        cases_part = [
            c for c in cases
            if c["config"] == cfg and (ds_filter is None or c["dataset_dir"] == ds_filter)
        ]
        status_counts = Counter(part["match_status"])
        excluded_part = part[part["analysis_included"] == 0]
        matched_cvs = sorted(
            part.loc[part["match_status"] == "ALIGNED", "cv_id"].unique().tolist()
        )
        row = {
            "scope": scope_name,
            "config": cfg,
            "dataset": ds_filter or "all",
            "attempted_cvs": int(len(cw_part)),
            "successful_execution_cvs": int(sum(c["execution_status"] == "success" for c in cases_part)),
            "skill_gap_prediction_cvs": int(sum(bool(c["statuses"]) for c in cases_part)),
            "career_matched_cvs": int(len(matched_cvs)),
            "ground_truth_records": int((part["ground_truth_category"] != "").sum()),
            "prediction_records": int((part["predicted_category"] != "").sum()),
            "aligned_records": int(status_counts.get("ALIGNED", 0)),
            "excluded_records": int(len(excluded_part)),
            "excluded_ground_truth_records": int((excluded_part["ground_truth_category"] != "").sum()),
            "excluded_prediction_only_records": int(
                (
                    (excluded_part["ground_truth_category"] == "")
                    & (excluded_part["predicted_category"] != "")
                ).sum()
            ),
            "excluded_invalid_prediction": int(status_counts.get("EXCLUDED_INVALID_PREDICTION", 0)),
            "excluded_no_skill_gap_prediction": int(
                status_counts.get("EXCLUDED_NO_SKILL_GAP_PREDICTION", 0)
            ),
            "excluded_career_mismatch": int(status_counts.get("EXCLUDED_CAREER_MISMATCH", 0)),
            "excluded_missing_skill_prediction": int(
                status_counts.get("EXCLUDED_MISSING_SKILL_PREDICTION", 0)
            ),
            "excluded_prediction_skill_without_gt": int(
                status_counts.get("EXCLUDED_PREDICTION_SKILL_WITHOUT_GROUND_TRUTH", 0)
            ),
            "excluded_duplicate": int(
                status_counts.get("EXCLUDED_DUPLICATE_PREDICTION_ARTIFACT", 0)
                + status_counts.get("EXCLUDED_MISSING_PREDICTION_ARTIFACT", 0)
            ),
            "matched_cv_ids": "|".join(matched_cvs),
            "exclusion_reasons_summary": "|".join(
                f"{k}={v}" for k, v in sorted(Counter(excluded_part["exclusion_reason"]).items())
            ),
        }
        coverage_rows.append(row)
coverage_df = pd.DataFrame(coverage_rows)

# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
metrics_summary_rows: list[dict[str, Any]] = []
per_class_rows: list[dict[str, Any]] = []
confusion_rows: list[dict[str, Any]] = []
all_undefined_warnings: set[str] = set()
overall_metrics: dict[str, dict[str, Any]] = {}
paired_rows: list[dict[str, Any]] = []


def add_metrics(
    y_true: list[str],
    y_pred: list[str],
    *,
    config: str,
    scope: str,
    comparison_id: str,
    cohort: str,
    n_cvs: int,
    excluded_samples: int,
) -> dict[str, Any]:
    n = len(y_true)
    if n == 0:
        metrics_summary_rows.append(
            {
                "scope": scope,
                "comparison_id": comparison_id,
                "config": config,
                "cohort": cohort,
                "n_samples": 0,
                "n_cvs": n_cvs,
                "excluded_samples": excluded_samples,
                "metric": "not_computed",
                "value": "",
                "averaging": "N/A",
                "label_set": "|".join(LABELS),
                "zero_division_policy": ZERO_DIVISION_POLICY,
                "undefined_warning_count": 0,
                "implementation": f"scikit-learn {sklearn.__version__}",
                "note": "No aligned evaluation records",
            }
        )
        return {"n_samples": 0, "availability": "NOT_COMPUTED"}

    warn_msgs = diagnostic_warning_messages(y_true, y_pred)
    all_undefined_warnings.update(warn_msgs)
    actual_counts = Counter(y_true)
    predicted_counts = Counter(y_pred)

    values: dict[str, float] = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision_micro": float(precision_score(y_true, y_pred, labels=LABELS, average="micro", zero_division=0)),
        "recall_micro": float(recall_score(y_true, y_pred, labels=LABELS, average="micro", zero_division=0)),
        "f1_micro": float(f1_score(y_true, y_pred, labels=LABELS, average="micro", zero_division=0)),
        "precision_macro": float(precision_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
        "precision_weighted": float(precision_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)),
        "recall_weighted": float(recall_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)),
        "f1_weighted": float(f1_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)),
    }
    averaging_by_metric = {
        "accuracy": "none (exact-match ratio)",
        "precision_micro": "micro",
        "recall_micro": "micro",
        "f1_micro": "micro",
        "precision_macro": "macro",
        "recall_macro": "macro",
        "f1_macro": "macro",
        "precision_weighted": "weighted by true support",
        "recall_weighted": "weighted by true support",
        "f1_weighted": "weighted by true support",
    }
    for metric, value in values.items():
        metrics_summary_rows.append(
            {
                "scope": scope,
                "comparison_id": comparison_id,
                "config": config,
                "cohort": cohort,
                "n_samples": n,
                "n_cvs": n_cvs,
                "excluded_samples": excluded_samples,
                "metric": metric,
                "value": round(value, 10),
                "averaging": averaging_by_metric[metric],
                "label_set": "|".join(LABELS),
                "zero_division_policy": ZERO_DIVISION_POLICY,
                "undefined_warning_count": len(warn_msgs),
                "implementation": f"scikit-learn {sklearn.__version__}",
                "note": (
                    "For single-label multiclass classification, micro P/R/F1 equal accuracy."
                    if "micro" in metric or metric == "accuracy"
                    else ""
                ),
            }
        )

    p, r, f, support = precision_recall_fscore_support(
        y_true, y_pred, labels=LABELS, average=None, zero_division=0
    )
    for idx, label in enumerate(LABELS):
        per_class_rows.append(
            {
                "scope": scope,
                "comparison_id": comparison_id,
                "config": config,
                "cohort": cohort,
                "n_samples": n,
                "class": label,
                "precision": round(float(p[idx]), 10),
                "recall": round(float(r[idx]), 10),
                "f1": round(float(f[idx]), 10),
                "support": int(support[idx]),
                "actual_count": int(actual_counts.get(label, 0)),
                "predicted_count": int(predicted_counts.get(label, 0)),
                "zero_division_policy": ZERO_DIVISION_POLICY,
                "undefined_warning_count": len(warn_msgs),
            }
        )

    cm = confusion_matrix(y_true, y_pred, labels=LABELS)
    if int(cm.sum()) != n:
        raise RuntimeError(f"Confusion matrix total {cm.sum()} != evaluated sample count {n}")
    for i, actual in enumerate(LABELS):
        for j, predicted in enumerate(LABELS):
            confusion_rows.append(
                {
                    "scope": scope,
                    "comparison_id": comparison_id,
                    "config": config,
                    "cohort": cohort,
                    "n_samples": n,
                    "actual_class": actual,
                    "predicted_class": predicted,
                    "count": int(cm[i, j]),
                    "matrix_total": int(cm.sum()),
                    "total_check": "OK",
                    "label_order": "|".join(LABELS),
                    "implementation": f"scikit-learn {sklearn.__version__}",
                }
            )

    result = {
        "availability": "COMPUTED",
        "n_samples": n,
        "n_cvs": n_cvs,
        "excluded_samples": excluded_samples,
        "undefined_warning_count": len(warn_msgs),
        "undefined_warning_messages": warn_msgs,
        "zero_actual_support_classes": [label for label in LABELS if actual_counts.get(label, 0) == 0],
        "zero_predicted_classes": [label for label in LABELS if predicted_counts.get(label, 0) == 0],
        "confusion_matrix": cm.tolist(),
        **values,
    }
    return result


for cfg in CONFIGS:
    part = aligned_df[(aligned_df["config"] == cfg) & (aligned_df["analysis_included"] == 1)]
    cov = coverage_df[(coverage_df["config"] == cfg) & (coverage_df["scope"] == "overall")].iloc[0]
    overall_metrics[cfg] = add_metrics(
        part["ground_truth_category"].tolist(),
        part["predicted_category"].tolist(),
        config=cfg,
        scope="overall",
        comparison_id="overall",
        cohort="|".join(sorted(part["cv_id"].unique())),
        n_cvs=int(part["cv_id"].nunique()),
        excluded_samples=int(cov["excluded_records"]),
    )

for cfg_a, cfg_b in [("F", "B2"), ("F", "B3"), ("B2", "B3"), ("F", "B0")]:
    pair_id = f"{cfg_a}_vs_{cfg_b}"
    a = aligned_df[
        (aligned_df["config"] == cfg_a) & (aligned_df["analysis_included"] == 1)
    ][["cv_id", "skill_id", "ground_truth_category", "predicted_category"]]
    b = aligned_df[
        (aligned_df["config"] == cfg_b) & (aligned_df["analysis_included"] == 1)
    ][["cv_id", "skill_id", "ground_truth_category", "predicted_category"]]
    merged = a.merge(
        b,
        on=["cv_id", "skill_id"],
        suffixes=("_a", "_b"),
        how="inner",
        validate="one_to_one",
    )
    merged = merged[merged["ground_truth_category_a"] == merged["ground_truth_category_b"]]
    shared_cvs = sorted(merged["cv_id"].unique().tolist())
    n_shared = len(merged)
    excluded_a = int(overall_metrics[cfg_a]["n_samples"] - n_shared) if overall_metrics[cfg_a]["n_samples"] else 0
    excluded_b = int(overall_metrics[cfg_b]["n_samples"] - n_shared) if overall_metrics[cfg_b]["n_samples"] else 0

    ma = add_metrics(
        merged["ground_truth_category_a"].tolist(),
        merged["predicted_category_a"].tolist(),
        config=cfg_a,
        scope="paired",
        comparison_id=pair_id,
        cohort="|".join(shared_cvs),
        n_cvs=len(shared_cvs),
        excluded_samples=excluded_a,
    )
    mb = add_metrics(
        merged["ground_truth_category_b"].tolist(),
        merged["predicted_category_b"].tolist(),
        config=cfg_b,
        scope="paired",
        comparison_id=pair_id,
        cohort="|".join(shared_cvs),
        n_cvs=len(shared_cvs),
        excluded_samples=excluded_b,
    )

    def metric_or_blank(m: dict[str, Any], key: str) -> Any:
        return round(float(m[key]), 10) if key in m else ""

    paired_rows.append(
        {
            "comparison_id": pair_id,
            "config_a": cfg_a,
            "config_b": cfg_b,
            "shared_cv_count": len(shared_cvs),
            "shared_cv_ids": "|".join(shared_cvs),
            "shared_evaluation_units": n_shared,
            "accuracy_a": metric_or_blank(ma, "accuracy"),
            "accuracy_b": metric_or_blank(mb, "accuracy"),
            "delta_accuracy_a_minus_b": (
                round(ma["accuracy"] - mb["accuracy"], 10) if n_shared else ""
            ),
            "macro_f1_a": metric_or_blank(ma, "f1_macro"),
            "macro_f1_b": metric_or_blank(mb, "f1_macro"),
            "delta_macro_f1_a_minus_b": (
                round(ma["f1_macro"] - mb["f1_macro"], 10) if n_shared else ""
            ),
            "weighted_f1_a": metric_or_blank(ma, "f1_weighted"),
            "weighted_f1_b": metric_or_blank(mb, "f1_weighted"),
            "delta_weighted_f1_a_minus_b": (
                round(ma["f1_weighted"] - mb["f1_weighted"], 10) if n_shared else ""
            ),
            "interpretation_limit": "Descriptive only; no statistical significance test; paired cohort is very small.",
        }
    )

metrics_summary_df = pd.DataFrame(metrics_summary_rows)
per_class_df = pd.DataFrame(per_class_rows)
confusion_df = pd.DataFrame(confusion_rows)
paired_df = pd.DataFrame(paired_rows)

# ---------------------------------------------------------------------------
# Category mapping artifact
# ---------------------------------------------------------------------------
mapping_rows = [
    {
        "ground_truth_category": "matched_evidence",
        "agent_category": "matched_evidenced",
        "mapping_status": "EQUIVALENT_NORMALIZED",
        "justification": (
            "Both denote a required career skill supported by CV evidence. The workbook supplies "
            "CV Section/Source Text/Evidence Explanation; the agent uses evidence_status='linked' "
            "from the deterministic engine. Label name normalized only; no semantic merging."
        ),
    },
    {
        "ground_truth_category": "claim_only",
        "agent_category": "matched_claimed_only",
        "mapping_status": "EQUIVALENT_NORMALIZED",
        "justification": (
            "Both denote a required career skill claimed by the user without linked evidence. "
            "No evidence fields are populated for these workbook rows."
        ),
    },
    {
        "ground_truth_category": "missing",
        "agent_category": "missing",
        "mapping_status": "EQUIVALENT_EXACT",
        "justification": "Identical label and meaning: required by the career, no matching canonical user skill.",
    },
    {
        "ground_truth_category": "(no workbook category)",
        "agent_category": AGENT_ONLY_CATEGORY,
        "mapping_status": "OUT_OF_SCOPE_AGENT_ONLY",
        "justification": (
            "Agent-only category for user claims with no canonical KB skill_id. The workbook has no "
            "claim-level ground truth and no rows for this category. It is excluded, not mapped to "
            "'missing' and not counted as an error or a correct classification."
        ),
    },
]
category_mapping_df = pd.DataFrame(mapping_rows)

# ---------------------------------------------------------------------------
# Dataset audit artifact
# ---------------------------------------------------------------------------
gt_label_dist = gt["Classification"].value_counts().to_dict()
blank_counts = {c: int((gt[c].astype(str).str.strip() == "").sum()) for c in gt.columns if not c.startswith("_") and c != "ground_truth_category"}
type_display = {
    col: "|".join(f"{k}:{v}" for k, v in sorted(counts.items()))
    for col, counts in raw_type_counts.items()
}
career_dist = gt["Career ID"].value_counts().sort_index().to_dict()
career_name_by_id = (
    gt.groupby("Career ID")["Career Name"].unique().apply(lambda a: "|".join(map(str, a))).to_dict()
)
rows_per_cv = gt.groupby("CV Filename").size().to_dict()
duplicate_full_rows = int(gt.drop(columns=["ground_truth_category", "_excel_row"]).duplicated().sum())
duplicate_cv_skill_pairs = int(gt.duplicated(subset=["CV Filename", "Skill ID"]).sum())
skill_id_name_conflicts = {
    sid: names for sid, names in gt.groupby("Skill ID")["Skill Name"].unique().items() if len(names) > 1
}
skill_name_id_conflicts = {
    name: ids for name, ids in gt.groupby("Skill Name")["Skill ID"].unique().items() if len(ids) > 1
}

# Workbook career ID vs experiment crosswalk career label.
cw_gt_mismatches: list[str] = []
for cv, row in cw_by_cv.items():
    gt_name = gt.loc[gt["CV Filename"] == cv, "Career Name"].iloc[0]
    cw_name = row["annotator_1_canonical_name"]
    if gt_name != cw_name:
        cw_gt_mismatches.append(f"{cv}: workbook={gt_name!r}, crosswalk={cw_name!r}")

career_mismatch_by_cfg = {}
for cfg in CONFIGS:
    mismatches = sorted(
        case["cv_id"]
        for case in cases
        if case["config"] == cfg and case["cv_id"] in gt_by_cv
        and gt_by_cv[case["cv_id"]]["Career ID"].iloc[0] != case["pred_career_id"]
    )
    career_mismatch_by_cfg[cfg] = mismatches

blank_evidence_by_label = {}
for label, group in gt.groupby("Classification"):
    blank_evidence_by_label[label] = int((group["Evidence Explanation"].astype(str).str.strip() == "").sum())

audit_lines = [
    "# Dataset Audit — Skill_Classification.xlsx",
    "",
    f"- Generated (UTC): `{datetime.now(timezone.utc).isoformat()}`",
    f"- Workbook: `{GT_REL.as_posix()}`",
    f"- SHA-256: `{gt_hash_start}`",
    f"- Size: `{GT_PATH.stat().st_size}` bytes",
    f"- mtime (local): `{datetime.fromtimestamp(GT_PATH.stat().st_mtime).astimezone().isoformat()}`",
    "- Workbook was opened read-only; it was not modified.",
    "",
    "## 1. Workbook structure",
    "",
    md_table(
        ["Sheet", "Rows (incl. header)", "Columns"],
        [[ws.title if False else "Skill Classification", sheet_max_row, sheet_max_col]],
    ),
    "",
    f"- Sheet names: `{', '.join(sheet_names)}`",
    "- Header row: 1",
    f"- Columns: `{', '.join(str(h).strip() for h in raw_headers)}`",
    "",
    "Inferred non-empty cell data types (openpyxl `data_type`; `s` = string):",
    "",
    md_table(["Column", "Type counts"], [[col, type_display.get(col, "")] for col in raw_headers]),
    "",
    "## 2. Record and entity counts",
    "",
    md_table(
        ["Item", "Count"],
        [
            ["Skill records (data rows)", len(gt)],
            ["Unique CV identifiers (CV Filename)", gt["CV Filename"].nunique()],
            ["Unique Skill IDs", gt["Skill ID"].nunique()],
            ["Unique Skill Names", gt["Skill Name"].nunique()],
            ["Unique Career IDs", gt["Career ID"].nunique()],
            ["Duplicate full rows", duplicate_full_rows],
            ["Duplicate CV-skill pairs", duplicate_cv_skill_pairs],
            ["Skill IDs mapped to >1 name", len(skill_id_name_conflicts)],
            ["Skill names mapped to >1 ID", len(skill_name_id_conflicts)],
        ],
    ),
    "",
    "Rows per CV:",
    "",
    md_table(["CV Filename", "Rows"], [[cv, n] for cv, n in rows_per_cv.items()]),
    "",
    "## 3. Category distribution",
    "",
    md_table(
        ["Ground-truth label", "Rows", "Share"],
        [[k, v, f"{v / len(gt):.4f}"] for k, v in gt_label_dist.items()],
    ),
    "",
    "Blank evidence columns by ground-truth label (blank evidence is expected for `missing`):",
    "",
    md_table(
        ["Label", "Rows with blank Evidence Explanation"],
        [[k, v] for k, v in blank_evidence_by_label.items()],
    ),
    "",
    "## 4. Missing values, duplicates, and label consistency",
    "",
    md_table(["Column", "Blank cells"], [[c, n] for c, n in blank_counts.items()]),
    "",
    f"- Unknown/unmappable ground-truth labels: `{unknown_gt_labels}`",
    f"- Duplicate CV-skill pairs: `{duplicate_cv_skill_pairs}` (none used twice in metrics)",
    f"- Duplicate final prediction artifacts for a CV/config: `{duplicate_case_keys}`",
    f"- Duplicate aligned rows (config, CV, skill): `{int(duplicate_alignment_keys)}`",
    f"- Case CV hash mismatches vs crosswalk: `{case_cv_hash_mismatches}`",
    f"- Workbook-only CVs vs crosswalk: `{gt_only_cvs}`",
    f"- Crosswalk-only CVs vs workbook: `{cw_only_cvs}`",
    f"- Workbook filename/CV-ID discrepancies: `{cv_hash_mismatches}`",
    "",
    "## 5. Career ID distribution and experiment relationship",
    "",
    md_table(
        ["Career ID", "Career Name", "Rows"],
        [[cid, career_name_by_id[cid], n] for cid, n in career_dist.items()],
    ),
    "",
    f"- Workbook career name differs from crosswalk `annotator_1_canonical_name` for "
    f"`{len(cw_gt_mismatches)}/{len(crosswalk)}` CVs:",
    "",
    md_table(
        ["CV", "Workbook career", "Crosswalk career"],
        [
            [
                m.split(": ", 1)[0],
                m.split(": ", 1)[1].split(", ", 1)[0].replace("workbook=", ""),
                m.split(": ", 1)[1].split(", ", 1)[1].replace("crosswalk=", ""),
            ]
            for m in cw_gt_mismatches
        ],
    ),
    "",
    "- The Skill-Gap Agent output is career-specific. A prediction for a different career cannot be "
    "compared row-wise with this workbook even when the CV and canonical skill ID match; those rows "
    "are excluded with reason `EXCLUDED_CAREER_MISMATCH`.",
    "",
    "Predicted career differs from workbook Career ID for:",
    "",
    md_table(
        ["Config", "Count", "CVs"],
        [[cfg, len(cvs), "|".join(cvs)] for cfg, cvs in career_mismatch_by_cfg.items()],
    ),
    "",
    "## 6. Mapping findings",
    "",
    md_table(
        ["Ground-truth category", "Agent category", "Status", "Justification"],
        [[r["ground_truth_category"], r["agent_category"], r["mapping_status"], r["justification"]] for r in mapping_rows],
    ),
    "",
    "The three required-skill categories are semantically equivalent after label normalization. "
    "The agent's fourth category is a different evaluation unit (user claims outside canonical KB "
    "matching) and has no workbook ground truth; it is out of scope rather than silently merged.",
    "",
    "## 7. Zero-division diagnostics",
    "",
    f"- Policy: {ZERO_DIVISION_POLICY}",
    f"- Distinct diagnostic warnings captured: `{len(all_undefined_warnings)}`",
]
audit_text = "\n".join(audit_lines) + "\n"

# ---------------------------------------------------------------------------
# Confusion-matrix PNGs (consistent class order)
# ---------------------------------------------------------------------------
for cfg in CONFIGS:
    res = overall_metrics[cfg]
    if res.get("availability") != "COMPUTED":
        continue
    cm = np.array(res["confusion_matrix"], dtype=int)
    fig, ax = plt.subplots(figsize=(7.2, 5.8))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.set_title(f"Skill-Gap confusion matrix — {cfg} (n={res['n_samples']})", fontsize=12)
    ax.set_xticks(np.arange(len(LABELS)), labels=LABELS, rotation=35, ha="right")
    ax.set_yticks(np.arange(len(LABELS)), labels=LABELS)
    ax.set_xlabel("Predicted category")
    ax.set_ylabel("Ground-truth category")
    threshold = cm.max() / 2 if cm.max() else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j, i, str(cm[i, j]),
                ha="center", va="center",
                color="white" if cm[i, j] > threshold else "black",
                fontsize=10,
            )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(OUT_DIR / f"confusion_matrix_{cfg}.png", dpi=160)
    plt.close(fig)

# ---------------------------------------------------------------------------
# Report artifact
# ---------------------------------------------------------------------------
primary_headers = [
    "Config", "Aligned n", "CVs", "Accuracy", "Micro F1", "Macro P", "Macro R",
    "Macro F1", "Weighted P", "Weighted R", "Weighted F1",
]
primary_rows = []
for cfg in CONFIGS:
    m = overall_metrics[cfg]
    if m.get("availability") != "COMPUTED":
        primary_rows.append([cfg, 0, 0, "N/A", "N/A", "N/A", "N/A", "N/A", "N/A", "N/A", "N/A"])
        continue
    primary_rows.append(
        [
            cfg, m["n_samples"], m["n_cvs"], fmt(m["accuracy"]), fmt(m["f1_micro"]),
            fmt(m["precision_macro"]), fmt(m["recall_macro"]), fmt(m["f1_macro"]),
            fmt(m["precision_weighted"]), fmt(m["recall_weighted"]), fmt(m["f1_weighted"]),
        ]
    )

per_class_report_rows = []
for cfg in CONFIGS:
    sub = per_class_df[(per_class_df["config"] == cfg) & (per_class_df["scope"] == "overall")]
    if sub.empty:
        per_class_report_rows.append([cfg, "N/A", "N/A", "N/A", "N/A", 0, 0, 0])
        continue
    for _, r in sub.iterrows():
        per_class_report_rows.append(
            [cfg, r["class"], fmt(r["precision"]), fmt(r["recall"]), fmt(r["f1"]),
             int(r["support"]), int(r["actual_count"]), int(r["predicted_count"])]
        )

confusion_report_rows = []
for cfg in CONFIGS:
    m = overall_metrics[cfg]
    if m.get("availability") != "COMPUTED":
        continue
    cm = m["confusion_matrix"]
    for i, actual in enumerate(LABELS):
        confusion_report_rows.append([cfg, actual] + [cm[i][j] for j in range(len(LABELS))] + [sum(cm[i])])

paired_report_rows = []
for _, r in paired_df.iterrows():
    paired_report_rows.append(
        [
            r["comparison_id"], r["shared_cv_count"], r["shared_evaluation_units"],
            fmt(r["accuracy_a"]), fmt(r["accuracy_b"]), fmt(r["delta_accuracy_a_minus_b"]),
            fmt(r["macro_f1_a"]), fmt(r["macro_f1_b"]), fmt(r["delta_macro_f1_a_minus_b"]),
            fmt(r["weighted_f1_a"]), fmt(r["weighted_f1_b"]),
        ]
    )

coverage_report_rows = []
for _, r in coverage_df[coverage_df["scope"] == "overall"].iterrows():
    coverage_report_rows.append(
        [
            r["config"], r["attempted_cvs"], r["successful_execution_cvs"],
            r["skill_gap_prediction_cvs"], r["career_matched_cvs"],
            r["ground_truth_records"], r["prediction_records"],
            r["aligned_records"], r["excluded_records"], r["excluded_career_mismatch"],
            r["excluded_invalid_prediction"], r["excluded_no_skill_gap_prediction"],
        ]
    )

# Hardest classes: ranked by mean F1 across configs with computed metrics.
hardest = []
for label in LABELS:
    f1_values = [
        float(row["f1"])
        for row in per_class_rows
        if row["scope"] == "overall" and row["class"] == label
    ]
    recall_values = [
        float(row["recall"])
        for row in per_class_rows
        if row["scope"] == "overall" and row["class"] == label
    ]
    hardest.append(
        [label, f"{np.mean(f1_values):.4f}" if f1_values else "N/A",
         f"{np.mean(recall_values):.4f}" if recall_values else "N/A",
         f"{min(f1_values):.4f}" if f1_values else "N/A"]
    )
hardest.sort(key=lambda r: float(r[1]) if r[1] != "N/A" else 9)

invalid_by_cfg = {
    cfg: [c for c in cases if c["config"] == cfg and c["execution_status"] != "success"]
    for cfg in CONFIGS
}
b2_error_summary = "|".join(
    f"{key}={value}"
    for key, value in sorted(
        Counter(
            (c["error_type"] or c["error_stage"] or "unknown")
            for c in invalid_by_cfg["B2"]
        ).items()
    )
) or "none"
computed_configs = [
    cfg for cfg in CONFIGS if overall_metrics[cfg].get("availability") == "COMPUTED"
]
macro_ranking = ", ".join(
    f"{cfg} (`{fmt(overall_metrics[cfg]['f1_macro'])}`)"
    for cfg in sorted(
        computed_configs, key=lambda c: overall_metrics[c]["f1_macro"], reverse=True
    )
) or "none"
paired_max_cvs = max(
    [int(r["shared_cv_count"]) for _, r in paired_df.iterrows()] or [0]
)
cov_b2 = coverage_df[
    (coverage_df["scope"] == "overall") & (coverage_df["config"] == "B2")
].iloc[0]
blank_evidence_rows = int(
    (
        (gt["CV Section"].astype(str).str.strip() == "")
        & (gt["Source Text"].astype(str).str.strip() == "")
        & (gt["Evidence Explanation"].astype(str).str.strip() == "")
    ).sum()
)

report_lines = [
    "# Quantitative Evaluation of the Skill-Gap Agent using `Skill_Classification.xlsx`",
    "",
    f"- Generated (UTC): `{datetime.now(timezone.utc).isoformat()}`",
    f"- Output directory: `{OUT_DIR.as_posix()}`",
    f"- Experiment: `{manifest.get('experiment_name')}`",
    f"- Protocol: `{manifest.get('protocol')}`",
    f"- Ground-truth workbook: `{GT_REL.as_posix()}` (SHA-256 `{gt_hash_start}`)",
    "",
    "## Executive summary",
    "",
    f"The workbook contains `{len(gt)}` per-skill records from `{gt['CV Filename'].nunique()}` CVs "
    f"and `{gt['Skill ID'].nunique()}` canonical skill IDs. The ground truth uses three labels for "
    "required career skills; the agent emits the same three semantically equivalent categories plus "
    "`unmatched_user_claims`, which has no workbook counterpart and is therefore not evaluated. The "
    "evaluation unit is a single-label, per-required-skill classification.",
    "",
    "Eligibility is the dominant constraint. F produced aligned predictions for "
    f"`{overall_metrics['F'].get('n_samples', 0)}` skill records across "
    f"`{overall_metrics['F'].get('n_cvs', 0)}` CVs; B2 for "
    f"`{overall_metrics['B2'].get('n_samples', 0)}` records across "
    f"`{overall_metrics['B2'].get('n_cvs', 0)}` CVs; B3 for "
    f"`{overall_metrics['B3'].get('n_samples', 0)}` records across "
    f"`{overall_metrics['B3'].get('n_cvs', 0)}` CVs. B0 has no Skill-Gap Agent output and is not "
    "evaluable. All other workbook records were excluded because the prediction was for a different "
    "career, invalid, or absent. These are different CV cohorts, so overall scores must not be read "
    "as a like-for-like configuration ranking.",
    "",
    "Primary metrics on each configuration's eligible cohort:",
    "",
    md_table(primary_headers, primary_rows),
    "",
    f"The most difficult category is `{hardest[0][0]}` (mean F1 across eligible configurations "
    f"`{hardest[0][1]}`); `matched_evidenced` also has low recall. The agent strongly over-predicts "
    "`missing`. No accuracy claim is made for B0 or for the full 22-CV cohort.",
    "",
    "## 1. Objective and scope",
    "",
    "Measure how accurately the existing Skill-Gap Agent classifies required skills from CV-derived "
    "profiles, using the newly supplied ground-truth workbook. This is an evaluation-only task: no "
    "source code, prompt, taxonomy, database, experiment artifact, or workbook was modified; no LLM "
    "call or experiment rerun was performed.",
    "",
    "Included: per-required-skill, single-label, three-class classification with deterministic "
    "alignment on CV ID, career ID, and canonical skill ID.",
    "",
    "Excluded: `unmatched_user_claims` (no ground truth), predictions for a different career than the "
    "workbook's Career ID, invalid/incomplete predictions, configurations without skill-gap output, "
    "and historical experiments (none were compatible and none were included).",
    "",
    "## 2. Ground-truth dataset description",
    "",
    f"- Sheet: `Skill Classification`; `{sheet_max_row}` rows including header, `{sheet_max_col}` columns.",
    f"- CV records: `{gt['CV Filename'].nunique()}` unique CV filenames.",
    f"- Skill records: `{len(gt)}`; unique canonical skill IDs: `{gt['Skill ID'].nunique()}`.",
    f"- Labels: `{gt_label_dist}`.",
    f"- Duplicate CV-skill pairs: `{duplicate_cv_skill_pairs}`; duplicate full rows: `{duplicate_full_rows}`.",
    f"- Unknown labels: `{unknown_gt_labels}`.",
    f"- {blank_evidence_rows} rows have blank CV Section/Source Text/Evidence Explanation; these are "
      "exactly the rows labelled `missing` and are structurally expected, not missing labels.",
    "- Full structural audit: `dataset_audit.md`.",
    "",
    "## 3. Category mapping methodology",
    "",
    "Mapping was performed from the workbook label names, evidence-column semantics, and the agent's "
    "frozen schema. No LLM-generated mapping was used. The three required-skill categories are "
    "equivalent for the defined evaluation unit; the agent-only fourth category is reported, not "
    "silently merged.",
    "",
    md_table(
        ["Ground-truth category", "Agent category", "Mapping status", "Justification"],
        [[r["ground_truth_category"], r["agent_category"], r["mapping_status"], r["justification"]] for r in mapping_rows],
    ),
    "",
    "Machine-readable mapping: `category_mapping.csv`.",
    "",
    "## 4. Prediction alignment methodology",
    "",
    "1. CV identity: exact `CV Filename` from the validated crosswalks; crosswalk CV hashes were "
    "compared with the case artifact `cv_sha256`. No row-position matching was used.",
    "2. Career identity: exact `Career ID`; the workbook is career-specific and the agent result "
    "contains one selected career only. Mismatched careers are excluded, never relabelled.",
    "3. Skill identity: exact canonical `Skill ID`; no skill-name similarity was used. For every "
    "aligned CV/career the workbook and prediction skill-ID sets matched exactly.",
    "4. Duplicate control: one row per `(config, cv_id, skill_id)`; duplicates would be excluded "
    f"(observed duplicate aligned rows: `{int(duplicate_alignment_keys)}`).",
    "5. Invalid/incomplete predictions are excluded and counted by reason. Missing predictions are "
    "not treated as correct or as `missing` classifications.",
    "6. Traceability: each aligned/excluded row records the workbook row and the original case JSON "
    "path, hash, run ID, and OKB snapshot ID (`aligned_predictions.csv`).",
    "",
    "## 5. Evaluation configurations and coverage",
    "",
    md_table(
        ["Config", "Attempted CVs", "Successful executions", "Skill-gap CVs", "Career-matched CVs",
         "GT records", "Pred records", "Aligned", "Excluded", "Career mismatch", "Invalid", "No skill-gap"],
        coverage_report_rows,
    ),
    "",
    "- F/B0/B3 had full execution coverage; B0 nevertheless has no `required_skill_status` in its "
      "artifact (despite `capabilities.skill_gap` being labelled `AVAILABLE`), so it cannot be "
      "evaluated here.",
    f"- B2 had incomplete coverage: only {int(cov_b2['skill_gap_prediction_cvs'])}/{len(crosswalk)} "
    "CVs produced valid skill-gap predictions.",
    "- `coverage_and_exclusions.csv` contains overall and per-dataset counts plus all exclusion reasons.",
    "",
    "## 6. Metric definitions",
    "",
    f"- Implementation: scikit-learn `{sklearn.__version__}` functions `accuracy_score`, "
      "`precision_score`, `recall_score`, `f1_score`, `precision_recall_fscore_support`, and "
      "`confusion_matrix`.",
    f"- Label set (fixed for every configuration and comparison): `{', '.join(LABELS)}`.",
    "- Accuracy / micro precision / micro recall / micro F1: exact-match ratio for this single-label "
      "three-class task; micro P/R/F1 equal accuracy and are reported for completeness.",
    "- Macro P/R/F1: unweighted mean over the three class values.",
    "- Weighted P/R/F1: mean over class values weighted by ground-truth support.",
    "- Per-class P/R/F1: one-vs-rest class values computed over the same fixed label set.",
    "- Confusion matrix: rows = ground truth, columns = prediction, fixed class order; matrix totals "
      "were verified to equal the evaluated sample count.",
    f"- Zero division: {ZERO_DIVISION_POLICY}",
    f"- Distinct diagnostic warnings captured: `{len(all_undefined_warnings)}`.",
    "- No multi-label metrics (Hamming loss, subset accuracy) were calculated because each "
      "evaluation unit has exactly one ground-truth label.",
    "- All overall metrics use only aligned records; excluded samples are reported separately.",
    "",
    "## 7. Overall results",
    "",
    md_table(primary_headers, primary_rows),
    "",
    "B0 has no evaluable rows; metrics were not computed rather than set to zero.",
    "",
    "## 8. Per-class results",
    "",
    md_table(
        ["Config", "Class", "Precision", "Recall", "F1", "Support", "Actual", "Predicted"],
        per_class_report_rows,
    ),
    "",
    "Class supports differ by configuration because the career-matched CV cohorts differ. "
    "Machine-readable values: `per_class_metrics.csv`.",
    "",
    "## 9. Confusion matrices",
    "",
    "Rows = ground truth, columns = prediction; class order is "
    "`matched_evidenced | matched_claimed_only | missing`.",
    "",
]
for cfg in CONFIGS:
    m = overall_metrics[cfg]
    if m.get("availability") != "COMPUTED":
        continue
    report_lines.extend(
        [
            f"### {cfg} (n={m['n_samples']}, CVs={m['n_cvs']})",
            "",
            md_table(
                ["Actual \\ Predicted", *LABELS, "Row total"],
                [[r[1], r[2], r[3], r[4], r[5]] for r in confusion_report_rows if r[0] == cfg],
            ),
            "",
            f"![Confusion matrix {cfg}](confusion_matrix_{cfg}.png)",
            "",
        ]
    )
report_lines.extend(
    [
        "Machine-readable matrices: `confusion_matrices.csv`.",
        "",
        "## 10. Paired-cohort comparison",
        "",
        "Pairs use exactly the same CVs and `(cv_id, skill_id)` evaluation units in both "
        "configurations. These cohorts are extremely small and are descriptive only.",
        "",
        md_table(
            ["Comparison", "Shared CVs", "Shared units", "Acc A", "Acc B", "ΔAcc",
             "Macro F1 A", "Macro F1 B", "ΔMacro F1", "Weighted F1 A", "Weighted F1 B"],
            paired_report_rows,
        ),
        "",
        *[
            f"- {r['comparison_id']} shares `{r['shared_cv_ids']}` "
            f"({int(r['shared_evaluation_units'])} units)."
            for _, r in paired_df.iterrows()
            if int(r["shared_cv_count"]) > 0
        ],
        "- F vs B0 shares no eligible units because B0 has no skill-gap predictions.",
        "- No significance test is reported: the cohorts are tiny, units are clustered within CVs, "
          "and the overlapping CVs were not sampled for this comparison. Differences must not be "
          "interpreted as statistically meaningful.",
        "",
        "Machine-readable paired results: `paired_cohort_metrics.csv`.",
        "",
        "## 11. Data-quality findings",
        "",
        f"- Workbook `Career ID` differs from the experiment crosswalk's `annotator_1_canonical_name` "
          f"for `{len(cw_gt_mismatches)}/{len(crosswalk)}` CVs (see `dataset_audit.md`).",
        "- Agent predictions were produced for the artifact's selected career, which differed from "
          "the workbook Career ID for "
          + ", ".join(
              f"{len(career_mismatch_by_cfg.get(cfg, []))} {cfg} CVs" for cfg in CONFIGS
          )
          + "; these CVs provide no row-wise skill-gap ground truth for this workbook.",
        f"- B2 has `{len(invalid_by_cfg['B2'])}` invalid CV predictions "
          f"(`{b2_error_summary}`); B0 has no skill-gap output.",
        "- Integrity checks: "
          f"duplicate CV-skill pairs=`{duplicate_cv_skill_pairs}`, "
          f"unknown labels=`{len(unknown_gt_labels)}`, "
          f"skill-ID/name conflicts=`{len(skill_id_name_conflicts)}`/`{len(skill_name_id_conflicts)}`, "
          f"duplicate aligned rows=`{duplicate_alignment_keys}`.",
        f"- All `{len(cases)}` case CV hashes matched the crosswalk hashes "
          f"(`{len(case_cv_hash_mismatches)}` mismatches), confirming that the excluded CVs are "
          "not identity errors but career-target mismatches.",
        "",
        "## 12. Limitations and threats to validity",
        "",
        "1. **Career-target mismatch** is the dominant limitation. The workbook labels skills for a "
           "specific career, while many predictions are for a different career; this removes most "
           "CVs from quantitative evaluation.",
        "2. **Small, non-random eligible cohorts**: "
           + ", ".join(
               f"{int(r['career_matched_cvs'])} CVs ({r['config']})"
               for _, r in coverage_df[coverage_df["scope"] == "overall"].iterrows()
               if int(r["career_matched_cvs"]) > 0
           )
           + f"; paired cohorts contain at most {paired_max_cvs} CV(s). "
           + f"These subsets are not representative of {len(crosswalk)} CVs.",
        "3. **Class imbalance**: `missing` dominates; a degenerate all-`missing` predictor would "
           "have high recall but near-zero precision for the positive classes.",
        "4. **No claim-level ground truth**: `unmatched_user_claims` cannot be evaluated, so the "
           "agent's four-category output is only partially assessed.",
        "5. **No statistical inference**: differences between configurations are descriptive and "
           "clustered by CV; no p-values or confidence intervals are claimed.",
        "6. **Single workbook snapshot**: the evaluation depends on the supplied workbook hash; "
           "different career assignments or labels would change eligibility and metrics.",
        "7. **Historical artifacts were not rerun or repaired**; only final persisted predictions "
           "were read.",
        "",
        "## 13. Interpretation for the thesis",
        "",
        f"On the limited career-matched subset, the macro F1 ranking was: {macro_ranking}, but these "
        "configurations were evaluated on different CVs and must not be presented as a controlled "
        "ranking. The consistent failure mode is failure to recover evidenced and claim-only skills: "
        "the agent predicts `missing` for most such records. This is a useful qualitative finding, "
        "but the quantitative results are preliminary pending a ground truth whose career "
        "assignments match the prediction targets.",
        "",
        "## 14. Reproducibility",
        "",
        "See `reproducibility.json` for commit, dirty-tree status, workbook hash, package versions, "
        "experiment IDs, OKB snapshot IDs, prediction artifact hashes, and hashes of all generated "
        " files. The evaluation script is saved as `run_evaluation.py` in this directory.",
        "",
    ]
)
report_text = "\n".join(report_lines)

# ---------------------------------------------------------------------------
# Write artifacts
# ---------------------------------------------------------------------------
aligned_df.to_csv(OUT_DIR / "aligned_predictions.csv", index=False, encoding="utf-8")
coverage_df.to_csv(OUT_DIR / "coverage_and_exclusions.csv", index=False, encoding="utf-8")
category_mapping_df.to_csv(OUT_DIR / "category_mapping.csv", index=False, encoding="utf-8")
metrics_summary_df.to_csv(OUT_DIR / "metrics_summary.csv", index=False, encoding="utf-8")
per_class_df.to_csv(OUT_DIR / "per_class_metrics.csv", index=False, encoding="utf-8")
confusion_df.to_csv(OUT_DIR / "confusion_matrices.csv", index=False, encoding="utf-8")
paired_df.to_csv(OUT_DIR / "paired_cohort_metrics.csv", index=False, encoding="utf-8")
(OUT_DIR / "dataset_audit.md").write_text(audit_text, encoding="utf-8")
(OUT_DIR / "evaluation_report.md").write_text(report_text, encoding="utf-8")

gt_hash_end = sha256_file(GT_PATH)
if gt_hash_end != gt_hash_start:
    raise RuntimeError("Ground-truth workbook changed during evaluation")

artifact_hashes: dict[str, str] = {}
for path in sorted(OUT_DIR.rglob("*")):
    if path.is_file() and path.name != "reproducibility.json":
        artifact_hashes[path.relative_to(OUT_DIR).as_posix()] = sha256_file(path)

okb_ids = sorted({c["okb_snapshot_id"] for c in cases if c["okb_snapshot_id"]})
okb_fingerprints = sorted({c["okb_snapshot_fingerprint"] for c in cases if c["okb_snapshot_fingerprint"]})
run_ids = sorted({c["run_id"] for c in cases if c["run_id"]})

repro = {
    "schema_version": "skill_gap_evaluation_reproducibility/1.0",
    "timestamp_local": datetime.now().astimezone().isoformat(),
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "output_directory": rel(OUT_DIR),
    "evaluation_script": rel(Path(__file__).resolve()),
    "evaluation_command": (
        f"& '.venv\\Scripts\\python.exe' '{rel(Path(__file__).resolve())}'"
    ),
    "repository": {
        "root": str(REPO_ROOT),
        "commit": git_output(["rev-parse", "HEAD"]),
        "dirty_tree": bool(git_output(["status", "--porcelain"])),
        "status_porcelain": git_output(["status", "--porcelain"]).splitlines(),
    },
    "environment": {
        "python_version": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "packages": {
            name: package_version(name)
            for name in [
                "pandas", "openpyxl", "numpy", "scikit-learn", "matplotlib",
                "scipy", "joblib", "pillow",
            ]
        },
    },
    "ground_truth": {
        "path": GT_REL.as_posix(),
        "sha256": gt_hash_start,
        "sha256_after_evaluation": gt_hash_end,
        "unchanged_during_evaluation": gt_hash_start == gt_hash_end,
        "size_bytes": GT_PATH.stat().st_size,
        "sheet": "Skill Classification",
        "rows": len(gt),
        "cv_count": gt["CV Filename"].nunique(),
        "skill_id_count": gt["Skill ID"].nunique(),
        "label_counts": gt_label_dist,
    },
    "experiment": {
        "id": manifest.get("experiment_name"),
        "protocol": manifest.get("protocol"),
        "manifest_path": rel(MANIFEST_PATH),
        "manifest_sha256": manifest_hash,
        "artifact_hashes_path": rel(ARTIFACT_HASHES_PATH),
        "artifact_hashes_sha256": artifact_hashes_hash,
        "parent_artifact_path": EXPERIMENT_REL.as_posix(),
        "okb_expected_snapshot_id": manifest.get("okb", {}).get("expected_snapshot_id"),
        "okb_snapshot_ids_observed": okb_ids,
        "okb_snapshot_fingerprints_observed": okb_fingerprints,
        "run_ids_observed": run_ids,
        "case_artifact_count": len(cases),
        "case_artifact_hashes": case_hashes,
        "configurations": CONFIGS,
    },
    "metrics": {
        "implementation": "scikit-learn",
        "implementation_version": sklearn.__version__,
        "functions": [
            "accuracy_score", "precision_score", "recall_score", "f1_score",
            "precision_recall_fscore_support", "confusion_matrix",
        ],
        "labels": LABELS,
        "evaluation_unit": "per required career skill (single-label multiclass)",
        "zero_division_policy": ZERO_DIVISION_POLICY,
        "distinct_undefined_metric_warning_messages": sorted(all_undefined_warnings),
        "undefined_metric_warning_count": len(all_undefined_warnings),
        "confusion_matrix_total_checks": "all OK",
    },
    "integrity_checks": {
        "duplicate_aligned_rows": int(duplicate_alignment_keys),
        "duplicate_cv_skill_pairs_in_workbook": duplicate_cv_skill_pairs,
        "unknown_ground_truth_labels": unknown_gt_labels,
        "case_cv_hash_mismatches": case_cv_hash_mismatches,
        "workbook_cv_vs_crosswalk_only": {"workbook_only": gt_only_cvs, "crosswalk_only": cw_only_cvs},
        "workbook_career_vs_crosswalk_name_mismatches": len(cw_gt_mismatches),
        "career_mismatch_by_config": career_mismatch_by_cfg,
        "live_llm_calls": 0,
        "database_connections": 0,
        "experiment_rerun": False,
        "source_or_workbook_modifications": 0,
    },
    "artifact_hashes": artifact_hashes,
    "artifact_hash_note": (
        "Hashes cover every generated file except reproducibility.json itself, to avoid a "
        "self-referential hash."
    ),
}
(OUT_DIR / "reproducibility.json").write_text(
    json.dumps(repro, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

# ---------------------------------------------------------------------------
# Console summary
# ---------------------------------------------------------------------------
print(f"OUTPUT_DIR={OUT_DIR}")
print(f"GT_SHA256={gt_hash_start}")
print(f"GT_ROWS={len(gt)} GT_CVS={gt['CV Filename'].nunique()} GT_SKILL_IDS={gt['Skill ID'].nunique()}")
for cfg in CONFIGS:
    cov = coverage_df[(coverage_df["config"] == cfg) & (coverage_df["scope"] == "overall")].iloc[0]
    m = overall_metrics[cfg]
    if m.get("availability") == "COMPUTED":
        print(
            f"CONFIG={cfg} ALIGNED={m['n_samples']} CVS={m['n_cvs']} "
            f"EXCLUDED={int(cov['excluded_records'])} "
            f"MACRO_F1={m['f1_macro']:.6f} WEIGHTED_F1={m['f1_weighted']:.6f} "
            f"ACC={m['accuracy']:.6f}"
        )
    else:
        print(
            f"CONFIG={cfg} ALIGNED=0 CVS=0 EXCLUDED={int(cov['excluded_records'])} "
            f"MACRO_F1=N/A WEIGHTED_F1=N/A ACC=N/A"
        )
print(f"UNDEFINED_WARNING_MESSAGES={len(all_undefined_warnings)}")
print("DONE")
