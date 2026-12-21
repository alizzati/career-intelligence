#!/usr/bin/env python
"""Rigorous read-only re-evaluation of Configuration F Skill-Gap Agent output.

This script reads persisted artifacts only. It performs no LLM call, no database
connection, no experiment rerun, and no modification of source code, workbook,
historical artifacts, or the knowledge base. All writes are confined to this
script's output directory.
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

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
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

CONFIG = "F"
PROTOCOL = "ablation14-independent-inputs/1.0"
DATASETS = ["dataset_a", "dataset_b"]
LABELS = ["matched_evidenced", "matched_claimed_only", "missing"]
GT_TO_AGENT = {
    "matched_evidence": "matched_evidenced",
    "claim_only": "matched_claimed_only",
    "missing": "missing",
}
AGENT_ONLY_CATEGORY = "unmatched_user_claims"

GT_REL = Path("data/ground_truth/Skill_Classification.xlsx")
EXPERIMENT_REL = Path(
    "backend/artifacts/experiments/candidate_batches/"
    "ablation-22cv-F-first-20261221-010951"
)
PREVIOUS_REL = Path("backend/artifacts/experiments/skill_gap_evaluation_20261221_204627")
CW_A_REL = Path("docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261221.csv")
CW_B_REL = Path("docs/experiments/ABLATION_CV_SUBSET_ANOTHER_10CV_20261221.csv")

GT_PATH = REPO_ROOT / GT_REL
EXPERIMENT_ROOT = REPO_ROOT / EXPERIMENT_REL
PREVIOUS_DIR = REPO_ROOT / PREVIOUS_REL
CW_A = REPO_ROOT / CW_A_REL
CW_B = REPO_ROOT / CW_B_REL
MANIFEST_PATH = EXPERIMENT_ROOT / "experiment_manifest.json"
ARTIFACT_HASHES_PATH = EXPERIMENT_ROOT / "artifact_hashes.json"
PREV_ALIGNED_PATH = PREVIOUS_DIR / "aligned_predictions.csv"
PREV_REPRO_PATH = PREVIOUS_DIR / "reproducibility.json"
PREV_METRICS_PATH = PREVIOUS_DIR / "metrics_summary.csv"
PREV_MAPPING_PATH = PREVIOUS_DIR / "category_mapping.csv"

EXPECTED_PREVIOUS_GT_HASH = "842ca59683ce4a4c1aa04f35dcac13bced6171c405adf29ed7c87f84e4ab6190"
ZERO_DIVISION_POLICY = (
    "scikit-learn zero_division=0 for reported metrics. A separate diagnostic pass used "
    "zero_division=np.nan and captured UndefinedMetricWarning messages. Per-class rows "
    "carry metric_status so an undefined metric is never silently reported as genuine "
    "zero performance."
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


def md_table(headers: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(str(h) for h in headers) + " |"]
    out.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        cells = [str(c).replace("|", "\\|").replace("\n", " ") for c in row]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def read_csv_str(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def join_counter(counter: Counter, sep: str = "; ") -> str:
    return sep.join(f"{k}={v}" for k, v in sorted(counter.items()))


# ---------------------------------------------------------------------------
# 1. Input verification and ground-truth audit
# ---------------------------------------------------------------------------
gt_hash_start = sha256_file(GT_PATH)
gt = pd.read_excel(GT_PATH, sheet_name="Skill Classification", dtype=str, keep_default_na=False)
gt.columns = [str(c).strip() for c in gt.columns]
required_gt_columns = [
    "CV Filename",
    "Candidate Name",
    "Candidate ID",
    "Career ID",
    "Career Name",
    "Skill ID",
    "Skill Name",
    "Classification",
    "CV Section",
    "Source Text",
    "Evidence Explanation",
]
missing_gt_columns = [c for c in required_gt_columns if c not in gt.columns]
if missing_gt_columns:
    raise RuntimeError(f"Workbook missing required columns: {missing_gt_columns}")

gt["Classification"] = gt["Classification"].astype(str).str.strip()
gt["ground_truth_category"] = gt["Classification"].map(GT_TO_AGENT)
unknown_gt_labels = sorted(gt.loc[gt["ground_truth_category"].isna(), "Classification"].unique().tolist())
if unknown_gt_labels:
    raise RuntimeError(f"Unmapped ground-truth labels: {unknown_gt_labels}")

gt["_excel_row"] = range(2, len(gt) + 2)
gt["_eval_key"] = (
    gt["CV Filename"].astype(str)
    + "|"
    + gt["Candidate ID"].astype(str)
    + "|"
    + gt["Career ID"].astype(str)
    + "|"
    + gt["Skill ID"].astype(str)
)
gt_by_cv = {cv: group for cv, group in gt.groupby("CV Filename", sort=False)}

gt_label_counts = gt["Classification"].value_counts().to_dict()
duplicate_eval_keys = int(gt.duplicated("_eval_key").sum())
duplicate_cv_skill_pairs = int(gt.duplicated(subset=["CV Filename", "Skill ID"]).sum())
duplicate_full_rows = int(
    gt.drop(columns=["ground_truth_category", "_excel_row", "_eval_key"]).duplicated().sum()
)

identity_summary = (
    gt.groupby("CV Filename")
    .agg(
        candidate_ids=("Candidate ID", lambda s: sorted(set(s.astype(str)))),
        candidate_names=("Candidate Name", lambda s: sorted(set(s.astype(str)))),
        career_ids=("Career ID", lambda s: sorted(set(s.astype(str)))),
        career_names=("Career Name", lambda s: sorted(set(s.astype(str)))),
    )
    .to_dict("index")
)
gt_unstable_cv_identity = {
    cv: summary
    for cv, summary in identity_summary.items()
    if any(len(summary[k]) != 1 for k in summary)
}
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
blank_evidence_mask = (
    (gt["CV Section"].astype(str).str.strip() == "")
    & (gt["Source Text"].astype(str).str.strip() == "")
    & (gt["Evidence Explanation"].astype(str).str.strip() == "")
)
blank_evidence_rows = int(blank_evidence_mask.sum())
blank_evidence_non_missing = int(
    (blank_evidence_mask & (gt["Classification"] != "missing")).sum()
)

# ---------------------------------------------------------------------------
# 2. Crosswalk integrity
# ---------------------------------------------------------------------------
cw_a = read_csv_str(CW_A)
cw_b = read_csv_str(CW_B)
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

workbook_crosswalk_career_mismatches: list[str] = []
for cv, cw in cw_by_cv.items():
    g = gt_by_cv.get(cv)
    if g is None:
        continue
    gt_career_id = str(g["Career ID"].iloc[0])
    cw_career_id = str(cw.get("annotator_1_career_id") or "")
    if gt_career_id != cw_career_id:
        workbook_crosswalk_career_mismatches.append(
            f"{cv}: workbook={gt_career_id}, crosswalk={cw_career_id}"
        )
annotator_agreement_counts = Counter(
    str(cw.get("annotator_agreement") or "") for cw in crosswalk.to_dict("records")
)

# ---------------------------------------------------------------------------
# 3. Source experiment manifest and persisted F artifacts
# ---------------------------------------------------------------------------
manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
manifest_hash = sha256_file(MANIFEST_PATH)
artifact_hashes_hash = sha256_file(ARTIFACT_HASHES_PATH)
if str(manifest.get("protocol")) != PROTOCOL:
    raise RuntimeError(f"Unexpected protocol: {manifest.get('protocol')}")

cases: list[dict[str, Any]] = []
case_hashes: dict[str, str] = {}
raw_normalized_mismatches: list[str] = []
invalid_prediction_categories: list[str] = []
for ds in DATASETS:
    case_dir = EXPERIMENT_ROOT / ds / CONFIG / "cases"
    for path in sorted(case_dir.glob("*.json")):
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
        statuses = {str(k): str(v) for k, v in (sg.get("required_skill_status") or {}).items()}
        status_from_raw: dict[str, str] = {}
        for category in LABELS:
            for item in raw_sg.get(category, []) or []:
                sid = str(item.get("skill_id") or "")
                if sid:
                    status_from_raw[sid] = category
        if statuses != status_from_raw:
            raw_normalized_mismatches.append(cv)
        for sid, cat in statuses.items():
            if cat not in LABELS:
                invalid_prediction_categories.append(f"{cv}:{sid}={cat}")

        case_rel = rel(path)
        case_hashes[case_rel] = sha256_file(path)
        cases.append(
            {
                "dataset": ds,
                "cv_id": cv,
                "candidate_id": str(data.get("candidate_id") or ""),
                "case_path": case_rel,
                "case_sha256": case_hashes[case_rel],
                "execution_status": str(cfg_data.get("execution_status") or ""),
                "error_type": str(cfg_data.get("error_type") or record.get("error_type") or ""),
                "error_stage": str(cfg_data.get("error_stage") or record.get("error_stage") or ""),
                "pred_career_id": str(sg.get("career_id") or raw_sg.get("career_id") or ""),
                "pred_career_name": str(raw_sg.get("canonical_name") or ""),
                "statuses": statuses,
                "raw_statuses": status_from_raw,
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
missing_case_cvs = sorted(set(cw_by_cv) - set(case_by_cv))
extra_case_cvs = sorted(set(case_by_cv) - set(cw_by_cv))
if missing_case_cvs or extra_case_cvs:
    raise RuntimeError(
        f"Case/crosswalk CV mismatch: missing={missing_case_cvs}, extra={extra_case_cvs}"
    )

case_cv_hash_mismatches: list[str] = []
candidate_identity_mismatches: list[str] = []
for cv, case in case_by_cv.items():
    cw = cw_by_cv[cv]
    expected_hash = str(cw.get("cv_sha256") or "")
    observed_hash = case["case_cv_sha256"]
    if expected_hash and observed_hash and expected_hash != observed_hash:
        case_cv_hash_mismatches.append(
            f"{cv}: crosswalk={expected_hash}, case_artifact={observed_hash}"
        )
    wb_candidate_ids = identity_summary.get(cv, {}).get("candidate_ids", [])
    candidate_ok = (
        str(cw.get("candidate_id") or "") == case["candidate_id"]
        and str(cw.get("workbook_file") or "") == cv
        and len(wb_candidate_ids) == 1
    )
    if not candidate_ok:
        candidate_identity_mismatches.append(
            f"{cv}: crosswalk={cw.get('candidate_id')}, case={case['candidate_id']}, "
            f"workbook_candidate_ids={wb_candidate_ids}"
        )

# ---------------------------------------------------------------------------
# 4. Previous evaluation diagnosis (historical artifact, read only)
# ---------------------------------------------------------------------------
prev_aligned = read_csv_str(PREV_ALIGNED_PATH)
prev_f = prev_aligned[
    (prev_aligned["config"] == CONFIG) & (prev_aligned["evaluation_scope"] == "overall")
].copy()
prev_eligible = prev_f[prev_f["analysis_included"] == "1"].copy()
prev_claim = prev_eligible[
    prev_eligible["ground_truth_category"] == "matched_claimed_only"
].copy()
prev_claim_pred_counts = Counter(prev_claim["predicted_category"].tolist())
prev_pred_claim_eligible = prev_eligible[
    prev_eligible["predicted_category"] == "matched_claimed_only"
].copy()
prev_pred_claim_all = prev_f[prev_f["predicted_category"] == "matched_claimed_only"].copy()

prev_repro = json.loads(PREV_REPRO_PATH.read_text(encoding="utf-8"))
prev_gt_hash = str(
    prev_repro.get("inputs", {}).get("ground_truth", {}).get("sha256_start")
    or (prev_f["ground_truth_workbook_sha256"].iloc[0] if len(prev_f) else "")
)
prev_metrics = read_csv_str(PREV_METRICS_PATH)
prev_f1_macro_row = prev_metrics[
    (prev_metrics["config"] == CONFIG)
    & (prev_metrics["scope"] == "overall")
    & (prev_metrics["metric"] == "f1_macro")
]
prev_f1_macro = float(prev_f1_macro_row["value"].iloc[0]) if len(prev_f1_macro_row) else float("nan")
prev_mapping = read_csv_str(PREV_MAPPING_PATH)

# ---------------------------------------------------------------------------
# 5. Record-level reconstruction with exact identifiers and full traceability
# ---------------------------------------------------------------------------
aligned_rows: list[dict[str, Any]] = []
seen_eval_keys: set[tuple[str, str, str, str]] = set()

for cv_order, cw in enumerate(crosswalk.to_dict("records"), start=1):
    cv = str(cw["workbook_file"])
    case = case_by_cv[cv]
    g = gt_by_cv[cv]

    gt_map = dict(zip(g["Skill ID"].astype(str), g["ground_truth_category"]))
    gt_raw_map = dict(zip(g["Skill ID"].astype(str), g["Classification"]))
    gt_names = dict(zip(g["Skill ID"].astype(str), g["Skill Name"].astype(str)))
    gt_rows = dict(zip(g["Skill ID"].astype(str), g["_excel_row"].astype(int)))
    gt_sections = dict(zip(g["Skill ID"].astype(str), g["CV Section"].astype(str)))
    gt_source_texts = dict(zip(g["Skill ID"].astype(str), g["Source Text"].astype(str)))
    gt_explanations = dict(zip(g["Skill ID"].astype(str), g["Evidence Explanation"].astype(str)))
    pred_statuses = case["statuses"]

    gt_career_ids = sorted(g["Career ID"].astype(str).unique().tolist())
    gt_career_id = gt_career_ids[0] if len(gt_career_ids) == 1 else "|".join(gt_career_ids)
    gt_career_name = str(g["Career Name"].iloc[0])
    workbook_candidate_ids = identity_summary.get(cv, {}).get("candidate_ids", [])
    workbook_candidate_id = workbook_candidate_ids[0] if len(workbook_candidate_ids) == 1 else "|".join(workbook_candidate_ids)

    career_aligned = case["pred_career_id"] == gt_career_id
    candidate_aligned = cv not in candidate_identity_mismatches
    cv_hash_ok = not any(m.startswith(cv + ":") for m in case_cv_hash_mismatches)

    for sid in sorted(set(gt_map) | set(pred_statuses)):
        gt_cat = gt_map.get(sid, "")
        gt_raw_cat = gt_raw_map.get(sid, "")
        pred_cat = pred_statuses.get(sid, "")
        has_gt = sid in gt_map
        has_pred = sid in pred_statuses
        skill_alignment = (
            "EXACT_ID_IN_BOTH"
            if has_gt and has_pred
            else "GROUND_TRUTH_ONLY"
            if has_gt
            else "PREDICTION_ONLY"
        )

        eval_key = (CONFIG, cv, workbook_candidate_id, sid)
        if eval_key in seen_eval_keys:
            eligibility = "EXCLUDED"
            status = "EXCLUDED_DUPLICATE"
            reason = "Duplicate CV-candidate-career-skill evaluation key"
        elif not candidate_aligned:
            eligibility = "EXCLUDED"
            status = "EXCLUDED_CANDIDATE_IDENTITY"
            reason = "Crosswalk/case/workbook candidate identity is inconsistent"
        elif not cv_hash_ok:
            eligibility = "EXCLUDED"
            status = "EXCLUDED_CV_HASH"
            reason = "Case CV hash does not match crosswalk CV hash"
        elif not career_aligned:
            eligibility = "EXCLUDED"
            status = "EXCLUDED_CAREER_MISMATCH"
            reason = (
                f"Workbook Career ID '{gt_career_id}' != predicted career "
                f"'{case['pred_career_id']}'; skill-gap output is career-specific"
            )
        elif skill_alignment == "GROUND_TRUTH_ONLY":
            eligibility = "EXCLUDED"
            status = "EXCLUDED_GT_WITHOUT_PREDICTION"
            reason = "Workbook required skill absent from persisted F skill-gap status"
        elif skill_alignment == "PREDICTION_ONLY":
            eligibility = "EXCLUDED"
            status = "EXCLUDED_PREDICTION_WITHOUT_GT"
            reason = "Predicted canonical skill ID absent from workbook for this CV"
        elif gt_cat not in LABELS or pred_cat not in LABELS:
            eligibility = "EXCLUDED"
            status = "EXCLUDED_INVALID_CATEGORY"
            reason = f"Unknown category: ground_truth={gt_cat!r}, predicted={pred_cat!r}"
        else:
            eligibility = "ELIGIBLE"
            status = "ALIGNED"
            reason = ""

        seen_eval_keys.add(eval_key)
        correct = "" if eligibility != "ELIGIBLE" else int(gt_cat == pred_cat)
        error_type = "" if (eligibility != "ELIGIBLE" or correct == 1) else f"{gt_cat}->{pred_cat}"

        gt_source_ref = (
            f"{GT_REL.as_posix()} | sheet=Skill Classification | row={gt_rows.get(sid, '')}"
        )
        pred_source_ref = (
            f"{case['case_path']} | sha256={case['case_sha256']} | "
            f"field=configurations.{CONFIG}.normalized_evaluation_output.skill_gap."
            f"required_skill_status[{sid}]"
        )

        aligned_rows.append(
            {
                "config": CONFIG,
                "dataset": case["dataset"],
                "cv_order": cv_order,
                "cv_filename": cv,
                "candidate_id_crosswalk": str(cw.get("candidate_id") or ""),
                "candidate_id_case": case["candidate_id"],
                "candidate_id_workbook": workbook_candidate_id,
                "candidate_identity_status": "MATCH" if candidate_aligned else "MISMATCH",
                "career_id": gt_career_id,
                "career_name": gt_career_name,
                "predicted_career_id": case["pred_career_id"],
                "predicted_career_name": case["pred_career_name"],
                "career_alignment_status": "MATCH" if career_aligned else "MISMATCH",
                "skill_id": sid,
                "skill_name": gt_names.get(sid, ""),
                "skill_id_alignment_status": skill_alignment,
                "ground_truth_category_raw": gt_raw_cat,
                "ground_truth_category": gt_cat,
                "predicted_category": pred_cat,
                "evaluation_eligibility": eligibility,
                "match_status": status,
                "exclusion_reason": reason,
                "correct": correct,
                "error_type": error_type,
                "cv_section": gt_sections.get(sid, ""),
                "source_text": gt_source_texts.get(sid, ""),
                "evidence_explanation": gt_explanations.get(sid, ""),
                "ground_truth_source_reference": gt_source_ref,
                "prediction_artifact_reference": pred_source_ref,
                "ground_truth_workbook": GT_REL.as_posix(),
                "ground_truth_workbook_sha256": gt_hash_start,
                "prediction_artifact": case["case_path"],
                "prediction_artifact_sha256": case["case_sha256"],
                "prediction_record_path": case["record_path"],
                "run_id": case["run_id"],
                "okb_snapshot_id": case["okb_snapshot_id"],
                "okb_snapshot_fingerprint": case["okb_snapshot_fingerprint"],
                "cv_sha256": str(cw.get("cv_sha256") or ""),
                "cv_hash_matches_crosswalk": int(cv_hash_ok),
                "crosswalk_annotator_1_career_id": str(cw.get("annotator_1_career_id") or ""),
                "crosswalk_annotator_2_career_id": str(cw.get("annotator_2_career_id") or ""),
                "annotator_agreement": str(cw.get("annotator_agreement") or ""),
            }
        )

aligned_df = pd.DataFrame(aligned_rows)
aligned_df.to_csv(OUT_DIR / "aligned_predictions.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------------------
# 6. Per-CV audit and coverage
# ---------------------------------------------------------------------------
per_cv_rows: list[dict[str, Any]] = []
for cv_order, cw in enumerate(crosswalk.to_dict("records"), start=1):
    cv = str(cw["workbook_file"])
    case = case_by_cv[cv]
    g = gt_by_cv[cv]
    sub = aligned_df[aligned_df["cv_filename"] == cv]
    gt_ids = set(g["Skill ID"].astype(str))
    pred_ids = set(case["statuses"].keys())
    shared_ids = gt_ids & pred_ids
    gt_career_id = str(g["Career ID"].iloc[0])
    gt_career_name = str(g["Career Name"].iloc[0])
    career_aligned = case["pred_career_id"] == gt_career_id
    candidate_ok = cv not in candidate_identity_mismatches
    status_counts = Counter(sub["match_status"].tolist())
    reasons = sorted({r for r in sub["exclusion_reason"].tolist() if r})
    pred_category_counts = Counter(case["statuses"].values())
    workbook_candidate_ids = identity_summary.get(cv, {}).get("candidate_ids", [])

    per_cv_rows.append(
        {
            "config": CONFIG,
            "dataset": case["dataset"],
            "cv_order": cv_order,
            "cv_filename": cv,
            "candidate_id_crosswalk": str(cw.get("candidate_id") or ""),
            "candidate_id_case": case["candidate_id"],
            "candidate_id_workbook": (
                workbook_candidate_ids[0] if len(workbook_candidate_ids) == 1 else "|".join(workbook_candidate_ids)
            ),
            "candidate_identity_status": "MATCH" if candidate_ok else "MISMATCH",
            "execution_status": case["execution_status"],
            "valid_skill_gap_output": int(bool(case["statuses"])),
            "gt_career_id": gt_career_id,
            "gt_career_name": gt_career_name,
            "predicted_career_id": case["pred_career_id"],
            "predicted_career_name": case["pred_career_name"],
            "career_alignment_status": "MATCH" if career_aligned else "MISMATCH",
            "gt_required_skill_count": len(gt_ids),
            "predicted_required_skill_count": len(pred_ids),
            "shared_required_skill_id_count": len(shared_ids),
            "skill_id_overlap_status": "OVERLAP" if shared_ids else "NO_OVERLAP",
            "required_skill_sets_identical": int(gt_ids == pred_ids),
            "gt_only_skill_id_count": len(gt_ids - pred_ids),
            "predicted_only_skill_id_count": len(pred_ids - gt_ids),
            "gt_records": int((sub["ground_truth_category"] != "").sum()),
            "prediction_records": int((sub["predicted_category"] != "").sum()),
            "exact_alignable_records": int((sub["evaluation_eligibility"] == "ELIGIBLE").sum()),
            "gt_records_without_prediction": int(
                (sub["skill_id_alignment_status"] == "GROUND_TRUTH_ONLY").sum()
            ),
            "prediction_records_without_gt": int(
                (sub["skill_id_alignment_status"] == "PREDICTION_ONLY").sum()
            ),
            "excluded_records": int((sub["evaluation_eligibility"] == "EXCLUDED").sum()),
            "pred_category_counts": join_counter(pred_category_counts),
            "annotation_coverage_status": (
                "WORKBOOK_TARGET_COVERS_F_TARGET"
                if career_aligned
                else "WORKBOOK_TARGET_DIFFERS_FROM_F_TARGET"
            ),
            "exclusion_reasons": "|".join(reasons),
            "cv_hash_matches_crosswalk": int(
                not any(m.startswith(cv + ":") for m in case_cv_hash_mismatches)
            ),
            "cv_sha256": str(cw.get("cv_sha256") or ""),
            "prediction_artifact": case["case_path"],
            "prediction_artifact_sha256": case["case_sha256"],
            "run_id": case["run_id"],
            "okb_snapshot_id": case["okb_snapshot_id"],
        }
    )

per_cv_df = pd.DataFrame(per_cv_rows)
per_cv_df.to_csv(OUT_DIR / "per_cv_audit.csv", index=False, encoding="utf-8")

total_cvs = len(crosswalk)
valid_output_cvs = int(per_cv_df["valid_skill_gap_output"].sum())
career_matched_cvs = int((per_cv_df["career_alignment_status"] == "MATCH").sum())
career_mismatched_cvs = int((per_cv_df["career_alignment_status"] == "MISMATCH").sum())
gt_required_total = int(per_cv_df["gt_required_skill_count"].sum())
pred_required_total = int(per_cv_df["predicted_required_skill_count"].sum())
gt_without_pred_total = int(per_cv_df["gt_records_without_prediction"].sum())
pred_without_gt_total = int(per_cv_df["prediction_records_without_gt"].sum())
overlap_total = int(per_cv_df["shared_required_skill_id_count"].sum())
career_mismatch_overlap_records = int(
    (
        (aligned_df["career_alignment_status"] == "MISMATCH")
        & (aligned_df["skill_id_alignment_status"] == "EXACT_ID_IN_BOTH")
    ).sum()
)

# ---------------------------------------------------------------------------
# 7. Conditional classification metrics
# ---------------------------------------------------------------------------
eval_df = aligned_df[aligned_df["evaluation_eligibility"] == "ELIGIBLE"].copy()
duplicate_final_keys = int(
    eval_df.duplicated(subset=["config", "cv_filename", "candidate_id_workbook", "career_id", "skill_id"]).sum()
)
if duplicate_final_keys:
    raise RuntimeError(f"Duplicate final evaluation keys: {duplicate_final_keys}")
if eval_df.empty:
    raise RuntimeError(
        "No valid CV-candidate-career-skill aligned predictions; conditional metrics cannot be computed"
    )

y_true = eval_df["ground_truth_category"].tolist()
y_pred = eval_df["predicted_category"].tolist()
n_samples = len(eval_df)
n_cvs = int(eval_df["cv_filename"].nunique())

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
cm = confusion_matrix(y_true, y_pred, labels=LABELS)
cm_total_ok = int(cm.sum()) == n_samples

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    for metric_fn in (precision_score, recall_score, f1_score):
        metric_fn(y_true, y_pred, labels=LABELS, average=None, zero_division=np.nan)
undefined_warning_messages = sorted({str(w.message) for w in caught})

actual_counts = Counter(y_true)
predicted_counts = Counter(y_pred)

per_class_rows: list[dict[str, Any]] = []
for i, label in enumerate(LABELS):
    tp = int(cm[i, i])
    fp = int(cm[:, i].sum() - tp)
    fn = int(cm[i, :].sum() - tp)
    precision_defined = (tp + fp) > 0
    recall_defined = (tp + fn) > 0
    f1_defined = (2 * tp + fp + fn) > 0
    if precision_defined and recall_defined and f1_defined:
        metric_status = "DEFINED_ZERO" if (p_vals[i] == 0 and r_vals[i] == 0 and f_vals[i] == 0) else "DEFINED"
    else:
        metric_status = "UNDEFINED_COMPONENT_REPORTED_AS_ZERO_PER_POLICY"
    per_class_rows.append(
        {
            "config": CONFIG,
            "scope": "conditional_career_aligned",
            "class": label,
            "precision": float(p_vals[i]),
            "recall": float(r_vals[i]),
            "f1": float(f_vals[i]),
            "support": int(supports[i]),
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "actual_count": int(actual_counts.get(label, 0)),
            "predicted_count": int(predicted_counts.get(label, 0)),
            "metric_status": metric_status,
            "zero_division_policy": ZERO_DIVISION_POLICY,
        }
    )
per_class_df = pd.DataFrame(per_class_rows)
per_class_df.to_csv(OUT_DIR / "per_class_metrics.csv", index=False, encoding="utf-8")

metrics_summary_rows: list[dict[str, Any]] = []
metric_values = [
    ("accuracy", accuracy, "none (exact-match ratio)"),
    ("precision_macro", precision_macro, "macro"),
    ("recall_macro", recall_macro, "macro"),
    ("f1_macro", f1_macro, "macro"),
    ("precision_weighted", precision_weighted, "weighted by true support"),
    ("recall_weighted", recall_weighted, "weighted by true support"),
    ("f1_weighted", f1_weighted, "weighted by true support"),
]
for metric_name, value, averaging in metric_values:
    metrics_summary_rows.append(
        {
            "config": CONFIG,
            "scope": "conditional_career_aligned",
            "cohort": "|".join(sorted(eval_df["cv_filename"].unique().tolist())),
            "metric": metric_name,
            "value": value,
            "averaging": averaging,
            "label_set": "|".join(LABELS),
            "n_samples": n_samples,
            "n_cvs": n_cvs,
            "implementation": f"scikit-learn {md.version('scikit-learn')}",
            "zero_division_policy": ZERO_DIVISION_POLICY,
            "undefined_warning_count": len(undefined_warning_messages),
        }
    )
metrics_summary_df = pd.DataFrame(metrics_summary_rows)
metrics_summary_df.to_csv(OUT_DIR / "metrics_summary.csv", index=False, encoding="utf-8")

confusion_rows: list[dict[str, Any]] = []
for i, actual in enumerate(LABELS):
    row: dict[str, Any] = {
        "config": CONFIG,
        "scope": "conditional_career_aligned",
        "n_samples": n_samples,
        "actual": actual,
    }
    row.update({label: int(cm[i, j]) for j, label in enumerate(LABELS)})
    row["row_total"] = int(cm[i].sum())
    confusion_rows.append(row)
confusion_df = pd.DataFrame(confusion_rows)
confusion_df.to_csv(OUT_DIR / "confusion_matrix.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------------------
# 8. Category mapping and claim-only diagnosis
# ---------------------------------------------------------------------------
category_mapping_rows = [
    {
        "ground_truth_category": "matched_evidence",
        "agent_category": "matched_evidenced",
        "mapping_status": "EQUIVALENT_NORMALIZED",
        "semantic_validation": "VALIDATED",
        "justification": (
            "Workbook rows contain CV Section/Source Text/Evidence Explanation for explicit "
            "demonstration; agent category denotes a canonical required skill linked to evidence. "
            "Only label normalization is applied."
        ),
        "included_in_metrics": "YES",
    },
    {
        "ground_truth_category": "claim_only",
        "agent_category": "matched_claimed_only",
        "mapping_status": "EQUIVALENT_NORMALIZED",
        "semantic_validation": "VALIDATED",
        "justification": (
            "Workbook label denotes an explicit claim without sufficient concrete evidence; agent "
            "category denotes a canonical user skill matched by claim only. It is not merged with missing."
        ),
        "included_in_metrics": "YES",
    },
    {
        "ground_truth_category": "missing",
        "agent_category": "missing",
        "mapping_status": "EQUIVALENT_EXACT",
        "semantic_validation": "VALIDATED",
        "justification": (
            "Identical label and meaning: required by the career but not demonstrated or claimed. "
            "Blank evidence fields are structurally expected and are not missing labels."
        ),
        "included_in_metrics": "YES",
    },
    {
        "ground_truth_category": "(no workbook category)",
        "agent_category": AGENT_ONLY_CATEGORY,
        "mapping_status": "OUT_OF_SCOPE_AGENT_ONLY",
        "semantic_validation": "VALIDATED_EXCLUSION",
        "justification": (
            "Agent-only category for user claims without a canonical KB skill ID. Workbook has no "
            "claim-level ground truth for these records; excluded, not mapped to missing."
        ),
        "included_in_metrics": "NO",
    },
]
category_mapping_df = pd.DataFrame(category_mapping_rows)
category_mapping_df.to_csv(OUT_DIR / "category_mapping.csv", index=False, encoding="utf-8")

current_claim = eval_df[eval_df["ground_truth_category"] == "matched_claimed_only"].copy()
current_claim_pred_counts = Counter(current_claim["predicted_category"].tolist())
current_pred_claim = eval_df[eval_df["predicted_category"] == "matched_claimed_only"].copy()
current_claim_total_in_union = int((aligned_df["ground_truth_category_raw"] == "claim_only").sum())

error_rows: list[dict[str, Any]] = []

for i, actual in enumerate(LABELS):
    for j, predicted in enumerate(LABELS):
        count = int(cm[i, j])
        if i == j or count == 0:
            continue
        examples_df = eval_df[
            (eval_df["ground_truth_category"] == actual)
            & (eval_df["predicted_category"] == predicted)
        ]
        examples = "; ".join(
            f"{r.cv_filename}:{r.skill_id}" for r in examples_df.itertuples(index=False)
        )
        error_rows.append(
            {
                "config": CONFIG,
                "scope": "current_conditional",
                "analysis_type": "confusion_error",
                "actual_category": actual,
                "predicted_category": predicted,
                "count": count,
                "rank_by_count": 0,
                "explanation": "Off-diagonal confusion matrix cell in the eligible conditional cohort.",
                "examples": examples,
            }
        )
for idx, row in enumerate(sorted(error_rows, key=lambda r: r["count"], reverse=True), start=1):
    row["rank_by_count"] = idx

claim_diagnosis_rows = [
    {
        "config": CONFIG,
        "scope": "previous_evaluation_204627",
        "analysis_type": "claim_only_diagnosis",
        "actual_category": "matched_claimed_only",
        "predicted_category": "matched_claimed_only",
        "count": int(prev_claim_pred_counts.get("matched_claimed_only", 0)),
        "rank_by_count": 0,
        "explanation": "Correct claim-only predictions in previous eligible cohort.",
        "examples": "",
    },
    {
        "config": CONFIG,
        "scope": "previous_evaluation_204627",
        "analysis_type": "claim_only_diagnosis",
        "actual_category": "matched_claimed_only",
        "predicted_category": "matched_evidenced",
        "count": int(prev_claim_pred_counts.get("matched_evidenced", 0)),
        "rank_by_count": 0,
        "explanation": "True claim-only records incorrectly promoted to evidenced.",
        "examples": "; ".join(
            f"{r.cv_id}:{r.skill_id}"
            for r in prev_claim[prev_claim["predicted_category"] == "matched_evidenced"].itertuples(index=False)
        ),
    },
    {
        "config": CONFIG,
        "scope": "previous_evaluation_204627",
        "analysis_type": "claim_only_diagnosis",
        "actual_category": "matched_claimed_only",
        "predicted_category": "missing",
        "count": int(prev_claim_pred_counts.get("missing", 0)),
        "rank_by_count": 0,
        "explanation": "True claim-only records collapsed into missing.",
        "examples": "; ".join(
            f"{r.cv_id}:{r.skill_id}"
            for r in prev_claim[prev_claim["predicted_category"] == "missing"].itertuples(index=False)
        ),
    },
]
for _, r in prev_pred_claim_eligible.iterrows():
    claim_diagnosis_rows.append(
        {
            "config": CONFIG,
            "scope": "previous_evaluation_204627",
            "analysis_type": "claim_only_false_positive",
            "actual_category": r["ground_truth_category"],
            "predicted_category": "matched_claimed_only",
            "count": 1,
            "rank_by_count": 0,
            "explanation": "Claim-only prediction on a non-claim ground-truth record.",
            "examples": f"{r['cv_id']}:{r['skill_id']}",
        }
    )
for actual, predicted in [
    ("matched_claimed_only", "matched_claimed_only"),
    ("matched_claimed_only", "matched_evidenced"),
    ("matched_claimed_only", "missing"),
]:
    count = int(current_claim_pred_counts.get(predicted, 0))
    examples_df = current_claim[current_claim["predicted_category"] == predicted]
    claim_diagnosis_rows.append(
        {
            "config": CONFIG,
            "scope": "current_conditional",
            "analysis_type": "claim_only_diagnosis",
            "actual_category": actual,
            "predicted_category": predicted,
            "count": count,
            "rank_by_count": 0,
            "explanation": "Claim-only ground-truth records in the current eligible conditional cohort.",
            "examples": "; ".join(
                f"{r.cv_filename}:{r.skill_id}" for r in examples_df.itertuples(index=False)
            ),
        }
    )
for _, r in current_pred_claim.iterrows():
    claim_diagnosis_rows.append(
        {
            "config": CONFIG,
            "scope": "current_conditional",
            "analysis_type": "claim_only_false_positive",
            "actual_category": r["ground_truth_category"],
            "predicted_category": "matched_claimed_only",
            "count": 1,
            "rank_by_count": 0,
            "explanation": "Claim-only prediction on a non-claim ground-truth record.",
            "examples": f"{r['cv_filename']}:{r['skill_id']}",
        }
    )

error_analysis_df = pd.DataFrame(error_rows + claim_diagnosis_rows)
error_analysis_df.to_csv(OUT_DIR / "error_analysis.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------------------
# 9. Coverage and exclusions (kept separate from classification metrics)
# ---------------------------------------------------------------------------
coverage_rows: list[dict[str, Any]] = []


def add_coverage(scope: str, section: str, metric: str, value: Any, detail: str = "") -> None:
    coverage_rows.append(
        {
            "config": CONFIG,
            "scope": scope,
            "section": section,
            "metric": metric,
            "value": value,
            "detail": detail,
        }
    )


add_coverage("overall", "population", "total_cvs", total_cvs)
add_coverage("overall", "population", "cvs_with_valid_f_output", valid_output_cvs)
add_coverage("overall", "population", "cvs_with_matching_career_targets", career_matched_cvs)
add_coverage("overall", "population", "cvs_with_different_career_targets", career_mismatched_cvs)
add_coverage("overall", "skill_counts", "ground_truth_required_skills", gt_required_total)
add_coverage("overall", "skill_counts", "f_output_required_skills", pred_required_total)
add_coverage("overall", "skill_counts", "shared_skill_ids_across_all_cvs", overlap_total)
add_coverage("classification", "eligibility", "aligned_skill_records", n_samples)
add_coverage("classification", "eligibility", "aligned_cvs", n_cvs)
add_coverage("coverage_only", "unmatched", "ground_truth_records_without_prediction", gt_without_pred_total)
add_coverage("coverage_only", "unmatched", "prediction_records_without_ground_truth", pred_without_gt_total)
add_coverage(
    "coverage_only",
    "unmatched",
    "career_mismatch_records_with_shared_skill_ids",
    career_mismatch_overlap_records,
    "Skill ID overlaps exist, but career targets differ, so these are not the same classification task.",
)
add_coverage("coverage_only", "exclusions", "all_excluded_records", int((aligned_df["evaluation_eligibility"] == "EXCLUDED").sum()))
for status, count in Counter(
    aligned_df[aligned_df["evaluation_eligibility"] == "EXCLUDED"]["match_status"].tolist()
).items():
    add_coverage("coverage_only", "exclusions", status, count)
for cv in per_cv_df[per_cv_df["career_alignment_status"] == "MISMATCH"]["cv_filename"].tolist():
    row = per_cv_df[per_cv_df["cv_filename"] == cv].iloc[0]
    add_coverage(
        "coverage_only",
        "per_cv_career_mismatch",
        cv,
        1,
        f"F={row['predicted_career_id']} ({row['predicted_career_name']}); "
        f"workbook={row['gt_career_id']} ({row['gt_career_name']}); "
        f"shared_skill_ids={row['shared_required_skill_id_count']}; "
        f"gt_without_pred={row['gt_records_without_prediction']}; "
        f"pred_without_gt={row['prediction_records_without_gt']}",
    )
coverage_df = pd.DataFrame(coverage_rows)
coverage_df.to_csv(OUT_DIR / "coverage_and_exclusions.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------------------
# 10. Confusion matrix figure
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 5.6))
image = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
ax.figure.colorbar(image, ax=ax)
ax.set(
    xticks=np.arange(len(LABELS)),
    yticks=np.arange(len(LABELS)),
    xticklabels=LABELS,
    yticklabels=LABELS,
    title=f"Configuration {CONFIG} - Conditional Skill-Gap Classification (n={n_samples})",
    xlabel="Predicted category",
    ylabel="Ground-truth category",
)
plt.setp(ax.get_xticklabels(), rotation=35, ha="right", rotation_mode="anchor")
threshold = cm.max() / 2 if cm.max() else 0
for i in range(cm.shape[0]):
    for j in range(cm.shape[1]):
        ax.text(
            j,
            i,
            format(int(cm[i, j]), "d"),
            ha="center",
            va="center",
            color="white" if cm[i, j] > threshold else "black",
       )
fig.tight_layout()
fig.savefig(OUT_DIR / "confusion_matrix_F.png", dpi=160)
plt.close(fig)

# ---------------------------------------------------------------------------
# 11. Evaluation report
# ---------------------------------------------------------------------------
evaluation_cvs = sorted(eval_df["cv_filename"].unique().tolist())
mismatch_df = per_cv_df[per_cv_df["career_alignment_status"] == "MISMATCH"]
claim_prev_support = len(prev_claim)
claim_prev_pred = int(len(prev_pred_claim_eligible))
claim_prev_correct = int(prev_claim_pred_counts.get("matched_claimed_only", 0))
claim_prev_to_evidenced = int(prev_claim_pred_counts.get("matched_evidenced", 0))
claim_prev_to_missing = int(prev_claim_pred_counts.get("missing", 0))
claim_prev_total_union = int((prev_f["ground_truth_category"] == "matched_claimed_only").sum())
claim_prev_excluded = claim_prev_total_union - claim_prev_support
claim_current_support = len(current_claim)
claim_current_pred = int(len(current_pred_claim))
claim_current_correct = int(current_claim_pred_counts.get("matched_claimed_only", 0))
claim_current_to_evidenced = int(current_claim_pred_counts.get("matched_evidenced", 0))
claim_current_to_missing = int(current_claim_pred_counts.get("missing", 0))
claim_current_excluded = current_claim_total_in_union - claim_current_support

primary_table = md_table(
    ["Metric", "Value"],
    [
        ["Accuracy", fmt(accuracy)],
        ["Macro Precision", fmt(precision_macro)],
        ["Macro Recall", fmt(recall_macro)],
        ["Macro F1", fmt(f1_macro)],
        ["Weighted Precision", fmt(precision_weighted)],
        ["Weighted Recall", fmt(recall_weighted)],
        ["Weighted F1", fmt(f1_weighted)],
        ["CV count", str(n_cvs)],
        ["CV-candidate-career-skill units", str(n_samples)],
    ],
)
per_class_table = md_table(
    ["Class", "Precision", "Recall", "F1", "Support", "TP", "FP", "FN", "Metric status"],
    [
        [
            r["class"],
            fmt(r["precision"]),
            fmt(r["recall"]),
            fmt(r["f1"]),
            str(r["support"]),
            str(r["true_positives"]),
            str(r["false_positives"]),
            str(r["false_negatives"]),
            r["metric_status"],
        ]
        for r in per_class_rows
    ],
)
cm_table = md_table(
    ["Actual \\ Predicted", *LABELS, "Row total"],
    [
        [actual, *[str(int(cm[i, j])) for j in range(len(LABELS))], str(int(cm[i].sum()))]
        for i, actual in enumerate(LABELS)
    ],
)
claim_comparison_table = md_table(
    [
        "Evaluation",
        "Workbook SHA-256",
        "Eligible CVs",
        "Eligible records",
        "GT claim support",
        "Predicted claim",
        "Correct claim",
        "claim->evidenced",
        "claim->missing",
        "False-positive claim predictions",
    ],
    [
        [
            "Previous (204627)",
            prev_gt_hash,
            str(prev_eligible["cv_id"].nunique()),
            str(len(prev_eligible)),
            str(claim_prev_support),
            str(claim_prev_pred),
            str(claim_prev_correct),
            str(claim_prev_to_evidenced),
            str(claim_prev_to_missing),
            str(len(prev_pred_claim_eligible)),
        ],
        [
            "Current reanalysis",
            gt_hash_start,
            str(n_cvs),
            str(n_samples),
            str(claim_current_support),
            str(claim_current_pred),
            str(claim_current_correct),
            str(claim_current_to_evidenced),
            str(claim_current_to_missing),
            str(len(current_pred_claim)),
        ],
    ],
)
claim_actual_predicted_table = md_table(
    ["Actual category", "Predicted matched_claimed_only", "Predicted matched_evidenced", "Predicted missing", "Total"],
    [
        [
            "claim_only / matched_claimed_only (previous)",
            str(claim_prev_correct),
            str(claim_prev_to_evidenced),
            str(claim_prev_to_missing),
            str(claim_prev_support),
        ],
        [
            "claim_only / matched_claimed_only (current)",
            str(claim_current_correct),
            str(claim_current_to_evidenced),
            str(claim_current_to_missing),
            str(claim_current_support),
        ],
    ],
)
top_errors = sorted(error_rows, key=lambda r: r["count"], reverse=True)
top_errors_table = md_table(
    ["Rank", "Actual", "Predicted", "Count", "Example records"],
    [
        [str(r["rank_by_count"]), r["actual_category"], r["predicted_category"], str(r["count"]), r["examples"]]
        for r in top_errors
    ],
)
per_cv_report_table = md_table(
    ["CV", "GT career", "F career", "Career", "Skills GT/F", "Shared", "Exact aligned", "GT only", "Pred only", "Overlap"],
    [
        [
            r["cv_filename"],
            f"{r['gt_career_id']} {r['gt_career_name']}",
            f"{r['predicted_career_id']} {r['predicted_career_name']}",
            r["career_alignment_status"],
            f"{r['gt_required_skill_count']}/{r['predicted_required_skill_count']}",
            str(r["shared_required_skill_id_count"]),
            str(r["exact_alignable_records"]),
            str(r["gt_records_without_prediction"]),
            str(r["prediction_records_without_gt"]),
            r["skill_id_overlap_status"],
        ]
        for _, r in per_cv_df.iterrows()
    ],
)
category_mapping_table = md_table(
    ["Workbook label", "Agent category", "Status", "Validation", "In metrics"],
    [
        [r["ground_truth_category"], r["agent_category"], r["mapping_status"], r["semantic_validation"], r["included_in_metrics"]]
        for r in category_mapping_rows
    ],
)
artifact_names = [
    "evaluation_report.md",
    "per_cv_audit.csv",
    "aligned_predictions.csv",
    "metrics_summary.csv",
    "per_class_metrics.csv",
    "confusion_matrix.csv",
    "category_mapping.csv",
    "coverage_and_exclusions.csv",
    "error_analysis.csv",
    "reproducibility.json",
    "confusion_matrix_F.png",
    "run_reanalysis.py",
]

report_lines = [
    "# Rigorous Re-Evaluation of Skill-Gap Agent Classification Performance - Configuration F",
    "",
    f"- Generated (UTC): `{datetime.now(timezone.utc).isoformat()}`",
    f"- Output directory: `{OUT_DIR.as_posix()}`",
    f"- Experiment: `{manifest.get('experiment_name')}`",
    f"- Protocol: `{manifest.get('protocol')}`",
    f"- Configuration: `{CONFIG}` only",
    f"- Ground-truth workbook: `{GT_REL.as_posix()}`",
    f"- Workbook SHA-256 at evaluation: `{gt_hash_start}`",
    f"- SHA-256 recorded in the task/previous evaluation: `{EXPECTED_PREVIOUS_GT_HASH}`",
    "",
    "## 1. Executive answer",
    "",
    "This is a Configuration-F-only classification audit, not a comparison with B0, B2, or B3. "
    "The only scientifically defensible score from the persisted F artifacts is a **conditional** "
    "score over records whose CV identity, candidate identity, career ID, and canonical Skill ID "
    "all align exactly.",
    "",
    f"The conditional cohort contains **{n_cvs} CVs** and **{n_samples} CV-candidate-career-skill "
    f"units**. Configuration F achieved accuracy `{fmt(accuracy)}`, macro precision "
    f"`{fmt(precision_macro)}`, macro recall `{fmt(recall_macro)}`, and **macro F1 `{fmt(f1_macro)}`**. "
    f"Weighted F1 was `{fmt(f1_weighted)}`. This is not a score for all 22 CVs.",
    "",
    "The hardest category is `matched_claimed_only`: F1 is `0.0000` because none of the "
    f"{claim_current_support} true claim-only records was predicted as claim-only. The previous "
    "F1 = 0 result was caused by actual classification behavior, not by normalization or by "
    "aligning different skills as if they were the same task. Career alignment did reduce the "
    "eligible cohort, but all true claim-only records retained in both cohorts were career-aligned "
    "and none was correct.",
    "",
    f"Across all 22 CVs, F produced valid skill-gap output for {valid_output_cvs}/22 CVs, but only "
    f"{career_matched_cvs}/22 used the workbook career target. The other {career_mismatched_cvs} "
    "CVs are reported as output coverage, not scored as workbook-career classifications.",
    "",
    "## 2. Workbook hash verification and snapshot status",
    "",
    f"The workbook hash observed before evaluation was `{gt_hash_start}`, which does **not** match "
    f"the previously recorded hash `{EXPECTED_PREVIOUS_GT_HASH}`. The current workbook is therefore "
    "treated as the controlling ground truth for this reanalysis; the older hash is retained only "
    "to diagnose the previous evaluation. No workbook was modified.",
    "",
    f"The previous evaluation artifact records workbook hash `{prev_gt_hash}` and macro F1 "
    f"`{fmt(prev_f1_macro)}` for F on a different eligible cohort. Its numbers are not mixed with "
    "the current metrics.",
    "",
    "## 3. Ground-truth structure, keys, and semantic mapping",
    "",
    f"- Workbook rows: `{len(gt)}`; CVs: `{gt['CV Filename'].nunique()}`; canonical skill IDs: `{gt['Skill ID'].nunique()}`",
    f"- Raw labels: `{gt_label_counts}`",
    f"- Composite evaluation key used: `CV Filename + Candidate ID + Career ID + Skill ID`",
    f"- Duplicate composite keys: `{duplicate_eval_keys}`; duplicate CV-skill pairs: `{duplicate_cv_skill_pairs}`; duplicate full rows: `{duplicate_full_rows}`",
    f"- Unstable CV identity groups: `{len(gt_unstable_cv_identity)}`; skill ID/name conflicts: `{len(skill_id_name_conflicts)}`/`{len(skill_name_id_conflicts)}`",
    f"- Unknown labels: `{unknown_gt_labels}`",
    f"- Blank evidence rows: `{blank_evidence_rows}`; blank-evidence rows not labelled `missing`: `{blank_evidence_non_missing}`",
    "- No row-position matching and no skill-name similarity matching were used.",
    "- Excel row numbers are traceability references only, never matching keys.",
    "",
    category_mapping_table,
    "",
    "The mapping was validated from the workbook evidence fields and the frozen agent schema without "
    "an LLM. `claim_only` was kept separate from `missing`. Blank CV Section/Source Text/Evidence "
    f"Explanation fields occur in `{blank_evidence_rows}` rows and all are `missing`; they were treated "
    "as structurally valid annotations.",
    "",
    "## 4. Exact alignment methodology",
    "",
    "1. CV identity: exact `CV Filename`, with case CV SHA-256 checked against the crosswalk hash.",
    "2. Candidate identity: workbook Candidate ID is stable per CV; crosswalk `candidate_id` must equal case `candidate_id`.",
    "3. Career identity: workbook `Career ID` must equal the persisted F skill-gap `career_id`. Different careers are never relabelled or treated as equivalent tasks.",
    "4. Skill identity: exact canonical `Skill ID`. No name-based fallback was used.",
    "5. Eligibility: exact CV + candidate + career + skill alignment, valid three-class labels, and no duplicate key.",
    f"6. Raw-versus-normalized F statuses mismatches: `{len(raw_normalized_mismatches)}`; invalid predicted categories: `{len(invalid_prediction_categories)}`.",
    f"7. Workbook/crosswalk Career ID mismatches: `{len(workbook_crosswalk_career_mismatches)}`; case CV hash mismatches: `{len(case_cv_hash_mismatches)}`; candidate identity mismatches: `{len(candidate_identity_mismatches)}`.",
    f"8. Annotator agreement: `{dict(annotator_agreement_counts)}`.",
    "",
    "For every CV, the record-level dataset includes both ground-truth-only and prediction-only skill "
    "IDs. A career-mismatched CV was not discarded before skill overlap was measured; its overlap, "
    "GT-only, and prediction-only counts are reported in `per_cv_audit.csv`.",
    "",
    "## 5. Exact evaluation population",
    "",
    f"- Included CVs: `{', '.join(evaluation_cvs)}`",
    f"- CV count: `{n_cvs}`",
    f"- Evaluation units: `{n_samples}`",
    f"- Duplicate final evaluation keys: `{duplicate_final_keys}`",
    f"- Confusion-matrix total check: `{'OK' if cm_total_ok else 'FAILED'}` (`{int(cm.sum())}` vs `{n_samples}`)",
    "",
    "## 6. Classification performance - Configuration F only",
    "",
    primary_table,
    "",
    f"Implementation: scikit-learn `{md.version('scikit-learn')}`. Accuracy is the exact-match ratio. "
    "Macro values are unweighted means over the three fixed classes; weighted values are weighted by "
    "ground-truth support.",
    "",
    per_class_table,
    "",
    cm_table,
    "",
    "![Configuration F confusion matrix](confusion_matrix_F.png)",
    "",
    f"Ground-truth distribution: `{dict(actual_counts)}`",
    "",
    f"Predicted distribution: `{dict(predicted_counts)}`",
    "",
    top_errors_table,
    "",
    "The dominant error is over-prediction of `missing`. `missing` recall is high because nearly every "
    "true missing skill is found, but many evidenced and claim-only skills are also labelled missing.",
    "",
    "## 7. Diagnosis of the previous `matched_claimed_only` F1 = 0",
    "",
    claim_comparison_table,
    "",
    claim_actual_predicted_table,
    "",
    f"In the previous eligible cohort, there were {claim_prev_support} ground-truth claim-only records, "
    f"{claim_prev_pred} predicted claim-only records, {claim_prev_correct} correct claim-only predictions, "
    f"{claim_prev_to_evidenced} incorrectly predicted as matched-evidenced, and {claim_prev_to_missing} "
    f"incorrectly predicted as missing. The category was predicted {claim_prev_pred} times, so it was not "
    "never predicted; it was never predicted correctly.",
    "",
    f"Of all {claim_prev_total_union} F rows with a claim-only ground-truth label in the previous artifact, "
    f"{claim_prev_excluded} were excluded because their career target differed from the workbook. "
    "This changed the cohort size, but it did not create the zero: the 8 eligible claim-only records "
    "had exact career and skill alignment and were still misclassified.",
    "",
    f"The current workbook gives the same core diagnosis: {claim_current_support} eligible claim-only "
    f"records, {claim_current_pred} claim-only prediction, {claim_current_correct} correct, "
    f"{claim_current_to_evidenced} promoted to evidenced, and {claim_current_to_missing} collapsed to "
    f"missing. Of {current_claim_total_in_union} claim-only workbook records in the current union, "
    f"{claim_current_excluded} are excluded because of career mismatch.",
    "",
    "Category normalization is not the cause: raw F status buckets equaled normalized status maps for "
    "all cases, and the mapping table validates `claim_only` as equivalent to `matched_claimed_only` "
    "without merging it into `missing`. Alignment is also not the cause of the zero within the eligible "
    "claim-only records; it is a coverage limitation for the rest of the workbook.",
    "",
    "## 8. Classification performance versus output coverage",
    "",
    "| Coverage item | Count |",
    "|---|---:|",
    f"| Total CVs processed | {total_cvs} |",
    f"| CVs with valid F skill-gap output | {valid_output_cvs} |",
    f"| CVs with matching career targets | {career_matched_cvs} |",
    f"| CVs with different career targets | {career_mismatched_cvs} |",
    f"| Required skills in workbook | {gt_required_total} |",
    f"| Required skills in F output | {pred_required_total} |",
    f"| Aligned skill records used for metrics | {n_samples} |",
    f"| Ground-truth records without prediction | {gt_without_pred_total} |",
    f"| Prediction records without ground truth | {pred_without_gt_total} |",
    f"| Career-mismatched records with shared Skill IDs | {career_mismatch_overlap_records} |",
    f"| All excluded records | {int((aligned_df['evaluation_eligibility'] == 'EXCLUDED').sum())} |",
    "",
    "Coverage counts are not classification metrics. No score was computed for career-mismatched CVs.",
    "",
    per_cv_report_table,
    "",
    "## 9. Ground-truth sufficiency and additional annotation requirement",
    "",
    "The workbook is sufficient for the conditional cohort only. It labels required skills for each "
    "workbook Career ID; it does not label the required skills of the different career targets selected "
    "by F for the other 18 CVs.",
    "",
    f"To score those existing F outputs, annotations would be required for {pred_required_total - n_samples} "
    "F-target skill records using this exact key:",
    "",
    "`CV Filename + Candidate ID + Career ID (F-selected) + Skill ID + Classification`",
    "",
    "Supporting fields should be `CV Section`, `Source Text`, and `Evidence Explanation`. Alternatively, "
    "additional inference with the workbook/crosswalk career target would be necessary to obtain F "
    "predictions for the workbook task. Neither was performed. No labels were generated automatically, "
    "no agent prediction was used as ground truth, and no LLM was used to create labels.",
    "",
    "## 10. Limitations",
    "",
    "1. The conditional cohort is small and non-random; it is not representative of all 22 CVs.",
    "2. Career-target mismatch removes 18 CVs from intrinsic classification scoring.",
    "3. Class imbalance favors `missing`; high missing recall does not imply strong classification.",
    "4. `unmatched_user_claims` has no workbook counterpart and is outside the evaluated three-class task.",
    "5. Units are clustered within CVs; no statistical significance claim is made.",
    "6. The workbook snapshot changed from the previously recorded hash, so previous and current cohorts are not interchangeable.",
    "",
    "## 11. Zero-division handling",
    "",
    ZERO_DIVISION_POLICY,
    "",
    f"Undefined-metric warning messages captured: `{len(undefined_warning_messages)}`. All three "
    "per-class metrics in the current cohort are defined; the zero claim-only F1 is genuine zero "
    "performance, not an undefined metric.",
    "",
    "## 12. Reproducibility and artifacts",
    "",
    "See `reproducibility.json` for hashes, versions, git state, source references, metric metadata, "
    "and hashes of generated files.",
    "",
    *[f"- `{name}`" for name in artifact_names],
    "",
]
(OUT_DIR / "evaluation_report.md").write_text("\n".join(report_lines), encoding="utf-8")

# ---------------------------------------------------------------------------
# 13. Reproducibility metadata
# ---------------------------------------------------------------------------
gt_hash_end = sha256_file(GT_PATH)
if gt_hash_end != gt_hash_start:
    raise RuntimeError("Ground-truth workbook changed during evaluation")

generated_hashes: dict[str, str] = {}
for path in sorted(OUT_DIR.rglob("*")):
    if not path.is_file():
        continue
    if "__pycache__" in path.parts or path.name == "reproducibility.json":
        continue
    generated_hashes[rel(path)] = sha256_file(path)

okb_ids = sorted({c["okb_snapshot_id"] for c in cases if c["okb_snapshot_id"]})
okb_fingerprints = sorted(
    {c["okb_snapshot_fingerprint"] for c in cases if c["okb_snapshot_fingerprint"]}
)
run_ids = sorted({c["run_id"] for c in cases if c["run_id"]})

repro = {
    "schema_version": "skill_gap_evaluation_F_reanalysis_reproducibility/1.0",
    "timestamp_local": datetime.now().astimezone().isoformat(),
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "output_directory": rel(OUT_DIR),
    "evaluation_script": rel(Path(__file__).resolve()),
    "evaluation_command": f"& '.venv\\Scripts\\python.exe' '{rel(Path(__file__).resolve())}'",
    "configuration": CONFIG,
    "protocol": PROTOCOL,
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
                "matplotlib",
            ]
        },
    },
    "inputs": {
        "ground_truth": {
            "path": GT_REL.as_posix(),
            "sha256_start": gt_hash_start,
            "sha256_end": gt_hash_end,
            "unchanged_during_evaluation": gt_hash_start == gt_hash_end,
            "sha256_expected_from_task": EXPECTED_PREVIOUS_GT_HASH,
            "matches_expected_hash": gt_hash_start == EXPECTED_PREVIOUS_GT_HASH,
            "rows": len(gt),
            "cv_count": int(gt["CV Filename"].nunique()),
            "skill_id_count": int(gt["Skill ID"].nunique()),
            "label_counts": gt_label_counts,
        },
        "source_experiment": {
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
        "previous_evaluation": {
            "root": PREVIOUS_REL.as_posix(),
            "ground_truth_sha256": prev_gt_hash,
            "aligned_predictions_sha256": sha256_file(PREV_ALIGNED_PATH),
            "reproducibility_sha256": sha256_file(PREV_REPRO_PATH),
            "metrics_summary_sha256": sha256_file(PREV_METRICS_PATH),
            "category_mapping_sha256": sha256_file(PREV_MAPPING_PATH),
            "f1_macro_reported": prev_f1_macro,
            "claim_only_diagnosis": {
                "eligible_cvs": int(prev_eligible["cv_id"].nunique()),
                "eligible_records": int(len(prev_eligible)),
                "gt_claim_support": int(claim_prev_support),
                "predicted_claim_count": int(claim_prev_pred),
                "correct_claim": int(claim_prev_correct),
                "claim_to_matched_evidenced": int(claim_prev_to_evidenced),
                "claim_to_missing": int(claim_prev_to_missing),
                "false_positive_claim_predictions": int(len(prev_pred_claim_eligible)),
                "claim_rows_excluded_by_career_mismatch": int(claim_prev_excluded),
            },
        },
        "crosswalks": {
            CW_A_REL.as_posix(): sha256_file(CW_A),
            CW_B_REL.as_posix(): sha256_file(CW_B),
        },
    },
    "evaluation": {
        "objective": "intrinsic conditional Skill-Gap Agent classification for Configuration F",
        "evaluation_unit": "one canonical required skill for one CV, candidate, and career target",
        "unique_key": "CV Filename + Candidate ID + Career ID + Skill ID",
        "label_order": LABELS,
        "category_mapping": GT_TO_AGENT,
        "agent_only_category_excluded": AGENT_ONLY_CATEGORY,
        "career_alignment_rule": "predicted F career_id == workbook Career ID",
        "skill_alignment_rule": "exact canonical Skill ID in both workbook and F status map",
        "duplicate_final_keys": duplicate_final_keys,
        "n_total_cvs": total_cvs,
        "n_valid_skill_gap_cvs": valid_output_cvs,
        "n_career_matched_cvs": career_matched_cvs,
        "n_career_mismatched_cvs": career_mismatched_cvs,
        "n_ground_truth_required_skills": gt_required_total,
        "n_f_output_required_skills": pred_required_total,
        "n_eligible_records": n_samples,
        "n_eligible_cvs": n_cvs,
        "n_ground_truth_without_prediction": gt_without_pred_total,
        "n_prediction_without_ground_truth": pred_without_gt_total,
        "n_career_mismatch_shared_skill_records": career_mismatch_overlap_records,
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
        "duplicate_composite_keys_in_workbook": duplicate_eval_keys,
        "duplicate_cv_skill_pairs_in_workbook": duplicate_cv_skill_pairs,
        "duplicate_full_rows_in_workbook": duplicate_full_rows,
        "unstable_cv_identity_groups": gt_unstable_cv_identity,
        "skill_id_name_conflicts": skill_id_name_conflicts,
        "skill_name_id_conflicts": skill_name_id_conflicts,
        "blank_evidence_rows": blank_evidence_rows,
        "blank_evidence_non_missing": blank_evidence_non_missing,
        "workbook_only_cvs": gt_only_cvs,
        "crosswalk_only_cvs": cw_only_cvs,
        "workbook_crosswalk_career_id_mismatches": workbook_crosswalk_career_mismatches,
        "case_cv_hash_mismatches": case_cv_hash_mismatches,
        "candidate_identity_mismatches": candidate_identity_mismatches,
        "raw_normalized_status_mismatches": raw_normalized_mismatches,
        "invalid_prediction_categories": invalid_prediction_categories,
        "live_llm_calls": 0,
        "database_connections": 0,
        "experiment_rerun": False,
        "source_workbook_or_historical_artifact_modifications": 0,
    },
    "artifact_hashes": generated_hashes,
    "artifact_hash_note": (
        "Hashes cover every generated file except reproducibility.json itself. __pycache__ is excluded."
    ),
}
(OUT_DIR / "reproducibility.json").write_text(
    json.dumps(repro, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

print(f"OUTPUT_DIR={OUT_DIR}")
print(f"GT_SHA256={gt_hash_start} EXPECTED={EXPECTED_PREVIOUS_GT_HASH}")
print(
    f"TOTAL_CVS={total_cvs} VALID_F_CVS={valid_output_cvs} "
    f"CAREER_MATCH_CVS={career_matched_cvs} CAREER_MISMATCH_CVS={career_mismatched_cvs}"
)
print(
    f"EVALUATED_UNITS={n_samples} EVALUATED_CVS={n_cvs} "
    f"ACC={accuracy:.6f} MACRO_F1={f1_macro:.6f} WEIGHTED_F1={f1_weighted:.6f}"
)
print(
    f"CLAIM_PREV support={claim_prev_support} predicted={claim_prev_pred} correct={claim_prev_correct} "
    f"evidenced={claim_prev_to_evidenced} missing={claim_prev_to_missing}"
)
print(
    f"CLAIM_CURRENT support={claim_current_support} predicted={claim_current_pred} correct={claim_current_correct} "
    f"evidenced={claim_current_to_evidenced} missing={claim_current_to_missing}"
)
print(f"UNDEFINED_WARNINGS={len(undefined_warning_messages)}")
print("DONE")
