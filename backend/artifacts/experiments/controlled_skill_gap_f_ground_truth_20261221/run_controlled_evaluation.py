#!/usr/bin/env python
"""Controlled Configuration F Skill-Gap Agent evaluation with GT career targets.

This script performs new, controlled inference. It does NOT use the Career
Recommendation Agent, and it does not use any historical predicted career. For
each of the 22 CVs it:

1. verifies exact CV/candidate/career/GT identity;
2. fixes the target career from the approved ground truth;
3. uses the frozen OKB snapshot for required canonical skills;
4. runs the existing ProfileAgent and SkillGapAgent under Configuration F;
5. aligns exact canonical skill IDs to GT rows; and
6. writes metrics and audit artifacts.

No implementation, prompt, taxonomy, ground-truth, OKB, or historical artifact
is modified. All writes are confined to this script's output directory.
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import datetime as dt
import hashlib
import importlib.metadata as md
import json
import logging
import os
import platform
import re
import subprocess
import sys
import time
import uuid
import warnings
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

OUT_DIR = Path(__file__).resolve().parent
REPO_ROOT = OUT_DIR.parents[3]
BACKEND_ROOT = REPO_ROOT / "backend"

# Safety: this experiment may write only to the isolated E2E database. The
# process-level override is applied before any app module can construct an
# engine. No secret value is printed or persisted.
EXPECTED_DB_NAME = "career_intelligence_e2e_test"
EXPECTED_DB_HOST = "localhost"
EXPECTED_DB_PORT = "5433"
EXPECTED_DB_OPT_IN = "career_intelligence_e2e_test"
if os.environ.get("CAREER_DB_URL", "").strip():
    raise SystemExit("CAREER_DB_URL must be unset before controlled inference")
if os.environ.get("CAREER_E2E_ISOLATED_DB_OK", "") != EXPECTED_DB_OPT_IN:
    raise SystemExit("isolated-database opt-in is required before controlled inference")
if os.environ.get("CAREER_DB_HOST", "").strip().lower() != EXPECTED_DB_HOST:
    raise SystemExit("CAREER_DB_HOST must be localhost before controlled inference")
if os.environ.get("CAREER_DB_PORT", "").strip() != EXPECTED_DB_PORT:
    raise SystemExit("CAREER_DB_PORT must be 5433 before controlled inference")
os.environ["CAREER_DB_NAME"] = EXPECTED_DB_NAME

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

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

from app.agents.llm_client import GeminiClient
from app.agents.profile_agent import EXTRACTION_SYSTEM_PROMPT, EXTRACTION_MAX_TOKENS, ProfileAgent
from app.agents.skill_gap_agent import (
    NARRATIVE_SYSTEM_PROMPT,
    LLM_MAX_TOKENS as NARRATIVE_MAX_TOKENS,
    SkillGapAgent,
)
from app.evaluation.batch_runner import PacedRetryLLMClient
from app.evaluation.configurations import (
    FROZEN_MAX_VERIFICATION_REVISIONS,
    assert_frozen_revision_limit,
    get_configuration,
)
from app.evaluation.okb_snapshot import VIEW_SCHEMA
from app.evaluation.runner import OkbSnapshot
from app.services.cv_text_extraction_service import CVTextExtractor
from app.services.evidence_acceptance_service import EVIDENCE_SEMANTIC_SYSTEM_PROMPT
from app.services.pii_redaction_service import redact_pii

MODEL = "gemini-3.5-flash-lite"
CONFIG_ID = "F"
RUN_ID = "controlled-skill-gap-f-gt-20261221"
PROTOCOL = "controlled-skill-gap/ground-truth-career/1.0"
MINIMUM_REQUEST_INTERVAL_SECONDS = 3.0
MAX_RETRIES = 4
BACKOFF_BASE_SECONDS = 2.0
BACKOFF_MAX_SECONDS = 30.0
HISTORICAL_TIMEOUT_SECONDS = 300.0
LABELS = ["matched_evidenced", "matched_claimed_only", "missing"]
GT_TO_AGENT = {
    "matched_evidence": "matched_evidenced",
    "claim_only": "matched_claimed_only",
    "missing": "missing",
}
UNMATCHED_CATEGORY = "unmatched_user_claims"
ZERO_DIVISION_POLICY = (
    "scikit-learn zero_division=0 for reported metrics. A separate diagnostic pass uses "
    "zero_division=np.nan to mark undefined per-class metrics; undefined values are never "
    "reported as genuine zero performance."
)

GT_REL = Path("data/ground_truth/Skill_Classification.xlsx")
PROFILES_REL = Path("data/ground_truth/Candidate_Profiles_Data.xlsx")
HISTORICAL_REL = Path(
    "backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951"
)
CW_A_REL = Path("docs/experiments/ABLATION_CV_SUBSET_NEW_12CV_20261221.csv")
CW_B_REL = Path("docs/experiments/ABLATION_CV_SUBSET_ANOTHER_10CV_20261221.csv")
SNAPSHOT_REL = HISTORICAL_REL / (
    "dataset_b/F/run_records/_snapshots/ablation22-b-F-20261221-010951.json"
)
SNAPSHOT_A_REL = HISTORICAL_REL / (
    "dataset_a/F/run_records/_snapshots/ablation22-a-F-20261221-010951.json"
)
HISTORICAL_MANIFEST_REL = HISTORICAL_REL / "experiment_manifest.json"

EXPECTED_GT_HASH = "1f145e45a401015dc703369e4617b27734380183c013d939ace385f5df28b122"
EXPECTED_PROFILES_HASH = "3c7e557ef1f561327706a1bad4f9c3231624952bf6e91587ce9ec1d7e4a7b3ca"
EXPECTED_HISTORICAL_MANIFEST_HASH = (
    "633f1d447f0cede6812c01610c809ef690ce28ad0f91807e4517372fc3cde902"
)
EXPECTED_SNAPSHOT_FINGERPRINT = (
    "394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5"
)
EXPECTED_SNAPSHOT_ID = "okb-394ceb4c48467937"

SOURCE_CODE_FILES = [
    "backend/app/agents/profile_agent.py",
    "backend/app/agents/skill_gap_agent.py",
    "backend/app/agents/skill_gap_grounding.py",
    "backend/app/agents/llm_client.py",
    "backend/app/agents/evidence_acceptance_service.py",
    "backend/app/services/skill_gap_service.py",
    "backend/app/services/career_fit_service.py",
    "backend/app/services/evidence_acceptance_service.py",
    "backend/app/evaluation/configurations.py",
    "backend/app/evaluation/okb_snapshot.py",
]

SENSITIVE_ENV_KEYS = (
    "GEMINI_API_KEY",
    "CAREER_DB_PASSWORD",
    "CAREER_DB_URL",
    "GOOGLE_API_KEY",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def sensitive_values() -> tuple[str, ...]:
    values = []
    for key in SENSITIVE_ENV_KEYS:
        value = os.environ.get(key, "").strip()
        if value:
            values.append(value)
    return tuple(values)


SENSITIVE = sensitive_values()


def sanitize(value: Any) -> Any:
    if isinstance(value, str):
        result = value
        for secret in SENSITIVE:
            result = result.replace(secret, "[REDACTED]")
        return result
    if isinstance(value, dict):
        return {str(k): sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [sanitize(v) for v in value]
    return value


def jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return jsonable(dataclasses.asdict(value))
    if hasattr(value, "model_dump"):
        return jsonable(value.model_dump(mode="json"))
    return str(value)


def atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(sanitize(jsonable(payload)), handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not fieldnames:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: sanitize(jsonable(v)) for k, v in row.items()})


def git_output(args: list[str]) -> str:
    try:
        return subprocess.check_output(
            ["git", *args], cwd=REPO_ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return ""


def git_state() -> dict[str, Any]:
    status = git_output(["status", "--porcelain=v1"])
    return {
        "commit": git_output(["rev-parse", "HEAD"]),
        "dirty": bool(status),
        "status_lines": status.splitlines() if status else [],
    }


def md_table(headers: list[str], rows: Iterable[Iterable[Any]]) -> str:
    lines = ["| " + " | ".join(str(h) for h in headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        cells = [str(v).replace("|", "\\|").replace("\n", " ") for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def fmt(value: Any, digits: int = 4) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (float, np.floating)):
        return f"{float(value):.{digits}f}"
    return str(value)


def safe_key(candidate_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", candidate_id)[:120]


class JsonlLogger:
    def __init__(self, path: Path):
        self.path = path
        self.counter = 0

    def log(self, event: dict[str, Any]) -> None:
        self.counter += 1
        payload = {"event_index": self.counter, "timestamp_utc": utc_now(), **jsonable(event)}
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(sanitize(payload), ensure_ascii=False, sort_keys=True) + "\n")


class LoggedLLMClient:
    """Observes logical LLM calls without retaining prompt or response content."""

    def __init__(self, wrapped: PacedRetryLLMClient, logger: JsonlLogger):
        self.wrapped = wrapped
        self.logger = logger
        self.stage_hashes = {
            sha256_text(EXTRACTION_SYSTEM_PROMPT): "profile_extraction",
            sha256_text(NARRATIVE_SYSTEM_PROMPT): "skill_gap_narrative",
            sha256_text(EVIDENCE_SEMANTIC_SYSTEM_PROMPT): "evidence_semantic",
        }

    def __getattr__(self, name: str) -> Any:
        return getattr(self.wrapped, name)

    def complete_json(self, system: str, user: str, max_tokens: int = 2000) -> dict:
        system_hash = sha256_text(system)
        event = {
            "event": "llm_call_started",
            "stage": self.stage_hashes.get(system_hash, "unknown"),
            "system_sha256": system_hash,
            "user_sha256": sha256_text(user),
            "max_tokens": max_tokens,
        }
        self.logger.log(event)
        started = dt.datetime.now(dt.timezone.utc)
        try:
            result = self.wrapped.complete_json(system=system, user=user, max_tokens=max_tokens)
            elapsed = (dt.datetime.now(dt.timezone.utc) - started).total_seconds()
            self.logger.log({
                "event": "llm_call_succeeded",
                "stage": event["stage"],
                "elapsed_seconds": round(elapsed, 3),
                "retries": self.wrapped.last_call_retry_count,
                "response_keys": sorted(result.keys()) if isinstance(result, dict) else [],
            })
            return result
        except Exception as exc:
            elapsed = (dt.datetime.now(dt.timezone.utc) - started).total_seconds()
            self.logger.log({
                "event": "llm_call_failed",
                "stage": event["stage"],
                "elapsed_seconds": round(elapsed, 3),
                "retries": self.wrapped.last_call_retry_count,
                "error_type": type(exc).__name__,
                "error_code": getattr(exc, "code", None),
                "error_status": getattr(exc, "status", None),
                "error": sanitize(str(exc)[:500]),
            })
            raise


@contextmanager
def synthetic_user_scope(engine: Any, cv_sha256: str, event_log: JsonlLogger):
    from app.services import user_service as us
    from scripts.manual_validation import _cleanup_synthetic_user

    unique = uuid.uuid4().hex
    email = f"controlled_{cv_sha256[:12]}_{unique}@example.invalid"
    user = us.create_user(email, "Controlled Evaluation Synthetic User")
    event_log.log({"event": "synthetic_user_created", "user_id": user.user_id})
    try:
        yield user.user_id
    finally:
        ok, details = _cleanup_synthetic_user(engine, user.user_id)
        event_log.log({
            "event": "synthetic_user_cleanup",
            "user_id": user.user_id,
            "verified": bool(ok),
            "details": jsonable(details),
        })
        if not ok:
            raise RuntimeError("synthetic user cleanup verification failed")


def load_preflight(logger: logging.Logger) -> dict[str, Any]:
    gt_path = REPO_ROOT / GT_REL
    profiles_path = REPO_ROOT / PROFILES_REL
    historical_dir = REPO_ROOT / HISTORICAL_REL
    historical_manifest_path = historical_dir / HISTORICAL_MANIFEST_REL.name
    snapshot_path = REPO_ROOT / SNAPSHOT_REL
    snapshot_a_path = REPO_ROOT / SNAPSHOT_A_REL
    cw_a_path = REPO_ROOT / CW_A_REL
    cw_b_path = REPO_ROOT / CW_B_REL
    script_path = Path(__file__).resolve()

    source_hashes = {
        rel(gt_path): sha256_file(gt_path),
        rel(profiles_path): sha256_file(profiles_path),
        rel(historical_manifest_path): sha256_file(historical_manifest_path),
        rel(snapshot_path): sha256_file(snapshot_path),
        rel(snapshot_a_path): sha256_file(snapshot_a_path),
        rel(cw_a_path): sha256_file(cw_a_path),
        rel(cw_b_path): sha256_file(cw_b_path),
        rel(script_path): sha256_file(script_path),
    }
    for path_rel, expected in (
        (rel(gt_path), EXPECTED_GT_HASH),
        (rel(profiles_path), EXPECTED_PROFILES_HASH),
        (rel(historical_manifest_path), EXPECTED_HISTORICAL_MANIFEST_HASH),
    ):
        if source_hashes[path_rel] != expected:
            raise RuntimeError(f"source hash mismatch for {path_rel}")

    snapshot_payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    snapshot_a_payload = json.loads(snapshot_a_path.read_text(encoding="utf-8"))
    if snapshot_payload != snapshot_a_payload:
        raise RuntimeError("dataset_a and dataset_b F snapshots differ")
    snapshot = OkbSnapshot(**snapshot_payload)
    if snapshot.fingerprint != EXPECTED_SNAPSHOT_FINGERPRINT:
        raise RuntimeError("OKB snapshot fingerprint mismatch")
    if snapshot.snapshot_id != EXPECTED_SNAPSHOT_ID:
        raise RuntimeError("OKB snapshot id mismatch")
    if snapshot.views.get("schema") != VIEW_SCHEMA:
        raise RuntimeError("OKB snapshot view schema mismatch")
    retrieval = snapshot.retrieval()

    gt = pd.read_excel(gt_path, sheet_name="Skill Classification", dtype=str, keep_default_na=False)
    gt.columns = [str(c).strip() for c in gt.columns]
    required_gt_columns = [
        "CV Filename", "Candidate Name", "Candidate ID", "Career ID", "Career Name",
        "Skill ID", "Skill Name", "Classification", "CV Section", "Source Text",
        "Evidence Explanation",
    ]
    missing = [c for c in required_gt_columns if c not in gt.columns]
    if missing:
        raise RuntimeError(f"workbook missing columns: {missing}")
    gt["Classification"] = gt["Classification"].str.strip()
    unknown = sorted(set(gt["Classification"]) - set(GT_TO_AGENT))
    if unknown:
        raise RuntimeError(f"unmapped ground-truth labels: {unknown}")
    gt["_eval_key"] = (
        gt["CV Filename"] + "|" + gt["Candidate ID"] + "|" + gt["Career ID"] + "|" + gt["Skill ID"]
    )
    if gt.duplicated("_eval_key").any():
        raise RuntimeError("duplicate CV+candidate+career+skill ground-truth keys")
    if gt.duplicated(["CV Filename", "Skill ID"]).any():
        raise RuntimeError("duplicate CV+Skill ID ground-truth rows")
    gt["agent_label"] = gt["Classification"].map(GT_TO_AGENT)

    cw_a = pd.read_csv(cw_a_path, dtype=str, keep_default_na=False)
    cw_b = pd.read_csv(cw_b_path, dtype=str, keep_default_na=False)
    cw_a["dataset"] = "dataset_a"
    cw_b["dataset"] = "dataset_b"
    crosswalk = pd.concat([cw_a, cw_b], ignore_index=True)
    crosswalk.columns = [str(c).strip() for c in crosswalk.columns]
    if crosswalk["workbook_file"].duplicated().any():
        raise RuntimeError("duplicate CV filename in crosswalk")
    if len(crosswalk) != 22:
        raise RuntimeError(f"expected 22 crosswalk CVs, found {len(crosswalk)}")

    profiles = pd.read_excel(
        profiles_path, sheet_name="Candidates Overview", header=2, dtype=str, keep_default_na=False
    )
    profiles.columns = [str(c).strip() for c in profiles.columns]
    if profiles["file"].duplicated().any():
        raise RuntimeError("duplicate file in Candidate_Profiles_Data.xlsx")
    profile_by_file = dict(zip(profiles["file"], profiles.to_dict("records")))

    gt_by_cv = {cv: group for cv, group in gt.groupby("CV Filename", sort=False)}
    if set(gt_by_cv) != set(crosswalk["workbook_file"]):
        raise RuntimeError("GT and crosswalk CV sets differ")

    cases: list[dict[str, Any]] = []
    for order, cw in enumerate(crosswalk.to_dict("records"), start=1):
        cv_filename = str(cw["workbook_file"])
        gt_group = gt_by_cv[cv_filename]
        gt_career_ids = sorted(set(gt_group["Career ID"]))
        if len(gt_career_ids) != 1:
            raise RuntimeError(f"unstable GT career for {cv_filename}: {gt_career_ids}")
        gt_career_id = gt_career_ids[0]
        cw_career_id = str(cw["annotator_1_career_id"])
        cw_career_id_2 = str(cw["annotator_2_career_id"])
        if not (gt_career_id == cw_career_id == cw_career_id_2):
            raise RuntimeError(f"career identity mismatch for {cv_filename}")
        gt_candidate_id = str(gt_group["Candidate ID"].iloc[0])
        gt_candidate_name = str(gt_group["Candidate Name"].iloc[0])
        gt_career_name = str(gt_group["Career Name"].iloc[0])
        if len(set(gt_group["Candidate ID"])) != 1 or len(set(gt_group["Candidate Name"])) != 1:
            raise RuntimeError(f"unstable GT candidate identity for {cv_filename}")
        if gt_career_name != str(cw["annotator_1_canonical_name"]):
            raise RuntimeError(f"career name mismatch for {cv_filename}")

        profile_row = profile_by_file.get(cv_filename)
        if profile_row is None:
            raise RuntimeError(f"candidate profile row missing for {cv_filename}")
        if str(profile_row.get("annotator_1", "")) != str(cw["annotator_1"]):
            raise RuntimeError(f"Candidate_Profiles_Data annotator mismatch for {cv_filename}")
        if str(profile_row.get("annotator_2", "")) != str(cw["annotator_2"]):
            raise RuntimeError(f"Candidate_Profiles_Data annotator_2 mismatch for {cv_filename}")

        cv_path = REPO_ROOT / str(cw["proposed_cv_path"])
        if not cv_path.is_file():
            raise RuntimeError(f"CV file missing: {cv_path}")
        cv_hash = sha256_file(cv_path)
        if cv_hash != str(cw["cv_sha256"]):
            raise RuntimeError(f"CV hash mismatch for {cv_filename}")

        required = retrieval.get_career_skills(gt_career_id)
        required_ids = [item.skill.skill_id for item in required]
        gt_ids = gt_group["Skill ID"].tolist()
        if len(required_ids) != len(set(required_ids)):
            raise RuntimeError(f"duplicate required skill IDs for {gt_career_id}")
        if set(required_ids) != set(gt_ids) or len(required_ids) != len(gt_ids):
            raise RuntimeError(
                f"GT skill set differs from OKB required skill set for {cv_filename}/{gt_career_id}"
            )
        extraction = CVTextExtractor().extract(cv_path.read_bytes(), cv_filename)
        redacted_text = redact_pii(extraction.extracted_text).redacted_text

        cases.append({
            "cv_order": order,
            "dataset": str(cw["dataset"]),
            "cv_filename": cv_filename,
            "candidate_id": str(cw["candidate_id"]),
            "gt_candidate_id": gt_candidate_id,
            "gt_candidate_name": gt_candidate_name,
            "cv_path": cv_path,
            "cv_sha256": cv_hash,
            "gt_career_id": gt_career_id,
            "gt_career_name": gt_career_name,
            "required_skill_ids": required_ids,
            "gt_group": gt_group,
            "redacted_cv_text": redacted_text,
            "extraction_metadata": jsonable(extraction.metadata),
            "profile_annotator_1": str(profile_row.get("annotator_1", "")),
            "profile_annotator_2": str(profile_row.get("annotator_2", "")),
        })

    from app.evaluation.batch_runner import resolve_isolated_engine
    engine, db_identity = resolve_isolated_engine()
    from app.core import db as db_module
    if db_module.get_engine() is not engine:
        raise RuntimeError("app engine is not the verified isolated engine")

    configuration = get_configuration(CONFIG_ID)
    assert_frozen_revision_limit(FROZEN_MAX_VERIFICATION_REVISIONS)
    if configuration.extraction_method != "profile_agent_run/1.0":
        raise RuntimeError("Configuration F extraction method is not the expected ProfileAgent path")

    code_hashes = {}
    for rel_path in SOURCE_CODE_FILES:
        path = REPO_ROOT / rel_path
        if path.is_file():
            code_hashes[rel_path] = sha256_file(path)

    logger.info(
        "Preflight passed: 22 CVs, %d GT units, snapshot %s, model %s",
        len(gt), snapshot.snapshot_id, MODEL,
    )
    return {
        "cases": cases,
        "gt": gt,
        "snapshot": snapshot,
        "retrieval": retrieval,
        "engine": engine,
        "db_identity": jsonable(db_identity),
        "source_hashes": source_hashes,
        "code_hashes": code_hashes,
        "snapshot_path": rel(snapshot_path),
        "snapshot_sha256": source_hashes[rel(snapshot_path)],
        "crosswalk_hashes": {
            rel(cw_a_path): source_hashes[rel(cw_a_path)],
            rel(cw_b_path): source_hashes[rel(cw_b_path)],
        },
        "git_state": git_state(),
        "prompt_hashes": {
            "extraction_system": sha256_text(EXTRACTION_SYSTEM_PROMPT),
            "skill_gap_narrative_system": sha256_text(NARRATIVE_SYSTEM_PROMPT),
            "evidence_semantic_system": sha256_text(EVIDENCE_SEMANTIC_SYSTEM_PROMPT),
        },
    }


def run_inference(preflight: dict[str, Any], logger: logging.Logger, retry_failed: bool) -> list[dict[str, Any]]:
    event_log = JsonlLogger(OUT_DIR / "llm_call_log.jsonl")
    base_client = GeminiClient(model=MODEL)
    paced = PacedRetryLLMClient(
        base_client,
        minimum_interval_seconds=MINIMUM_REQUEST_INTERVAL_SECONDS,
        max_retries=MAX_RETRIES,
        backoff_base_seconds=BACKOFF_BASE_SECONDS,
        backoff_max_seconds=BACKOFF_MAX_SECONDS,
    )
    llm_client = LoggedLLMClient(paced, event_log)
    retrieval = preflight["retrieval"]
    engine = preflight["engine"]
    raw_dir = OUT_DIR / "raw_outputs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    summaries: list[dict[str, Any]] = []

    for case in preflight["cases"]:
        candidate_id = case["candidate_id"]
        out_path = raw_dir / f"{safe_key(candidate_id)}.json"
        identity = {
            "cv_filename": case["cv_filename"],
            "candidate_id": candidate_id,
            "career_id": case["gt_career_id"],
            "cv_sha256": case["cv_sha256"],
        }
        if out_path.is_file():
            try:
                existing = json.loads(out_path.read_text(encoding="utf-8"))
            except Exception as exc:
                existing = {"status": "invalid_raw_output", "error": sanitize(str(exc)[:300])}
            expected_ok = (
                existing.get("status") == "success"
                and existing.get("identity") == identity
                and existing.get("target_career_id") == case["gt_career_id"]
                and existing.get("model") == MODEL
                and existing.get("okb_snapshot", {}).get("fingerprint") == EXPECTED_SNAPSHOT_FINGERPRINT
                and isinstance(existing.get("skill_gap_analysis"), dict)
                and isinstance(existing.get("profile_agent_result"), dict)
            )
            if expected_ok:
                logger.info("Resume: reusing successful raw output for %s", candidate_id)
                event_log.log({"event": "resume_skipped", "cv_filename": case["cv_filename"]})
                summaries.append(existing)
                continue
            if not retry_failed:
                logger.warning("Existing unusable raw output for %s; run with --retry-failed to redo", candidate_id)
                summaries.append(existing)
                continue
            logger.warning("Retrying failed/invalid raw output for %s", candidate_id)

        started = utc_now()
        record: dict[str, Any] = {
            "schema_version": "controlled_skill_gap_raw_output/1.0",
            "status": "failed",
            "candidate_id": candidate_id,
            "cv_filename": case["cv_filename"],
            "dataset": case["dataset"],
            "identity": identity,
            "target_career_id": case["gt_career_id"],
            "target_career_name": case["gt_career_name"],
            "gt_candidate_id": case["gt_candidate_id"],
            "gt_candidate_name": case["gt_candidate_name"],
            "required_skill_ids": case["required_skill_ids"],
            "model": MODEL,
            "configuration_id": CONFIG_ID,
            "protocol": PROTOCOL,
            "run_id": RUN_ID,
            "started_at_utc": started,
            "okb_snapshot": {
                "snapshot_id": preflight["snapshot"].snapshot_id,
                "fingerprint": preflight["snapshot"].fingerprint,
                "views_schema": preflight["snapshot"].views.get("schema"),
                "artifact_path": preflight["snapshot_path"],
                "artifact_sha256": preflight["snapshot_sha256"],
            },
            "generation_settings": {
                "response_mime_type": "application/json",
                "extraction_max_tokens": EXTRACTION_MAX_TOKENS,
                "skill_gap_narrative_max_tokens": NARRATIVE_MAX_TOKENS,
                "evidence_semantic_max_tokens": 400,
                "minimum_request_interval_seconds": MINIMUM_REQUEST_INTERVAL_SECONDS,
                "max_retries": MAX_RETRIES,
                "backoff_base_seconds": BACKOFF_BASE_SECONDS,
                "backoff_max_seconds": BACKOFF_MAX_SECONDS,
                "historical_timeout_seconds": HISTORICAL_TIMEOUT_SECONDS,
            },
        }
        logger.info("Starting controlled inference for %s -> %s", candidate_id, case["gt_career_id"])
        event_log.log({"event": "cv_started", "cv_filename": case["cv_filename"], "career_id": case["gt_career_id"]})
        try:
            record["extraction_metadata"] = case["extraction_metadata"]
            record["redacted_cv_sha256"] = sha256_text(case["redacted_cv_text"])
            record["redacted_cv_characters"] = len(case["redacted_cv_text"])
            profile_agent = ProfileAgent(llm_client, retrieval=retrieval)
            skill_gap_agent = SkillGapAgent(llm_client, retrieval=retrieval, strict_llm=False)
            with synthetic_user_scope(engine, case["cv_sha256"], event_log) as user_id:
                record["synthetic_user_id"] = user_id
                profile_result = profile_agent.run(user_id, case["redacted_cv_text"])
                record["profile_agent_result"] = {
                    "user_id": profile_result.user_id,
                    "extracted": jsonable(profile_result.extracted),
                    "normalizations": jsonable(profile_result.normalizations),
                    "skills_persisted": profile_result.skills_persisted,
                    "evidence_persisted": profile_result.evidence_persisted,
                    "evidence_candidates_persisted": profile_result.evidence_candidates_persisted,
                    "evidence_accepted": profile_result.evidence_accepted,
                    "evidence_revise": profile_result.evidence_revise,
                    "evidence_rejected": profile_result.evidence_rejected,
                }
                analysis = skill_gap_agent.run(user_id, case["gt_career_id"])
                if analysis.skill_gap.career_id != case["gt_career_id"]:
                    raise RuntimeError("SkillGapAgent returned a different target career")
                record["skill_gap_analysis"] = jsonable(analysis)
                gap = analysis.skill_gap
                all_items = gap.matched_evidenced + gap.matched_claimed_only + gap.missing
                predicted_ids = [item.skill_id for item in all_items]
                required_ids = case["required_skill_ids"]
                if (
                    len(predicted_ids) != len(required_ids)
                    or len(set(predicted_ids)) != len(predicted_ids)
                    or set(predicted_ids) != set(required_ids)
                ):
                    raise RuntimeError("predicted required skill ID set differs from OKB snapshot")
                record["predicted_skill_count"] = len(predicted_ids)
                record["predicted_skill_ids_order_matches_snapshot"] = predicted_ids == required_ids
                record["unmatched_user_claim_count"] = len(gap.unmatched_user_claims)
            record["status"] = "success"
            record["completed_at_utc"] = utc_now()
            logger.info("Completed controlled inference for %s", candidate_id)
            event_log.log({"event": "cv_succeeded", "cv_filename": case["cv_filename"], "candidate_id": candidate_id})
        except Exception as exc:
            record["status"] = "failed"
            record["error_type"] = type(exc).__name__
            record["error"] = sanitize(str(exc)[:1000])
            record["completed_at_utc"] = utc_now()
            logger.error("Controlled inference failed for %s: %s: %s", candidate_id, type(exc).__name__, sanitize(str(exc)[:300]))
            event_log.log({
                "event": "cv_failed",
                "cv_filename": case["cv_filename"],
                "candidate_id": candidate_id,
                "error_type": type(exc).__name__,
                "error": sanitize(str(exc)[:500]),
            })
        atomic_json(out_path, record)
        record["raw_output_path"] = rel(out_path)
        record["raw_output_sha256"] = sha256_file(out_path)
        summaries.append(record)

    atomic_json(OUT_DIR / "inference_summary.json", summaries)
    return summaries


def build_alignment(preflight: dict[str, Any], summaries: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_cv = {row["cv_filename"]: row for row in summaries}
    aligned: list[dict[str, Any]] = []
    coverage_rows: list[dict[str, Any]] = []
    verification_outcome = "NOT_APPLICABLE_CONTROLLED_SKILL_GAP_ONLY"

    for case in preflight["cases"]:
        cv = case["cv_filename"]
        record = by_cv.get(cv, {})
        status = record.get("status", "missing_raw_output")
        gt_group = case["gt_group"]
        gap = record.get("skill_gap_analysis", {}).get("skill_gap") if status == "success" else None
        items: dict[str, dict[str, Any]] = {}
        if gap:
            for bucket in LABELS:
                for item in gap.get(bucket, []):
                    items[item["skill_id"]] = item
        extracted_evidence = []
        if status == "success":
            extracted_evidence = record.get("profile_agent_result", {}).get("extracted", {}).get("evidence", [])
        gt_units = 0
        aligned_units = 0
        excluded_units = 0
        correct = 0
        pred_units = len(items) if status == "success" else 0

        for row in gt_group.to_dict("records"):
            gt_units += 1
            skill_id = str(row["Skill ID"])
            gt_label = GT_TO_AGENT[str(row["Classification"]).strip()]
            item = items.get(skill_id)
            if status != "success" or item is None:
                excluded_units += 1
                aligned.append({
                    "config": CONFIG_ID,
                    "dataset": case["dataset"],
                    "cv_order": case["cv_order"],
                    "cv_filename": cv,
                    "candidate_id": case["candidate_id"],
                    "gt_candidate_id": case["gt_candidate_id"],
                    "career_id": case["gt_career_id"],
                    "career_name": case["gt_career_name"],
                    "skill_id": skill_id,
                    "skill_name": row["Skill Name"],
                    "ground_truth_label_raw": row["Classification"],
                    "ground_truth_label": gt_label,
                    "predicted_label": item.get("status", "") if item else "",
                    "evaluation_eligibility": "EXCLUDED",
                    "alignment_status": "AGENT_RUN_FAILED" if status != "success" else "MISSING_PREDICTION",
                    "exclusion_reason": (
                        f"agent_status={status}; error_type={record.get('error_type', '')}"
                        if status != "success" else "No prediction for exact GT skill ID"
                    ),
                    "correct": "",
                    "error_type": "",
                    "cv_section": row["CV Section"],
                    "gt_source_text": row["Source Text"],
                    "gt_evidence_explanation": row["Evidence Explanation"],
                    "agent_source_evidence": "",
                    "agent_accepted_evidence": "",
                    "agent_matched_user_claim": "",
                    "verification_outcome": verification_outcome,
                    "cv_sha256": case["cv_sha256"],
                    "gt_workbook_sha256": EXPECTED_GT_HASH,
                    "okb_snapshot_id": EXPECTED_SNAPSHOT_ID,
                    "okb_snapshot_fingerprint": EXPECTED_SNAPSHOT_FINGERPRINT,
                    "raw_output_path": record.get("raw_output_path", ""),
                    "raw_output_sha256": record.get("raw_output_sha256", ""),
                    "gt_excel_row": row.get("_excel_row", ""),
                })
                continue
            aligned_units += 1
            predicted = item["status"]
            matched = predicted == gt_label
            if matched:
                correct += 1
            claim = item.get("matched_user_claim") or {}
            claim_text = claim.get("claimed_skill", "")
            extracted_matches = [
                {
                    "evidence_type": ev.get("evidence_type"),
                    "description": ev.get("description"),
                    "evidence_span": ev.get("evidence_span"),
                    "source_table": ev.get("source_table"),
                    "source_index": ev.get("source_index"),
                }
                for ev in extracted_evidence
                if ev.get("claimed_skill") == claim_text
            ]
            error_type = "" if matched else f"{gt_label}_to_{predicted}"
            aligned.append({
                "config": CONFIG_ID,
                "dataset": case["dataset"],
                "cv_order": case["cv_order"],
                "cv_filename": cv,
                "candidate_id": case["candidate_id"],
                "gt_candidate_id": case["gt_candidate_id"],
                "career_id": case["gt_career_id"],
                "career_name": case["gt_career_name"],
                "skill_id": skill_id,
                "skill_name": row["Skill Name"],
                "ground_truth_label_raw": row["Classification"],
                "ground_truth_label": gt_label,
                "predicted_label": predicted,
                "evaluation_eligibility": "EVALUATED",
                "alignment_status": "EXACT_ID",
                "exclusion_reason": "",
                "correct": int(matched),
                "error_type": error_type,
                "cv_section": row["CV Section"],
                "gt_source_text": row["Source Text"],
                "gt_evidence_explanation": row["Evidence Explanation"],
                "agent_source_evidence": json.dumps(extracted_matches, ensure_ascii=False),
                "agent_accepted_evidence": json.dumps(item.get("accepted_evidence", []), ensure_ascii=False),
                "agent_matched_user_claim": json.dumps(claim, ensure_ascii=False),
                "verification_outcome": verification_outcome,
                "cv_sha256": case["cv_sha256"],
                "gt_workbook_sha256": EXPECTED_GT_HASH,
                "okb_snapshot_id": EXPECTED_SNAPSHOT_ID,
                "okb_snapshot_fingerprint": EXPECTED_SNAPSHOT_FINGERPRINT,
                "raw_output_path": record.get("raw_output_path", ""),
                "raw_output_sha256": record.get("raw_output_sha256", ""),
                "gt_excel_row": row.get("_excel_row", ""),
            })

        coverage_rows.append({
            "config": CONFIG_ID,
            "cv_filename": cv,
            "candidate_id": case["candidate_id"],
            "career_id": case["gt_career_id"],
            "agent_status": status,
            "gt_units": gt_units,
            "predicted_units": pred_units,
            "aligned_units": aligned_units,
            "excluded_units": excluded_units,
            "coverage_rate": round(aligned_units / gt_units, 6) if gt_units else "",
            "correct_units": correct,
            "unmatched_user_claim_count": record.get("unmatched_user_claim_count", ""),
            "error_type": record.get("error_type", ""),
            "raw_output_path": record.get("raw_output_path", ""),
        })
    return aligned, coverage_rows


def metric_bundle(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    if not y_true:
        return {
            "accuracy": None, "macro_precision": None, "macro_recall": None,
            "macro_f1": None, "weighted_precision": None, "weighted_recall": None,
            "weighted_f1": None, "per_class": {}, "confusion": [], "n_samples": 0,
        }
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UndefinedMetricWarning)
        precision, recall, f1, support = precision_recall_fscore_support(
            y_true, y_pred, labels=LABELS, zero_division=np.nan
        )
        warning_messages = [str(w.message) for w in caught if issubclass(w.category, UndefinedMetricWarning)]
    reported_precision, reported_recall, reported_f1, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=LABELS, zero_division=0
    )
    per_class = {}
    for index, label in enumerate(LABELS):
        status = "DEFINED"
        for message in warning_messages:
            if label in message:
                status = "UNDEFINED_ZERO_DIVISION"
        per_class[label] = {
            "precision": float(reported_precision[index]),
            "recall": float(reported_recall[index]),
            "f1": float(reported_f1[index]),
            "support": int(support[index]),
            "diagnostic_precision": None if np.isnan(precision[index]) else float(precision[index]),
            "diagnostic_recall": None if np.isnan(recall[index]) else float(recall[index]),
            "diagnostic_f1": None if np.isnan(f1[index]) else float(f1[index]),
            "metric_status": status,
        }
    matrix = confusion_matrix(y_true, y_pred, labels=LABELS)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_precision": float(precision_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
        "macro_recall": float(recall_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
        "weighted_precision": float(precision_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)),
        "weighted_recall": float(recall_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)),
        "per_class": per_class,
        "confusion": matrix.tolist(),
        "n_samples": int(len(y_true)),
        "warning_messages": warning_messages,
    }


def build_metrics_and_artifacts(
    preflight: dict[str, Any], aligned: list[dict[str, Any]], coverage_rows: list[dict[str, Any]],
    summaries: list[dict[str, Any]],
) -> dict[str, Any]:
    eligible = [row for row in aligned if row["evaluation_eligibility"] == "EVALUATED"]
    y_true = [row["ground_truth_label"] for row in eligible]
    y_pred = [row["predicted_label"] for row in eligible]
    metrics = metric_bundle(y_true, y_pred)

    summary_rows = []
    summary_defs = [
        ("accuracy", "exact-match ratio"),
        ("macro_precision", "macro"),
        ("macro_recall", "macro"),
        ("macro_f1", "macro"),
        ("weighted_precision", "weighted by true support"),
        ("weighted_recall", "weighted by true support"),
        ("weighted_f1", "weighted by true support"),
    ]
    for name, method in summary_defs:
        summary_rows.append({
            "config": CONFIG_ID, "scope": "controlled_ground_truth_career", "metric": name,
            "value": fmt(metrics[name], 6), "averaging": method, "labels": "|".join(LABELS),
            "n_samples": metrics["n_samples"], "zero_division_policy": ZERO_DIVISION_POLICY,
        })
    write_csv(OUT_DIR / "metrics_summary.csv", summary_rows)

    per_class_rows = []
    for label in LABELS:
        values = metrics["per_class"][label]
        per_class_rows.append({
            "config": CONFIG_ID, "class": label,
            "precision": fmt(values["precision"], 6), "recall": fmt(values["recall"], 6),
            "f1": fmt(values["f1"], 6), "support": values["support"],
            "metric_status": values["metric_status"], "zero_division_policy": ZERO_DIVISION_POLICY,
        })
    write_csv(OUT_DIR / "per_class_metrics.csv", per_class_rows)

    confusion_rows = []
    for actual_index, actual in enumerate(LABELS):
        row = {
            "config": CONFIG_ID, "scope": "controlled_ground_truth_career",
            "n_samples": metrics["n_samples"], "actual": actual,
        }
        for pred_index, pred in enumerate(LABELS):
            row[pred] = metrics["confusion"][actual_index][pred_index]
        row["row_total"] = sum(metrics["confusion"][actual_index])
        confusion_rows.append(row)
    write_csv(OUT_DIR / "confusion_matrix.csv", confusion_rows)

    aligned_fields = [
        "config", "dataset", "cv_order", "cv_filename", "candidate_id", "gt_candidate_id",
        "career_id", "career_name", "skill_id", "skill_name", "ground_truth_label_raw",
        "ground_truth_label", "predicted_label", "evaluation_eligibility", "alignment_status",
        "exclusion_reason", "correct", "error_type", "cv_section", "gt_source_text",
        "gt_evidence_explanation", "agent_source_evidence", "agent_accepted_evidence",
        "agent_matched_user_claim", "verification_outcome", "cv_sha256", "gt_workbook_sha256",
        "okb_snapshot_id", "okb_snapshot_fingerprint", "raw_output_path", "raw_output_sha256",
        "gt_excel_row",
    ]
    write_csv(OUT_DIR / "aligned_predictions.csv", aligned, aligned_fields)

    successful = [row for row in summaries if row.get("status") == "success"]
    failed = [row for row in summaries if row.get("status") != "success"]
    total_gt = sum(int(r["gt_units"]) for r in coverage_rows)
    total_aligned = sum(int(r["aligned_units"]) for r in coverage_rows)
    total_excluded = sum(int(r["excluded_units"]) for r in coverage_rows)
    total_predicted = sum(int(r["predicted_units"]) for r in coverage_rows)
    coverage_summary = {
        "config": CONFIG_ID,
        "planned_cvs": len(preflight["cases"]),
        "successful_cvs": len(successful),
        "failed_cvs": len(failed),
        "successful_cv_rate": round(len(successful) / len(preflight["cases"]), 6) if preflight["cases"] else "",
        "ground_truth_units": total_gt,
        "predicted_units": total_predicted,
        "aligned_units": total_aligned,
        "excluded_units": total_excluded,
        "unit_coverage_rate": round(total_aligned / total_gt, 6) if total_gt else "",
        "unmatched_user_claims_excluded": sum(
            int(r.get("unmatched_user_claim_count") or 0) for r in coverage_rows
        ),
        "unmatched_claim_note": "Tracked separately; never mapped to the three evaluated classes.",
        "failed_cv_details": "; ".join(
            f"{r.get('cv_filename', '')}:{r.get('error_type', r.get('status', ''))}" for r in failed
        ),
        "verification_outcome": "NOT_APPLICABLE_CONTROLLED_SKILL_GAP_ONLY",
        "verification_note": (
            "Full Verification Agent requires recommendation, skill-gap, and roadmap outputs; "
            "this controlled skill-gap-only run did not invoke it. Frozen max_revisions=2 was "
            "validated and left unchanged. No source output was silently rewritten."
        ),
    }
    write_csv(OUT_DIR / "coverage.csv", [coverage_summary])

    per_cv_rows = []
    by_cv: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in eligible:
        by_cv[row["cv_filename"]].append(row)
    for case in preflight["cases"]:
        cv = case["cv_filename"]
        rows = by_cv.get(cv, [])
        cv_metrics = metric_bundle(
            [r["ground_truth_label"] for r in rows], [r["predicted_label"] for r in rows]
        )
        coverage = next(r for r in coverage_rows if r["cv_filename"] == cv)
        per_cv_rows.append({
            "config": CONFIG_ID,
            "cv_filename": cv,
            "candidate_id": case["candidate_id"],
            "career_id": case["gt_career_id"],
            "agent_status": coverage["agent_status"],
            "gt_units": coverage["gt_units"],
            "aligned_units": coverage["aligned_units"],
            "excluded_units": coverage["excluded_units"],
            "accuracy": fmt(cv_metrics["accuracy"], 6),
            "macro_precision": fmt(cv_metrics["macro_precision"], 6),
            "macro_recall": fmt(cv_metrics["macro_recall"], 6),
            "macro_f1": fmt(cv_metrics["macro_f1"], 6),
            "weighted_f1": fmt(cv_metrics["weighted_f1"], 6),
            "matched_evidenced_support": cv_metrics["per_class"].get("matched_evidenced", {}).get("support", 0),
            "matched_claimed_only_support": cv_metrics["per_class"].get("matched_claimed_only", {}).get("support", 0),
            "missing_support": cv_metrics["per_class"].get("missing", {}).get("support", 0),
            "metric_status": "DEFINED" if rows else "NO_ELIGIBLE_UNITS",
        })
    write_csv(OUT_DIR / "per_cv_metrics.csv", per_cv_rows)

    error_rows = []
    for actual in LABELS:
        for pred in LABELS:
            if actual == pred:
                continue
            keys = [f"{r['cv_filename']}:{r['skill_id']}" for r in eligible
                    if r["ground_truth_label"] == actual and r["predicted_label"] == pred]
            if keys:
                error_rows.append({
                    "config": CONFIG_ID,
                    "analysis_type": "confusion_error",
                    "actual_category": actual,
                    "predicted_category": pred,
                    "count": len(keys),
                    "cv_skill_ids": "; ".join(keys),
                    "interpretation": "Off-diagonal confusion in the controlled aligned cohort.",
                })
    for label in LABELS:
        fp = [f"{r['cv_filename']}:{r['skill_id']}" for r in eligible
              if r["predicted_label"] == label and r["ground_truth_label"] != label]
        fn = [f"{r['cv_filename']}:{r['skill_id']}" for r in eligible
              if r["ground_truth_label"] == label and r["predicted_label"] != label]
        error_rows.append({
            "config": CONFIG_ID, "analysis_type": "false_positive", "actual_category": "not_" + label,
            "predicted_category": label, "count": len(fp), "cv_skill_ids": "; ".join(fp),
            "interpretation": "Predicted class when the exact GT class was different.",
        })
        error_rows.append({
            "config": CONFIG_ID, "analysis_type": "false_negative", "actual_category": label,
            "predicted_category": "not_" + label, "count": len(fn), "cv_skill_ids": "; ".join(fn),
            "interpretation": "Exact GT class was not predicted.",
        })
    claim_rows = [r for r in eligible if r["ground_truth_label"] == "matched_claimed_only"]
    claim_pred_counts = Counter(r["predicted_label"] for r in claim_rows)
    for pred, count in sorted(claim_pred_counts.items()):
        keys = [f"{r['cv_filename']}:{r['skill_id']}" for r in claim_rows if r["predicted_label"] == pred]
        error_rows.append({
            "config": CONFIG_ID,
            "analysis_type": "claim_only_diagnosis",
            "actual_category": "claim_only / matched_claimed_only",
            "predicted_category": pred,
            "count": count,
            "cv_skill_ids": "; ".join(keys),
            "interpretation": "Claim-only GT records were kept distinct from missing and evaluated separately.",
        })
    write_csv(OUT_DIR / "error_analysis.csv", error_rows)

    return {
        "metrics": metrics,
        "coverage_summary": coverage_summary,
        "successful": successful,
        "failed": failed,
        "n_eligible": len(eligible),
    }


def write_report(preflight: dict[str, Any], result: dict[str, Any]) -> None:
    metrics = result["metrics"]
    coverage = result["coverage_summary"]
    lines = [
        "# Controlled Configuration F Skill-Gap Evaluation (GT Career Targets)",
        "",
        f"- Experiment directory: `{rel(OUT_DIR)}`",
        f"- Created: `{utc_now()}`",
        f"- Protocol: `{PROTOCOL}`",
        f"- Configuration: `{CONFIG_ID}` (`{get_configuration(CONFIG_ID).label}`)",
        f"- Model: `{MODEL}` (explicit override of any ambient `CAREER_LLM_MODEL`)",
        f"- OKB snapshot: `{EXPECTED_SNAPSHOT_ID}` / `{EXPECTED_SNAPSHOT_FINGERPRINT}`",
        "",
        "## A. Historical End-to-End Configuration F Evaluation",
        "",
        "The historical experiment "
        "`backend/artifacts/experiments/candidate_batches/ablation-22cv-F-first-20261221-010951/` "
        "covered 22 CVs end-to-end, but only 4 CVs had a Career Recommendation Agent target "
        "matching the ground-truth career. Its rigorous skill-gap re-evaluation therefore used "
        "54 aligned skill units and reported accuracy `0.462963`, macro F1 `0.291787`, and "
        "weighted F1 `0.360172`. That result describes the full pipeline with upstream career "
        "selection; its limited career-aligned cohort is an important limitation and is preserved here.",
        "",
        "## B. New Controlled Skill-Gap Evaluation",
        "",
        "This new run is a separate, controlled experiment. For each of the 22 CVs the target "
        "career was fixed from the approved ground truth, and the Career Recommendation Agent "
        "was never invoked. The required canonical skills came from the frozen OKB snapshot. "
        "The existing ProfileAgent and SkillGapAgent implementations, prompts, deterministic "
        "classification logic, category mapping, normalization, declared F configuration, and "
        "frozen two-revision budget were left unchanged.",
        "",
        "### Metrics",
        "",
        f"- Primary metric (macro F1): `{fmt(metrics['macro_f1'], 6)}`",
        f"- Accuracy: `{fmt(metrics['accuracy'], 6)}`",
        f"- Macro precision / recall / F1: `{fmt(metrics['macro_precision'], 6)}` / "
        f"`{fmt(metrics['macro_recall'], 6)}` / `{fmt(metrics['macro_f1'], 6)}`",
        f"- Weighted precision / recall / F1: `{fmt(metrics['weighted_precision'], 6)}` / "
        f"`{fmt(metrics['weighted_recall'], 6)}` / `{fmt(metrics['weighted_f1'], 6)}`",
        f"- Aligned skill units: `{metrics['n_samples']}`",
        "",
        "### Per-class metrics",
        "",
        md_table(
            ["Class", "Precision", "Recall", "F1", "Support", "Status"],
            [
                [label, fmt(metrics["per_class"][label]["precision"], 6),
                 fmt(metrics["per_class"][label]["recall"], 6),
                 fmt(metrics["per_class"][label]["f1"], 6),
                 metrics["per_class"][label]["support"],
                 metrics["per_class"][label]["metric_status"]]
                for label in LABELS
            ],
        ),
        "",
        "### Confusion matrix (actual rows, predicted columns)",
        "",
        md_table(
            ["Actual \\ Predicted", *LABELS, "Row total"],
            [
                [actual, *metrics["confusion"][index], sum(metrics["confusion"][index])]
                for index, actual in enumerate(LABELS)
            ],
        ),
        "",
        "### Coverage and alignment",
        "",
        f"- CVs planned: `{coverage['planned_cvs']}`; successful: `{coverage['successful_cvs']}`; "
        f"failed: `{coverage['failed_cvs']}`",
        f"- Ground-truth units: `{coverage['ground_truth_units']}`; predicted units: "
        f"`{coverage['predicted_units']}`; aligned units: `{coverage['aligned_units']}`",
        f"- Excluded units: `{coverage['excluded_units']}`; unit coverage rate: "
        f"`{fmt(coverage['unit_coverage_rate'], 6)}`",
        f"- `unmatched_user_claims` recorded separately and excluded from three-class metrics: "
        f"`{coverage['unmatched_user_claims_excluded']}`",
        "",
        "### Error analysis",
        "",
        "See `error_analysis.csv` for every off-diagonal confusion, false-positive/false-negative "
        "list, and the claim-only diagnosis. The mapping preserved `matched_evidence → "
        "matched_evidenced`, `claim_only → matched_claimed_only`, and `missing → missing`; "
        "`claim_only` was never merged with `missing`.",
        "",
        "### Verification and integrity",
        "",
        "- Configuration F and `max_revisions=2` were validated from the frozen configuration module.",
        "- The full Verification Agent was not run because this controlled skill-gap-only path does "
        "not produce the recommendation and roadmap inputs that its checks require. Verification is "
        "therefore recorded as `NOT_APPLICABLE_CONTROLLED_SKILL_GAP_ONLY`, not as a PASS. No source "
        "output was silently rewritten and no revision loop was executed.",
        f"- Source hashes: GT workbook `{EXPECTED_GT_HASH}`; candidate profiles "
        f"`{EXPECTED_PROFILES_HASH}`; historical F manifest `{EXPECTED_HISTORICAL_MANIFEST_HASH}`.",
        f"- Isolated database identity: `{json.dumps(preflight['db_identity'], sort_keys=True)}`.",
        "- No API key, credential, or secret value is recorded in any artifact.",
        "",
        "### Scope interpretation",
        "",
        "A and B must not be treated as equivalent experiments. A measures the historical "
        "end-to-end pipeline under real upstream career selection and covers only the four "
        "career-aligned CVs. B measures conditional skill classification with the target career "
        "held fixed across all 22 CVs. B therefore gives stronger evidence about the Skill-Gap "
        "Agent's conditional classification behavior, but it does not measure end-to-end career "
        "selection, roadmap generation, or the full verification/revision loop.",
        "",
        "### Artifacts",
        "",
        "- `aligned_predictions.csv`, `per_class_metrics.csv`, `confusion_matrix.csv`, "
        "`metrics_summary.csv`, `coverage.csv`, `per_cv_metrics.csv`, `error_analysis.csv`",
        "- `raw_outputs/`: unmodified structured agent outputs, kept separate from normalized labels",
        "- `llm_call_log.jsonl`, `execution.log`, `inference_summary.json`, `reproducibility.json`",
        "",
    ]
    if result["failed"]:
        lines.extend([
            "### Failed CVs",
            "",
            md_table(
                ["CV", "Candidate", "Status", "Error type"],
                [[r.get("cv_filename", ""), r.get("candidate_id", ""), r.get("status", ""),
                  r.get("error_type", "")] for r in result["failed"]],
            ),
            "",
        ])
    (OUT_DIR / "evaluation_report.md").write_text("\n".join(lines), encoding="utf-8")


def write_reproducibility(preflight: dict[str, Any], args: argparse.Namespace, started: str) -> None:
    logger = logging.getLogger("controlled_eval")
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)

    artifact_hashes = {}
    for path in sorted(OUT_DIR.rglob("*")):
        if not path.is_file() or path.name in {"artifact_hashes.json", "reproducibility.json"}:
            continue
        if "__pycache__" in path.parts:
            continue
        artifact_hashes[rel(path)] = sha256_file(path)

    payload = {
        "schema_version": "controlled_skill_gap_reproducibility/1.0",
        "experiment_name": OUT_DIR.name,
        "run_id": RUN_ID,
        "protocol": PROTOCOL,
        "started_at_utc": started,
        "completed_at_utc": utc_now(),
        "command": [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]],
        "arguments": jsonable(vars(args)),
        "python": {
            "version": sys.version.replace("\n", " "),
            "executable": sys.executable,
            "platform": platform.platform(),
        },
        "packages": {
            "pandas": md.version("pandas"),
            "scikit-learn": md.version("scikit-learn"),
            "numpy": md.version("numpy"),
        },
        "configuration": {
            "config_id": CONFIG_ID,
            "label": get_configuration(CONFIG_ID).label,
            "extraction_method": get_configuration(CONFIG_ID).extraction_method,
            "uses_verification_agent": get_configuration(CONFIG_ID).uses_verification_agent,
            "uses_revision_loop": get_configuration(CONFIG_ID).uses_revision_loop,
            "frozen_max_revisions": FROZEN_MAX_VERIFICATION_REVISIONS,
            "verification_outcome": "NOT_APPLICABLE_CONTROLLED_SKILL_GAP_ONLY",
        },
        "model": {
            "provider": "Google AI Studio / Gemini Developer API",
            "effective_model": MODEL,
            "model_source": "explicit GeminiClient(model=...) in evaluation script",
            "api_key_present_boolean": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
            "response_mime_type": "application/json",
            "extraction_max_tokens": EXTRACTION_MAX_TOKENS,
            "skill_gap_narrative_max_tokens": NARRATIVE_MAX_TOKENS,
            "evidence_semantic_max_tokens": 400,
            "minimum_request_interval_seconds": MINIMUM_REQUEST_INTERVAL_SECONDS,
            "max_retries": MAX_RETRIES,
            "backoff_base_seconds": BACKOFF_BASE_SECONDS,
            "backoff_max_seconds": BACKOFF_MAX_SECONDS,
            "historical_timeout_seconds": HISTORICAL_TIMEOUT_SECONDS,
        },
        "database_isolation": {
            "verified_identity": preflight["db_identity"],
            "process_env_override": {
                "CAREER_DB_NAME": EXPECTED_DB_NAME,
                "CAREER_DB_HOST": EXPECTED_DB_HOST,
                "CAREER_DB_PORT": EXPECTED_DB_PORT,
                "CAREER_DB_OPT_IN_PRESENT": True,
                "CAREER_DB_URL_UNSET": True,
            },
            "main_database_never_targeted": True,
        },
        "okb": {
            "snapshot_id": EXPECTED_SNAPSHOT_ID,
            "fingerprint": EXPECTED_SNAPSHOT_FINGERPRINT,
            "artifact_path": preflight["snapshot_path"],
            "artifact_sha256": preflight["snapshot_sha256"],
        },
        "source_hashes": preflight["source_hashes"],
        "source_code_hashes": preflight["code_hashes"],
        "prompt_hashes": preflight["prompt_hashes"],
        "identity_key": "CV Filename + Candidate ID + Career ID + Skill ID",
        "category_mapping": GT_TO_AGENT,
        "labels": LABELS,
        "excluded_category": UNMATCHED_CATEGORY,
        "zero_division_policy": ZERO_DIVISION_POLICY,
        "git": preflight["git_state"],
        "source_files_unchanged_after_run": all(
            sha256_file(REPO_ROOT / path) == digest
            for path, digest in preflight["source_hashes"].items()
            if (REPO_ROOT / path).is_file()
        ),
        "artifact_hashes": artifact_hashes,
        "secrets_policy": "No API key, password, or secret value is printed or persisted.",
    }
    atomic_json(OUT_DIR / "artifact_hashes.json", artifact_hashes)
    atomic_json(OUT_DIR / "reproducibility.json", payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run preflight only; no LLM inference")
    parser.add_argument("--retry-failed", action="store_true", help="Retry failed or invalid raw outputs")
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("controlled_eval")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s")
    formatter.converter = time.gmtime
    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(formatter)
    file_handler = logging.FileHandler(OUT_DIR / "execution.log", mode="w", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(stream)
    logger.addHandler(file_handler)

    started = utc_now()
    logger.info("Controlled evaluation started: %s", started)
    try:
        preflight = load_preflight(logger)
        atomic_json(OUT_DIR / "preflight.json", {
            "status": "PASSED",
            "timestamp_utc": utc_now(),
            "cv_count": len(preflight["cases"]),
            "gt_units": len(preflight["gt"]),
            "source_hashes": preflight["source_hashes"],
            "db_identity": preflight["db_identity"],
            "snapshot": {
                "snapshot_id": preflight["snapshot"].snapshot_id,
                "fingerprint": preflight["snapshot"].fingerprint,
                "artifact_path": preflight["snapshot_path"],
                "artifact_sha256": preflight["snapshot_sha256"],
            },
            "git": preflight["git_state"],
        })
        if args.dry_run:
            logger.info("Dry run complete; no LLM inference was performed")
            write_reproducibility(preflight, args, started)
            return 0
        summaries = run_inference(preflight, logger, args.retry_failed)
        aligned, coverage_rows = build_alignment(preflight, summaries)
        result = build_metrics_and_artifacts(preflight, aligned, coverage_rows, summaries)
        write_report(preflight, result)
        logger.info(
            "Evaluation complete: successful_cvs=%d, aligned_units=%d, macro_f1=%.6f",
            result["coverage_summary"]["successful_cvs"], result["n_eligible"],
            result["metrics"]["macro_f1"],
        )
        write_reproducibility(preflight, args, started)
        return 0
    except Exception as exc:
        logger.exception("Controlled evaluation aborted: %s: %s", type(exc).__name__, sanitize(str(exc)))
        atomic_json(OUT_DIR / "abort.json", {
            "timestamp_utc": utc_now(),
            "error_type": type(exc).__name__,
            "error": sanitize(str(exc)[:2000]),
        })
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
