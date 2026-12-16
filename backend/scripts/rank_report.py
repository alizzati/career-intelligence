"""Offline report: career ranking and match percentages for every CV of a diagnostic run.

Reads the ``analysis_logs/*.analysis_log.json`` files written by
``scripts/diagnostic_cv_runner.py``. It does NOT touch the database, the LLM, or
the network, so it is free to run as often as you like.

Usage (from the repository root):

    cd backend
    python -m scripts.rank_report ../frontend/dignostic_testing/results/<run_id>
    python -m scripts.rank_report <run_dir> --top 3 --input-dir ../frontend/dignostic_testing/input_cvs
    python -m scripts.rank_report <run_dir> --all --csv ranking.csv

Notes
-----
* The order is exactly the order produced by the system (not re-sorted).
* ``fit_score`` is a 0-1 ratio; the percentage shown is ``fit_score * 100``.
  Every canonical career receives a score; there is no 50% cut-off in the code,
  so low percentages are still listed.
* Artifacts identify CVs only by ``cvNN_<sha8>``. With ``--input-dir`` the script
  maps those ids back to your file names ON THE CONSOLE ONLY; the CSV never
  contains file names.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".txt"}


def _filename_map(input_dir: Path | None) -> dict[str, str]:
    """sha8 -> original file name, computed from file content (same rule as the runner)."""
    mapping: dict[str, str] = {}
    if input_dir is None:
        return mapping
    for path in sorted(input_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in SUPPORTED:
            mapping[hashlib.sha256(path.read_bytes()).hexdigest()[:8]] = path.name
    return mapping


def _load(run_dir: Path) -> list[dict]:
    log_dir = run_dir / "analysis_logs"
    if not log_dir.is_dir():
        raise SystemExit(f"No analysis_logs folder in {run_dir}. Pass the run directory (contains run.json).")
    records = []
    for path in sorted(log_dir.glob("*.analysis_log.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        cv_id = path.name.removesuffix(".analysis_log.json")
        outputs = data.get("agent_outputs") or {}
        ranking = outputs.get("career_recommendation") or []
        rows = [
            {
                "career_id": item.get("career_id"),
                "name": item.get("canonical_name"),
                "fit": item.get("fit_score"),
            }
            for item in ranking
            if isinstance(item, dict) and isinstance(item.get("fit_score"), (int, float))
        ]
        final = data.get("final_result") or {}
        records.append({
            "cv_id": cv_id,
            "sha8": cv_id.split("_", 1)[1] if "_" in cv_id else "",
            "status": final.get("final_status", "unavailable"),
            "verified": bool(final.get("verified")),
            "ranking": rows,
        })
    if not records:
        raise SystemExit(f"No *.analysis_log.json files found under {log_dir}.")
    return records


def _pct(value: float) -> str:
    return f"{value * 100:5.1f}%"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rank_report", description=__doc__.split("\n")[0])
    parser.add_argument("run_dir", type=Path, help="Diagnostic run directory (the one containing run.json).")
    parser.add_argument("--top", type=int, default=3, help="Careers to show per CV (default 3).")
    parser.add_argument("--all", action="store_true", help="Show every ranked career.")
    parser.add_argument("--input-dir", type=Path, default=None,
                        help="Folder with the original CVs, to show file names on the console.")
    parser.add_argument("--csv", type=Path, default=None, help="Also write a long-format CSV (no file names).")
    args = parser.parse_args(argv)

    names = _filename_map(args.input_dir)
    records = _load(args.run_dir)
    limit = None if args.all else max(1, args.top)

    csv_rows = []
    for rec in records:
        label = names.get(rec["sha8"], "")
        title = f"{rec['cv_id']}" + (f"  ({label})" if label else "")
        flag = "verified" if rec["verified"] else f"NOT verified: {rec['status']}"
        print(f"\n{title}   [{flag}]")
        if not rec["ranking"]:
            print("   (no ranking produced)")
            continue
        for rank, row in enumerate(rec["ranking"][:limit], start=1):
            print(f"   #{rank:<2} {_pct(row['fit'])}  {row['career_id']:<6} {row['name']}")
        for rank, row in enumerate(rec["ranking"], start=1):
            csv_rows.append({"cv_id": rec["cv_id"], "final_status": rec["status"], "rank": rank,
                             "career_id": row["career_id"], "career_name": row["name"],
                             "fit_score": row["fit"], "fit_percent": round(row["fit"] * 100, 1)})

    # compact side-by-side overview
    shown = limit or max(len(r["ranking"]) for r in records)
    shown = min(shown, 3) if limit is None else shown
    print("\nOverview (top careers per CV)")
    for rec in records:
        cells = [f"{r['name']} {_pct(r['fit']).strip()}" for r in rec["ranking"][:shown]]
        print(f"   {rec['cv_id']:<16} " + "  |  ".join(cells))

    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(csv_rows[0].keys()) if csv_rows else ["cv_id"])
            writer.writeheader()
            writer.writerows(csv_rows)
        print(f"\nCSV written: {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())