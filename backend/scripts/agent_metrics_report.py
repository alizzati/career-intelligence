"""Offline per-agent evaluation report for a saved ablation run (B0/B2/B3/F).

It re-evaluates the predictions already stored in ``cases/*.json`` with the
repository's own evaluator (``app.evaluation.evaluator``). No LLM call, no
database connection, no network.

Usage (from ``backend/``):

    python -m scripts.agent_metrics_report artifacts/experiments/candidate_batches/<run_id>
    python -m scripts.agent_metrics_report <run_dir> --annotator annotator_2 --csv per_agent.csv
    python -m scripts.agent_metrics_report <run_dir> --only A-Data_Analyst-1 --only SoftwareIzz

What is (and is not) computed
-----------------------------
* career          Hit@1, Hit@3, MRR, nDCG@3, tie@3, plus derived P@3 and R@3
                  (needs the annotator career label stored in each case).
* skill_gap       status F1 / per-status P-R-F1 / over-credit. These need an
                  independent gold ``SkillGapReference``. None exists in the
                  repo, so they are reported as NOT AVAILABLE (never invented).
* roadmap         coverage, unsupported-item rate, grounding rate, status and
                  action consistency. These use the system's own skill-gap output
                  as reference (internal consistency, not accuracy).
* verification    pass / revision metrics. Detection recall, precision and FPR
                  need fault-injection labels, which do not exist yet.
* traceability    L1/L2/L3 lineage, evidence lineage, gap-item lineage, using a
                  KB reference built from the OKB workbook.
* profile agent   No metric code or gold labels exist (spec E1). Not computed.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import openpyxl  # noqa: E402

from app.evaluation.evaluator import evaluate_report  # noqa: E402
from app.evaluation.schemas import (  # noqa: E402
    CareerRelevanceLabel,
    EvaluationCase,
    EvaluationReferences,
    KbReference,
    RecommendationReference,
    SkillGapReference,
    SkillStatusLabel,
)

DEFAULT_OKB = REPO_ROOT / "data/occupational_knowledge_base_verified_v1_0.xlsx"
CONFIG_ORDER = ("B0", "B2", "B3", "F")
AGENTS = (
    ("career", "Career agent (recommendation)"),
    ("skill_gap", "Skill-gap agent"),
    ("roadmap", "Roadmap agent"),
    ("verification", "Verification agent"),
    ("traceability", "Traceability (KB lineage)"),
    ("operational", "Operational"),
)
# Metrics reported as headline numbers per agent (others stay in the CSV).
HEADLINE = {
    "career": ["career.hit_at_1", "career.hit_at_3", "career.mrr", "career.ndcg_at_3", "career.tie_at_3"],
    "skill_gap": ["skill_gap.status_macro_f1", "skill_gap.status_accuracy", "skill_gap.over_credit_rate"],
    "roadmap": ["roadmap.coverage", "roadmap.unsupported_item_rate", "roadmap.grounding_rate",
                "roadmap.status_consistency", "roadmap.action_consistency"],
    "verification": ["verification.outcome_pass", "verification.revision_triggered",
                     "verification.revision_count", "verification.resolution",
                     "verification.detection_recall", "verification.detection_precision",
                     "verification.false_positive_rate"],
    "traceability": ["traceability.recommendation_l1_rate", "traceability.recommendation_l2_rate",
                     "traceability.recommendation_l3_rate", "traceability.evidence_lineage_rate",
                     "traceability.gap_item_lineage_rate"],
    "operational": ["operational.failure", "operational.revision_count"],
}


def build_kb_reference(workbook: Path) -> KbReference:
    """KB lineage reference from the OKB workbook (not from any CV or system output)."""
    wb = openpyxl.load_workbook(workbook, read_only=True, data_only=True)

    def rows(name: str) -> list[dict]:
        data = list(wb[name].iter_rows(values_only=True))
        header = [str(h) for h in data[0]]
        return [dict(zip(header, r)) for r in data[1:] if any(c is not None for c in r)]

    careers = [r["career_id"] for r in rows("CAREER")]
    skills = [r["skill_id"] for r in rows("SKILL")]
    required: dict[str, list[str]] = defaultdict(list)
    for r in rows("CAREER_SKILL"):
        if r["skill_id"] not in required[r["career_id"]]:
            required[r["career_id"]].append(r["skill_id"])
    return KbReference(
        canonical_career_ids=careers,
        required_skill_ids_by_career={c: required[c] for c in careers if c in required},
        known_skill_ids=skills,
    )


GOLD_STATUSES = ("matched_evidenced", "matched_claimed_only", "missing")


def write_gold_template(run_dir: Path, annotator: str, okb: Path, kb: KbReference, out: Path, only: set[str]) -> int:
    """CSV the researcher fills in: one row per (CV, required skill of the annotator's career).

    Deliberately excludes any system prediction so the annotator is not biased.
    """
    names = {}
    wb = openpyxl.load_workbook(okb, read_only=True, data_only=True)
    for r in list(wb["SKILL"].iter_rows(values_only=True))[1:]:
        names[r[0]] = r[1]
    count = 0
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["candidate_id", "career_id", "skill_id", "skill_name", "gold_status"])
        for path in sorted((run_dir / "cases").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            cid = data.get("candidate_id") or path.stem
            if only and cid not in only:
                continue
            career_id = ((data.get("references") or {}).get(annotator) or {}).get("career_id")
            for skill_id in kb.required_skill_ids_by_career.get(career_id, []):
                writer.writerow([cid, career_id, skill_id, names.get(skill_id, ""), ""])
                count += 1
    return count


def load_gold(path: Path) -> dict[str, SkillGapReference]:
    """Read the filled template; rows with an empty gold_status are ignored."""
    grouped: dict[str, dict] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            status = (row.get("gold_status") or "").strip()
            if not status:
                continue
            if status not in GOLD_STATUSES:
                raise SystemExit(f"Invalid gold_status {status!r} for {row['candidate_id']}/{row['skill_id']}; "
                                 f"use one of {GOLD_STATUSES}")
            entry = grouped.setdefault(row["candidate_id"], {"career_id": row["career_id"], "labels": []})
            entry["labels"].append(SkillStatusLabel(skill_id=row["skill_id"], status=status))
    return {
        cid: SkillGapReference(profile_id=cid, career_id=v["career_id"], required_skill_status=v["labels"])
        for cid, v in grouped.items()
    }


def load_cases(run_dir: Path, annotator: str, kb: KbReference, only: set[str],
               gold: dict[str, SkillGapReference] | None = None) -> list[EvaluationCase]:
    case_dir = run_dir / "cases"
    if not case_dir.is_dir():
        raise SystemExit(f"No cases/ folder in {run_dir}. Pass a candidate_batches/<run_id> directory.")
    cases: list[EvaluationCase] = []
    for path in sorted(case_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        candidate_id = data.get("candidate_id") or path.stem
        if only and candidate_id not in only:
            continue
        label = (data.get("references") or {}).get(annotator) or {}
        career_id = label.get("career_id")
        for config_id, payload in (data.get("configurations") or {}).items():
            normalized = payload.get("normalized_evaluation_output")
            if not normalized:
                continue
            normalized = dict(normalized)
            normalized["profile_id"] = candidate_id
            normalized["references"] = EvaluationReferences(
                recommendation=RecommendationReference(
                    profile_id=candidate_id,
                    labels=[CareerRelevanceLabel(career_id=career_id, relevance=1)] if career_id else [],
                ),
                skill_gap=(gold or {}).get(candidate_id),
                kb=kb,
            ).model_dump()
            cases.append(EvaluationCase.model_validate(normalized))
    if not cases:
        raise SystemExit("No evaluable cases found (check --only and the run directory).")
    return cases


def _fmt(metric) -> str:
    if metric is None:
        return "n/a"
    if metric.status != "computed" or metric.value is None:
        return "n/a"
    return f"{metric.value:.3f}" + (f" (n={metric.n})" if metric.n else "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent_metrics_report", description=__doc__.split("\n")[0])
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--annotator", default="annotator_1", choices=["annotator_1", "annotator_2"])
    parser.add_argument("--okb-workbook", type=Path, default=DEFAULT_OKB)
    parser.add_argument("--only", action="append", default=[], metavar="CANDIDATE_ID",
                        help="Restrict to these candidate ids (repeatable).")
    parser.add_argument("--csv", type=Path, default=None, help="Write every metric (long format) to CSV.")
    parser.add_argument("--write-gold-template", type=Path, default=None, metavar="CSV",
                        help="Write the skill-gap annotation template and exit.")
    parser.add_argument("--skill-gap-gold", type=Path, default=None, metavar="CSV",
                        help="Filled template with gold_status; enables skill_gap metrics (B3 and F).")
    args = parser.parse_args(argv)

    kb = build_kb_reference(args.okb_workbook)
    if args.write_gold_template:
        n = write_gold_template(args.run_dir, args.annotator, args.okb_workbook, kb, args.write_gold_template, set(args.only))
        print(f"Template written: {args.write_gold_template} ({n} rows). Fill gold_status with: {', '.join(GOLD_STATUSES)}")
        return 0
    gold = load_gold(args.skill_gap_gold) if args.skill_gap_gold else None
    cases = load_cases(args.run_dir, args.annotator, kb, set(args.only), gold)
    by_config: dict[str, list[EvaluationCase]] = defaultdict(list)
    for case in cases:
        by_config[case.config_id].append(case)
    configs = [c for c in CONFIG_ORDER if c in by_config] + [c for c in by_config if c not in CONFIG_ORDER]
    reports = {c: evaluate_report(by_config[c]) for c in configs}

    print(f"Run: {args.run_dir}   annotator: {args.annotator}")
    print("Cases per config: " + ", ".join(
        f"{c}={r.case_count} (completed {r.completed_case_count}, failed {r.failed_case_count})"
        for c, r in reports.items()))

    csv_rows = []
    for prefix, title in AGENTS:
        print(f"\n== {title} ==")
        names = HEADLINE[prefix]
        width = max(len(n) for n in names) + 2
        print(f"{'metric':<{width}}" + "".join(f"{c:>16}" for c in configs))
        for name in names:
            print(f"{name:<{width}}" + "".join(f"{_fmt(reports[c].metrics.get(name)):>16}" for c in configs))
        if prefix == "career":
            # P@3 / R@3 are exact functions of Hit@3 because each CV has one relevant career.
            row = f"{'career.precision_at_3*':<{width}}"
            row2 = f"{'career.recall_at_3*':<{width}}"
            for c in configs:
                m = reports[c].metrics.get("career.hit_at_3")
                ok = m is not None and m.status == "computed" and m.value is not None
                row += f"{(m.value / 3 if ok else float('nan')):>16.3f}"
                row2 += f"{(m.value if ok else float('nan')):>16.3f}"
            print(row)
            print(row2)
            print("  * derived: with one relevant career per CV, P@3 = Hit@3/3 and R@3 = Hit@3.")
        if prefix == "skill_gap":
            print("  n/a = no gold labels supplied (none exist in the repo). Use --write-gold-template, fill it, then --skill-gap-gold.")
        if prefix == "verification":
            print("  detection_* need fault-injection labels (injector not implemented yet).")
        for c in configs:
            for name, metric in reports[c].metrics.items():
                if name.startswith(prefix + "."):
                    csv_rows.append({"config": c, "agent": prefix, "metric": name,
                                     "status": metric.status, "value": metric.value, "n": metric.n,
                                     "reason": metric.reason or ""})

    print("\n== Profile agent (extraction / normalization) ==\n  Not computed: spec E1 exists but there is no metric code and "
          "the workbook's 'Candidate Skill ID' column is all N/A (no gold).")

    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["config", "agent", "metric", "status", "value", "n", "reason"])
            writer.writeheader()
            writer.writerows(csv_rows)
        print(f"\nCSV written: {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())