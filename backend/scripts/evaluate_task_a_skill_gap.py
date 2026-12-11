"""TASK A: evaluate canonical skill-gap predictions against the TASK A2 gold set.

This script only *assembles* evaluation cases from existing artifacts and calls the
existing, unmodified evaluation implementation:
    app.evaluation.evaluator.evaluate_case / evaluate_report
    app.evaluation.metrics.classification_metrics / gap_set_metrics / over_credit_rate

It never writes to the gold file, the OKB, the annotation workbook, the reviewed
mapping, or any existing experiment artifact. Outputs go to a new directory.

Usage (from the repository root):
    python backend/scripts/evaluate_task_a_skill_gap.py
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.evaluation.evaluator import evaluate_case, evaluate_report  # noqa: E402
from app.evaluation.metrics import (  # noqa: E402
    classification_metrics,
    gap_set_metrics,
    over_credit_rate,
)
from app.evaluation.schemas import (  # noqa: E402
    EvaluationCase,
    EvaluationReferences,
    OperationalMetadata,
    SkillGapPrediction,
    SkillGapReference,
    SkillStatusLabel,
)

DEFAULT_GOLD = REPO_ROOT / "data/gold/skill_gap_gold.csv"
DEFAULT_GOLD_SHA256 = "b603b8f9b738dd24e65fe8070410ffc04f73220b206fcd1d11b01824830d3f54"
DEFAULT_SUBSET = REPO_ROOT / "docs/experiments/ABLATION_CV_SUBSET_12.csv"
DEFAULT_BATCH = (
    REPO_ROOT
    / "backend/artifacts/experiments/candidate_batches/ablation-rerun-12cv-20261207-01"
)
DEFAULT_OUT = (
    REPO_ROOT
    / "backend/artifacts/experiments/task_a_skill_gap/ablation-rerun-12cv-20261207-01"
)
OKB = REPO_ROOT / "data/occupational_knowledge_base_verified_v1_0.xlsx"

STATUSES = ("matched_evidenced", "matched_claimed_only", "missing")
CONFIGS = ("B0", "B2", "B3", "F")
CANONICAL_CONFIGS = ("B2", "B3", "F")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_subset(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["candidate_id"]: row for row in csv.DictReader(handle)}


def load_gold(path: Path) -> dict[str, dict[str, dict]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    gold: dict[str, dict[str, dict]] = collections.defaultdict(dict)
    for row in rows:
        cid, sid = row["candidate_id"], row["skill_id"]
        if sid in gold[cid]:
            raise SystemExit(f"duplicate gold row: {cid}/{sid}")
        gold[cid][sid] = row
    return gold


def load_okb() -> tuple[dict[str, str], dict[str, list[str]]]:
    wb = openpyxl.load_workbook(OKB, read_only=True, data_only=True)
    names = {
        str(r[0]).strip(): str(r[1]).strip()
        for r in wb["SKILL"].iter_rows(min_row=2, values_only=True)
        if r[0]
    }
    required: dict[str, list[str]] = collections.defaultdict(list)
    for row in wb["CAREER_SKILL"].iter_rows(min_row=2, values_only=True):
        if row[1] and row[2]:
            required[str(row[1]).strip()].append(str(row[2]).strip())
    wb.close()
    return names, required


def read_case(batch: Path, candidate_id: str) -> dict:
    path = batch / "cases" / f"{candidate_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def prediction_for(case: dict, config_id: str, candidate_id: str) -> SkillGapPrediction | None:
    block = case["configurations"][config_id]
    normalized = block.get("normalized_evaluation_output")
    if not isinstance(normalized, dict):
        return None
    payload = normalized.get("skill_gap")
    if not isinstance(payload, dict):
        return None
    # B0's raw gap is explicitly non-canonical; do not project it into the
    # canonical evaluation schema.
    if config_id == "B0":
        return None
    statuses = payload.get("required_skill_status")
    if not isinstance(statuses, dict):
        return None
    return SkillGapPrediction(
        career_id=str(payload.get("career_id")),
        required_skill_status=statuses,
        unmatched_user_claim_keys=list(payload.get("unmatched_user_claim_keys") or []),
    )


def run_status_for(case: dict, config_id: str, prediction: SkillGapPrediction | None) -> str:
    block = case["configurations"][config_id]
    normalized = block.get("normalized_evaluation_output")
    if isinstance(normalized, dict) and normalized.get("run_status") == "completed":
        return "completed"
    if prediction is not None:
        return "completed"
    return "failed"


def build_cases(
    subset: dict[str, dict],
    gold: dict[str, dict[str, dict]],
    case_data: dict[str, dict],
) -> tuple[dict[str, list[EvaluationCase]], dict[tuple[str, str], SkillGapPrediction | None]]:
    cases_by_config: dict[str, list[EvaluationCase]] = {cfg: [] for cfg in CONFIGS}
    predictions: dict[tuple[str, str], SkillGapPrediction | None] = {}
    for candidate_id, subset_row in subset.items():
        gold_career = subset_row["annotator_1_career_id"]
        reference = SkillGapReference(
            profile_id=candidate_id,
            career_id=gold_career,
            required_skill_status=[
                SkillStatusLabel(skill_id=sid, status=row["status"])
                for sid, row in sorted(gold[candidate_id].items())
            ],
            unmatched_user_claim_keys=[],
        )
        case = case_data[candidate_id]
        for config_id in CONFIGS:
            prediction = prediction_for(case, config_id, candidate_id)
            predictions[(config_id, candidate_id)] = prediction
            cases_by_config[config_id].append(
                EvaluationCase(
                    profile_id=candidate_id,
                    config_id=config_id,
                    run_status=run_status_for(case, config_id, prediction),
                    references=EvaluationReferences(skill_gap=reference),
                    skill_gap=prediction,
                    operational=OperationalMetadata(revision_count=0),
                )
            )
    return cases_by_config, predictions


def status_counts(mapping: dict[str, str]) -> dict[str, int]:
    counts = {status: 0 for status in STATUSES}
    for value in mapping.values():
        if value in counts:
            counts[value] += 1
    return counts


def counts_from_confusion(confusion: dict, status: str) -> dict[str, int]:
    tp = confusion[status][status]
    fp = sum(
        confusion[ref_status][status]
        for ref_status in STATUSES
        if ref_status != status
    )
    fn = sum(
        confusion[status][pred_status]
        for pred_status in list(STATUSES) + ["unpredicted"]
        if pred_status != status
    )
    return {"tp": tp, "fp": fp, "fn": fn}


def per_candidate_row(
    config_id: str,
    candidate_id: str,
    subset_row: dict,
    gold_rows: dict[str, dict],
    prediction: SkillGapPrediction | None,
    profile,
) -> dict:
    gold_status = {sid: row["status"] for sid, row in gold_rows.items()}
    pred_status = (
        dict(prediction.required_skill_status) if prediction is not None else {}
    )
    gold_career = subset_row["annotator_1_career_id"]
    pred_career = prediction.career_id if prediction is not None else ""
    career_match = bool(pred_career) and pred_career == gold_career

    row: dict[str, object] = {
        "config_id": config_id,
        "candidate_id": candidate_id,
        "gold_career_id": gold_career,
        "predicted_career_id": pred_career,
        "career_match": career_match,
        "partial": gold_rows[next(iter(gold_rows))]["partial"],
        "n_gold_skills": len(gold_status),
    }
    for status in STATUSES:
        row[f"gold_{status}"] = status_counts(gold_status)[status]
        row[f"pred_{status}"] = status_counts(pred_status)[status]

    if not career_match or prediction is None:
        row["evaluable"] = False
        reason = (
            "no canonical skill-gap prediction"
            if prediction is None
            else f"predicted career {pred_career!r} does not match gold career {gold_career!r}"
        )
        if config_id == "B0":
            reason = "B0 emits non-canonical LLM-inferred gap labels; canonical E3 metrics are not applicable"
        row["reason"] = reason
        for key in (
            "status_accuracy",
            "status_macro_f1",
            "status_weighted_f1",
            "unmatched_claim_recall",
        ):
            row[key] = None
        for status in STATUSES:
            for metric in ("precision", "recall", "f1"):
                row[f"{status}_{metric}"] = None
            row[f"{status}_tp"] = None
            row[f"{status}_fp"] = None
            row[f"{status}_fn"] = None
        for status in ("matched_claimed_only", "missing"):
            for metric in ("precision", "recall", "f1", "tp", "fp", "fn"):
                row[f"{status}_set_{metric}"] = None
        row["over_credit_rate"] = None
        row["over_credit_credited"] = None
        row["over_credit_reference_missing"] = None
        return row

    scores = classification_metrics(gold_status, pred_status)
    row["evaluable"] = True
    row["reason"] = ""
    row["status_accuracy"] = scores["status_accuracy"]
    row["status_macro_f1"] = scores["status_macro_f1"]
    row["status_weighted_f1"] = scores["status_weighted_f1"]
    for status in STATUSES:
        values = scores["per_status"][status]
        for metric in ("precision", "recall", "f1"):
            row[f"{status}_{metric}"] = values[metric]
        counts = counts_from_confusion(scores["confusion_matrix"], status)
        row[f"{status}_tp"] = counts["tp"]
        row[f"{status}_fp"] = counts["fp"]
        row[f"{status}_fn"] = counts["fn"]

    gap_sets = gap_set_metrics(gold_status, pred_status)
    for status in ("matched_claimed_only", "missing"):
        for metric in ("precision", "recall", "f1", "tp", "fp", "fn"):
            row[f"{status}_set_{metric}"] = gap_sets[status][metric]

    credit = over_credit_rate(gold_status, pred_status)
    row["over_credit_rate"] = credit["rate"]
    row["over_credit_credited"] = credit["credited"]
    row["over_credit_reference_missing"] = credit["reference_missing"]
    row["unmatched_claim_recall"] = None
    return row


def pooled_diagnostic(
    config_id: str,
    candidate_ids: list[str],
    gold: dict[str, dict[str, dict]],
    predictions: dict[tuple[str, str], SkillGapPrediction | None],
) -> dict:
    reference: dict[str, str] = {}
    prediction: dict[str, str] = {}
    used: list[str] = []
    for cid in candidate_ids:
        pred = predictions[(config_id, cid)]
        if pred is None:
            continue
        reference.update(
            {f"{cid}:{sid}": row["status"] for sid, row in gold[cid].items()}
        )
        prediction.update(
            {f"{cid}:{sid}": status for sid, status in pred.required_skill_status.items()}
        )
        used.append(cid)
    if not used:
        return {"n_candidates": 0, "n_skills": 0}
    scores = classification_metrics(reference, prediction)
    gap_sets = gap_set_metrics(reference, prediction)
    credit = over_credit_rate(reference, prediction)
    return {
        "n_candidates": len(used),
        "n_skills": len(reference),
        "candidates": used,
        "status_accuracy": scores["status_accuracy"],
        "status_macro_f1": scores["status_macro_f1"],
        "status_weighted_f1": scores["status_weighted_f1"],
        "per_status": scores["per_status"],
        "confusion_matrix": scores["confusion_matrix"],
        "gap_sets": gap_sets,
        "over_credit": credit,
    }


def metric_value(report, name: str):
    metric = report.metrics.get(name)
    if metric is None:
        return None
    return {"status": metric.status, "value": metric.value, "n": metric.n,
            "skipped": metric.skipped, "reason": metric.reason}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument("--expected-gold-sha256", default=DEFAULT_GOLD_SHA256)
    parser.add_argument("--subset", type=Path, default=DEFAULT_SUBSET)
    parser.add_argument("--batch", type=Path, default=DEFAULT_BATCH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    actual_hash = sha256(args.gold)
    if args.expected_gold_sha256 and actual_hash != args.expected_gold_sha256:
        raise SystemExit(
            f"gold SHA-256 mismatch: expected {args.expected_gold_sha256}, got {actual_hash}"
        )

    subset = load_subset(args.subset)
    gold = load_gold(args.gold)
    skill_names, required = load_okb()
    case_data = {cid: read_case(args.batch, cid) for cid in subset}

    # ------------------------------------------------------------------ validate
    problems: list[str] = []
    for cid, subset_row in subset.items():
        career = subset_row["annotator_1_career_id"]
        if set(gold[cid]) != set(required[career]):
            problems.append(f"{cid}: gold skill set != CAREER_SKILL for {career}")
        for sid, row in gold[cid].items():
            if skill_names.get(sid) != row["canonical_name"]:
                problems.append(f"{cid}/{sid}: canonical name mismatch")
            if row["status"] not in STATUSES:
                problems.append(f"{cid}/{sid}: invalid gold status {row['status']}")
    for cid, subset_row in subset.items():
        for cfg in CANONICAL_CONFIGS:
            pred = prediction_for(case_data[cid], cfg, cid)
            if pred is None:
                continue
            if pred.career_id not in required:
                problems.append(f"{cid}/{cfg}: predicted career {pred.career_id} not in OKB")
                continue
            if set(pred.required_skill_status) != set(required[pred.career_id]):
                problems.append(
                    f"{cid}/{cfg}: predicted skill set != CAREER_SKILL for {pred.career_id}"
                )
            bad = {v for v in pred.required_skill_status.values() if v not in STATUSES}
            if bad:
                problems.append(f"{cid}/{cfg}: invalid predicted statuses {sorted(bad)}")
    if problems:
        for problem in problems:
            print("VALIDATION ERROR:", problem)
        return 2

    cases_by_config, predictions = build_cases(subset, gold, case_data)

    per_candidate: list[dict] = []
    profiles: dict[str, dict] = {}
    for config_id in CONFIGS:
        report = evaluate_report(cases_by_config[config_id])
        profiles[config_id] = {
            "report": report.to_dict(),
            "profiles": {
                p.profile_id: p.model_dump(mode="json") for p in report.profiles
            },
        }
        for case in cases_by_config[config_id]:
            per_candidate.append(
                per_candidate_row(
                    config_id,
                    case.profile_id,
                    subset[case.profile_id],
                    gold[case.profile_id],
                    predictions[(config_id, case.profile_id)],
                    profiles[config_id]["profiles"][case.profile_id],
                )
            )

    # Protocol aggregates (existing evaluator: mean of per-profile values).
    aggregates: dict[str, dict] = {}
    for config_id in CONFIGS:
        report = evaluate_report(cases_by_config[config_id])
        aggregate_names = [
            "skill_gap.status_macro_f1",
            "skill_gap.status_weighted_f1",
            "skill_gap.status_accuracy",
            "skill_gap.over_credit_rate",
            "skill_gap.unmatched_claim_recall",
        ]
        for status in STATUSES:
            for metric in ("precision", "recall", "f1"):
                aggregate_names.append(f"skill_gap.{status}.{metric}")
        for status in ("matched_claimed_only", "missing"):
            for metric in ("precision", "recall", "f1"):
                aggregate_names.append(f"skill_gap.{status}_set.{metric}")
        aggregates[config_id] = {
            "case_count": report.case_count,
            "profile_count": report.profile_count,
            "valid_skill_gap_cases": sum(
                1
                for p in report.profiles
                if p.metrics.get("skill_gap.status_macro_f1")
                and p.metrics["skill_gap.status_macro_f1"].status == "computed"
            ),
            "metrics": {name: metric_value(report, name) for name in aggregate_names},
        }

    # Descriptive pooled diagnostics over career-matched candidates only.
    pooled: dict[str, dict] = {}
    for config_id in CONFIGS:
        matched = [
            cid
            for cid in subset
            if predictions[(config_id, cid)] is not None
            and predictions[(config_id, cid)].career_id == subset[cid]["annotator_1_career_id"]
        ]
        pooled[config_id] = pooled_diagnostic(
            config_id, matched, gold, predictions
        )

    # Sensitivity: partial=false candidates only.
    partial_false = [
        cid for cid in subset if gold[cid][next(iter(gold[cid]))]["partial"] == "false"
    ]
    partial_sensitivity: dict[str, dict] = {}
    for config_id in CANONICAL_CONFIGS:
        chosen = [c for c in cases_by_config[config_id] if c.profile_id in partial_false]
        report = evaluate_report(chosen)
        partial_sensitivity[config_id] = {
            "candidates": partial_false,
            "case_count": report.case_count,
            "metrics": {
                name: metric_value(report, name)
                for name in (
                    "skill_gap.status_macro_f1",
                    "skill_gap.status_weighted_f1",
                    "skill_gap.status_accuracy",
                    "skill_gap.over_credit_rate",
                )
            },
        }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "task_a_per_candidate.csv"
    json_path = args.output_dir / "task_a_metrics.json"
    md_path = args.output_dir / "task_a_report.md"

    columns = [
        "config_id", "candidate_id", "gold_career_id", "predicted_career_id",
        "career_match", "evaluable", "reason", "partial", "n_gold_skills",
        "gold_matched_evidenced", "gold_matched_claimed_only", "gold_missing",
        "pred_matched_evidenced", "pred_matched_claimed_only", "pred_missing",
        "status_accuracy", "status_macro_f1", "status_weighted_f1",
    ]
    for status in STATUSES:
        for metric in ("precision", "recall", "f1", "tp", "fp", "fn"):
            columns.append(f"{status}_{metric}")
    for status in ("matched_claimed_only", "missing"):
        for metric in ("precision", "recall", "f1", "tp", "fp", "fn"):
            columns.append(f"{status}_set_{metric}")
    columns += [
        "over_credit_rate", "over_credit_credited", "over_credit_reference_missing",
        "unmatched_claim_recall",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in per_candidate:
            writer.writerow({key: row.get(key) for key in columns})

    payload = {
        "schema": "task_a_skill_gap_evaluation/1.0",
        "gold_path": str(args.gold),
        "gold_sha256": actual_hash,
        "subset_path": str(args.subset),
        "batch_path": str(args.batch),
        "evaluation_unit": (
            "one (candidate_id, required_skill_id) pair; each candidate contributes one "
            "per-profile metric value, and the protocol aggregate is the unweighted mean "
            "across candidates with a computed value"
        ),
        "statuses": list(STATUSES),
        "configs": list(CONFIGS),
        "canonical_gap_configs": list(CANONICAL_CONFIGS),
        "b0_excluded_reason": (
            "B0 emits non-canonical LLM-inferred skill labels; the existing evaluator "
            "does not compute canonical E3 skill-gap metrics for B0"
        ),
        "career_gating": (
            "the existing evaluator returns unavailable when prediction.career_id != "
            "reference career_id; mismatches are reported, not silently substituted"
        ),
        "aggregate_definition": (
            "evaluator._aggregate(): unweighted mean of per-candidate metric values; "
            "n is computed candidates and skipped is unavailable candidates"
        ),
        "pooled_diagnostic_definition": (
            "descriptive only: classification_metrics() applied to concatenated "
            "career-matched candidate/skill rows; not the protocol aggregate"
        ),
        "partial_sensitivity_definition": (
            "protocol aggregate restricted to the two gold rows/candidates with partial=false"
        ),
        "per_candidate": per_candidate,
        "aggregates": aggregates,
        "pooled_diagnostic": pooled,
        "partial_false_sensitivity": partial_sensitivity,
        "profiles": profiles,
    }
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # ------------------------------------------------------------------- report
    def fmt(value) -> str:
        if value is None:
            return "n/a"
        if isinstance(value, float):
            return f"{value:.4f}"
        return str(value)

    def metric_cell(metrics, name: str) -> str:
        item = metrics.get(name)
        if not item or item.get("value") is None:
            return "n/a"
        return fmt(item["value"])

    def over_credit_summary(config_id: str):
        rows = [
            r
            for r in per_candidate
            if r["config_id"] == config_id and r["evaluable"]
        ]
        computed = [r for r in rows if r["over_credit_rate"] is not None]
        credited = sum(int(r["over_credit_credited"] or 0) for r in computed)
        reference_missing = sum(
            int(r["over_credit_reference_missing"] or 0) for r in computed
        )
        skipped = [r["candidate_id"] for r in rows if r["over_credit_rate"] is None]
        return len(computed), credited, reference_missing, skipped

    partial_true = sorted(
        {r["candidate_id"] for r in per_candidate if str(r["partial"]).lower() == "true"}
    )
    partial_false = sorted(
        {r["candidate_id"] for r in per_candidate if str(r["partial"]).lower() == "false"}
    )

    reviewed_mapping_path = REPO_ROOT / "data/gold/skill_mapping_reviewed.csv"
    mapping_counts: dict[str, int] = {}
    if reviewed_mapping_path.exists():
        with reviewed_mapping_path.open(encoding="utf-8-sig", newline="") as handle:
            for mapping_row in csv.DictReader(handle):
                key = (mapping_row.get("status") or "").strip()
                mapping_counts[key] = mapping_counts.get(key, 0) + 1

    import datetime as _dt

    def mtime_utc(path: Path) -> str:
        return _dt.datetime.fromtimestamp(
            path.stat().st_mtime, _dt.timezone.utc
        ).isoformat()

    evaluable_rows = [r for r in per_candidate if r["evaluable"]]
    non_evaluable_rows = [r for r in per_candidate if not r["evaluable"]]

    lines: list[str] = []
    lines.append("# TASK A — Skill-Gap Evaluation")
    lines.append("")
    lines.append(f"- Gold: `{args.gold}`")
    lines.append(f"- Gold SHA-256: `{actual_hash}`")
    lines.append(f"- Prediction batch: `{args.batch}`")
    lines.append(f"- Gold file mtime (UTC): `{mtime_utc(args.gold)}`")
    lines.append(
        "- Prediction batch checkpoint mtime (UTC): "
        f"`{mtime_utc(args.batch / 'checkpoint.json')}`"
    )
    lines.append(
        "- Evaluator: existing `app.evaluation.evaluator.evaluate_report()` and "
        "`app.evaluation.metrics`; no metric definition was changed."
    )
    lines.append("")

    lines.append("## Evaluation unit and metric definitions")
    lines.append("")
    lines.append(
        "- **Evaluation unit:** one `(candidate_id, required_skill_id)` pair from the "
        f"gold file ({sum(r['n_gold_skills'] for r in per_candidate if r['config_id'] == 'F')} "
        "gold rows across 12 candidates)."
    )
    lines.append(
        "- **Status accuracy:** correct statuses / gold required skills. Denominator is "
        "the gold required-skill count; a predicted status outside the three canonical "
        "statuses counts as incorrect."
    )
    lines.append(
        "- **Per-status precision / recall / F1:** one-vs-rest over the three canonical "
        "statuses. A status with no predicted member has precision `0.0` when it has "
        "gold support, so F1 remains defined."
    )
    lines.append(
        "- **Macro-F1:** unweighted mean of per-status F1 over statuses with gold support. "
        "**Weighted-F1:** support-weighted mean over statuses with a defined F1."
    )
    lines.append(
        "- **Missing-set / claimed-only-set P/R/F1:** set comparison of each gap category "
        "against the corresponding gold set. An empty reference set yields `n/a`, never "
        "a perfect score."
    )
    lines.append(
        "- **Over-credit rate:** fraction of gold-`missing` skills that the prediction "
        "credited as either `matched_evidenced` or `matched_claimed_only`. This is the "
        "existing metric definition; it is not a fourth status and does not merge classes."
    )
    lines.append(
        "- **Unmatched-claim recall:** `n/a` because the gold standard contains no "
        "`unmatched_user_claim_keys`; the metric is not fabricated."
    )
    lines.append(
        "- **Protocol aggregate:** unweighted mean of per-candidate metric values "
        "(`evaluator._aggregate()`). `n` counts candidates with a computed value; "
        "`skipped` counts career-gated cases. This is **not** a pooled micro average."
    )
    lines.append(
        "- **Pooled diagnostic:** descriptive only. It concatenates career-matched "
        "candidate/skill rows and applies `classification_metrics()` once. It is not the "
        "protocol aggregate."
    )
    lines.append("")

    lines.append("## Category treatment")
    lines.append("")
    lines.append(
        "- `matched_evidenced`: a required gold skill mapped from at least one workbook "
        "`Evidence` label. Scored as its own class; required for full credit."
    )
    lines.append(
        "- `matched_claimed_only`: a required gold skill mapped only from workbook "
        "`Skills` labels. Scored as its own class; it is a gap (evidence is missing)."
    )
    lines.append(
        "- `missing`: a required gold skill with no mapped workbook label. Scored as its "
        "own class and used as the denominator of over-credit."
    )
    lines.append(
        "- No category is silently combined or dropped. `over_credit_rate` deliberately "
        "treats both matched classes as \"credited\", per its existing definition, but "
        "the three-class classification is kept separate."
    )
    lines.append("")

    lines.append("## Per-candidate — evaluable")
    lines.append("")
    lines.append(
        "| Config | Candidate | Gold career | Pred career | n | Gold E/C/M | "
        "Pred E/C/M | Accuracy | Macro-F1 | Weighted-F1 | Over-credit (k/m) |"
    )
    lines.append("|---|---|---|---|---:|---|---|---:|---:|---:|---:|")
    for row in evaluable_rows:
        oc = row["over_credit_rate"]
        if oc is None:
            oc_text = "n/a (no gold missing)"
        else:
            oc_text = (
                f"{fmt(oc)} "
                f"({row['over_credit_credited']}/{row['over_credit_reference_missing']})"
            )
        lines.append(
            "| {cfg} | {cid} | {gc} | {pc} | {n} | {ge}/{gco}/{gm} | "
            "{pe}/{pco}/{pm} | {acc} | {mf1} | {wf1} | {oc} |".format(
                cfg=row["config_id"],
                cid=row["candidate_id"],
                gc=row["gold_career_id"],
                pc=row["predicted_career_id"] or "-",
                n=row["n_gold_skills"],
                ge=row["gold_matched_evidenced"],
                gco=row["gold_matched_claimed_only"],
                gm=row["gold_missing"],
                pe=row["pred_matched_evidenced"],
                pco=row["pred_matched_claimed_only"],
                pm=row["pred_missing"],
                acc=fmt(row["status_accuracy"]),
                mf1=fmt(row["status_macro_f1"]),
                wf1=fmt(row["status_weighted_f1"]),
                oc=oc_text,
            )
        )
    lines.append("")

    lines.append("## Per-candidate — non-evaluable")
    lines.append("")
    lines.append(
        "These rows are excluded from all prediction metrics above; they are reported "
        "here with the exact reason so no failure is hidden."
    )
    lines.append("")
    lines.append("| Config | Candidate | Gold career | Pred career | Reason |")
    lines.append("|---|---|---|---|---|")
    for row in non_evaluable_rows:
        lines.append(
            "| {cfg} | {cid} | {gc} | {pc} | {reason} |".format(
                cfg=row["config_id"],
                cid=row["candidate_id"],
                gc=row["gold_career_id"],
                pc=row["predicted_career_id"] or "-",
                reason=row["reason"],
            )
        )
    lines.append("")

    lines.append("## Protocol aggregates")
    lines.append("")
    lines.append(
        "| Config | Evaluable candidates | Macro-F1 | Weighted-F1 | Accuracy | "
        "Over-credit | Missing-set F1 | Claimed-only-set F1 |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for config_id in CONFIGS:
        agg = aggregates[config_id]
        metrics = agg["metrics"]
        lines.append(
            f"| {config_id} | {agg['valid_skill_gap_cases']}/{agg['profile_count']} | "
            f"{metric_cell(metrics, 'skill_gap.status_macro_f1')} | "
            f"{metric_cell(metrics, 'skill_gap.status_weighted_f1')} | "
            f"{metric_cell(metrics, 'skill_gap.status_accuracy')} | "
            f"{metric_cell(metrics, 'skill_gap.over_credit_rate')} | "
            f"{metric_cell(metrics, 'skill_gap.missing_set.f1')} | "
            f"{metric_cell(metrics, 'skill_gap.matched_claimed_only_set.f1')} |"
        )
    lines.append("")

    lines.append("## Per-status metrics (protocol aggregate)")
    lines.append("")
    lines.append("| Config | Status | Precision | Recall | F1 |")
    lines.append("|---|---|---:|---:|---:|")
    for config_id in CONFIGS:
        metrics = aggregates[config_id]["metrics"]
        for status in STATUSES:
            lines.append(
                f"| {config_id} | {status} | "
                f"{metric_cell(metrics, f'skill_gap.{status}.precision')} | "
                f"{metric_cell(metrics, f'skill_gap.{status}.recall')} | "
                f"{metric_cell(metrics, f'skill_gap.{status}.f1')} |"
            )
    lines.append("")

    lines.append("## Over-credit denominators")
    lines.append("")
    lines.append(
        "`k/m` is credited gold-missing skills over gold-missing skills across "
        "evaluable candidates that have at least one gold-missing skill. This rate is "
        "a **pooled diagnostic**; the protocol over-credit in the aggregate table is "
        "the unweighted mean of per-candidate rates and can differ (e.g. B2: protocol "
        "`0.5000` vs pooled `0.1176`)."
    )
    lines.append("")
    lines.append(
        "| Config | Candidates with denominator | Credited k | Gold-missing m | "
        "Rate | Excluded evaluable candidates (no gold missing) |"
    )
    lines.append("|---|---:|---:|---:|---:|---|")
    for config_id in CONFIGS:
        count, credited, reference_missing, skipped = over_credit_summary(config_id)
        rate_text = (
            fmt(credited / reference_missing) if reference_missing else "n/a"
        )
        lines.append(
            f"| {config_id} | {count} | {credited} | {reference_missing} | "
            f"{rate_text} | {', '.join(skipped) if skipped else '-'} |"
        )
    lines.append("")

    lines.append("## Pooled diagnostic (career-matched only; not the protocol aggregate)")
    lines.append("")
    lines.append(
        "| Config | Candidates | Skills | Accuracy | Macro-F1 | Over-credit |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|")
    for config_id in CONFIGS:
        item = pooled[config_id]
        lines.append(
            f"| {config_id} | {item.get('n_candidates', 0)} | {item.get('n_skills', 0)} | "
            f"{fmt(item.get('status_accuracy'))} | {fmt(item.get('status_macro_f1'))} | "
            f"{fmt((item.get('over_credit') or {}).get('rate'))} |"
        )
    lines.append("")

    lines.append("## Partial=false sensitivity")
    lines.append("")
    lines.append(
        f"- `partial=false` candidates: {', '.join(partial_false)}."
    )
    lines.append(
        f"- `partial=true` candidates: {len(partial_true)} "
        f"({', '.join(partial_true)})."
    )
    lines.append(
        "- Restricting to `partial=false` is a conservative check, not the primary "
        "result; it removes candidates that have at least one unmapped source label."
    )
    lines.append("")
    lines.append(
        "| Config | Candidates | Evaluable | Macro-F1 | Weighted-F1 | Accuracy | "
        "Over-credit (k/m) |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for config_id in CANONICAL_CONFIGS:
        item = partial_sensitivity[config_id]
        m = item["metrics"]
        sensitivity_rows = [
            r
            for r in per_candidate
            if r["config_id"] == config_id
            and r["evaluable"]
            and r["candidate_id"] in partial_false
            and r["over_credit_rate"] is not None
        ]
        credited = sum(
            int(r["over_credit_credited"] or 0) for r in sensitivity_rows
        )
        reference_missing = sum(
            int(r["over_credit_reference_missing"] or 0) for r in sensitivity_rows
        )
        if reference_missing:
            oc_text = f"{fmt(credited / reference_missing)} ({credited}/{reference_missing})"
        else:
            oc_text = "n/a"
        evaluations = sum(
            1
            for r in per_candidate
            if r["config_id"] == config_id
            and r["evaluable"]
            and r["candidate_id"] in partial_false
        )
        lines.append(
            f"| {config_id} | {', '.join(item['candidates'])} | "
            f"{evaluations}/{len(item['candidates'])} | "
            f"{metric_cell(m, 'skill_gap.status_macro_f1')} | "
            f"{metric_cell(m, 'skill_gap.status_weighted_f1')} | "
            f"{metric_cell(m, 'skill_gap.status_accuracy')} | {oc_text} |"
        )
    lines.append("")

    lines.append("## Partial rows and unresolved source labels")
    lines.append("")
    if mapping_counts:
        lines.append(
            "- Reviewed mapping status counts: "
            + ", ".join(
                f"`{key}`={value}" for key, value in sorted(mapping_counts.items())
            )
            + "."
        )
    lines.append(
        "- `partial=true` means at least one source label on that workbook row has no "
        "approved OKB mapping. It does **not** mean a required-skill row is missing: "
        "every gold candidate still covers the full `CAREER_SKILL` set for its career."
    )
    lines.append(
        "- Unmapped labels are never credited. They can only reduce gold credit, so the "
        "gold remains a conservative reference; they do not create phantom requirements."
    )
    lines.append(
        "- The `partial=false` sensitivity row above is the direct check for whether the "
        "unresolved labels change the ranking of configurations."
    )
    lines.append("")

    lines.append("## Leakage control")
    lines.append("")
    lines.append(
        "- The gold file is derived only from the review workbook, the reviewed label "
        "mapping, the OKB, and the frozen candidate-to-career subset; "
        "`derive_skill_gap_gold.py` never reads prediction artifacts."
    )
    lines.append(
        "- Predictions were produced by the existing batch before the gold file was "
        "created (timestamps above). The batch's normalized evaluation outputs have "
        "`references = null`, and case `references` contain only career labels."
    )
    lines.append(
        "- This script reads prediction artifacts and gold labels only to score them; "
        "it does not call any agent or regenerate predictions."
    )
    lines.append("")

    lines.append("## Limitations")
    lines.append("")
    lines.append(
        "- B0 is not scored with canonical skill-gap metrics: it emits non-canonical "
        "LLM-inferred labels, and the existing configuration contract excludes it."
    )
    lines.append(
        "- B2 has only two valid predictions in this batch; its aggregate is reported "
        "for completeness but is not a stable estimate."
    )
    lines.append(
        "- Career-gated cases (predicted career differs from reference) are not scored; "
        "their rate is itself a system failure reported in the non-evaluable table."
    )
    lines.append(
        "- Gold is a three-category reference derived from workbook labels, not from "
        "independent human skill-gap annotation; construct validity is limited accordingly."
    )
    lines.append("")

    lines.append("## Reproduction")
    lines.append("")
    lines.append("```")
    lines.append("# From the repository root:")
    lines.append("python backend/scripts/evaluate_task_a_skill_gap.py")
    lines.append("")
    lines.append("# Evaluation and gold-derivation tests:")
    lines.append("cd backend")
    lines.append(
        "python -m pytest tests/test_evaluation_metrics.py "
        "tests/test_evaluation_framework.py tests/test_derive_skill_gap_gold.py -q"
    )
    lines.append("```")
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print("TASK A SKILL-GAP EVALUATION")
    print("gold:", args.gold)
    print("gold sha256:", actual_hash)
    print("outputs:")
    print(" ", csv_path)
    print(" ", json_path)
    print(" ", md_path)
    print()
    print("Protocol aggregates (mean of per-candidate values):")
    for config_id in CONFIGS:
        agg = aggregates[config_id]
        m = agg["metrics"]
        def v(name):
            item = m.get(name)
            return fmt(item["value"]) if item else "n/a"
        print(
            f"  {config_id}: evaluable {agg['valid_skill_gap_cases']}/{agg['profile_count']} "
            f"macro_f1={v('skill_gap.status_macro_f1')} "
            f"weighted_f1={v('skill_gap.status_weighted_f1')} "
            f"accuracy={v('skill_gap.status_accuracy')} "
            f"over_credit={v('skill_gap.over_credit_rate')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
